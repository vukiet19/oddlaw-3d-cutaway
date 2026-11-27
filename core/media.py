import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from fractions import Fraction

from .recipe import require
from renderer.render import check_glb


PACKAGE = Path(__file__).resolve().parents[1]


def binary(name):
    override = os.environ.get("ODDLAW_" + name.upper())
    return shutil.which(override or name)


def command(cmd):
    proc = subprocess.run([str(s) for s in cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          encoding="utf-8", errors="replace")
    if proc.returncode:
        detail = (proc.stdout + "\n" + proc.stderr).strip()[-5000:]
        raise ValueError(f"{Path(cmd[0]).name} exited {proc.returncode}: {detail}")
    return proc.stdout


def info(path, count=False):
    exe = binary("ffprobe")
    require(exe, "FFprobe required on PATH or via ODDLAW_FFPROBE")
    return json.loads(command([exe, "-v","error", *(["-count_frames"] if count else []),
                               "-show_streams","-show_format","-of","json",path]))


def stream(media, kind):
    return next((s for s in media["streams"] if s["codec_type"] == kind), None)


def probe_clip(path, fmt, shot):
    media = info(path)
    v = stream(media, "video")
    require(v and (v["width"], v["height"]) == (fmt["width"],fmt["height"]), f"{shot['id']}: clip dimensions mismatch")
    require(all(Fraction(v[key]) == fmt["fps"] for key in ("avg_frame_rate","r_frame_rate")),
            f"{shot['id']}: clip must match constant {fmt['fps']} fps")
    count = v.get("nb_frames", "N/A")
    if count == "N/A":
        count = stream(info(path, True),"video").get("nb_read_frames",0)
    require(int(count) >= shot.get("start_frame",0)+shot["frames"], f"{shot['id']}: clip shorter than requested range")


def models_dir():
    candidates = [os.environ.get("ODDLAW_MODEL_DIR") or os.environ.get("ODDLAW_MODELS"), PACKAGE/"models"]
    return next((Path(p) for p in candidates if p and all((Path(p)/name).is_file() for name in
                ("kokoro-v1.0.onnx", "voices-v1.0.bin"))), None)


def tts_runtime():
    explicit = os.environ.get("ODDLAW_TTS_PYTHON")
    candidates = [explicit] if explicit else [sys.executable, PACKAGE/".venv/Scripts/python.exe"]
    for path in dict.fromkeys(str(s) for s in candidates if s):
        if Path(path).is_file():
            if Path(path).resolve() == Path(sys.executable).resolve():
                if all(importlib.util.find_spec(n) for n in ("kokoro_onnx","soundfile","numpy")):
                    return path
            elif subprocess.call([path,"-c","import kokoro_onnx,soundfile,numpy"],stderr=subprocess.DEVNULL) == 0:
                return path
    return None


def check_sources(doc, shots, assets, audio_path):
    fmt = doc["video"]
    duration = sum(s["frames"] for s in doc["shots"]) / fmt["fps"]
    checked = set()
    for obj in doc["scene"]["objects"]:
        if obj["kind"] != "glb":
            continue
        asset_id = obj["asset"]
        p = assets[asset_id]
        if p not in checked:
            try:
                check_glb(p)
            except (ValueError, OSError, KeyError, TypeError) as exc:
                raise ValueError(f"scene.objects.{obj['id']} uses asset {asset_id}: {exc}") from exc
            checked.add(p)
    for shot, _ in shots.values():
        if shot["backend"] == "clip":
            probe_clip(assets[shot["clip"]], fmt, shot)
    cfg = doc.get("audio", {"mode":"silent"})
    if audio_path:
        media = info(audio_path)
        a = stream(media,"audio")
        require(a, "audio.file contains no audio track")
        actual = float(a.get("duration") or media["format"]["duration"])
        require(actual <= duration + .5/fmt["fps"], f"audio.file is {actual:.3f}s, exceeds {duration:.3f}s timeline")
    for stem in cfg.get("mix", []):
        require(stream(info(assets[stem["asset"]]), "audio"), "Missing audio track in " + stem["asset"])
    if cfg["mode"] == "tts":
        require(models_dir() and tts_runtime(), "TTS needs Kokoro models and a Python with kokoro_onnx + soundfile")


def mix_audio(doc, assets, audio_path, work):
    fps = doc["video"]["fps"]
    cfg = doc.get("audio", {"mode":"silent"})
    duration = sum(s["frames"] for s in doc["shots"]) / fps
    if cfg["mode"] == "tts" and not (work/"narration.wav").is_file():
        job = work/"tts_job.json"
        job.write_text(json.dumps(doc),encoding="utf-8")
        audio_path = work/"narration.wav"
        command([tts_runtime(),PACKAGE/"core/narrate.py",job,models_dir(),audio_path])
    if cfg["mode"] == "tts":
        audio_path = work/"narration.wav"
    exe = binary("ffmpeg")
    cmd = [exe,"-nostdin","-v","error","-y"]
    if audio_path:
        cmd += ["-i",audio_path]
    else:
        cmd += ["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
    filters = [f"[0:a:0]aresample=48000,apad,atrim=duration={duration:.9f},asetpts=PTS-STARTPTS[bed]"]
    stems = cfg.get("mix",[])
    layers = ["[bed]"]
    for i, stem in enumerate(stems,1):
        cmd += ["-i",assets[stem["asset"]]]
        delay = round(stem.get("start_frame",0)*48000/fps)
        gain = stem.get("gain_db",0)
        filters.append(f"[{i}:a:0]aresample=48000,asetpts=PTS-STARTPTS,volume={gain}dB,"
                       f"adelay={delay}S:all=1[s{i}]")
        layers.append(f"[s{i}]")
    if stems:
        filters.append("".join(layers)+f"amix=inputs={len(layers)}:duration=first:normalize=0,"
                       "alimiter=limit=0.95:level=0:latency=1[mix]")
    out = work/"mix.wav"
    command(cmd + ["-filter_complex",";".join(filters),"-map","[mix]" if stems else "[bed]",
                   "-ac","2","-ar","48000","-c:a","pcm_s16le",out])
    return out
