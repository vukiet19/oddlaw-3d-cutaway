"""Build original static, Y-up GLBs for the three everyday cutaway recipes.

Run Blender in background with this file as its Python script. Static meshes
supply the shape and finish. The episode YAML supplies the cameras and motion.
"""
from argparse import ArgumentParser
from math import cos, pi, sin
from pathlib import Path
import sys

import bpy
import bmesh
from mathutils import Vector


DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "examples"

COLORS = {
    "plaster": "#D9D7CA", "grout": "#ADB5A8", "ivory-tile": "#D7E2D6",
    "sage-tile": "#B4CEC0", "floor-tile": "#8D9FA3", "stone-trim": "#D1CEB9",
    "porcelain": "#F1EEE3", "section": "#E7BC8D", "trap-wall": "#B6C8C9",
    "ink": "#223840", "chrome": "#B3C9CE", "window": "#AECBD1",
    "walnut": "#8A6046", "walnut-seam": "#795139", "walnut-edge": "#664530",
    "sage-paint": "#78918B", "towel": "#AE634B", "mat": "#4B7771",
    "green": "#4F7560", "green-pale": "#7B9A77", "pot": "#C19B7F",
    "soap": "#DEA870", "paper": "#EAE0C9",
    "jacket": "#315863", "jacket-dark": "#234550", "jacket-light": "#456978",
    "lining": "#766953", "stitch": "#759499", "tape": "#546F70",
    "slider": "#9CA8A6", "slider-dark": "#697F82", "divider": "#D9AA74", "tooth": "#D1D1BC",
    "counter": "#D8D5C9", "backsplash": "#D6DFDA", "joint": "#B5C5C0",
    "cabinet": "#819B91", "cabinet-inset": "#91A99E", "cabinet-edge": "#556E64",
    "steel": "#A4BBC1", "steel-dark": "#6D858B", "rubber": "#2E4344",
    "rack": "#809DA0", "plate": "#EAE4D5", "blue-plate": "#718E99",
    "cup": "#D5A16D", "arm": "#7895A0", "nozzle": "#8AA9AB", "floor": "#AB9B86",
    "water": "#28C7EF",
}

TRAP = [
    (0, .199, -.034), (0, .155, -.095), (0, .155, -.156),
    (0, .209, -.205), (0, .273, -.249), (0, .278, -.287),
    (0, .230, -.315), (0, .133, -.323), (0, .025, -.323), (0, -.055, -.323),
]

# y, width radius, front/back radius, longitudinal center
BOWL_OUTER = [
    (.205, .077, .093, -.041), (.220, .101, .126, .005), (.257, .133, .163, .052),
    (.300, .165, .207, .087), (.355, .187, .232, .105), (.406, .198, .238, .111),
    (.437, .193, .235, .112), (.450, .188, .228, .113),
]
BOWL_INNER = [
    (.204, .030, .040, -.034), (.224, .064, .092, .008), (.256, .100, .126, .049),
    (.304, .136, .170, .087), (.359, .159, .197, .102), (.408, .173, .211, .112),
    (.435, .174, .211, .113), (.450, .174, .211, .113),
]


def real(xyz):
    """Convert recipe X-right, Y-up, Z-front to Blender's Z-up basis."""
    x, y, z = xyz
    return x, -z, y


def rgb(color):
    srgb = [int(color[n:n + 2], 16) / 255 for n in (1, 3, 5)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + .055) / 1.055) ** 2.4 for v in srgb)


def mat(name):
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    color = (*rgb(COLORS[name]), 1)
    material.diffuse_color = color
    principled = material.node_tree.nodes.get("Principled BSDF")
    principled.inputs["Base Color"].default_value = color
    metals = {"chrome", "slider", "slider-dark", "steel", "steel-dark", "rack"}
    smooth = {"porcelain", "cup", "plate", "blue-plate", "window", "water"}
    principled.inputs["Metallic"].default_value = .35 if name in metals else 0
    principled.inputs["Roughness"].default_value = .35 if name in metals | smooth else .72
    return material


