"""Usage: kismet.py <path under Content> [function regex] -> blueprint bytecode as readable statements (offset: expression)."""
import sys,io,struct,re
from zen import *
from props import *
class K:
    def __init__(s,k,o,end): s.k=k; s.b=k.b; s.p=o; s.end=end; s.m=0
    def r(s,f,mem=None):
        z=struct.calcsize('<'+f); v=struct.unpack_from('<'+f,s.b,s.p)[0]; s.p+=z; s.m+=mem or z; return v
    def name(s):
        i=s.r('I',0) or 0; n=struct.unpack_from('<I',s.b,s.p-4)[0]; q=struct.unpack_from('<I',s.b,s.p)[0]; s.p+=4; s.m+=12-4
        return s.k.N[n]+(f'_{q-1}' if q else '')
    def obj(s):
        i=struct.unpack_from('<i',s.b,s.p)[0]; s.p+=4; s.m+=8
        try: return str(s.k.ref(i))
        except Exception as e: return f'obj{i}'
    def path(s):
        n=struct.unpack_from('<i',s.b,s.p)[0]; s.p+=4; L=[]
        assert 0<=n<5,'path %d @%x'%(n,s.p)
        for _ in range(n): a,q=struct.unpack_from('<II',s.b,s.p); s.p+=8; L.append(s.k.N[a]+(f'_{q-1}' if q else ''))
        s.p+=4; s.m+=8; return '.'.join(L) or 'null'
    def until(s,t):
        L=[]
        while s.b[s.p]!=t: L.append(s.e())
        s.p+=1; s.m+=1; return ', '.join(L)
    def cstr(s,w=1):
        a=s.p
        if w==1:
            while s.b[s.p]: s.p+=1
            s.p+=1; s.m+=s.p-a; return repr(s.b[a:s.p-1].decode('latin1'))
        while s.b[s.p:s.p+2]!=b'\0\0': s.p+=2
        s.p+=2; s.m+=s.p-a; return repr(s.b[a:s.p-2].decode('utf-16le'))
    def e(s):
        o=s.r('B'); short=lambda x:x.split('/')[-1]
        if o in(0,1,2,0x48,0x6c): return s.path()
        if o==4: return 'return '+s.e()
        if o==6: return 'goto %d'%s.r('I')
        if o==7: j=s.r('I'); return f'if not ({s.e()}) goto {j}'
        if o==9: s.r('H'); s.r('B'); return 'assert '+s.e()
        if o==0xb: return 'nop'
        if o==0xc: s.r('i'); return 'nop'
        if o==0xf: s.path(); a=s.e(); return f'{a} = {s.e()}'
        if o in(0x14,0x43,0x44,0x5f,0x60): a=s.e(); return f'{a} = {s.e()}'
        if o==0x64: a=s.path(); return f'frame.{a} = {s.e()}'
        if o in(0x15,): return ''
        if o==0x17: return 'self'
        if o in(0x19,0x1a,0x12): a=s.e(); s.r('I'); s.path(); return f'{a}.{s.e()}'
        if o in(0x1b,0x45): n=s.name(); return f'{n}({s.until(0x16)})'
        if o in(0x1c,0x46,0x68): n=short(s.obj()); return f'{n}({s.until(0x16)})'
        if o==0x63: n=short(s.obj()); a=s.e(); return f'{a}.broadcast {n}({s.until(0x16)})'
        if o==0x1d: return str(s.r('i'))
        if o==0x1e: return '%gf'%s.r('f')
        if o==0x1f: return s.cstr()
        if o==0x34: return s.cstr(2)
        if o==0x20: return '<'+s.obj()+'>'
        if o==0x21: return "'"+s.name()+"'"
        if o in(0x22,0x23): return 'V(%g,%g,%g)'%(s.r('d'),s.r('d'),s.r('d'))
        if o==0x41: return 'Vf(%g,%g,%g)'%(s.r('f'),s.r('f'),s.r('f'))
        if o==0x2b: return 'T(%s)'%','.join('%g'%s.r('d') for _ in range(10))
        if o in(0x24,0x2c): return str(s.r('B'))
        if o in(0x25,0x26): return str(o-0x25)
        if o==0x27: return 'true'
        if o==0x28: return 'false'
        if o in(0x2a,0x2d): return 'null'
        if o==0x29:
            t=s.r('B')
            if t==0: return "text''"
            if t==1: a=[s.e() for _ in range(3)]; return 'text '+a[0]
            if t in(2,3): return 'text '+s.e()
            if t==4: s.obj(); a=s.e(); return f'text {a}:{s.e()}'
            raise Exception('text %d'%t)
        if o in(0x2e,0x13,0x52,0x54,0x55): n=short(s.obj()); return f'cast<{n}>({s.e()})'
        if o==0x2f: n=short(s.obj()); s.r('i'); return f'{n}{{{s.until(0x30)}}}'
        if o==0x31: a=s.e(); return f'{a} = [{s.until(0x32)}]'
        if o==0x33: return s.path()
        if o in(0x35,0x36): return str(s.r('q'))
        if o==0x37: return '%g'%s.r('d')
        if o==0x38: s.r('B'); return s.e()
        if o==0x42: a=s.path(); return f'{s.e()}.{a}'
        if o==0x4b: return 'delegate '+s.name()
        if o==0x4c: return 'push %d'%s.r('I')
        if o==0x4d: return 'pop'
        if o==0x4e: return 'goto* '+s.e()
        if o==0x4f: return f'if not ({s.e()}) pop'
        if o==0x51: return s.e()
        if o==0x53: return 'END'
        if o in(0x50,0x5a,0x5e): return 'trace'
        if o==0x5b: return 'offset %d'%s.r('I')
        if o in(0x5c,0x62): a=s.e(); return f'{a} +/- {s.e()}'
        if o==0x5d: return 'clear '+s.e()
        if o==0x61: n=s.name(); a=s.e(); return f'bind {n} {a} {s.e()}'
        if o==0x65: s.path(); s.r('i'); return f'[{s.until(0x66)}]'
        if o==0x67: return 'soft '+s.e()
        if o==0x69:
            n=s.r('H'); s.r('I'); a=s.e(); L=[]
            for _ in range(n): c=s.e(); s.r('I'); L.append(f'{c}: {s.e()}')
            return f'switch({a}){{{"; ".join(L)}; else {s.e()}}}'
        if o==0x6b: a=s.e(); return f'{a}[{s.e()}]'
        raise Exception('opcode %x at %x'%(o,s.p-1))
