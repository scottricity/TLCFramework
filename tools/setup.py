"""Run once before using the tools, and again after every update of the game:   python tools/setup.py
Checks what is installed and reads the game's class list out of its executable. The game's files are only read."""
import sys, os, subprocess, importlib.util
import tlcpaths
if sys.version_info < (3, 12): sys.exit('Python 3.12 or newer is needed.')
gone = [n for n, m in (('numpy', 'numpy'), ('pillow', 'PIL'), ('scipy', 'scipy')) if not importlib.util.find_spec(m)]
if gone: sys.exit('Missing: ' + ', '.join(gone) + '. Run: python -m pip install -r requirements.txt')
for w in tlcpaths.HELP: print(f'{w:8} {tlcpaths.find(w) or "- not found: " + tlcpaths.HELP[w]}')
exe = tlcpaths.EXE; tlcpaths.OODLE; R = tlcpaths.TOOLS + '/reflect/'
def step(text, *args):
    print(text, '...', flush=True); r = subprocess.run([sys.executable, *args], capture_output=True, text=True)
    if r.returncode: sys.exit(r.stdout[-1500:] + r.stderr[-1500:])
step('reading the classes', R + 'classes.py', exe, R + 'classes.new'); os.replace(R + 'classes.new', R + 'classes.txt')
if os.path.exists(R + 'cooked/script.txt'): os.remove(R + 'cooked/script.txt')      # the reader makes it anew
step('reading the item fields', tlcpaths.TOOLS + '/items/make_schema.py', exe)
step('trying one item', tlcpaths.TOOLS + '/items/build.py', 'show', 'DA_Prop_WorkTable')
print('Ready.' + ('' if tlcpaths.find('ue') and tlcpaths.find('blender') else ' Without Unreal and Blender: paints, items that keep a game model, and cartridges without artwork.'))
