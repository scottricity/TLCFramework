"""Takes the materials and textures of the game's paints apart and puts them together again: unchanged ones must come out the same byte for byte, and
the rule for the tiles' edges must be the one the game's own textures follow. Run after a game update.   selftest.py [part of all, e.g. 1/4]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from material import Material, Package, Problem, LOWER_PAINTS, parts
from cooked_texture import Texture, decode
a, n = map(int, (sys.argv[1] if len(sys.argv) > 1 else '1/1').split('/')); bad = 0; same = [0, 0]; seen = set()
for p in LOWER_PAINTS()[a-1::n]:
    for part, m in parts(p).items():
        try:
            x = Material(m); b, need, more = x.write(); ok = b == x.k.b
            if not ok: print('  different:', m); bad += 1
            same[0] += ok
            t = next(v for q, v in x.params().items() if q in ('PaintTexture', 'Paint', 'ColoredPatternT', 'PaintBucketPaint'))
            if t in seen or not t.startswith('/Game/'): continue
            seen.add(t); y = Texture(t[6:]); b, _, more = y.write(); ok = b == y.k.b; ok &= sorted(at for *_, at in y.tiles())[-1] + y.per[0] <= len(y.bulk); same[1] += ok
            if not ok: print('  different:', t); bad += 1
        except Problem as e: print('  refused:', part, m, e); bad += 'BoatFlag_Octopus' not in str(e)       # this one is stored in an unusual way and is not used
if a == 1:                                                                  # edges: a tile's border shows the neighbours, wrapping round
    for t in ('BoatDecoration_France', 'Paint_France'):
        y = Texture(t); full = y.ts + 2*y.border; r = np.arange(-y.border, y.ts+y.border)
        for m in (0, 3, 6, 7, 8):
            w, h = max(1, y.w >> m), max(1, y.h >> m); im = y.pixels(m); L = [q for q in y.tiles() if q[0] == m][:40]
            d = max((np.abs(decode(y.fmt, full, full, bytes(y.bulk[at:at+y.per[0]])).astype(int) - im[((ty*y.ts+r) % h)[:, None], (tx*y.ts+r) % w])).mean() for _, tx, ty, at in L) if L else 0
            print(f'  {t} mip {m} {w}x{h}: edges off by {d:.2f} of 255'); bad += d > 8
print(f'{same[0]} materials and {same[1]} textures identical, {bad} problems'); sys.exit(bool(bad))
