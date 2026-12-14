"""Short: animate + render frames (portrait). env: SCALE, SAMPLES, FPS, START, END, FRAMES, OUTDIR, ENGINE, GPU_INDEX, DRY"""
import os, sys, json, math, random, time
HERE = os.path.dirname(os.path.abspath(__file__))
SCALE = os.environ.get('SCALE', '.5'); SAMPLES = os.environ.get('SAMPLES', '8')
os.environ['NORENDER'] = '1'; os.environ.pop('LANDSCAPE', None)
os.environ.setdefault('BOARD_PNG', os.path.join(HERE, 'board.png'))
for k, v in {'TOP_T': '#c0603f', 'TOPD_T': '#9a4a2f', 'PANTS_T': '#5d6340', 'TOP_C': '#2f8a86', 'TOPD_C': '#236c69', 'PANTS_C': '#cbbfa6'}.items(): os.environ.setdefault(k, v)
sys.path.insert(0, HERE)
import board_sd as board, phone_sd as phonepg
fp = os.path.join(HERE, 'PatrickHand-Regular.ttf')
if os.path.exists(fp): board.FONT = fp
TLJ = json.load(open(os.path.join(HERE, 'tl_sd.json'))); LIPS = json.load(open(os.path.join(HERE, 'lips_sd.json')))
LINES = TLJ['lines']; LN = {l['id']: l for l in LINES}; TOTAL = TLJ['total']; EV = TLJ['events']; SIGH0, SIGH1 = EV['sigh']; PIANO0 = EV['piano'][0]
board.draw(0.0, LN, os.environ['BOARD_PNG'])
PH_PNG = os.environ.get('PHONE_PNG', os.path.join(HERE, 'phone.png')); phonepg.phone_page(0, 'SIGNS').save(PH_PNG)
CAL_PNG = os.path.join(HERE, f'cal_{os.getpid()}.png'); phonepg.calendar(CAL_PNG)
sys.argv = ['scene.py', 'WIDE', '/tmp/_x.png', SCALE, SAMPLES]
exec(compile(open(os.path.join(HERE, 'scene.py')).read(), 'scene.py', 'exec'))
from mathutils import Vector, Euler, Matrix, Quaternion
FPS = int(os.environ.get('FPS', '24')); N = int(TOTAL * FPS)
OUTDIR = os.environ.get('OUTDIR', os.path.join(HERE, 'frames')); os.makedirs(OUTDIR, exist_ok=True)
clamp = lambda x, a=0.0, b=1.0: max(a, min(b, x))
eio = lambda x: .5 - .5 * math.cos(math.pi * clamp(x))
s_ = lambda i, f=0.0: LN[i]['s'] + LN[i]['d'] * f
e_ = lambda i: LN[i]['s'] + LN[i]['d']
def win(t, a, b, ra=.3, rb=.35): return eio((t - (a - ra)) / ra) * (1 - eio((t - b) / rb))
def during(t, i, f0=0.0, f1=1.0, ra=.3, rb=.35): return win(t, s_(i, f0), s_(i, f1), ra, rb)
def cur_line(k, t):
    for l in LINES:
        if l['spk'] == k and l['s'] - .25 <= t <= l['s'] + l['d'] + .35: return l
    return None
# ---------- audio features ----------
PEAKS = {}; PAUSES = {'T': [], 'C': [], 'P': []}
for l in LINES:
    e = LIPS[l['id']]['e']; th = max(.62, sorted(e)[int(len(e) * .8)] if e else 1)
    pk = []; last = -99
    for j in range(1, len(e) - 1):
        if e[j] >= th and e[j] >= e[j - 1] and e[j] >= e[j + 1] and j - last >= 9: pk.append(l['s'] + j / 30); last = j
    PEAKS[l['id']] = pk
    run = 0
    for j, v in enumerate(e):
        if v < .08: run += 1
        else:
            if run >= 8 and j - run > 3: PAUSES[l['spk']].append(l['s'] + (j - run) / 30)
            run = 0
NODAMP = {'deflated': .5, 'deadpan': .3, 'flat': .45, 'matter': .6, 'dry': .5, 'disappointed': .35, 'quietly': .5, 'thinking': .5}
def nods(k, t):
    l = cur_line(k, t)
    if not l: return 0.0
    amp = .055 * NODAMP.get(l['tag'], 1.0)
    return sum(amp * math.exp(-((t - (p + .05)) / .11) ** 2) for p in PEAKS[l['id']])
# ---------- key times ----------
T_SHOW = [(14.0, 18.35), (26.5, 29.85)]; T_PHONE_OFF = 31.0
T_JAB = (29.05, 29.85); T_POINT = (21.55, 23.6); T_PAT = (14.1, 15.75)
T_KEYS0, T_DROP = 44.8, 48.35; T_STARTLE = 99.75
SNZ = {'DUST': 40.95, 'PEPPER': 42.05, 'SUN': 43.75}
STAGE = {'DUST': (39.45, 41.3), 'PEPPER': (41.3, 42.55), 'SUN': (42.55, 44.8), 'MON': (74.95, 80.4)}
def stage_at(t):
    for k, (a, b) in STAGE.items():
        if a <= t < b: return k
    return None
# ---------- arms ----------
def arm_geo(k, s):
    W = .86 if k == 'T' else 1.0; DZ = .05 if k == 'T' else 0.0
    return Vector((s * .25 * W, .04, 1.04 + DZ)), Vector((s * .3 * W, -.02, .8 + DZ * .6)), Vector((s * .16 * W, -.31, .645))
def fk(k, s, a):
    sh, el, hd = arm_geo(k, s); sx, sz, ex = a
    return sh + Euler((sx, 0, sz * s)).to_matrix() @ ((el - sh) + Euler((ex, 0, 0)).to_matrix() @ (hd - el))
