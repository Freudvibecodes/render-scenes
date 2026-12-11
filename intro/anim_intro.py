"""Channel intro: animate + render frames. env: SCALE, SAMPLES, FPS, START, END, FRAMES, OUTDIR, ENGINE, GPU_INDEX"""
import os, sys, json, math, random, time
HERE = os.path.dirname(os.path.abspath(__file__))
SCALE = os.environ.get('SCALE', '.5'); SAMPLES = os.environ.get('SAMPLES', '8')
os.environ['NORENDER'] = '1'; os.environ['LANDSCAPE'] = '1'
os.environ.setdefault('BOARD_PNG', os.path.join(HERE, 'board.png'))
sys.path.insert(0, HERE)
import board_intro as board
fp = os.path.join(HERE, 'PatrickHand-Regular.ttf')
if os.path.exists(fp): board.FONT = fp
TLJ = json.load(open(os.path.join(HERE, 'tl_lines.json'))); LIPS = json.load(open(os.path.join(HERE, 'lips.json')))
LINES = TLJ['lines']; LN = {l['id']: l for l in LINES}; TOTAL = TLJ['total']; STING = TLJ['sting']; CRUNCH = TLJ['crunch']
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
TAGS = ['flat','warm','deadpan','dry','flat','curious','hopeful','deadpan','suspicious','warm','flat','warm','quietly','dry','deadpan','brisk','flat','warm','flat','playful',
        'warm','deadpan','disappointed','warm','hopeful','warm','flat','warm','nervous','dry','deflated','reassuring','deadpan','hesitant','warm','hopeful','warm','deadpan','dry','warm',
        'suspicious','dry','deadpan','alarmed','gentle','flat','gentle','quietly','warm','flat','quickly','deadpan','warm','deadpan','dry','matter','whisper','disappointed']
for l, tg in zip(LINES, TAGS): l['tag'] = tg
def cur_line(k, t):
    for l in LINES:
        if l['spk'] == k and l['s'] - .25 <= t <= l['s'] + l['d'] + .35: return l
    return None
# ---------------- places ----------------
M_CL = CHR['C']['root'].matrix_world.copy(); M_TH = CHR['T']['root'].matrix_world.copy()
STAND_OFF = Matrix.Translation((0, -.40, .38))
T_STAND = Matrix.Translation((2.2, 2.15, 0)) @ Euler((0, 0, math.radians(-25))).to_matrix().to_4x4() @ Matrix.Translation((0, 0, .38))
T_UP = s_('L52') + .3            # Nora is standing at the board from here (hidden by the board shot)
C_UP0, C_UP1 = s_('L53', .1), s_('L53', .1) + .75   # Sam rises
C_CHAIR = e_('L53') + .25        # Sam is sitting in Nora's chair from here (off screen during her close-up)
def place(k, t):
    """root matrix, stand amount (0 seated, 1 standing)"""
    if k == 'T':
        return (T_STAND, 1.0) if t >= T_UP else (M_TH, 0.0)
    if t >= C_CHAIR: return M_TH, 0.0
    u = eio((t - C_UP0) / (C_UP1 - C_UP0)) if t >= C_UP0 else 0.0
    off = Matrix.Translation((0, -.40 * u, .38 * u))
    return M_CL @ off, u
# ---------------- arm FK + solver ----------------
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
    best = min(((cost((sx * .15, sz * .15, ex * .15)), [sx * .15, sz * .15, ex * .15]) for sx in range(-16, 4) for sz in range(-8, 8) for ex in range(-17, 2)), key=lambda x: x[0])
    a = best[1]; c = best[0]; step = .075
    while step > .004:
        moved = False
        for i in range(3):
            for d in (step, -step):
                b = a[:]; b[i] += d; cb = cost(b)
                if cb < c: a, c, moved = b, cb, True
        if not moved: step /= 2
    _IK[key] = tuple(a); return _IK[key]
