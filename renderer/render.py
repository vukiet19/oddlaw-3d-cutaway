"""Render one validated shot to an empty directory. Blender and Three share a compiled scene."""
from __future__ import annotations

import argparse
import json
import os
from queue import Empty, Queue
import shutil
import struct
import subprocess
import sys
import tempfile
from threading import Thread
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKAGES = ("three", "three-bvh-csg", "three-mesh-bvh", "@remotion/renderer", "@remotion/bundler", "react", "react-dom", "remotion")


def find_program(env, names, locations):
    if env in os.environ:
        value = Path(os.environ[env]).expanduser()
        return str(value.resolve()) if value.is_file() else None
    for candidate in [*(shutil.which(name) for name in names), *locations]:
        if candidate and Path(candidate).is_file():
            return str(Path(candidate).resolve())
    return None


def dependencies():
    programs = [Path(os.environ.get(key, "C:/Program Files")) for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    chromium_paths = [base / subpath for base in programs for subpath in (
        "Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")]
    chromium_paths.append(Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))
    blender_paths = sorted(Path.home().glob("Blender*/blender-*/blender.exe"), reverse=True)
    for base in programs:
        blender_paths.extend(sorted((base / "Blender Foundation").glob("Blender */blender.exe"), reverse=True))
    blender_paths.append(Path("/Applications/Blender.app/Contents/MacOS/Blender"))
    candidates = [HERE / "node_modules"]
    if "ODDLAW_NODE_MODULES" in os.environ:
        candidates = [Path(os.environ["ODDLAW_NODE_MODULES"]).expanduser()]
    modules = next((p.resolve() for p in candidates if all((p / m / "package.json").is_file() for m in PACKAGES)), None)
    return {"node": shutil.which("node"), "node_modules": str(modules) if modules else None,
            "chrome": find_program("ODDLAW_CHROME", ("chromium", "google-chrome", "chrome"), chromium_paths),
            "blender": find_program("ODDLAW_BLENDER", ("blender",), blender_paths)}


def check_glb(asset):
    # Keep the asset boundary local. The input is a self-contained binary glTF, including textures.
    with asset.open("rb") as f:
        header = f.read(20)
        if len(header) != 20:
            raise ValueError(f"Incomplete GLB header in {asset}")
        magic, version, size, length, kind = struct.unpack("<4sIII4s", header)
        if magic != b"glTF" or version != 2 or size != asset.stat().st_size or kind != b"JSON" or length > size-20:
            raise ValueError(f"Expected a self-contained glTF 2 binary in {asset}")
        doc = json.loads(f.read(length))
    for item in [*doc.get("images", []), *doc.get("buffers", [])]:
        if "uri" in item and not item["uri"].startswith("data:"):
            raise ValueError(f"Embed all buffers and textures in {asset}")
    if not doc.get("meshes") or doc.get("animations") or doc.get("skins"):
        raise ValueError(f"GLB must contain static meshes only. Bake the pose and remove animation and armatures in {asset}")
    if doc.get("cameras") or doc.get("extensions", {}).get("KHR_lights_punctual"):
        raise ValueError(f"Export geometry without lights or cameras in {asset}. Use the YAML studio camera and lights.")
    if any(primitive.get("targets") or primitive.get("mode", 4) != 4
           for mesh in doc["meshes"] for primitive in mesh.get("primitives", [])):
        raise ValueError(f"Export static triangles without morph targets in {asset}")
    unsupported = (set(doc.get("extensionsUsed", [])) | set(doc.get("extensionsRequired", []))) - {
        "KHR_texture_transform", "KHR_materials_unlit", "KHR_materials_emissive_strength"}
    if unsupported:
        raise ValueError(f"Use core metallic-roughness glTF, uncompressed geometry and PNG/JPEG textures in {asset}. Unsupported extensions: {sorted(unsupported)}")
    for item in doc.get("images", []):
        mime = item.get("mimeType") or item.get("uri", "").partition(";")[0].removeprefix("data:")
        if mime not in ("image/png", "image/jpeg"):
            raise ValueError(f"Use embedded PNG or JPEG textures in {asset}")


class ThreeSession:
    """Keep a private Remotion bundle and a single Chromium alive for this export."""

    def __init__(self, work):
        self.work = Path(work)
        self.process = self.temp = self.errors = None
        self.startup = {}
        self.last_metrics = {}
        self.responses = Queue()
        self.reader = None

    def __enter__(self):
        return self

    def _read_protocol(self):
        for line in self.process.stdout:
            if line.startswith("ODDLAW "):
                self.responses.put(line[len("ODDLAW "):])
        self.responses.put(None)

    def _receive(self, timeout):
        try:
            line = self.responses.get(timeout=timeout)
        except Empty:
            raise ValueError(f"Three.js worker did not respond within {timeout}s") from None
        if line is not None:
            return json.loads(line)
        with (Path(self.temp.name)/"worker.log").open("rb") as log:
            log.seek(max(0, log.seek(0, 2) - 4000))
            detail = log.read().decode("utf-8", errors="replace")
        raise ValueError(f"Three.js worker exited before its response: {detail}")

    def render(self, public, output, shot, deps, env):
        first_request = self.process is None
        if first_request:
            setting = env.get("ODDLAW_THREE_CONCURRENCY", "2")
            if setting not in {"1", "2", "3", "4"}:
                raise ValueError("ODDLAW_THREE_CONCURRENCY must be an integer from 1 through 4")
            workers = int(setting)
            self.temp = tempfile.TemporaryDirectory(prefix="three-session-", dir=self.work)
            self.errors = (Path(self.temp.name)/"worker.log").open("wb")
            self.process = subprocess.Popen(
                [deps["node"], HERE/"render_three.cjs", self.temp.name, deps["chrome"], str(workers)],
                env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.errors,
                text=True, encoding="utf-8", errors="replace",
            )
            self.reader = Thread(target=self._read_protocol, daemon=True)
            self.reader.start()
            self.startup = self._receive(240)
            if not self.startup.get("ready"):
                raise ValueError(f"Three.js failed to initialise: {self.startup}")
        job = {key:shot[key] for key in ("width","height","fps","frames")}
        job.update(publicDir=str(public), output=str(output))
        self.process.stdin.write(json.dumps(job) + "\n")
        self.process.stdin.flush()
        # Chromium can hit its own 120s timeout on an individual frame. Bound a
        # hung session while allowing a large shot the same budget per frame.
        result = self._receive(240 + 120 * shot["frames"])
        if not result.get("ok"):
            raise ValueError(result.get("error","Three.js render failed"))
        self.last_metrics = {**result, "session_start":first_request}
        if first_request:
            self.last_metrics.update(self.startup)

    def __exit__(self, typ, value, traceback):
        try:
            if self.process:
                try:
                    self.process.stdin.close()
                except BrokenPipeError:
                    pass
                try:
                    self.process.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
                if self.reader:
                    self.reader.join(timeout=2)
                self.process.stdout.close()
        finally:
            if self.errors:
                self.errors.close()
            if self.temp:
                self.temp.cleanup()