_IK = {}
def ik(k, s, tgt):
    key = (k, s, tuple(round(x, 3) for x in tgt))
    if key in _IK: return _IK[key]
    T = Vector(tgt); cost = lambda a: (fk(k, s, a) - T).length + .015 * abs(a[1]) + .01 * abs(a[2])
    best = min(((cost((a * .15, b * .15, c * .15)), [a * .15, b * .15, c * .15]) for a in range(-16, 4) for b in range(-8, 8) for c in range(-17, 2)), key=lambda x: x[0])
    a = best[1]; c = best[0]; step = .075
    while step > .004:
        moved = False
        for i in range(3):
            for d in (step, -step):
                b = a[:]; b[i] += d; cb = cost(b)
                if cb < c: a, c, moved = b, cb, True
        if not moved: step /= 2
    _IK[key] = tuple(a); return _IK[key]
G = {'C': {'spread': {-1: (-.38, -.33, .98), 1: (.38, -.33, .98)}, 'mouth': {-1: (-.02, -.27, 1.27)}, 'chin': {-1: (-.03, -.3, 1.22)},
           'startle': {-1: (-.2, -.42, 1.1), 1: (.2, -.42, 1.1)}, 'hands_lap': {-1: (-.05, -.38, .74), 1: (.07, -.38, .74)},
           'phone_hold': {-1: (-.1, -.44, .93)}, 'phone_up': {-1: (-.05, -.52, 1.1)}, 'show': {-1: (-.02, -.56, 1.06)}, 'jab': {1: (.04, -.56, 1.04)}, 'point_away': {1: (.46, -.25, 1.18)},
           'pat': {1: (.25, -.16, .62)}, 'fidget': {1: (.12, -.42, .8)},
           'spat': {-1: (-.25, -.14, .55), 1: (.25, -.14, .55)}, 'keys_up': {1: (.16, -.5, 1.12)}, 'cover': {-1: (-.03, -.3, 1.3)}, 'down': {-1: (-.24, -.1, .5), 1: (.24, -.1, .5)}},
     'T': {'explain': {-1: (-.2, -.5, .86)}, 'explain2': {1: (.2, -.48, .86)}, 'team': {-1: (-.04, -.46, .95), 1: (.06, -.46, .95)}, 'toC': {-1: (-.34, -.5, .95)}}}
def jump(t, hold=.15, t0=T_STARTLE): return win(t, t0 + .06, t0 + .06 + hold, .08, .35)
def snz_phase(t):
    """-> (pre 0..1 build-up, hit 0..1 snap) for the current stage sneeze"""
    st = stage_at(t)
    if st not in SNZ: return 0.0, 0.0
    ts = SNZ[st]; pre = win(t, ts - .45, ts - .02, .35, .05) if t < ts else 0.0
    hit = math.exp(-((t - ts) / .22) ** 2) if t >= ts - .02 else 0.0
    return pre, hit
def gestures(k, t):
    w = {}
    def add(n, v):
        if v > w.get(n, 0): w[n] = v
    st = stage_at(t)
    if k == 'C':
        if st in SNZ:
            pre, hit = snz_phase(t); add('down', .7 * (1 - hit)); add('cover', max(hit, win(t, SNZ[st], SNZ[st] + .45, .05, .3)))
            return w
        if st == 'MON':
            m3 = win(t, 78.6, 81, .25, .2)
            add('spat', (1 - m3) * (.75 + .25 * math.sin(t * 13))); add('keys_up', m3)
            return w
        if t < T_PHONE_OFF:
            sh = max(win(t, a, b, .3, .3) for a, b in T_SHOW)
            up = win(t, -1, 1.75, .1, .4); add('show', sh); add('phone_up', up); add('phone_hold', 1 - sh - up)
            add('jab', win(t, *T_JAB, .12, .25)); add('point_away', win(t, *T_POINT, .3, .3))
            add('pat', win(t, *T_PAT, .2, .3) * (.8 + .2 * math.sin(t * 16)))
        add('fidget', win(t, T_KEYS0, T_DROP, .3, .12))
        add('hands_lap', during(t, 'D12', 0, 1.0)); add('startle', jump(t, .45))
        add('hands_lap', during(t, 'D18', 0, 1.0)); add('chin', during(t, 'D20', 0, 1.1) * .9); add('spread', during(t, 'D22', 0, .9) * .8)
    else:
        for i in ('D08', 'D09', 'D10', 'D11', 'D13', 'D14', 'D16', 'D19'): add('explain', during(t, i, .05, .92) * .9)
        add('explain2', max(during(t, 'D09', .25, .75), during(t, 'D16', .2, .8), during(t, 'D11', .3, .9)) * .8)
        add('toC', max(during(t, 'D05', .2, 1.0), during(t, 'D17', .1, 1.0), during(t, 'D21', 0, 1.0)))
        add('team', win(t, 126.2, 128.6, .3, .4))
    return w
def arm_angles(k, t):
    w = gestures(k, t); out = {-1: [0.0, 0.0, 0.0], 1: [0.0, 0.0, 0.0]}
    for s in (-1, 1):
        tot = 0.0; acc = [0.0, 0.0, 0.0]
        for name, wt in w.items():
            tg = G[k][name].get(s)
            if tg is None or wt <= 1e-3: continue
            tg = list(tg)
            if name in ('explain', 'explain2'):
                tg[2] += .04 * math.sin(t * 3.1 + s) + .5 * nods(k, t); tg[0] += .03 * math.sin(t * 2.3)
            if name == 'spat': tg[2] += .05 * math.sin(t * 17 + s * 1.7); tg[0] += .03 * math.sin(t * 11 + s)
            a = ik(k, s, tuple(round(x, 2) for x in tg))
            for j in range(3): acc[j] += a[j] * wt
            tot += wt
        if tot > 1: acc = [x / tot for x in acc]
        out[s] = acc
    return out
# ---------- head ----------
POSE = {'hopeful': (.05, .07), 'curious': (.03, .07), 'warm': (0, .05), 'gentle': (.02, .07), 'reassuring': (.02, .05), 'friendly': (0, .04), 'disappointed': (.1, -.03),
        'quietly': (.08, .03), 'dry': (0, -.04), 'matter': (-.02, 0), 'playful': (0, .08), 'alarmed': (-.08, 0), 'deflated': (.13, .02),
        'offended': (-.06, -.05), 'thinking': (.06, .06), 'confident': (-.05, .03), 'excited': (0, .05)}