# gesture targets (character root space)
G = {
 'C': {'spread': {-1: (-.38, -.33, .98), 1: (.38, -.33, .98)}, 'point_T': {1: (.3, -.58, .98)}, 'mouth': {-1: (-.02, -.27, 1.27)},
       'phone': {-1: (-.05, -.46, 1.02)}, 'bag_up': {1: (.1, -.46, 1.06)}, 'beckon': {-1: (-.12, -.6, .92)}, 'hands_up': {-1: (-.28, -.3, 1.22), 1: (.28, -.3, 1.22)},
       'count': {-1: (-.1, -.52, .9)}, 'raise': {-1: (-.18, -.48, 1.12)}, 'shrug': {-1: (-.3, -.36, .86), 1: (.3, -.36, .86)}},
 'T': {'explain': {-1: (-.2, -.5, .86)}, 'explain2': {1: (.2, -.48, .86)}, 'write': {-1: (.02, -.38, .74)}, 'chest': {-1: (-.03, -.2, 1.0)},
       'present_L': {1: (.42, -.42, 1.02)}, 'present_R': {-1: (-.42, -.42, 1.02)}},
}
def gestures(k, t):
    w = {}
    def add(name, v):
        if v > w.get(name, 0): w[name] = v
    if k == 'C':
        add('spread', during(t, 'L06', 0, .45)); add('point_T', during(t, 'L08', 0, .9))
        add('mouth', win(t, CRUNCH - .25, CRUNCH + .12, .35, .4))
        add('phone', max(during(t, 'L24', 0, 1.05), during(t, 'L26', 0, 1.1)))
        add('bag_up', during(t, 'L37', 0, 1.1)); add('beckon', during(t, 'L18', .45, 1.0))
        add('hands_up', during(t, 'L43', 0, .9, .2)); add('count', during(t, 'L49', .1, .95)); add('raise', during(t, 'L51', .6, 1.1))
        add('shrug', max(during(t, 'L02', 0, 1), during(t, 'L35', 0, .9), during(t, 'L55', .2, 1.1)))
    else:
        if t < T_UP:
            for i in ('L09', 'L11', 'L19', 'L20', 'L23', 'L25', 'L27', 'L34', 'L39', 'L44', 'L46'):
                add('explain', during(t, i, .05, .92) * .9)
            for i in ('L11', 'L34', 'L44'): add('explain2', during(t, i, .3, .8) * .8)
            add('write', max(win(t, s_('L07') - .3, e_('L07') + .3), win(t, s_('L12', .45), s_('L13'), .3, .3), win(t, s_('L14'), e_('L14') + .2), win(t, s_('L42'), e_('L42') + .3), win(t, s_('L02', .6), e_('L02'))))
            add('chest', during(t, 'L48', .1, 1.0, .5, .6))
        else:
            add('present_L', during(t, 'L52', .45, .7, .25, .3)); add('present_R', during(t, 'L52', .72, 1.1, .25, .4))
            add('explain', during(t, 'L57', 0, 1.0) * .7)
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
            if name in ('explain', 'explain2'): tg[2] += .05 * math.sin(t * 3.1 + s); tg[0] += .03 * math.sin(t * 2.3)
            if name == 'beckon': tg[1] += .05 * math.sin(t * 11)
            if name == 'count': tg[2] += .03 * math.sin(t * 6)
            a = ik(k, s, tuple(round(x, 2) for x in tg))
            for j in range(3): acc[j] += a[j] * wt
            tot += wt
        if tot > 1: acc = [x / tot for x in acc]
        out[s] = acc
    return out
# ---------------- heads ----------------
def head_target(k, t):
    """yaw, pitch, tilt (radians)"""
    stand = t >= T_UP if k == 'T' else t >= C_UP0
    if k == 'C':
        if t >= C_CHAIR: yaw, pitch = .25, 0.0        # in Nora's chair, looking up at her
        else: yaw, pitch = .30, 0.0
        cam_w = max(during(t, 'L12', 0, .85), during(t, 'L17', .3, 1.0) * .6)
        yaw += (-.62 - yaw) * cam_w
        down = max(during(t, 'L30', -.2, 1.2) , during(t, 'L24', 0, 1.0) * .8, during(t, 'L26', .1, 1.0), during(t, 'L37', 0, .35) * .6)
        pitch += .32 * down; yaw *= (1 - .7 * down)
        if C_UP0 <= t < C_CHAIR: yaw = .1
        l = cur_line('C', t)
        tilt = (-.08 if l and l['tag'] in ('suspicious', 'hopeful') else .0) + .04 * math.sin(t * .7 + 2)
    else:
        if t >= T_UP: yaw, pitch = -.3, .05
        else: yaw, pitch = -.32, 0.0
        cam_w = max(during(t, 'L19', .25, 1.0), during(t, 'L44', .25, 1.0), during(t, 'L48', 0, 1.0), during(t, 'L17', .1, 1.0) * .8, during(t, 'L46', .5, 1.0) * .7)
        if t >= T_UP: cam_w = max(cam_w, during(t, 'L52', 0, 1.0) * .8)
        yaw += (.45 - yaw) * cam_w if t < T_UP else (.15 - yaw) * cam_w
        if t >= T_UP:
            aside = during(t, 'L56', -.05, 1.0, .25, .3); yaw += .35 * aside; pitch += .12 * aside
        write = max(win(t, s_('L07') - .3, e_('L07') + .3), win(t, s_('L14'), e_('L14') + .2), win(t, s_('L42'), e_('L42') + .3)) if t < T_UP else 0
        pitch += .28 * write
        l = cur_line('T', t)
        tilt = (.07 if l and l['tag'] in ('warm', 'gentle', 'reassuring') else -.04 if l and l['tag'] in ('dry', 'disappointed') else 0) + .04 * math.sin(t * .6)
    # talking nods
    l = cur_line(k, t)
    if l: pitch += .03 * math.sin((t - l['s']) * 7.3)
    return yaw, pitch, tilt
