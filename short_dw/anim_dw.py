"""Short: animate + render frames (portrait). env: SCALE, SAMPLES, FPS, START, END, FRAMES, OUTDIR, ENGINE, GPU_INDEX, DRY"""
import os, sys, json, math, random, time
HERE = os.path.dirname(os.path.abspath(__file__))
SCALE = os.environ.get('SCALE', '.5'); SAMPLES = os.environ.get('SAMPLES', '8')
os.environ['NORENDER'] = '1'; os.environ.pop('LANDSCAPE', None)
os.environ.setdefault('BOARD_PNG', os.path.join(HERE, 'board.png'))
for k, v in {'TOP_T': '#a58cc4', 'TOPD_T': '#8670a6', 'PANTS_T': '#4f5a6b', 'TOP_C': '#a8402f', 'TOPD_C': '#863224', 'PANTS_C': '#3d4046'}.items(): os.environ.setdefault(k, v)
sys.path.insert(0, HERE)
import board_dw as board, props_dw as propspg
fp = os.path.join(HERE, 'PatrickHand-Regular.ttf')
if os.path.exists(fp): board.FONT = fp
TLJ = json.load(open(os.path.join(HERE, 'tl_dw.json'))); LIPS = json.load(open(os.path.join(HERE, 'lips_dw.json')))
LINES = TLJ['lines']; LN = {l['id']: l for l in LINES}; TOTAL = TLJ['total']; EV = TLJ['events']; SIGH0, SIGH1 = EV['sigh']; SLAP = EV['slap']
board.draw(0.0, LN, os.environ['BOARD_PNG'])
REF_PNG = os.path.join(HERE, f'ref_{os.getpid()}.png'); propspg.sheet(REF_PNG)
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
NODAMP = {'annoyed': .6, 'suspicious': .5, 'deflated': .5, 'deadpan': .3, 'flat': .45, 'matter': .6, 'dry': .5, 'disappointed': .35, 'quietly': .5, 'thinking': .5}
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
# ---------- key times (Do All the Work, 1:07 cut) ----------
GYM = [(24.6, 37.42), (51.9, 61.02)]
GRID = (15.42, 24.6)                                   # 2D graphic goes over these frames in post
def gym_at(t):
    for a, b in GYM:
        if a <= t < b: return (a, b)
    return None
REP = lambda t: .5 - .5 * math.cos(2 * math.pi * (t - 24.6) / 2.0)        # bench reps: 0 = bar up, 1 = bar down
def bar_h(t):
    """height of the bar above the stage floor (gym only)"""
    if 24.6 <= t < 37.42:
        h = 1.24 - .28 * REP(t) * (1 - win(t, 30.75, 32.6, .15, .45))
        h -= .25 * win(t, 30.75, 31.3, .12, .3) * (1 - win(t, 31.25, 32.8, .1, .4))   # the bar drops...
        h += .02 * math.sin(t * 31) * win(t, 32.9, 35.5, .3, .2)                        # wobbling form
        return h
    if 51.9 <= t < 61.02:                                # the last heavy rep
        k = clamp((t - 53.3) / 4.8); return .98 + .26 * eio(k) + .012 * math.sin(t * 27) * (1 - k) * (k > 0)
    return 1.2
# ---------- arms ----------
G = {'C': {'hands_lap': {-1: (-.05, -.38, .74), 1: (.07, -.38, .74)}, 'cross': {-1: (.12, -.3, .93), 1: (-.1, -.3, .95)},
           'slam': {1: (.17, -.62, .62)}, 'point': {1: (.36, -.62, 1.22)}, 'palm': {1: (.2, -.56, .88)}, 'shrug': {-1: (-.3, -.36, .86), 1: (.3, -.36, .86)},
           'bar': {-1: None, 1: None}},
     'T': {'explain': {-1: (-.2, -.5, .86)}, 'explain2': {1: (.2, -.48, .86)}, 'toC': {-1: (-.34, -.5, .95)}, 'finger': {-1: (-.18, -.42, 1.28)},
           'paper': {-1: (-.08, -.46, .98), 1: (.1, -.46, .98)}, 'clap': {-1: (-.05, -.42, 1.0), 1: (.05, -.42, 1.0)},
           'hands_off': {-1: (-.34, -.22, 1.2), 1: (.34, -.22, 1.2)}, 'tap': {1: (.08, -.5, .75)}, 'mirror': {-1: (-.52, -.25, 1.15)},
           'spot': {-1: None, 1: None}, 'whistle': {-1: (-.02, -.22, 1.38)}, 'hips': {-1: (-.3, -.02, .72), 1: (.3, -.02, .72)}}}