def head_target(k, t):
    yaw = .30 if k == 'C' else -.32; pitch = 0.0; tilt = 0.0
    l = cur_line(k, t)
    if l:
        w = win(t, l['s'], l['s'] + l['d'], .25, .45); p, tl = POSE.get(l['tag'], (0, 0)); pitch += p * w; tilt += tl * w
        if l['q']: qw = win(t, l['s'] + l['d'] * .45, l['s'] + l['d'] + .3, .3, .4); tilt += .13 * qw * (1 if k == 'C' else -1); pitch -= .04 * qw
    pitch += nods(k, t)
    if k == 'C':
        st = stage_at(t)
        if st in SNZ:
            pre, hit = snz_phase(t); ts = SNZ[st]
            after = win(t, ts, ts + .5, .02, .3)
            return .05 * math.sin(t * 2), -.3 * pre + .38 * hit + .1 * after * (1 - hit), .04
        if st == 'MON':
            m2 = win(t, 76.9, 78.6, .15, .15); m3 = win(t, 78.6, 81, .2, .2)
            y = (.6 * math.sin(t * 7.5)) * (1 - m2) * (1 - m3) + (-.55) * m2 + .3 * m3
            return y, .25 * (1 - m2) * (1 - m3) - .05 * m2 + .32 * m3, .05 * math.sin(t * 5) * (1 - m3)
        lk = max(win(t, -1, 1.75, .1, .35), win(t, 18.4, 21.3, .2, .3))          # looks down at the phone
        yaw += (-.05 - yaw) * lk; pitch += .3 * lk
        J = jump(t, .2); pitch -= .14 * J
        dn = win(t, T_DROP + .15, T_DROP + 1.4, .2, .4); pitch += .3 * dn; yaw += .1 * dn      # glances at the dropped keys
        zo = max(win(t, 16.1, 18.0, .3, .3), win(t, 50.3, 51.9, .3, .3)); yaw += (.05 - yaw) * zo * .8; pitch -= .04 * zo   # zone-out stare
        lean = during(t, 'D18', 0, 1.0); pitch += .06 * lean
        tilt += .04 * math.sin(t * .7 + 2)
    else:
        sh = max(win(t, a, b, .3, .3) for a, b in T_SHOW); yaw += .06 * sh; pitch += .08 * sh
        sg = win(t, SIGH0 + .1, s_('D23') - .1, .35, .35)
        pitch += .26 * sg
        yaw += .11 * math.sin((t - (SIGH0 + .3)) * 2 * math.pi / .55) * win(t, SIGH0 + .3, SIGH0 + 1.0, .2, .25)
        pitch += .06 * during(t, 'D23', 0, 1.2)
        tilt += .05 * math.sin(t * .6)
    return yaw, pitch, tilt
def smooth(f, t, w=.24, n=5): return sum(f(t - w * j / (n - 1)) for j in range(n)) / n
# ---------- face ----------
EYES = {k: [bpy.data.objects[f'{k}_eye{s}'] for s in (-1, 1)] for k in 'TC'}
GLINT = {k: [bpy.data.objects[f'{k}_glint{s}'] for s in (-1, 1)] + [bpy.data.objects[f'{k}_glint2{s}'] for s in (-1, 1)] for k in 'TC'}
BROWS = {k: [bpy.data.objects[f'{k}_brow{s}'] for s in (-1, 1)] for k in 'TC'}
EZ = {k: [e.scale[2] for e in EYES[k]] for k in 'TC'}
BZ0 = {k: [b.location[2] for b in BROWS[k]] for k in 'TC'}; BR0 = {k: [b.rotation_euler[1] for b in BROWS[k]] for k in 'TC'}
MO = {k: [bpy.data.objects[n] for n in ([f'{k}_mouth', f'{k}_teeth'] + (['T_lipline'] if k == 'T' else []))] for k in 'TC'}
MC = {k: bpy.data.objects[f'{k}_mclosed'] for k in 'TC'}; MZ = {k: [o.scale[2] for o in MO[k]] for k in 'TC'}; MCZ = {k: MC[k].scale[2] for k in 'TC'}
random.seed(7); BLINKS = {k: list(PAUSES[k]) for k in 'TC'}
for k in 'TC':
    x = random.uniform(.5, 2)
    while x < TOTAL: BLINKS[k].append(x); x += random.uniform(2.4, 5.0)
BLINKS['T'] += [SIGH0 + .2, s_('D23') - .05]
def blink(k, t):
    for b in BLINKS[k]:
        if b <= t <= b + .16: return 1 - abs((t - b) / .08 - 1)
    return 0.0
FACE = {'flat': (.78, -.2, 0), 'deadpan': (.66, -.3, 0), 'dry': (.75, -.2, -.3), 'hopeful': (1.1, .8, .3), 'curious': (1.05, .6, .2), 'alarmed': (1.22, 1.0, .6),
        'deflated': (.66, -.1, .9), 'disappointed': (.48, -.4, .85), 'warm': (.95, .2, .2), 'friendly': (1.0, .35, .1), 'gentle': (.92, .2, .4), 'reassuring': (.95, .3, .3),
        'playful': (1.0, .55, 0), 'quietly': (.85, .1, .5), 'matter': (.82, .1, 0), 'offended': (1.15, .5, -.7), 'thinking': (.82, .25, .35), 'confident': (1.02, .45, -.25), 'excited': (1, 0, 0)}