def smooth(f, t, w=.3, n=5): return sum(f(t - w * j / (n - 1)) for j in range(n)) / n
# ---------------- face ----------------
EYES = {k: [bpy.data.objects[f'{k}_eye{s}'] for s in (-1, 1)] for k in 'TC'}
GLINT = {k: [bpy.data.objects[f'{k}_glint{s}'] for s in (-1, 1)] + [bpy.data.objects[f'{k}_glint2{s}'] for s in (-1, 1)] for k in 'TC'}
BROWS = {k: [bpy.data.objects[f'{k}_brow{s}'] for s in (-1, 1)] for k in 'TC'}
EZ = {k: [e.scale[2] for e in EYES[k]] for k in 'TC'}
BZ0 = {k: [b.location[2] for b in BROWS[k]] for k in 'TC'}; BR0 = {k: [b.rotation_euler[1] for b in BROWS[k]] for k in 'TC'}
MO = {k: [bpy.data.objects[n] for n in ([f'{k}_mouth', f'{k}_teeth'] + (['T_lipline'] if k == 'T' else []))] for k in 'TC'}
MC = {k: bpy.data.objects[f'{k}_mclosed'] for k in 'TC'}; MZ = {k: [o.scale[2] for o in MO[k]] for k in 'TC'}
random.seed(7); BLINKS = {k: [] for k in 'TC'}
for k in 'TC':
    x = random.uniform(.5, 2)
    while x < TOTAL: BLINKS[k].append(x); x += random.uniform(2.2, 4.8)
def blink(k, t):
    for b in BLINKS[k]:
        if b <= t <= b + .16: return 1 - abs((t - b) / .08 - 1)
    return 0.0
FACE = {  # lid openness, brow raise, brow angle (+ = worried/inner up, - = furrow)
 'flat': (.78, -.2, 0), 'deadpan': (.68, -.3, 0), 'dry': (.75, -.2, -.3), 'suspicious': (.55, -.4, -.9), 'hopeful': (1.08, .8, .3), 'curious': (1.05, .6, .2),
 'nervous': (1.12, .7, .9), 'alarmed': (1.22, 1.0, .6), 'deflated': (.66, -.1, .9), 'disappointed': (.66, -.4, .5), 'whisper': (.6, -.2, .6), 'warm': (.95, .2, .2),
 'gentle': (.92, .2, .4), 'reassuring': (.95, .3, .3), 'playful': (1.0, .5, 0), 'brisk': (.9, 0, -.2), 'quietly': (.85, .1, .5), 'hesitant': (.95, .4, .7), 'quickly': (1.0, .3, 0), 'matter': (.8, .1, 0)}
def face(k, t):
    acc = [0, 0, 0]; tot = 0
    for l in LINES:
        if l['spk'] != k: continue
        w = win(t, l['s'], l['s'] + l['d'], .25, .45)
        if w > 0:
            f = FACE[l['tag']]
            for j in range(3): acc[j] += f[j] * w
            tot += w
    base = (.92, 0, 0)
    if tot < 1: acc = [acc[j] + base[j] * (1 - tot) for j in range(3)]
    else: acc = [a / tot for a in acc]
    return acc
def lip(i, t):
    L = LIPS.get(i)
    if not L: return 0.0
    k = int((t - L['s']) * 30)
    return L['e'][k] if 0 <= k < len(L['e']) else 0.0
