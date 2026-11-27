"""Read and resolve the episode contract. Renderer input is generated, never executed."""
from copy import deepcopy
import math
from pathlib import Path
import re

import yaml


class RecipeError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise RecipeError(message)


class UniqueLoader(yaml.SafeLoader):
    """Reject typos that would silently replace an earlier YAML field."""

    def construct_mapping(self, node, deep=False):
        keys = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node)
            require(isinstance(key, str) and key not in keys, f"Invalid or duplicate YAML key {key!r}")
            keys.add(key)
        return super().construct_mapping(node, deep)


def _deep_merge(base, overlay):
    result = deepcopy(base)
    for key, val in overlay.items():
        if key in result and isinstance(result[key], dict) and isinstance(val, dict):
            result[key] = _deep_merge(result[key], val)
        else:
            result[key] = deepcopy(val)
    return result


def read_yaml_with_presets(path, _seen=None):
    """Load an episode YAML and recursively merge any `extends` base preset files."""
    resolved = Path(path).resolve()
    require(resolved.is_file(), f"Missing YAML file: {resolved}")
    seen = set(_seen or ())
    require(resolved not in seen, f"Cyclic extends detected at {resolved}")
    seen = seen | {resolved}
    raw = yaml.load(resolved.read_text(encoding="utf-8-sig"), Loader=UniqueLoader)
    require(isinstance(raw, dict), f"{resolved.name}: root must be a mapping")
    if "extends" not in raw:
        return raw, []
    ext = raw.get("extends")
    refs = [ext] if isinstance(ext, str) else ext
    require(isinstance(refs, list) and len(refs) >= 1 and all(isinstance(r, str) and r.strip() for r in refs),
            "extends: expected a relative YAML path or non-empty list of paths")
    merged = {}
    presets = []
    for rel in refs:
        p = Path(rel)
        require(not p.is_absolute() and not p.drive, f"extends: use a relative path ({rel})")
        target = (resolved.parent / p).resolve()
        base_doc, sub_presets = read_yaml_with_presets(target, seen)
        merged = _deep_merge(merged, base_doc)
        for sp in [*sub_presets, target]:
            if sp not in presets:
                presets.append(sp)
    child = {k: v for k, v in raw.items() if k != "extends"}
    return _deep_merge(merged, child), presets


def fields(value, allowed, required, where):
    require(isinstance(value, dict), f"{where} must be a mapping")
    unknown = sorted(set(value) - set(allowed.split()))
    missing = sorted(set(required.split()) - set(value))
    require(not unknown and not missing, f"{where}: unknown={unknown}, missing={missing}")
    return value


def entries(value, where, minimum=0):
    require(isinstance(value, list) and len(value) >= minimum, f"{where}: expected list of at least {minimum}")
    return value


def string(value, where):
    require(isinstance(value, str) and value.strip(), f"{where}: expected non-empty text")
    return value


def ident(value, where):
    require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", value),
            f"{where}: use an ASCII identifier with letters, numbers, hyphen or underscore")
    return value


def number(value, where, low=None, high=None, integer=False):
    require(type(value) in ((int,) if integer else (float, int)) and math.isfinite(value),
            f"{where}: expected finite {'integer' if integer else 'number'}")
    require((low is None or value >= low) and (high is None or value <= high),
            f"{where}: out of range ({value})")


def vector(value, where, positive=False):
    entries(value, where, 3)
    require(len(value) == 3, f"{where}: expected [x, y, z]")
    for n in value:
        number(n, where)
        require(not positive or n > 0, f"{where}: components must be positive")


def color(value, where):
    require(isinstance(value, str) and re.fullmatch(r"#[a-fA-F0-9]{6}", value),
            f"{where}: expected quoted '#RRGGBB'")


def asset_file(base, value, where):
    p = Path(string(value, where))
    require(not p.is_absolute() and not p.drive, f"{where}: use a path relative to the episode YAML")
    p = (base / p).resolve()
    require(p.is_relative_to(base) and p.is_file(), f"{where}: missing file inside episode directory: {p}")
    return p


