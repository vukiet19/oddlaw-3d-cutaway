"""Run an episode as one isolated transaction, verify both outputs, then expose the finished folder."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

from PIL import Image
import yaml
from renderer.render import ThreeSession, dependencies, run as render_shot

from .layout import card, font_path, overlay, overlay_parts, render_callouts
from .timed_captions import read_track
from .media import PACKAGE, binary, check_sources, command, info, mix_audio, models_dir, stream, tts_runtime
from .recipe import load_episode, read_yaml_with_presets, require
from . import shot_cache
from .review import contact_sheet
from .planning import plan
VERSION = (PACKAGE/"VERSION").read_text(encoding="utf-8").strip()


def project_shot_callouts(resolved, callouts):
    """Project shot-level 3D callout targets into deliverable 2D screen coordinates via compile.cjs."""
    if not callouts or resolved is None:
        return None
    deps = dependencies()
    require(deps["node"] and deps["node_modules"], "Callout projection requires Node and renderer dependencies")
    env = dict(os.environ, NODE_PATH=deps["node_modules"])
    with tempfile.TemporaryDirectory(prefix="oddlaw-callouts-") as tmp:
        root = Path(tmp)
        spec, out = root / "in.json", root / "out.json"
        dump(spec, {"scene": resolved, "callouts": callouts})
        subprocess.run([deps["node"], PACKAGE / "renderer/compile.cjs", "--project", spec, out], check=True, env=env)
        tracks = json.loads(out.read_text(encoding="utf-8"))["tracks"]
    per_frame = []
    for f in range(resolved["frames"]):
        per_frame.append([
            {"text": t["text"], "box_at": t["box_at"], **t["frames"][f]}
            for t in tracks
        ])
    return per_frame


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path):
    with path.open("rb") as handle:
        h = hashlib.sha256()
        for chunk in iter(lambda:handle.read(1024*1024), b""):
            h.update(chunk)
        return h.hexdigest()


def production_tools(timeline, audio_mode):
    """Record the implementation and dependencies actually selected for this run."""
    backends = {step["backend"] for step in timeline}
    result = {"python":sys.version.split()[0], "pillow":importlib.metadata.version("Pillow"),
              "pyyaml":importlib.metadata.version("PyYAML"),
              "ffmpeg":command([binary("ffmpeg"),"-version"]).splitlines()[0]}
    files = [PACKAGE/"playbook.py",*sorted((PACKAGE/"core").glob("*.py"))]
    if backends.intersection(("three","blender")):
        deps = dependencies()
        result["node"]=command([deps["node"],"--version"]).strip()
        versions = {}
        for package in ("three","three-bvh-csg","three-mesh-bvh","remotion","@remotion/renderer"):
            desc = Path(deps["node_modules"])/package/"package.json"
            versions[package] = json.loads(desc.read_text(encoding="utf-8"))["version"]
        result["node_packages"] = versions
        files.extend(p for p in sorted((PACKAGE/"renderer").iterdir()) if p.is_file() and
                     p.suffix in (".py",".cjs",".jsx",".json"))
        if "blender" in backends:
            result["blender"]=command([deps["blender"],"--version"]).splitlines()[0]
        if "three" in backends:
            result["chrome_executable_sha256"]=digest(Path(deps["chrome"]))
    if audio_mode == "tts":
        result["kokoro_onnx"]=command([tts_runtime(),"-c",
            "import importlib.metadata as m;print(m.version('kokoro-onnx'))"]).strip()
        result["model_sha256"]={name:digest(models_dir()/name) for name in ("kokoro-v1.0.onnx","voices-v1.0.bin")}
    result["implementation_sha256"]={p.relative_to(PACKAGE).as_posix():digest(p) for p in files}
    return result


def inspect_inputs(yaml_path, result=None):
    if result is None:
        with tempfile.TemporaryDirectory(prefix="oddlaw-plan-") as tmp:
            result, _, _ = plan(yaml_path,Path(tmp))
    doc, shots, assets, refs, audio_path = result
    check_sources(doc, shots, assets, audio_path)
    if str(doc.get("captions", "")).startswith("auto"):
        from asset_lab.align_narration import resolve_whisper_language, resolve_whisper_model
        resolve_whisper_model(resolve_whisper_language(doc))
    size = doc["video"]["width"], doc["video"]["height"]
    theme = doc.get("theme")
    track = read_track(doc,assets)
    for shot, resolved in shots.values():
        projected = project_shot_callouts(resolved, shot.get("callouts"))
        sample_callouts = None
        if projected:
            n = len(projected)
            sample_callouts = projected[min(n - 1, n // 2)]
        overlay(size, {**shot,"caption":None} if track else shot, theme=theme, assets=assets,
                callout_frame=sample_callouts)
        if projected and n > 1:
            for idx in (0, n - 1):
                overlay(size, {**shot,"caption":None} if track else shot, theme=theme, assets=assets,
                        callout_frame=projected[idx])
    if track:
        for chunk in track.chunks:
            overlay(size, {"caption":chunk["text"]}, theme=theme, assets=assets)
    overlay(size, {"thumbnail":doc["thumbnail"]["title"]}, theme=theme, assets=assets, is_thumbnail=True)
    return result


def doctor():
    tools = {name:binary(name) for name in ("ffmpeg","ffprobe")}
    renderer = PACKAGE/"renderer/render.py"
    backends = subprocess.run([sys.executable,str(renderer),"--doctor"],capture_output=True,
                              encoding="utf-8",errors="replace")
    try:
        report = json.loads(backends.stdout)
    except ValueError:
        report = (backends.stdout + backends.stderr).strip()
    print(json.dumps({"engine":VERSION,"python":sys.executable, "media":tools, "font":font_path(),
                      "renderers":report,"optional_tts":{"python":tts_runtime(), "models":str(models_dir() or "")}},
                     indent=2,ensure_ascii=True))
    return int(not all(tools.values()) or backends.returncode != 0)


def make_frames(shot, resolved, assets, work, fmt, session):
    directory = work/"frames"
    directory.mkdir()
    if resolved is None:
        first = shot.get("start_frame", 0)
        command([binary("ffmpeg"),"-nostdin","-v","error","-y","-i",assets[shot["clip"]],"-map","0:v:0",
                 "-vf",f"trim=start_frame={first}:end_frame={first+shot['frames']},setpts=PTS-STARTPTS",
                 "-fps_mode","passthrough","-start_number","0",directory/"frame_%06d.png"])
    else:
        cache_root = os.environ.get("ODDLAW_SHOT_CACHE")
        archive = shot_cache.cache_path(cache_root, resolved) if cache_root else None
        if archive and shot_cache.restore(archive, directory, shot["frames"]):
            print(f"Reused 3D frames: {shot['id']}", flush=True)
            return directory, {"shot_cache_hit":True}
        scene = work/"scene.json"
        dump(scene,resolved)
        render_shot(scene,directory,session=session)
        if archive and archive == shot_cache.cache_path(cache_root, resolved):
            shot_cache.store(archive, directory, shot["frames"])
    require(sum(1 for _ in directory.glob("frame_*.png")) == shot["frames"],
            shot["id"] + ": renderer frame count mismatch")
    metrics = dict(session.last_metrics) if shot["backend"] == "three" else {}
    return directory, {"shot_cache_hit":False, **metrics}


def export(doc, shots, assets, mixed, stage, work, track):
    fmt = doc["video"]
    size = fmt["width"],fmt["height"]
    thumb = doc["thumbnail"]
    theme = doc.get("theme")
    timeline = []
    cursor = 0
    log = work/"encode.log"
    ffargs = [binary("ffmpeg"),"-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24",
              "-video_size",f"{size[0]}x{size[1]}","-framerate",str(fmt["fps"]),"-i","pipe:0","-i",str(mixed),
              "-map","0:v:0","-map","1:a:0","-vf","scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
              "-c:v","libx264","-preset","veryfast","-crf","17","-colorspace","bt709","-color_primaries","bt709",
              "-color_trc","bt709","-color_range","tv","-c:a","aac","-b:a","192k","-movflags","+faststart",str(stage/"final.mp4")]
    with ThreeSession(work) as session, log.open("wb") as errors, subprocess.Popen(ffargs,stdin=subprocess.PIPE,stderr=errors) as encoder:
        try:
            for shot, resolved in shots.values():
                started = time.perf_counter()
                print(f"Rendering {shot['id']} ({shot['backend']}, {shot['frames']} frames)", flush=True)
                frames, render_metrics = make_frames(shot,resolved,assets,work,fmt,session)
                projected_callouts = project_shot_callouts(resolved, shot.get("callouts"))
                layer, occupied = overlay_parts(size, {**shot,"caption":None} if track else shot,
                                                theme=theme, assets=assets)
                bbox = layer.getbbox()
                if bbox:
                    region = layer.crop(bbox)
                last_state = None
                caption_region = None
                caption_box = None
                for index in range(shot["frames"]):
                    file = frames/f"frame_{index:06}.png"
                    with Image.open(file) as pic:
                        require(pic.size == size, f"{shot['id']}/{index}: incorrect frame size")
                        image = pic.convert("RGB")
                    if shot["id"] == thumb["shot"] and index == thumb["frame"]:
                        cover = image.copy()
                        title = overlay(size, {"thumbnail":thumb["title"]}, theme=theme, assets=assets,
                                        is_thumbnail=True)
                        cover.paste(title, (0,0), title)
                        cover.save(stage/"thumbnail.jpg",quality=94,subsampling=0,optimize=True)
                    if bbox:
                        image.paste(region,bbox,region)
                    if track:
                        state = track.at((cursor+index)/fmt["fps"])
                        if state != last_state:
                            caption_region = None
                            if state is not None:
                                chunk_id, word = state
                                timed = Image.new("RGBA",size)
                                card(timed, track.chunks[chunk_id]["text"], "caption", active_word=word,
                                     theme=theme, assets=assets, reserved=occupied)
                                caption_box = timed.getbbox()
                                caption_region = timed.crop(caption_box)
                            last_state = state
                        if caption_region is not None:
                            image.paste(caption_region,caption_box,caption_region)
                    if projected_callouts:
                        c_layer = Image.new("RGBA", size)
                        callout_occupied = [*occupied, caption_box] if caption_region is not None else occupied
                        render_callouts(c_layer, projected_callouts[index], theme=theme, assets=assets,
                                        occupied=callout_occupied)
                        c_box = c_layer.getbbox()
                        if c_box:
                            callout_region = c_layer.crop(c_box)
                            image.paste(callout_region, c_box, callout_region)
                    encoder.stdin.write(image.tobytes())
                shutil.rmtree(frames)
                timeline.append({"shot":shot["id"],"backend":shot["backend"],"first_frame":cursor,
                                 "frames":shot["frames"], "render_and_composite_seconds":round(time.perf_counter()-started,3),
                                 "reference_ids":shot.get("reference_ids",[]),"renderer_metrics":render_metrics})
                cursor += shot["frames"]
            encoder.stdin.close()
            require(encoder.wait() == 0, "Encoding failed: " + log.read_text(errors="replace"))
        except BaseException:
            encoder.kill()
            encoder.wait()
            if log.stat().st_size:
                print(log.read_text(errors="replace")[-2000:], file=sys.stderr)
            raise
    return timeline


def verify(stage, fmt, frames):
    media = info(stage/"final.mp4",True)
    v, a = stream(media,"video"), stream(media,"audio")
    require(v and a and v["codec_name"] == "h264" and a["codec_name"] == "aac","Unexpected deliverable codecs")
    require((v["width"],v["height"]) == (fmt["width"],fmt["height"]), "Final dimensions mismatch")
    require(int(v["nb_read_frames"]) == frames and Fraction(v["avg_frame_rate"]) == fmt["fps"], "Final timing mismatch")
    require(abs(float(a["duration"]) - frames/fmt["fps"]) < max(.025,1/fmt["fps"]), "Audio timeline mismatch")
    command([binary("ffmpeg"),"-nostdin","-v","error","-xerror","-i",stage/"final.mp4","-f","null","-"])
    with Image.open(stage/"thumbnail.jpg") as cover:
        require(cover.format == "JPEG" and cover.size == (fmt["width"],fmt["height"]),"Invalid thumbnail")
        cover.verify()
    return {"decoded_frames":frames,"fps":fmt["fps"],"size":[v["width"],v["height"]],
            "audio_seconds":float(a["duration"]), "video_seconds":float(v["duration"]),
            "video_codec":v["codec_name"],"pixel_format":v["pix_fmt"],"audio_codec":a["codec_name"]}


def build(path, result, out, prepared_wav, recipe_hash, request_started=None, planning_seconds=None):
    doc, shots, assets, refs, audio_path = result
    _, presets = read_yaml_with_presets(path)
    exe = binary("ffmpeg")
    require(exe and binary("ffprobe"), "FFmpeg + FFprobe are required")
    dest = out / doc["episode"]["id"]
    dest.mkdir(parents=True,exist_ok=True)
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:10]
    stage = Path(tempfile.mkdtemp(prefix=".working-",dir=dest))
    try:
        work = stage/"work"
        work.mkdir()
        sources = {"yaml":path, **{f"preset.{i}":p for i, p in enumerate(presets)},
                   **{"asset."+k:p for k,p in assets.items()}, **{"reference."+k:p for k,p in refs.items()}}
        if audio_path:
            sources["audio.file"] = audio_path
        hashes = {k:digest(p) for k,p in sources.items()}
        snapshot = stage/"episode.yaml"
        shutil.copyfile(path,snapshot)
        require(digest(snapshot)==hashes["yaml"]==recipe_hash, "Recipe changed during validation, retry")
        started = time.perf_counter()
        if prepared_wav:
            for ext in (".wav",".json"):
                shutil.copyfile(prepared_wav.with_suffix(ext), work/("narration"+ext))
        mixed = mix_audio(doc,assets,audio_path,work)
        track = read_track(doc,assets)
        if str(doc.get("captions", "")).startswith("auto"):
            from asset_lab.align_narration import align, resolve_whisper_language, resolve_whisper_model
            lang = resolve_whisper_language(doc)
            model = resolve_whisper_model(lang)
            payload = align(doc, audio_path or work/"narration.wav", model, lang=lang)
            dump(stage/"captions.json", payload)
            track = read_track({**doc,"captions_asset":"generated"},{"generated":stage/"captions.json"})
        timeline = export(doc,shots,assets,mixed,stage,work,track)
        technical = verify(stage,doc["video"],sum(s["frames"] for s in doc["shots"]))
        technical["contact_sheet_frames"] = contact_sheet(
            stage,work,timeline,doc["video"],safe_zone=doc.get("theme",{}).get("safe_zone")
        )
        require(all(digest(p)==hashes[k] for k,p in sources.items()), "Source changed during render, retry")
        active_font = Path(font_path(doc.get("theme"), assets))
        manifest = {"engine":"OddLaw 3D Cutaway Playbook", "version":VERSION,"episode":doc["episode"],
                    "run":run,"duration_seconds":technical["video_seconds"],"elapsed_seconds":round(time.perf_counter()-started,3),
                    "inputs":{k:{"path":os.path.relpath(p, path.parent),"sha256":hashes[k]} for k,p in sources.items()},
                    "timeline":timeline, "audio":doc.get("audio",{"mode":"silent"}), "thumbnail":doc["thumbnail"],
                    "font":{"name":active_font.name,"sha256":digest(active_font)},
                    "technical_qa":technical,"outputs":{name:{"sha256":digest(stage/name),"bytes":(stage/name).stat().st_size}
                                                         for name in ("final.mp4","thumbnail.jpg","qa_contact.jpg")}}
        if doc.get("pipeline") == "unified":
            manifest["pipeline"] = {"mode": "unified", "scene_and_motion": "Three.js",
                                    "shading_and_image": "Blender EEVEE", "color_transform": "Standard"}
        if "theme" in doc:
            manifest["theme"] = doc["theme"]
        if (work/"narration.json").exists():
            manifest["narration_timing"]=json.loads((work/"narration.json").read_text(encoding="utf-8"))
        if "captions_asset" in doc:
            manifest["captions_asset"] = doc["captions_asset"]
        manifest["tools"] = production_tools(timeline,doc.get("audio",{}).get("mode","silent"))
        if (stage/"captions.json").is_file():
            track_file = stage/"captions.json"
            manifest["outputs"]["captions.json"] = {"bytes":track_file.stat().st_size,"sha256":digest(track_file)}
            manifest["caption_alignment"] = payload["alignment"]
            manifest["tools"]["faster_whisper"] = importlib.metadata.version("faster-whisper")
            manifest["tools"]["alignment_model_sha256"] = digest(model/"model.bin")
            manifest["tools"]["implementation_sha256"].update({
                "asset_lab/"+name:digest(PACKAGE/"asset_lab"/name) for name in ("word_alignment.py","align_narration.py")
            })
        if request_started is not None:
            manifest["timing"] = {"plan_and_validate_seconds":planning_seconds,
                                  "through_verification_seconds":round(time.perf_counter()-request_started,3)}
        dump(stage/"manifest.json",manifest)
        shutil.rmtree(work)
        final = dest/run
        stage.rename(final)
        return final
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main():
    parser = argparse.ArgumentParser(description="OddLaw 3D Cutaway Playbook v1")
    parser.add_argument("--version",action="version",version=VERSION)
    subs = parser.add_subparsers(dest="cmd",required=True)
    subs.add_parser("doctor",help="Report available local runtimes")
    for name in ("validate","render"):
        sub = subs.add_parser(name)
        sub.add_argument("episode",type=Path)
        if name == "render":
            sub.add_argument("--out",type=Path,help="Output root (default: build next to YAML)")
            sub.add_argument("--cache",type=Path,help="Opt-in persistent directory for lossless 3D shot reuse")
    args = parser.parse_args()
    try:
        if args.cmd == "doctor":
            return doctor()
        request_started = time.perf_counter()
        path = args.episode.resolve()
        with tempfile.TemporaryDirectory(prefix="oddlaw-plan-") as scratch:
            result, wav, checksum = plan(path,Path(scratch))
            inspect_inputs(path,result)
            planning_seconds = round(time.perf_counter()-request_started,3)
            if args.cmd == "render":
                if args.cache:
                    os.environ["ODDLAW_SHOT_CACHE"] = str(args.cache.resolve())
                print(build(path,result,(args.out or path.parent/"build").resolve(),wav,checksum,
                            request_started,planning_seconds))
            else:
                doc = result[0]
                shots = doc["shots"]
                print(json.dumps({"valid":True,"episode":doc["episode"]["id"],"shots":dict(Counter(s["backend"] for s in shots)),
                                  "frames":sum(s["frames"] for s in shots),"fps":doc["video"]["fps"],
                                  "shot_frames":{s["id"]:s["frames"] for s in shots},"mix":doc.get("audio",{}).get("mix",[])}))
        return 0
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError, yaml.YAMLError, KeyError, RecursionError, TypeError, OverflowError, ZeroDivisionError) as exc:
        print(f"ERROR: {exc}",file=sys.stderr)
        return 1
