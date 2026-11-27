"""Isolated optional Kokoro worker. Synthesize each beat into its assigned sample interval."""
import json
from pathlib import Path
import sys

import numpy as np
import onnxruntime
import soundfile as sf
from kokoro_onnx import Kokoro


def run(job_path, model_dir, wav):
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    cfg = job["audio"]
    fps = job["video"]["fps"]
    models = Path(model_dir)
    # Kokoro uses random noise during inference. Start each episode from the
    # same state so that a cover-only edit preserves audio and word timing.
    onnxruntime.set_seed(1729)
    engine = Kokoro(str(models/"kokoro-v1.0.onnx"), str(models/"voices-v1.0.bin"))
    sr = 24000
    elapsed = 0
    timings = []
    frames_by_shot = {}
    with sf.SoundFile(wav, "w", samplerate=sr, channels=1, subtype="PCM_16") as stream:
        for shot in job["shots"]:
            start = round(elapsed * sr / fps)
            samples = np.empty(0, dtype=np.float32)
            if "spoken" in shot:
                samples, rate = engine.create(shot["spoken"], voice=cfg.get("voice", "am_michael"),
                                              speed=cfg.get("speed", 1.06), lang=cfg.get("lang", "en-us"))
                samples = np.ravel(samples)
                active = np.flatnonzero(np.abs(samples) > .004)
                if rate != sr or not active.size:
                    raise ValueError(f"No usable narration at {sr} Hz in shot {shot['id']}")
                samples = samples[max(0, active[0]-720):active[-1]+721]
                timings.append({"shot":shot["id"], "start_sample":start, "speech_samples":int(samples.size)})
            needed = (samples.size * fps + sr - 1) // sr
            frames = shot["frames"]
            if frames == "auto":
                frames = max(shot.get("min_frames",1), needed + shot.get("tail_frames",0))
            elapsed += frames
            count = round(elapsed * sr / fps) - start
            if samples.size > count:
                raise ValueError(f"Shot {shot['id']} needs at least {needed} frames; allocated {frames}. "
                                 "Use frames: auto, extend the shot or shorten its line.")
            chunk = np.zeros(count, dtype=np.float32)
            chunk[:samples.size] = samples
            frames_by_shot[shot["id"]] = frames
            stream.write(chunk)
    Path(wav).with_suffix(".json").write_text(json.dumps({"sample_rate":sr,"segments":timings,"frames":frames_by_shot}),encoding="utf-8")


if __name__ == "__main__":
    run(*sys.argv[1:])