def easing(config, where):
    require(config.get("easing", "linear") in ("linear", "ease-in", "ease-out", "ease-in-out"),
            where + ".easing: use linear, ease-in, ease-out or ease-in-out")


def curve(config, where):
    require(config.get("curve", "linear") in ("linear", "catmull-rom"), where + ".curve: use linear or catmull-rom")


def camera(value, where):
    fields(value, "position target span end_position end_target end_span projection fov_y end_fov_y easing",
           "position target", where)
    projection = value.get("projection", "orthographic")
    require(projection in ("orthographic", "perspective"), where + ": unsupported projection")
    require(projection == "perspective" or "span" in value, where + ": orthographic camera needs span")
    for k in ("span", "end_span"):
        if k in value:
            number(value[k], where + "." + k)
            require(value[k] > 0, f"{where}.{k}: span must be positive")
    for k in ("fov_y", "end_fov_y"):
        if k in value:
            number(value[k], where + "." + k, 1, 170)
    for k in ("position", "target", "end_position", "end_target"):
        if k in value:
            vector(value[k], where + "." + k)
    easing(value, where)
    require(value["position"] != value["target"], where + ": camera is at target")
    require(value.get("end_position", value["position"]) != value.get("end_target", value["target"]),
            where + ": camera ends at target")


def validate_object(obj, materials, assets, where):
    common = "id kind position rotation scale material parent motion visible"
    kind_fields = {
        "box": "size cut",
        "cylinder": "radius height cut",
        "sphere": "radius cut",
        "torus": "radius minor_radius cut",
        "tube": "points radius curve",
        "arrow": "points radius head_length head_radius curve",
        "stream": "points radius count cycles fade curve",
        "glb": "asset",
        "group": "",
    }
    require(isinstance(obj, dict) and isinstance(obj.get("kind"), str) and obj["kind"] in kind_fields,
            where + ": invalid kind")
    kind = obj["kind"]
    fields(obj, common + " " + kind_fields[kind], "id kind", where)
    ident(obj["id"], where + ".id")
    if "visible" in obj:
        require(isinstance(obj["visible"], bool), where + ".visible must be true or false")
    if "parent" in obj:
        ident(obj["parent"], where + ".parent")
    if "material" in obj:
        require(ident(obj["material"], where) in materials, where + ": unknown material")
    for key in ("position", "scale", "size", "rotation"):
        if key in obj:
            vector(obj[key], where + "." + key, positive=key in ("scale", "size"))
    for key in ("radius", "minor_radius", "height", "head_length", "head_radius"):
        if key in obj:
            number(obj[key], where + "." + key)
            require(obj[key] > 0, where + "." + key + ": must be positive")
    if kind in ("tube", "arrow", "stream"):
        curve(obj, where)
        for p in entries(obj.get("points"), where + ".points", 2):
            vector(p, where + ".points")
        require(all(a != b for a, b in zip(obj["points"], obj["points"][1:])), where + f": duplicate {kind} points")
    if kind == "arrow":
        total_len = sum(math.dist(a, b) for a, b in zip(obj["points"], obj["points"][1:]))
        radius = obj.get("radius", 0.035)
        head_len = obj.get("head_length", 3.2 * radius)
        require(head_len < total_len * 0.9, where + ": head_length must be shorter than 90% of arrow path")
    if kind == "stream":
        require("motion" not in obj, where + ": stream animates along points and cannot declare motion")
        if "count" in obj:
            number(obj["count"], where + ".count", 1, 64, integer=True)
        if "cycles" in obj:
            number(obj["cycles"], where + ".cycles", 0.05, 20)
        if "fade" in obj:
            number(obj["fade"], where + ".fade", 0, 0.35)
    if kind == "glb":
        asset_id = ident(obj.get("asset"), where + ".asset")
        require(asset_id in assets and assets[asset_id].suffix.lower() == ".glb", where + ": expected GLB asset")
    if "motion" in obj:
        motion = fields(obj["motion"], "end_position end_rotation end_scale path curve easing", "", where + ".motion")
        easing(motion, where + ".motion")
        curve(motion, where + ".motion")
        require("curve" not in motion or "path" in motion, where + ".motion.curve requires path")
        for k in ("end_position", "end_rotation", "end_scale"):
            if k in motion:
                vector(motion[k], where + ".motion." + k, positive=k == "end_scale")
        if "path" in motion:
            path = entries(motion["path"], where + ".motion.path", 2)
            for p in path:
                vector(p, where + ".motion.path")
            require("end_position" not in motion and ("position" not in obj or obj["position"] == path[0]),
                    where + ": path must begin at position and replaces end_position")
            require(all(a != b for a, b in zip(path, path[1:])), where + ": duplicate path points")
    if "cut" in obj:
        cut = fields(obj["cut"], "axis side at end_at easing material", "axis side at", where + ".cut")
        easing(cut, where + ".cut")
        require(cut["axis"] in ("x", "y", "z") and cut["side"] in ("positive", "negative"),
                where + ": invalid cut direction")
        number(cut["at"], where + ".cut.at")
        axis = "xyz".index(cut["axis"])
        if kind == "box":
            extent = obj.get("size",[1,1,1])[axis] / 2
        elif kind == "torus":
            minor = obj.get("minor_radius",.12)
            extent = minor if axis == 1 else obj.get("radius",.5) + minor
        elif kind == "cylinder" and axis == 1:
            extent = obj.get("height",1)/2
        else:
            extent = obj.get("radius",.5)
        for key in ("at", "end_at"):
            if key in cut:
                number(cut[key], where + ".cut." + key)
                distance = cut[key] * (1 if cut["side"] == "positive" else -1)
                require(-extent < distance <= extent, where + f": cut.{key} outside retained primitive bounds")
        if "material" in cut:
            require(ident(cut["material"], where) in materials, where + ".cut: unknown material")


