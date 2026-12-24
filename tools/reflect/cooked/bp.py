import pprint,io,sys
sys.stdout=io.TextIOWrapper(sys.stdout.buffer,encoding='utf-8',errors='replace')
from props import *
CSTRUCT.update(dict(Abilities='VoyageAbilityConfig',Data='VoyageWeaponDataStruct',HandOffset='Transform',AttachLocalTransform='Transform',AttachmentPointInteractOffsets='Vector',RelativeLocation='Vector',RelativeRotation='Rotator',RelativeScale3D='Vector',InterpStates='VoyageEquipmentInterpStateConfig',LightColor='Color',ScaleVector='Vector'))
def own(k,e):
    b=k.b; o=k.H+e['off']; end=o+e['size']; names=[]; n=None
    P={i for i,x in enumerate(k.N) if re.fullmatch(r'\w+Property',x)}
    i=o
    while i<end-16:
        a,z=struct.unpack_from('<II',b,i)
        if a in P and z==0:
            if n is None: n=struct.unpack_from('<i',b,i-4)[0]
            c,w=struct.unpack_from('<II',b,i+8); names.append((k.N[c] if c<len(k.N) else '?',k.N[a])); i+=16; continue
        i+=1
    return n or 0,names
LIB={}
def fields(path):
    """schema of a blueprint class path or native class"""
    if path.startswith('/Script'): return cls(path.split('/')[3])
    f=S+'x/'+path.replace('/Game/','',1)+'.uasset'
    if not os.path.exists(f): raise Stop('need '+path)
    k=Pkg(f); e=[x for x in k.E if (k.oi(x['cls']) or '').endswith('GeneratedClass')][0]; n,nm=own(k,e)
    L=[]; 
    T={'BoolProperty':'Bool','FloatProperty':'Float','DoubleProperty':'Double','ObjectProperty':'Object','ClassProperty':'Class','NameProperty':'Name','IntProperty':'Int','ByteProperty':'Byte','EnumProperty':'Enum'}
    for i in range(n): L.append((nm[i][0] if i<len(nm) else '?',T.get(nm[i][1] if i<len(nm) else '?',"?"+(nm[i][1] if i<len(nm) else '')),'',[]))
    return L+fields(k.oi(e['sup']))
if __name__=='__main__':
    for f in sys.argv[1:]:
        k=Pkg(S+'x/'+f+'.uasset'); print('=====',k.name)
        for e in k.E:
            c=k.oi(e['cls'])
            if not c or re.search(r'/(Function|SCS_Node|InheritableComponentHandler|WidgetBlueprintGeneratedClass|AnimBlueprintGeneratedClass)$',c): continue
            if c.endswith('GeneratedClass'): print('  class',e['name'],'super',k.oi(e['sup']),'own',own(k,e)); continue
            if c.startswith('/'): path=c
            else: path='/Game/'+f
            o={}
            try:
                F=fields(path); _,p=tagged(k,k.b,k.H+e['off'],F,c,o); o['_left']=k.H+e['off']+e['size']-p
            except Exception as x: o['_stop']=repr(x)[:500]
            print('--',e['name'],c); pprint.pprint(o,width=170,sort_dicts=False)
