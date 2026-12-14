"""Short: animate + render frames (portrait). env: SCALE, SAMPLES, FPS, START, END, FRAMES, OUTDIR, ENGINE, GPU_INDEX, DRY"""
import os, sys, json, math, random, time
HERE = os.path.dirname(os.path.abspath(__file__))
SCALE = os.environ.get('SCALE', '.5'); SAMPLES = os.environ.get('SAMPLES', '8')
os.environ['NORENDER'] = '1'; os.environ.pop('LANDSCAPE', None)
os.environ.setdefault('BOARD_PNG', os.path.join(HERE, 'board.png'))
for k, v in {'TOP_T': '#c98a9a', 'TOPD_T': '#a86d7d', 'PANTS_T': '#3e4047', 'TOP_C': '#d4a23a', 'TOPD_C': '#b0851f', 'PANTS_C': '#232428', 'TOP_F': '#3d8fd9', 'TOPD_F': '#2f6fb0', 'PANTS_F': '#6b5a4a'}.items(): os.environ.setdefault(k, v)
sys.path.insert(0, HERE)
import board_cr as board, props_cr as propspg
fp = os.path.join(HERE, 'PatrickHand-Regular.ttf')
if os.path.exists(fp): board.FONT = fp
TLJ = json.load(open(os.path.join(HERE, 'tl_cr.json'))); LIPS = json.load(open(os.path.join(HERE, 'lips_cr.json')))
LINES = TLJ['lines']; LN = {l['id']: l for l in LINES}; TOTAL = TLJ['total']; EV = TLJ['events']; SIGH0, SIGH1 = EV['sigh']
board.draw(0.0, LN, os.environ['BOARD_PNG'])
TD = os.path.join(os.environ.get('OUTDIR', '/tmp'), f'tex_{os.getpid()}'); os.makedirs(TD, exist_ok=True)
TEX = {k: os.path.join(TD, k + '.png') for k in ('reel', 'sign', 'dep', 'f_typing', 'f_charge', 'f_msg', 'f_notif', 'chat', 'window', 'gate', 'ha')}
END_MODE = bool(os.environ.get('END_MODE'))
if END_MODE: propspg.SYMS = ['FOLLOW', 'LIKE', 'COMMENT', 'NOTHING', 'REPLY!', 'SEEN']
TEX['sign2'] = os.path.join(TD, 'sign2.png'); propspg.sign(TEX['sign2'], 'JACKPOT!')
propspg.reel_strip(TEX['reel']); propspg.sign(TEX['sign']); propspg.departures(TEX['dep'])
for k in ('typing', 'charge', 'msg', 'notif'): propspg.friend_screen(TEX['f_' + k], k)
propspg.window(TEX['window']); propspg.gate(TEX['gate']); propspg.ha(TEX['ha'])
propspg.chat(0, 0).save(TEX['chat'])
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
NODAMP = {'anxious': .7, 'deflated': .5, 'deadpan': .3, 'flat': .45, 'matter': .6, 'dry': .5, 'disappointed': .35, 'quietly': .5, 'thinking': .5}
def nods(k, t):
    l = cur_line(k, t)
    if not l: return 0.0
    amp = .055 * NODAMP.get(l['tag'], 1.0)
    return sum(amp * math.exp(-((t - (p + .05)) / .11) ** 2) for p in PEAKS[l['id']])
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
# ---------- key times ----------
STAGE = {'FROWN': (10.05, 11.6), 'LAUGH': (11.6, 13.35), 'AIR': (13.35, 15.4), 'SLOT': (41.55, 52.0),
         'DRIVE': (61.85, 62.55), 'CHARGE': (62.55, 63.25), 'SHOWER': (63.25, 63.95), 'TYPE': (63.95, 64.6)}
if os.environ.get('STAGE_OVR'): STAGE = {k: tuple(v) for k, v in json.loads(os.environ['STAGE_OVR']).items()}
def stage_at(t):
    for k, (a, b) in STAGE.items():
        if a <= t < b: return k
    return None
TAPS = [.25, 1.05, 1.85, 2.65, 3.45, 4.25, 6.4, 7.3, 21.5, 23.0, 29.5, 30.6, 58.0, 71.6, 72.3, 73.0, 73.7, 74.4]
PULLS = [(tp, [propspg.SYMS[i] for i in ix]) for tp, ix in ((42.75, (1, 0, 0)), (45.35, (4, 4, 4)), (49.85, (0, 2, 0)), (50.6, (0, 0, 1)), (51.3, (2, 0, 0)))]
JACK = 46.55
if END_MODE: PULLS = [(200.3, ['FOLLOW', 'LIKE', 'COMMENT'])]; JACK = 201.45
GROW0, GROW1 = 39.6, 41.55
# ---------- arms ----------
G = {'C': {'hands_lap': {-1: (-.05, -.38, .74), 1: (.07, -.38, .74)}, 'phone_hold': {-1: (-.1, -.44, .93)}, 'phone_up': {-1: (-.05, -.5, 1.08)},
           'tap': {1: (-.04, -.5, .99)}, 'tap_up': {1: (.0, -.54, 1.13)}, 'wave': {-1: (-.12, -.55, 1.12)}, 'chin': {1: (.03, -.3, 1.22)},
           'down': {-1: (-.26, -.12, .6), 1: (.26, -.12, .6)}, 'lever': {-1: None, 1: None}},
     'T': {'explain': {-1: (-.2, -.5, .86)}, 'explain2': {1: (.2, -.48, .86)}, 'toC': {-1: (-.34, -.5, .95)}, 'open': {-1: (-.3, -.45, .9), 1: (.3, -.45, .9)}}}
def tap_w(t): return max([math.exp(-((t - x) / .12) ** 2) for x in TAPS] + [0.0])
def gestures(k, t):
    w = {}
    def add(n, v):
        if v > w.get(n, 0): w[n] = v
    st = stage_at(t)
    if k == 'C':
        if st == 'SLOT':
            add('lever', 1.0); add('down', 1.0); return w
        up = win(t, -1, 4.8, .1, .4)
        add('phone_up', up); add('phone_hold', 1 - up - .99 * during(t, 'R08', 0, 1.2))
        add('wave', during(t, 'R05', 0, 1.0)); add('hands_lap', during(t, 'R08', 0, 1.2)); add('chin', during(t, 'R11', 0, 1.0) * .9)
        tw = tap_w(t); add('tap_up' if up > .5 else 'tap', tw)
    else:
        for i in ('R03', 'R04', 'R06', 'R10', 'R12'): add('explain', during(t, i, .05, .92) * .9)
        add('explain2', max(during(t, 'R03', .3, .9), during(t, 'R06', .4, .9)) * .8)
        add('toC', max(during(t, 'R09', 0, 1.0), during(t, 'R01', .2, 1.0)))
        add('open', during(t, 'R12', .3, 1.0) * .7)
    return w
def lever_world(t):
    """lever ball position (world) at time t"""
    a = lever_angle(t); return LEV_P + Vector((0, -math.sin(a) * .38, math.cos(a) * .38))
def lever_angle(t): return 1.05 * max([win(t, tp - .05, tp + .12, .12, .35) for tp, _ in PULLS] + [0.0])
def arm_angles(k, t):
    w = gestures(k, t); out = {-1: [0.0, 0.0, 0.0], 1: [0.0, 0.0, 0.0]}
    for s in (-1, 1):
        tot = 0.0; acc = [0.0, 0.0, 0.0]
        for name, wt in w.items():
            tg = G[k][name].get(s)
            if name == 'lever': tg = tuple(SAM_INV @ lever_world(t)) if s == LEVER_S else None
            if name == 'down' and s == LEVER_S: continue
            if tg is None or wt <= 1e-3: continue
            tg = list(tg)
            if name in ('explain', 'explain2'): tg[2] += .04 * math.sin(t * 3.1 + s) + .5 * nods(k, t); tg[0] += .03 * math.sin(t * 2.3)
            if name in ('tap', 'tap_up'): tg[1] -= .02
            if name == 'wave': tg[2] += .04 * math.sin(t * 14)
            a = ik(k, s, tuple(round(x, 2) for x in tg))
            for j in range(3): acc[j] += a[j] * wt
            tot += wt
        if tot > 1: acc = [x / tot for x in acc]
        out[s] = acc
    return out
# ---------- head ----------
POSE = {'warm': (0, .05), 'gentle': (.02, .07), 'friendly': (0, .04), 'disappointed': (.1, -.03), 'matter': (-.02, 0), 'playful': (0, .08),
        'anxious': (.06, .03), 'curious': (.03, .07), 'hopeful': (.05, .07), 'quietly': (.1, .02), 'dry': (0, -.04), 'thinking': (.06, .06)}
