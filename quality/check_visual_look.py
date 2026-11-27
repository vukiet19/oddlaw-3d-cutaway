"""Compare lighting and ink controls on a fixed, shared, real GLB studio shot."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.recipe import load_episode
from renderer.render import ThreeSession, run


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    _, shots, *_ = load_episode(ROOT/"examples/butterfly_valve/episode.yaml")
    spec = deepcopy(shots["quarter-turn"][1])
    spec.update(width=448,height=336,frames=1)
    spec["background"] = "#263842"
    spec["camera"] = {"projection":"perspective","position":[4.5,2.4,4.8],"target":[0,.08,0],"fov_y":30}
    spec["materials"].update(floor={"color":"#ABB9BC","roughness":.9},
                             cover={"color":"#85CFE4","opacity":.24})
    spec["objects"].extend([
        {"id":"plinth","kind":"box","size":[4.4,.24,2.85],"position":[0,-1.15,0],"material":"floor"},
        {"id":"guard","kind":"box","size":[.075,1.22,1.27],"position":[1.4,-.30,-.1],"material":"cover"},
    ])
    looks = {"plain":{"outline_px":0}, "ink":{"outline_px":3},
             "shadow":{"shadows":True,"outline_px":0}, "ao":{"ao":True,"outline_px":0},
             "combined":{"ao":True,"shadows":True,"outline_px":3}}
    images = {}
    stats = {}
    with TemporaryDirectory(prefix="oddlaw-visual-test-") as scratch, ThreeSession(scratch) as session:
        tmp = Path(scratch)
        for backend in ("three","blender"):
            for name, look in looks.items():
                scene = {**spec,"backend":backend,"look":look}
                file = tmp/"shot.json"
                file.write_text(json.dumps(scene),encoding="utf-8")
                folder = tmp/f"{backend}-{name}"
                run(file,folder,session=session)
                with Image.open(folder/"frame_000000.png") as im:
                    images[backend,name] = im.convert("RGB")
            ref = np.array(images[backend,"plain"],dtype=np.int16)
            stats[backend] = {}
            for name in looks:
                x = np.abs(np.array(images[backend,name],dtype=np.int16) - ref)
                stats[backend][name] = {"changed_px_over_3":int((x.max(axis=2)>3).sum()),
                                        "mean_abs_rgb":round(float(x.mean()),3)}
    w,h = images["three","plain"].size
    board = Image.new("RGB",(w*2,(h+24)*len(looks)),"#1A262B")
    d = ImageDraw.Draw(board)
    for row,name in enumerate(looks):
        y=row*(h+24)
        for col,backend in enumerate(("three","blender")):
            board.paste(images[backend,name],(col*w,y+24))
            d.text((col*w+8,y+5),f"{backend}   /   {name}",fill="white")
    board.save(args.out/"look-board.jpg",quality=93)
    (args.out/"look-metrics.json").write_text(json.dumps(stats,indent=2),encoding="utf-8")
    print(json.dumps(stats,indent=2))
    if any(stats[backend][name]["changed_px_over_3"] == 0 for backend in stats for name in ("ao","ink","shadow")):
        raise ValueError("A requested visual control produced no measurable pixel changes on this shot.")


if __name__ == "__main__":
    main()