def bar_local(k, s, t):
    h = bar_h(t)
    if k == 'C': return (s * .28, -(h - .64), 1.15)             # client lying: world (x, 1.15, h) -> local
    return (s * .2, 1.15 - 1.72, h - .35)                        # therapist standing at y 1.72
def gestures(k, t):
    w = {}
    def add(n, v):
        if v > w.get(n, 0): w[n] = v
    gy = gym_at(t)
    if k == 'C':
        if gy: add('bar', 1.0); return w
        add('slam', win(t, -1, .55, .1, .45)); add('cross', win(t, 2.15, 7.6, .35, .4)); add('hands_lap', win(t, 8.5, 11.0, .3, .4))
        add('shrug', during(t, 'W02', 0, 1.0) * .8)
        fi = win(t, 43.62, 46.3, .08, .9); add('point', fi)
        add('hands_lap', max(during(t, 'W06', 0, 1.0), win(t, 46.6, 51.8, .4, .4)))
        add('palm', during(t, 'W10', .15, 1.2))
    else:
        if gy:
            a, b = gy
            if a < 30:
                add('hands_off', win(t, 24.4, 28.6, .3, .3)); add('tap', win(t, 28.6, 29.5, .2, .2)); add('mirror', win(t, 29.2, 30.75, .25, .2))
                add('spot', win(t, 30.85, 33.0, .1, .4)); add('whistle', win(t, 34.9, 37.5, .3, .3)); add('hips', win(t, 33.0, 34.9, .3, .3))
            else:
                add('spot', 1.0)
            return w
        add('paper', win(t, 4.45, 6.0, .25, .3)); add('clap', win(t, 6.0, 7.6, .2, .3)); add('finger', win(t, 12.9, 15.3, .3, .3))
        for i in ('W04', 'W06', 'W09'): add('explain', during(t, i, .05, .92) * .9)
        add('explain2', during(t, 'W09', .3, .9) * .8); add('toC', max(during(t, 'W03', 0, 1.0), during(t, 'W06', .6, 1.0)))
    return w
def arm_angles(k, t):
    w = gestures(k, t); out = {-1: [0.0, 0.0, 0.0], 1: [0.0, 0.0, 0.0]}
    for s in (-1, 1):
        tot = 0.0; acc = [0.0, 0.0, 0.0]
        for name, wt in w.items():
            tg = G[k][name].get(s)
            if name in ('bar', 'spot'): tg = bar_local(k, s, t)
            if tg is None or wt <= 1e-3: continue
            tg = list(tg)
            if name in ('explain', 'explain2'): tg[2] += .04 * math.sin(t * 3.1 + s) + .5 * nods(k, t); tg[0] += .03 * math.sin(t * 2.3)
            if name == 'clap': tg[0] += s * .05 * (.5 + .5 * math.sin(t * 22))
            if name == 'bar' and win(t, 32.9, 35.5, .3, .2) > 0: tg[0] += s * .05 * math.sin(t * 19) * win(t, 32.9, 35.5, .3, .2)   # elbows flare
            if name == 'spot': tg[2] -= .03; tg[1] += .02
            a = ik(k, s, tuple(round(x, 2) for x in tg))
            for j in range(3): acc[j] += a[j] * wt
            tot += wt
        if tot > 1: acc = [x / tot for x in acc]
        out[s] = acc
    return out
# ---------- head ----------
POSE = {'warm': (0, .05), 'gentle': (.02, .07), 'friendly': (0, .04), 'disappointed': (.1, -.03), 'matter': (-.02, 0), 'playful': (0, .08),
        'annoyed': (-.03, -.04), 'suspicious': (-.06, -.09), 'offended': (-.06, -.05), 'thinking': (.06, .06), 'hopeful': (.05, .07)}
