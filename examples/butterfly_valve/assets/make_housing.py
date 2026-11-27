"""Rebuild the original, sectioned teaching model using Blender in background mode."""
import math
from pathlib import Path

import bmesh
import bpy


def material(name, hex_color, metallic=0.0, roughness=0.45):
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*linear, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*linear, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return mat


def sector(name, stations, inner_radius, outer_mat, inner_mat, cut_mat):
    """Sweep a variable-radius profile over a 206-degree arc with clean caps and smooth arc normals."""
    samples = 82
    outer = list(stations)
    unique_xs = []
    outer_to_ux = []
    for x, _ in outer:
        if not unique_xs or abs(x - unique_xs[-1]) > 1e-7:
            unique_xs.append(x)
        outer_to_ux.append(len(unique_xs) - 1)
    inner = [(x, inner_radius) for x in reversed(unique_xs)]
    profile = [*outer, *inner]
    rings = len(profile)
    k = len(outer)
    m = len(unique_xs)
    vertices, faces, roles, face_smooth = [], [], [], []
    for x, radius in profile:
        for i in range(samples + 1):
            angle = math.radians(-193 + 206 * i / samples)
            vertices.append((x, -radius * math.sin(angle), radius * math.cos(angle)))

    def index(j, i):
        return (j % rings) * (samples + 1) + i

    # Swept bands along the 206-degree arc.
    for j in range(rings):
        is_inner = k <= j < rings - 1
        if j < k - 1:
            dx = abs(outer[j + 1][0] - outer[j][0])
            dr = abs(outer[j + 1][1] - outer[j][1])
            is_curved = dx > 1e-6 or dr < 1e-6
        else:
            is_curved = is_inner
        for i in range(samples):
            faces.append([index(j, i), index(j, i + 1), index(j + 1, i + 1), index(j + 1, i)])
            roles.append(1 if is_inner else 0)
            face_smooth.append(is_curved)

    # Clean convex/triangular strips across both flat section caps (zero concave ngons).
    for i in (0, samples):
        for j in range(k - 1):
            u0 = k + (m - 1 - outer_to_ux[j])
            u1 = k + (m - 1 - outer_to_ux[j + 1])
            if u0 == u1:
                face = [index(j, i), index(j + 1, i), index(u0, i)] if i == 0 else [index(j, i), index(u0, i), index(j + 1, i)]
            elif i == 0:
                face = [index(j, i), index(j + 1, i), index(u1, i), index(u0, i)]
            else:
                face = [index(j, i), index(u0, i), index(u1, i), index(j + 1, i)]
            faces.append(face)
            roles.append(2)
            face_smooth.append(False)

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    for mat in (outer_mat, inner_mat, cut_mat):
        mesh.materials.append(mat)
    for polygon, role, smooth in zip(mesh.polygons, roles, face_smooth):
        polygon.material_index = role
        polygon.use_smooth = smooth

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # Compute exact circumferential split normals per curved band while preserving hard bevel/cap seams.
    corner_normals = []
    swept_count = rings * samples
    band_normals = {}
    for j in range(rings):
        for i in range(samples):
            fi = j * samples + i
            if face_smooth[fi]:
                band_normals[(j, i)] = mesh.polygons[fi].normal.copy()
    for fi, poly in enumerate(mesh.polygons):
        if fi < swept_count and face_smooth[fi]:
            j = fi // samples
            i = fi % samples
            i_prev = max(0, i - 1)
            i_next = min(samples - 1, i + 1)
            n_left = band_normals[(j, i)] + band_normals[(j, i_prev)]
            n_right = band_normals[(j, i)] + band_normals[(j, i_next)]
            n_left = n_left.normalized() if n_left.length > 1e-8 else poly.normal.copy()
            n_right = n_right.normalized() if n_right.length > 1e-8 else poly.normal.copy()
            corner_normals.extend([n_left, n_right, n_right, n_left])
        else:
            n_flat = poly.normal.copy()
            corner_normals.extend([n_flat] * len(poly.vertices))
    mesh.normals_split_custom_set(corner_normals)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


bpy.ops.wm.read_factory_settings(use_empty=True)
enamel = material("Enamel · deep petrol", "32636F", 0.12, 0.47)
bore = material("Bore · glazed slate", "67858D", 0.05, 0.52)
cut = material("Machined section · ivory", "E7DAB6", 0.08, 0.5)
rubber = material("Gaskets · blue charcoal", "26353B", 0.0, 0.74)
alloy = material("Pipe · satin steel", "A4AFAD", 0.28, 0.48)
fastener = material("Fasteners · anthracite", "44535A", 0.22, 0.46)
sector("Central casting", [(-0.42, 0.95), (-0.37, 1.0), (-0.31, 1.0),
       (-0.23, 0.94), (0.23, 0.94), (0.31, 1.0), (0.37, 1.0), (0.42, 0.95)],
       0.81, enamel, bore, cut)
for side in (-1, 1):
    def mirrored(stations):
        return sorted((side * x, r) for x, r in stations)
    sector(f"Gasket {side}", mirrored([(0.422, 0.93), (0.451, 0.93)]), 0.80,
           rubber, rubber, rubber)
    sector(f"Flanged spool {side}", mirrored([(0.453, 1.015), (0.47, 1.04), (0.58, 1.04),
           (0.60, 1.01), (0.60, 0.91), (0.70, 0.87), (1.42, 0.87), (1.46, 0.85)]),
           0.80, alloy, bore, cut)
    for i, degrees in enumerate([-164, -127, -90, -53, -16]):
        a = math.radians(degrees)
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.059, depth=0.048,
            location=(side * 0.615, -0.956 * math.sin(a), 0.956 * math.cos(a)),
            rotation=(0, math.pi / 2, 0))
        bolt = bpy.context.object
        bolt.name = f"Flange bolt {side} {i}"
        bolt.data.materials.append(fastener)
destination = Path(__file__).resolve().parent / "sectioned_housing.glb"
bpy.ops.export_scene.gltf(filepath=str(destination), export_format="GLB",
                          export_yup=True, export_animations=False)
