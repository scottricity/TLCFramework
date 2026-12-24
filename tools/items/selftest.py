"""Takes every item of the game apart and puts it together again unchanged: the result must be the same bytes. Run after a game update."""
import os, sys, re; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from package import *
same, refused, wrong = 0, [], []
for f in sorted(archive.FILES):
    if not (f.startswith('Data/') and f.endswith('.uasset') and '/DA_' in f): continue
    try: k = Package(f[:-7]); n = k.path.rsplit('/', 1)[-1]; c = next((k.oi(e['cls']) or '' for e in k.E if e['name'] == n), '')
    except Exception: continue
    if not re.match('/Script/Voyage/Voyage(Item(?!CategoryAsset|MemoryTrait)|Cartridge|Paint)', c): continue
    try: it = Item(f[:-7])
    except Problem as x:
        refused.append(f'{n}: {x}'); continue
    if it.write()[0] == it.k.b: same += 1
    else: wrong.append(it.old)
print(f'{same} items identical, {len(wrong)} different {wrong[:10]}, {len(refused)} refused'); [print('  ' + x) for x in refused]; sys.exit(bool(wrong))