def head_target(k, t):
    gy = gym_at(t)
    if gy:
        if k == 'C':
            strain = win(t, 53.3, 57.6, .4, .3); proud = win(t, 58.2, 61.2, .3, .3)
            return .06 * math.sin(t * 1.3), .05 + .06 * strain - .15 * proud + .05 * win(t, 35.6, 37.4, .05, .3), .04 * math.sin(t * 9) * strain
        mir = win(t, 29.1, 30.75, .25, .25)
        return -.55 * mir, .38 * (1 - mir) - .05 * win(t, 34.9, 37.4, .3, .3) + .03 * math.sin(t * 1.1), .04
    yaw = .30 if k == 'C' else -.32; pitch = 0.0; tilt = 0.0
    l = cur_line(k, t)
    if l:
        w = win(t, l['s'], l['s'] + l['d'], .25, .45); p, tl = POSE.get(l['tag'], (0, 0)); pitch += p * w; tilt += tl * w
        if l['q']: qw = win(t, l['s'] + l['d'] * .45, l['s'] + l['d'] + .3, .3, .4); tilt += .13 * qw * (1 if k == 'C' else -1); pitch -= .04 * qw
    pitch += nods(k, t)
    if k == 'C':
        sl = win(t, -1, .7, .1, .4); yaw += (-.1 - yaw) * sl; pitch += .25 * sl          # looking down at the slammed sheet
        sh = win(t, 37.6, 43.4, .5, .3); yaw += -.25 * sh * (.6 + .4 * math.sin(t * .9)); pitch += .1 * sh   # avoids eye contact
        oh = win(t, 46.6, 47.6, .1, .4); pitch += .12 * oh
        tilt += .04 * math.sin(t * .7 + 2)
    else:
        rd = win(t, 4.5, 5.9, .25, .3); pitch += .3 * rd; yaw += .12 * rd                 # reads the sheet
        sg = win(t, SIGH0 + .1, s_('W11') - .1, .35, .35); pitch += .26 * sg
        yaw += .11 * math.sin((t - (SIGH0 + .1)) * 2 * math.pi / .55) * win(t, SIGH0 + .1, SIGH0 + .75, .15, .2)
        pitch += .06 * during(t, 'W11', 0, 1.2); tilt += .05 * math.sin(t * .6)
        J = win(t, SLAP + .05, SLAP + .25, .05, .4); pitch -= .12 * J                       # startled by the slam
    return yaw, pitch, tilt
def smooth(f, t, w=.24, n=5): return sum(f(t - w * j / (n - 1)) for j in range(n)) / n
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
BLINKS['T'] += [SIGH0 + .2, s_('W11') - .05]
def blink(k, t):
    for b in BLINKS[k]:
        if b <= t <= b + .16: return 1 - abs((t - b) / .08 - 1)
    return 0.0
FACE = {'warm': (.95, .2, .2), 'friendly': (1.0, .35, .1), 'gentle': (.92, .2, .4), 'playful': (1.0, .55, 0), 'matter': (.82, .1, 0), 'disappointed': (.48, -.4, .85),
        'annoyed': (.74, -.35, -.75), 'suspicious': (.55, -.4, -.9), 'offended': (1.15, .5, -.7), 'thinking': (.82, .25, .35), 'hopeful': (1.1, .8, .3)}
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
    if k == 'T':
        sg = win(t, SIGH0, s_('W11'), .2, .2)
        if sg > 0: acc = [acc[0] * (1 - sg) + .35 * sg, acc[1] * (1 - sg) - .3 * sg, acc[2] * (1 - sg) + .7 * sg]; tot = max(tot, sg)
        J = win(t, SLAP + .05, SLAP + .3, .05, .4)
        if J > 0: acc = [acc[0] * (1 - J) + 1.25 * J, acc[1] * (1 - J) + 1.0 * J, acc[2] * (1 - J) + .4 * J]; tot = max(tot, J)
    if tot < 1: acc = [acc[j] + base[j] * (1 - tot) for j in range(3)]
    else: acc = [a / tot for a in acc]
    gy = gym_at(t)
    if k == 'C':
        fz = win(t, 44.55, 46.6, .05, .3)                                          # frozen mid-point, eyes wide
        acc = [acc[0] * (1 - fz) + 1.2 * fz, acc[1] * (1 - fz) + .7 * fz, acc[2] * (1 - fz)]
        if gy:
            st = win(t, 53.3, 57.8, .3, .3) + .6 * win(t, 32.9, 35.5, .3, .2); pr = win(t, 58.2, 61.5, .3, .3); wh = win(t, 35.6, 37.4, .05, .3)
            return [.95 - .35 * st + .15 * pr + .3 * wh, .1 + .6 * st + .5 * pr + .6 * wh, .8 * st]
    if k == 'T' and gy:
        return [.9 + .2 * win(t, 30.85, 31.8, .1, .3), .3 + .5 * win(t, 30.85, 31.8, .1, .3), 0]
    return acc