def head_target(k, t):
    st = stage_at(t)
    if k == 'C' and st == 'SLOT':
        jk = win(t, JACK - .1, JACK + 1.0, .08, .4); pull = max([win(t, tp - .3, tp + .3, .1, .3) for tp, _ in PULLS] + [0.0])
        return .05 * math.sin(t * 1.3), .14 - .2 * jk + .04 * pull, .05 * math.sin(t * 9) * jk
    yaw = .30 if k == 'C' else -.32; pitch = 0.0; tilt = 0.0
    l = cur_line(k, t)
    if l:
        w = win(t, l['s'], l['s'] + l['d'], .25, .45); p, tl = POSE.get(l['tag'], (0, 0)); pitch += p * w; tilt += tl * w
        if l['q']: qw = win(t, l['s'] + l['d'] * .45, l['s'] + l['d'] + .3, .3, .4); tilt += .13 * qw * (1 if k == 'C' else -1); pitch -= .04 * qw
    pitch += nods(k, t)
    if k == 'C':
        ph = max(win(t, -1, 4.8, .1, .4), win(t, 71.2, 75.6, .3, .3), win(t, 20.6, 24.8, .4, .4) * .6, win(t, 29.0, 31.6, .3, .3) * .6)
        yaw += (-.05 - yaw) * ph; pitch += .28 * ph                                   # eyes on the phone
        bl = win(t, 8.2, 10.1, .2, .2); yaw += (.05 - yaw) * bl * .8                    # blank stare
        gr = win(t, GROW0, GROW1, .3, .1); yaw += (-.05 - yaw) * gr; pitch += .2 * gr
        tilt += .04 * math.sin(t * .7 + 2)
    else:
        sg = win(t, SIGH0 + .1, s_('R14') - .1, .35, .35); pitch += .26 * sg
        yaw += .11 * math.sin((t - (SIGH0 + .1)) * 2 * math.pi / .55) * win(t, SIGH0 + .1, SIGH0 + .65, .15, .2)
        pitch += .06 * during(t, 'R14', 0, 1.2); tilt += .05 * math.sin(t * .6)
    return yaw, pitch, tilt
def smooth(f, t, w=.24, n=5): return sum(f(t - w * j / (n - 1)) for j in range(n)) / n
# ---------- faces ----------
EYES, GLINT, BROWS, EZ, BZ0, BR0, MO, MC, MZ, MCZ = {}, {}, {}, {}, {}, {}, {}, {}, {}, {}
def setup_face(k):
    EYES[k] = [bpy.data.objects[f'{k}_eye{s}'] for s in (-1, 1)]
    GLINT[k] = [bpy.data.objects[f'{k}_glint{s}'] for s in (-1, 1)] + [bpy.data.objects[f'{k}_glint2{s}'] for s in (-1, 1)]
    BROWS[k] = [bpy.data.objects[f'{k}_brow{s}'] for s in (-1, 1)]; EZ[k] = [e.scale[2] for e in EYES[k]]
    BZ0[k] = [b.location[2] for b in BROWS[k]]; BR0[k] = [b.rotation_euler[1] for b in BROWS[k]]
    MO[k] = [bpy.data.objects[n] for n in ([f'{k}_mouth', f'{k}_teeth'] + (['T_lipline'] if k == 'T' else []))]
    MC[k] = bpy.data.objects[f'{k}_mclosed']; MZ[k] = [o.scale[2] for o in MO[k]]; MCZ[k] = MC[k].scale[2]
setup_face('T'); setup_face('C'); KS = 'TCF'
random.seed(7); BLINKS = {k: list(PAUSES.get(k, [])) for k in KS}
for k in KS:
    x = random.uniform(.5, 2)
    while x < TOTAL: BLINKS[k].append(x); x += random.uniform(2.4, 5.0)
BLINKS['T'] += [SIGH0 + .2]
BLINKS['C'] = [b for b in BLINKS['C'] if not (8.2 < b < 10.1) and not (-1 < b < 1.7) and not (47.5 < b < 49.8)] + [9.9]   # stare: no blinks
def blink(k, t):
    for b in BLINKS[k]:
        if b <= t <= b + .16: return 1 - abs((t - b) / .08 - 1)
    return 0.0
FACE = {'warm': (.95, .2, .2), 'friendly': (1.0, .35, .1), 'gentle': (.92, .2, .4), 'playful': (1.0, .55, 0), 'matter': (.82, .1, 0), 'disappointed': (.48, -.4, .85),
        'thinking': (.82, .25, .35), 'hopeful': (1.1, .8, .3), 'anxious': (1.08, .55, .8), 'curious': (1.0, .45, .1), 'quietly': (.7, -.1, .7), 'dry': (.66, -.15, 0)}
def face(k, t):
    if k == 'F': return friend_face(t)
    acc = [0, 0, 0]; tot = 0
    for l in LINES:
        if l['spk'] != k: continue
        w = win(t, l['s'], l['s'] + l['d'], .25, .45)
        if w > 0:
            f = list(FACE[l['tag']])
            if l['q']: f[1] += .4 * win(t, l['s'] + l['d'] * .45, l['s'] + l['d'] + .3)
            for j in range(3): acc[j] += f[j] * w
            tot += w
    base = (.92, 0, 0) if k == 'T' else (.98, .25, .45)           # Sam's resting face is a little worried
    if k == 'T':
        sg = win(t, SIGH0, s_('R14'), .2, .2)
        if sg > 0: acc = [acc[0] * (1 - sg) + .35 * sg, acc[1] * (1 - sg) - .3 * sg, acc[2] * (1 - sg) + .7 * sg]; tot = max(tot, sg)
    if tot < 1: acc = [acc[j] + base[j] * (1 - tot) for j in range(3)]
    else: acc = [a / tot for a in acc]
    if k == 'C':
        bl = win(t, 8.2, 10.05, .15, .2); acc = [acc[0] * (1 - bl) + .9 * bl, acc[1] * (1 - bl) + .05 * bl, acc[2] * (1 - bl)]
        st = stage_at(t)
        if st == 'SLOT':
            jk = win(t, JACK - .1, JACK + 1.1, .06, .4)
            return [1.12 + .15 * jk, .5 + .6 * jk, .2 - .2 * jk]
        dl = during(t, 'R08', 0, 1.3); acc = [acc[0] * (1 - dl) + .62 * dl, acc[1] * (1 - dl) - .1 * dl, acc[2] * (1 - dl) + .9 * dl]
    return acc
def friend_face(t):
    st = stage_at(t)
    if st == 'FROWN': k = stage_k(t); return [.95 - .4 * eio((k - .4) / .3), 0, 0]
    if st == 'LAUGH': return [.3, .55, .2]
    if st == 'AIR': return [1.05, .6, .1]
    if st == 'SHOWER': return [.08, .5, .2]
    if st == 'TYPE': return [.8, .2, .5]
    return [.95, .2, .1]
# ---------- room props: Sam's phone (live screen) ----------
def img_mat(name, path, strength, mapping=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    o = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission'); im = nt.nodes.new('ShaderNodeTexImage')
    im.image = bpy.data.images.load(path, check_existing=False); im.interpolation = 'Cubic'; im.extension = 'REPEAT' if mapping else 'EXTEND'
    mp = None
    if mapping:
        tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); nt.links.new(tc.outputs['UV'], mp.inputs['Vector']); nt.links.new(mp.outputs[0], im.inputs['Vector'])
    nt.links.new(im.outputs['Color'], e.inputs['Color']); e.inputs['Strength'].default_value = strength; nt.links.new(e.outputs[0], o.inputs[0])
    return m, im, e, mp
def quad(name, w, h, m, parent=None, flat=False):
    v = [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)] if flat else [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], [(0, 1, 2, 3)]); uv = me.uv_layers.new()
    for li, (u, vv) in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]): uv.data[li].uv = (u, vv)
    me.materials.append(m); ob = bpy.data.objects.new(name, me); C.objects.link(ob)
    if parent: ob.parent = parent
    return ob
