"""Blender: draws the preview. blender -b --factory-startup --python render.py -- <preview.npz> <output folder>. Called by playermodel.py."""
import bpy, sys, os, json, math, numpy as np
from mathutils import Vector
SRC, OUT = sys.argv[sys.argv.index('--')+1:][:2]; Z = np.load(SRC); J = json.loads(str(Z['job'])); S = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def material(name, tex, color):
    m = bpy.data.materials.new(name); m.diffuse_color = (*color, 1)
    m.use_nodes = True
    if tex and os.path.exists(tex): n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(tex); m.node_tree.nodes.active = n
    return m
look = {k: [material(f'{k}{i}', t, c) for i, (t, c) in enumerate(v)] for k, v in J['materials'].items()}; FL = np.array([1, -1, 1])
def figure(who, pos, name):
    tri = Z[who+'_tri']; me = bpy.data.meshes.new(name); me.vertices.add(len(pos)); me.vertices.foreach_set('co', (pos*FL).astype('f4').ravel()); me.loops.add(3*len(tri)); me.loops.foreach_set('vertex_index', tri.ravel().astype('i4'))
    me.polygons.add(len(tri)); me.polygons.foreach_set('loop_start', np.arange(0, 3*len(tri), 3, dtype='i4')); [me.materials.append(m) for m in look[who]]; me.polygons.foreach_set('material_index', Z[who+'_mat'].astype('i4'))
    u = me.uv_layers.new(name='uv'); u.uv.foreach_set('vector', Z[who+'_uv'].astype('f4').ravel()); me.update(calc_edges=True); me.polygons.foreach_set('use_smooth', np.ones(len(tri), bool)); o = bpy.data.objects.new(name, me); S.collection.objects.link(o); return o
S.render.engine = 'BLENDER_WORKBENCH'; sh = S.display.shading; sh.light = 'STUDIO'; sh.color_type = 'TEXTURE'; sh.show_cavity = True; sh.show_shadows = False; S.render.film_transparent = True; S.view_settings.view_transform = 'Standard'
cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); S.collection.objects.link(co); S.camera = co; cam.clip_end = 5000
def shot(f, w, h): S.render.resolution_x, S.render.resolution_y = w, h; S.render.filepath = f'{OUT}/{f}.png'; bpy.ops.render.render(write_still=True)
CW, CH, PX = 170, 215, 1.6                                             # one cell in centimetres, and pixels per centimetre
rows = [('default', (-.55, -1, .12)), ('model', (-.55, -1, .12)), ('model', (.6, 1, .12))]; n = J['poses']
for r, (who, d) in enumerate(rows):
    d = Vector(d).normalized(); q = (-d).to_track_quat('-Z', 'Y'); right = q@Vector((1, 0, 0)); made = []
    for i in range(n): o = figure(who, Z[f'{who}_{i}'], f'{who}{i}'); o.location = right*(CW*(i-(n-1)/2)); made.append(o)
    cam.type = 'ORTHO'; cam.ortho_scale = CW*n; co.location = d*1500+Vector((0, 0, 92)); co.rotation_euler = q.to_euler(); shot(f'row{r}', int(CW*n*PX), int(CH*PX)); [bpy.data.objects.remove(o) for o in made]
# what the player sees of themselves: from the place of the view, ahead and down
eye = Vector((Z['eye']*FL).tolist()); o = figure('model', Z['model_view'], 'me'); cam.type = 'PERSP'; cam.angle = math.radians(90); cam.clip_start = 1; sh.show_backface_culling = True
for f, down in (('ahead', 0), ('down', 65)): a = math.radians(90-down); co.location = eye; co.rotation_euler = (a, 0, math.pi); shot('eye_'+f, 480, 270)
co.location = (0, 0, 0); bpy.data.objects.remove(o); sh.show_backface_culling = False
o = figure('model', Z['model_1'], 'pic'); d = Vector((-.5, -1, .1)).normalized(); cam.type = 'ORTHO'; cam.ortho_scale = 215; co.location = d*1500+Vector((0, 0, 92)); co.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler(); shot('menu', 640, 640)
