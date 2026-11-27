"""Re-export the pilot with a new cover and compare its pictures, sound and subtitles."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.app import digest
from core.media import binary


def decoded_hash(folder, stream):
    args = [binary("ffmpeg"), "-v", "error", "-i", folder/"final.mp4", "-map", stream,
            "-f", "hash", "-hash", "sha256", "-"]
    return subprocess.check_output(args, text=True).strip()


def verify(master, cache):
    with tempfile.TemporaryDirectory(prefix="oddlaw-cover-review-") as tmp:
        work = Path(tmp)
        shutil.copytree(ROOT/"examples/butterfly_valve", work/"episode")
        recipe = work/"episode/episode-v1.1.yaml"
        doc = yaml.safe_load(recipe.read_text(encoding="utf-8"))
        doc["thumbnail"]["title"] = "Inside the butterfly valve"
        recipe.write_text(yaml.safe_dump(doc), encoding="utf-8")
        subprocess.run([sys.executable, ROOT/"playbook.py", "render", recipe, "--cache", cache,
                        "--out", work/"exports"], check=True)
        result, = (work/"exports").glob("*/*/manifest.json")
        fresh = result.parent
        manifest = json.loads(result.read_text(encoding="utf-8"))
        return {
            "change":"thumbnail title only",
            "shot_cache_hits":[s["shot"] for s in manifest["timeline"] if s["renderer_metrics"]["shot_cache_hit"]],
            "frames":manifest["technical_qa"]["decoded_frames"],
            "thumbnail_changed":digest(fresh/"thumbnail.jpg") != digest(master/"thumbnail.jpg"),
            "video_bytes_identical":digest(fresh/"final.mp4") == digest(master/"final.mp4"),
            "decoded_picture_identical":decoded_hash(fresh,"0:v") == decoded_hash(master,"0:v"),
            "decoded_audio_identical":decoded_hash(fresh,"0:a") == decoded_hash(master,"0:a"),
            "subtitle_track_identical":digest(fresh/"captions.json") == digest(master/"captions.json"),
            "seconds":manifest["timing"]["through_verification_seconds"],
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = verify(args.master, args.cache)
    args.report.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(report)
    expected = json.loads((args.master/"manifest.json").read_text(encoding="utf-8"))
    assert report["frames"] == expected["technical_qa"]["decoded_frames"]
    assert report["shot_cache_hits"] == [s["shot"] for s in expected["timeline"]]
    assert all(report[key] for key in ("thumbnail_changed", "decoded_picture_identical",
                                       "decoded_audio_identical", "subtitle_track_identical"))