PHONE_B = bpy.data.objects['C_phone']; OLDSCR = bpy.data.objects['C_screen']
PHM, PHIMG, PHE, _ = img_mat('phonescr', TEX['chat'], 1.5)
SCR = quad('C_screen2', .066, .132, PHM, parent=OLDSCR.parent)
SCR.matrix_parent_inverse = OLDSCR.matrix_parent_inverse.copy(); SCR.location = OLDSCR.location + Vector((0, -.0035, 0)); SCR.rotation_euler = OLDSCR.rotation_euler
PHL = bpy.data.lights.new('phonelight', 'POINT'); PHL.energy = 1.4; PHL.color = (.65, .75, 1.0); PHL.shadow_soft_size = .05
PHLO = bpy.data.objects.new('phonelight', PHL); C.objects.link(PHLO); PHLO.parent = SCR; PHLO.location = (0, .1, .06)
SAM_PHONE = [PHONE_B, SCR, PHLO]
FACEGLOW = bpy.data.lights.new('faceglow', 'AREA'); FACEGLOW.size = .12; FACEGLOW.energy = 0; FACEGLOW.color = (.62, .74, 1.0)
FGO = bpy.data.objects.new('faceglow', FACEGLOW); C.objects.link(FGO)
def phone_state(t):
    refresh = max([win(t, x + .02, x + .5, .05, .15) for x in TAPS if x < 32] + [0.0])
    n = int(clamp((t - 71.7) / 2.9) * len(propspg.DRAFT)) if t >= 71.7 else 0
    glow = clamp((t - 40.2) / .9) if t < 41.6 else 0.0
    return round(refresh, 2), propspg.DRAFT[:n], round(glow, 2)
# reflections on Sam's eyes (the phone at the start, the reels later)
HEADC = CHR['C']['head']; bpy.context.view_layer.update()
RFM, RFIMG, RFE, RFMAP = img_mat('eyerefl', TEX['reel'], 2.2, mapping=True)
REFL = []
for e in EYES['C']:
    r = e.dimensions.y / 2; loc = HEADC.matrix_world.inverted() @ (e.matrix_world.translation + Vector((0, -1, 0)) * 0)
    fwd = (HEADC.matrix_world.inverted().to_3x3() @ (CHR['C']['root'].matrix_world.to_3x3() @ Vector((0, -1, 0)))).normalized()
    q = quad(f'refl{len(REFL)}', r * .9, r * 1.1, RFM, parent=HEADC); q.location = loc + fwd * (r * 1.04) + Vector((0, 0, r * .1))
    q.rotation_euler = fwd.to_track_quat('-Y', 'Z').to_euler(); REFL.append(q)