if __name__=='__main__':
    sys.stdout=io.TextIOWrapper(sys.stdout.buffer,encoding='utf-8',errors='replace')
    k=Pkg(S+'x/'+sys.argv[1]+'.uasset'); rx=sys.argv[2] if len(sys.argv)>2 else '.'
    raw=[struct.unpack_from('<Q',k.b,o)[0] for o in range(k.exp,k.eb-71,72)]
    cut=len(k.b)-k.H-sum(e['size'] for e in k.E); base=min(raw)
    for e,so in zip(k.E,raw): # exports lie one after the other in this format; zen.py's guess at the start can be wrong
        if not re.search(rx,e['name']): continue
        o=k.H+so-base; end=o+e['size']; b=k.b
        for i in range(o,end-9):
            mem,dsk=struct.unpack_from('<ii',b,i)
            if 2<dsk<mem*4 and 2<mem<dsk*4 and i+8+dsk<=end and b[i+7+dsk]==0x53 and dsk>=3:
                x=K(k,i+8,i+8+dsk); out=[]
                try:
                    while x.p<x.end: m=x.m; out.append(f'{m:6d}: {x.e()}')
                except Exception as ex:
                    if len(out)<3: continue
                    out.append('!! '+repr(ex))
                print('== function',e['name']); print('\n'.join(out)); break
