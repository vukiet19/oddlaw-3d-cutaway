"""Verify OddLaw 3D Cutaway v1.2.0 fixes: presets, safe_zone, watermark, visible, arrow, stream, callouts, glass pre-pass, and alignment."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageChops, ImageDraw
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from asset_lab.word_alignment import _align_beat_words, count_matched_tokens, fit_word_intervals
from core.app import inspect_inputs, project_shot_callouts
from core.layout import overlay
from core.recipe import RecipeError, load_episode, read_yaml_with_presets
from quality.compare_backends import compare
from renderer.render import ThreeSession, run as render_shot


def test_alignment():
    gt = "Turn 90° and 180 or 360 at 100% or 25".split()
    spoken = "Turn ninety degrees and one hundred eighty or three hundred sixty at one hundred percent or twenty-five".split()
    asr = [{"word": w, "start": i * 0.25, "end": (i + 1) * 0.25} for i, w in enumerate(spoken)]
    matched = count_matched_tokens(gt, asr, lang="en")
    assert matched == len(gt), f"Expected {len(gt)} matches, got {matched}"
    aligned = _align_beat_words(gt, asr, 0.0, 5.0, lang="en")
    assert len(aligned) == len(gt)
    assert all(w["start"] < w["end"] for w in aligned)

    vi_gt = "\u0110\u0129a van xoay 90 \u0111\u1ed9".split()
    vi_asr = [{"word": w, "start": i * 0.3, "end": (i + 1) * 0.3} for i, w in enumerate(vi_gt)]
    assert count_matched_tokens(vi_gt, vi_asr, lang="vi") == len(vi_gt)

    # Whisper can return identical starts or collapse two words at a cut.
    overlap = [{"word": word, "start": 2.21, "end": 2.29} for word in ("side", "jets", "push")]
    fit_word_intervals(overlap, 2.10, 2.2500333)
    assert all(2.10 <= word["start"] < word["end"] <= 2.2500333 for word in overlap)
    assert all(a["end"] <= b["start"] for a, b in zip(overlap, overlap[1:]))
    assert [word["word"] for word in overlap] == ["side", "jets", "push"]
    print("PASS test_alignment: numbers (0-9999), symbols (deg/%), and Unicode")


def test_presets_safezone_watermark_and_callouts():
    with TemporaryDirectory(prefix="oddlaw-v12-theme-") as tmp:
        root = Path(tmp)
        preset_a = root / "a.yaml"
        preset_b = root / "b.yaml"
        preset_a.write_text("extends: b.yaml\n", encoding="utf-8")
        preset_b.write_text("extends: a.yaml\n", encoding="utf-8")
        try:
            read_yaml_with_presets(preset_a)
            raise AssertionError("Cyclic extends should fail")
        except RecipeError:
            pass

        ep = root / "ep"
        (ep / "assets").mkdir(parents=True)
        logo = Image.new("RGBA", (80, 32), (137, 232, 218, 255))
        ImageDraw.Draw(logo).rectangle((4, 4, 75, 27), outline=(13, 27, 38, 255), width=2)
        logo.save(ep / "assets/logo.png")

        (root / "presets").mkdir()
        (root / "presets/vertical-short.yaml").write_text(
            (ROOT / "library/presets/vertical-short.yaml").read_text(encoding="utf-8"), encoding="utf-8"
        )
        preset_rel = "../presets/vertical-short.yaml"
        base_doc = {
            "extends": preset_rel,
            "episode": {"id": "callout-cache-test", "title": "Callout Cache Test"},
            "assets": {"logo": "assets/logo.png"},
            "theme": {"watermark": {"asset": "logo", "position": "bottom-right", "scale": 0.14, "on_thumbnail": False}},
            "video": {"width": 360, "height": 640, "fps": 24},
            "captions": "silent",
            "scene": {
                "camera": {"position": [2.8, 1.4, 4.5], "target": [0, 0, 0], "projection": "perspective", "fov_y": 32},
                "materials": {"body": {"color": "#ED9856"}, "flow": {"color": "#6DE8EA"}},
                "objects": [
                    {"id": "disc", "kind": "cylinder", "radius": 0.6, "height": 0.1, "material": "body"},
                    {"id": "hint", "kind": "box", "size": [0.2, 0.2, 0.2], "position": [0, 0.5, 0], "material": "flow", "visible": False},
                ],
            },
            "shots": [
                {
                    "id": "turn",
                    "backend": "three",
                    "frames": 3,
                    "label": "Test",
                    "caption": "Inspect disc.",
                    "callouts": [{"text": "Seal disc", "target": "disc", "offset": [0, 0.1, 0]}],
                    "overrides": {"disc": {"motion": {"end_rotation": [0, 45, 0]}}},
                }
            ],
            "audio": {"mode": "silent"},
            "thumbnail": {"shot": "turn", "frame": 1, "title": "Cover"},
        }
        del base_doc["captions"]
        y_path = ep / "episode.yaml"
        y_path.write_text(yaml.safe_dump(base_doc), encoding="utf-8")

        # Verify safe_zone violation check on overly long label
        bad_doc, _, bad_assets, *_ = load_episode(y_path)
        bad_doc["shots"][0]["label"] = " ".join(["VeryLongText"] * 45)
        try:
            overlay((360, 640), bad_doc["shots"][0], theme=bad_doc.get("theme"), assets=bad_assets)
            raise AssertionError("Expected safe_zone / length error")
        except ValueError:
            pass

        # Render with shot cache, then edit callout text only and assert 100% cache hit
        out1 = root / "out1"
        cache = root / "cache"
        subprocess.run([sys.executable, ROOT / "playbook.py", "render", y_path, "--out", out1, "--cache", cache], check=True)
        m1, = out1.glob("*/*/manifest.json")
        man1 = json.loads(m1.read_text(encoding="utf-8"))
        assert "preset.0" in man1["inputs"], "Preset provenance missing in manifest.json"
        assert man1["timeline"][0]["renderer_metrics"]["shot_cache_hit"] is False

        base_doc["shots"][0]["callouts"][0]["text"] = "Updated seal label"
        y_path.write_text(yaml.safe_dump(base_doc), encoding="utf-8")
        out2 = root / "out2"
        subprocess.run([sys.executable, ROOT / "playbook.py", "render", y_path, "--out", out2, "--cache", cache], check=True)
        m2, = out2.glob("*/*/manifest.json")
        man2 = json.loads(m2.read_text(encoding="utf-8"))
        assert man2["timeline"][0]["renderer_metrics"]["shot_cache_hit"] is True
        print("PASS test_presets_safezone_watermark_and_callouts")


def test_visible_arrow_and_stream_parity():
    scene = {
        "width": 448,
        "height": 336,
        "fps": 24,
        "frames": 3,
        "background": "#102631",
        "look": {"ao": True, "shadows": True, "outline_px": 1.8, "outline_color": "#192D37"},
        "camera": {"position": [2.2, 1.4, 4.2], "target": [0, 0, 0], "projection": "perspective", "fov_y": 34},
        "materials": {"flow": {"color": "#6DE8EA", "roughness": 0.3}, "accent": {"color": "#ED9856", "roughness": 0.4}},
        "objects": [
            {"id": "hidden-giant", "kind": "box", "size": [3.0, 3.0, 3.0], "material": "accent", "visible": False},
            {"id": "inlet", "kind": "arrow", "material": "accent", "radius": 0.055, "curve": "catmull-rom",
             "points": [[-1.1, 0.35, 0], [-0.2, 0.55, 0.1], [0.95, 0.35, 0]]},
            {"id": "stream", "kind": "stream", "material": "flow", "radius": 0.08, "curve": "catmull-rom",
             "count": 4, "cycles": 0.5, "fade": 0.12,
             "points": [[-1.1, -0.45, 0], [0.0, -0.25, 0.1], [1.1, -0.45, 0]]},
        ],
    }
    with TemporaryDirectory(prefix="oddlaw-v12-parity-") as tmp, ThreeSession(tmp) as session:
        root = Path(tmp)
        no_hidden = {**scene, "objects": scene["objects"][1:]}
        for label, spec in [("with_hidden", scene), ("without_hidden", no_hidden)]:
            f = root / f"{label}.json"
            f.write_text(json.dumps({**spec, "backend": "three"}), encoding="utf-8")
            render_shot(f, root / label, session=session)
        for i in range(3):
            a = Image.open(root / "with_hidden" / f"frame_{i:06d}.png").convert("RGB")
            b = Image.open(root / "without_hidden" / f"frame_{i:06d}.png").convert("RGB")
            assert ImageChops.difference(a, b).getbbox() is None, f"Hidden object affected frame {i}"

        for backend in ("three", "blender"):
            f = root / f"{backend}.json"
            f.write_text(json.dumps({**scene, "backend": backend}), encoding="utf-8")
            render_shot(f, root / backend, session=session)
        ious = []
        for i in range(3):
            metrics = compare(root / "three" / f"frame_{i:06d}.png", root / "blender" / f"frame_{i:06d}.png")
            ious.append(metrics["silhouette_iou"])
            assert metrics["silhouette_iou"] >= 0.94, f"Low Three/Blender IoU on arrow+stream frame {i}: {metrics}"
        print(f"PASS test_visible_arrow_and_stream_parity: IoUs={ious}")


def test_transparent_glass_prepass():
    _, shots, *_ = load_episode(ROOT / "examples/butterfly_valve/episode.yaml")
    spec = dict(shots["quarter-turn"][1])
    spec.update(width=448, height=336, frames=1, backend="three", background="#263842",
                camera={"projection": "perspective", "position": [4.5, 2.4, 4.8], "target": [0, 0.08, 0], "fov_y": 30})
    spec["materials"] = {**spec["materials"], "floor": {"color": "#ABB9BC", "roughness": 0.9},
                         "cover": {"color": "#85CFE4", "opacity": 0.24}}
    spec["objects"] = [*spec["objects"],
                       {"id": "plinth", "kind": "box", "size": [4.4, 0.24, 2.85], "position": [0, -1.15, 0], "material": "floor"},
                       {"id": "guard", "kind": "box", "size": [0.075, 1.22, 1.27], "position": [1.4, -0.30, -0.1], "material": "cover"}]
    with TemporaryDirectory(prefix="oddlaw-v12-glass-") as tmp, ThreeSession(tmp) as session:
        root = Path(tmp)
        for name, look in [("plain", {"outline_px": 0, "ao": False}), ("ink_ao", {"outline_px": 3.0, "ao": True})]:
            f = root / f"{name}.json"
            f.write_text(json.dumps({**spec, "look": look}), encoding="utf-8")
            render_shot(f, root / name, session=session)
        # Project guard corners to crop specifically to the glass pane region
        corners = [[sx * 0.0375, sy * 0.61, sz * 0.635] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        proj = project_shot_callouts(spec, [{"text": str(i), "target": "guard", "offset": c} for i, c in enumerate(corners)])
        xs = [p["px"] for p in proj[0]]
        ys = [p["py"] for p in proj[0]]
        box = (max(0, int(min(xs)) + 8), max(0, int(min(ys)) + 8), min(448, int(max(xs)) - 8), min(336, int(max(ys)) - 8))
        p_img = np.array(Image.open(root / "plain/frame_000000.png").convert("RGB").crop(box), dtype=np.int16)
        i_img = np.array(Image.open(root / "ink_ao/frame_000000.png").convert("RGB").crop(box), dtype=np.int16)
        changed = int((np.abs(i_img - p_img).max(axis=2) > 4).sum())
        assert changed > 400, f"Expected crisp interior contours/AO behind glass, only {changed} pixels changed in {box}"
        print(f"PASS test_transparent_glass_prepass: {changed} interior contour/AO pixels preserved behind glass {box}")


if __name__ == "__main__":
    test_alignment()
    test_presets_safezone_watermark_and_callouts()
    test_visible_arrow_and_stream_parity()
    test_transparent_glass_prepass()
