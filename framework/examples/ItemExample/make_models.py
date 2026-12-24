# Blender: makes the two example models. blender -b --factory-startup --python make_models.py
import bpy, os
HERE = os.path.dirname(os.path.abspath(__file__))
def start(): bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name, rgb, rough, metal):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (*rgb, 1); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal; return m
def box(size, at, m, bevel=.01):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at); o = bpy.context.object; o.scale = size; bpy.ops.object.transform_apply(scale=True)
    b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = 2; o.data.materials.append(m); bpy.ops.object.shade_smooth_by_angle(); return o
def rod(r, h, at, m):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=at, vertices=24); o = bpy.context.object; o.data.materials.append(m); bpy.ops.object.shade_smooth_by_angle(); return o
def save(n): bpy.ops.export_scene.gltf(filepath=f'{HERE}/{n}.glb', export_apply=True)
start(); body, trim = mat('Body', (.05, .22, .30), .5, .1), mat('Trim', (.75, .38, .03), .45, .6)
box((.6, .6, .6), (0, 0, .3), body, .02)
for x in (-1, 1):
    for y in (-1, 1): box((.08, .08, .64), (x*.29, y*.29, .32), trim)
    for z in (.04, .6): box((.64, .08, .08), (0, x*.29, z), trim); box((.08, .64, .08), (x*.29, 0, z), trim)
save('crate')
start(); grip, head = mat('Grip', (.03, .03, .035), .8, 0), mat('Head', (.55, .56, .58), .35, 1)      # origin = the middle of the grip, +Z up the handle
rod(.016, .60, (0, 0, .2), grip); box((.16, .07, .07), (0, 0, .5), head); save('hammer')
