"""Regression checks for continuous shots, nested visibility and detached spray."""
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.recipe import load_episode
from renderer.render import dependencies


def check():
    rig = {"id": "axis", "kind": "group", "motion": {"end_rotation": [0, 90, 0]}}
    nozzle = {"id": "spray", "kind": "stream", "parent": "axis", "material": "water",
              "position": [2, 0, 0], "points": [[0, 0, 0], [0, 1, 0]], "count": 2, "flight_frames": 10}
    housing = {"id": "housing", "kind": "group"}
    face = {"id": "face", "kind": "box", "parent": "housing", "material": "water"}
    recipe = {
        "version": 1, "pipeline": "unified", "episode": {"id": "test", "title": "Spray"},
        "video": {"width": 360, "height": 640, "fps": 30},
        "scene": {"camera": {"position": [2, 2, 4], "target": [0, 0, 0], "span": 4},
                  "background": "#EEEEEE", "objects": [rig, nozzle, housing, face],
                  "materials": {"water": {"color": "#25ABCF"}}},
        "shots": [{"id": "launch", "frames": 11},
                  {"id": "follow", "frames": 11, "camera": {"end_position": [-2, 2, 4]},
                   "overrides": {"axis": {"motion": {"end_rotation": [0, 180, 0]}},
                                 "housing": {"visible": False}}}],
        "thumbnail": {"shot": "launch", "frame": 0, "title": "Spray"},
    }
    with TemporaryDirectory() as tmp:
        p = Path(tmp)
        spec = p/"episode.yaml"
        implicit = deepcopy(recipe)
        del implicit["pipeline"]
        assert load_episode(spec, document=implicit)[0]["pipeline"] == "unified"
        _, shots, *_ = load_episode(spec, document=recipe)
        scene = shots["follow"][1]
        assert math.isclose(scene["stream_phases"]["spray"], .1)
        deps = dependencies()
        (p/"scene.json").write_text(json.dumps(scene), encoding="utf-8")
        subprocess.run([deps["node"], ROOT/"renderer/compile.cjs", p/"scene.json", p/"ir.json"],
                       check=True, env={**os.environ, "NODE_PATH": deps["node_modules"]})
        ir = json.loads((p/"ir.json").read_text(encoding="utf-8"))
        objects = {o["id"]: o for o in ir["objects"]}
        assert objects["face"]["prior_visible"] and not objects["face"]["visible"]
        assert ir["reveal_weights"][0] == 0 and ir["reveal_weights"][-1] == 1
        projected = {"scene": scene, "callouts": [{"target": "face", "text": "Housing"}]}
        (p/"callouts.json").write_text(json.dumps(projected), encoding="utf-8")
        subprocess.run([deps["node"], ROOT/"renderer/compile.cjs", "--project",
                        p/"callouts.json", p/"points.json"],
                       check=True, env={**os.environ, "NODE_PATH": deps["node_modules"]})
        labels = json.loads((p/"points.json").read_text(encoding="utf-8"))["tracks"][0]["frames"]
        assert labels[0]["in_front"] and not labels[-1]["in_front"]
        # At global frame 11, particle 1 is six frames old. It left on frame 5,
        # halfway through the preceding 90 degree rotation.
        particle = objects["spray__p1"]["poses"][0]["p"]
        expected = [math.sqrt(2), .6, -math.sqrt(2)]
        assert all(math.isclose(a, b, abs_tol=1e-8) for a, b in zip(particle, expected)), particle
        changed = deepcopy(recipe)
        changed["shots"][1]["camera"]["position"] = [-1, 2, 4]
        try:
            load_episode(spec, document=changed)
        except ValueError as exc:
            assert "camera position jumps" in str(exc)
        else:
            raise AssertionError("Accepted an undeclared camera jump")
        changed["shots"][1]["camera_cut"] = True
        _, cuts, *_ = load_episode(spec, document=changed)
        assert not cuts["follow"][1]["emitter_history"] and "reveal_window" not in cuts["follow"][1]
        for patch in ({"scale": [2, 2, 2]}, {"rotation": [0, 10, 0]},
                      {"motion": {"path": [[1, 0, 0], [2, 0, 0]]}}):
            changed = deepcopy(recipe)
            changed["shots"][1]["overrides"]["face"] = patch
            try:
                load_episode(spec, document=changed)
            except ValueError as exc:
                assert "visible face." in str(exc)
            else:
                raise AssertionError(f"Accepted a visible subject jump: {patch}")
        changed["shots"][1]["overrides"]["face"] = {"rotation": [180, 180, 180]}
        load_episode(spec, document=changed)  # Same orientation as zero in XYZ Euler coordinates.
    print("PASS: camera and subject continuity, explicit cut, nested reveal, stream phase and previous launch pose")


if __name__ == "__main__":
    check()
