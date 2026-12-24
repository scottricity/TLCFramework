"""UE 5.8 editor script for ue/PlayerProject, run by tools/playermodel/playermodel.py build: makes one player model in /Game/TLC/PlayerModels/<name>.
Reads ue/work/player/job.json. Whatever belongs to the game (skeleton, collision shapes, materials) is only a stand-in with the same path, in chunk 0, which is thrown away."""
import unreal, json, os
W = os.environ['TLC_ROOT'] + '/ue/work/player'; J = json.load(open(W + '/job.json')); D = J['folder']; said = []
def say(t): said.append(t); open(W + '/import.txt', 'w').write('\n'.join(said) + '\n')
at = unreal.AssetToolsHelpers.get_asset_tools(); eal = unreal.EditorAssetLibrary; mel = unreal.MaterialEditingLibrary; TC = unreal.TextureCompressionSettings; MP = '/Game/Characters/PlayerCharacter/PlayerPaints/M_CustomPaintCharacter'
def setall(o, **k):
    for a, v in k.items(): o.set_editor_property(a, v)
    return o
def save(a): assert eal.save_loaded_asset(a, only_if_is_dirty=False), a; return a
def stand_in(path):
    path = path.split('.')[0]
    if not eal.does_asset_exist(path):
        folder, name = path.rsplit('/', 1); m = at.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew()); m.set_editor_property('used_with_skeletal_mesh', True); mel.recompile_material(m); save(m)
    return unreal.load_asset(path)
if not eal.does_asset_exist(J['skeleton']): s = unreal.PlayerTools.build_skeleton(J['dir'] + '/skeleton.json', J['skeleton']); assert s; save(s)
if not eal.does_asset_exist(J['physics']): save(unreal.PlayerTools.build_physics(J['physics']))
paint = unreal.load_asset(MP); assert paint, 'the stand-in for the paint material is missing'
def tex(f, name, kind):
    t = setall(unreal.AssetImportTask(), filename=f, destination_path=D, destination_name=name, automated=True, replace_existing=True, save=False); at.import_asset_tasks([t]); a = unreal.load_asset(D + '/' + name); assert a, f
    return save(setall(a, srgb=(kind == 'color'), compression_settings={'color': TC.TC_DEFAULT, 'normal': TC.TC_NORMALMAP, 'orm': TC.TC_MASKS}[kind], virtual_texture_streaming=True))          # the game's character material samples virtual textures
slots = {g['slot']: stand_in(g['path']) for g in J['game']}
for m in J['materials']:
    if m.get('game'): slots[m['slot']] = stand_in(m['game']); continue
    mi = at.create_asset(f'MI_{m["slot"]}', D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()); mel.set_material_instance_parent(mi, paint)
    for p, k, s in (('MainTexture', 'color', 'C'), ('Normal', 'normal', 'N'), ('ORM', 'orm', 'ORM')): mel.set_material_instance_texture_parameter_value(mi, p, tex(m['files'][k], f'T_{m["slot"]}_{s}', k))
    mel.set_material_instance_scalar_parameter_value(mi, 'ColorizationAmount', 1 if m.get('tint') else 0); mel.set_material_instance_scalar_parameter_value(mi, 'PaintDamage', 0)
    if m.get('tint'): mel.set_material_instance_vector_parameter_value(mi, 'BaseColor', unreal.LinearColor(*m['tint'], 1))
    slots[m['slot']] = save(mi)
sm = unreal.PlayerTools.build_player(J['dir'], D, [slots[i] for i in range(len(slots))], unreal.load_asset(J['skeleton']), unreal.load_asset(J['physics'])); assert sm, 'no mesh was made'
if J.get('jiggle'): ab = unreal.PlayerTools.build_jiggle(J['dir'], D, sm); assert ab, 'the jiggle blueprint was not made (see PlayerTools in the log)'; save(ab); say(f'ABP_{J["name"]}_Jiggle: {J["jiggle"]} springs, the mesh\'s post-process blueprint')
save(sm); b = sm.get_bounds(); say(f'SK_{J["name"]}: {len(sm.materials)} slots, {b.box_extent.x*2:.0f} x {b.box_extent.y*2:.0f} x {b.box_extent.z*2:.0f} cm')
def label(folder, chunk, prio):
    name = 'Label_' + folder.strip('/').replace('/', '_')
    if eal.does_asset_exist(folder + '/' + name): return
    f = unreal.DataAssetFactory(); f.set_editor_property('data_asset_class', unreal.PrimaryAssetLabel); x = at.create_asset(name, folder, unreal.PrimaryAssetLabel, f)
    setall(x, rules=setall(unreal.PrimaryAssetRules(), chunk_id=chunk, priority=prio, cook_rule=unreal.PrimaryAssetCookRule.ALWAYS_COOK), label_assets_in_my_directory=True); save(x)
label(D, J['chunk'], 1); label('/Game/Characters', 0, 10); say('done')
