"""Short: animate + render frames (portrait). env: SCALE, SAMPLES, FPS, START, END, FRAMES, OUTDIR, ENGINE, GPU_INDEX, DRY"""
import os, sys, json, math, random, time
HERE = os.path.dirname(os.path.abspath(__file__))
SCALE = os.environ.get('SCALE', '.5'); SAMPLES = os.environ.get('SAMPLES', '8')
os.environ['NORENDER'] = '1'; os.environ.pop('LANDSCAPE', None)
os.environ.setdefault('BOARD_PNG', os.path.join(HERE, 'board.png'))
for k, v in {'TOP_T': '#c99a3a', 'TOPD_T': '#a37c2a', 'PANTS_T': '#4a4d55', 'TOP_C': '#6b4a7a', 'TOPD_C': '#523a5e', 'PANTS_C': '#a9acb2'}.items(): os.environ.setdefault(k, v)
sys.path.insert(0, HERE)
import board_ai as board
fp = os.path.join(HERE, 'PatrickHand-Regular.ttf')
if os.path.exists(fp): board.FONT = fp
TLJ = json.load(open(os.path.join(HERE, 'tl_ai.json'))); LIPS = json.load(open(os.path.join(HERE, 'lips_ai.json')))
LINES = TLJ['lines']; LN = {l['id']: l for l in LINES}; TOTAL = TLJ['total']; EV = TLJ['events']; POP = EV['pop']; SIGH0, SIGH1 = EV['sigh']; CRUNCH = -99
board.draw(0.0, LN, os.environ['BOARD_PNG'])
sys.argv = ['scene.py', 'WIDE', '/tmp/_x.png', SCALE, SAMPLES]
exec(compile(open(os.path.join(HERE, 'scene.py')).read(), 'scene.py', 'exec'))
from mathutils import Vector, Euler, Matrix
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
# ---------- audio features: emphasis peaks + internal pauses ----------
PEAKS = {}; PAUSES = {'T': [], 'C': [], 'B': []}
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
NODAMP = {'whisper': .4, 'deflated': .5, 'deadpan': .3, 'flat': .45, 'matter': .6, 'dry': .5, 'suspicious': .5, 'disappointed': .35, 'quietly': .5}
def nods(k, t):
    l = cur_line(k, t)
    if not l: return 0.0
    amp = .055 * NODAMP.get(l['tag'], 1.0)
    return sum(amp * math.exp(-((t - (p + .05)) / .11) ** 2) for p in PEAKS[l['id']])
# ---------- places ----------
M_CL = CHR['C']['root'].matrix_world.copy(); M_TH = CHR['T']['root'].matrix_world.copy()
SH0 = {k: {s: CHR[k][f'sh{s}'].location.copy() for s in (-1, 1)} for k in 'TC'}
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
G = {'C': {'spread': {-1: (-.38, -.33, .98), 1: (.38, -.33, .98)}, 'point_T': {1: (.3, -.58, .98)}, 'mouth': {-1: (-.02, -.27, 1.27)},
           'bag_up': {1: (.1, -.46, 1.06)}, 'raise': {-1: (-.13, -.5, 1.15)}, 'startle': {-1: (-.2, -.42, 1.1), 1: (.2, -.42, 1.1)}, 'shrug': {-1: (-.3, -.36, .86), 1: (.3, -.36, .86)}, 'hands_lap': {-1: (-.05, -.38, .74), 1: (.07, -.38, .74)}},
     'T': {'explain': {-1: (-.2, -.5, .86)}, 'explain2': {1: (.2, -.48, .86)}, 'write': {-1: (.02, -.38, .74)}, 'team': {-1: (-.04, -.46, .95), 1: (.06, -.46, .95)}, 'toSam': {-1: (-.34, -.5, .95)}}}
