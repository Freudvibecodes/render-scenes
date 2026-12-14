"""Short: animate + render frames (portrait). env: SCALE, SAMPLES, FPS, START, END, FRAMES, OUTDIR, ENGINE, GPU_INDEX, DRY"""
import os, sys, json, math, random, time
HERE = os.path.dirname(os.path.abspath(__file__))
SCALE = os.environ.get('SCALE', '.5'); SAMPLES = os.environ.get('SAMPLES', '8')
os.environ['NORENDER'] = '1'; os.environ.pop('LANDSCAPE', None)
os.environ.setdefault('BOARD_PNG', os.path.join(HERE, 'board.png'))
for k, v in {'TOP_T': '#8fa98a', 'TOPD_T': '#76906f', 'PANTS_T': '#e3d6bd', 'TOP_C': '#2f3f66', 'TOPD_C': '#24314f', 'PANTS_C': '#6b6f78', 'TOP_B': '#1b1c21', 'TOPD_B': '#121317', 'PANTS_B': '#1b1c21'}.items(): os.environ.setdefault(k, v)
sys.path.insert(0, HERE)
import board_cp as board, props_cp as propspg
fp = os.path.join(HERE, 'PatrickHand-Regular.ttf')
if os.path.exists(fp): board.FONT = fp
TLJ = json.load(open(os.path.join(HERE, 'tl_cp.json'))); LIPS = json.load(open(os.path.join(HERE, 'lips_cp.json')))
LINES = TLJ['lines']; LN = {l['id']: l for l in LINES}; TOTAL = TLJ['total']; EV = TLJ['events']; SIGH0, SIGH1 = EV['sigh']
board.draw(0.0, LN, os.environ['BOARD_PNG'])
TD = os.path.join(os.environ.get('OUTDIR', '/tmp'), f'tex_{os.getpid()}'); os.makedirs(TD, exist_ok=True)
END_MODE = bool(os.environ.get('END_MODE'))
TEX = {k: os.path.join(TD, k + '.png') for k in list(propspg.SIGNS) + ['neon', 'clip', 'clipend']}
for k in propspg.SIGNS: propspg.placard(TEX[k], k)
propspg.neon(TEX['neon']); propspg.clipboard(TEX['clip']); propspg.clipboard(TEX['clipend'], 'end')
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
PEAKS = {}; PAUSES = {'T': [], 'C': [], 'P': [], 'B': []}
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
NODAMP = {'annoyed': .7, 'gruff': .4, 'shrug': .6, 'strained': .3, 'anxious': .7, 'deflated': .5, 'deadpan': .3, 'flat': .45, 'matter': .6, 'dry': .5, 'disappointed': .35, 'quietly': .5, 'thinking': .5}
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
# ---------- key times (voice time) ----------
STAGE = {'C1': (13.4, 17.0), 'C2': (20.0, 22.9), 'C3': (47.3, 50.0), 'C4': (60.5, 62.6), 'C5': (62.6, 65.1)}
if os.environ.get('STAGE_OVR'): STAGE = {k: tuple(v) for k, v in json.loads(os.environ['STAGE_OVR']).items()}
def stage_at(t):
    for k, (a, b) in STAGE.items():
        if a <= t < b: return k
    return None
GLASS0, GLASS1 = 3.85, 4.45                       # Nora pushes her glasses up
# ---------- arms ----------
G = {'C': {'rest': {-1: (-.2, -.3, .62), 1: (.2, -.3, .62)}, 'cross': {-1: (.13, -.34, .93), 1: (-.13, -.37, .9)},
           'palms': {-1: (-.36, -.42, .86), 1: (.36, -.42, .86)}, 'explain': {1: (.2, -.48, .88)}, 'chin': {1: (.03, -.3, 1.22)},
           'knees': {-1: (-.17, -.44, .6), 1: (.17, -.44, .6)}, 'wide': {-1: (-.5, -.3, 1.15), 1: (.5, -.3, 1.15)}, 'point': {1: (.08, -.5, 1.05)}},
     'T': {'explain': {-1: (-.2, -.5, .86)}, 'explain2': {1: (.2, -.48, .86)}, 'toC': {-1: (-.34, -.5, .95)}, 'open': {-1: (-.3, -.45, .9), 1: (.3, -.45, .9)},
           'glasses': {-1: None}, 'clap': {-1: (-.03, -.45, .98), 1: (.03, -.45, .98)}}}
def gestures(k, t):
    w = {}
    def add(n, v):
        if v > w.get(n, 0): w[n] = v
    if k == 'C':
        add('cross', max(win(t, -1, 3.9, .1, .4), during(t, 'P02', 0, 1.0) * .9))
        add('palms', during(t, 'P07', .1, .9, .2, .3))                                  # shrug
        add('explain', during(t, 'P04', .3, 1.0) * .8)
        add('chin', during(t, 'P09', 0, .45))
        add('explain', during(t, 'P09', .5, 1.0) * .7)
        add('knees', during(t, 'P12', 0, 1.1, .2, .3))                                  # gripping his knees
        add('wide', during(t, 'P14', .12, .55, .3, .3)); add('point', during(t, 'P14', .6, 1.0, .25, .3))
        add('rest', 1.0 - min(1.0, sum(w.values())))
    else:
        for i in ('P03', 'P06', 'P08', 'P10'): add('explain', during(t, i, .05, .92) * .9)
        add('explain2', max(during(t, 'P08', .3, .9), during(t, 'P10', .4, .9)) * .8)
        add('toC', max(during(t, 'P11', 0, 1.0), during(t, 'P01', 0, 1.0)))
        add('open', during(t, 'P06', .5, 1.0) * .7)
        add('clap', during(t, 'P13', 0, 1.0, .2, .3))
        add('glasses', win(t, GLASS0, GLASS1, .25, .3))
    return w
