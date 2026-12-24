"""Which bones of the game matter, and finding their counterparts in a model with another rig."""
import re, unicodedata
FINGERS = ('thumb', 'index', 'middle', 'ring', 'pinky'); SPINE = ['spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05']
def both(*n): return [f'{x}_{s}' for s in 'lr' for x in n]
NEEDED = ['pelvis', 'head'] + both('upperarm', 'lowerarm', 'hand', 'thigh', 'calf', 'foot')            # a model without these is refused (plus one bone for the spine)
WANTED = ['neck_01'] + both('clavicle', 'ball') + both(*[f'{f}_0{i}' for f in FINGERS for i in (1, 2, 3)])   # works without, but looks stiffer
CORE = ['pelvis'] + SPINE + ['neck_01', 'neck_02', 'head'] + both('clavicle', 'upperarm', 'lowerarm', 'hand', *[f'{f}_metacarpal' for f in FINGERS[1:]], *[f'{f}_0{i}' for f in FINGERS for i in (1, 2, 3)], 'thigh', 'calf', 'foot', 'ball')
# "jiggle" in model.json: the game's skeleton has no bones of its own for these, so helpers that carry no skin on the default player take them.
# A post-process blueprint on the mesh first puts each carrier exactly on its anchor, the game bone the part rests on (Copy Bone), then lets it spring (Spring Controller).
# part: (carrier, bounce in Hz, damping ratio, reach in cm)
JIGGLE = {'breast_l': ('spine_04_latissimus_l', 2.4, .15, 4.0), 'breast_r': ('spine_04_latissimus_r', 2.4, .15, 4.0), 'butt_l': ('thigh_twistCor_01_l', 3.0, .2, 3.0), 'butt_r': ('thigh_twistCor_01_r', 3.0, .2, 3.0),
          'penis': ('thigh_twistCor_02_l', 2.0, .2, 4.0)}
SOFT = re.compile(r'breast|boob|bust|chest_?(l|r)\b|oppai|乳|butt|glute|buttock|hip_?cheek|尻|penis|shaft|genital', re.I)
PARTS = [('foot', r'foot|ankle|足首'), ('ball', r'toebase|toes?\d?|ball|つま先'), ('lowerarm', r'forearm(bend)?|lowerarm|armlower|elbow|lowarm|ひじ'), ('hand', r'hand|wrist|手首'), ('clavicle', r'clavicle|shoulder|collar(bone)?|肩'),
         ('upperarm', r'upperarm|armupper|uparm|arm|shldr(bend)?|腕'), ('thigh', r'thigh(bend)?|upleg|upperleg|legupper|足'), ('calf', r'calf|shin|lowerleg|leglower|lowleg|leg|knee|ひざ')]
MIDDLE = [('pelvis', r'hips?|pelvis|下半身|rootx?hips'), ('head', r'head|頭'), ('neck', r'neck(lower|twist)?\d*|首')]
FINGER = [('thumb', r'thumb|親指|finger0\d?'), ('index', r'index\w*|fingerindex|pointer\w*|人指|人差指|finger1\d?'), ('middle', r'mid(dle)?\w*|中指|finger2\d?'), ('ring', r'ring\w*|薬指|finger3\d?'), ('pinky', r'pinky\w*|little\w*|小指|finger4\d?')]
SKIP = re.compile(r'(?<!neck)twist|roll|correct|helper|share|_end|\bend$|nub|dummy|pole|target|ctrl|control|(^|[^a-z])ik([^a-z]|$)|socket|weapon|mch-|捩|ik|キャンセル|補助|(?<!つま)先$', re.I)
def split(name):
    """a bone's name -> (side 'l', 'r' or '', its bare name)"""
    n = unicodedata.normalize('NFKC', name); n = re.sub(r'^.*[:|]', '', n); n = re.sub(r'^(mixamorig\d*|DEF-|ORG-|J_(Bip|Sec|Adj)_|Bip0*\d*[ _]|CC_Base_|ValveBiped[._]Bip01_|bip_|b_|bn_|jnt_|sk_)', '', n, flags=re.I); s = ''
    n = re.sub(r'[._]0\d\d$', '', n) if re.search(r'\.\d\d\d$', n) else n
    if n[:1] in '左右': return 'lr'[n[0] == '右'], n[1:]
    for pat in (r'^(left|right)(?=[A-Z_ .\-]|[a-z])', r'(?<=[a-z0-9_ .\-])(left|right)$', r'(?<=[_ .\-])([lr])$', r'^([lr])(?=[_ .\-])', r'(?<=[_ .\-])([lr])(?=[_ .\-])', r'^([lr])(?=[A-Z])', r'(?<=[a-z0-9])([LR])$'):
        m = re.search(pat, n, re.I if 'left' in pat or '_ ' in pat else 0)
        if m: s = m.group(1)[0].lower(); n = n[:m.start()]+n[m.end():]; break
    return s, re.sub(r'[^a-z0-9\u3040-\u9fff]', '', re.sub(r'^c[_ ]|[_ ]c[_ ]', '', n.lower()))