def jump(t, hold=.15): return win(t, POP + .06, POP + .06 + hold, .08, .35)
def gestures(k, t):
    w = {}
    def add(n, v):
        if v > w.get(n, 0): w[n] = v
    if k == 'C':
        add('hands_lap', during(t, 'A00', 0, .5)); add('shrug', during(t, 'A00', .55, 1.0))
        add('startle', jump(t, .5)); add('hands_lap', during(t, 'A04', 0, 1.1))
        add('raise', win(t, e_('A09'), e_('A11') + .05, .3, .2))
        add('hands_lap', during(t, 'A15', 0, 1.1)); add('mouth', during(t, 'A17', 0, 1.0) * .8); add('hands_lap', during(t, 'A18', 0, 1.1))
    else:
        for i in ('A05', 'A06', 'A07', 'A08', 'A12', 'A13', 'A14'): add('explain', during(t, i, .05, .92) * .9)
        add('explain2', max(during(t, 'A06', .3, .8), during(t, 'A14', .2, .8)) * .8)
        add('team', jump(t, .45)); add('toSam', during(t, 'A03', .35, 1.0))
    return w
def arm_angles(k, t):
    w = gestures(k, t); out = {-1: [0.0, 0.0, 0.0], 1: [0.0, 0.0, 0.0]}
    for s in (-1, 1):
        tot = 0.0; acc = [0.0, 0.0, 0.0]
        for name, wt in w.items():
            tg = G[k][name].get(s)
            if tg is None or wt <= 1e-3: continue
            tg = list(tg)
            if name == 'write': tg[0] += .02 * math.sin(t * 19); tg[2] += .012 * math.sin(t * 27)
            if name in ('explain', 'explain2'):
                tg[2] += .04 * math.sin(t * 3.1 + s) + .5 * nods(k, t); tg[0] += .03 * math.sin(t * 2.3)
            a = ik(k, s, tuple(round(x, 2) for x in tg))
            for j in range(3): acc[j] += a[j] * wt
            tot += wt
        if tot > 1: acc = [x / tot for x in acc]
        out[s] = acc
    return out
# ---------- head ----------
POSE = {'suspicious': (-.06, -.09), 'hopeful': (.05, .07), 'curious': (.03, .07), 'warm': (0, .05), 'gentle': (.02, .07), 'reassuring': (.02, .05),
        'friendly': (0, .04), 'disappointed': (.1, -.03), 'quietly': (.08, .03), 'dry': (0, -.04), 'deadpan': (0, 0), 'flat': (0, 0), 'matter': (-.02, 0), 'playful': (0, .08),
        'hesitant': (.05, .06), 'alarmed': (-.08, 0), 'deflated': (.13, .02), 'whisper': (.05, 0)}
def head_target(k, t):
    yaw = .30 if k == 'C' else -.32; pitch = 0.0; tilt = 0.0
    l = cur_line(k, t)
    if l:
        w = win(t, l['s'], l['s'] + l['d'], .25, .45); p, tl = POSE.get(l['tag'], (0, 0)); pitch += p * w; tilt += tl * w
        if l['q']: qw = win(t, l['s'] + l['d'] * .45, l['s'] + l['d'] + .3, .3, .4); tilt += .13 * qw * (1 if k == 'C' else -1); pitch -= .04 * qw
    pitch += nods(k, t)
    J = jump(t, .2); pitch -= .14 * J
    gad = win(t, POP + .1, e_('A03') - .3, .25, .4)          # both look at the gadget on the couch
    if k == 'C':
        yaw += (.75 - yaw) * gad; pitch += .16 * gad
        pk = max(during(t, 'A09', 0, .85), during(t, 'A17', 0, 1.1), during(t, 'A18', 0, 1.0))   # looks down at the pocket
        yaw += (-.12 - yaw) * pk; pitch += .42 * pk
        hd = win(t, e_('A09'), e_('A11') + .05, .3, .2)    # looks at the gadget in his hand
        yaw += (-.07 - yaw) * hd; pitch += .1 * hd
        tilt += .04 * math.sin(t * .7 + 2)
    else:
        yaw += (-.2 - yaw) * gad; pitch += .12 * gad
        pk = max(during(t, 'A09', .2, 1.0), during(t, 'A18', .1, 1.0))
        pitch += .12 * pk; yaw -= .05 * pk
        sg = win(t, SIGH0 + .1, s_('A19') - .1, .35, .35)
        pitch += .26 * sg
        yaw += .11 * math.sin((t - (SIGH0 + .3)) * 2 * math.pi / .55) * win(t, SIGH0 + .3, SIGH0 + 1.0, .2, .25)
        pitch += .06 * during(t, 'A19', 0, 1.2)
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
BLINKS['T'] += [SIGH0 + .2, s_('A19') - .05]
def blink(k, t):
    for b in BLINKS[k]:
        if b <= t <= b + .16: return 1 - abs((t - b) / .08 - 1)
    return 0.0