GLS = {}
def arm_angles(k, t):
    w = gestures(k, t); out = {-1: [0.0, 0.0, 0.0], 1: [0.0, 0.0, 0.0]}
    for s in (-1, 1):
        tot = 0.0; acc = [0.0, 0.0, 0.0]
        for name, wt in w.items():
            tg = G[k][name].get(s)
            if name == 'glasses' and s == -1: tg = GLS['bridge']
            if tg is None or wt <= 1e-3: continue
            tg = list(tg)
            if name in ('explain', 'explain2'): tg[2] += .04 * math.sin(t * 3.1 + s) + .5 * nods(k, t); tg[0] += .03 * math.sin(t * 2.3)
            if name == 'clap': tg[0] += s * .05 * abs(math.sin(t * 9))
            a = ik(k, s, tuple(round(x, 2) for x in tg))
            for j in range(3): acc[j] += a[j] * wt
            tot += wt
        if tot > 1: acc = [x / tot for x in acc]
        out[s] = acc
    return out
# ---------- head ----------
POSE = {'warm': (0, .05), 'gentle': (.02, .07), 'disappointed': (.1, -.03), 'dry': (.06, -.02), 'curious': (.03, .07), 'amused': (-.02, .08), 'proud': (-.04, .05),
        'annoyed': (-.05, -.06), 'matter': (-.03, 0), 'quickly': (.02, .03), 'shrug': (0, .1), 'quietly': (.08, .04), 'strained': (.05, 0), 'confident': (-.08, .04), 'gruff': (.05, 0)}
def head_target(k, t):
    yaw = .30 if k == 'C' else -.32; pitch = 0.0; tilt = 0.0
    l = cur_line(k, t)
    if l:
        w = win(t, l['s'], l['s'] + l['d'], .25, .45); p, tl = POSE.get(l['tag'], (0, 0)); pitch += p * w; tilt += tl * w
        if l['q']: qw = win(t, l['s'] + l['d'] * .45, l['s'] + l['d'] + .3, .3, .4); tilt += .13 * qw * (1 if k == 'C' else -1); pitch -= .04 * qw
    pitch += nods(k, t)
    if k == 'C':
        off = win(t, -1, 3.9, .1, .4); yaw += (.12 - yaw) * off * .6; pitch -= .1 * off             # turned away, chin up: offended
        nd = during(t, 'P04', 0, .55); pitch += .1 * math.sin((t - s_('P04')) * 16) * nd             # quick nodding
        tilt += .1 * during(t, 'P07', .1, .9)
        st = during(t, 'P12', 0, 1.1); yaw += .05 * math.sin(t * 25) * st
        tilt += .04 * math.sin(t * .7 + 2)
    else:
        gl = win(t, GLASS0 - .1, GLASS1 + .2, .25, .3); pitch -= .08 * gl
        sg = win(t, SIGH0 + .1, s_('P15') - .1, .35, .35); pitch += .26 * sg
        yaw += .11 * math.sin((t - (SIGH0 + .1)) * 2 * math.pi / .55) * win(t, SIGH0 + .1, SIGH0 + .65, .15, .2)
        pitch += .06 * during(t, 'P15', 0, 1.2); tilt += .05 * math.sin(t * .6)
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
setup_face('T'); setup_face('C')
random.seed(7); BLINKS = {}
def make_blinks(k):
    BLINKS[k] = list(PAUSES.get(k, [])); x = random.uniform(.5, 2)
    while x < 400: BLINKS[k].append(x); x += random.uniform(2.4, 5.0)
make_blinks('T'); make_blinks('C')
BLINKS['T'] += [SIGH0 + .2, GLASS1 + .1]
def blink(k, t):
    for b in BLINKS[k]:
        if b <= t <= b + .16: return 1 - abs((t - b) / .08 - 1)
    return 0.0
FACE = {'warm': (.95, .2, .2), 'gentle': (.92, .2, .4), 'disappointed': (.48, -.4, .85), 'dry': (.62, -.2, 0), 'curious': (1.0, .45, .1), 'amused': (.8, .35, .1),
        'proud': (.85, .45, .1), 'annoyed': (.7, -.35, -.75), 'matter': (.82, .1, 0), 'quickly': (1.05, .45, .2), 'shrug': (.9, .4, .3), 'quietly': (.85, .2, .6),
        'strained': (.55, .3, .9), 'confident': (1.05, .55, 0), 'gruff': (.62, -.3, -.6)}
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
    base = (.92, 0, 0) if k == 'T' else (.95, .1, .1)
    if k == 'T':
        sg = win(t, SIGH0, s_('P15'), .2, .2)
        if sg > 0: acc = [acc[0] * (1 - sg) + .35 * sg, acc[1] * (1 - sg) - .3 * sg, acc[2] * (1 - sg) + .7 * sg]; tot = max(tot, sg)
    if k == 'C':
        off = win(t, -1, 3.9, .1, .4)
        if off > 0: acc = [acc[j] * (1 - off) + (.72, -.3, -.7)[j] * off for j in range(3)]; tot = max(tot, off)
    if tot < 1: acc = [acc[j] + base[j] * (1 - tot) for j in range(3)]
    else: acc = [a / tot for a in acc]
    return acc
# ---------- shared helpers ----------
def img_mat(name, path, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    o = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission'); im = nt.nodes.new('ShaderNodeTexImage')
    im.image = bpy.data.images.load(path, check_existing=False); im.interpolation = 'Cubic'; im.extension = 'EXTEND'
    nt.links.new(im.outputs['Color'], e.inputs['Color']); e.inputs['Strength'].default_value = strength; nt.links.new(e.outputs[0], o.inputs[0])
    return m, im, e
def quad(name, w, h, m, parent=None, flat=False):
    v = [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)] if flat else [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], [(0, 1, 2, 3)]); uv = me.uv_layers.new()
    for li, (u, vv) in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]): uv.data[li].uv = (u, vv)
    me.materials.append(m); ob = bpy.data.objects.new(name, me); C.objects.link(ob)
    if parent: ob.parent = parent
    return ob
def setlin(sock, hexc):
    c = tuple(int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)); sock.default_value = (*[(x / 12.92) if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c], 1)
