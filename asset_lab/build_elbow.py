"""Build the library's original hollow return elbow. Run with Blender --background -P ..."""
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector


def material(name, hex_color, metalness):
    mat = bpy.data.materials.new(name)
    channels = [int(hex_color[i:i+2], 16)/255 for i in (0, 2, 4)]
    rgba = tuple(c/12.92 if c < .04045 else ((c+.055)/1.055)**2.4 for c in channels) + (1,)
    mat.diffuse_color = rgba
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = rgba
    shader.inputs["Metallic"].default_value = metalness
    shader.inputs["Roughness"].default_value = .44
    return mat


def shell(name, stations, outer, inner, surface, lining):
    verts, faces, inner_faces = [], [], []
    sides = 48
    for center, normal in stations:
        for radius in (outer, inner):
            for j in range(sides):
                angle = j * math.tau/sides
                verts.append(center + normal*(radius*math.cos(angle)) + Vector((0,radius*math.sin(angle),0)))
    def ring(i, layer, j):
        return (2*i+layer)*sides+j%sides
    for i in range(len(stations)-1):
        for k in range(2):
            for j in range(sides):
                if k == 1:
                    inner_faces.append(len(faces))
                faces.append([ring(i,k,j),ring(i,k,j+1),ring(i+1,k,j+1),ring(i+1,k,j)])
    for i in (0,len(stations)-1):
        for j in range(sides):
            faces.append([ring(i,0,j),ring(i,1,j),ring(i,1,j+1),ring(i,0,j+1)])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(surface)
    mesh.materials.append(lining)
    for idx, face in enumerate(mesh.polygons):
        face.use_smooth = idx < 2*sides*(len(stations)-1)
    for index in inner_faces:
        mesh.polygons[index].material_index = 1
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)


def main():
    dest = Path(__file__).resolve().parents[1]/"library"/"geometry"/"elbow.glb"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        raise FileExistsError("Choose a fresh library folder to rebuild elbow.glb")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    body = material("Enamel | deep teal", "327882", .12)
    inside = material("Bore | porcelain", "B4D2CC", .1)
    brass = material("Union | satin bronze", "C58755", .30)
    turns = []
    for j in range(41):
        a = math.pi/2 * j/40
        turns.append((Vector((.95*math.sin(a)-.55,0,.95*(1-math.cos(a))-.46)),
                      Vector((-math.sin(a),0,math.cos(a)))))
    start, end = turns[0][0], turns[-1][0]
    pipe = [(start+Vector((-.30,0,0)), turns[0][1]), *turns,
            (end+Vector((0,0,.30)), turns[-1][1])]
    shell("Elbow body", pipe, .275, .195, body, inside)
    for name, origin, direction, normal in [
        ("Inlet union", start, Vector((-1,0,0)), turns[0][1]),
        ("Outlet union", end, Vector((0,0,1)), turns[-1][1])
    ]:
        stations = [(origin+direction*d, normal) for d in (.15, .275)]
        shell(name, stations, .34, .276, brass, brass)
    bpy.ops.export_scene.gltf(filepath=str(dest), export_format="GLB", export_yup=True)


if __name__ == "__main__":
    main()