def mesh(name, verts, faces, material, smooth=False, slots=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata([real(v) for v in verts], [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    names = material if isinstance(material, tuple) else (material,)
    for item in names:
        data.materials.append(mat(item))
    if slots is not None:
        data.polygons.foreach_set("material_index", slots)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    if smooth:
        for face in data.polygons:
            face.use_smooth = face.material_index == 0
    return obj


def box(name, center, dimensions, material, bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=real(center))
    obj = bpy.context.object
    obj.name = name
    x, y, z = dimensions
    obj.scale = (x, z, y)
    obj.data.materials.append(mat(material))
    if bevel:
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        chamfer = obj.modifiers.new("Rounded edges", "BEVEL")
        chamfer.width = bevel
        chamfer.segments = 3
        normals = obj.modifiers.new("Face normals", "WEIGHTED_NORMAL")
        normals.keep_sharp = True
    return obj


def ellipsoid(name, center, radii, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1, location=real(center))
    obj = bpy.context.object
    obj.name = name
    x, y, z = radii
    obj.scale = (x, z, y)
    obj.data.materials.append(mat(material))
    for face in obj.data.polygons:
        face.use_smooth = True
    return obj


def cylinder(name, start, stop, radius, material, vertices=24):
    a, b = map(lambda p: Vector(real(p)), (start, stop))
    axis = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=axis.length,
                                        location=(a + b) / 2)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = axis.to_track_quat("Z", "Y").to_euler()
    obj.data.materials.append(mat(material))
    for face in obj.data.polygons:
        face.use_smooth = len(face.vertices) == 4
    return obj


def path(name, points, radius, material):
    """Round seams, plumbing, and wire bends with a continuous swept circle."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, xyz in zip(spline.points, points):
        point.co = (*real(xyz), 1)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    curve.materials.append(mat(material))
    return obj


def smooth_curve(points, steps=9):
    points = [Vector(p) for p in points]
    result = []
    for i in range(len(points) - 1):
        a, b = points[max(0, i - 1)], points[i]
        c, d = points[i + 1], points[min(len(points) - 1, i + 2)]
        for j in range(steps):
            t = j / steps
            result.append(tuple(.5 * (2*b + (c-a)*t + (2*a-5*b+4*c-d)*t*t
                                       + (-a+3*b-3*c+d)*t*t*t)))
    result.append(tuple(points[-1]))
    return result


def rings_mesh(name, profiles, material, half=False, closed=True):
    """Lathe an elliptical shell. A half shell has solid section faces."""
    count = 33 if half else 64
    angles = [pi/2 + (pi * i / (count - 1) if half else 2*pi*i / count)
              for i in range(count)]
    verts = [(rx*cos(a), y, z+rz*sin(a)) for y, rx, rz, z in profiles for a in angles]
    faces, slots = [], []
    for ring in range(len(profiles) if closed else len(profiles) - 1):
        j, k = ring*count, ((ring+1) % len(profiles))*count
        for i in range(count-1 if half else count):
            n = (i+1) % count
            faces.append((j+i, j+n, k+n, k+i))
            slots.append(0)
    if half:
        for edge in (0, count - 1):
            faces.append(tuple(i*count+edge for i in range(len(profiles))))
            slots.append(1)
    return mesh(name, verts, faces, material, smooth=True, slots=slots)


def sweep_trap(points, outer, inner=None, half=True):
    points = [Vector(p) for p in points]
    n = 21 if half else 40
    angles = [pi*i/(n-1) if half else 2*pi*i/n for i in range(n)]
    verts, faces, slots = [], [], []
    for radius in (outer,) if inner is None else (outer, inner):
        for i, p in enumerate(points):
            v = (points[min(i+1, len(points)-1)] - points[max(i-1, 0)]).normalized()
            normal = Vector((0, v.z, -v.y))
            for angle in angles:
                verts.append(tuple(p + radius * (normal*cos(angle) + Vector((-sin(angle), 0, 0)))))
    length = len(points)
    for layer in range(1 if inner is None else 2):
        first = layer*n*length
        for r in range(length - 1):
            a, b = first+r*n, first+(r+1)*n
            for i in range(n-1 if half else n):
                j = (i+1) % n
                faces.append((a+i, a+j, b+j, b+i))
                slots.append(0)
    last_ring = (length-1)*n
    if inner is None:
        faces.extend([tuple(range(n)), tuple(range(last_ring, last_ring+n))])
        slots.extend([0, 0])
        if half:
            for r in range(length-1):
                a, b = r*n, (r+1)*n
                faces.append((a, a+n-1, b+n-1, b))
                slots.append(0)
        return mesh("continuous water volume", verts, faces, "water", smooth=True, slots=slots)
    off = length*n
    for r in (0, last_ring):
        for i in range(n-1 if half else n):
            j = (i+1) % n
            faces.append((r+i, r+j, off+r+j, off+r+i))
            slots.append(1)
    if half:
        for edge in (0, n-1):
            for r in range(length-1):
                a, b = r*n + edge, (r+1)*n + edge
                faces.append((a, b, off+b, off+a))
                slots.append(1)
    return mesh("sectioned trapway", verts, faces, ("trap-wall", "section"), smooth=True, slots=slots)


def bathroom():
    box("floor slab", (0, -.032, .38), (2.40, .062, 2.26), "grout")
    for ix in range(11):
        for iz in range(10):
            x, z = -1.10+ix*.22, -.60+iz*.22
            box("floor tile", (x, -.002, z), (.216, .005, .216), "floor-tile")
    box("rear plaster", (0, .84, -.714), (2.4, 1.70, .065), "plaster")
    box("return wall", (-1.065, .80, .24), (.068, 1.6, 2.07), "plaster")
    for row in range(7):
        for col in range(10):
            x = -1.02+col*.232+(.115 if row % 2 else 0)
            box("glazed rear tile", (x, .060+row*.121, -.676), (.228, .116, .014),
                "sage-tile" if (col+row*2) % 7 == 0 else "ivory-tile")
        for col in range(9):
            box("return tile", (-1.023, .060+row*.121, -.57+col*.231), (.014, .116, .227), "ivory-tile")
    box("tile cap", (0, .878, -.658), (2.35, .031, .038), "stone-trim", .008)
    box("left skirting", (-1.016, .041, .20), (.027, .082, 1.74), "stone-trim", .006)
    box("frosted window", (.34, 1.17, -.661), (.48, .45, .022), "window", .008)
    for x in (.094, .34, .586):
        box("window mullion", (x, 1.17, -.638), (.026, .49, .034), "paper", .004)
    for y in (.930, 1.402):
        box("window frame", (.34, y, -.638), (.51, .026, .034), "paper", .004)
    box("window sill", (.34, .918, -.605), (.55, .026, .136), "stone-trim", .005)

    box("vanity cabinet", (-.670, .322, -.393), (.55, .64, .48), "sage-paint", .016)
    box("vanity counter", (-.670, .652, -.382), (.58, .041, .51), "stone-trim", .013)
    for y in (.245, .477):
        box("vanity inset", (-.67, y, -.142), (.47, .195, .025), "sage-tile", .012)
        cylinder("drawer pull", (-.726, y, -.113), (-.620, y, -.113), .009, "chrome")
    basin = [(.677,.126,.087,-.401),(.708,.173,.129,-.401),(.743,.177,.133,-.401),
             (.746,.162,.118,-.401),(.711,.142,.104,-.401),(.689,.090,.064,-.401)]
    sink = rings_mesh("vessel basin", basin, "porcelain")
    sink.location.x = -.660
    path("vanity faucet", [(-.69, .67, -.55), (-.69, .800, -.55), (-.69, .838, -.53),
                           (-.69, .838, -.45), (-.69, .811, -.433)], .013, "chrome")
    cylinder("soap bottle", (-.88, .67, -.39), (-.88, .755, -.39), .024, "soap")
    cylinder("soap pump", (-.88, .755, -.39), (-.88, .779, -.39), .013, "ink")
    box("folded towels", (-.65, .194, -.07), (.25, .079, .15), "towel", .016)
    box("mat backing", (0, .004, .575), (.565, .012, .316), "mat", .011)
    for ix in range(16):
        x = -.254+ix*.034
        cylinder("mat ribs", (x, .012, .44), (x, .012, .704), .0026, "sage-paint", 8)
    cylinder("plant pot", (.538, .001, -.47), (.538, .157, -.47), .092, "pot")
    for i in range(6):
        a = (i*2.4)
        leaf = ellipsoid("plant leaf", (.538+.090*cos(a), .235+.028*sin(a*1.7),
                                        -.47+.071*sin(a)), (.072, .022, .036),
                         "green-pale" if i % 2 else "green")
        leaf.rotation_euler[2] = a
        cylinder("plant stem", (.538, .154, -.47), (.538+.08*cos(a), .233, -.47+.06*sin(a)), .003, "green")


def toilet_bowl(half):
    rings_mesh("vitreous china bowl", BOWL_OUTER + list(reversed(BOWL_INNER)),
               ("porcelain", "section") if half else "porcelain", half)
    base = [(.008,.155,.282,-.130),(.027,.162,.290,-.124),(.068,.150,.279,-.126),
            (.128,.123,.231,-.153),(.197,.107,.207,-.185),(.275,.113,.203,-.303),
            (.353,.126,.195,-.301),(.418,.152,.187,-.293),(.446,.157,.186,-.294)]
    liner = [(y, rx-.009, rz-.009, z) for y,rx,rz,z in reversed(base)]
    rings_mesh("pedestal skirt", base + liner, ("porcelain","section") if half else "porcelain", half)
    if half:
        sweep_trap(smooth_curve(TRAP), .045, .033)
    seat = [(.449,.202,.242,.112),(.461,.205,.244,.112),(.473,.201,.238,.112),
            (.475,.179,.216,.113),(.457,.176,.212,.113),(.449,.179,.214,.113)]
    rings_mesh("open seat ring", seat, ("porcelain","section") if half else "porcelain", half)


def subtract(target, cutter):
    """Bake a solid subtraction in the asset's original world coordinates."""
    boolean = target.modifiers.new("Section", "BOOLEAN")
    boolean.operation = "DIFFERENCE"
    boolean.solver = "EXACT"
    boolean.object = cutter
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.convert(target="MESH")
    bpy.data.objects.remove(cutter, do_unlink=True)


def cut_right_half(part, plane=0):
    cutter = box("section tool", (plane+1, .5, 0), (2, 3, 3), "section")
    subtract(part, cutter)


def cistern(section=False):
    wall = box("cast porcelain cistern", (0,.685,-.436), (.421,.283,.206), "porcelain", .027)
    cavity = box("tank cavity", (0,.704,-.436), (.397,.295,.182), "porcelain", .017)
    subtract(wall, cavity)
    lid = box("cistern lid", (0,.833,-.433), (.436,.030,.221), "porcelain", .012)
    deck = box("integrated bowl deck", (0,.499,-.354), (.288,.124,.284), "porcelain", .028)
    for part in (wall, deck):
        outlet = cylinder("flush valve bore", (0,.423,-.437), (0,.578,-.437), .033, "porcelain", 48)
        subtract(part, outlet)
    if section:
        for part in (wall, lid, deck):
            cut_right_half(part)


def bowl_water(half):
    # Origin sits at the inlet to the trap. The final profile closes the
    # horizontal free surface at the initial water line.
    profiles = [(-.005,.026,.034,0),(.016,.053,.072,.031),
                (.046,.087,.105,.073),(.055,.094,.116,.083),
                (.055,.0001,.0001,.083),(-.005,.0001,.0001,0)]
    pool = rings_mesh("bowl water volume", profiles, ("water", "water") if half else "water", half)
    for face in pool.data.polygons:
        if abs(face.normal.z) > .999:
            face.use_smooth = False


def tooth(mirror, highlight=False):
    # The narrow heads alternate inside the center overlap band.
    outline = [(-.0020,-.0035),(.0045,-.0036),(.0091,-.00135),
               (.0112,-.00135),(.0121,-.0020),(.0150,-.00195),
               (.0155,-.00125),(.0155,.00125),(.0150,.00195),
               (.0121,.0020),(.0112,.00135),(.0091,.00135),
               (.0045,.0036),(-.0020,.0035)]
    poly = [(x*mirror,z) for x,z in outline]
    return extrusion("molded zipper tooth", poly, -.0017, .0017, "water" if highlight else "tooth", .00055)


def extrusion(name, poly, bottom, top, material, bevel=0):
    n = len(poly)
    verts = [(x,y,z) for y in (bottom, top) for x,z in poly]
    faces = [tuple(range(n)), tuple(range(n, 2*n))]
    faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    obj = mesh(name, verts, faces, material)
    if bevel:
        mod = obj.modifiers.new("Molded radii", "BEVEL")
        mod.width, mod.segments = bevel, 3
        obj.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return obj


def guide_track(z):
    t = max(0, min(1, (z + .021)/.046))
    return .0130 + .019 * t*t*(3-2*t)


def fabric_panel(sign):
    inner, outer, verts, faces = [], [], [], []
    rows, cols = 47, 19
    for i in range(rows):
        z = -.374 + .756*i/(rows-1)
        upper = max(0.0, (z-.23)/.15)
        shoulder = sin(pi * min(1, upper))
        reach = .257 + .037*shoulder - .075*upper**2
        for j in range(cols):
            u = j/(cols-1)
            x = sign*(guide_track(z)+.012 + (reach-guide_track(z)-.012)*u)
            dy = .005*sin(36*z+5*u)*sin(pi*u) + .009*sin(3*pi*u+12*z)*u
            y = .013 + dy + .019*upper*u + .007*u*u
            verts.append((x,y,z))
            if j == 0: inner.append((x,y+.0011,z))
            if j == cols-1: outer.append((x,y+.0011,z))
            if i < rows-1 and j < cols-1:
                k=i*cols+j
                faces.append((k,k+1,k+1+cols,k+cols))
    obj = mesh("draped canvas jacket", verts, faces, "jacket", smooth=True)
    thickness = obj.modifiers.new("Textile thickness","SOLIDIFY")
    thickness.thickness = .004
    path("zipper-facing seam", inner, .0014, "stitch")
    path("sleeve seam", outer, .0021, "jacket-dark")
    path("hem edging", [(x,y+.003,z) for x,y,z in verts[:cols]], .0030, "jacket-dark")
    path("raised collar seam", [(x,y+.017,z) for x,y,z in verts[-cols:]], .006, "lining")


def zipper_tape(sign):
    verts, faces, seams = [], [], []
    for i in range(101):
        z = -.374+.756*i/100
        x = sign*guide_track(z)
        y = .027
        verts.extend([(x-sign*.001,y,z),(x+sign*.017,y-.006,z)])
        seams.append((x+sign*.012,y-.0027,z))
        if i:
            faces.append((2*i-2,2*i-1,2*i+1,2*i))
    obj = mesh("woven slider tape", verts, faces, "tape", smooth=True)
    mod = obj.modifiers.new("Tape thickness", "SOLIDIFY")
    mod.thickness = .0015
    path("tape stitch line", seams, .00075, "stitch")


def sewing_table():
    box("oak workroom desk", (0,-.030,.02), (.99,.057,1.09), "walnut", .019)
    for i in range(1,6):
        x = -.495+i*.163
        box("wood plank groove", (x,-.001,.02), (.0012,.001,1.043), "walnut-seam")
    box("table front edge", (0,-.075,.542), (.982,.037,.041), "walnut-edge", .008)
    for x in (-.427,.427):
        box("table legs", (x,-.39,.448), (.063,.69,.061), "walnut-edge", .009)
    box("workroom wall", (0,.38,-.65), (2.4,.85,.093), "plaster")
    box("window sill", (-.22,.27,-.599), (.68,.036,.15), "paper", .007)
    box("daylit window", (-.22,.56,-.597), (.63,.51,.025), "window", .009)
    for x in (-.55,-.22,.11):
        box("window timber", (x,.56,-.57), (.027,.53,.03), "paper", .005)
    box("floor", (0,-.746,.20), (2.1,.05,2.2), "stone-trim")
    for i, col in enumerate(("paper","sage-tile","towel")):
        box("swatch stack", (-.340,.006+i*.011,-.307), (.235,.012,.191), col, .004)
    for x,z,col in ((.31,.214,"paper"),(.364,.165,"towel")):
        cylinder("thread spool core", (x,.001,z),(x,.059,z), .026, "walnut-edge")
        cylinder("wound thread", (x,.007,z),(x,.052,z), .032, col)
        for y in (.004,.056):
            cylinder("spool rim", (x,y,z),(x,y+.004,z), .038, "paper")
    ruler = box("brass sewing gauge", (.36,.004,-.205), (.032,.006,.247), "divider", .002)
    ruler.rotation_euler[2] = -.2
    for i in range(23):
        z = -.314+i*.010
        x = .36 - .20*(z+.205)
        box("gauge graduations", (x,.0075,z), (.013 if i%5==0 else .006,.0012,.001), "walnut-edge")


def zipper_body():
    for sign in (-1,1):
        fabric_panel(sign)
        zipper_tape(sign)
        # Sleeves lie flat just outside the center torso.
        sleeve = ellipsoid("folded sleeve", (sign*.287,.017,.017), (.121,.019,.243), "jacket-dark")
        sleeve.rotation_euler[2] = sign*.32
        ellipsoid("ribbed sleeve cuff", (sign*.370,.020,-.171), (.067,.015,.049), "jacket")
        for j in range(4):
            x = sign*(.328+j*.026)
            cylinder("cuff rib", (x,.031,-.199),(x,.033,-.151), .0013, "stitch", 8)
        path("pocket welt", [(sign*.119,.032,-.028),(sign*.157,.033,-.000),
                             (sign*.185,.033,.026),(sign*.203,.031,.060)], .0044, "jacket-light")
        path("pocket stitching", [(sign*.122,.032,-.036),(sign*.160,.034,-.010),
                                 (sign*.192,.035,.023),(sign*.211,.033,.058)], .0012, "stitch")


def far_teeth():
    for sign in (-1,1):
        for i in range(-30, 32):
            z = i*.0108 + (.0054 if sign > 0 else 0)
            if -13 <= i <= 13:
                continue
            t = tooth(-sign)
            t.location = real((sign*guide_track(z), .028, z))


SLIDER_OUTLINE = [(-.019,-.028),(.019,-.028),(.032,.020),(.033,.030),
                  (.022,.035),(-.022,.035),(-.033,.030),(-.032,.020)]


def slider_lower():
    extrusion("zinc slider bottom plate", SLIDER_OUTLINE, .0212, .025, "slider-dark", .0012)
    extrusion("center guide wedge", [(0,-.010),(.0090,.020),(.010,.032),
                                     (-.010,.032),(-.009,.020)], .0250, .036,
              "divider", .0015)
    for sign in (-1,1):
        path("outer guide rail", [(sign*.0187,.029,-.026), (sign*.020,.029,-.008),
                                  (sign*.0275,.029,.012),(sign*.0325,.029,.029)], .0022, "slider")


def slider_upper():
    extrusion("upper slider cover", SLIDER_OUTLINE, .0360, .0415, "slider", .0015)
    path("pull bridge", [(-.006,.041,.010),(-.006,.052,.010),(.006,.052,.010),(.006,.041,.010)],
         .0022, "slider-dark")


def slider_pull():
    path("rounded pull tab", [(-.006,.052,.010),(-.009,.058,-.005),(-.008,.059,-.035),
                              (-.006,.059,-.041),(.006,.059,-.041),(.008,.059,-.035),
                              (.009,.058,-.005),(.006,.052,.010),(-.006,.052,.010)], .0028, "slider")
    box("pull grip", (0,.059,-.035), (.015,.004,.010), "slider", .0018)


def dishwasher_room(near=False):
    if near:
        cabinet(.592, "right")
    else:
        box("kitchen slab", (0,-.028,.34), (2.48,.055,1.95), "floor")
        for ix in range(1,10):
            box("floorboard join", (-1.23+ix*.235,-.0005,.42), (.0015,.001,1.75), "walnut-seam")
        box("backsplash base", (0,1.01,-.470), (2.42,2.04,.068), "joint")
        for row in range(7):
            for col in range(11):
                x = -1.06+col*.205+(.1 if row % 2 else 0)
                box("glazed backsplash tile", (x,.964+row*.100,-.428), (.200,.096,.014),
                    "ivory-tile" if (col+row)%5==0 else "backsplash")
        box("countertop", (0,.888,-.060), (2.30,.044,.696), "counter", .012)
        box("window light", (-.51,1.45,-.406), (.60,.63,.023), "window")
        for x in (-.817,-.51,-.203):
            box("window upright", (x,1.45,-.389), (.025,.65,.027), "paper", .003)
        box("window sill", (-.51,1.137,-.356), (.65,.029,.137), "paper", .005)
        cabinet(-.598, "left")
        cylinder("faucet base", (-.75,.91,-.285),(-.75,.996,-.285),.025,"chrome")
        path("arched faucet", [(-.75,.957,-.285),(-.75,1.119,-.285),(-.75,1.16,-.259),
                               (-.75,1.166,-.206),(-.75,1.122,-.156)],.018,"chrome")
        box("sink flange", (-.66,.914,-.135), (.48,.014,.325), "steel",.022)
        box("dark basin inset", (-.66,.922,-.135), (.414,.004,.260), "steel-dark",.025)
        for y, rad in ((.91,.029),(.997,.017)):
            cylinder("hand wash dispenser", (-.336,y,-.261),(-.336,y+.049,-.261),rad,"soap")
        box("linen by sink", (-.963,.928,-.135), (.21,.026,.148), "towel",.008)
        cylinder("coffee cup",(-.943,.91,.10),(-.943,.996,.10),.047,"porcelain")


def cabinet(x, name):
    box(name+" cabinet carcass", (x,.441,-.072), (.573,.826,.650), "cabinet-edge", .011)
    for z in (.264,):
        box(name+" shaker frame", (x,.466,z), (.524,.756,.023), "cabinet",.011)
        box(name+" recessed panel", (x,.442,z+.015), (.444,.622,.006), "cabinet-inset",.006)
        cylinder(name+" brass handle", (x-.058,.756,z+.037),(x+.058,.756,z+.037),.008,"divider")
    box(name+" toe kick", (x,.071,.229), (.574,.104,.042), "cabinet-edge",.005)


def tub(section=False):
    box("stainless back", (0,.465,-.326),(.543,.618,.031),"steel",.012)
    box("stainless left wall", (-.276,.464,-.035),(.028,.616,.610),"steel",.011)
    floor = box("tub floor", (0,.158,-.029),(.554,.035,.605),"steel-dark",.012)
    box("front tub lip", (0,.164,.275),(.545,.029,.040),"steel",.008)
    roof = box("tub roof", (0,.775,-.030),(.563,.035,.618),"steel",.012)
    if section:
        cut_right_half(floor, -.005)
        cut_right_half(roof, -.065)
    for x in (-.282,.282):
        cylinder("vertical door gasket", (x,.176,.274),(x,.765,.274),.009,"rubber")
    cylinder("upper door gasket", (-.282,.763,.274),(.282,.763,.274),.009,"rubber")
    for z in (-.255,-.125,.005,.135):
        box("drawn tub grooves", (-.258,.466,z),(.004,.554,.012),"steel-dark",.002)


def tub_side():
    box("stainless right end", (.274,.457,-.028),(.026,.614,.619),"steel",.009)
    box("right exterior flange", (.288,.453,.286),(.014,.643,.039),"steel-dark",.004)


def door():
    # The YAML group locates the bottom hinge. Local +Y points up with the door closed.
    box("outer door", (0,.312,.015),(.578,.624,.051),"steel",.016)
    box("inner door panel", (0,.313,-.015),(.544,.583,.019),"steel-dark",.013)
    box("upper controls recess", (0,.590,.043),(.433,.042,.006),"rubber",.006)
    box("wide handle bridge", (0,.528,.069),(.438,.028,.029),"steel-dark",.009)
    for x in (-.199,.199):
        box("handle supports",(x,.528,.051),(.030,.028,.036),"steel",.004)
    box("detergent dispenser", (-.122,.417,-.036),(.112,.080,.028),"arm",.009)
    box("detergent latch", (-.122,.431,-.054),(.077,.025,.010),"blue-plate",.002)


def rack_and_dishes():
    for z in (-.280,.202):
        cylinder("rack perimeter", (-.238,.336,z),(.238,.336,z),.007,"rack")
    for x in (-.238,.238):
        cylinder("rack side", (x,.336,-.280),(x,.336,.202),.007,"rack")
        cylinder("slider rail", (x,.360,-.305),(x,.360,.239),.011,"steel-dark")
    for i in range(9):
        x=-.20+i*.05
        cylinder("rack floor wire",(x,.330,-.275),(x,.330,.2),.0039,"rack",12)
    for i in range(11):
        z=-.254+i*.042
        cylinder("rack cross wire",(-.236,.327,z),(.236,.327,z),.0035,"rack",12)
        for x in (-.13,.13):
            cylinder("plate support tine",(x,.33,z),(x-.008,.405,z+.020),.0047,"rack",12)
    for i,x in enumerate((-.176,-.116,-.056,.004)):
        z = -.162+(i%2)*.043
        center = (x,.450,z)
        plate = ellipsoid("ceramic dinner plate",center,(.136,.136,.012),
                          "blue-plate" if i%3==0 else "plate")
        plate.rotation_euler[2] = -pi/2
        # A bright ridge near the rim separates the plates in a shallow viewing angle.
        points = [(x+.008,.450+.117*cos(2*pi*j/42),z+.117*sin(2*pi*j/42)) for j in range(43)]
        path("plate rim",points,.0025,"steel" if i%3==0 else "paper")
    for x,z,color in ((-.170,.126,"cup"),(.064,.126,"porcelain")):
        cup = [(.457,.045,.045,0),(.434,.047,.047,0),(.342,.059,.059,0),
               (.339,.053,.053,0),(.422,.041,.041,0),(.452,.037,.037,0)]
        obj = rings_mesh("cup in lower basket",cup,color)
        obj.location.x, obj.location.y = x, -z
        path("cup handle",[(x+.042,.422,z),(x+.076,.415,z),(x+.083,.371,z),(x+.053,.361,z)],
             .007,color)


def spray_arm(section=False):
    # Both nozzles have opposite lateral discharge directions.
    outline = [(-.244,-.011),(-.207,-.020),(-.055,-.030),(.055,-.028),(.210,-.018),
               (.244,-.006),(.242,.013),(.204,.020),(.05,.027),(-.050,.027),(-.206,.019),(-.243,.010)]
    extrusion("lower spray arm shell",outline,-.013,.008 if section else .020,"arm",.005)
    cylinder("rotating hub",(0,-.030,0),(0,.025,0),.040,"nozzle")
    if section:
        path("exposed pressurized gallery",[(-.210,.011,0),(-.081,.011,0),
                                           (0,.011,0),(.081,.011,0),(.215,.011,0)],.008,"water")
    for sign in (-1,1):
        cylinder("drive nozzle collar",(sign*.214,.012,sign*.003),
                 (sign*.214,.022,sign*.019),.0078,"nozzle",16)
    for x in (-.155,-.095,.095,.155):
        cylinder("upward wash nozzle",(x,.012,0),(x,.027,0),.0057,"nozzle",14)


def pump(section=False):
    parts = (("sump", .130, .165, .089, "rubber"), ("filter rim", .164, .178, .069, "steel"),
             ("filter screen", .174, .183, .056, "rack"), ("fixed supply hub", .177, .250, .031, "steel-dark"))
    for label, bottom, top, radius, color in parts:
        if section:
            rim = [(bottom,radius,radius,0),(top,radius,radius,0),
                   (top,radius*.68,radius*.68,0),(bottom,radius*.68,radius*.68,0)]
            rings_mesh(label, rim, (color, "divider"), True)
        else:
            cylinder(label,(0,bottom,0),(0,top,0),radius,color)
    cylinder("pump volute",(-.085,.085,-.100),(.005 if section else .036,.085,-.100),.057,"arm")
    x = -.018 if section else 0
    path("pressure feed under tub",[(-.055,.086,-.100),(x,.082,-.085),(x,.085,-.049),
                                     (x,.105,-.016),(x,.183,0)],.020,"steel-dark")
    for i in range(10):
        z=-.043+i*.0095
        cylinder("screen wire",(-.036,.186,z),(0 if section else .036,.186,z),.0012,"steel",8)


def asset(path_out, build):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build()
    # These parts move as a single unit in YAML. Merge static geometry so tile,
    # fabric, and rack detail do not become separate draw calls on every frame.
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = next(iter(bpy.context.selected_objects))
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.context.object.name = path_out.stem
    path_out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(path_out), export_format="GLB",
                              export_yup=True, export_apply=True,
                              export_cameras=False, export_lights=False, export_animations=False)
    print(path_out, flush=True)


def main():
    files = {
        "toilet-siphon": {
            "bathroom": bathroom,
            "cistern": cistern, "cistern-section": lambda: cistern(True),
            "toilet-full": lambda: toilet_bowl(False),
            "toilet-section": lambda: toilet_bowl(True),
            "bowl-water-full": lambda: bowl_water(False),
            "bowl-water-section": lambda: bowl_water(True),
            "trap-water-full": lambda: sweep_trap(smooth_curve(TRAP), .0315),
            "trap-water-rest": lambda: sweep_trap(smooth_curve(TRAP[:5])[:33], .0315),
        },
        "zipper-slider": {
            "sewing-table": sewing_table, "jacket": zipper_body, "outer-teeth": far_teeth,
            "tooth-left": lambda: tooth(1), "tooth-right": lambda: tooth(-1),
            "tooth-tracer": lambda: tooth(1, True),
            "slider-base": slider_lower, "slider-cover": slider_upper, "pull-tab": slider_pull,
        },
        "dishwasher-spray-arm": {
            "kitchen": dishwasher_room, "near-cabinet": lambda: dishwasher_room(True),
            "tub": tub, "tub-section": lambda: tub(True), "side": tub_side, "door": door, "loaded-rack": rack_and_dishes,
            "pump-and-hub": pump, "pump-section": lambda: pump(True),
            "arm-full": spray_arm, "arm-section": lambda: spray_arm(True),
        },
    }
    parser = ArgumentParser(description="Build static glTF assets for the everyday cutaway examples.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT,
                        help="Parent directory for example folders (default: repository examples/).")
    parser.add_argument("examples", nargs="*", metavar="SLUG",
                        help=f"Examples to build: {', '.join(files)}. Omit to build all three.")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parser.parse_args(argv)

    outputs = {}
    for slug in args.examples or files:
        if slug not in files:
            parser.error(f"Unknown example {slug!r}. Choose from {', '.join(files)}.")
        asset_dir = args.out / slug / "assets"
        for name, build in files[slug].items():
            outputs[asset_dir / f"{name}.glb"] = build

    for path_out in outputs:
        if path_out.exists():
            parser.error(f"{path_out} already exists. Choose a fresh directory with --out.")

    for path_out, build in outputs.items():
        asset(path_out, build)


if __name__ == "__main__":
    main()