def face(k, t):
    acc = [0, 0, 0]; tot = 0
    for l in LINES:
        if l['spk'] != k: continue
        w = win(t, l['s'], l['s'] + l['d'], .25, .45)
        if w > 0:
            f = list(FACE[l['tag']])
            if l['q']: f[1] += .4 * win(t, l['s'] + l['d'] * .45, l['s'] + l['d'] + .3)
            for j in range(3): acc[j] += f[j] * w
            tot += w
    base = (.92, 0, 0)
    J = jump(t, .3)
    if k == 'C' and J > 0: acc = [acc[0] * (1 - J) + 1.28 * J, acc[1] * (1 - J) + 1.1 * J, acc[2] * (1 - J) + .5 * J]; tot = max(tot, J) if tot >= 1 else tot + J * (1 - tot)
    if k == 'T':
        sg = win(t, SIGH0, s_('D23'), .2, .2)
        if sg > 0: acc = [acc[0] * (1 - sg) + .35 * sg, acc[1] * (1 - sg) - .3 * sg, acc[2] * (1 - sg) + .7 * sg]; tot = max(tot, sg)
    if tot < 1: acc = [acc[j] + base[j] * (1 - tot) for j in range(3)]
    else: acc = [a / tot for a in acc]
    if k == 'C':
        st = stage_at(t)
        if st in SNZ:
            pre, hit = snz_phase(t); return [.92 - .45 * pre - .85 * hit, .5 * pre, .6 * pre]
        if st == 'MON':
            m3 = win(t, 79.1, 81, .15, .2); return [1.1 * (1 - m3) + .62 * m3, .8 * (1 - m3) - .3 * m3, .6 * (1 - m3)]
        zo = max(win(t, 16.1, 18.0, .3, .3), win(t, 50.3, 51.9, .3, .3))
        acc = [acc[0] * (1 - zo) + .62 * zo, acc[1] * (1 - zo) - .1 * zo, acc[2] * (1 - zo)]
    return acc
def lip(i, t):
    L = LIPS.get(i); k = int((t - L['s']) * 30)
    return L['e'][k] if 0 <= k < len(L['e']) else 0.0