for n in ('C_phone', 'C_screen', 'C_bag', 'C_bagband', 'C_chip'): bpy.data.objects[n].hide_render = True
# Nora's glasses: the hand target is the bridge (in her root space); the frames slide up a touch
bpy.context.view_layer.update()
GL_OBJS = [bpy.data.objects[n] for n in ('T_lens-1', 'T_lens1', 'T_temple-1', 'T_temple1', 'T_bridge')]
GL_Z0 = [o.location.z for o in GL_OBJS]
_br = bpy.data.objects['T_bridge']; _bw = sum((_br.matrix_world @ Vector(c) for c in _br.bound_box), Vector()) / 8
GLS['bridge'] = tuple(round(x, 3) for x in (TH.matrix_world.inverted() @ _bw + Vector((-.02, -.05, -.03))))
# Sam's sweat drops (for the strained "thank you")
SWM = mat('sweat', '#9fd3ff', .05, coat=1.0)
SWEAT = [ell(f'sweat{i}', .021, loc, SWM, scale=(.8, .8, 1.35), parent=CHR['C']['head']) for i, loc in enumerate(((.2, -.17, .3), (-.19, -.17, .27)))]
SW0 = [Vector(o.location) for o in SWEAT]
# ---------- the imagination stage: the club door inside Sam's head ----------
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
CB = CYCM.node_tree.nodes['Principled BSDF']; CB.inputs['Roughness'].default_value = .95; setlin(CB.inputs['Base Color'], '#2a1d44')
def slight(name, loc, tgt, size, energy, color):
    l = bpy.data.lights.new(name, 'AREA'); l.size = size; l.energy = energy; l.color = color
    o = bpy.data.objects.new(name, l); C.objects.link(o); o.location = SC_ + Vector(loc)
    o.rotation_euler = (SC_ + Vector(tgt) - o.location).to_track_quat('-Z', 'Y').to_euler(); return o
GL = [slight('g_key', (-1.8, -1.8, 3.4), (0, .7, 1.0), 2.4, 430, (1, .9, .86)), slight('g_fill', (2.4, -1.2, 2.2), (0, .7, 1.0), 1.8, 150, (.85, .85, 1)),
      slight('g_rim', (.4, 2.6, 3.0), (0, .8, 1.2), 1.4, 260, (1, .55, .85)), slight('g_wash', (0, -.4, 5.5), (0, 2.4, 2.0), 6.0, 380, (.8, .7, 1))]
STAGE_OBJS = [CYC] + GL
def sadd(o):
    STAGE_OBJS.append(o); return o
BRICK = mat('brick', '#5b3a5e', .85, bump=.5, bump_scale=40); TRIMG = mat('trimgold', '#d9a94a', .3, metal=1.0)
sadd(rbox('clubwall', (6.0, .3, 3.6), (0, 2.05, 1.8), BRICK, bev=.02, parent=STG))
sadd(rbox('doorframe', (1.3, .34, 2.35), (0, 1.98, 1.17), TRIMG, bev=.03, parent=STG))
DOORLIGHT = emis('doorlight', '#ffc98a', 3.5)
sadd(rbox('doorway', (1.1, .1, 2.2), (0, 1.86, 1.1), DOORLIGHT, bev=0, parent=STG))
sadd(rbox('door_open', (.08, .95, 2.15), (-.55, 1.38, 1.08), mat('doorm', '#3a1530', .5, coat=.5), bev=.02, parent=STG))
sadd(ell('door_knob', .03, (-.5, 1.0, 1.05), TRIMG, parent=STG))
NM, _, NEON_E = img_mat('neonm', TEX['neon'], 2.2)
NEON = sadd(quad('neon', 1.75, .45, NM, parent=STG)); NEON.location = (0, 1.88, 2.72)
CARPET = mat('carpet', '#b3122e', .85, bump=.2, bump_scale=60)
sadd(rbox('carpet', (1.1, 2.6, .02), (0, .55, .01), CARPET, bev=0, parent=STG))
sadd(rbox('sidewalk', (8.0, 1.6, .05), (0, -1.5, .025), mat('sidewalk', '#8c8a92', .8, bump=.3, bump_scale=30), bev=0, parent=STG))
for i in range(9): sadd(rbox(f'swline{i}', (.02, 1.6, .052), (-4 + i, -1.5, .026), mat('swline', '#6e6c75', .8), bev=0, parent=STG))
for x_ in (-.5, .5):
    sadd(cyl(f'stb{x_}', .13, .04, (x_, 1.05, .02), TRIMG, parent=STG)); sadd(capsule(f'stp{x_}', (x_, 1.05, .02), (x_, 1.05, 1.02), .028, TRIMG, STG))
    sadd(ell(f'stk{x_}', .055, (x_, 1.05, 1.06), TRIMG, parent=STG))
ROPEM = mat('velvet', '#9e0f2c', .7, sss=.1)
ROPE_L = Vector((-.5, 1.05, 1.0)); ROPE_HOOK = Vector((.5, 1.05, 1.0))
rcu = bpy.data.curves.new('rope', 'CURVE'); rcu.dimensions = '3D'; rcu.bevel_depth = .022; rcu.bevel_resolution = 4; rcu.use_fill_caps = True
rsp = rcu.splines.new('POLY'); rsp.points.add(10); ROPE = bpy.data.objects.new('rope', rcu); C.objects.link(ROPE); ROPE.parent = STG; rcu.materials.append(ROPEM); sadd(ROPE)
ROPE_END = sadd(ell('rope_end', .03, (0, 0, 0), TRIMG, parent=STG))
def set_rope(R, droop=1.0):
    n = len(rsp.points)
    for i in range(n):
        u = i / (n - 1); p = ROPE_L.lerp(R, u); sag = .2 * droop * 4 * u * (1 - u)
        p.z -= sag * (1.5 if R.z < .1 else 1.0)
        rsp.points[i].co = (p.x, p.y, max(.03, p.z), 1)
    ROPE_END.location = R
# ---------- the bouncer ----------
BRR = empty('bouncer', (.85, 1.02, 0), parent=STG); BS = 1.16
character('B', BRR); BRR.scale = (BS, BS, BS)
for o in list(bpy.data.objects):
    if o.name.startswith('B_hair') or o.name.startswith('B_fringe'): o.hide_render = True