SPK = {k: [l['id'] for l in LINES if l['spk'] == k] for k in 'TC'}
def talk(k, t): return min(1.0, sum(lip(i, t) for i in SPK[k]))
def speaking(k, t): return any(l['spk'] == k and l['s'] - .05 <= t <= l['s'] + l['d'] + .05 for l in LINES)
# chewing after the crunch
def chew(t): return (.5 + .5 * math.sin((t - CRUNCH) * 16)) * win(t, CRUNCH + .05, CRUNCH + .9, .05, .2)
# ---------------- props ----------------
PROPS_T = [bpy.data.objects[n] for n in ['T_pad', 'T_padback', 'T_pen'] + [f'T_padline{i}' for i in range(4)]]
BAG = [bpy.data.objects['C_bag'], bpy.data.objects['C_bagband']]; CHIP = bpy.data.objects['C_chip']; PHONE = [bpy.data.objects['C_phone'], bpy.data.objects['C_screen']]
def props(t):
    for o in PROPS_T: o.hide_render = t >= T_UP
    for o in BAG: o.hide_render = t < s_('L12', .2)
    CHIP.hide_render = not (s_('L12', .2) <= t < CRUNCH + .03)
    ph = (s_('L24') - .2 <= t < s_('L25', .15)) or (s_('L26') - .2 <= t < e_('L26') + .4)
    for o in PHONE: o.hide_render = not ph
# ---------------- cameras ----------------
def headpos(k): return CHR[k]['head'].matrix_world.translation.copy()
CUR_T = [0.0]
def cu(k, dist=2.6, lens=30, off=.2):
    h = headpos(k); R = CHR[k]['root'].matrix_world.to_3x3(); fwd = (R @ Vector((0, -1, 0))); fwd.z = 0; fwd.normalize()
    moved = (k == 'T' and CUR_T[0] >= T_UP) or (k == 'C' and CUR_T[0] >= C_CHAIR)
    if moved:
        tc = Vector((0, -5.6, h.z)) - h; tc.z = 0; tc.normalize(); fwd = (fwd + tc * 2).normalized()
    pos = h + fwd * dist + Vector((0, 0, .05)); d = (h - pos).normalized(); right = d.cross(Vector((0, 0, 1))).normalized()
    side = 1 if k == 'C' else -1
    return pos, h + Vector((0, 0, -.1)) + right * off * side, lens
def shot(name, k):
    if name == 'WIDE': return Vector((0, -5.6, 1.95)), Vector((0, 2.0, 1.85)), 25, .5
    if name == 'TWO': return Vector((0, -3.3, 1.55)), Vector((0, 1.3, 1.2)), 29, .25
    if name == 'BOARD': return Vector((0, -1.25, BZ)), Vector((0, WALL_Y, BZ)), 31, .3
    if name == 'TITLE':
        a = Vector((0, -6.6, 2.4)); b = Vector((0, -5.2, 2.0)); return a.lerp(b, eio(k)), Vector((0, 2.0, 1.85)), 24, 0
    if name in ('CUC', 'CUT'):
        p, tg, lens = cu('C' if name == 'CUC' else 'T'); return p, tg, lens, .12