# ---------- the imagination stage (reusable) ----------
X0 = 40.0; SC_ = Vector((X0, 0, 0)); STG = empty('stage', (X0, 0, 0))
def cyc():
    bm = bmesh.new(); prof = [(-8.0, 0.0), (-3.0, 0.0), (0.0, 0.0), (1.2, 0.0)]
    for i in range(1, 13): a = math.pi / 2 * i / 12; prof.append((1.2 + 2.6 * math.sin(a), 2.6 - 2.6 * math.cos(a)))
    prof += [(3.8, 6.0), (3.8, 10.0)]
    xs = [-10 + 2 * i for i in range(11)]; V = [[bm.verts.new((x, y + 1.0, z)) for (y, z) in prof] for x in xs]
    for i in range(len(xs) - 1):
        for j in range(len(prof) - 1): bm.faces.new((V[i][j], V[i + 1][j], V[i + 1][j + 1], V[i][j + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return new_obj('cyc', bm, None, STG)
CYC = cyc(); CYCM = bpy.data.materials.new('cycm'); CYCM.use_nodes = True; CYC.data.materials.append(CYCM)
CB = CYCM.node_tree.nodes['Principled BSDF']; CB.inputs['Roughness'].default_value = .95
def setlin(sock, hexc):
    c = tuple(int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)); sock.default_value = (*[(x / 12.92) if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c], 1)
def slight(name, loc, tgt, size, energy, color):
    l = bpy.data.lights.new(name, 'AREA'); l.size = size; l.energy = energy; l.color = color
    o = bpy.data.objects.new(name, l); C.objects.link(o); o.location = SC_ + Vector(loc)
    o.rotation_euler = (SC_ + Vector(tgt) - o.location).to_track_quat('-Z', 'Y').to_euler(); return o
GL = [slight('g_key', (-1.8, -1.6, 3.4), (0, .7, 1.0), 2.2, 520, (1, .93, .84)), slight('g_fill', (2.2, -1.0, 2.0), (0, .7, 1.0), 1.6, 170, (1, 1, 1)),
      slight('g_rim', (.5, 3.0, 3.0), (0, 1.0, 1.2), 1.4, 380, (1, .72, .45)), slight('g_wash', (0, .0, 5.5), (0, 4.6, 2.5), 6.0, 700, (1, .9, .8))]
SCN = {k: [] for k in ('FROWN', 'LAUGH', 'AIR', 'SLOT', 'DRIVE', 'CHARGE', 'SHOWER', 'TYPE')}
def add(keys, o):
    for k in keys.split(): SCN[k].append(o)
    return o
CYC_COL = {'FROWN': '#55607a', 'LAUGH': '#c9784a', 'AIR': '#3e6f80', 'SLOT': '#2a1f4a', 'DRIVE': '#2e3a58', 'CHARGE': '#6b5b8c', 'SHOWER': '#7fa6b5', 'TYPE': '#8a6b8c'}
# the friend
FRR = empty('friend', (0, .6, .35), parent=STG); character('F', FRR)
for n in ('F_mouth', 'F_teeth'): bpy.data.objects[n].hide_render = True
setlin(bpy.data.materials['skin_F'].node_tree.nodes['Principled BSDF'].inputs['Base Color'], '#8a5a3c')
setlin(bpy.data.materials['skind_F'].node_tree.nodes['Principled BSDF'].inputs['Base Color'], '#764a30')
setlin(bpy.data.materials['hair_F'].node_tree.nodes['Principled BSDF'].inputs['Base Color'], '#0e0907')
F_OBJS = [o for o in bpy.data.objects if o.name.startswith('F_')] + [FRR]; setup_face('F')
SH0F = {s: CHR['F'][f'sh{s}'].location.copy() for s in (-1, 1)}
# a second phone that the friend holds / that sits in the montage
PHB2 = mat('phonem2', '#16181d', .3, coat=.8)
FPH = empty('fphone', (0, 0, 0), parent=STG)
rbox('fph_body', (.075, .15, .012), (0, 0, 0), PHB2, bev=.008, parent=FPH)
FPM, FPIMG, FPE, _ = img_mat('fphonescr', TEX['f_msg'], 1.8)
FPS_ = quad('fph_scr', .066, .135, FPM, parent=FPH, flat=True); FPS_.location = (0, 0, .0065)
FPL = bpy.data.lights.new('fphl', 'POINT'); FPL.energy = 1.2; FPL.color = (.7, .8, 1); FPL.shadow_soft_size = .05; FPLO = bpy.data.objects.new('fphl', FPL); C.objects.link(FPLO); FPLO.parent = FPH; FPLO.location = (0, 0, .08)
FPHONE = [FPH] + list(FPH.children)
def fimg(key):
    if FPIMG.image.filepath != TEX[key]: FPIMG.image = bpy.data.images.load(TEX[key], check_existing=True)
# FROWN / LAUGH / AIR extras
def person(name, loc, col, keys):
    root = add(keys, empty(name, loc, parent=STG)); m = mat(name + 'm', col, .7); sk = mat(name + 'sk', '#d9a07a', .5, sss=.2)
    add(keys, capsule(name + 'b', (0, 0, .15), (0, 0, 1.05), .2, m, root)); hd = add(keys, empty(name + 'h', (0, 0, 1.3), parent=root))
    add(keys, ell(name + 'hd', .17, (0, 0, .02), sk, parent=hd)); add(keys, ell(name + 'hr', .175, (0, .03, .07), mat(name + 'hm', '#2a1b12', .6), scale=(1, 1, .75), parent=hd))
    for s in (-1, 1): add(keys, ell(name + f'e{s}', .022, (s * .06, -.155, .04), mat('eye', '#140d0a', .08), scale=(1, .5, .45), parent=hd))
    add(keys, ell(name + 'mo', .05, (0, -.16, -.06), mat('mouthin', '#4a1d1d', .5), scale=(1, .4, .7), parent=hd))
    for s in (-1, 1): add(keys, capsule(name + f'a{s}', (s * .2, 0, .95), (s * .3, -.15, .6), .06, m, root))
    return root, hd
EX1 = person('ex1', (-.62, .85, 0), '#4f9a6a', 'LAUGH'); EX2 = person('ex2', (.62, .9, 0), '#e0a23a', 'LAUGH')
bpy.data.objects['ex1a1'].hide_render = True; SCN['LAUGH'].remove(bpy.data.objects['ex1a1'])
add('LAUGH', capsule('ex1point', (.2, 0, .95), (.5, -.42, 1.12), .06, bpy.data.materials['ex1m'], EX1[0]))
def alpha_img_mat(name, path, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    o = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission'); tr = nt.nodes.new('ShaderNodeBsdfTransparent'); mx = nt.nodes.new('ShaderNodeMixShader')
    im = nt.nodes.new('ShaderNodeTexImage'); im.image = bpy.data.images.load(path, check_existing=False); im.extension = 'CLIP'
    nt.links.new(im.outputs['Color'], e.inputs['Color']); e.inputs['Strength'].default_value = strength
    nt.links.new(im.outputs['Alpha'], mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(e.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs[0]); return m
HAM = alpha_img_mat('ham', TEX['ha'], 1.4)
HAS = []
for i, (x_, z_, d_) in enumerate(((-.42, 2.05, .1), (.44, 2.2, .45), (0.0, 2.45, .8))):
    q = add('LAUGH', quad(f'ha{i}', .5, .3, HAM, parent=STG)); q.location = (x_, .5, z_); HAS.append((q, Vector((x_, .5, z_)), d_))
SUIT = mat('suit', '#c2453b', .45, coat=.4)
CHROME = mat('chrome', '#c8ccd2', .2, metal=1)
add('AIR', rbox('suitcase', (.26, .42, .58), (.36, .5, .33), SUIT, bev=.04, parent=STG))
for y_ in (.45, .55): add('AIR', capsule(f'suit_h{y_}', (.36, y_, .62), (.36, y_, .94), .011, CHROME, STG))
add('AIR', capsule('suit_grip', (.36, .44, .95), (.36, .56, .95), .016, mat('gripm', '#1c1d22', .5), STG))
for y_ in (.33, .67): add('AIR', ell(f'wheel{y_}', .035, (.36, y_, .03), mat('rub2', '#1c1d22', .6), parent=STG))
WINM, _, _, _ = img_mat('winm', TEX['window'], 1.3)
WIN = add('AIR', quad('airwin', 3.6, 2.25, WINM, parent=STG)); WIN.location = (0, 2.12, 1.25)
add('AIR', rbox('winsill', (3.7, .12, .08), (0, 2.08, .1), mat('sillm', '#3a414c', .5), bev=.01, parent=STG))
GTM, _, _, _ = img_mat('gatem', TEX['gate'], 1.4)
GT = add('AIR', quad('gatesign', .64, .24, GTM, parent=STG)); GT.location = (1.05, 1.55, 2.15)
for x_ in (.8, 1.3): add('AIR', capsule(f'gcable{x_}', (x_, 1.56, 2.27), (x_, 1.56, 3.4), .005, CHROME, STG))
SEATM = mat('seatb', '#3f6fa3', .5)
for i in range(4):
    x_ = -1.85 + .52 * i; add('AIR', rbox(f'gs{i}', (.46, .44, .07), (x_, 1.3, .45), SEATM, bev=.03, parent=STG)); add('AIR', rbox(f'gb{i}', (.46, .07, .45), (x_, 1.5, .72), SEATM, bev=.03, parent=STG))
add('AIR', rbox('gbeam', (2.2, .08, .06), (-1.07, 1.35, .35), CHROME, bev=.01, parent=STG))
for x_ in (-1.95, -.25): add('AIR', capsule(f'gleg{x_}', (x_, 1.35, .35), (x_, 1.35, 0), .025, CHROME, STG))
DM, _, _, _ = img_mat('depm', TEX['dep'], 1.2)
DEP = add('AIR', quad('departures', 1.4, .7, DM, parent=STG)); DEP.location = (-.75, 1.6, 2.2)
add('AIR', rbox('dep_frame', (1.48, .06, .78), (-.75, 1.64, 2.2), mat('depf', '#22262e', .5), bev=.01, parent=STG))
for x_ in (-1.3, -.2): add('AIR', capsule(f'dcable{x_}', (x_, 1.64, 2.59), (x_, 1.64, 3.4), .005, CHROME, STG))
# DRIVE: seat, wheel, dashboard, passing street lights
add('DRIVE', rbox('carseat', (.55, .5, .12), (0, .62, .41), mat('carseatm', '#2b2c33', .7), bev=.05, parent=STG, subsurf=1))
add('DRIVE', rbox('carback', (.55, .14, .75), (0, .9, .8), mat('carseatm', '#2b2c33', .7), bev=.05, parent=STG, subsurf=1))
WHEEL = add('DRIVE', empty('wheel', (0, .1, .98), parent=STG)); WHEEL.rotation_euler = (math.radians(55), 0, 0)
add('DRIVE', torus('wheel_r', .19, .022, (0, 0, 0), mat('wheelm', '#1c1d22', .5), WHEEL, rot=(0, 0, 0)))
add('DRIVE', capsule('wheel_s', (-.18, 0, 0), (.18, 0, 0), .018, mat('wheelm', '#1c1d22', .5), WHEEL))
add('DRIVE', rbox('dash', (1.5, .45, .14), (0, -.2, .86), mat('dashm', '#30323a', .6), bev=.05, parent=STG))
SWEEP = add('DRIVE', slight('sweep', (0, -1, 2.2), (0, .6, 1.0), .6, 0, (1, .78, .45)))
CARM = mat('carpaint', '#d8453b', .3, coat=.8); TRIM = mat('cartrim', '#1c1d22', .5)
add('DRIVE', rbox('hood', (1.9, 1.0, .18), (0, -.85, .72), CARM, bev=.08, parent=STG, subsurf=1))
add('DRIVE', rbox('roof', (1.6, .9, .06), (0, .45, 1.62), CARM, bev=.03, parent=STG))
for sx in (-1, 1):
    add('DRIVE', rbox(f'apil{sx}', (.07, .07, .8), (sx * .8, -.22, 1.22), CARM, bev=.02, rot=(-28, 0, 0), parent=STG))
    add('DRIVE', rbox(f'door{sx}', (.08, 1.3, .55), (sx * .86, .2, .62), CARM, bev=.03, parent=STG))
    add('DRIVE', ell(f'mirror{sx}', .07, (sx * .98, -.2, .98), CARM, scale=(1.4, .6, .9), parent=STG))
add('DRIVE', rbox('wsbot', (1.6, .07, .05), (0, -.4, .9), TRIM, bev=.01, parent=STG))
add('DRIVE', rbox('wstop', (1.6, .07, .05), (0, -.02, 1.6), TRIM, bev=.01, parent=STG))
for sx in (-.55, .55): add('DRIVE', ell(f'hl{sx}', .1, (sx, -1.36, .72), emis(f'hlm{sx}', '#fff3c4', 6.0), scale=(1.3, .4, .7), parent=STG))
ROAD = [add('DRIVE', rbox(f'dash{i}', (.08, .5, .005), (0, -1.6 - i * 1.0, .003), emis(f'roadm{i}', '#f2f2e8', 1.0), bev=0, parent=STG)) for i in range(5)]
# CHARGE: little table + cable
add('CHARGE', rbox('ctable', (.7, .5, .05), (0, .6, .62), mat('ctablem', '#a7825e', .6), bev=.02, parent=STG))
add('CHARGE', capsule('ctleg', (0, .6, .6), (0, .6, 0), .04, mat('ctablem', '#a7825e', .6), STG))
add('CHARGE', curve_tube('cable', [(0, .67, .652), (0, .8, .652), (.1, .86, .652), (.34, .84, .652), (.36, .8, .4), (.36, .8, 0)], .006, mat('cablem', '#f2f2f0', .4), STG))
# SHOWER: curtain, rod, steam
CUR = mat('curtain', '#6fb6c9', .55, sss=.1)
add('SHOWER', rbox('curtain', (1.5, .03, 1.45), (0, .35, .85), CUR, bev=.01, parent=STG))
for i in range(9): add('SHOWER', rbox(f'fold{i}', (.05, .06, 1.45), (-.7 + i * .175, .34, .85), CUR, bev=.02, parent=STG, subsurf=1))
add('SHOWER', capsule('rod', (-.8, .35, 1.6), (.8, .35, 1.6), .015, mat('chrome', '#c8ccd2', .2, metal=1), STG))
STEAMM = mat('steam', '#ffffff', .9)
STEAMM.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .22
STEAM = [add('SHOWER', ell(f'steam{i}', .06 + .02 * (i % 3), (0, .5, 1.6), STEAMM, parent=STG, seg=16)) for i in range(6)]
add('SHOWER', cyl('stool', .16, .5, (-.85, -.05, .25), mat('stoolm', '#e6e1d6', .5), parent=STG))
# TYPE: a beanbag-ish seat
add('TYPE', rbox('tseat', (.6, .55, .4), (0, .65, .25), mat('tseatm', '#c45f6c', .7), bev=.15, parent=STG, subsurf=2))
# SLOT: the machine
CABM = mat('cab', '#c8263a', .35, coat=.6); GOLD = mat('gold', '#e8b84a', .25, metal=1.0); DARK = mat('cabdark', '#1b1530', .4)
SM = empty('slotm', (0, 1.25, 0), parent=STG); add('SLOT', SM)
add('SLOT', rbox('cab_body', (.9, .62, 1.05), (0, 0, .52), CABM, bev=.05, parent=SM))
add('SLOT', rbox('cab_head', (.9, .55, .55), (0, .03, 1.32), CABM, bev=.05, parent=SM))
add('SLOT', rbox('cab_win', (.74, .05, .38), (0, -.02, 1.3), DARK, bev=.02, parent=SM))
for nm, sz, lc in (('t', (.82, .07, .05), (0, -.29, 1.515)), ('b', (.82, .07, .05), (0, -.29, 1.085)), ('l', (.05, .07, .44), (-.39, -.29, 1.3)), ('r', (.05, .07, .44), (.39, -.29, 1.3))):
    add('SLOT', rbox('cab_trim' + nm, sz, lc, GOLD, bev=.015, parent=SM))
for x_ in (-.115, .115): add('SLOT', rbox(f'cab_div{x_}', (.02, .05, .4), (x_, -.29, 1.3), GOLD, bev=.005, parent=SM))
add('SLOT', rbox('cab_tray', (.6, .2, .1), (0, -.38, .55), GOLD, bev=.03, parent=SM))
add('SLOT', rbox('cab_top', (.94, .6, .08), (0, .03, 1.62), GOLD, bev=.02, parent=SM))
SGM, SGIMG, SGE, _ = img_mat('signm', TEX['sign'], 1.6)
SIGN = add('SLOT', quad('slot_sign', .86, .27, SGM, parent=SM)); SIGN.location = (0, -.27, 1.82)
add('SLOT', rbox('sign_back', (.92, .06, .32), (0, -.235, 1.82), DARK, bev=.02, parent=SM))
REELM, REELIMG, _, _ = img_mat('reelm', TEX['reel'], 1.7)
SYMS = propspg.SYMS
def reel(name, x):
    N_ = 36; r = .15; w = .2; V = []; F_ = []
    for j in range(N_ + 1):
        th = 2 * math.pi * j / N_
        for xx in (-w / 2, w / 2): V.append((xx, -r * math.cos(th), r * math.sin(th)))
    for j in range(N_): F_.append((2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2))
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F_); uv = me.uv_layers.new()
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index; j = vi // 2; uv.data[li].uv = (vi % 2, j / N_)
    for p in me.polygons: p.use_smooth = True
    me.materials.append(REELM); ob = bpy.data.objects.new(name, me); C.objects.link(ob); ob.parent = SM; ob.location = (x, -.16, 1.3); return add('SLOT', ob)
REELS = [reel(f'reel{j}', -.23 + .23 * j) for j in range(3)]
LEV_P = SC_ + Vector((0, 1.25, 0)) + Vector((.5, -.1, 1.0))
LEVB = add('SLOT', empty('lever', (.5, -.1, 1.0), parent=SM))
add('SLOT', cyl('lev_base', .06, .08, (.48, -.1, 1.0), GOLD, parent=SM, rot=(0, 90, 0)))
add('SLOT', capsule('lev_arm', (0, 0, 0), (0, 0, .38), .018, mat('chrome', '#c8ccd2', .2, metal=1), LEVB))
add('SLOT', ell('lev_ball', .055, (0, 0, .4), mat('levball', '#e2453b', .3, coat=.8), parent=LEVB))
BULB = [emis('bulbA', '#ffd27a', 4.0), emis('bulbB', '#ff6fb0', 4.0)]
BULBS = []
for i in range(14):
    a = 2 * math.pi * i / 14; x = .47 * math.cos(a); z = 1.82 + .2 * math.sin(a)
    BULBS.append(add('SLOT', ell(f'bulb{i}', .025, (x, -.3, z), BULB[i % 2], parent=SM, seg=12)))
for i in range(10):
    for sx in (-1, 1): add('SLOT', ell(f'sbulb{i}{sx}', .02, (sx * .46, -.31, .12 + i * .1), BULB[(i + (sx > 0)) % 2], parent=SM, seg=10))
SLOTL = [add('SLOT', slight('slot_glow', (0, .55, 1.3), (0, -.5, 1.55), .6, 0, (1, .55, .75))), add('SLOT', slight('slot_glow2', (0, .55, 1.8), (0, -.5, 1.65), .5, 0, (1, .85, .45)))]
COINM = mat('coin', '#f0c24a', .25, metal=1.0); random.seed(11)
COINS = []
for i in range(26):
    c = add('SLOT', cyl(f'coin{i}', .028, .006, (0, 0, 0), COINM, parent=STG, seg=16))
    COINS.append((c, Vector((random.uniform(-.25, .25), -.38, .6)), Vector((random.uniform(-.9, .9), random.uniform(-1.6, -.6), random.uniform(1.8, 3.2))), random.uniform(0, .5), random.uniform(5, 15)))
SLOT_LIGHTS = {'SLOT': [(1, .62, .85), (1, .9, .75)], 'LAUGH': [(1, .9, .78), (1, .95, .9)], 'AIR': [(.85, .95, 1), (1, 1, 1)], 'FROWN': [(.8, .85, 1), (.9, .9, 1)]}
ALLSTAGE = set([CYC] + GL)
for v in SCN.values(): ALLSTAGE |= set(v)
for v in SCN.values():
    for o in list(v):
        for ch in o.children_recursive: ALLSTAGE.add(ch); v.append(ch)
def reel_angle(j, t):
    """rotation of reel j: spins after each pull, lands on that pull's symbol"""
    th_c = lambda name: 2 * math.pi * (1 - (SYMS.index(name) + .5) / 6)
    prev = th_c(SYMS[0])
    for n, (tp, res) in enumerate(PULLS):
        nxt = PULLS[n + 1][0] if n + 1 < len(PULLS) else 1e9
        t0 = tp + .08; ts = min(tp + .55 + .28 * j, nxt - .05 - .08 * (2 - j)); tgt = th_c(res[j])
        if t < t0: return prev
        if t < ts or t < nxt:
            if t >= ts: return tgt + .06 * math.sin((t - ts) * 30) * math.exp(-(t - ts) / .08)
            A = 2 * math.pi * (2 + j) + ((prev - tgt) % (2 * math.pi)); u = (t - t0) / (ts - t0); return tgt + A * (1 - u) ** 2
        prev = tgt
    return prev
# ---------- placing characters on the stage ----------
CL0 = (CL.parent, CL.location.copy(), Vector(CL.rotation_euler))
LEVER_S = 1; SAM_INV = Matrix.Identity(4)
SAM_STAND = Vector((.62, .55, .35)); SAM_YAW = -2.62
def place(t):
    global SAM_INV
    st = stage_at(t)
    for o in ALLSTAGE: o.hide_render = True
    for o in F_OBJS: o.hide_render = True
    if st:
        for o in [CYC] + GL + SCN[st]: o.hide_render = False
        setlin(CB.inputs['Base Color'], CYC_COL[st]); GL[0].data.energy = 300 if st == 'SLOT' else 520; GL[1].data.energy = 60 if st == 'SLOT' else 170; GL[3].data.energy = 300 if st == 'SLOT' else 700
    hipC = [CHR['C'][f'hip{s}'] for s in (-1, 1)]; knC = [CHR['C'][f'knee{s}'] for s in (-1, 1)]
    for o in SAM_PHONE: o.hide_render = st == 'SLOT'
    if st == 'SLOT':
        CL.parent = STG; CL.location = SAM_STAND; CL.rotation_euler = (0, 0, SAM_YAW)
        for o in hipC: o.rotation_euler = (math.pi / 2, 0, 0)
        for o in knC: o.rotation_euler = (-math.pi / 2, 0, 0)
        bpy.context.view_layer.update(); SAM_INV = CL.matrix_world.inverted()
        LEVB.rotation_euler = (-lever_angle(t), 0, 0)
        for j, r in enumerate(REELS): r.rotation_euler = (reel_angle(j, t), 0, 0)
        jk = win(t, JACK - .05, JACK + 1.6, .05, .4)
        for i, b in enumerate(BULB):
            chase = .5 + .5 * math.sin(t * 7 + i * math.pi); flash = .5 + .5 * (1 if math.sin(t * 28 + i * math.pi) > 0 else -1)
            b.node_tree.nodes['Emission'].inputs['Strength'].default_value = 2.0 + 3.0 * chase * (1 - jk) + 9.0 * flash * jk
        SLOTL[0].data.energy = 12 + 45 * jk * (.5 + .5 * math.sin(t * 28)); SLOTL[1].data.energy = 8 + 45 * jk
        SGE.inputs['Strength'].default_value = 1.6 + 2.5 * jk * (.5 + .5 * math.sin(t * 20))
        if END_MODE:
            want = TEX['sign2'] if t >= JACK else TEX['sign']
            if SGIMG.image.filepath != want: SGIMG.image = bpy.data.images.load(want, check_existing=True)
        for c, p0, v, d, spn in COINS:
            tt = t - (JACK + .05 + d * .6)
            c.hide_render = not (0 <= tt < 1.5)
            if 0 <= tt < 1.5:
                z = p0.z + v.z * tt - 4.9 * tt * tt
                c.location = Vector((0, 1.25, 0)) + Vector((p0.x + v.x * tt, p0.y + v.y * tt, max(.01, z))); c.rotation_euler = (spn * tt, spn * .7 * tt, 0)
    else:
        CL.parent, CL.location, CL.rotation_euler = CL0[0], CL0[1].copy(), CL0[2].copy()
        for o in hipC + knC: o.rotation_euler = (0, 0, 0)
        lean = .18 * win(t, -1, 4.7, .1, .5) + .14 * during(t, 'R05', 0, 1.0) + .12 * win(t, 71.2, 75.5, .3, .3) - .1 * during(t, 'R08', 0, 1.3)
        CL.rotation_euler = (CL0[2][0] + lean, CL0[2][1], CL0[2][2]); CL.location = CL0[1] + Vector((0, -.12 * lean, 0))
        TH.rotation_euler = (.04 * during(t, 'R01', 0, 1.0) + .05 * during(t, 'R06', .3, 1.0), TH.rotation_euler[1], TH.rotation_euler[2])
    if st in ('FROWN', 'LAUGH', 'AIR', 'DRIVE', 'SHOWER', 'TYPE'): friend_pose(t, st)
    if st: phone2(t, st)
    if st == 'LAUGH':
        for i, (root, hd) in enumerate((EX1, EX2)):
            b = abs(math.sin(t * 9 + i)); root.location.z = .03 * b; hd.rotation_euler = (-.25 - .12 * b, 0, (.35 if i == 0 else -.35))
    if st == 'SHOWER':
        for i, s_o in enumerate(STEAM):
            k = ((t - 63.25) * .8 + i * .17) % 1.0; sx = (-1 if i % 2 else 1) * (.35 + .07 * i); s_o.location = (sx + .06 * math.sin(t * 2 + i), .45, 1.45 + .55 * k); s_o.scale = (1 + k, 1 + k, 1 + k)
    if st == 'DRIVE':
        k = ((t - 61.85) / .5) % 1.0; SWEEP.location = SC_ + Vector((-1.2 + 2.4 * k, -.6, 2.4)); SWEEP.data.energy = 160 * math.sin(math.pi * k)
        for i, d in enumerate(ROAD): d.location = (0, -1.45 - ((i * .55 + t * 4.0) % 2.75), .003)
    if st == 'LAUGH':
        k = stage_k(t)
        for q, p0, d in HAS:
            u = (k - d) / .12; sc = 0 if u <= 0 else (pop_(u) if u < 1 else 1 + .06 * math.sin(t * 12 + d * 9))
            q.scale = (sc, sc, sc); q.hide_render = sc <= 0; q.location = p0 + Vector((0, 0, .05 * math.sin(t * 6 + d * 7)))
def pop_(x): return 1 + .35 * math.sin(math.pi * clamp(x))
FSTAND = {'FROWN': ((0, .6, .35), 0.0), 'LAUGH': ((0, .62, .35), 0.0), 'AIR': ((-.08, .52, .35), 0.0), 'SHOWER': ((0, .62, .55), 0.0)}
FSIT = {'DRIVE': ((0, .66, 0), 0.0), 'TYPE': ((0, .68, -.02), 0.0)}
def stage_k(t):
    st = stage_at(t); a, b = STAGE[st]; return clamp((t - a) / (b - a))
def friend_pose(t, st):
    for o in F_OBJS: o.hide_render = False
    for n in ('F_mouth', 'F_teeth'): bpy.data.objects[n].hide_render = True
    hip = [CHR['F'][f'hip{s}'] for s in (-1, 1)]; kn = [CHR['F'][f'knee{s}'] for s in (-1, 1)]
    if st in FSTAND:
        loc, yaw = FSTAND[st]
        for o in hip: o.rotation_euler = (math.pi / 2, 0, 0)
        for o in kn: o.rotation_euler = (-math.pi / 2, 0, 0)
    else:
        loc, yaw = FSIT[st]
        for o in hip + kn: o.rotation_euler = (0, 0, 0)
    FRR.location = Vector(loc); FRR.rotation_euler = (0, 0, yaw)
    hd = CHR['F']['head']; arms = {-1: None, 1: None}; mouth = 0.0; k = stage_k(t)
    if st == 'FROWN':                                  # reads Sam's text, gets annoyed
        hd.rotation_euler = (.3 - .3 * eio((k - .4) / .3), .04 * math.sin(t * 2), -.04); arms = {-1: (-.02, -.46, 1.02), 1: (.18, -.12, .58)}
    elif st == 'LAUGH':
        b = abs(math.sin(t * 9)); hd.rotation_euler = (-.22 - .1 * b, 0, .1); arms = {-1: (-.02, -.5, 1.04), 1: (.2, -.2, .82 + .04 * b)}; mouth = .75 + .25 * b
        FRR.location = Vector(loc) + Vector((0, 0, .02 * b))
    elif st == 'AIR':
        hd.rotation_euler = (-.04, .06, -.06); arms = {-1: (-.3, -.36, 1.42 + .05 * math.sin(t * 14)), 1: (.44, -.04, .6)}; mouth = .3
    elif st == 'SHOWER':
        hd.rotation_euler = (-.25, .15 * math.sin(t * 5), .1 * math.sin(t * 3)); arms = {-1: (-.2, -.1, .6), 1: (.2, -.1, .6)}; mouth = .5 + .3 * abs(math.sin(t * 6))
    elif st == 'DRIVE':
        hd.rotation_euler = (.02, 0, .04 * math.sin(t * 2)); WHEEL.rotation_euler = (math.radians(55), 0, .15 * math.sin(t * 3))
        arms = {-1: (-.16, -.48, .98), 1: (.16, -.48, .98)}
    elif st == 'TYPE':
        hd.rotation_euler = (.4, 0, 0); arms = {-1: (-.05, -.42, .95), 1: (.05, -.44, .99 + .025 * max(0, math.sin(t * 9)))}
    for s in (-1, 1):
        a = ik('F', s, tuple(round(x, 2) for x in arms[s]))
        CHR['F'][f'sh{s}'].rotation_euler = (a[0], 0, a[1] * s); CHR['F'][f'el{s}'].rotation_euler = (a[2], 0, 0)
    op = mouth > .12
    for o, z0 in zip(MO['F'], MZ['F']): o.hide_render = not op; o.scale[2] = z0 * (.55 + .7 * mouth)
    MC['F'].hide_render = op
    ang = st == 'FROWN' and k > .5
    if ang: MC['F'].hide_render = True
    FROWNM.hide_render = not ang
    lid, braise, bang = friend_face(t); bl = blink('F', t)
    for e, z0 in zip(EYES['F'], EZ['F']): e.scale[2] = z0 * max(.08, min(1.25, lid) * (1 - bl))
    for g_ in GLINT['F']: g_.hide_render = bl > .5 or lid < .4
    for j, b in enumerate(BROWS['F']):
        b.location[2] = BZ0['F'][j] + .012 * braise; b.rotation_euler[1] = BR0['F'][j] + (-1 if j == 0 else 1) * .2 * bang
FPH.parent = None
bpy.context.view_layer.update()
_mc = MC['F']; _bb = [_mc.matrix_world @ Vector(c) for c in _mc.bound_box]; _ctr = sum(_bb, Vector()) / 8
_hl = CHR['F']['head'].matrix_world.inverted() @ _ctr
FROWNM = torus('F_frown', .045, .007, tuple(_hl + Vector((0, -.004, -.04))), _mc.active_material, CHR['F']['head'], rot=(90, 0, 0), arc=180)
print('mouth ctr', tuple(round(x, 3) for x in _hl))
def put_phone(pos, nrm, up=Vector((0, 0, 1))):
    q = nrm.normalized().to_track_quat('Z', 'Y'); FPH.matrix_world = Matrix.LocRotScale(pos, q, Vector((1.3, 1.3, 1.3)))
def phone2(t, st):
    vis = st in ('FROWN', 'LAUGH', 'CHARGE', 'SHOWER', 'TYPE')
    for o in FPHONE: o.hide_render = not vis
    FPE.inputs['Strength'].default_value = 1.8
    if not vis: return
    if st in ('FROWN', 'LAUGH', 'TYPE'):
        bpy.context.view_layer.update(); el = CHR['F']['el-1']
        hand = el.matrix_world @ Vector((.14, -.29, -.155))
        hdp = CHR['F']['head'].matrix_world.translation + Vector((0, 0, .2))
        if st == 'TYPE': nrm = (hdp - hand).normalized() * .4 + Vector((.5, -.8, .3))   # tilted so both he and we can see it
        else: nrm = Vector((0, -1, .35))                         # faces us
        put_phone(hand + (Vector((0, -.04, .05)) if st == 'TYPE' else Vector((0, -.07, .06))), nrm)
        fimg('f_typing' if st == 'TYPE' else 'f_msg')
    else:
        pos = {'CHARGE': SC_ + Vector((0, .6, .652)), 'SHOWER': SC_ + Vector((-.85, -.05, .51))}[st]
        put_phone(pos, Vector((0, -.25, 1)))
        fimg('f_charge' if st == 'CHARGE' else 'f_notif')
        if st == 'SHOWER': FPE.inputs['Strength'].default_value = 1.8 * (.3 + .7 * (math.sin(t * 5) > -.3))
# ---------- cameras ----------
HC0 = CHR['C']['head'].matrix_world.translation.copy() + Vector((0, 0, .21)); HT0 = CHR['T']['head'].matrix_world.translation.copy() + Vector((0, 0, .21))
FWD = {k: (CHR[k]['root'].matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized() for k in 'TC'}
EYEC = sum((e.matrix_world.translation for e in EYES['C']), Vector()) / 2
def orbit(r, a, z, tgt): return tgt + Vector((math.sin(a) * r, -math.cos(a) * r, z - tgt.z)), tgt
F0 = SC_ + Vector((0, .6, 1.5))
def shot(name, k):
    if name == 'ECU':                                             # extreme close-up of Sam's eyes
        ec = sum((e.matrix_world.translation for e in EYES['C']), Vector()) / 2; fw = (CHR['C']['head'].matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
        return ec + fw * (1.15 - .15 * k) + Vector((0, 0, .01)), ec + Vector((0, 0, -.01)), 55
    if name == 'TWO': return Vector((0, -3.9, 1.45)) + Vector((0, .3 * k, 0)), Vector((0, 1.2, 1.12)), 30
    if name == 'TWO2B': return Vector((-1.7, -3.2, 1.38)) + Vector((.35 + .08 * k, .35 + .08 * k, 0)), Vector((.25, 1.1, 1.12)), 32
    if name == 'TWO2': return Vector((-1.7, -3.2, 1.38)) + Vector((.35 * k, .35 * k, 0)), Vector((.25, 1.1, 1.12)), 32
    if name in ('MEDC', 'MEDT', 'PUSHC', 'PUSHT'):
        c = name in ('MEDC', 'PUSHC'); h, sx = (HC0, .45) if c else (HT0, -.45); fw = FWD['C' if c else 'T']
        d = 3.2 - .4 * k if name[:3] == 'MED' else 3.0 - 1.1 * k
        return h + fw * d + Vector((sx, 0, -.05)), h + Vector((0, 0, -.3 + .1 * (name[:4] == 'PUSH') * k)), 38
    if name == 'PHONE':                                           # low, from the front: the screen and his face above it
        sc = SCR.matrix_world.translation; return sc + FWD['C'] * 1.25 + Vector((.2, 0, -.05)), sc + Vector((0, 0, .17)), 36
    if name == 'INTO':                                            # push into the phone screen
        sc = SCR.matrix_world.translation; nrm = (SCR.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
        d = 1.1 * (1 - eio(k)) + .085; return sc + nrm * d, sc, 40
    if name == 'BOARDN':
        return Vector((.08, WALL_Y - 3.95 + .3 * k, BZ - .45)), Vector((0, WALL_Y, BZ - .42)), 24
    if name == 'SIGH':
        h = HT0; return h + FWD['T'] * (1.9 - .3 * k) + Vector((-.25, 0, 0)), h + Vector((0, 0, -.1)), 48
    if name == 'S_FROWN':                                         # starts on Sam's text on the phone, then tilts up to the annoyed face
        bpy.context.view_layer.update(); ph = FPH.matrix_world.translation; fc = CHR['F']['head'].matrix_world.translation + Vector((0, 0, .2))
        u = eio((k - .3) / .35); tg = ph.lerp(fc + Vector((0, 0, -.12)), u)
        return tg + Vector((.05, -1.0 - 1.0 * u, .08 + .05 * u)), tg, 50 - 8 * u
    if name == 'S_LAUGH': return orbit(3.5 - .3 * k, math.radians(-8 + 12 * k), 1.45, SC_ + Vector((0, .75, 1.35)))[0], SC_ + Vector((0, .75, 1.5)), 30
    if name == 'S_AIR': return SC_ + Vector((.35 - .3 * k, -3.3 + .4 * k, 1.35)), SC_ + Vector((-.1, 1.0, 1.4)), 24
    if name == 'S_WIDE':                                          # from the reels, pull back to the machine and Sam
        p0 = SC_ + Vector((-.12, .45, 1.32)); t0 = SC_ + Vector((0, 1.09, 1.3)); p1 = SC_ + Vector((-2.0, .05, 1.5)); t1 = SC_ + Vector((.15, .8, 1.25))
        u = 1 - (1 - min(1, k * 2.2)) ** 3; return p0.lerp(p1, u), t0.lerp(t1, u), 30 + 8 * (1 - u)
    if name == 'E_SLOT':                                          # close on the reels, then pull back for the jackpot
        u = eio((k - .4) / .22); p0 = SC_ + Vector((-.02, -.95 + .12 * min(k, .4), 1.31)); t0 = SC_ + Vector((-.02, 1.0, 1.3))
        p1 = SC_ + Vector((-.3, -2.15, 1.25)); t1 = SC_ + Vector((-.05, 1.2, 1.12))
        return p0.lerp(p1, u), t0.lerp(t1, u), 30 - 4 * u
    if name == 'S_JACK': return SC_ + Vector((-.55, -.35, .55)) + Vector((0, .15 * k, 0)), SC_ + Vector((0, 1.1, 1.62)), 24
    if name == 'S_EYES':
        hc = CHR['C']['head'].matrix_world.translation + Vector((0, 0, .21)); fw = (CL.matrix_world.to_3x3() @ Vector((0, -1, 0))); fw.z = 0; fw.normalize()
        pl = Vector((-fw.y, fw.x, 0)); d = (fw * .72 + pl * .69).normalized()
        return hc + d * (1.55 - .15 * k) + Vector((0, 0, -.02)), hc + d * .06 + Vector((0, 0, -.03)), 44
    if name == 'S_ORBIT': return orbit(2.7, math.radians(-105 + 30 * k), 1.55, SC_ + Vector((.2, .8, 1.25)))[0], SC_ + Vector((.2, .8, 1.25)), 30
    if name == 'M_DRIVE': return SC_ + Vector((.3, -2.9 + .25 * k, 1.35)), SC_ + Vector((0, .3, 1.15)), 30
    if name == 'M_CHARGE': return SC_ + Vector((.2, .05, 1.15 - .08 * k)), SC_ + Vector((0, .6, .66)), 36
    if name == 'M_SHOWER': return SC_ + Vector((-.45, -2.6, 1.3)) + Vector((0, .25 * k, 0)), SC_ + Vector((-.4, .3, 1.05)), 28
    if name == 'M_TYPE':                                          # over his shoulder: we see him typing back
        bpy.context.view_layer.update(); ph = FPH.matrix_world.translation
        return SC_ + Vector((.8, -1.0, 1.4)) + Vector((-.05 * k, .08 * k, 0)), ph + Vector((-.05, 0, .12)), 34
    raise KeyError(name)
CUTS = [(0, 'ECU'), (1.6, 'MEDC'), (5.0, 'MEDT'), (7.9, 'PUSHC'), (10.05, 'S_FROWN'), (11.6, 'S_LAUGH'), (13.35, 'S_AIR'),
        (15.4, 'MEDT'), (20.5, 'TWO'), (25.2, 'BOARDN'), (28.6, 'MEDT'), (32.0, 'MEDC'), (34.4, 'PUSHT'), (39.6, 'INTO'),
        (41.55, 'S_WIDE'), (45.4, 'S_JACK'), (47.6, 'S_EYES'), (49.75, 'S_ORBIT'), (52.0, 'BOARDN'), (54.7, 'MEDC'), (56.2, 'MEDT'),
        (58.9, 'TWO2'), (61.85, 'M_DRIVE'), (62.55, 'M_CHARGE'), (63.25, 'M_SHOWER'), (63.95, 'M_TYPE'), (64.6, 'MEDC'), (66.2, 'MEDT'),
        (68.4, 'BOARDN'), (71.1, 'MEDC'), (72.8, 'PHONE'), (75.5, 'SIGH')]
if os.environ.get('CUTS_OVR'): CUTS = [tuple(c) for c in json.loads(os.environ['CUTS_OVR'])]
TSHIFT = float(os.environ.get('TSHIFT', '0'))
def shot_at(t):
    i = 0
    while i < len(CUTS) - 1 and t >= CUTS[i + 1][0]: i += 1
    t0, name = CUTS[i]; t1 = CUTS[i + 1][0] if i < len(CUTS) - 1 else TOTAL
    return name, t0, t1
def set_cam(t):
    name, t0, t1 = shot_at(t); bpy.context.view_layer.update()
    k = (t - t0) / max(.1, t1 - t0); ke = eio(k) if name not in ('S_WIDE', 'INTO') else k
    p, tg, lens = shot(name, ke)
    if name in ('S_JACK',): p = p + Vector((.01 * math.sin(t * 60), 0, .01 * math.cos(t * 53))) * win(t, JACK, JACK + .8, .05, .3)
    look(cam, p, tg); cam_d.lens = lens
    return name
def lip(i, t):
    L = LIPS.get(i); k = int((t - L['s']) * 30)
    return L['e'][k] if 0 <= k < len(L['e']) else 0.0
SPK = {k: [l['id'] for l in LINES if l['spk'] == k] for k in 'TC'}
def talk(k, t): return min(1.0, sum(lip(i, t) for i in SPK[k]))
def speaking(k, t): return any(l['spk'] == k and l['s'] - .05 <= t <= l['s'] + l['d'] + .05 for l in LINES)
# ---------- per-frame ----------
SH0 = {k: {s: CHR[k][f'sh{s}'].location.copy() for s in (-1, 1)} for k in 'TC'}
HIDE_ALWAYS = [bpy.data.objects[n] for n in ('C_bag', 'C_bagband', 'C_chip', 'C_screen')]
def pose(t):
    for o in HIDE_ALWAYS: o.hide_render = True
    place(t); st = stage_at(t)
    for k in 'TC':
        r = CHR[k]['root']; r.scale = (1, 1, 1 + .007 * math.sin(t * 2 * math.pi / 4.2 + (k == 'T')))
        yaw, pitch, tilt = [smooth(lambda x, j=j: head_target(k, x)[j], t, .2) for j in range(3)]
        CHR[k]['head'].rotation_euler = (pitch, tilt, yaw)
        A = [arm_angles(k, t - .05 * j) for j in range(3)] if not (k == 'C' and st == 'SLOT') else [arm_angles(k, t)] * 3
        lift = 0.0
        if k == 'T': lift += .03 * math.sin(clamp((t - SIGH0) / .4) * math.pi / 2) * (1 - eio((t - (SIGH0 + .4)) / .4))
        if k == 'C': lift += .025 * during(t, 'R02', .3, .9) - .02 * during(t, 'R08', 0, 1.3)
        for s in (-1, 1):
            sx, sz, ex = [sum(a[s][j] for a in A) / 3 for j in range(3)]
            CHR[k][f'sh{s}'].rotation_euler = (sx, 0, sz * s); CHR[k][f'el{s}'].rotation_euler = (ex, 0, 0)
            CHR[k][f'sh{s}'].location = SH0[k][s] + Vector((0, 0, lift))
        a = talk(k, t) if speaking(k, t) else 0.0
        if k == 'C' and st == 'SLOT': a = max(a, .75 * win(t, JACK - .05, JACK + 1.0, .05, .3))       # jaw drop at the jackpot
        op = a > .12
        for o, z0 in zip(MO[k], MZ[k]): o.hide_render = not op; o.scale[2] = z0 * (.55 + .7 * a)
        MC[k].hide_render = op
        sad = win(t, SIGH0, TOTAL, .3, .4) if k == 'T' else .5 * during(t, 'R08', 0, 1.3)
        MC[k].scale[2] = MCZ[k] * (1 - 1.3 * sad)
        lid, braise, bang = face(k, t); bl = blink(k, t)
        for e, z0 in zip(EYES[k], EZ[k]): e.scale[2] = z0 * max(.08, min(1.25, lid) * (1 - bl))
        for g_ in GLINT[k]: g_.hide_render = bl > .5 or lid < .4
        for j, b in enumerate(BROWS[k]):
            sgn = -1 if j == 0 else 1
            b.location[2] = BZ0[k][j] + .012 * braise; b.rotation_euler[1] = BR0[k][j] + sgn * .2 * bang
    name = set_cam(t)
    # eye reflections: phone at the start, spinning reels in the slot close-up
    on = name in ('ECU', 'S_EYES') and blink('C', t) < .4
    for q in REFL: q.hide_render = not on
    if on:
        want = TEX['chat'] if name == 'ECU' else TEX['reel']
        if RFIMG.image.filepath != want: RFIMG.image = bpy.data.images.load(want, check_existing=True)
        RFMAP.inputs['Location'].default_value[1] = (t * 3.1) % 1.0 if name == 'S_EYES' else 0.0
        RFMAP.inputs['Scale'].default_value[1] = .35 if name == 'S_EYES' else 1.0
    FACEGLOW.energy = 0.0
    if name in ('ECU', 'MEDC', 'PHONE', 'PUSHC') and not st:
        bpy.context.view_layer.update(); FGO.location = SCR.matrix_world.translation + Vector((0, 0, .04))
        FGO.rotation_euler = (CHR['C']['head'].matrix_world.translation - FGO.location).to_track_quat('-Z', 'Y').to_euler(); FACEGLOW.energy = .9 if name != 'ECU' else 2.0
    if name == 'S_EYES': FGO.location = CHR['C']['head'].matrix_world.translation + (CL.matrix_world.to_3x3() @ Vector((0, -.6, .1))); FGO.rotation_euler = (CHR['C']['head'].matrix_world.translation - FGO.location).to_track_quat('-Z', 'Y').to_euler(); FACEGLOW.energy = .5 + .3 * math.sin(t * 13); FACEGLOW.color = (1, .55, .75)
    else: FACEGLOW.color = (.62, .74, 1.0)
    cam_d.dof.use_dof = False
    return name
FR = [int(x) for x in os.environ['FRAMES'].split(',')] if os.environ.get('FRAMES') else range(int(os.environ.get('START', '0')), int(os.environ.get('END', str(N))))
BIMG = [im for im in bpy.data.images if im.filepath and os.path.basename(im.filepath) == os.path.basename(os.environ['BOARD_PNG'])][0]
BTEX = [n for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image == BIMG]
BDIR = os.path.join(OUTDIR, 'bframes'); os.makedirs(BDIR, exist_ok=True)
last_board = None; cur_img = BIMG; last_ph = None; cur_ph = None
for f in FR:
    t = f / FPS - TSHIFT; tt = time.time()
    bp = os.path.join(BDIR, f'b_{f:05d}.png'); board.draw(t, LN, bp); sig = open(bp, 'rb').read()
    if sig != last_board:
        old = cur_img; cur_img = bpy.data.images.load(bp, check_existing=False)
        for n in BTEX: n.image = cur_img
        if old is not BIMG and old.users == 0: bpy.data.images.remove(old)
        last_board = sig
    key = phone_state(t) + ((int(t * 3) % 2) if t > 71.6 else 0,)
    if key != last_ph:
        pp = os.path.join(BDIR, f'p_{f:05d}.png'); propspg.chat(t, key[0], key[1], key[2]).save(pp)
        old = cur_ph; cur_ph = bpy.data.images.load(pp, check_existing=False); PHIMG.image = cur_ph
        if old is not None and old.users == 0: bpy.data.images.remove(old)
        last_ph = key
    name = pose(t)
    bpy.context.view_layer.update()
    if not os.environ.get('DRY'): S.render.filepath = f'{OUTDIR}/f_{f:05d}.png'; bpy.ops.render.render(write_still=True)
    print(f'FRAME {f} {name} {time.time() - tt:.2f}s', flush=True)
print('ANIM_DONE', flush=True)
