"""Where things are on this computer. Every tool asks here, so nothing else has a path in it.

Looked for in this order: an environment variable, settings.json next to the README (copy settings.example.json), the usual places.
  python tools/tlcpaths.py      shows what was found"""
import os, json, re, glob
TOOLS = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); ROOT = os.path.dirname(TOOLS)
os.environ['TLC_ROOT'] = ROOT                                     # for the scripts that run inside Unreal
EXE_IN_GAME = 'Voyage/Binaries/Win64/VoyageSteam-Win64-Shipping.exe'
HELP = dict(game='the folder of The Last Caretaker (the one with "Voyage" in it)', oodle='an oo2core*.dll; Unreal Engine 5.8 brings one, see README', ue='the folder of Unreal Engine 5.8', blender='blender.exe')
VARIABLE = dict(game='TLC_GAME', oodle='OODLE', ue='UE', blender='BLENDER')

def _settings():
    f = ROOT + '/settings.json'
    return json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {}
def _libraries():
    """folders of all Steam libraries"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k: steam = winreg.QueryValueEx(k, 'SteamPath')[0]
        return [p.replace('\\\\', '/') for p in re.findall(r'"path"\s+"([^"]+)"', open(steam + '/steamapps/libraryfolders.vdf', encoding='utf-8').read())]
    except (ImportError, OSError): return []
def _usual(what):
    if what == 'game': return [l + '/steamapps/common/Voyage' for l in _libraries()]
    if what == 'ue': return ['C:/Program Files/Epic Games/UE_5.8']
    if what == 'blender': return [l + '/steamapps/common/Blender/blender.exe' for l in _libraries()] + sorted(glob.glob('C:/Program Files/Blender Foundation/Blender */blender.exe'), reverse=True)
    r = glob.glob(TOOLS + '/oo2core*.dll'); u = find('ue')
    return r + (glob.glob(u + '/Engine/Binaries/DotNET/AutomationTool/AutomationScripts/Gauntlet/*/runtimes/win-x64/native/oo2core*.dll') if u else [])
def _good(what, p): return os.path.exists(p + '/' + EXE_IN_GAME if what == 'game' else p + '/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' if what == 'ue' else p)
def find(what):
    """-> path, or None"""
    own = os.environ.get(VARIABLE[what]) or _settings().get(what)
    if own:
        own = own.replace('\\', '/').rstrip('/')
        if not _good(what, own): raise SystemExit(f'{own} is not {HELP[what]}. Correct it in settings.json or in the variable {VARIABLE[what]}.')
        return own
    return next((p.replace('\\', '/') for p in _usual(what) if _good(what, p)), None)
def need(what):
    p = find(what)
    if not p: raise SystemExit(f'Not found: {HELP[what]}. Name it in settings.json ("{what}") or in the variable {VARIABLE[what]}.')
    return p
def classes():
    """the list of the game's classes, made by setup.py"""
    f = TOOLS + '/reflect/classes.txt'
    if not os.path.exists(f): raise SystemExit('Run this first, once: python tools/setup.py')
    return f
def __getattr__(name):                                            # tlcpaths.PAKS and so on: looked up only when a tool needs it
    if name == 'GAME': return need('game')
    if name == 'PAKS': return need('game') + '/Voyage/Content/Paks/'
    if name == 'EXE': return need('game') + '/' + EXE_IN_GAME
    if name in ('OODLE', 'UE', 'BLENDER'): return need(name.lower())
    raise AttributeError(name)
if __name__ == '__main__':
    for w in HELP: print(f'{w:8} {find(w) or "- not found: " + HELP[w]}')