def ordered_objects(objects):
    by_id = {obj["id"]: obj for obj in objects}
    require(len(by_id) == len(objects), "scene.objects: duplicate id")
    ordered = {}
    for obj in objects:
        chain = {}
        while obj["id"] not in ordered:
            require(obj["id"] not in chain, "scene.objects: cyclic parent")
            chain[obj["id"]] = obj
            if "parent" not in obj:
                break
            require(obj["parent"] in by_id, f"Unknown parent of {obj['id']}")
            obj = by_id[obj["parent"]]
        ordered.update(reversed(list(chain.items())))
    return ordered


def settled_scene(objects, camera_config, frames):
    """Freeze the last displayed local transforms. A single-frame shot displays t=0."""
    settled = deepcopy(objects)
    for obj in settled.values():
        motion = obj.pop("motion", {})
        for key in ("position", "rotation", "scale"):
            if frames > 1 and "end_" + key in motion:
                obj[key] = motion["end_" + key]
        if "path" in motion:
            obj["position"] = motion["path"][-1 if frames > 1 else 0]
        cut = obj.get("cut")
        if cut and "end_at" in cut:
            end = cut.pop("end_at")
            if frames > 1:
                cut["at"] = end
    last_camera = camera_config.copy()
    for key in ("position", "target", "span", "fov_y"):
        if "end_" + key in last_camera:
            end = last_camera.pop("end_" + key)
            if frames > 1:
                last_camera[key] = end
    return settled, last_camera


