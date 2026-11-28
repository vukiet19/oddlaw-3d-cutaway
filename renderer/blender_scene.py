"""EEVEE/Freestyle adapter. The compiled world, including camera poses, is Y-up."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def triples(values):
    return zip(values[::3], values[1::3], values[2::3])


def linear_color(value):
    rgb = [int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb) + (1.0,)


def material(name, config):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = linear_color(config["color"])
    bsdf.inputs["Roughness"].default_value = config.get("roughness", 0.65)
    bsdf.inputs["Metallic"].default_value = config.get("metalness", 0.05)
    bsdf.inputs["Alpha"].default_value = config.get("opacity", 1)
    if config.get("opacity", 1) < 1:
        mat.surface_render_method = "BLENDED"
        mat.use_transparency_overlap = False
    return mat


def make_object(name, data=None):
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj


def _point_in_tri_2d(px, py, ax, ay, bx, by, cx, cy):
    d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by)
    d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy)
    d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay)
    has_neg = (d1 < -1e-9) or (d2 < -1e-9) or (d3 < -1e-9)
    has_pos = (d1 > 1e-9) or (d2 > 1e-9) or (d3 > 1e-9)
    return not (has_neg and has_pos)


def _mark_cap_perimeter_edges(data, vertices, faces, face_slots):
    """Mark true outer boundary edges of planar CSG caps for unbroken Freestyle contours."""
    cap_faces = [i for i, slot in enumerate(face_slots) if slot == 1]
    if not cap_faces:
        return
    # Collect edges shared by body (0) and cap (1) first.
    edge_slots = {}
    for fi, face in enumerate(faces):
        slot = face_slots[fi]
        for k in range(3):
            key = tuple(sorted((face[k], face[(k + 1) % 3])))
            edge_slots.setdefault(key, set()).add(slot)
    perimeter_keys = {k for k, slots in edge_slots.items() if len(slots) > 1}

    # Build a stable 2D orthonormal frame on the planar cap to handle T-junction rims.
    n_cap = None
    for fi in cap_faces:
        v0, v1, v2 = (Vector(vertices[idx]) for idx in faces[fi])
        cross = (v1 - v0).cross(v2 - v0)
        if cross.length > 1e-8:
            n_cap = cross.normalized()
            break
    if n_cap is not None:
        ref = Vector((1.0, 0.0, 0.0)) if abs(n_cap.x) < 0.9 else Vector((0.0, 1.0, 0.0))
        u_ax = n_cap.cross(ref).normalized()
        v_ax = n_cap.cross(u_ax).normalized()
        proj = [None] * len(vertices)
        cap_tris = []
        cap_edges = set()
        for fi in cap_faces:
            f = faces[fi]
            pts = []
            for idx in f:
                if proj[idx] is None:
                    p = Vector(vertices[idx])
                    proj[idx] = (p.dot(u_ax), p.dot(v_ax))
                pts.append(proj[idx])
            xs = [q[0] for q in pts]
            ys = [q[1] for q in pts]
            cap_tris.append((pts[0][0], pts[0][1], pts[1][0], pts[1][1], pts[2][0], pts[2][1],
                             min(xs), max(xs), min(ys), max(ys)))
            for k in range(3):
                cap_edges.add(tuple(sorted((f[k], f[(k + 1) % 3]))))
        for key in cap_edges:
            if key in perimeter_keys:
                continue
            a = proj[key[0]]
            b = proj[key[1]]
            dx, dy = b[0] - a[0], b[1] - a[1]
            elen = math.hypot(dx, dy)
            if elen < 1e-7:
                continue
            eps = min(4e-4, 0.05 * elen)
            nx, ny = -dy / elen, dx / elen
            mx, my = 0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])
            inside_both = True
            for sign in (-1.0, 1.0):
                px, py = mx + sign * eps * nx, my + sign * eps * ny
                hit = False
                for ax, ay, bx, by, cx, cy, x0, x1, y0, y1 in cap_tris:
                    if x0 - 1e-7 <= px <= x1 + 1e-7 and y0 - 1e-7 <= py <= y1 + 1e-7:
                        if _point_in_tri_2d(px, py, ax, ay, bx, by, cx, cy):
                            hit = True
                            break
                if not hit:
                    inside_both = False
                    break
            if not inside_both:
                perimeter_keys.add(key)

    if not perimeter_keys:
        return
    flags = [
        tuple(sorted((edge.vertices[0], edge.vertices[1]))) in perimeter_keys
        for edge in data.edges
    ]
    attr = data.attributes.get("freestyle_edge") or data.attributes.new("freestyle_edge", "BOOLEAN", "EDGE")
    attr.data.foreach_set("value", flags)


def geometry(name, mesh):
    # Reconnect UV and hard-normal seams for Freestyle. Keep original split normals per corner.
    vertices, lookup, mapping = [], {}, []
    for pos in triples(mesh["positions"]):
        key = tuple(round(v, 7) for v in pos)
        if key not in lookup:
            lookup[key] = len(vertices)
            vertices.append(pos)
        mapping.append(lookup[key])
    normals = list(triples(mesh["normals"]))
    tris = list(triples(mesh["indices"]))
    slots = [0] * len(tris)
    for start, count, slot in mesh["groups"]:
        slots[start // 3:(start + count) // 3] = [slot] * (count // 3)
    faces, corner_normals, face_slots = [], [], []
    for tri, slot in zip(tris, slots):
        face = tuple(mapping[index] for index in tri)
        if len(set(face)) < 3:
            continue
        faces.append(face)
        corner_normals.extend(normals[index] for index in tri)
        face_slots.append(slot)
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces, shade_flat=False)
    data.update()
    data.normals_split_custom_set(corner_normals)
    data.materials.append(None)
    data.materials.append(None)
    data.polygons.foreach_set("material_index", face_slots)
    _mark_cap_perimeter_edges(data, vertices, faces, face_slots)
    return data


def assign_pose(obj, pose):
    obj.location = pose["p"]
    q = pose["q"]
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = (q[3], q[0], q[1], q[2])
    if "s" in pose:
        obj.scale = pose["s"]


def load_asset(part, path, override, hidden=False):
    before = set(bpy.data.objects)
    result = bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=True)
    if "FINISHED" not in result:
        raise ValueError(f"GLB import failed for {path}")
    imported = set(bpy.data.objects) - before
    # Blender imports glTF Y-up data in its own Z-up basis. Undo that change once.
    axis = make_object("glTF Y-up")
    axis.parent = part
    axis.rotation_euler.x = -math.pi / 2
    axis.hide_render = hidden
    axis.hide_viewport = hidden
    for obj in imported:
        if obj.parent not in imported:
            obj.parent = axis
        obj.hide_render = hidden
        obj.hide_viewport = hidden
        if override and obj.type == "MESH":
            if not obj.material_slots:
                obj.data.materials.append(override)
            for slot in obj.material_slots:
                slot.material = override
    return [axis, *imported]


def main(compiled, output):
    s = json.loads(compiled.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.render.resolution_x, scene.render.resolution_y = s["width"], s["height"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15
    scene.render.dither_intensity = 0
    scene.render.fps = s["fps"]
    look = s.get("look")
    shadows = bool(look and look.get("shadows"))
    ao = bool(look and look.get("ao"))
    ink_width = None if look is None else look.get("outline_px", max(1, min(s["width"], s["height"])/540))
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 16
    if ao:
        scene.eevee.use_raytracing = True
        scene.eevee.use_fast_gi = True
        scene.eevee.fast_gi_method = "AMBIENT_OCCLUSION_ONLY"
        scene.eevee.ray_tracing_options.trace_max_roughness = 0
        scene.eevee.fast_gi_resolution = "1"
        scene.eevee.fast_gi_ray_count = 6
        scene.eevee.fast_gi_step_count = 16
        if hasattr(scene.eevee, "fast_gi_distance"):
            scene.eevee.fast_gi_distance = 0.85
        if hasattr(scene.eevee, "fast_gi_thickness_near"):
            scene.eevee.fast_gi_thickness_near = 0.25
        if hasattr(scene.eevee, "fast_gi_thickness_far"):
            scene.eevee.fast_gi_thickness_far = 0.785
    scene.world = bpy.data.worlds.new("Backdrop")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = linear_color(s["background"])
    scene.render.use_freestyle = ink_width != 0
    scene.render.line_thickness_mode = "ABSOLUTE"
    scene.render.line_thickness = max(0.65, min(s["width"], s["height"]) / 720) if look is None else 1.0
    fs = scene.view_layers[0].freestyle_settings
    fs.crease_angle = math.radians(145)
    line = fs.linesets[0] if fs.linesets else fs.linesets.new("Technical contours")
    if line.linestyle is None:
        line.linestyle = bpy.data.linestyles.new("Scene contours")
    line.select_silhouette = True
    line.select_border = True
    line.select_crease = True
    line.linestyle.color = linear_color((look or {}).get("outline_color", "#172131"))[:3]
    line.linestyle.thickness = ink_width or 1.0
    line.linestyle.alpha = 0.7
    line.linestyle.caps = "ROUND"
    mats = {name: material(name, conf) for name, conf in s["materials"].items()}
    default = material("Neutral", {"color": "#afbbc9"})
    meshes = {key: geometry(key, val) for key, val in s["meshes"].items()}
    cut_parts = bpy.data.collections.new("Capped solids")
    scene.collection.children.link(cut_parts)
    parts = {}
    changing = []
    for o in s["objects"]:
        hidden = not o.get("visible", True)
        part = make_object(o["id"], meshes.get(o.get("mesh")))
        part.hide_render = hidden
        part.hide_viewport = hidden
        if part.type == "MESH":
            if o.get("mesh_frames") or s["meshes"][o["mesh"]]["groups"]:
                cut_parts.objects.link(part)
            for slot, key in zip(part.material_slots, ("material", "cap")):
                slot.link = "OBJECT"
                slot.material = mats.get(o.get(key), default)
        nodes = [part]
        if o.get("asset"):
            nodes.extend(load_asset(part, compiled.parent / o["asset"], mats.get(o.get("material")), hidden=hidden))
        if "prior_visible" in o:
            changing.append((nodes, o["prior_visible"], not hidden))
        parts[o["id"]] = part
    if cut_parts.objects and scene.render.use_freestyle:
        # CSG triangulation can introduce T-junctions on an otherwise unbroken
        # planar cap. Use marked true-perimeter edges plus silhouette/crease.
        line.select_by_collection = True
        line.collection = cut_parts
        line.collection_negation = "EXCLUSIVE"
        solid_line = fs.linesets.new("Closed cutaway contours")
        solid_line.linestyle = line.linestyle
        solid_line.select_by_collection = True
        solid_line.collection = cut_parts
        solid_line.select_silhouette = True
        solid_line.select_crease = True
        solid_line.select_border = False
        solid_line.select_edge_mark = True
    for o in s["objects"]:
        if o.get("parent"):
            parts[o["id"]].parent = parts[o["parent"]]
    for i, (direction, power) in enumerate([((3,5,5),2.05),((-4,2,2),1),((1,3,-4),1.2),((0,-4,2),0.4)]):
        data = bpy.data.lights.new(f"Studio {i}", "SUN")
        data.energy = power
        data.use_shadow = shadows and i == 0
        if data.use_shadow:
            data.angle = math.radians(1.0)
        light = make_object(data.name, data)
        light.rotation_euler = (-Vector(direction)).to_track_quat("-Z", "Y").to_euler()
    perspective = s.get("camera", {}).get("projection", s["cameras"][0].get("projection")) == "perspective"
    camera = make_object("Production camera", bpy.data.cameras.new("Projection"))
    camera.data.type = "PERSP" if perspective else "ORTHO"
    camera.data.clip_start, camera.data.clip_end = 0.001, 10000
    # VERTICAL gives the same vertical world height irrespective of aspect ratio.
    camera.data.sensor_fit = "VERTICAL"
    scene.camera = camera
    for frame in range(s["frames"]):
        cp = s["cameras"][frame]
        assign_pose(camera, cp)
        if perspective:
            angle = math.radians(cp.get("fov_y", s.get("camera", {}).get("fov_y",45)))
            camera.data.lens = camera.data.sensor_height / (2*math.tan(angle/2))
        else:
            camera.data.ortho_scale = cp["span"]
        for o in s["objects"]:
            poses = o["poses"]
            assign_pose(parts[o["id"]], poses[frame] if len(poses) > 1 else poses[0])
            if o.get("mesh_frames"):
                mesh = meshes[o["mesh_frames"][frame]]
                part = parts[o["id"]]
                if part.data != mesh:
                    part.data = mesh
                    for slot, key in zip(part.material_slots, ("material", "cap")):
                        slot.link = "OBJECT"
                        slot.material = mats.get(o.get(key), default)
        weight = s["reveal_weights"][frame] if changing else 1
        # Both plates share this exact camera, light rig, and animated transforms.
        # Only the visibility of the changed assembly differs.
        passes = [(False, "frame")] if weight >= 1 else [(True, "frame")]
        if 0 < weight < 1:
            passes = [(True, "prior"), (False, "frame")]
        for prior, prefix in passes:
            for nodes, old, new in changing:
                for node in nodes:
                    node.hide_render = node.hide_viewport = not (old if prior else new)
            bpy.context.view_layer.update()
            scene.render.filepath = str(output / f"{prefix}_{frame:06d}.png")
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    main(*(Path(arg) for arg in args))
