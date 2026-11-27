"""Exercise speech sizing, relative sound cues, pose continuity and caption coverage."""
from copy import deepcopy
from pathlib import Path
import shutil
import sys
import tempfile
import yaml
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.layout import card
from core.planning import plan
from core.recipe import load_episode


def main():
    base = ROOT/"examples/butterfly_valve/episode-v1.1.yaml"
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        recipe = yaml.safe_load(base.read_text(encoding="utf-8"))
        # Keep the exact same scene and asset IDs for both versions of the script.
        for d in ("assets","references"):
            shutil.copytree(base.parent/d, folder/d)
        cues = []
        for i in range(2):
            job = folder/f"job-{i}"
            job.mkdir()
            if i:
                recipe["shots"][0]["spoken"] += " Watch the copper disc as it presses against the seat."
            f = folder/"episode.yaml"
            f.write_text(yaml.safe_dump(recipe),encoding="utf-8")
            (doc, shots, *_), wav, _ = plan(f,job)
            durations = [s["frames"] for s in doc["shots"]]
            cue = doc["audio"]["mix"][0]["start_frame"]
            assert cue == sum(durations[:2]) and wav.is_file()
            cues.append(cue)
            assembly = next(o for o in shots["open"][1]["objects"] if o["id"]=="rotating-assembly")
            assert assembly["rotation"] == [0,90,0] and "motion" not in assembly
            assert doc["scene"]["camera"]["projection"] == "perspective"
        assert cues[1] > cues[0]
        print("Relative cue after lengthening shot 1:", cues)
        # Check a longer edit with real speech, including its final absolute cue.
        long_edit = deepcopy(recipe)
        for index in range(3, 24):
            shot = deepcopy(recipe["shots"][-1])
            shot.update(id=f"beat-{index+1}", backend="blender" if index % 2 else "three")
            shot.pop("overrides")
            long_edit["shots"].append(shot)
        long_edit["audio"]["mix"] = [
            {"asset":"click","shot":shot["id"],"offset_frames":1} for shot in long_edit["shots"]]
        f.write_text(yaml.safe_dump(long_edit),encoding="utf-8")
        long_work = folder/"long"
        long_work.mkdir()
        (long_doc, resolved, *_), _, _ = plan(f,long_work)
        cursor = 0
        for shot, cue in zip(long_doc["shots"],long_doc["audio"]["mix"],strict=True):
            assert cue["start_frame"] == cursor + 1
            cursor += shot["frames"]
        final_parts = resolved["beat-24"][1]["objects"]
        assert next(o["rotation"] for o in final_parts if o["id"]=="rotating-assembly") == [0,90,0]
        print(f"Verified 24 auto-timed shots and 24 sound cues across {cursor} frames; final valve rotation 90 degrees")
        bad = deepcopy(doc)
        bad["scene"]["objects"][-1]["motion"] = {"easing":"unknown"}
        try:
            load_episode(base,document=bad)
        except ValueError:
            pass
        else:
            raise AssertionError("Unknown easing accepted")
    text = "AVATAR To Wa ninety degrees"
    layers = []
    for active in [None,0,1,2,3,4]:
        layer = Image.new("RGBA",(360,640))
        card(layer,text,"caption",active_word=active)
        layers.append(layer)
        assert ImageChops.difference(layers[0].getchannel("A"),layer.getchannel("A")).getbbox() is None
    assert all(ImageChops.difference(layers[0].convert("RGB"),x.convert("RGB")).getbbox() for x in layers[1:])
    print("Glyph coverage unchanged across five highlights; each word changes colour")


if __name__ == "__main__":
    main()