def load_episode(path, *, document=None):
    path = Path(path).resolve()
    doc = read_yaml_with_presets(path)[0] if document is None else deepcopy(document)
    fields(doc, "version episode video assets references scene shots audio thumbnail captions_asset captions persist_state theme",
           "version episode video scene shots thumbnail", "root")
    number(doc["version"], "version", 1, 1, integer=True)
    require(isinstance(doc.get("persist_state", False), bool), "persist_state must be true or false")
    ep = fields(doc["episode"], "id title brief audience language", "id title", "episode")
    ident(ep["id"], "episode.id")
    require(ep["id"].split(".")[0].upper() not in {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))},
            "episode.id cannot be a reserved Windows device name")
    for k in ep.keys() - {"id"}:
        string(ep[k], "episode." + k)
    fmt = fields(doc["video"], "width height fps", "width height fps", "video")
    for k in ("width", "height"):
        number(fmt[k], "video." + k, 128, 8192, integer=True)
        require(fmt[k] % 2 == 0, "video dimensions must be even for H.264")
    number(fmt["fps"], "video.fps", 1, 120, integer=True)
    base = path.parent
    registry = doc.get("assets", {})
    require(isinstance(registry, dict), "assets must be a mapping")
    assets = {ident(k, "assets"): asset_file(base, v, "assets." + k) for k, v in registry.items()}
    if "captions_asset" in doc:
        require(ident(doc["captions_asset"], "captions_asset") in assets, "Unknown captions_asset ID")
    if "theme" in doc:
        theme = fields(doc["theme"], "font_asset card_color card_opacity text_color accent_color safe_zone watermark",
                       "", "theme")
        if "font_asset" in theme:
            fid = ident(theme["font_asset"], "theme.font_asset")
            require(fid in assets and assets[fid].suffix.lower() in (".ttf", ".otf"),
                    "theme.font_asset: expected .ttf or .otf asset")
        for ck in ("card_color", "text_color", "accent_color"):
            if ck in theme:
                color(theme[ck], "theme." + ck)
        if "card_opacity" in theme:
            number(theme["card_opacity"], "theme.card_opacity", 0, 1)
        if "safe_zone" in theme:
            sz = fields(theme["safe_zone"], "left right top bottom", "", "theme.safe_zone")
            for sk in ("left", "right", "top", "bottom"):
                if sk in sz:
                    number(sz[sk], "theme.safe_zone." + sk, 0, 0.40)
            require(sz.get("left", 0) + sz.get("right", 0) < 0.65, "theme.safe_zone: left + right must be < 0.65")
            require(sz.get("top", 0) + sz.get("bottom", 0) < 0.65, "theme.safe_zone: top + bottom must be < 0.65")
        if "watermark" in theme:
            wm = fields(theme["watermark"], "text asset position opacity scale on_thumbnail", "", "theme.watermark")
            require(("text" in wm) != ("asset" in wm), "theme.watermark: provide exactly one of text or asset")
            if "text" in wm:
                string(wm["text"], "theme.watermark.text")
            if "asset" in wm:
                wid = ident(wm["asset"], "theme.watermark.asset")
                require(wid in assets and assets[wid].suffix.lower() == ".png",
                        "theme.watermark.asset: expected .png asset")
            require(wm.get("position", "top-right") in ("top-right", "top-left", "bottom-right", "bottom-left"),
                    "theme.watermark.position: use top-right, top-left, bottom-right or bottom-left")
            if "opacity" in wm:
                number(wm["opacity"], "theme.watermark.opacity", 0.05, 1.0)
            if "scale" in wm:
                number(wm["scale"], "theme.watermark.scale", 0.02, 0.25)
            if "on_thumbnail" in wm:
                require(isinstance(wm["on_thumbnail"], bool), "theme.watermark.on_thumbnail must be true or false")
    refs = {}
    for ref in entries(doc.get("references", []), "references"):
        fields(ref, "id file note", "id file", "reference")
        k = ident(ref["id"], "reference.id")
        require(k not in refs, "Duplicate reference " + k)
        refs[k] = asset_file(base, ref["file"], "reference.file")
        if "note" in ref:
            string(ref["note"], "reference.note")
    scene = fields(doc["scene"], "background camera materials objects look", "background camera materials objects", "scene")
    color(scene["background"], "scene.background")
    if "look" in scene:
        look = fields(scene["look"], "ao shadows outline_color outline_px", "", "scene.look")
        for key in ("ao","shadows"):
            require(isinstance(look.get(key, False), bool), f"scene.look.{key} must be true or false")
        if "outline_color" in look:
            color(look["outline_color"], "scene.look.outline_color")
        if "outline_px" in look:
            number(look["outline_px"], "scene.look.outline_px", 0, 12)
    camera(scene["camera"], "scene.camera")
    mats = scene["materials"]
    require(isinstance(mats, dict), "scene.materials must be a mapping")
    for k, mat in mats.items():
        ident(k, "material id")
        fields(mat, "color roughness metalness opacity", "color", "material." + k)
        color(mat["color"], k + ".color")
        for field in mat.keys() - {"color"}:
            number(mat[field], k + "." + field, 0, 1)
    for obj in entries(scene["objects"], "scene.objects"):
        validate_object(obj, mats, assets, "scene.objects")
    objects = ordered_objects(scene["objects"])
    cfg = fields(doc.get("audio", {"mode": "silent"}), "mode file voice speed lang mix", "mode", "audio")
    mode = cfg["mode"]
    require(mode in ("silent", "file", "tts"), "audio.mode: use silent, file or tts")
    fields(cfg, {"silent":"mode mix","file":"mode file mix","tts":"mode voice speed lang mix"}[mode],
           "mode file" if mode == "file" else "mode", "audio")
    audio_path = asset_file(base, cfg["file"], "audio.file") if mode == "file" else None
    if "speed" in cfg:
        number(cfg["speed"], "audio.speed", 0.5, 2)
    for field in ("voice","lang"):
        if field in cfg:
            string(cfg[field], "audio." + field)
    shots = {}
    starts = {}
    cursor = 0
    last_objects, last_camera = objects, scene["camera"]
    for shot in entries(doc["shots"], "shots", 1):
        common = "id backend frames caption label spoken reference_ids min_frames tail_frames"
        require(isinstance(shot, dict) and shot.get("backend") in ("three","blender","clip"), "Invalid shot backend")
        clip = shot["backend"] == "clip"
        fields(shot, common + (" clip start_frame" if clip else " camera overrides persist_state callouts"),
               "id backend frames" + (" clip" if clip else ""), "shot")
        k = ident(shot["id"], "shot.id")
        require(k not in shots, "Duplicate shot id " + k)
        number(shot["frames"], k + ".frames", 1, integer=True)
        starts[k] = cursor
        cursor += shot["frames"]
        for key, lower in (("min_frames", 1), ("tail_frames", 0)):
            if key in shot:
                number(shot[key], k + "." + key, lower, integer=True)
        for field in ("caption","label","spoken"):
            if field in shot:
                string(shot[field], k + "." + field)
        require("spoken" not in shot or mode in ("tts","file"), k + ": spoken needs audio.mode tts or file")
        for r in entries(shot.get("reference_ids", []), k + ".reference_ids"):
            require(ident(r, k + ".reference_ids") in refs, k + ": unknown reference")
        if clip:
            asset_id = ident(shot["clip"], k + ".clip")
            require(asset_id in assets, k + ": unknown clip asset")
            number(shot.get("start_frame", 0), k + ".start_frame", 0, integer=True)
            resolved = None
        else:
            require(bool(objects), k + ": empty 3D scene")
            require(isinstance(shot.get("camera", {}), dict), k + ".camera must be a mapping")
            inherit = shot.get("persist_state", doc.get("persist_state", False))
            require(isinstance(inherit, bool), k + ".persist_state must be true or false")
            cam = {**(last_camera if inherit else scene["camera"]), **shot.get("camera", {})}
            camera(cam, k + ".camera")
            per_shot = deepcopy(last_objects if inherit else objects)
            overrides = shot.get("overrides", {})
            require(isinstance(overrides, dict), k + ".overrides must be a mapping")
            for obj_id, patch in overrides.items():
                require(obj_id in objects, k + ": unknown override object " + obj_id)
                fields(patch, "position rotation scale motion material cut visible", "", k + ".overrides." + obj_id)
                obj = per_shot[obj_id]
                obj.update({key:value for key, value in patch.items() if key != "cut"})
                if "cut" in patch:
                    require(isinstance(patch["cut"], dict), k + ".overrides." + obj_id + ".cut must be a mapping")
                    obj["cut"] = {**obj.get("cut", {}), **patch["cut"]}
                validate_object(per_shot[obj_id], mats, assets, k + ".overrides." + obj_id)
            for c_idx, c in enumerate(entries(shot.get("callouts", []), k + ".callouts")):
                c_where = f"{k}.callouts[{c_idx}]"
                fields(c, "text target offset box_at", "text target", c_where)
                string(c["text"], c_where + ".text")
                if isinstance(c["target"], str):
                    require(ident(c["target"], c_where + ".target") in objects, c_where + ": unknown target object")
                else:
                    vector(c["target"], c_where + ".target")
                if "offset" in c:
                    vector(c["offset"], c_where + ".offset")
                if "box_at" in c:
                    entries(c["box_at"], c_where + ".box_at", 2)
                    require(len(c["box_at"]) == 2, c_where + ".box_at: expected [u, v]")
                    for coord in c["box_at"]:
                        number(coord, c_where + ".box_at", 0.02, 0.98)
            last_objects, last_camera = settled_scene(per_shot, cam, shot["frames"])
            for obj in per_shot.values():
                if obj["kind"] == "glb":
                    obj["asset"] = str(assets[obj["asset"]])
            resolved = {**fmt, "backend":shot["backend"], "frames":shot["frames"], "background":scene["background"],
                        "camera":cam, "materials":mats, "objects":list(per_shot.values())}
            if "look" in scene:
                resolved["look"] = scene["look"]
        shots[k] = (shot, resolved)
    require(mode != "tts" or any("spoken" in s for s in doc["shots"]), "audio.mode tts needs at least one spoken shot")
    if "captions" in doc:
        cap = doc["captions"]
        require(isinstance(cap, str) and re.fullmatch(r"auto(-[a-z]{2})?", cap) and "captions_asset" not in doc,
                "Choose captions: auto / auto-<lang> or provide captions_asset with reviewed word timings")
        require(mode in ("file", "tts") and any("spoken" in s for s in doc["shots"]),
                "captions: auto needs spoken text and a narration (file or tts)")
    total = sum(s["frames"] for s in doc["shots"])
    for stem in entries(cfg.get("mix", []), "audio.mix"):
        fields(stem, "asset start_frame gain_db shot offset_frames", "asset", "audio.mix[]")
        require(ident(stem["asset"], "audio.mix.asset") in assets, "Unknown audio.mix.asset")
        if "shot" in stem:
            anchor = ident(stem.pop("shot"), "audio.mix.shot")
            require(anchor in shots and "start_frame" not in stem, "audio.mix: select a known shot or an absolute start_frame")
            offset = stem.pop("offset_frames", 0)
            number(offset, "audio.mix.offset_frames", 0, shots[anchor][0]["frames"] - 1, integer=True)
            stem["start_frame"] = starts[anchor] + offset
        require("offset_frames" not in stem, "audio.mix.offset_frames needs a shot")
        number(stem.get("start_frame", 0), "audio.mix.start_frame", 0, total - 1, integer=True)
        number(stem.get("gain_db", 0), "audio.mix.gain_db", -90, 12)
    thumb = fields(doc["thumbnail"], "shot frame title", "shot frame title", "thumbnail")
    require(ident(thumb["shot"], "thumbnail.shot") in shots, "thumbnail: unknown shot")
    number(thumb["frame"], "thumbnail.frame", 0, shots[thumb["shot"]][0]["frames"] - 1, integer=True)
    string(thumb["title"], "thumbnail.title")
    return doc, shots, assets, refs, audio_path
