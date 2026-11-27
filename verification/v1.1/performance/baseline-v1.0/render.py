"""Render one validated shot to an empty directory. Blender and Three share a compiled scene."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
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
    candidates = [HERE / "node_modules", HERE.parents[1] / "studio/remotion/node_modules"]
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


def run(input_path, output):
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
        subprocess.run([d["node"], HERE / "compile.cjs", spec, compiled], check=True, env=env)
        if backend == "three":
            command = [d["node"], HERE / "render_three.cjs", public, output, d["chrome"]]
        else:
            command = [d["blender"], "--background", "--factory-startup", "--disable-autoexec",
                       "--python-exit-code", "17", "--python", HERE / "blender_scene.py", "--", compiled, output]
        subprocess.run(command, check=True, env=env)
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