# ---------- room props: the sheet ----------
def img_mat(name, path, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    im = nt.nodes.new('ShaderNodeTexImage'); im.image = bpy.data.images.load(path, check_existing=False); im.interpolation = 'Cubic'
    nt.links.new(im.outputs['Color'], b.inputs['Base Color']); nt.links.new(im.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = strength
    b.inputs['Roughness'].default_value = .9; return m
def quad(name, w, h, m, parent=None, flat=True):
    """flat=True: lies in XY (faces +z); otherwise stands in XZ (faces -y)"""
    v = [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)] if flat else [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], [(0, 1, 2, 3)]); uv = me.uv_layers.new()
    for li, (u, vv) in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]): uv.data[li].uv = (u, vv)
    me.materials.append(m); ob = bpy.data.objects.new(name, me); C.objects.link(ob)
    if parent: ob.parent = parent
    return ob
REFM = img_mat('sheetm', REF_PNG, .12)
M_CL = CL.matrix_world.copy()
CT = Vector((0, .55, .47)); SAMW = M_CL.translation.copy(); dirS = (Vector((SAMW.x, SAMW.y, 0)) - Vector((CT.x, CT.y, 0))).normalized()
P_PAPER = CT + dirS * .26 + Vector((0, 0, .003))
PAPER_T = quad('sheet_table', .21, .27, REFM); PAPER_T.location = P_PAPER; PAPER_T.rotation_euler = (0, 0, math.atan2(dirS.y, dirS.x) - math.pi / 2)
PAPER_H = quad('sheet_hand', .21, .27, REFM, flat=False); PAPER_H.location = (-.1, -.42, .8); PAPER_H.rotation_euler = (math.radians(-15), 0, 0); prop_on('T', -1, PAPER_H)
PAPER_H.location = Vector(PAPER_H.location) + Vector((0, 0, 0)); PH0 = PAPER_H.location.copy()
for _n in ('tissue', 'tissue_puff'): bpy.data.objects[_n].hide_render = True
_r0 = CL.rotation_euler.copy(); _l0 = CL.location.copy()
CL.rotation_euler = (_r0[0] + .32, _r0[1], _r0[2]); CL.location = _l0 + Vector((0, -.12 * .32, 0)); bpy.context.view_layer.update()
_loc = CL.matrix_world.inverted() @ (P_PAPER + Vector((0, 0, .06))); G['C']['slam'] = {1: tuple(_loc)}
CL.rotation_euler = _r0; CL.location = _l0; bpy.context.view_layer.update(); print('slam target', tuple(round(x, 2) for x in _loc))
MUG = [bpy.data.objects[n] for n in ('mug', 'mug_h', 'tea')]; MUG0 = {o: o.location.copy() for o in MUG}
def paper_pose(t):
    pick = t >= 4.95 and not gym_at(t)
    PAPER_T.hide_render = pick or bool(gym_at(t)); PAPER_H.hide_render = not (4.95 <= t < 6.05)
    land = math.exp(-max(0, t - SLAP) / .08) * (t >= SLAP)
    PAPER_T.location = P_PAPER + Vector((0, 0, .02 * land * math.sin((t - SLAP) * 60)))
    hop = max(0.0, math.sin(clamp((t - SLAP) / .28) * math.pi)) * .035
    for o in MUG: o.location = MUG0[o] + Vector((0, 0, hop))
    for o in MUG: o.rotation_euler = (0, .2 * hop / .035 * math.sin((t - SLAP) * 30), 0) if t < SLAP + .3 else (0, 0, 0)
# ---------- the imagination stage, dressed as a gym (reusable) ----------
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
setlin(CB.inputs['Base Color'], '#6b5b8c'); setlin(CB.inputs['Emission Color'], '#6b5b8c')
def slight(name, loc, tgt, size, energy, color):
    l = bpy.data.lights.new(name, 'AREA'); l.size = size; l.energy = energy; l.color = color
    o = bpy.data.objects.new(name, l); C.objects.link(o); o.location = SC_ + Vector(loc)
    o.rotation_euler = (SC_ + Vector(tgt) - o.location).to_track_quat('-Z', 'Y').to_euler(); return o