FACE = {'hesitant': (1.0, .45, .8), 'whisper': (.8, .35, .3), 'excited': (1, 0, 0), 'flat': (.78, -.2, 0), 'deadpan': (.66, -.3, 0), 'dry': (.75, -.2, -.3), 'suspicious': (.55, -.4, -.9), 'hopeful': (1.1, .8, .3), 'curious': (1.05, .6, .2),
        'nervous': (1.12, .7, .9), 'alarmed': (1.22, 1.0, .6), 'deflated': (.66, -.1, .9), 'disappointed': (.48, -.4, .85), 'warm': (.95, .2, .2), 'friendly': (1.0, .35, .1),
        'gentle': (.92, .2, .4), 'reassuring': (.95, .3, .3), 'playful': (1.0, .55, 0), 'quietly': (.85, .1, .5), 'matter': (.82, .1, 0)}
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
    if J > 0: acc = [acc[0] * (1 - J) + 1.28 * J, acc[1] * (1 - J) + 1.1 * J, acc[2] * (1 - J) + .5 * J]; tot = max(tot, J) if tot >= 1 else tot + J * (1 - tot)
    if k == 'T':
        sg = win(t, SIGH0, s_('A19'), .2, .2)        # eyes nearly closed through the sigh
        if sg > 0: acc = [acc[0] * (1 - sg) + .35 * sg, acc[1] * (1 - sg) - .3 * sg, acc[2] * (1 - sg) + .7 * sg]; tot = max(tot, sg)
    if tot < 1: acc = [acc[j] + base[j] * (1 - tot) for j in range(3)]
    else: acc = [a / tot for a in acc]
    return acc
def lip(i, t):
    L = LIPS.get(i); k = int((t - L['s']) * 30)
    return L['e'][k] if 0 <= k < len(L['e']) else 0.0
SPK = {k: [l['id'] for l in LINES if l['spk'] == k] for k in 'TCB'}
def talk(k, t): return min(1.0, sum(lip(i, t) for i in SPK[k]))
def speaking(k, t): return any(l['spk'] == k and l['s'] - .05 <= t <= l['s'] + l['d'] + .05 for l in LINES)
def chew(t): return 0.0
# ---------- props ----------
PROPS_T = [bpy.data.objects[n] for n in ['T_pad', 'T_padback', 'T_pen'] + [f'T_padline{i}' for i in range(4)]]
BAG = [bpy.data.objects['C_bag'], bpy.data.objects['C_bagband']]; CHIP = bpy.data.objects['C_chip']; PHONE = [bpy.data.objects['C_phone'], bpy.data.objects['C_screen']]
# ---------- the chatbot gadget ----------
SHELL = mat('botshell', '#eef1f6', .3, coat=.7); SCR = emis('botscr', '#18234a', 1.2); GLOW = emis('botglow', '#62e6ff', 7.0); BLUSH = emis('botblush', '#ff8fb8', 2.5)
def build_bot(pre, c, sc, parent, hand=False):
    x, y, z = c; O = {}
    O['body'] = rbox(pre + 'body', (.15 * sc, .06 * sc, .23 * sc), (x, y, z), SHELL, bev=.04 * sc, parent=parent, subsurf=1)
    O['scr'] = rbox(pre + 'scr', (.122 * sc, .008 * sc, .17 * sc), (x, y - .03 * sc, z + .005 * sc), SCR, bev=.02 * sc, parent=parent)
    yy = y - .036 * sc
    O['eyes'] = [ell(pre + f'eye{s}', .019 * sc, (x + s * .031 * sc, yy, z + .03 * sc), GLOW, scale=(.8, .4, 1.15), parent=parent, seg=16) for s in (-1, 1)]
    O['mouth'] = ell(pre + 'mouth', .03 * sc, (x, yy, z - .035 * sc), GLOW, scale=(1.2, .4, .5), parent=parent, seg=16)
    O['blush'] = [ell(pre + f'blush{s}', .011 * sc, (x + s * .05 * sc, yy, z - .012 * sc), BLUSH, scale=(1.3, .4, .7), parent=parent, seg=12) for s in (-1, 1)]
    O['ant'] = capsule(pre + 'ant', (x, y, z + .11 * sc), (x, y, z + .155 * sc), .005 * sc, SHELL, parent)
    O['bulb'] = ell(pre + 'bulb', .014 * sc, (x, y, z + .162 * sc), GLOW, parent=parent, seg=12)
    O['all'] = [O['body'], O['scr'], O['mouth'], O['ant'], O['bulb']] + O['eyes'] + O['blush']
    if hand:
        for o in O['all']: prop_on('C', -1, o)
    return O