def run(input_path, output, session=None, *, sample_frames=None):
    shot = json.loads(input_path.read_text(encoding="utf-8-sig"))
    backend = shot["backend"]
    if backend not in ("blender", "three"):
        raise ValueError(f"Unknown backend {backend}")
    d = dependencies()
    for key in ("node", "node_modules", "blender" if backend == "blender" else "chrome"):
        if not d[key]:
            raise RuntimeError(f"Missing {key}. Run renderer/render.py --doctor and see setup.")
    output.mkdir(parents=True, exist_ok=True)
    if next(output.iterdir(), None):
        raise ValueError(f"Frame directory must be empty: {output}")
    env = dict(os.environ, NODE_PATH=d["node_modules"])
    with tempfile.TemporaryDirectory(prefix="oddlaw-shot-", dir=output.parent) as work:
        root = Path(work)
        public = root / "public"
        public.mkdir()
        assets = {}
        for o in shot["objects"]:
            if o.get("kind") != "glb":
                continue
            src = (input_path.parent / o["asset"]).resolve(strict=True)
            if src not in assets:
                check_glb(src)
                dest = f"asset_{len(assets):04d}.glb"
                shutil.copyfile(src, public / dest)
                assets[src] = dest
            o["asset"] = assets[src]
        spec = root / "input.json"
        spec.write_text(json.dumps(shot), encoding="utf-8")
        compiled = public / "compiled.json"
        started = time.perf_counter()
        subprocess.run([d["node"], HERE / "compile.cjs", spec, compiled], check=True, env=env)
        if sample_frames is not None:
            indices = list(sample_frames)
            if not indices or indices != sorted(set(indices)) or indices[0] < 0 or indices[-1] >= shot["frames"]:
                raise ValueError("Choose increasing frame indices inside the shot")
            ir = json.loads(compiled.read_text(encoding="utf-8"))
            ir["cameras"] = [ir["cameras"][i] for i in indices]
            if ir.get("reveal_weights"):
                ir["reveal_weights"] = [ir["reveal_weights"][i] for i in indices]
            for obj in ir["objects"]:
                for key in ("poses", "mesh_frames"):
                    if len(obj.get(key, ())) > 1:
                        obj[key] = [obj[key][i] for i in indices]
            ir["frames"] = shot["frames"] = len(indices)
            compiled.write_text(json.dumps(ir, separators=(",", ":")), encoding="utf-8")
        compile_seconds = round(time.perf_counter()-started, 3)
        if backend == "three":
            if session is None:
                with ThreeSession(output.parent) as standalone:
                    standalone.render(public, output, shot, d, env)
            else:
                session.render(public, output, shot, d, env)
                session.last_metrics["compile_seconds"] = compile_seconds
        else:
            command = [d["blender"], "--background", "--factory-startup", "--disable-autoexec",
                       "--python-exit-code", "17", "--python", HERE / "blender_scene.py", "--", compiled, output]
            subprocess.run(command, check=True, env=env)
            if shot.get("reveal_window"):
                from PIL import Image
                weights = json.loads(compiled.read_text(encoding="utf-8")).get("reveal_weights", [])
                for index, weight in enumerate(weights):
                    if 0 < weight < 1:
                        previous = output / f"prior_{index:06d}.png"
                        current = output / f"frame_{index:06d}.png"
                        with Image.open(previous) as prior, Image.open(current) as target:
                            merged = Image.blend(prior.convert("RGB"), target.convert("RGB"), weight)
                        merged.save(current)
                        previous.unlink()
        for idx in range(shot["frames"]):
            frame = output / f"frame_{idx:06d}.png"
            if not frame.is_file() or not frame.stat().st_size:
                raise ValueError(f"Missing rendered frame {idx}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--doctor", action="store_true")
    parser.add_argument("scene", type=Path, nargs="?")
    parser.add_argument("output", type=Path, nargs="?")
    args = parser.parse_args()
    if args.doctor:
        tools = dependencies()
        print(json.dumps(tools, indent=2))
        return 0 if all(tools.values()) else 1
    if not args.scene or not args.output:
        parser.error("Provide SCENE_JSON OUTPUT_DIR")
    run(args.scene.resolve(), args.output.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
