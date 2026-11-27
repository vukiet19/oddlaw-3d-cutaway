"""Resolve speech-dependent shot timing before validating the final editorial timeline."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import yaml

from .media import PACKAGE, command, models_dir, tts_runtime
from .recipe import load_episode, read_yaml_with_presets, require


def plan(path, scratch):
    source = Path(path).read_bytes()
    checksum = hashlib.sha256(source).hexdigest()
    raw, _ = read_yaml_with_presets(path)
    automatic = isinstance(raw, dict) and isinstance(raw.get("shots"),list) and any(
        isinstance(s,dict) and s.get("frames") == "auto" for s in raw["shots"])
    if not automatic:
        return load_episode(path, document=raw), None, checksum
    provisional = deepcopy(raw)
    for shot in provisional["shots"]:
        if isinstance(shot,dict) and shot.get("frames") == "auto":
            require(shot.get("spoken") or shot.get("min_frames"),
                    "A silent auto-timed shot needs min_frames")
            # Only a validation placeholder. Never allocate or render this duration.
            shot["frames"] = 2**32
    load_episode(path, document=provisional)
    require(raw.get("audio",{}).get("mode") == "tts", "frames: auto requires audio.mode: tts")
    python, models = tts_runtime(), models_dir()
    require(python and models, "Automatic timing requires the local Kokoro model and runtime")
    job, wav = scratch/"script.json", scratch/"narration.wav"
    job.write_text(json.dumps(raw),encoding="utf-8")
    command([python, PACKAGE/"core/narrate.py", job, models, wav])
    measured = json.loads(wav.with_suffix(".json").read_text(encoding="utf-8"))["frames"]
    for shot in raw["shots"]:
        shot["frames"] = measured[shot["id"]]
    return load_episode(path, document=raw), wav, checksum
