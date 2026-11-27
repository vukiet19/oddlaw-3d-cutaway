"""Compare raw Three.js frames for the same two 1080p shots on this workstation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from PIL import Image, ImageChops

PACKAGE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PACKAGE))
from core.recipe import load_episode
from renderer.render import ThreeSession, dependencies, run


def frame_parity(source, other):
    names = sorted(p.name for p in source.glob("frame_*.png"))
    assert len(names) == 72 and names == sorted(p.name for p in other.glob("frame_*.png"))
    exact, peak = 0, 0
    for name in names:
        with Image.open(source/name) as left, Image.open(other/name) as right:
            delta = ImageChops.difference(left.convert("RGB"),right.convert("RGB"))
            exact += delta.getbbox() is None
            peak = max(peak, *(channel[1] for channel in delta.getextrema()))
    return {"frames": len(names), "pixel_identical": exact, "max_channel_delta": peak}


def measure(work, legacy):
    shots = load_episode(PACKAGE/"examples/butterfly_valve/episode.yaml")[1]
    three_shots = {key: scene for key, (_,scene) in shots.items() if scene and scene["backend"]=="three"}
    results = {"dimensions": [1080,1920], "shots": list(three_shots),
               "runtime": dependencies(), "timing_scope":"raw uncompressed PNG shot render; no media compositing, TTS or shot cache"}
    os.environ["ODDLAW_BUNDLE_CACHE"] = str(work/"bundle")
    os.environ["ODDLAW_NODE_MODULES"] = dependencies()["node_modules"]
    for key, scene in three_shots.items():
        assert (scene["width"],scene["height"],scene["frames"]) == (1080,1920,72)
        (work/f"{key}.json").write_text(json.dumps(scene),encoding="utf-8")
    for mode in ("v1.0","v1.1_cold","v1.1_warm"):
        out = work/mode
        out.mkdir()
        moments = []
        start = perf_counter()
        with ThreeSession(out) as session:
            for key in three_shots:
                then = perf_counter()
                spec, frames = work/f"{key}.json", out/key
                if mode == "v1.0":
                    with (out/f"{key}.log").open("wb") as log:
                        subprocess.run([sys.executable,legacy/"render.py",spec,frames],
                                       check=True,stdout=log,stderr=subprocess.STDOUT)
                    stats = {"concurrency":1}
                else:
                    run(spec,frames,session)
                    stats = session.last_metrics.copy()
                moments.append({"shot":key,"wall_seconds":round(perf_counter()-then,3),**stats})
        results[mode] = {"wall_seconds":round(perf_counter()-start,3),"stages":moments}
        print(mode,results[mode],flush=True)
    results["parity"] = {mode:{key:frame_parity(work/"v1.0"/key,work/mode/key) for key in three_shots}
                         for mode in ("v1.1_cold","v1.1_warm")}
    results["sources_sha256"] = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (PACKAGE/"renderer").iterdir()
                                 if p.suffix in {".cjs",".jsx",".py"}}
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy-renderer",type=Path,default=Path(__file__).parent/"baseline-v1.0")
    parser.add_argument("--report",type=Path,required=True)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="oddlaw-perf11-") as tmp:
        result = measure(Path(tmp),args.legacy_renderer.resolve())
    args.report.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