GL = [slight('g_key', (-1.8, -1.2, 3.4), (0, .9, .8), 2.2, 520, (1, .93, .84)), slight('g_fill', (2.2, -.6, 2.0), (0, .9, .8), 1.6, 160, (1, 1, 1)),
      slight('g_rim', (.5, 3.0, 3.0), (0, 1.2, 1.0), 1.4, 380, (1, .72, .45)), slight('g_wash', (0, .0, 5.5), (0, 4.6, 2.5), 6.0, 700, (1, .78, .55))]
RUB = mat('rubber', '#2c2f36', .85); STEEL = mat('steel', '#b9c0c8', .25, metal=1.0); BLK = mat('plate', '#1c1d22', .45); PAD = mat('pad', '#7a1f2b', .5, coat=.3)
REDP = mat('plate_red', '#c23b34', .4); MIRM = mat('mirror', '#e6edf3', .02, metal=1.0)
GYMO = []
def g(o): GYMO.append(o); return o
g(rbox('mat', (4.0, 4.2, .02), (0, .7, .01), RUB, bev=.005, parent=STG))
g(rbox('bench_pad', (.34, 1.55, .1), (0, .75, .42), PAD, bev=.03, parent=STG, subsurf=1))
g(rbox('bench_frame', (.12, 1.4, .06), (0, .75, .33), STEEL, bev=.01, parent=STG))
for y_ in (.15, 1.35):
    g(capsule(f'bench_leg{y_}', (0, y_, .33), (0, y_, .02), .035, STEEL, STG)); g(rbox(f'bench_foot{y_}', (.42, .07, .04), (0, y_, .02), STEEL, bev=.01, parent=STG))
for sx in (-.62, .62):
    g(capsule(f'rack{sx}', (sx, 1.42, .02), (sx, 1.42, 1.45), .035, STEEL, STG)); g(capsule(f'hook{sx}', (sx, 1.42, 1.3), (sx, 1.3, 1.34), .02, STEEL, STG))
    g(rbox(f'rackfoot{sx}', (.08, .6, .04), (sx, 1.42, .02), STEEL, bev=.01, parent=STG))
BAR = empty('barbell', (0, 1.15, 1.2), parent=STG); GYMO.append(BAR)
g(cyl('bar', .016, 1.9, (0, 0, 0), STEEL, parent=BAR, rot=(0, 90, 0)))
for sx in (-1, 1):
    g(cyl(f'plate{sx}', .2, .05, (sx * .72, 0, 0), REDP, parent=BAR, rot=(0, 90, 0), bev=.008)); g(cyl(f'plate2{sx}', .16, .04, (sx * .77, 0, 0), BLK, parent=BAR, rot=(0, 90, 0), bev=.006))
    g(cyl(f'collar{sx}', .03, .04, (sx * .66, 0, 0), STEEL, parent=BAR, rot=(0, 90, 0)))
g(rbox('mirror_frame', (.08, 2.6, 1.9), (2.05, 1.4, 1.25), BLK, bev=.01, parent=STG)); m_ = g(rbox('mirror', (.02, 2.45, 1.75), (2.0, 1.4, 1.25), MIRM, bev=.002, parent=STG))
g(rbox('db_rack', (.5, 1.4, .06), (-1.9, 1.9, .55), STEEL, bev=.01, parent=STG))
for i in range(5):
    y_ = 1.35 + i * .27
    for sx in (-.08, .08): g(cyl(f'db{i}{sx}', .05 + i * .006, .06, (-1.9 + sx, y_, .64), BLK, parent=STG, rot=(0, 90, 0), bev=.006))
    g(cyl(f'dbh{i}', .012, .16, (-1.9, y_, .64), STEEL, parent=STG, rot=(0, 90, 0)))