SEAT = build_bot('B_', (.72, -.12, .68 + .118), 1.0, COUCH)
for o in SEAT['all']: o.rotation_euler = (0, 0, 0)
HAND = build_bot('BH_', (-.15, -.37, .74), .72, None, hand=True)
POCKET = ell('B_pocket', .045, (-.12, -.2, .665), emis('pocketglow', '#62e6ff', 4.0), scale=(1.4, 1.0, .22), parent=CL, seg=16)
def _light(name, energy, parent, loc):
    l = bpy.data.lights.new(name, 'POINT'); l.energy = energy; l.color = (.4, .9, 1.0); l.shadow_soft_size = .05
    o = bpy.data.objects.new(name, l); C.objects.link(o); o.parent = parent; o.location = loc; return o
SEATL = _light('B_seatlight', 5, COUCH, (.72, -.34, .86)); POCKL = _light('B_pocklight', 3, CL, (-.12, -.26, .72))
bpy.context.view_layer.update()
GADW = SEAT['body'].matrix_world.translation.copy()
BOT_MOUTH = {k: (v['mouth'], v['mouth'].scale[2]) for k, v in (('S', SEAT), ('H', HAND))}
SEAT_Z0 = {o: o.location[2] for o in SEAT['all']}
PGLOW = POCKET.active_material.node_tree.nodes['Emission'].inputs['Strength']
PSC = POCKET.scale.copy()
T_POCKET = s_('A04', .35)   # off-camera swap: seat -> pocket (we are on Sam's close-up)
T_OUT0, T_OUT1 = e_('A09') + .02, e_('A11') + .12
def bot_talk(t): return min(1.0, sum(lip(i, t) for i in SPK['B'])) if any(l['spk'] == 'B' and l['s'] - .05 <= t <= l['s'] + l['d'] + .05 for l in LINES) else 0.0
def props(t):
    for o in BAG + PHONE + [CHIP]: o.hide_render = True
    a = bot_talk(t)
    on_seat = POP <= t < T_POCKET; in_hand = T_OUT0 <= t < T_OUT1; in_pocket = t >= T_POCKET and not in_hand
    pop_k = clamp((t - POP) / .22); sc = (1.18 * math.sin(pop_k * math.pi * .78) / math.sin(math.pi * .78)) if pop_k < 1 else 1.0
    for o in SEAT['all']: o.hide_render = not on_seat
    SEATL.hide_render = not on_seat
    bob = .012 * a + .006 * math.sin(t * 5)
    for o in SEAT['all']: o.location[2] = SEAT_Z0[o] + bob
    SEAT['body'].scale = (sc, sc, sc * (1 + .05 * a))
    for o in HAND['all']: o.hide_render = not in_hand
    POCKET.hide_render = not in_pocket; POCKL.hide_render = not in_pocket
    PGLOW.default_value = 6.0 + 12.0 * a + .8 * math.sin(t * 3); POCKL.data.energy = 4 + 12 * a
    POCKET.scale = (PSC[0] * (1 + .25 * a), PSC[1] * (1 + .25 * a), PSC[2])
    for key, (mo, z0) in BOT_MOUTH.items(): mo.scale[2] = z0 * (.35 + 1.6 * a)
