"""Headless Blender 5.2 LTS Cutaway Dishwasher Scene Builder & Renderer (Pipeline B)."""

from __future__ import annotations

import json
import math
import os
import sys
import time
import bpy
from mathutils import Matrix, Vector

WIDTH = 1080
HEIGHT = 1920
FPS = 30


def clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = clamp01((x - edge0) / max(0.0001, edge1 - edge0))
    return t * t * (3.0 - 2.0 * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_rgba(hex_str: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    r = srgb_to_linear(int(h[0:2], 16) / 255.0)
    g = srgb_to_linear(int(h[2:4], 16) / 255.0)
    b = srgb_to_linear(int(h[4:6], 16) / 255.0)
    return (r, g, b, alpha)


def make_mat(
    name: str,
    hex_color: str,
    roughness: float = 0.82,
    metallic: float = 0.08,
    alpha: float = 1.0,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    rgba = hex_to_rgba(hex_color, alpha)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
        if emission_strength > 0 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = rgba
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0:
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        mat.use_backface_culling = False
    return mat


def three_to_blender(pt: tuple[float, float, float]) -> Vector:
    """Convert Three.js (X right, Y up, Z front) to Blender (X right, Y back, Z up)."""
    return Vector((pt[0], -pt[2], pt[1]))


def eval_catmull_rom(pts: list[Vector], u: float) -> Vector:
    n = len(pts) - 1
    scaled = clamp01(u) * n
    seg = min(n - 1, int(scaled))
    t = scaled - seg
    p0 = pts[max(0, seg - 1)]
    p1 = pts[seg]
    p2 = pts[min(n, seg + 1)]
    p3 = pts[min(n, seg + 2)]
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def get_camera_pose_for_time(time_sec: float) -> tuple[Vector, Vector]:
    t12 = smoothstep(3.1, 4.2, time_sec)
    t23 = smoothstep(6.7, 7.8, time_sec)
    sway_x = math.sin(time_sec * 0.55) * 0.18

    p1 = (2.35, 0.72, 6.85)
    p2 = (1.55, -0.15, 5.15)
    p3 = (1.95, -0.35, 6.15)

    l1 = (0.0, -0.15, 0.0)
    l2 = (-0.05, -0.42, 0.05)
    l3 = (0.0, -0.78, 0.0)

    pos12 = (lerp(p1[0], p2[0], t12), lerp(p1[1], p2[1], t12), lerp(p1[2], p2[2], t12))
    pos3 = (
        lerp(pos12[0], p3[0], t23) + sway_x,
        lerp(pos12[1], p3[1], t23),
        lerp(pos12[2], p3[2], t23),
    )

    tar12 = (lerp(l1[0], l2[0], t12), lerp(l1[1], l2[1], t12), lerp(l1[2], l2[2], t12))
    tar3 = (lerp(tar12[0], l3[0], t23), lerp(tar12[1], l3[1], t23), lerp(tar12[2], l3[2], t23))
    return three_to_blender(pos3), three_to_blender(tar3)


def add_box(
    name: str,
    size_xyz_three: tuple[float, float, float],
    pos_three: tuple[float, float, float],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
    bevel: float = 0.012,
) -> bpy.types.Object:
    sx, sy, sz = size_xyz_three
    loc = three_to_blender(pos_three)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (sx, sz, sy)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if bevel > 0:
        mod = obj.modifiers.new(name="Bevel", type="BEVEL")
        mod.width = bevel
        mod.segments = 2
    if parent:
        obj.parent = parent
    return obj


def add_cylinder(
    name: str,
    radius: float,
    height: float,
    pos_three: tuple[float, float, float],
    mat: bpy.types.Material,
    rot_euler_blender: tuple[float, float, float] = (0.0, 0.0, 0.0),
    vertices: int = 28,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    loc = three_to_blender(pos_three)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices, radius=radius, depth=height, location=loc, rotation=rot_euler_blender
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def add_curve_tube(
    name: str,
    pts_three: list[tuple[float, float, float]],
    radius: float,
    mat: bpy.types.Material,
) -> tuple[bpy.types.Object, list[Vector]]:
    b_pts = [three_to_blender(p) for p in pts_three]
    curve_data = bpy.data.curves.new(name=f"{name}_curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 6
    spline = curve_data.splines.new(type="NURBS")
    spline.points.add(len(b_pts) - 1)
    for idx, pt in enumerate(b_pts):
        spline.points[idx].co = (pt.x, pt.y, pt.z, 1.0)
    spline.use_endpoint_u = True
    spline.order_u = min(4, len(b_pts))
    obj = bpy.data.objects.new(name, curve_data)
    obj.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(obj)
    return obj, b_pts


def main() -> None:
    argv = sys.argv
    if "--" in argv:
        args = argv[argv.index("--") + 1 :]
    else:
        args = []
    out_dir = args[0] if len(args) > 0 else "build/exp01-frames"
    total_dur = float(args[1]) if len(args) > 1 else 11.0286
    total_frames = max(30, int(math.ceil(total_dur * FPS)))

    os.makedirs(out_dir, exist_ok=True)

    # Reset factory scene cleanly
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = total_frames

    # Select EEVEE engine in Blender 5.2 LTS
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else engines[0]
    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 16
        if hasattr(scene.eevee, "use_raytracing"):
            scene.eevee.use_raytracing = False

    # Standard color management for vibrant illustration palette (not washed-out AgX)
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

    # Enable Freestyle Technical Black Line Art (Hat Dau Tri Thuc cutaway border style)
    scene.render.use_freestyle = True
    scene.render.line_thickness_mode = "ABSOLUTE"
    scene.render.line_thickness = 2.3
    vl = scene.view_layers[0]
    vl.use_freestyle = True
    fs = vl.freestyle_settings
    fs.crease_angle = math.radians(136)
    lineset = fs.linesets[0] if len(fs.linesets) > 0 else fs.linesets.new("TechLineArt")
    lineset.select_silhouette = True
    lineset.select_border = True
    lineset.select_crease = True
    if hasattr(lineset, "select_material_boundary"):
        lineset.select_material_boundary = True
    if lineset.linestyle:
        lineset.linestyle.color = (0.08, 0.09, 0.11)
        lineset.linestyle.thickness = 2.3

    # World background color
    world = bpy.data.worlds.new("CutawayWorld")
    scene.world = world
    world.use_nodes = True
    bg_node = world.node_tree.nodes.get("Background")
    if bg_node:
        bg_node.inputs[0].default_value = hex_to_rgba("#DCD3C0", 1.0)
        bg_node.inputs[1].default_value = 0.95

    # Studio Lighting
    key_data = bpy.data.lights.new(name="KeySun", type="SUN")
    key_data.energy = 2.8
    key_data.angle = math.radians(12)
    key_obj = bpy.data.objects.new(name="KeySun", object_data=key_data)
    scene.collection.objects.link(key_obj)
    key_obj.rotation_euler = (math.radians(48), math.radians(-18), math.radians(24))

    fill_data = bpy.data.lights.new(name="FillSun", type="SUN")
    fill_data.energy = 1.25
    fill_obj = bpy.data.objects.new(name="FillSun", object_data=fill_data)
    scene.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = (math.radians(65), math.radians(35), math.radians(-30))

    # Materials matching Hat Dau Tri Thuc palette
    mat_wall = make_mat("WallCream", "#E6DEC8", roughness=0.92)
    mat_grid = make_mat("TileGrid", "#C5BBA4", roughness=0.9)
    mat_wood = make_mat("FloorWood", "#8E6D52", roughness=0.85)
    mat_counter = make_mat("CounterTop", "#C8C1B4", roughness=0.8)
    mat_shell_back = make_mat("ShellBack", "#7C8591", roughness=0.78)
    mat_shell_side = make_mat("ShellSide", "#8A93A0", roughness=0.78)
    mat_tub_floor = make_mat("TubFloor", "#9AA3AE", roughness=0.75)
    mat_base = make_mat("BasePlate", "#57606A", roughness=0.8)
    mat_door = make_mat("FrontDoor", "#B4BCC6", roughness=0.75)
    mat_glass_bay = make_mat("UnderBayGlass", "#94A3B8", roughness=0.25, alpha=0.26)
    mat_water_pool = make_mat("WaterPool", "#4EB8E5", roughness=0.2, alpha=0.68)
    mat_pump_body = make_mat("PumpBody", "#8C95A0", roughness=0.65, metallic=0.2)
    mat_pump_cap = make_mat("PumpCap", "#3A414A", roughness=0.75)
    mat_filter = make_mat("SumpFilter", "#6C7682", roughness=0.7)
    mat_resin_box = make_mat("ResinBox", "#CBD5E1", roughness=0.3, alpha=0.32)
    mat_resin_bead = make_mat("ResinBead", "#EAA13A", roughness=0.5)
    mat_pipe = make_mat("SupplyPipe", "#E2E8F0", roughness=0.4, alpha=0.62)
    mat_ret_pipe = make_mat("ReturnPipe", "#7DD3FC", roughness=0.4, alpha=0.55)
    mat_rack = make_mat("RackMetal", "#707882", roughness=0.65, metallic=0.15)
    mat_wheel = make_mat("CasterWheel", "#2C323B", roughness=0.8)
    mat_plate = make_mat("CeramicPlate", "#F3EFE6", roughness=0.45)
    mat_stain = make_mat("FoodStain", "#D9A73A", roughness=0.75)
    mat_arm = make_mat("SprayArm", "#88929E", roughness=0.6)
    mat_nozzle = make_mat("NozzleDark", "#22272E", roughness=0.8)
    mat_white_dot = make_mat("TracerDot", "#FFFFFF", roughness=0.2, emission_strength=0.6)
    mat_cyan_drop = make_mat("WaterDrop", "#67E8F9", roughness=0.2, emission_strength=0.35)

    # 1. Room Stage
    add_box("BackWall", (14.0, 18.0, 0.1), (0.0, 1.0, -2.18), mat_wall, bevel=0.0)
    for gx in [x * 0.85 for x in range(-5, 6)]:
        add_box(f"GridV_{gx:.1f}", (0.02, 12.0, 0.02), (gx, 1.0, -2.12), mat_grid, bevel=0.0)
    for gy in [y * 0.85 for y in range(-4, 7)]:
        add_box(f"GridH_{gy:.1f}", (10.0, 0.02, 0.02), (0.0, gy, -2.12), mat_grid, bevel=0.0)
    add_box("WoodFloor", (12.0, 2.2, 6.5), (0.0, -3.45, -0.2), mat_wood, bevel=0.02)
    add_box("CounterSlab", (4.3, 0.22, 2.65), (0.0, 1.98, -0.15), mat_counter, bevel=0.02)

    # 2. Cutaway Dishwasher Shell
    add_box("CabinetBack", (2.74, 4.15, 0.14), (0.0, -0.22, -1.25), mat_shell_back)
    add_box("CabinetLeft", (0.16, 4.15, 2.35), (-1.36, -0.22, -0.15), mat_shell_side)
    add_box("CabinetRight", (0.16, 4.15, 2.35), (1.36, -0.22, -0.15), mat_shell_side)
    add_box("TubFloorDivider", (2.6, 0.14, 2.28), (0.0, -0.82, -0.15), mat_tub_floor)
    add_box("MachineBase", (2.8, 0.14, 2.38), (0.0, -2.28, -0.15), mat_base)
    add_box("UnderBayGlassPanel", (2.58, 1.32, 0.06), (0.0, -1.55, 0.96), mat_glass_bay, bevel=0.005)

    front_door = add_box("FrontDoorCutaway", (2.84, 2.68, 0.14), (0.0, 0.52, 1.05), mat_door)
    water_pool = add_box("WaterPool", (2.52, 0.18, 2.18), (0.0, -0.68, -0.15), mat_water_pool, bevel=0.005)

    # 3. Under-Tub Pump, Sump Filter, Resin Beads & Pipes
    add_cylinder("SumpFilterBody", 0.26, 0.42, (-0.15, -0.98, 0.05), mat_filter)
    add_cylinder("SumpFilterRim", 0.34, 0.08, (-0.15, -0.73, 0.05), mat_pump_cap)

    pump_x, pump_y, pump_z = -0.68, -1.62, 0.05
    add_cylinder(
        "WashPumpMotor",
        0.34,
        0.72,
        (pump_x, pump_y, pump_z),
        mat_pump_body,
        rot_euler_blender=(0.0, math.pi / 2, 0.0),
    )
    add_cylinder(
        "WashPumpEndCap",
        0.37,
        0.34,
        (pump_x - 0.46, pump_y, pump_z),
        mat_pump_cap,
        rot_euler_blender=(0.0, math.pi / 2, 0.0),
    )
    add_box("PumpFootL", (0.18, 0.25, 0.55), (pump_x - 0.15, pump_y - 0.38, pump_z), mat_pump_cap)
    add_box("PumpFootR", (0.18, 0.25, 0.55), (pump_x + 0.22, pump_y - 0.38, pump_z), mat_pump_cap)

    # Translucent Resin Tank + 54 Orange Spheres (shared mesh for speed)
    rx, ry, rz = 0.64, -1.68, 0.18
    add_box("ResinSoftenerTank", (1.02, 0.72, 0.78), (rx, ry, rz), mat_resin_box, bevel=0.008)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=10, radius=0.068, location=(0, 0, -10))
    proto_bead = bpy.context.active_object
    proto_bead.data.materials.append(mat_resin_bead)
    bead_mesh = proto_bead.data
    scene.collection.objects.unlink(proto_bead)
    for ix in range(6):
        for iy in range(3):
            for iz in range(3):
                b_obj = bpy.data.objects.new(f"Bead_{ix}_{iy}_{iz}", bead_mesh)
                b_obj.location = three_to_blender(
                    (rx - 0.38 + ix * 0.15, ry - 0.20 + iy * 0.15, rz - 0.18 + iz * 0.17)
                )
                scene.collection.objects.link(b_obj)

    _, supply_pts_b = add_curve_tube(
        "SupplyPipe",
        [
            (pump_x + 0.35, pump_y + 0.05, pump_z),
            (-0.18, -1.52, -0.25),
            (0.0, -1.12, -0.18),
            (0.0, -0.45, -0.05),
        ],
        0.092,
        mat_pipe,
    )
    _, return_pts_b = add_curve_tube(
        "ReturnPipe",
        [
            (-0.15, -0.78, 0.05),
            (-0.18, -1.25, 0.12),
            (-0.42, -1.42, 0.12),
            (pump_x - 0.05, pump_y + 0.08, pump_z + 0.05),
        ],
        0.085,
        mat_ret_pipe,
    )

    # 4. Wire Racks, Ceramic Plates, Food Stains & Spinning Spray Arms
    stain_objs: list[bpy.types.Object] = []

    def build_rack_and_plates(rack_y: float, prefix: str, is_lower: bool) -> None:
        add_box(f"{prefix}_FrontBar1", (2.34, 0.065, 0.065), (0.0, rack_y, 0.80), mat_rack)
        add_box(f"{prefix}_FrontBar2", (2.34, 0.065, 0.065), (0.0, rack_y + 0.24, 0.80), mat_rack)
        add_box(f"{prefix}_BackBar", (2.34, 0.065, 0.065), (0.0, rack_y, -0.90), mat_rack)
        add_box(f"{prefix}_LeftBar", (0.065, 0.065, 1.74), (-1.14, rack_y, -0.05), mat_rack)
        add_box(f"{prefix}_RightBar", (0.065, 0.065, 1.74), (1.14, rack_y, -0.05), mat_rack)
        for wz in (-0.60, 0.50):
            add_cylinder(
                f"{prefix}_WheelL_{wz}",
                0.11,
                0.08,
                (-1.18, rack_y - 0.06, wz),
                mat_wheel,
                rot_euler_blender=(0.0, math.pi / 2, 0.0),
                vertices=18,
            )
            add_cylinder(
                f"{prefix}_WheelR_{wz}",
                0.11,
                0.08,
                (1.18, rack_y - 0.06, wz),
                mat_wheel,
                rot_euler_blender=(0.0, math.pi / 2, 0.0),
                vertices=18,
            )

        plate_xs = [-0.72, -0.36, 0.02, 0.40, 0.78] if is_lower else [-0.65, -0.20, 0.25, 0.70]
        rad = 0.52 if is_lower else 0.40
        for idx, px in enumerate(plate_xs):
            add_cylinder(
                f"{prefix}_Plate_{idx}",
                rad,
                0.07,
                (px, rack_y + 0.40, 0.0),
                mat_plate,
                rot_euler_blender=(math.radians(8), math.radians(78), math.radians(-12)),
                vertices=32,
            )
            if is_lower and 1 <= idx <= 3:
                for s_idx, (dy, dz) in enumerate([(0.06, 0.08), (-0.08, 0.14), (0.13, -0.06)]):
                    bpy.ops.mesh.primitive_uv_sphere_add(
                        segments=14,
                        ring_count=10,
                        radius=0.09 - s_idx * 0.012,
                        location=three_to_blender((px + 0.05, rack_y + 0.40 + dy, dz)),
                    )
                    st = bpy.context.active_object
                    st.name = f"Stain_{idx}_{s_idx}"
                    st.scale = (0.35, 1.0, 1.0)
                    st.data.materials.append(mat_stain)
                    stain_objs.append(st)

    build_rack_and_plates(-0.12, "LowerRack", True)
    build_rack_and_plates(1.02, "UpperRack", False)

    def build_spray_arm(arm_y: float, name: str) -> bpy.types.Object:
        pivot = bpy.data.objects.new(name, None)
        pivot.location = three_to_blender((0.0, arm_y, -0.05))
        scene.collection.objects.link(pivot)

        hub = add_cylinder(f"{name}_Hub", 0.15, 0.14, (0.0, 0.0, 0.0), mat_filter)
        hub.location = (0.0, 0.0, 0.0)
        hub.parent = pivot

        bar = add_box(f"{name}_Bar", (1.92, 0.09, 0.22), (0.0, 0.0, 0.0), mat_arm)
        bar.location = (0.0, 0.0, 0.0)
        bar.parent = pivot

        for n_idx, nx in enumerate([-0.78, -0.52, -0.26, 0.26, 0.52, 0.78]):
            nz = add_box(f"{name}_Noz_{n_idx}", (0.085, 0.085, 0.085), (0.0, 0.0, 0.0), mat_nozzle)
            nz.location = (nx, ((n_idx % 2) * 2 - 1) * 0.03, 0.075)
            nz.parent = pivot
        return pivot

    lower_arm = build_spray_arm(-0.42, "LowerSprayArm")
    upper_arm = build_spray_arm(0.74, "UpperSprayArm")

    # 5. Shared Mesh Instances for White Pipe Tracer Dots & Cyan Spray Droplets
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=10, radius=0.052, location=(0, 0, -10))
    proto_dot = bpy.context.active_object
    proto_dot.data.materials.append(mat_white_dot)
    dot_mesh = proto_dot.data
    scene.collection.objects.unlink(proto_dot)

    supply_dots: list[bpy.types.Object] = []
    for i in range(14):
        d_obj = bpy.data.objects.new(f"SupplyDot_{i}", dot_mesh)
        scene.collection.objects.link(d_obj)
        supply_dots.append(d_obj)

    return_dots: list[bpy.types.Object] = []
    for i in range(10):
        d_obj = bpy.data.objects.new(f"ReturnDot_{i}", dot_mesh)
        scene.collection.objects.link(d_obj)
        return_dots.append(d_obj)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=10, radius=0.048, location=(0, 0, -10))
    proto_drop = bpy.context.active_object
    proto_drop.data.materials.append(mat_cyan_drop)
    drop_mesh = proto_drop.data
    scene.collection.objects.unlink(proto_drop)

    nozzle_list = [-0.78, -0.52, -0.26, 0.26, 0.52, 0.78]
    droplet_specs = []
    for i in range(56):
        dm = bpy.data.objects.new(f"CyanDrop_{i}", drop_mesh)
        scene.collection.objects.link(dm)
        droplet_specs.append(
            {
                "obj": dm,
                "arm_index": 0 if i < 38 else 1,
                "nozzle_x": nozzle_list[i % len(nozzle_list)],
                "nozzle_z": ((i % 3) - 1) * 0.04,
                "phase": (i * 0.173) % 1.0,
                "speed": 0.75 + (i % 5) * 0.11,
                "spread_x": ((i % 7) - 3) * 0.08,
                "spread_z": ((i % 5) - 2) * 0.09,
            }
        )

    # 6. Camera with Track-To target
    cam_data = bpy.data.cameras.new(name="CutawayCamera")
    cam_data.lens_unit = "FOV"
    cam_data.angle = math.radians(36.0)
    cam_obj = bpy.data.objects.new("CutawayCamera", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    cam_target = bpy.data.objects.new("CameraTarget", None)
    scene.collection.objects.link(cam_target)
    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = cam_target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    def apply_frame_state(frame_num: int) -> None:
        time_sec = (frame_num - 1) / float(FPS)

        # Camera pose
        c_pos, c_tar = get_camera_pose_for_time(time_sec)
        cam_obj.location = c_pos
        cam_target.location = c_tar

        # Front door cutaway peel-open
        open_t = smoothstep(0.15, 1.35, time_sec)
        front_door.location = three_to_blender((-open_t * 3.4, 0.52, 1.05 + open_t * 0.6))
        front_door.hide_render = open_t >= 0.98

        # Spray arm rotation around vertical Z axis in Blender
        spin_active = smoothstep(0.8, 2.2, time_sec)
        arm_angle = time_sec * 4.2 * spin_active
        lower_arm.rotation_euler = (0.0, 0.0, arm_angle)
        upper_arm.rotation_euler = (0.0, 0.0, -arm_angle * 0.85)

        water_pool.location = three_to_blender((0.0, -0.68 + math.sin(time_sec * 4.0) * 0.012, -0.15))

        # Supply & Return white tracer dots
        for idx, dot in enumerate(supply_dots):
            u = (idx / len(supply_dots) + time_sec * 0.68) % 1.0
            dot.location = eval_catmull_rom(supply_pts_b, u)
            dot.hide_render = time_sec < 0.9

        for idx, dot in enumerate(return_dots):
            u = (idx / len(return_dots) + time_sec * 0.58) % 1.0
            dot.location = eval_catmull_rom(return_pts_b, u)
            dot.hide_render = time_sec < 1.2

        # Cyan droplets trajectory
        is_filter_phase = smoothstep(6.8, 7.6, time_sec)
        for d in droplet_specs:
            cycle = (d["phase"] + time_sec * d["speed"]) % 1.0
            arm_y = -0.42 if d["arm_index"] == 0 else 0.74
            angle = arm_angle if d["arm_index"] == 0 else -arm_angle * 0.85
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            wx = d["nozzle_x"] * cos_a - d["nozzle_z"] * sin_a
            wz = -0.05 + d["nozzle_x"] * sin_a + d["nozzle_z"] * cos_a

            if cycle < 0.62:
                up_t = cycle / 0.62
                y_off = math.sin(up_t * math.pi * 0.5) * 0.92
            else:
                down_t = (cycle - 0.62) / 0.38
                y_off = (1.0 - down_t * down_t) * 0.92 - down_t * 0.32

            pull = is_filter_phase * smoothstep(0.55, 0.98, cycle)
            raw_x = wx + d["spread_x"] * cycle
            raw_z = wz + d["spread_z"] * cycle
            raw_y = arm_y + 0.08 + y_off

            fx = lerp(raw_x, -0.15, pull * 0.7)
            fy = lerp(raw_y, -0.74, pull * 0.5)
            fz = lerp(raw_z, 0.05, pull * 0.7)
            d["obj"].location = three_to_blender((fx, fy, fz))
            d["obj"].hide_render = time_sec < 1.1

        # Shrink yellow plate stains
        clean_p = smoothstep(3.8, 8.8, time_sec)
        for idx, st in enumerate(stain_objs):
            s = max(0.01, 1.0 - clean_p * (0.72 + (idx % 3) * 0.09))
            st.scale = (0.35 * s, s, s)
            st.hide_render = s <= 0.08

    # Render frame sequence directly with per-frame timing benchmark
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15

    t_start = time.perf_counter()
    frame_times: list[float] = []
    for f in range(1, total_frames + 1):
        ft0 = time.perf_counter()
        scene.frame_set(f)
        apply_frame_state(f)
        scene.render.filepath = os.path.join(out_dir, f"frame_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        ft1 = time.perf_counter()
        frame_times.append(ft1 - ft0)
        if f % 30 == 0 or f == total_frames:
            print(
                f"[BLENDER_BENCH] Frame {f}/{total_frames} rendered in {ft1 - ft0:.3f}s "
                f"(elapsed {ft1 - t_start:.1f}s)",
                flush=True,
            )

    total_wall = time.perf_counter() - t_start
    perf_summary = {
        "total_frames": total_frames,
        "total_render_sec": round(total_wall, 3),
        "avg_sec_per_frame": round(sum(frame_times) / len(frame_times), 4),
        "max_sec_per_frame": round(max(frame_times), 4),
        "min_sec_per_frame": round(min(frame_times), 4),
    }
    with open(os.path.join(out_dir, "blender_perf.json"), "w", encoding="utf-8") as fp:
        json.dump(perf_summary, fp, indent=2)
    print("BLENDER_RENDER_DONE:", json.dumps(perf_summary), flush=True)


if __name__ == "__main__":
    main()
