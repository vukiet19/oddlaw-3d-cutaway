"""Bake a capped, static GLB section using Blender's Exact boolean solver.

blender -b --factory-startup --python-exit-code 1 -P section_glb.py -- in.glb out.glb --axis z --at 0 --keep negative
"""
import argparse
import os
from pathlib import Path
import sys
import uuid

import bpy
from mathutils import Vector


def arguments():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--axis", choices=["x", "y", "z"], required=True,
                        help="World axis in the input glTF Y-up coordinate system")
    parser.add_argument("--at", type=float, required=True, help="World position in GLB metres")
    parser.add_argument("--keep", choices=["positive", "negative"], required=True)
    parser.add_argument("--cap", default="#E9A455", help="sRGB cut-face colour")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:])


def linear_channel(value):
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def run(args):
    source, target = args.source.resolve(), args.destination.resolve()
    if source.suffix.lower() != ".glb" or target.suffix.lower() != ".glb":
        raise ValueError("Input and output must be .glb")
    if target.exists() or source == target:
        raise FileExistsError(f"Choose a fresh output name: {target}")
    if len(args.cap) != 7 or args.cap[0] != "#":
        raise ValueError("--cap expects a #RRGGBB colour")
    rgba = tuple(linear_channel(int(args.cap[i:i+2], 16) / 255) for i in (1, 3, 5)) + (1,)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source), merge_vertices=True)
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and len(obj.data.polygons)]
    if not meshes:
        raise ValueError("The input contains no visible triangle meshes")
    if bpy.data.armatures or bpy.data.actions or any(obj.data.shape_keys for obj in meshes):
        raise ValueError("Export the desired static pose to GLB before sectioning")
    bounds = [obj.matrix_world @ Vector(corner) for obj in meshes for corner in obj.bound_box]
    lo = [min(p[i] for p in bounds) for i in range(3)]
    hi = [max(p[i] for p in bounds) for i in range(3)]
    # glTF (x,y,z) -> Blender (x,-z,y).
    axis, sign = {"x": (0, 1), "y": (2, 1), "z": (1, -1)}[args.axis]
    plane = sign * args.at
    if not lo[axis] < plane < hi[axis]:
        raise ValueError(f"Cut plane lies outside the subject on glTF axis {args.axis}")
    margin = max(max(b - a for a, b in zip(lo, hi)), 0.01)
    lower, upper = [v - margin for v in lo], [v + margin for v in hi]
    remove_high = (args.keep == "negative") == (sign > 0)
    if remove_high:
        lower[axis] = plane
    else:
        upper[axis] = plane
    center = [(a+b)/2 for a, b in zip(lower, upper)]
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    cutter = bpy.context.object
    cutter.dimensions = [b-a for a, b in zip(lower, upper)]
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    cap = bpy.data.materials.new("SECTION | cut face")
    cap.diffuse_color = rgba
    cap.use_nodes = True
    cap.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = rgba
    cutter.data.materials.append(cap)
    retained = []
    cap_faces = 0
    for obj in meshes:
        bpy.context.view_layer.objects.active = obj
        obj.data = obj.data.copy()
        modifier = obj.modifiers.new("OddLaw capped section", "BOOLEAN")
        modifier.operation = "DIFFERENCE"
        modifier.solver = "EXACT"
        modifier.material_mode = "TRANSFER"
        modifier.object = cutter
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        if len(obj.data.polygons):
            retained.append(obj)
            cap_faces += sum(obj.data.materials[poly.material_index] == cap
                             for poly in obj.data.polygons if poly.material_index < len(obj.data.materials))
    if not retained or not cap_faces:
        raise ValueError("No capped intersection. Check the plane and use closed, manifold source parts.")
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT")
    # Bake static world transforms before selection-only export. Unselected
    # parent scale/translation must survive even when the parent was cut away.
    for obj in retained:
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
        obj.select_set(True)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.parent / f".section-{uuid.uuid4().hex}.glb"
    try:
        bpy.ops.export_scene.gltf(filepath=str(temp), export_format="GLB", use_selection=True,
                                  export_animations=False, export_yup=True)
        if not temp.is_file() or temp.stat().st_size < 40:
            raise RuntimeError("Blender produced no GLB")
        os.link(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    print(f"Section saved to {target} ({len(retained)} mesh parts, {cap_faces} cut faces)")


if __name__ == "__main__":
    run(arguments())
