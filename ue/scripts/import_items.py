"""UE 5.8 editor script for ue/ItemProject, run by tools/items/build.py: imports what make_model.py wrote into /Game/TLCMods/<mod>.
Reads ue/work/items/job.json: {folder, models: [{mesh, dir}], icons: [{name, file}], textures: [{name, file}]}"""
import unreal, json, os
WORK = os.environ['TLC_ROOT'] + '/ue/work/items'
J = json.load(open(WORK + '/job.json')); D = J['folder']; said = []
def say(t): said.append(t); open(WORK + '/import.txt', 'w').write('\n'.join(said) + '\n')
at = unreal.AssetToolsHelpers.get_asset_tools(); eal = unreal.EditorAssetLibrary; mel = unreal.MaterialEditingLibrary; TC = unreal.TextureCompressionSettings
unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
def setall(o, **k):
    for a, v in k.items(): o.set_editor_property(a, v)
    return o
def imp(f, name, options=None):
    t = setall(unreal.AssetImportTask(), filename=f, destination_path=D, destination_name=name, automated=True, replace_existing=True, save=False)
    if options: t.options = options
    at.import_asset_tasks([t]); a = unreal.load_asset(D + '/' + name); assert a, f; return a
for m in J['models']:
    info = json.load(open(m['dir'] + '/model.json')); mats = []
    for k, x in enumerate(info['materials']):
        mi = at.create_asset(f'MI_{m["mesh"][3:]}_{k}', D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()); mel.set_material_instance_parent(mi, unreal.load_asset('/Game/AssetSets/Common/M_Master_Orm'))
        for p, s, srgb, tc in (('Diffuce', 'C', True, TC.TC_DEFAULT), ('Normal', 'N', False, TC.TC_NORMALMAP), ('ORM', 'ORM', False, TC.TC_MASKS)):
            n = f'{x["textures"]}_{s}'; t = setall(imp(f'{m["dir"]}/{n}.png', n), srgb=srgb, compression_settings=tc, virtual_texture_streaming=True); eal.save_loaded_asset(t)   # the game's material samples virtual textures
            mel.set_material_instance_texture_parameter_value(mi, p, t)
        eal.save_loaded_asset(mi); mats.append(mi)
    ui = setall(unreal.FbxImportUI(), import_mesh=True, import_as_skeletal=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH, import_materials=False, import_textures=False, import_animations=False)
    setall(ui.get_editor_property('static_mesh_import_data'), combine_meshes=True, auto_generate_collision=False, generate_lightmap_u_vs=False, normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    sm = imp(f'{m["dir"]}/{m["mesh"]}.fbx', m['mesh'], ui); slots = [str(s.get_editor_property('material_slot_name')) for s in sm.get_editor_property('static_materials')]
    for i, s in enumerate(slots): sm.set_material(i, mats[int(s[4:].split('_')[0])] if s.startswith('Slot') else mats[0])
    hull = len(sm.get_editor_property('body_setup').get_editor_property('agg_geom').get_editor_property('convex_elems')); b = sm.get_bounds().box_extent
    say(f'{m["mesh"]} {sm.get_num_triangles(0)} triangles, slots {slots}, hulls {hull}, size {b.x*2:.1f} {b.y*2:.1f} {b.z*2:.1f}'); assert hull == 1 and len(slots) == len(mats), (hull, slots, len(mats)); eal.save_loaded_asset(sm)
for i in J['icons']:
    eal.save_loaded_asset(setall(imp(i['file'], i['name']), srgb=True, compression_settings=TC.TC_EDITOR_ICON, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, lod_group=unreal.TextureGroup.TEXTUREGROUP_UI, never_stream=True))
for i in J.get('textures', []):                                       # pictures for the game's own materials, which sample virtual textures
    eal.save_loaded_asset(setall(imp(i['file'], i['name']), srgb=True, compression_settings=TC.TC_DEFAULT, virtual_texture_streaming=True))
def label(folder, chunk, prio):
    name = 'Label_' + folder.strip('/').replace('/', '_')
    if eal.does_asset_exist(folder + '/' + name): return
    f = unreal.DataAssetFactory(); f.set_editor_property('data_asset_class', unreal.PrimaryAssetLabel); x = at.create_asset(name, folder, unreal.PrimaryAssetLabel, f)
    setall(x, rules=setall(unreal.PrimaryAssetRules(), chunk_id=chunk, priority=prio, cook_rule=unreal.PrimaryAssetCookRule.ALWAYS_COOK), label_assets_in_my_directory=True); eal.save_loaded_asset(x)
label(D, 4400, 1); label('/Game/AssetSets/Common', 0, 10); say('done')
