from props import *
CSTRUCT.update(dict(Abilities='VoyageAbilityConfig',Data='VoyageWeaponDataStruct',HandOffset='Transform',AttachLocalTransform='Transform',LeftHandIKOffset='Transform',ADSCameraOffset='Vector',EquipmentOffset='Rotator',UnderwaterSwingEffectOffset='Vector',DropVariations='VoyageItemDropVariation',InterpStates='VoyageEquipmentInterpStateConfig',AttachmentPointInteractOffsets='Vector',CraftInitialRotation='Rotator',PlacementUpAxis='Vector',RelativeLocation='Vector',RelativeRotation='Rotator',RelativeScale3D='Vector'))
import pprint
for f in sys.argv[1:]:
    k=Pkg(S+'x/'+f+'.uasset'); print('=====',k.name)
    for e in k.E:
        c=k.oi(e['cls']); 
        if not c or not c.startswith('/Script'): continue
        F=cls(c.split('/')[-1])
        if not F or 'Function' in c or 'Blueprint' in c: continue
        o={}
        try: _,p=tagged(k,k.b,k.H+e['off'],F,c,o); o['_left']=k.H+e['off']+e['size']-p
        except Exception as x: o['_stop']=repr(x)[:400]
        print('--',e['name'],c); pprint.pprint(o,width=170,sort_dicts=False)