for n in ('B_mouth', 'B_teeth'): bpy.data.objects[n].hide_render = True
setlin(bpy.data.materials['skin_B'].node_tree.nodes['Principled BSDF'].inputs['Base Color'], '#6e4630')
setlin(bpy.data.materials['skind_B'].node_tree.nodes['Principled BSDF'].inputs['Base Color'], '#5c3a27')
setup_face('B'); make_blinks('B')
bpy.context.view_layer.update()
HB = CHR['B']['head']; SHADES = mat('shades', '#0d0d12', .08, coat=1.0, metal=.3)
_bel = {s: HB.matrix_world.inverted() @ bpy.data.objects[f'B_eye{s}'].matrix_world.translation for s in (-1, 1)}
for s in (-1, 1): rbox(f'B_shade{s}', (.105, .02, .06), tuple(_bel[s] + Vector((0, -.035, .005))), SHADES, bev=.02, parent=HB)
capsule('B_shbridge', tuple(_bel[-1] + Vector((.03, -.04, .01))), tuple(_bel[1] + Vector((-.03, -.04, .01))), .008, SHADES, HB)
ell('B_earpiece', .02, (.23, -.01, .33), mat('earp', '#1c1d22', .4), parent=HB)
B_OBJS = [o for o in bpy.data.objects if o.name.startswith('B_')] + [BRR]
for o in B_OBJS:
    if o not in STAGE_OBJS: STAGE_OBJS.append(o)
CLIPM, CLIPIMG, _ = img_mat('clipm', TEX['clip'], 1.15)
CLIPB = empty('clipb', (0, 0, 0), parent=STG)
CLIP_PARTS = [rbox('clip_board', (.3, .012, .4), (0, 0, 0), mat('clipwood', '#a4774a', .6), bev=.01, parent=CLIPB)]
CLIPP = quad('clip_paper', .26, .345, CLIPM, parent=CLIPB); CLIPP.location = (0, -.008, -.02); CLIP_PARTS.append(CLIPP)
CLIP_PARTS.append(rbox('clip_clip', (.1, .02, .04), (0, -.01, .19), mat('chrome', '#c8ccd2', .2, metal=1), bev=.008, parent=CLIPB))
# ---------- walking compliments ----------
def body_mat(name, hexc, emit=0.0):
    m = mat(name, hexc, .35, coat=.4)
    if emit:
        b = m.node_tree.nodes['Principled BSDF']; b.inputs['Emission Strength'].default_value = emit; setlin(b.inputs['Emission Color'], hexc)
    return m
WALK = {}
BODYCOL = {'tired': ('#9aa0a8', 0), 'good': ('#ffd23f', .35), 'best': ('#ff7ab8', .3), 'cruise': ('#ff3b3b', .2), 'popstar': ('#8a5cff', .25), 'genius': ('#3fc6ff', .25)}
def walker(name, key):
    root = sadd(empty(name, (0, -6, 0), parent=STG)); col, em = BODYCOL[key]; bm_ = body_mat(name + 'm', col, em)
    body = empty(name + 'body', (0, 0, .42), parent=root)
    ell(name + 'blob', .34, (0, 0, 0), bm_, scale=(1, .78, 1.12), parent=body)
    for s in (-1, 1):
        ell(name + f'ew{s}', .07, (s * .11, -.235, .24), mat('ewhite', '#ffffff', .3), scale=(1, .5, 1.15), parent=body)
        ell(name + f'ep{s}', .038, (s * .11, -.27, .235), mat('epupil', '#16110f', .1), scale=(1, .5, 1.1), parent=body)
        if key == 'tired': ell(name + f'lid{s}', .075, (s * .11, -.245, .28), bm_, scale=(1.05, .55, .6), parent=body)
    curve_tube(name + 'mouth', [(-.06, -.255, .11), (0, -.27, .08 if key != 'tired' else .12), (.06, -.255, .11)], .011, mat('mouthl', '#3a1414', .5), body)
    legs = []
    for s in (-1, 1):
        hp = empty(name + f'hip{s}', (s * .13, 0, .18), parent=root)
        capsule(name + f'leg{s}', (0, 0, 0), (0, 0, -.14), .045, mat('legm', '#2b2d35', .6), hp); ell(name + f'foot{s}', .06, (0, -.04, -.17), mat('shoe', '#f4f4f4', .4), scale=(1, 1.5, .6), parent=hp)
        legs.append(hp)
    arms = []
    for s in (-1, 1):
        ap = empty(name + f'arm{s}', (s * .32, 0, .08), parent=body); capsule(name + f'armc{s}', (0, 0, 0), (s * .14, -.02, -.16), .035, bm_, ap); arms.append(ap)
    pm, pimg, pe = img_mat(name + 'pm', TEX[key], 1.0)
    pq = quad(name + 'plac', .44, .275, pm, parent=body); pq.location = (0, -.285, -.06); pq.rotation_euler = (math.radians(-6), 0, 0)
    rbox(name + 'placb', (.47, .012, .3), (0, -.275, -.06), mat('placback', '#ffffff', .5), bev=.006, rot=(-6, 0, 0), parent=body)
    pb = quad(name + 'placB', .44, .275, pm, parent=body); pb.location = (0, .285, -.06); pb.rotation_euler = (math.radians(6), 0, math.pi)   # sandwich board: readable from behind too
    rbox(name + 'placbB', (.47, .012, .3), (0, .275, -.06), mat('placback', '#ffffff', .5), bev=.006, rot=(6, 0, 0), parent=body)
    for s in (-1, 1): capsule(name + f'strap{s}', (s * .2, -.27, .1), (s * .2, .27, .1), .012, mat('strap', '#3a2a20', .6), body)
    if key == 'best':
        cr = empty(name + 'crown', (0, 0, .4), parent=body); cyl(name + 'crb', .13, .07, (0, 0, 0), TRIMG, parent=cr)
        for j in range(5): a = 2 * math.pi * j / 5; ell(name + f'crp{j}', .028, (.12 * math.cos(a), .12 * math.sin(a), .07), TRIMG, parent=cr)
    sparks = []
    if key in ('good', 'best'):
        spm = emis(name + 'spm', '#fff6c8', 6.0)
        for j in range(5): sparks.append(ell(name + f'spark{j}', .018, (0, 0, 0), spm, parent=root))
    WALK[name] = dict(root=root, body=body, legs=legs, arms=arms, key=key, pe=pe, sparks=sparks)
