"""Render continuous motion samples and measure shot boundaries on the real speech timeline."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.app import inspect_inputs
from core.media import binary
from core.planning import plan
from renderer.render import dependencies, run


def camera_samples(spec, deps):
    js = "const fs=require('fs');const {compile}=require('./renderer/compile.cjs');" \
         "console.log(JSON.stringify(compile(JSON.parse(fs.readFileSync(process.argv[1])),{skipMeshes:true}).cameras));"
    return json.loads(subprocess.check_output([deps["node"], "-e", js, spec], cwd=ROOT,
                      env={**os.environ, "NODE_PATH":deps["node_modules"]}))


def camera_steps(cameras):
    rotations = np.array([c["q"] for c in cameras])
    angles = np.degrees(2*np.arccos(np.clip(np.abs(np.sum(rotations[:-1]*rotations[1:],axis=1)),0,1)))
    if cameras[0]["projection"] == "perspective":
        distances = np.array([math.dist(c["p"],c["target"]) for c in cameras])
        fovs = np.radians([c["fov_y"] for c in cameras])
        heights = 2 * distances * np.tan(fovs/2)
    else:
        heights = np.array([c["span"] for c in cameras])
    assert np.all(heights > 0)
    magnification_change = np.abs(heights[:-1]/heights[1:] - 1)*100
    return float(angles.max(initial=0)), float(magnification_change.max(initial=0))


def review(recipe, output, long_reveal=False, motion_shot=None):
    deps = dependencies()
    size = (360, 640)
    output.mkdir(parents=True, exist_ok=True)
    joins = []
    motion_samples = {}
    cursor = 0
    mechanism_frame = None
    peak_angle_step = 0
    peak_zoom_step = 0
    last_pose = last_scene = None
    with tempfile.TemporaryDirectory(dir=output) as scratch:
        tmp = Path(scratch)
        result, _, _ = plan(recipe, tmp)
        doc, shots, *_ = inspect_inputs(recipe, result)
        assert doc["pipeline"] == "unified"
        if motion_shot is not None and motion_shot not in shots:
            raise ValueError(f"Unknown motion shot: {motion_shot}")
        fps = doc["video"]["fps"]
        sheet = Image.new("RGB", (4*180, math.ceil(len(shots)/4)*342), "#15212C")
        pen = ImageDraw.Draw(sheet)
        prelude = tmp / "prelude"
        prelude.mkdir()
        for n, (shot, source) in enumerate(shots.values()):
            assert source["pipeline"] == "unified" and source["backend"] == "blender"
            scene = {**source, "width": size[0], "height": size[1]}
            spec = tmp / "shot.json"
            spec.write_text(json.dumps(scene), encoding="utf-8")
            end = scene["frames"]-1
            mid = end//2
            samples = {0, mid, end}
            clip = []
            if n == 0 and long_reveal:
                samples.update(range(max(0, end-fps+1), end+1))
            if n == 1 or n == len(shots)-1 or shot["id"] == motion_shot:
                # Include the whole shell reveal or the fastest part of the return dolly.
                reveal = scene.get("reveal_window")
                if n == 1 and long_reveal:
                    first, stop = 0, end+1
                elif n == 1 and reveal:
                    first = max(0, math.floor(reveal[0]*end)-4)
                    stop = min(end+1, math.ceil(reveal[1]*end)+5)
                else:
                    first = max(0, mid-fps//2)
                    stop = min(end+1, first+fps+1)
                clip = list(range(first, stop))
                samples.update(clip)
            samples = sorted(samples)
            out = tmp / f"shot-{n}"
            print(f"{shot['id']} / {len(samples)} source frames", flush=True)
            run(spec, out, sample_frames=samples)
            def frame(i):
                return out / f"frame_{samples.index(i):06}.png"
            cameras = camera_samples(spec, deps)
            angle, zoom = camera_steps(cameras)
            peak_angle_step = max(peak_angle_step, angle)
            peak_zoom_step = max(peak_zoom_step, zoom)
            if last_pose is not None and not shot.get("camera_cut"):
                for key in ("p","target","q","fov_y","span"):
                    assert np.allclose(cameras[0][key],last_pose[key],rtol=0,atol=1e-9), (shot["id"],key)
                with Image.open(frame(0)) as pic:
                    diff = np.abs(np.asarray(pic.convert("RGB"),dtype=float) - last_scene)
                joins.append({"to":shot["id"], "mean_rgb_difference_8bit":round(float(diff.mean()),3)})
            last_pose = cameras[-1]
            with Image.open(frame(end)) as pic:
                last_scene = np.asarray(pic.convert("RGB"),dtype=float)
            with Image.open(frame(mid)) as pic:
                x,y=(n%4)*180,(n//4)*342
                sheet.paste(pic.resize((180,320),Image.Resampling.LANCZOS),(x,y))
                pen.text((x+4,y+322),shot["id"].replace("-"," "),fill="white")
            if n == 2:
                with Image.open(frame(mid)) as pic:
                    pic.convert("RGB").save(output/"mechanism.jpg", quality=96)
                mechanism_frame = cursor + mid
            if n == 0 and long_reveal:
                for j, i in enumerate(range(max(0,end-fps+1),end+1)):
                    os.link(frame(i), prelude/f"frame_{j:06}.png")
            if clip:
                title = "reveal" if n==1 else ("return" if n==len(shots)-1 else "motion")
                sequence = out
                offset = samples.index(clip[0])
                duration = len(clip)
                first_frame = cursor + clip[0]
                if n == 1 and long_reveal:
                    sequence = prelude
                    before = len(list(prelude.glob("frame_*.png")))
                    for j, i in enumerate(clip, start=before):
                        os.link(frame(i), prelude/f"frame_{j:06}.png")
                    offset, duration = 0, before+len(clip)
                    first_frame -= before
                motion_samples[title] = {"first_frame":first_frame, "frames":duration}
                subprocess.run([binary("ffmpeg"),"-v","error","-y","-framerate",str(fps),
                    "-start_number",str(offset),"-i",str(sequence/"frame_%06d.png"),
                    "-frames:v",str(duration),"-c:v","libx264","-crf","16","-pix_fmt","yuv420p",
                    "-movflags","+faststart",output/(title+".mp4")],check=True)
            cursor += scene["frames"]
    sheet.save(output/"shots.jpg",quality=93)
    report = {"episode":doc["episode"]["id"], "production_frames":sum(s["frames"] for s in doc["shots"]),
              "render_sample_size":size, "fps":fps, "continuous_camera_joins":len(joins), "motion_samples":motion_samples,
              "mechanism_frame":mechanism_frame,
              "largest_rotation_step_deg":round(peak_angle_step,4),
              "largest_magnification_step_percent":round(peak_zoom_step,4), "scene_joins":joins}
    (output/"review.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe",type=Path)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--long-reveal",action="store_true",help="Include the preceding second and the entire second shot in reveal.mp4.")
    parser.add_argument("--motion-shot",help="Also export one second of mechanism motion from the named interior shot.")
    args=parser.parse_args()
    review(args.recipe.resolve(),args.out.resolve(),args.long_reveal,args.motion_shot)
