"""Render the same camera and motion endpoints on both engines; compare silhouettes."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.app import inspect_inputs


def mask_and_rgb(path):
    with Image.open(path) as img:
        rgb = np.array(img.convert("RGB"), dtype=np.int16)
    corners = np.array([rgb[1, 1], rgb[-2, 1], rgb[1, -2], rgb[-2, -2]])
    bg = np.median(corners, axis=0)
    mask = np.max(np.abs(rgb-bg), axis=2) > 12
    return mask, rgb


def compare(left, right):
    a, pixels_a = mask_and_rgb(left)
    b, pixels_b = mask_and_rgb(right)
    union, overlap = a | b, a & b
    if np.any(a) and np.any(b):
        ay, ax = np.nonzero(a)
        by, bx = np.nonzero(b)
        offset = float(np.hypot(ax.mean()-bx.mean(), ay.mean()-by.mean()))
    else:
        offset = None
    return {
        "silhouette_iou": round(overlap.sum()/int(union.sum()), 4) if union.any() else None,
        "centroid_delta_px": round(offset, 3) if offset is not None else None,
        "mean_abs_rgb_difference_on_overlap_0_255": round(float(np.abs(pixels_a-pixels_b)[overlap].mean()), 2)
            if overlap.any() else None,
        "area_fraction_three": round(float(a.mean()), 4),
        "area_fraction_blender": round(float(b.mean()), 4),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("episode", type=Path)
    cli.add_argument("shot")
    cli.add_argument("--out", type=Path, required=True, help="Fresh directory for review files")
    cli.add_argument("--long-edge", type=int, default=640)
    cli.add_argument("--require-iou", type=float, help="Optional minimum silhouette overlap (0..1)")
    args = cli.parse_args()
    if args.long_edge < 128 or args.long_edge > 2048:
        cli.error("--long-edge must be 128–2048")
    if args.require_iou is not None and not 0 <= args.require_iou <= 1:
        cli.error("--require-iou must be 0–1")
    _, shots, *_ = inspect_inputs(args.episode)
    if args.shot not in shots or shots[args.shot][1] is None:
        cli.error("Select a 3D shot ID from the recipe")
    scene = shots[args.shot][1].copy()
    ratio = args.long_edge / max(scene["width"], scene["height"])
    for key in ("width", "height"):
        scene[key] = max(2, 2 * round(scene[key]*ratio/2))
    scene["frames"] = min(scene["frames"], 3)
    width, height = scene["width"], scene["height"]
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="oddlaw-parity-") as temp:
        work = Path(temp)
        for backend in ["three", "blender"]:
            scene["backend"] = backend
            recipe = work / f"{backend}.json"
            recipe.write_text(json.dumps(scene), encoding="utf-8")
            subprocess.run([sys.executable, str(ROOT/"renderer/render.py"), str(recipe), str(work/backend)], check=True)
        canvas = Image.new("RGB", (width*2, (height+24)*scene["frames"]), "#192326")
        draw = ImageDraw.Draw(canvas)
        result = []
        for i in range(scene["frames"]):
            frame = f"frame_{i:06d}.png"
            left, right = [work/backend/frame for backend in ("three", "blender")]
            phase = i/max(scene["frames"]-1, 1)
            result.append({"motion_phase": phase, **compare(left, right)})
            y = (height+24)*i
            for col, (path, name) in enumerate([(left, "Three.js"), (right, "Blender")]):
                with Image.open(path) as img:
                    canvas.paste(img.convert("RGB"), (col*width, y+24))
                draw.text((col*width+8,y+5), f"{name}  |  {args.shot}  |  {phase:.0%}", fill="white")
        canvas.save(args.out/"comparison.jpg", quality=93)
    report = {"shot": args.shot, "width": width, "height": height, "samples": result,
              "mask_method": "max RGB distance >12 from median of 4 corners in each raw frame"}
    (args.out/"comparison.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    if args.require_iou is not None and any(
        v["silhouette_iou"] is None or v["silhouette_iou"] < args.require_iou for v in result
    ):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