for nm, key in (('w_tired', 'tired'), ('w_good', 'good'), ('w_best', 'best'), ('w_cruise', 'cruise'), ('w_pop', 'popstar'), ('w_genius', 'genius'), ('w_tired2', 'tired')):
    walker(nm, key)
ALLSTAGE = set(STAGE_OBJS) | {CLIPB} | set(CLIP_PARTS)
for o in list(STAGE_OBJS):
    for ch in o.children_recursive: ALLSTAGE.add(ch)
# ---------- motion helpers ----------
def path(pts, t):
    """pts: [(time, x, y)], eased between keys; returns (position, speed)"""
    if t <= pts[0][0]: return Vector((pts[0][1], pts[0][2], 0)), 0.0
    for (t0, x0, y0), (t1, x1, y1) in zip(pts, pts[1:]):
        if t < t1:
            u = (t - t0) / (t1 - t0); e_ = eio(u); p = Vector((x0 + (x1 - x0) * e_, y0 + (y1 - y0) * e_, 0))
            sp = math.hypot(x1 - x0, y1 - y0) / max(.01, t1 - t0) * math.sin(math.pi * u) * 1.57; return p, sp
    return Vector((pts[-1][1], pts[-1][2], 0)), 0.0
def pose_walker(w, t, pos, yaw, speed, style='walk', hide=False):
    r = w['root']
    for o in [r] + list(r.children_recursive): o.hide_render = hide
    if hide: r.location = Vector((0, -9, 0)); return
    mv = min(1, speed / .6)
    ph = t * (9 if style != 'tiptoe' else 4.5)
    amp = mv * (.55 if style != 'tiptoe' else .8)
    lift = abs(math.sin(ph)) * (.04 if style != 'tiptoe' else .09) * mv
    r.location = pos + Vector((0, 0, lift + (.05 if style == 'tiptoe' else 0) * mv)); r.rotation_euler = (0, 0, yaw)
    for j, lg in enumerate(w['legs']): lg.rotation_euler = (amp * math.sin(ph + j * math.pi), 0, 0)
    b = w['body']; b.rotation_euler = (0, .06 * math.sin(ph) * mv, 0); b.location.z = .42
    for j, a in enumerate(w['arms']): a.rotation_euler = (-amp * .8 * math.sin(ph + j * math.pi), 0, 0)
    if style == 'tiptoe':
        for j, a in enumerate(w['arms']): a.rotation_euler = (-.9, 0, (1 if j else -1) * .4)
    if style == 'sneak': b.location.z = .34; b.rotation_euler = (.25, 0, 0)
    if style == 'waltz':
        r.rotation_euler = (0, 0, yaw + t * 9)
        for j, a in enumerate(w['arms']): a.rotation_euler = (-1.2, 0, (1 if j else -1) * 1.1)
    for j, sp in enumerate(w['sparks']):
        a = t * 3 + j * 1.256; sp.location = (.42 * math.cos(a), .42 * math.sin(a) * .6, .45 + .35 * math.sin(t * 4 + j))
def door_hide(p): return p.y > 1.72
# ---------- the bouncer's pose ----------
BSTAND_Z = .35 * BS
SH0B = {s: CHR['B'][f'sh{s}'].location.copy() for s in (-1, 1)}
B_CROSS = {-1: (.13, -.34, .93), 1: (-.13, -.37, .9)}
LIFT = Vector((.72, .82, 1.05))
def to_blocal(p_stage):
    bpy.context.view_layer.update(); return tuple(round(x, 2) for x in (BRR.matrix_world.inverted() @ (SC_ + p_stage)))
def set_barm(s, tgt):
    a = ik('B', s, tuple(round(x, 2) for x in tgt)); CHR['B'][f'sh{s}'].rotation_euler = (a[0], 0, a[1] * s); CHR['B'][f'el{s}'].rotation_euler = (a[2], 0, 0)