for sx in (-1.9, -1.6): g(capsule(f'dbleg{sx}', (sx + .25 * (sx > -1.8), 1.3, .55), (sx + .25 * (sx > -1.8), 1.3, 0), .02, STEEL, STG))
WH = g(cyl('whistle', .013, .05, (-.16 * .86, -.3, .66), mat('whistlem', '#e8c94a', .3, metal=.6), rot=(0, 90, 0))); prop_on('T', -1, WH)
STAGE_OBJS = [CYC] + GL + [o for o in GYMO if o is not WH]
# ---------- putting the characters on the stage ----------
CL0 = (CL.parent, CL.location.copy(), Vector(CL.rotation_euler)); TH0 = (TH.parent, TH.location.copy(), Vector(TH.rotation_euler))
def place(t):
    gy = gym_at(t)
    for o in STAGE_OBJS: o.hide_render = not gy
    WH.hide_render = not gy
    hipC = [CHR['C'][f'hip{s}'] for s in (-1, 1)]; knC = [CHR['C'][f'knee{s}'] for s in (-1, 1)]
    hipT = [CHR['T'][f'hip{s}'] for s in (-1, 1)]; knT = [CHR['T'][f'knee{s}'] for s in (-1, 1)]
    if not gy:
        CL.parent, CL.location, CL.rotation_euler = CL0[0], CL0[1].copy(), CL0[2].copy(); TH.parent, TH.location, TH.rotation_euler = TH0[0], TH0[1].copy(), TH0[2].copy()
        for o in hipC + knC + hipT + knT: o.rotation_euler = (0, 0, 0)
        lean = .32 * win(t, -1, .6, .1, .45) + .2 * win(t, 2.1, 4.2, .3, .4) + .22 * win(t, 43.62, 46.3, .06, .9) + .12 * during(t, 'W10', .1, 1.1)
        rise = .1 * win(t, 43.62, 46.3, .06, .9)
        CL.rotation_euler = (CL0[2][0] + lean, CL0[2][1], CL0[2][2]); CL.location = CL0[1] + Vector((0, -.12 * lean, rise))
        TH.rotation_euler = (TH0[2][0] - .08 * win(t, SLAP + .03, SLAP + .3, .04, .5) + .06 * during(t, 'W01', 0, 1.0), TH0[2][1], TH0[2][2])
        return
    CL.parent = STG; CL.location = (0, 0, .64); CL.rotation_euler = (-math.pi / 2, 0, 0)
    for o in hipC: o.rotation_euler = (math.pi / 2, 0, 0)
    for o in knC: o.rotation_euler = (0, 0, 0)
    TH.parent = STG; TH.location = (0, 1.72, .35); TH.rotation_euler = (.12 * win(t, 30.85, 33, .1, .4) + .08 * (t > 51), 0, 0)
    for o in hipT: o.rotation_euler = (math.pi / 2, 0, 0)
    for o in knT: o.rotation_euler = (-math.pi / 2, 0, 0)
    BAR.location = (0, 1.15, bar_h(t)); BAR.rotation_euler = (0, .03 * math.sin(t * 19) * win(t, 32.9, 35.5, .3, .2), 0)