SPK = {k: [l['id'] for l in LINES if l['spk'] == k] for k in 'TCP'}
def talk(k, t): return min(1.0, sum(lip(i, t) for i in SPK[k]))
def speaking(k, t): return any(l['spk'] == k and l['s'] - .05 <= t <= l['s'] + l['d'] + .05 for l in LINES)
# ---------- room props: phone (live screen) + keys ----------
PROPS_T = [bpy.data.objects[n] for n in ['T_pad', 'T_padback', 'T_pen'] + [f'T_padline{i}' for i in range(4)]]
BAG = [bpy.data.objects['C_bag'], bpy.data.objects['C_bagband']]; CHIP = bpy.data.objects['C_chip']
PHONE_B = bpy.data.objects['C_phone']; OLDSCR = bpy.data.objects['C_screen']
def img_mat(name, path, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    o = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission'); im = nt.nodes.new('ShaderNodeTexImage')
    im.image = bpy.data.images.load(path, check_existing=False); im.interpolation = 'Cubic'; im.extension = 'EXTEND'
    nt.links.new(im.outputs['Color'], e.inputs['Color']); e.inputs['Strength'].default_value = strength; nt.links.new(e.outputs[0], o.inputs[0])
    return m, im
def quad(name, w, h, m, parent=None):
    me = bpy.data.meshes.new(name); me.from_pydata([(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for li, (u, v) in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]): uv.data[li].uv = (u, v)
    me.materials.append(m); ob = bpy.data.objects.new(name, me); C.objects.link(ob)
    if parent: ob.parent = parent
    return ob
PHM, PHIMG = img_mat('phonescr', PH_PNG, 1.6)
SCR = quad('C_screen2', .066, .132, PHM, parent=OLDSCR.parent)
SCR.matrix_parent_inverse = OLDSCR.matrix_parent_inverse.copy(); SCR.location = OLDSCR.location + Vector((0, -.0035, 0)); SCR.rotation_euler = OLDSCR.rotation_euler
PHL = bpy.data.lights.new('phonelight', 'POINT'); PHL.energy = 1.2; PHL.color = (.65, .75, 1.0); PHL.shadow_soft_size = .05
PHLO = bpy.data.objects.new('phonelight', PHL); C.objects.link(PHLO); PHLO.parent = SCR; PHLO.location = (0, .1, .06)
PHONE = [PHONE_B, SCR, PHLO]
GOLD = mat('keymetal', '#d9b25a', .3, metal=1.0); STEEL = mat('keysteel', '#b9c0c8', .3, metal=1.0)
def build_keys(pre, loc, parent_side=None):
    x, y, z = loc
    obs = [torus(pre + 'ring', .022, .004, (x, y, z), STEEL, rot=(90, 0, 0)),
           rbox(pre + 'k1', (.016, .004, .055), (x - .008, y, z - .045), GOLD, bev=.002, rot=(0, 15, 0)),
           rbox(pre + 'k2', (.016, .004, .05), (x + .012, y, z - .04), STEEL, bev=.002, rot=(0, -20, 0)),
           ell(pre + 'tag', .014, (x + .02, y, z - .012), mat('keytag', '#e2463a', .5), scale=(1, .4, 1.3), seg=12)]
    for o in obs: o.scale = Vector(o.scale) * 1.5
    if parent_side:
        for o in obs: prop_on('C', parent_side, o)
    return obs
KEYS_H = build_keys('KH_', (.17, -.41, .6), parent_side=1)
KEYS_F = build_keys('KF_', (0, 0, 0)); KF0 = {o: o.location.copy() for o in KEYS_F}; KFR = {o: Vector(o.rotation_euler) for o in KEYS_F}
M_CL = CL.matrix_world.copy()
KP0 = M_CL @ Vector((.13, -.45, .74)); KP1 = M_CL @ Vector((.2, -.58, .015))
def keys_floor(t):
    u = t - T_DROP
    if u < 0: return None
    T1 = .38
    if u < T1: k = u / T1; p = KP0.lerp(KP1, k); p.z = KP0.z + (KP1.z - KP0.z) * k * k
    else: b = max(0.0, math.sin((u - T1) / .16 * math.pi)) * .03 * math.exp(-(u - T1) * 6); p = KP1.copy(); p.z += b
    return p, min(1.0, u / T1)
# ---------- the imagination stage (reusable; far from the room) ----------
X0 = 40.0; SC_ = Vector((X0, 0, 0))
STG = empty('stage', (X0, 0, 0))
def cyc():
    bm = bmesh.new(); prof = [(-8.0, 0.0), (-3.0, 0.0), (0.0, 0.0), (1.2, 0.0)]
    for i in range(1, 13): a = math.pi / 2 * i / 12; prof.append((1.2 + 2.6 * math.sin(a), 2.6 - 2.6 * math.cos(a)))
    prof += [(3.8, 6.0), (3.8, 10.0)]
    xs = [-10 + 2 * i for i in range(11)]; V = [[bm.verts.new((x, y, z)) for (y, z) in prof] for x in xs]
    for i in range(len(xs) - 1):
        for j in range(len(prof) - 1): bm.faces.new((V[i][j], V[i + 1][j], V[i + 1][j + 1], V[i][j + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj('cyc', bm, None, STG); return ob
CYC = cyc(); CYCM = bpy.data.materials.new('cycm'); CYCM.use_nodes = True; CYC.data.materials.append(CYCM)
CB = CYCM.node_tree.nodes['Principled BSDF']; CB.inputs['Roughness'].default_value = .95
for p in CYC.data.polygons: p.use_smooth = True
def setlin(sock, hexc, alpha=True):
    c = tuple(int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)); lin = tuple((x / 12.92) if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)
    sock.default_value = (*lin, 1) if alpha else lin
def slight(name, loc, tgt, size, energy, color):
    l = bpy.data.lights.new(name, 'AREA'); l.size = size; l.energy = energy; l.color = color
    o = bpy.data.objects.new(name, l); C.objects.link(o); o.location = SC_ + Vector(loc)
    o.rotation_euler = (SC_ + Vector(tgt) - o.location).to_track_quat('-Z', 'Y').to_euler(); return o
ST_KEY = slight('st_key', (-1.4, -3.0, 3.2), (0, 0, 1.4), 2.0, 420, (1, .94, .86))
ST_FILL = slight('st_fill', (2.0, -1.8, 1.8), (0, 0, 1.4), 1.5, 120, (1, 1, 1))
ST_RIM = slight('st_rim', (.8, 1.4, 3.0), (0, 0, 1.5), 1.0, 220, (1, 1, 1))
ST_WASH = slight('st_wash', (0, -1.0, 5.0), (0, 3.6, 2.5), 5.0, 900, (1, 1, 1))
ST_LIGHTS = [ST_KEY, ST_FILL, ST_RIM, ST_WASH]
GROUPS = {}
def grp(name, obs):
    GROUPS.setdefault(name, []).extend(obs); return obs
# dust: a puff in front of his face
random.seed(3); DUSTM = mat('dustm', '#7d705f', 1.0); DUSTM.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .55
DUST = []
for i in range(34):
    r = random.uniform(.012, .04); off = Vector((random.gauss(-.12, .12), random.gauss(-.05, .06), random.gauss(0, .07)))
    o = ell(f'dust{i}', r, (0, 0, 0), DUSTM, parent=STG, seg=12); o['off'] = off; o['ph'] = random.uniform(0, 6.3); DUST.append(o)
grp('DUST', DUST)
# pepper: a giant shaker tipping over his head, specks falling
PSH = empty('pshaker', (.38, -.42, 2.25), parent=STG)
grp('PEPPER', [cyl('ps_body', .085, .24, (0, 0, 0), mat('psglass', '#f3f1ec', .25, coat=.5), parent=PSH, bev=.01),
               cyl('ps_cap', .088, .07, (0, 0, .15), mat('pscap', '#3b3f46', .35, metal=.6), parent=PSH, bev=.01),
               cyl('ps_fill', .07, .16, (0, 0, -.02), mat('psfill', '#2a2522', .9), parent=PSH)])
SPECK = mat('speck', '#1b1714', .9); SPECKS = []
for i in range(40):
    o = ell(f'speck{i}', random.uniform(.005, .011), (0, 0, 0), SPECK, parent=STG, seg=8); o['ph'] = random.uniform(0, 1); o['dx'] = random.gauss(0, .07); o['dy'] = random.gauss(0, .05); SPECKS.append(o)
grp('PEPPER', SPECKS)
# sun: a big disc on the backdrop + a soft beam on his face
grp('SUN', [cyl('sun', .75, .02, (-1.3, 3.6, 4.3), emis('sunm', '#fff1b8', 9.0), parent=STG, rot=(90, 0, 0), seg=64)])
BEAMM = bpy.data.materials.new('beam'); BEAMM.use_nodes = True; bnt = BEAMM.node_tree
for n in list(bnt.nodes): bnt.nodes.remove(n)
bo = bnt.nodes.new('ShaderNodeOutputMaterial'); bmx = bnt.nodes.new('ShaderNodeMixShader'); btr = bnt.nodes.new('ShaderNodeBsdfTransparent'); bem = bnt.nodes.new('ShaderNodeEmission')
bem.inputs['Color'].default_value = (1, .92, .62, 1); bem.inputs['Strength'].default_value = 2.0; bmx.inputs[0].default_value = .16
bnt.links.new(btr.outputs[0], bmx.inputs[1]); bnt.links.new(bem.outputs[0], bmx.inputs[2]); bnt.links.new(bmx.outputs[0], bo.inputs[0])
bmb = bmesh.new(); bmesh.ops.create_cone(bmb, cap_ends=False, segments=32, radius1=.3, radius2=.75, depth=1.0)
BEAM = new_obj('beam', bmb, BEAMM, STG)
A_, B_ = Vector((-1.3, 3.5, 4.3)), Vector((0, -.1, 1.75)); BEAM.location = (A_ + B_) / 2; BEAM.scale = (1, 1, (B_ - A_).length)
BEAM.rotation_euler = (B_ - A_).to_track_quat('-Z', 'Y').to_euler()
grp('SUN', [BEAM])
SUNL = slight('st_sun', (-1.0, 1.6, 3.4), (0, 0, 1.75), .6, 0, (1, .86, .55)); grp('SUN', [SUNL])
# Monday: a set flat with a door, coat hooks and a calendar
WALLM = mat('flatm', '#b9c7d8', .9); DOORM = mat('doorm', '#6b4a33', .55); KNOB = mat('knobm', '#d9b25a', .3, metal=1.0)
CALM, _ = img_mat('calm', CAL_PNG, .9)
mon = [rbox('flat', (5.2, .1, 3.4), (0, 1.35, 1.7), WALLM, bev=.01, parent=STG),
       rbox('door', (.95, .08, 2.1), (.95, 1.28, 1.05), DOORM, bev=.02, parent=STG),
       ell('knob', .04, (.58, 1.2, 1.0), KNOB, parent=STG, seg=16),
       rbox('hookbar', (.7, .05, .1), (-.75, 1.27, 1.6), mat('hookbar', '#8a6a4a', .6), bev=.01, parent=STG)]
for i, dx in enumerate((-.25, 0, .25)): mon.append(capsule(f'hook{i}', (-.75 + dx, 1.24, 1.6), (-.75 + dx, 1.13, 1.65), .012, KNOB, STG))
calq = quad('calendar', .55, .7, CALM, parent=STG); calq.location = (-.72, 1.285, 2.3); calq.rotation_euler = (0, 0, 0)
mon.append(calq); grp('MON', mon)
STAGE_OBJS = [CYC] + ST_LIGHTS + [o for v in GROUPS.values() for o in v]
LOOK = {'DUST': ('#a9a2b8', .25, (.8, .78, 1.0)), 'PEPPER': ('#f2c14e', .2, (1, .8, .45)), 'SUN': ('#8cc8f5', .2, (1, .95, .8)), 'MON': ('#4f6fa8', .12, (.6, .75, 1.0))}
def stage_pose(t, st, t0):
    for o in STAGE_OBJS: o.hide_render = st is None
    if st is None: return
    for g_, obs in GROUPS.items():
        for o in obs: o.hide_render = g_ != st
    col, em, rim = LOOK[st]; flash = math.exp(-max(0, t - STAGE[st][0]) / .07)
    setlin(CB.inputs['Base Color'], col); setlin(CB.inputs['Emission Color'], col); CB.inputs['Emission Strength'].default_value = em + 3.0 * flash
    ST_RIM.data.color = rim; ST_WASH.data.color = rim
    ST_WASH.data.energy = {'SUN': 600, 'MON': 500}.get(st, 900)
    SUNL.data.energy = 300 if st == 'SUN' else 0
    if st == 'DUST':
        k = clamp((t - (STAGE['DUST'][0] - .1)) / .6)
        for o in DUST:
            off = o['off']; c = Vector((0, -.42, 1.62)) + Vector(off) * (.5 + .6 * k) + Vector((.03 * math.sin(t * 2 + o['ph']), 0, .03 * math.cos(t * 1.7 + o['ph'])))
            o.location = c; o.scale = (.7 + .5 * k,) * 3
    if st == 'PEPPER':
        PSH.rotation_euler = (math.radians(-10), math.radians(150 + 14 * math.sin(t * 22)), 0)
        cap = PSH.location + Vector((-.13, 0, -.07))
        for o in SPECKS:
            u = ((t * 1.6 + o['ph']) % 1.0)
            o.location = cap + Vector((o['dx'] * u * 3 - .15 * u, o['dy'] * u * 3 - .08 * u, -.75 * u * u - .1 * u))
# ---------- client on the stage (standing) ----------
CL0 = (CL.parent, CL.location.copy(), Vector(CL.rotation_euler))
def place_client(st, t):
    hips = [CHR['C'][f'hip{s}'] for s in (-1, 1)]; knees = [CHR['C'][f'knee{s}'] for s in (-1, 1)]
    if st is None:
        CL.parent, CL.location, CL.rotation_euler = CL0[0], CL0[1], CL0[2]
        for o in hips + knees: o.rotation_euler = (0, 0, 0)
        return
    CL.parent = STG; CL.location = (0, 0, .35); CL.rotation_euler = (0, 0, 0)
    for o in hips: o.rotation_euler = (math.pi / 2, 0, 0)
    for o in knees: o.rotation_euler = (-math.pi / 2, 0, 0)
    if st in SNZ:                                          # whole-body sneeze jolt
        pre, hit = snz_phase(t); CL.rotation_euler = (-.05 * pre + .12 * hit, 0, 0)
    if st == 'MON': CL.location = (.15 * math.sin(t * 3.1), 0, .35)
# ---------- cameras ----------
HC0 = CHR['C']['head'].matrix_world.translation.copy(); HT0 = CHR['T']['head'].matrix_world.translation.copy()
FWD = {k: (CHR[k]['root'].matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized() for k in 'TC'}
SH = SC_ + Vector((0, -.01, 1.77))                         # client head on the stage
def rotz(v, a): return Matrix.Rotation(a, 3, 'Z') @ v
def shot(name):
    """-> pos, target, lens, push"""
    if name == 'WIDE': return Vector((0, -5.4, 1.75)), Vector((0, 2.0, 1.72)), 30, .45
    if name == 'BOARD': return Vector((0, -2.5, BZ)), Vector((0, WALL_Y, BZ)), 30, .35
    if name == 'TWO': return Vector((0, -3.6, 1.5)), Vector((0, 1.2, 1.25)), 30, .3
    if name == 'TWO2': return Vector((-1.7, -3.1, 1.35)), Vector((.2, 1.1, 1.2)), 32, .3
    if name == 'OTS':
        hc, ht = HC0 + Vector((0, 0, .21)), HT0 + Vector((0, 0, .21)); d = (ht - hc).normalized(); side = d.cross(Vector((0, 0, 1))).normalized()
        return hc - d * .75 + side * .42 + Vector((0, 0, .02)), ht + Vector((0, 0, -.12)), 42, .2
    if name in ('CUC', 'CUT', 'CUC_T', 'CUT_T', 'PIANO', 'SIGH', 'CUC_SIDE'):
        c = name.startswith('CUC') or name == 'PIANO'; h, kk, sx = (HC0, 'C', .35) if c else (HT0, 'T', -.35)
        dist, lens, push = {'CUC': (2.3, 42, .25), 'CUT': (2.3, 42, .25), 'CUC_T': (1.85, 50, .3), 'CUT_T': (1.85, 50, .3),
                            'PIANO': (2.0, 50, 1.0), 'SIGH': (1.7, 52, .35), 'CUC_SIDE': (2.0, 48, .25)}[name]
        fw = FWD[kk] if name != 'CUC_SIDE' else rotz(FWD['C'], math.radians(-30))
        if name in ('CUC', 'CUT'): return h + fw * dist + Vector((sx, 0, .02)), h + Vector((0, 0, -.1)), lens, push
        hc = h + Vector((0, 0, .21))
        return hc + fw * dist + Vector((sx * dist / 4.6 if name != 'CUC_SIDE' else 0, 0, 0)), hc + Vector((0, 0, -.07)), lens, push
    if name == 'KEYS': return M_CL @ Vector((.05, -1.9, .95)), M_CL @ Vector((.12, -.45, .62)), 38, .25
    if name == 'S_DUST': return SH + Vector((-.55, -2.2, -.1)), SH + Vector((0, 0, -.08)), 45, .35
    if name == 'S_PEPPER': return SH + Vector((.75, -1.9, -.25)), SH + Vector((.08, 0, .05)), 42, .35
    if name == 'S_SUN': return SH + Vector((.25, -1.7, -.75)), SH + Vector((-.1, 0, .05)), 38, .3
    if name == 'S_MON1': return SC_ + Vector((-.3, -3.4, 1.45)), SC_ + Vector((0, .5, 1.2)), 30, .4
    if name == 'S_MON2': return SC_ + Vector((-.25, -2.1, 1.85)), SC_ + Vector((-.45, .6, 1.95)), 32, .25
    if name == 'S_MON3': return SH + Vector((.4, -1.7, -.3)), SH + Vector((.22, -.35, -.17)), 44, .35
    raise KeyError(name)
CUTS = [(0, 'HOOK'), (1.7, 'TWO'), (4.45, 'CUC'), (7.1, 'CUC_T'), (11.55, 'CUT'), (13.95, 'CUC_T'), (15.9, 'CUC_SIDE'), (18.5, 'PHONE'),
        (21.4, 'WIDE'), (23.65, 'CUT'), (26.6, 'PHONE'), (29.0, 'CUC_T'), (29.85, 'BOARD'), (35.3, 'CUT'), (37.7, 'TWO'),
        (39.45, 'S_DUST'), (41.3, 'S_PEPPER'), (42.55, 'S_SUN'), (44.8, 'TWO2'), (47.7, 'KEYS'), (50.2, 'CUC_SIDE'), (52.0, 'CUT'),
        (55.1, 'BOARD'), (60.4, 'CUT'), (62.3, 'BOARD'), (65.5, 'TWO'), (66.6, 'BOARD'), (69.7, 'CUC'), (71.85, 'CUT'), (73.3, 'CUT_T'),
        (74.95, 'S_MON1'), (76.9, 'S_MON2'), (78.6, 'S_MON3'), (80.4, 'CUT'), (83.3, 'BOARD'), (87.0, 'CUT'), (90.2, 'BOARD'), (93.6, 'TWO'),
        (95.0, 'BOARD'), (99.6, 'CUC_T'), (101.6, 'CUT'), (105.5, 'CUC'), (108.5, 'CUT_T'), (113.8, 'BOARD'), (118.2, 'CUC'), (120.4, 'CUT'),
        (124.5, 'TWO'), (128.7, 'CUT_T'), (132.8, 'OTS'), (136.65, 'CUC'), (139.9, 'CUT'), (141.15, 'CUC'), (143.7, 'PIANO'), (145.3, 'SIGH')]
def shot_at(t):
    i = 0
    while i < len(CUTS) - 1 and t >= CUTS[i + 1][0]: i += 1
    t0, name = CUTS[i]; t1 = CUTS[i + 1][0] if i < len(CUTS) - 1 else TOTAL
    return name, t0, t1
def set_cam(t):
    name, t0, t1 = shot_at(t); k = eio((t - t0) / max(.1, t1 - t0))
    if name in ('PHONE', 'HOOK'):
        bpy.context.view_layer.update()
        M = SCR.matrix_world; c = M.translation.copy(); R = M.to_3x3().normalized()
        n = (R @ Vector((0, -1, 0))).normalized(); up = (R @ Vector((0, 0, 1))).normalized()
        if name in ('PHONE', 'HOOK'):
            p = c + n * ((.36 - .06 * k) if name == 'PHONE' else (.46 - .06 * k)) + (up * .04 if name == 'HOOK' else Vector()); lens = 50 if name == 'PHONE' else 40
            z = n; x = up.cross(z).normalized(); y = z.cross(x)
            cam.matrix_world = Matrix.Translation(p) @ Matrix((x, y, z)).transposed().to_4x4(); cam_d.lens = lens; return name
        h = CHR['C']['head'].matrix_world.translation
        tgt = c.lerp(h + Vector((0, 0, .2)), .3); p = tgt + FWD['C'] * (.7 - .12 * k) + Vector((0, 0, -.1)); look(cam, p, tgt); cam_d.lens = 32; return name
    p, tg, lens, push = shot(name)
    if name == 'S_MON2': tg = tg.lerp(SH + Vector((0, 0, -.05)), eio((t - t0) / max(.1, t1 - t0) * 1.4 - .3))     # pan from the calendar to the client
    d = (tg - p).normalized()
    look(cam, p + d * push * k, tg); cam_d.lens = lens
    return name
# ---------- per-frame pose ----------
BIMG = [im for im in bpy.data.images if im.filepath and os.path.basename(im.filepath) == os.path.basename(os.environ['BOARD_PNG'])][0]
def props(t, st):
    for o in BAG + [CHIP, OLDSCR]: o.hide_render = True
    ph = t < T_PHONE_OFF and st is None
    for o in PHONE: o.hide_render = not ph
    kh = (T_KEYS0 <= t < T_DROP and st is None) or st == 'MON'
    for o in KEYS_H: o.hide_render = not kh
    kf = keys_floor(t) if st is None else None
    for o in KEYS_F:
        o.hide_render = kf is None
        if kf: p, k = kf; o.location = KF0[o] + p; o.rotation_euler = (KFR[o][0] + 1.4 * k, KFR[o][1], KFR[o][2] + .8 * k)
def pose(t):
    name = shot_at(t)[0]; st = stage_at(t); t0 = shot_at(t)[1]
    props(t, st); stage_pose(t, st, t0); place_client(st, t)
    for k in 'TC':
        r = CHR[k]['root']; r.scale = (1, 1, 1 + .007 * math.sin(t * 2 * math.pi / 4.2 + (k == 'T')) + (.035 * jump(t, .12) if k == 'C' else 0))
        yaw, pitch, tilt = [smooth(lambda x, j=j: head_target(k, x)[j], t, .12 if (k == 'C' and st) else .24) for j in range(3)]
        CHR[k]['head'].rotation_euler = (pitch, tilt, yaw)
        A = [arm_angles(k, t - .08 * j) for j in range(3)] if not (k == 'C' and st) else [arm_angles(k, t)] * 3
        lift = .02 * jump(t, .2) if k == 'C' else 0.0
        if k == 'T': lift += .03 * math.sin(clamp((t - SIGH0) / .5) * math.pi / 2) * (1 - eio((t - (SIGH0 + .5)) / .5)) - .012 * win(t, SIGH0 + .7, s_('D23') + .4, .3, .5)
        if k == 'C' and st in SNZ: pre, hit = snz_phase(t); lift += .04 * pre - .02 * hit
        for s in (-1, 1):
            sx, sz, ex = [sum(a[s][j] for a in A) / 3 for j in range(3)]
            CHR[k][f'sh{s}'].rotation_euler = (sx, 0, sz * s); CHR[k][f'el{s}'].rotation_euler = (ex, 0, 0)
            CHR[k][f'sh{s}'].location = SH0[k][s] + Vector((0, 0, lift))
        a = talk(k, t) if speaking(k, t) else 0.0
        if k == 'C' and st in SNZ: pre, hit = snz_phase(t); a = .75 * pre * (1 - hit)
        if k == 'C' and st == 'MON': a = 0.0
        op = a > .12
        for o, z0 in zip(MO[k], MZ[k]): o.hide_render = not op; o.scale[2] = z0 * (.55 + .7 * a)
        MC[k].hide_render = op
        sad = win(t, SIGH0, e_('D23') + .6, .3, .4) if k == 'T' else max(during(t, 'D00', 0, 1.0) * .7, during(t, 'D02', 0, 1.0) * .75, during(t, 'D04', 0, 1.0) * .45, during(t, 'D12', 0, 1.0) * .5)
        MC[k].scale[2] = MCZ[k] * (1 - 1.3 * sad)
        lid, braise, bang = face(k, t); bl = blink(k, t)
        for e, z0 in zip(EYES[k], EZ[k]): e.scale[2] = z0 * max(.08, min(1.25, lid) * (1 - bl))
        for g in GLINT[k]: g.hide_render = bl > .5 or lid < .4
        for j, b in enumerate(BROWS[k]):
            sgn = -1 if j == 0 else 1
            b.location[2] = BZ0[k][j] + .012 * braise; b.rotation_euler[1] = BR0[k][j] + sgn * .2 * bang
    cam_d.dof.use_dof = False
    return set_cam(t)
SH0 = {k: {s: CHR[k][f'sh{s}'].location.copy() for s in (-1, 1)} for k in 'TC'}
def phone_state(t):
    if 18.3 <= t < 21.4: return 'TABS', 0.0
    if 26.5 <= t < 29.2: return 'TALK', lip('D06', t)
    return 'SIGNS', 0.0
FR = [int(x) for x in os.environ['FRAMES'].split(',')] if os.environ.get('FRAMES') else range(int(os.environ.get('START', '0')), int(os.environ.get('END', str(N))))
BTEX = [n for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image == BIMG]
BDIR = os.path.join(OUTDIR, 'bframes'); os.makedirs(BDIR, exist_ok=True)
MANAGED = set(o for k in MO for o in MO[k]) | set(MC.values()) | set(o for k in GLINT for o in GLINT[k]) | set(PROPS_T + BAG + PHONE + [CHIP, OLDSCR] + KEYS_H)
CHAR_OBJS = [o for k in CHR for o in [CHR[k]['root']] + list(CHR[k]['root'].children_recursive)]
BASE_HIDE = {o: o.hide_render for o in CHAR_OBJS}
TH_OBJS = set([CHR['T']['root']] + list(CHR['T']['root'].children_recursive))
last_board = None; cur_img = BIMG; last_ph = None; cur_ph = PHIMG.image
for f in FR:
    t = f / FPS; tt = time.time()
    bp = os.path.join(BDIR, f'b_{f:05d}.png'); board.draw(t, LN, bp); sig = open(bp, 'rb').read()
    if sig != last_board:
        old = cur_img; cur_img = bpy.data.images.load(bp, check_existing=False)
        for n in BTEX: n.image = cur_img
        if old is not BIMG and old.users == 0: bpy.data.images.remove(old)
        last_board = sig
    pg, mo = phone_state(t); key = (pg, round(mo, 2), round(t, 2) if pg == 'TALK' else 0)
    if key != last_ph and t < T_PHONE_OFF:
        pp = os.path.join(BDIR, f'p_{f:05d}.png'); phonepg.phone_page(t, pg, mo).save(pp)
        old = cur_ph; cur_ph = bpy.data.images.load(pp, check_existing=False); PHIMG.image = cur_ph
        if old is not None and old.users == 0: bpy.data.images.remove(old)
        last_ph = key
    name = pose(t); hide = name == 'BOARD'; on_stage = stage_at(t) is not None
    for o in CHAR_OBJS:
        if o in MANAGED:
            if hide or (on_stage and o in TH_OBJS): o.hide_render = True
        else: o.hide_render = True if (hide or (on_stage and o in TH_OBJS)) else BASE_HIDE[o]
    bpy.context.view_layer.update()
    if not os.environ.get('DRY'): S.render.filepath = f'{OUTDIR}/f_{f:05d}.png'; bpy.ops.render.render(write_still=True)
    print(f'FRAME {f} {name} {time.time() - tt:.2f}s', flush=True)
print('ANIM_DONE', flush=True)