def bouncer(t, st):
    hip = [CHR['B'][f'hip{s}'] for s in (-1, 1)]; kn = [CHR['B'][f'knee{s}'] for s in (-1, 1)]
    pos = Vector((.85, 1.02, 0)); yaw = -1.28; walkph = None; arms = dict(B_CROSS); headp = (.05, 0, 0); shrug = 0.0; clip = False; ropeR = ROPE_HOOK.copy()
    def place_root():
        BRR.location = pos + Vector((0, 0, BSTAND_Z)); BRR.rotation_euler = (0, 0, yaw)
    if st == 'C1':
        stp = win(t, 15.6, 16.75, .25, .35)
        pos = pos.lerp(Vector((.3, .7, 0)), win(t, 15.35, 16.9, .3, .3)); yaw = -1.28 + .65 * stp; place_root()
        BRR.rotation_euler = (.22 * stp, 0, yaw)
        u = win(t, 13.55, 14.95, .3, .35); ropeR = ROPE_HOOK.lerp(LIFT, u)
        if u > .02: arms[1] = to_blocal(ropeR)
        if stp > .02: arms[1] = to_blocal(Vector((.1, .45, .86)))                         # big hand on GOOD's head, holding it back
        headp = (.12 * stp, 0, 0)
    elif st == 'C2':
        place_root()
        tossu = win(t, 20.1, 20.7, .1, .2)
        if tossu > .02: arms[1] = to_blocal(Vector((.1, .5, 1.25 + .3 * clamp((t - 20.45) / .25))))
        u = win(t, 21.05, 22.65, .3, .35); ropeR = ROPE_HOOK.lerp(LIFT, u)
        if u > .02: arms[1] = to_blocal(ropeR)
    elif st == 'C3':
        place_root()
        clip = win(t, 47.0, 48.35, .1, .3) > .3
        if clip: arms[-1] = (-.05, -.42, 1.0); headp = (.35, 0, 0)
        sc = win(t, 47.95, 48.45, .15, .2)
        if sc > .1: arms[1] = (.1, -.05, 1.62); headp = (.1, 0, .12)
        u = win(t, 48.5, 51.0, .3, .3); ropeR = ROPE_HOOK.lerp(LIFT, u)
        if u > .02 and sc <= .1: arms[1] = to_blocal(ropeR)
    elif st == 'C4':
        if t > 61.45:
            k = (t - 61.45) / 1.15; pos = Vector((.85 + 2.2 * k, 1.02 - .2 * k, 0)); yaw = 1.57; walkph = (t - 61.45) * 8
        place_root()
        shrug = win(t, 60.6, 61.25, .15, .2)
        if t < 61.25: ropeR = LIFT.copy()
        else: ropeR = LIFT.lerp(Vector((.5, .75, .03)), eio((t - 61.25) / .3))
        if shrug > .3: arms = {-1: (-.4, -.35, .95), 1: (.4, -.35, .95)}
        elif t < 61.25: arms[1] = to_blocal(ropeR)
        if t > 61.45: arms = {-1: (-.22, -.15, .7), 1: (.22, -.15, .7)}
    elif st == 'C5':
        return None, Vector((.5, .75, .03))
    elif st == 'END':
        pos = Vector((.7, .62, 0)); yaw = -.3; place_root(); clip = True; arms = {-1: (-.3, -.42, .9), 1: B_CROSS[1]}
        u = win(t, 300.2, 305, .35, .3); ropeR = ROPE_HOOK.lerp(Vector((.55, .5, 1.05)), u)
        if u > .02: arms[1] = to_blocal(ropeR)
        headp = (-.05, 0, -.1)
    for j, o in enumerate(hip): o.rotation_euler = (math.pi / 2 + (.35 * math.sin(walkph + j * math.pi) if walkph is not None else 0), 0, 0)
    for o in kn: o.rotation_euler = (-math.pi / 2, 0, 0)
    bpy.context.view_layer.update()
    for s in (-1, 1): set_barm(s, arms[s]); CHR['B'][f'sh{s}'].location = SH0B[s] + Vector((0, 0, .05 * shrug))
    HB.rotation_euler = headp
    for o in [CLIPB] + CLIP_PARTS: o.hide_render = not clip
    if clip:
        bpy.context.view_layer.update(); el = CHR['B']['el-1']; hand = el.matrix_world @ Vector((.14, -.29, -.155))
        fw = (BRR.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
        if st == 'END': face_dir = (fw * .95 + Vector((0, 0, .1))).normalized()     # board faces us
        else: face_dir = (Vector((0, 0, 1)) * .75 - fw * .25).normalized()          # tilted up toward his face
        q = (-face_dir).to_track_quat('Y', 'Z')
        lift = Vector((0, 0, .21)) if st == 'END' else Vector((0, 0, .1))
        CLIPB.parent = None; CLIPB.matrix_world = Matrix.LocRotScale(hand + lift + face_dir * (.07 if st == 'END' else .03), q, Vector((1.25, 1.25, 1.25)))
        want = TEX['clipend'] if st == 'END' else TEX['clip']
        if CLIPIMG.image.filepath != want: CLIPIMG.image = bpy.data.images.load(want, check_existing=True)
    return True, ropeR
def bface(t):
    a = 0.0
    for l in LINES:
        if l['spk'] == 'B' and l['s'] - .05 <= t <= l['s'] + l['d'] + .05: a = min(1.0, lip(l['id'], t))
    op = a > .12
    for o, z0 in zip(MO['B'], MZ['B']): o.hide_render = not op; o.scale[2] = z0 * (.55 + .7 * a)
    MC['B'].hide_render = op; MC['B'].scale[2] = MCZ['B'] * -.6
    for e, z0 in zip(EYES['B'], EZ['B']): e.scale[2] = z0 * .7
# ---------- one stage beat ----------
def stage_scene(t, st):
    for o in ALLSTAGE: o.hide_render = True
    if not st: return
    for o in ALLSTAGE: o.hide_render = False
    for o in list(bpy.data.objects):
        if o.name.startswith('B_hair') or o.name.startswith('B_fringe') or o.name in ('B_mouth', 'B_teeth'): o.hide_render = True
    here, ropeR = bouncer(t, st)
    if not here or (st == 'C4' and t > 62.45):
        for o in B_OBJS: o.hide_render = True
        for o in [CLIPB] + CLIP_PARTS: o.hide_render = True
    else: bface(t)
    set_rope(ropeR)
    shown = set()
    def go(n, pts, style='walk', still_yaw=0.0):
        p, sp = path(pts, t); nxt, _ = path(pts, t + .05); d = nxt - p
        myaw = math.atan2(d.x, -d.y) if d.length > 1e-5 else still_yaw
        dd = (myaw - still_yaw + math.pi) % (2 * math.pi) - math.pi; yaw = still_yaw + dd * min(1.0, sp / .35)
        hidden = door_hide(p); pose_walker(WALK[n], t, p, yaw, sp, style, hide=hidden)
        if not hidden: shown.add(n)
        return WALK[n]
    if st == 'C1':
        go('w_tired', [(13.4, -1.8, -1.0), (14.3, -.05, .45), (15.05, 0, 1.9)])
        if t >= 15.15:
            w = go('w_good', [(15.15, -1.9, .3), (15.7, .08, .45)])
            k = win(t, 15.7, 16.8, .2, .3); w['root'].location.y -= .05 * k; w['body'].rotation_euler = (.12 * k, 0, .1 * math.sin(t * 16) * k)
            for j, lg in enumerate(w['legs']): lg.rotation_euler = (.6 * math.sin(t * 18 + j * math.pi) * k, 0, 0)   # little legs keep running on the spot
    elif st == 'C2':
        go('w_tired', [(20.0, -1.5, -.8), (21.3, -.3, .25), (22.65, 0, 1.9)], 'waltz')
        if t < 20.55: go('w_good', [(20.0, -.02, .42), (20.55, -.02, .42)])
        else:                                                   # tossed out, lands on the sidewalk
            k = clamp((t - 20.55) / .65); p = Vector((-.02, .42, 0)).lerp(Vector((-.72, -.42, 0)), k); p.z = 2.6 * k * (1 - k)
            if k >= 1: p.z = .03 * abs(math.sin((t - 21.2) * 14)) * math.exp(-(t - 21.2) * 4)
            w = WALK['w_good']; pose_walker(w, t, p, 0.0, 0.0); shown.add('w_good')
            w['body'].rotation_euler = ((-.9 * k) if k < 1 else .3, 0, (k * 6.0) if k < 1 else .25)
            if k >= 1:
                w['body'].location.z = .3; w['legs'][0].rotation_euler = (-1.4, 0, -.3); w['legs'][1].rotation_euler = (-1.4, 0, .3)
    elif st == 'C3':
        if t < 48.9:
            w = go('w_good', [(47.3, -.02, .42), (48.9, -.02, .42)]); w['body'].rotation_euler = (0, 0, .25 * math.sin(t * 2.5))
        else: go('w_good', [(48.9, -.02, .42), (50.0, .0, 1.55)], 'tiptoe')
    elif st == 'C5':
        T0 = 62.6
        go('w_best', [(T0, -1.6, -1.1), (T0 + 1.1, -.05, .5), (T0 + 1.6, 0, 1.9)])
        go('w_cruise', [(T0 + .15, 1.8, -1.3), (T0 + 1.2, .25, .35), (T0 + 1.75, .05, 1.9)])
        go('w_pop', [(T0 + .35, -2.2, -.4), (T0 + 1.35, -.3, .5), (T0 + 2.0, -.05, 1.9)])
        go('w_genius', [(T0 + .55, 2.2, -.5), (T0 + 1.6, .35, .5), (T0 + 2.2, .05, 1.9)])
        go('w_tired2', [(T0 + .3, -1.0, -1.6), (T0 + 2.3, -.1, .55), (T0 + 2.5, -.05, .75)], 'sneak')
        WALK['w_cruise']['pe'].inputs['Strength'].default_value = 1.0 + 1.6 * (math.sin(t * 22) > 0)
    for n, w in WALK.items():
        if n not in shown: pose_walker(w, t, None, 0, 0, hide=True)
    NEON_E.inputs['Strength'].default_value = 2.2 * (.85 + .15 * math.sin(t * 3)) * (0.15 if (st == 'C4' and 61.3 < t < 61.42) else 1)
# ---------- cameras ----------
HC0 = CHR['C']['head'].matrix_world.translation.copy() + Vector((0, 0, .21)); HT0 = CHR['T']['head'].matrix_world.translation.copy() + Vector((0, 0, .21))
FWD = {k: (CHR[k]['root'].matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized() for k in 'TC'}
def shot(name, k):
    if name == 'TWO': return Vector((0, -3.9, 1.45)) + Vector((0, .3 * k, 0)), Vector((0, 1.2, 1.12)), 30
    if name == 'TWO2': return Vector((-1.7, -3.2, 1.38)) + Vector((.35 * k, .35 * k, 0)), Vector((.25, 1.1, 1.12)), 32
    if name in ('MEDC', 'MEDT', 'PUSHC', 'PUSHT', 'CLOSEC'):
        c = name in ('MEDC', 'PUSHC', 'CLOSEC'); h, sx = (HC0, .45) if c else (HT0, -.45); fw = FWD['C' if c else 'T']
        d = {'MED': 3.2 - .4 * k, 'PUS': 3.1 - .65 * k, 'CLO': 1.6 - .15 * k}[name[:3]]
        return h + fw * d + Vector((sx * d / 3.2, 0, -.05)), h + Vector((0, 0, -.3 * d / 3.2 + (.1 * k if name[:4] == 'PUSH' else 0))), 38
    if name == 'BOARDN': return Vector((.08, WALL_Y - 3.95 + .3 * k, BZ - .45)), Vector((0, WALL_Y, BZ - .42)), 24
    if name == 'BOARDC': return Vector((.05, WALL_Y - 2.9 + .2 * k, BZ - .3)), Vector((0, WALL_Y, BZ - .32)), 24
    if name == 'SIGH': h = HT0; return h + FWD['T'] * (1.9 - .3 * k) + Vector((-.25, 0, 0)), h + Vector((0, 0, -.1)), 48
    S = SC_
    if name == 'K_WIDE': return S + Vector((-.3 + .15 * k, -3.6 + .4 * k, 1.35)), S + Vector((0, .8, 1.15)), 24
    if name == 'K_LOWB': return S + Vector((-1.35, -1.45 + .15 * k, .6)), S + Vector((.2, .7, 1.3)), 22
    if name == 'K_TOSS': return S + Vector((.75 - .25 * k, -3.45, 1.45)), S + Vector((-.2, .35, .95)), 22
    if name == 'K_TIPTOE': return S + Vector((1.6 - .3 * k, -2.3 + .3 * k, 1.25)), S + Vector((.05, .85, 1.0)), 26
    if name == 'K_LEAVE': return S + Vector((-.5 + .4 * k, -3.1, 1.4)), S + Vector((.55 + .5 * k, .9, 1.15)), 24
    if name == 'K_FLOOD': return S + Vector((-.15, -3.7 + .3 * k, 1.9)) + Vector((.02 * math.sin(k * 40), 0, .02 * math.cos(k * 37))), S + Vector((0, .5, .75)), 22
    if name == 'E_LIST':                                          # close on his clipboard, then back to him at the door
        bpy.context.view_layer.update(); cp = CLIPB.matrix_world.translation; nrm = (CLIPB.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
        u = eio((k - .38) / .3); p0 = cp + nrm * 1.08; p1 = S + Vector((-.25, -3.0, 1.45)); t1 = S + Vector((.2, .9, 1.35))
        return p0.lerp(p1, u), cp.lerp(t1, u), 40 - 14 * u
    raise KeyError(name)
CUTS = [(0, 'MEDC'), (1.9, 'TWO'), (3.8, 'MEDT'), (5.4, 'MEDC'), (8.4, 'MEDT'), (11.8, 'MEDC'), (13.4, 'K_WIDE'), (15.2, 'K_LOWB'), (17.0, 'MEDT'),
        (20.0, 'K_TOSS'), (22.9, 'MEDC'), (24.7, 'PUSHT'), (29.6, 'BOARDN'), (32.8, 'BOARDC'), (36.4, 'PUSHC'), (40.6, 'MEDT'), (44.2, 'TWO2'),
        (47.3, 'K_TIPTOE'), (50.0, 'MEDT'), (53.6, 'CLOSEC'), (55.6, 'MEDT'), (58.2, 'MEDC'), (60.5, 'K_LEAVE'), (62.6, 'K_FLOOD'), (65.1, 'SIGH')]
if os.environ.get('CUTS_OVR'): CUTS = [tuple(c) for c in json.loads(os.environ['CUTS_OVR'])]
TSHIFT = float(os.environ.get('TSHIFT', '0'))
def shot_at(t):
    i = 0
    while i < len(CUTS) - 1 and t >= CUTS[i + 1][0]: i += 1
    t0, name = CUTS[i]; t1 = CUTS[i + 1][0] if i < len(CUTS) - 1 else max(TOTAL, t0 + 4)
    return name, t0, t1
def set_cam(t):
    name, t0, t1 = shot_at(t); bpy.context.view_layer.update()
    k = (t - t0) / max(.1, t1 - t0); ke = eio(k) if name != 'E_LIST' else k
    p, tg, lens = shot(name, ke); look(cam, p, tg); cam_d.lens = lens
    return name
def lip(i, t):
    L = LIPS.get(i); k = int((t - L['s']) * 30)
    return L['e'][k] if 0 <= k < len(L['e']) else 0.0
SPK = {k: [l['id'] for l in LINES if l['spk'] == k] for k in 'TC'}
def talk(k, t): return min(1.0, sum(lip(i, t) for i in SPK[k]))
def speaking(k, t): return any(l['spk'] == k and l['s'] - .05 <= t <= l['s'] + l['d'] + .05 for l in LINES)
# ---------- per-frame ----------
SH0 = {k: {s: CHR[k][f'sh{s}'].location.copy() for s in (-1, 1)} for k in 'TC'}
CL0 = (CL.location.copy(), Vector(CL.rotation_euler))
def pose(t):
    st = stage_at(t); stage_scene(t, st)
    for k in 'TC':
        r = CHR[k]['root']; r.scale = (1, 1, 1 + .007 * math.sin(t * 2 * math.pi / 4.2 + (k == 'T')))
        yaw, pitch, tilt = [smooth(lambda x, j=j: head_target(k, x)[j], t, .2) for j in range(3)]
        CHR[k]['head'].rotation_euler = (pitch, tilt, yaw)
        A = [arm_angles(k, t - .05 * j) for j in range(3)]
        lift = 0.0
        if k == 'T': lift += .03 * math.sin(clamp((t - SIGH0) / .4) * math.pi / 2) * (1 - eio((t - (SIGH0 + .4)) / .4))
        if k == 'C': lift += .05 * during(t, 'P07', .1, .9, .2, .3) + .03 * during(t, 'P12', 0, 1.1) + .02 * during(t, 'P14', .1, .6)
        for s in (-1, 1):
            sx, sz, ex = [sum(a[s][j] for a in A) / 3 for j in range(3)]
            CHR[k][f'sh{s}'].rotation_euler = (sx, 0, sz * s); CHR[k][f'el{s}'].rotation_euler = (ex, 0, 0)
            CHR[k][f'sh{s}'].location = SH0[k][s] + Vector((0, 0, lift))
        a = talk(k, t) if speaking(k, t) else 0.0
        op = a > .12
        for o, z0 in zip(MO[k], MZ[k]): o.hide_render = not op; o.scale[2] = z0 * (.55 + .7 * a)
        MC[k].hide_render = op
        sad = win(t, SIGH0, TOTAL + 9, .3, .4) if k == 'T' else max(win(t, -1, 3.9, .1, .4) * .6, during(t, 'P12', 0, 1.1) * .85)
        MC[k].scale[2] = MCZ[k] * (1 - 1.3 * sad)
        lid, braise, bang = face(k, t); bl = blink(k, t)
        for e, z0 in zip(EYES[k], EZ[k]): e.scale[2] = z0 * max(.08, min(1.25, lid) * (1 - bl))
        for g_ in GLINT[k]: g_.hide_render = bl > .5 or lid < .4
        for j, b in enumerate(BROWS[k]):
            b.location[2] = BZ0[k][j] + .012 * braise; b.rotation_euler[1] = BR0[k][j] + (-1 if j == 0 else 1) * .2 * bang
    up = during(t, 'P14', .1, 1.0, .3, .4); off = win(t, -1, 3.9, .1, .4)
    CL.rotation_euler = (CL0[1][0] - .1 * up - .05 * off, CL0[1][1], CL0[1][2]); CL.location = CL0[0] + Vector((0, 0, .02 * up))
    g = .009 * eio((t - (GLASS0 + .35)) / .2)
    for o, z0 in zip(GL_OBJS, GL_Z0): o.location.z = z0 + g
    sw = during(t, 'P12', 0, 1.15, .2, .3)
    for o, p0 in zip(SWEAT, SW0): o.hide_render = sw < .1; o.location = p0 + Vector((0, 0, -.04 * ((t * .8) % 1.0)))
    name = set_cam(t)
    cam_d.dof.use_dof = False
    return name
FR = [int(x) for x in os.environ['FRAMES'].split(',')] if os.environ.get('FRAMES') else range(int(os.environ.get('START', '0')), int(os.environ.get('END', str(N))))
BIMG = [im for im in bpy.data.images if im.filepath and os.path.basename(im.filepath) == os.path.basename(os.environ['BOARD_PNG'])][0]
BTEX = [n for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image == BIMG]
BDIR = os.path.join(OUTDIR, 'bframes'); os.makedirs(BDIR, exist_ok=True)
last_board = None; cur_img = BIMG
for f in FR:
    t = f / FPS - TSHIFT; tt = time.time()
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