# ---------- cameras ----------
HC0 = CHR['C']['head'].matrix_world.translation.copy() + Vector((0, 0, .21)); HT0 = CHR['T']['head'].matrix_world.translation.copy() + Vector((0, 0, .21))
FWD = {k: (CHR[k]['root'].matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized() for k in 'TC'}
def rotz(v, a): return Matrix.Rotation(a, 3, 'Z') @ v
G0 = SC_ + Vector((0, .95, .85))                                 # the middle of the bench scene
def orbit(r, a, z, tgt): return tgt + Vector((math.sin(a) * r, -math.cos(a) * r, z - tgt.z)), tgt
def shot(name, k):
    """-> pos, target, lens (k = 0..1 progress through the shot, eased)"""
    if name == 'SLAM':
        p = P_PAPER - dirS * .5 + Vector((0, 0, .8)); return p + dirS * .06 * k, P_PAPER + dirS * .22 + Vector((0, 0, .2)), 26
    if name == 'PULL':                                           # pull back from the sheet to the two-shot
        p0 = P_PAPER - dirS * .44 + Vector((0, 0, .8)); p1 = Vector((0, -3.5, 1.45)); tg0 = P_PAPER + dirS * .22 + Vector((0, 0, .2)); tg1 = Vector((0, 1.2, 1.15))
        return p0.lerp(p1, k), tg0.lerp(tg1, k), 30
    if name == 'TWO': return Vector((0, -3.7, 1.45)) + Vector((0, .35 * k, 0)), Vector((0, 1.2, 1.15)), 30
    if name == 'TWO2': return Vector((-1.6, -3.0, 1.35)) + Vector((.3 * k, .3 * k, 0)), Vector((.25, 1.1, 1.15)), 32
    if name in ('MEDC', 'MEDT'):
        h, sx = (HC0, .45) if name == 'MEDC' else (HT0, -.45); fw = FWD['C' if name == 'MEDC' else 'T']
        return h + fw * (3.1 - .45 * k) + Vector((sx, 0, -.05)), h + Vector((0, 0, -.32)), 38
    if name == 'BOARDN':
        return Vector((-.2, -1.2, 1.55)) + Vector((.1 * k, .25 * k, 0)), Vector((.53, 1.71, 1.9)), 20
    if name == 'ZOOM':
        h = HC0; fw = FWD['C']; return h + fw * 2.4 + Vector((.3, 0, 0)), h + Vector((0, 0, -.1)), 34 + 20 * eio(k * 6)
    if name == 'FREEZE':
        h = HC0; fw = FWD['C']; return h + fw * (2.4 + 1.0 * k) + Vector((.3, 0, -.05 * k)), h + Vector((0, 0, -.1 - .15 * k)), 54 - 18 * k
    if name == 'SIGH':
        h = HT0; return h + FWD['T'] * (1.9 - .35 * k) + Vector((-.25, 0, 0)), h + Vector((0, 0, -.1)), 48
    if name == 'G_WIDE': return orbit(4.2, math.radians(-62 + 10 * k), 1.45, G0)[0], G0, 30
    if name == 'G_ORBIT': return orbit(3.0, math.radians(30 + 35 * k), 1.6, G0 + Vector((0, .2, .2)))[0], G0 + Vector((0, .2, .25)), 32
    if name == 'G_LOW': return SC_ + Vector((.75, -1.25, .3)), SC_ + Vector((0, 1.15, 1.15 - .1 * k)), 28
    if name == 'G_PUSH': return orbit(3.4 - .8 * k, math.radians(-25), 1.9, G0 + Vector((0, .2, .2)))[0], G0 + Vector((0, .2, .3)), 32
    if name == 'G_A': return orbit(3.5 - .4 * k, math.radians(-40 - 8 * k), 1.35, G0)[0], G0 + Vector((0, .1, .15)), 32
    if name == 'G_B': return orbit(3.3 - .35 * k, math.radians(58 - 6 * k), 1.45, G0)[0], G0 + Vector((0, .15, .2)), 32
    raise KeyError(name)
CUTS = [(0, 'SLAM'), (2.2, 'PULL'), (4.3, 'MEDT'), (8.0, 'MEDC'), (9.5, 'MEDT'), (11.6, 'BOARDN'), (15.42, 'GRID'),
        (24.6, 'G_WIDE'), (28.6, 'G_ORBIT'), (30.75, 'G_LOW'), (32.85, 'G_PUSH'), (37.42, 'MEDC'), (43.62, 'ZOOM'), (44.6, 'FREEZE'),
        (47.5, 'TWO'), (51.9, 'G_A'), (56.4, 'G_B'), (61.02, 'MEDC'), (64.62, 'SIGH')]
def shot_at(t):
    i = 0
    while i < len(CUTS) - 1 and t >= CUTS[i + 1][0]: i += 1
    t0, name = CUTS[i]; t1 = CUTS[i + 1][0] if i < len(CUTS) - 1 else TOTAL
    return name, t0, t1
def set_cam(t):
    name, t0, t1 = shot_at(t)
    if name == 'GRID': return name
    k = (t - t0) / max(.1, t1 - t0); ke = eio(k) if name not in ('ZOOM',) else k
    p, tg, lens = shot(name, ke)
    sh = math.exp(-max(0, t - SLAP) / .12) * (t < 1.0)                    # impact shake
    if sh > .01: p = p + Vector((.012 * math.sin(t * 90), .008 * math.cos(t * 77), .012 * math.sin(t * 83 + 1))) * sh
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
PROPS_T = [bpy.data.objects[n] for n in ['T_pad', 'T_padback', 'T_pen'] + [f'T_padline{i}' for i in range(4)]]
HIDE_ALWAYS = [bpy.data.objects[n] for n in ('C_bag', 'C_bagband', 'C_chip', 'C_phone', 'C_screen')]
def pose(t):
    for o in HIDE_ALWAYS: o.hide_render = True
    gy = gym_at(t)
    for o in PROPS_T: o.hide_render = bool(gy) or (4.4 <= t < 8.0)         # notepad down while she holds the sheet / claps
    paper_pose(t); place(t)
    for k in 'TC':
        r = CHR[k]['root']; r.scale = (1, 1, 1 + .007 * math.sin(t * 2 * math.pi / 4.2 + (k == 'T')))
        w_ = .12 if gy else .24
        yaw, pitch, tilt = [smooth(lambda x, j=j: head_target(k, x)[j], t, w_) for j in range(3)]
        CHR[k]['head'].rotation_euler = (pitch, tilt, yaw)
        A = [arm_angles(k, t - .06 * j) for j in range(3)] if not gy else [arm_angles(k, t)] * 3
        lift = 0.0
        if k == 'T': lift += .03 * math.sin(clamp((t - SIGH0) / .4) * math.pi / 2) * (1 - eio((t - (SIGH0 + .4)) / .4)) - .012 * win(t, SIGH0 + .5, s_('W11') + .4, .3, .5)
        if k == 'C': lift += .03 * win(t, -1, .45, .1, .3) + .03 * win(t, 43.62, 44.6, .05, .3)
        for s in (-1, 1):
            sx, sz, ex = [sum(a[s][j] for a in A) / 3 for j in range(3)]
            CHR[k][f'sh{s}'].rotation_euler = (sx, 0, sz * s); CHR[k][f'el{s}'].rotation_euler = (ex, 0, 0)
            CHR[k][f'sh{s}'].location = SH0[k][s] + Vector((0, 0, lift))
        a = talk(k, t) if speaking(k, t) else 0.0
        if k == 'C' and win(t, 44.55, 46.6, .02, .05) > .5: a = .55                    # mouth frozen open mid-"FI-"
        if k == 'C' and gy: a = max(a, .45 * win(t, 53.6, 57.4, .3, .3) * (.6 + .4 * math.sin(t * 6)))   # straining
        if k == 'T' and gy: a = max(a, .5 * win(t, 35.6, 37.0, .05, .2))                       # whistle
        op = a > .12
        for o, z0 in zip(MO[k], MZ[k]): o.hide_render = not op; o.scale[2] = z0 * (.55 + .7 * a)
        MC[k].hide_render = op
        sad = win(t, SIGH0, e_('W11') + .6, .3, .4) if k == 'T' else .4 * during(t, 'W06', 0, 1.0)
        MC[k].scale[2] = MCZ[k] * (1 - 1.3 * sad)
        lid, braise, bang = face(k, t); bl = blink(k, t) if win(t, 44.55, 46.6, .02, .05) < .5 or k == 'T' else 0.0
        for e, z0 in zip(EYES[k], EZ[k]): e.scale[2] = z0 * max(.08, min(1.25, lid) * (1 - bl))
        for g_ in GLINT[k]: g_.hide_render = bl > .5 or lid < .4
        for j, b in enumerate(BROWS[k]):
            sgn = -1 if j == 0 else 1
            b.location[2] = BZ0[k][j] + .012 * braise; b.rotation_euler[1] = BR0[k][j] + sgn * .2 * bang
    cam_d.dof.use_dof = False
    return set_cam(t)
FR = [int(x) for x in os.environ['FRAMES'].split(',')] if os.environ.get('FRAMES') else range(int(os.environ.get('START', '0')), int(os.environ.get('END', str(N))))
BIMG = [im for im in bpy.data.images if im.filepath and os.path.basename(im.filepath) == os.path.basename(os.environ['BOARD_PNG'])][0]
BTEX = [n for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image == BIMG]
BDIR = os.path.join(OUTDIR, 'bframes'); os.makedirs(BDIR, exist_ok=True)
last_board = None; cur_img = BIMG
for f in FR:
    t = f / FPS; tt = time.time()
    if shot_at(t)[0] == 'GRID':                                   # the 2D graphic covers these frames in post
        if not os.environ.get('DRY'):
            from PIL import Image as _I; _I.new('RGB', (int(1080 * float(SCALE)), int(1920 * float(SCALE)))).save(f'{OUTDIR}/f_{f:05d}.png')
        print(f'FRAME {f} GRID 0.00s', flush=True); continue
    bp = os.path.join(BDIR, f'b_{f:05d}.png'); board.draw(t, LN, bp); sig = open(bp, 'rb').read()
    if sig != last_board:
        old = cur_img; cur_img = bpy.data.images.load(bp, check_existing=False)
        for n in BTEX: n.image = cur_img
        if old is not BIMG and old.users == 0: bpy.data.images.remove(old)
        last_board = sig
    name = pose(t)
    bpy.context.view_layer.update()
    if not os.environ.get('DRY'): S.render.filepath = f'{OUTDIR}/f_{f:05d}.png'; bpy.ops.render.render(write_still=True)
    print(f'FRAME {f} {name} {time.time() - tt:.2f}s', flush=True)
print('ANIM_DONE', flush=True)