def c(i, f=0.0, lead=.12): return s_(i, f) - lead
CUTS = [(0, 'WIDE'), (c('L02'), 'CUC'), (c('L03'), 'CUT'), (c('L04'), 'TWO'), (c('L05'), 'CUT'), (c('L06'), 'CUC'), (c('L07'), 'CUT'), (c('L08'), 'CUC'),
        (STING - .05, 'TITLE'), (c('L09'), 'BOARD'), (c('L10'), 'CUC'), (c('L11'), 'BOARD'), (c('L12'), 'CUC'), (c('L13'), 'CUT'), (c('L14'), 'CUC'), (c('L15'), 'CUT'), (c('L16'), 'CUC'),
        (c('L17'), 'WIDE'), (c('L17', .25), 'BOARD'), (c('L18'), 'CUC'), (c('L19'), 'CUT'), (c('L19', .3), 'BOARD'), (c('L21'), 'CUC'), (c('L22'), 'CUT'), (c('L23'), 'BOARD'),
        (c('L24'), 'CUC'), (c('L24', .52), 'BOARD'), (c('L25'), 'CUT'), (c('L25', .5), 'BOARD'), (c('L26'), 'CUC'), (c('L27'), 'BOARD'), (c('L28'), 'CUC'), (c('L29'), 'CUT'),
        (c('L30'), 'CUC'), (c('L31'), 'CUT'), (c('L32'), 'CUC'), (c('L33'), 'WIDE'), (c('L34'), 'CUT'), (c('L34', .17), 'BOARD'), (c('L35'), 'CUC'), (c('L36'), 'CUT'),
        (c('L37'), 'CUC'), (c('L38'), 'CUT'), (c('L39'), 'BOARD'), (c('L40'), 'CUC'), (c('L41'), 'CUT'), (c('L42'), 'TWO'), (c('L43'), 'WIDE'), (c('L44'), 'CUT'),
        (c('L44', .06), 'BOARD'), (c('L44', .9), 'CUT'), (c('L45'), 'CUC'), (c('L46'), 'CUT'), (c('L47'), 'CUC'), (c('L48'), 'CUT'), (c('L49'), 'BOARD'), (c('L50'), 'CUT'),
        (c('L51'), 'CUC'), (c('L52'), 'BOARD'), (c('L53'), 'WIDE'), (e_('L53') + .05, 'CUT'), (c('L54'), 'WIDE'), (c('L55'), 'CUC'), (c('L56'), 'CUT'), (c('L57'), 'WIDE')]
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
    CUR_T[0] = t; props(t)
    for k in 'TC':
        M, up = place(k, t); r = CHR[k]['root']; r.matrix_world = M
        r.scale = (1, 1, 1 + .007 * math.sin(t * 2 * math.pi / 4.2 + (k == 'T')))
        for s in (-1, 1):
            CHR[k][f'hip{s}'].rotation_euler = (math.pi / 2 * up, 0, 0); CHR[k][f'knee{s}'].rotation_euler = (-math.pi / 2 * up, 0, 0)
        yaw, pitch, tilt = [smooth(lambda x, j=j: head_target(k, x)[j], t) for j in range(3)]
        CHR[k]['head'].rotation_euler = (pitch, tilt, yaw)
        A = [arm_angles(k, t - .1 * j) for j in range(3)]
        for s in (-1, 1):
            sx, sz, ex = [sum(a[s][j] for a in A) / 3 for j in range(3)]
            if up > 0 and k == 'C' and t < C_CHAIR: sx, ex = sx - .25 * math.sin(t * 6) * 0, ex
            CHR[k][f'sh{s}'].rotation_euler = (sx, 0, sz * s); CHR[k][f'el{s}'].rotation_euler = (ex, 0, 0)
        a = talk(k, t) if speaking(k, t) else 0.0
        if k == 'C': a = max(a, chew(t) * .6)
        op = a > .12
        for o, z0 in zip(MO[k], MZ[k]): o.hide_render = not op; o.scale[2] = z0 * (.55 + .7 * a)
        MC[k].hide_render = op
        lid, braise, bang = face(k, t); bl = blink(k, t)
        for e, z0 in zip(EYES[k], EZ[k]): e.scale[2] = z0 * max(.08, min(1.25, lid) * (1 - bl))
        for g in GLINT[k]: g.hide_render = bl > .5
        for j, b in enumerate(BROWS[k]):
            sgn = -1 if j == 0 else 1
            b.location[2] = BZ0[k][j] + .012 * braise; b.rotation_euler[1] = BR0[k][j] + sgn * .2 * bang
    name, p, tg, lens = cam_at(t); look(cam, p, tg); cam_d.lens = lens; cam_d.dof.use_dof = False
    return name
FR = [int(x) for x in os.environ['FRAMES'].split(',')] if os.environ.get('FRAMES') else range(int(os.environ.get('START', '0')), int(os.environ.get('END', str(N))))
BTEX = [n for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image == BIMG]
BDIR = os.path.join(OUTDIR, 'bframes'); os.makedirs(BDIR, exist_ok=True)
MANAGED = set(o for k in MO for o in MO[k]) | set(MC.values()) | set(o for k in GLINT for o in GLINT[k]) | set(PROPS_T + BAG + PHONE + [CHIP])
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
    name = pose(t)
    hide = name == 'BOARD'
    for o in CHAR_OBJS:
        if o in MANAGED: 
            if hide: o.hide_render = True
        else: o.hide_render = True if hide else BASE_HIDE[o]
    bpy.context.view_layer.update()
    if not os.environ.get('DRY'): S.render.filepath = f'{OUTDIR}/f_{f:05d}.png'; bpy.ops.render.render(write_still=True)
    print(f'FRAME {f} {name} {time.time() - t0:.2f}s', flush=True)
print('ANIM_DONE', flush=True)
