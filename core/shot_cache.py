"""Lossless local reuse of raw 3D frames across edits to captions, narration and covers."""
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import tempfile
from zipfile import BadZipFile, ZIP_STORED, ZipFile
import zlib

from renderer.render import dependencies


def content_hash(path):
    with Path(path).open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


@lru_cache(maxsize=2)
def renderer_identity(backend):
    base = Path(__file__).resolve().parents[1]/"renderer"
    deps = dependencies()
    files = [p for p in base.iterdir() if p.suffix in (".py", ".jsx", ".cjs", ".json")]
    signature = {p.name:content_hash(p) for p in files}
    for name in ("node", "chrome" if backend == "three" else "blender"):
        if not deps[name]:
            raise ValueError(f"Missing required runtime: {name}")
        exe = Path(deps[name])
        signature[name] = (str(exe), exe.stat().st_size, exe.stat().st_mtime_ns)
    signature["host"] = platform.node(), platform.platform(), deps["node_modules"]
    if deps["node_modules"]:
        lock = Path(deps["node_modules"])/".package-lock.json"
        if lock.exists():
            signature["installed_lock"] = content_hash(lock)
    return signature


def cache_path(folder, scene):
    recipe = deepcopy(scene)
    assets = {}
    for obj in recipe["objects"]:
        if obj["kind"] == "glb":
            path = obj["asset"]
            if path not in assets:
                assets[path] = content_hash(path)
            obj["asset"] = assets[path]
    data = json.dumps([recipe,renderer_identity(scene["backend"])], sort_keys=True,
                      ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return Path(folder)/("shot-" + hashlib.sha256(data).hexdigest() + ".zip")


def restore(archive, frames, count):
    if not archive.is_file():
        return False
    try:
        with ZipFile(archive) as z:
            names = [f"frame_{i:06d}.png" for i in range(count)]
            if z.namelist() != names:
                return False
            for name in names:
                with z.open(name) as src, (frames/name).open("xb") as out:
                    shutil.copyfileobj(src, out)
        return True
    except (BadZipFile, EOFError, zlib.error):
        for f in frames.glob("frame_*.png"):
            f.unlink()
        return False


def store(archive, frames, count):
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=archive.parent, suffix=".writing", delete=False) as tmp:
        path = Path(tmp.name)
    try:
        with ZipFile(path, "w", compression=ZIP_STORED) as z:
            for i in range(count):
                name = f"frame_{i:06d}.png"
                z.write(frames/name,arcname=name)
        os.replace(path, archive)
    finally:
        path.unlink(missing_ok=True)