def is_game_rig(names): s = set(names); return sum(b in s for b in CORE) >= 40
def guess(names, parent, weight):
    """names and parents of the model's bones, and how much skin each one's subtree holds -> {game bone: model bone}"""
    if is_game_rig(names): s = set(names); return {b: b for b in CORE if b in s}
    depth = []
    for i, p in enumerate(parent): depth.append(0 if p < 0 else depth[p]+1 if p < i else 99)
    cut = [None if SKIP.search(n) else split(n) for n in names]; out = {}; kids = {}
    for i, p in enumerate(parent): kids.setdefault(p, []).append(i)
    def under(i, a):
        while i >= 0:
            if i == a: return True
            i = parent[i]
        return False
    def pick(side, pat, top=None):
        c = [i for i, x in enumerate(cut) if x and x[0] == side and re.fullmatch(pat, x[1]) and weight[i] > 0 and (top is None or under(i, top))]; return min(c, key=lambda i: (depth[i], i)) if c else None
    for part, pat in MIDDLE:
        i = pick('', pat)
        if i is not None: out[part] = i
    for s in 'lr':
        for part, pat in PARTS:
            i = pick(s, pat)
            if i is not None and i not in out.values(): out[f'{part}_{s}'] = i
        # a rig that calls the upper arm "shoulder" has no collar bone
        if f'clavicle_{s}' in out and f'upperarm_{s}' not in out: out[f'upperarm_{s}'] = out.pop(f'clavicle_{s}')
        hand = out.get(f'hand_{s}')
        for f, pat in FINGER:
            c = [i for i, x in enumerate(cut) if x and x[0] == s and weight[i] > 0 and (hand is None or (under(i, hand) and i != hand)) and re.fullmatch(f'({pat})(proximal|intermediate|distal|metacarpal|[a-c])?\\d*', re.sub(r'^(hand|finger(?=[a-z])|f(?=index|middle|ring|pinky))', '', x[1]))]
            c.sort(key=lambda i: (depth[i], i)); chain = [i for n, i in enumerate(c) if n == 0 or under(i, c[0])]
            if len(chain) > 3 or (chain and 'metacarpal' in names[chain[0]].lower()): chain = chain[1:]            # the first one lies inside the palm
            for k, i in enumerate(chain[:3]): out[f'{f}_0{k+1}_{s}'] = i
    chain = []                                                          # the spine: whatever lies between the hips and the neck, by the way up from the head
    i = out.get('neck', out.get('head', -1)); i = parent[i] if i >= 0 else -1
    while i >= 0 and i != out.get('pelvis'):
        chain.append(i); i = parent[i]
    if i < 0: chain = [j for j, x in enumerate(cut) if x and not x[0] and re.fullmatch(r'(spine|chest|upperchest|torso|abdomen\w*|waist|上半身)\d*', x[1]) and weight[j] > 0][::-1]
    out['spine'] = [names[j] for j in chain[::-1] if j not in out.values()]
    if 'neck' in out: out['neck_01'] = out.pop('neck')
    return {k: (v if isinstance(v, list) else names[v]) for k, v in out.items()}