# ---------- cameras (portrait) ----------
def headpos(k): return CHR[k]['head'].matrix_world.translation.copy()
HC0 = headpos('C'); HT0 = headpos('T')
FWD = {k: (CHR[k]['root'].matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized() for k in 'TC'}
COUCH_FWD = (COUCH.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
def shot(name, k):
    if name == 'WIDE': return Vector((0, -5.4, 1.75)), Vector((0, 2.0, 1.72)), 30, .45
    if name == 'BOARD': return Vector((0, -2.5, BZ)), Vector((0, WALL_Y, BZ)), 30, .35
    if name == 'TWO': return Vector((0, -3.6, 1.5)), Vector((0, 1.2, 1.25)), 30, .25
    if name == 'GAD':
        p = GADW + COUCH_FWD * 1.05 + Vector((.18, 0, .16)); return p, GADW + Vector((0, 0, .03)), 45, .12
    h, kk, sx = (HC0, 'C', .35) if name == 'CUC' else (HT0, 'T', -.35)
    p = h + FWD[kk] * 2.3 + Vector((sx, 0, .02)); return p, h + Vector((0, 0, -.1)), 42, .2
def c(i, f=0.0, lead=.12): return s_(i, f) - lead
CUTS = [(0, 'TWO'), (c('A01'), 'CUT'), (POP, 'TWO'), (s_('A02', .42), 'GAD'), (c('A03'), 'CUT'), (c('A04'), 'CUC'), (c('A05'), 'TWO'),
        (e_('A05') - 1.0, 'BOARD'), (s_('A06') + 2.3, 'CUT'), (s_('A06', .6), 'TWO'), (c('A07'), 'CUT'),
        (c('A08'), 'BOARD'), (s_('A08') + 2.2, 'TWO'), (e_('A09') + .02, 'CUC'), (c('A12'), 'CUT'),
        (c('A13'), 'BOARD'), (s_('A13') + 2.4, 'CUT'), (c('A14'), 'BOARD'), (s_('A14') + 2.4, 'TWO'),
        (c('A15'), 'CUC'), (c('A16'), 'CUT'), (c('A17'), 'CUC'), (c('A18'), 'TWO'), (SIGH0 - .1, 'CUT')]
def shot_at(t):
    i = 0
    while i < len(CUTS) - 1 and t >= CUTS[i + 1][0]: i += 1
    t0, name = CUTS[i]; t1 = CUTS[i + 1][0] if i < len(CUTS) - 1 else TOTAL
    return name, t0, t1
def cam_at(t):
    name, t0, t1 = shot_at(t); k = (t - t0) / max(.1, t1 - t0)
    p, tg, lens, push = shot(name, k); d = (tg - p).normalized(); kk = eio(k)
    return name, p + d * push * kk, tg, lens
BIMG = [im for im in bpy.data.images if im.filepath and os.path.basename(im.filepath) == os.path.basename(os.environ['BOARD_PNG'])][0]
def pose(t):
    props(t)
    for k in 'TC':
        r = CHR[k]['root']; r.scale = (1, 1, 1 + .007 * math.sin(t * 2 * math.pi / 4.2 + (k == 'T')) + .035 * jump(t, .12))
        yaw, pitch, tilt = [smooth(lambda x, j=j: head_target(k, x)[j], t) for j in range(3)]
        CHR[k]['head'].rotation_euler = (pitch, tilt, yaw)
        A = [arm_angles(k, t - .08 * j) for j in range(3)]
        lift = .02 * jump(t, .2)
        if k == 'T': lift += .03 * math.sin(clamp((t - SIGH0) / .5) * math.pi / 2) * (1 - eio((t - (SIGH0 + .5)) / .5)) - .012 * win(t, SIGH0 + .7, s_('A19') + .4, .3, .5)
        for s in (-1, 1):
            sx, sz, ex = [sum(a[s][j] for a in A) / 3 for j in range(3)]
            CHR[k][f'sh{s}'].rotation_euler = (sx, 0, sz * s); CHR[k][f'el{s}'].rotation_euler = (ex, 0, 0)
            CHR[k][f'sh{s}'].location = SH0[k][s] + Vector((0, 0, lift))
        a = talk(k, t) if speaking(k, t) else 0.0
        if k == 'C': a = max(a, chew(t) * .6)
        op = a > .12
        for o, z0 in zip(MO[k], MZ[k]): o.hide_render = not op; o.scale[2] = z0 * (.55 + .7 * a)
        MC[k].hide_render = op
        sad = win(t, SIGH0, e_('A19') + .6, .3, .4) if k == 'T' else max(during(t, 'A04', 0, 1.0) * .75, during(t, 'A10', 0, 1.0) * .55)
        MC[k].scale[2] = MCZ[k] * (1 - 1.3 * sad)
        lid, braise, bang = face(k, t); bl = blink(k, t)
        for e, z0 in zip(EYES[k], EZ[k]): e.scale[2] = z0 * max(.08, min(1.25, lid) * (1 - bl))
        for g in GLINT[k]: g.hide_render = bl > .5 or lid < .4
        for j, b in enumerate(BROWS[k]):
            sgn = -1 if j == 0 else 1
            b.location[2] = BZ0[k][j] + .012 * braise; b.rotation_euler[1] = BR0[k][j] + sgn * .2 * bang
    name, p, tg, lens = cam_at(t); look(cam, p, tg); cam_d.lens = lens; cam_d.dof.use_dof = False
    return name
FR = [int(x) for x in os.environ['FRAMES'].split(',')] if os.environ.get('FRAMES') else range(int(os.environ.get('START', '0')), int(os.environ.get('END', str(N))))
BTEX = [n for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image == BIMG]
BDIR = os.path.join(OUTDIR, 'bframes'); os.makedirs(BDIR, exist_ok=True)
MANAGED = set(o for k in MO for o in MO[k]) | set(MC.values()) | set(o for k in GLINT for o in GLINT[k]) | set(PROPS_T + BAG + PHONE + [CHIP] + HAND['all'] + [POCKET, POCKL])
CHAR_OBJS = [o for k in CHR for o in [CHR[k]['root']] + list(CHR[k]['root'].children_recursive)]
BASE_HIDE = {o: o.hide_render for o in CHAR_OBJS}
last_board = None; cur_img = BIMG
for f in FR:
    t = f / FPS; t0 = time.time()
    bp = os.path.join(BDIR, f'b_{f:05d}.png'); board.draw(t, LN, bp); sig = open(bp, 'rb').read()
    if sig != last_board:
        old = cur_img; cur_img = bpy.data.images.load(bp, check_existing=False)
        for n in BTEX: n.image = cur_img
        if old is not BIMG and old.users == 0: bpy.data.images.remove(old)
        last_board = sig
    name = pose(t); hide = name == 'BOARD'
    for o in CHAR_OBJS:
        if o in MANAGED:
            if hide: o.hide_render = True
        else: o.hide_render = True if hide else BASE_HIDE[o]
    bpy.context.view_layer.update()
    if not os.environ.get('DRY'): S.render.filepath = f'{OUTDIR}/f_{f:05d}.png'; bpy.ops.render.render(write_still=True)
    print(f'FRAME {f} {name} {time.time() - t0:.2f}s', flush=True)
print('ANIM_DONE', flush=True)
