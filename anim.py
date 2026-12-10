"""Animate + render frames in Blender.
env: SCALE (0.5 preview), SAMPLES, FPS (24), START/END frame range, OUTDIR, GPU_INDEX, ENGINE, FRAMES (comma list, debug)
files next to this script: scene.py, board.py, tl.json, lips.json, PatrickHand-Regular.ttf"""
import os, sys, json, math, random, time
HERE = os.path.dirname(os.path.abspath(__file__))
SCALE = os.environ.get('SCALE', '.5'); SAMPLES = os.environ.get('SAMPLES', '8')
os.environ['NORENDER'] = '1'; os.environ.setdefault('BOARD_PNG', os.path.join(HERE, 'board.png'))
sys.path.insert(0, HERE)
import board
board.FONT = os.path.join(HERE, 'PatrickHand-Regular.ttf') if os.path.exists(os.path.join(HERE, 'PatrickHand-Regular.ttf')) else '/root/.fonts/PatrickHand-Regular.ttf'
TL = json.load(open(os.path.join(HERE, 'tl.json'))); LIPS = json.load(open(os.path.join(HERE, 'lips.json')))
LN = {l['id']: l for l in TL['lines']}
board.draw(0.0, LN, os.environ['BOARD_PNG'])
sys.argv = ['scene.py', 'WIDE', '/tmp/_x.png', SCALE, SAMPLES]
exec(compile(open(os.path.join(HERE, 'scene.py')).read(), 'scene.py', 'exec'))

FPS = int(os.environ.get('FPS', '24')); TOTAL = TL['total']; N = int(TOTAL * FPS)
OUTDIR = os.environ.get('OUTDIR', os.path.join(HERE, 'frames')); os.makedirs(OUTDIR, exist_ok=True)
clamp = lambda x, a=0.0, b=1.0: max(a, min(b, x))
eio = lambda x: .5 - .5 * math.cos(math.pi * clamp(x))
pr = lambda t, a, d: clamp((t - a) / d)
def mood(t, i, a=.25, b=.35):
    l = LN[i]; return eio(pr(t, l['s'] - a, a)) * (1 - eio(pr(t, l['s'] + l['d'] + .2, b)))
def lip(i, t):
    L = LIPS.get(i)
    if not L: return 0.0
    k = int((t - L['s']) * 30)
    return L['e'][k] if 0 <= k < len(L['e']) else 0.0
SPK = {'T': [l['id'] for l in TL['lines'] if l['spk'] == 'T'], 'C': [l['id'] for l in TL['lines'] if l['spk'] == 'C']}
talk = lambda k, t: min(1.0, sum(lip(i, t) for i in SPK[k]))
def _win(l):
    L = LIPS.get(l['id'])
    return (L['s'], len(L['e']) / 30) if L else (l['s'], l['d'])
def speaking(k, t): return any(l['spk'] == k and _win(l)[0] - .05 <= t <= sum(_win(l)) + .05 for l in TL['lines'])
def smooth(f, t, w=.3, n=7): return sum(f(t - w * j / (n - 1)) for j in range(n)) / n

# ---------- targets (yaw = head turn, pitch = nod) ----------
BOARDLINES = ('t02', 't04', 't07', 't10')
def head_T(t):
    b = max(mood(t, i) for i in BOARDLINES) * .85
    yaw = -.32 * (1 - b) + -.75 * b + .05 * math.sin(t * .9)
    pitch = -.1 * b + .03 * math.sin(t * 1.3 + 1)
    tilt = .07 * mood(t, 't12') - .06 * mood(t, 'c03', .1, .2) + .05 * math.sin(t * .6)
    return yaw, pitch, tilt
def head_C(t):
    b = max(mood(t, 't07') * .8, mood(t, 't10') * .9, mood(t, 't02') * .5)
    yaw = .3 * (1 - b) + .62 * b + .04 * math.sin(t * .7 + 2)
    pitch = -.12 * b + .1 * mood(t, 'c11', .4, .4) + .03 * math.sin(t * 1.1)
    tilt = -.07 * mood(t, 'c13') + .06 * mood(t, 'c11', .4, .4) - .05 * max(mood(t, 'c03'), mood(t, 'c05'))
    return yaw, pitch, tilt

# ---------- arms ----------
def arms_T(t):
    point = max(mood(t, 't07', .3, .4) * .9, mood(t, 't10', .3, .4), mood(t, 't02', .3, .3) * .6)
    expl = max(mood(t, 't06'), mood(t, 't12'), mood(t, 't09')) * .8
    wob = math.sin(t * 5.2) * .5 + .5
    # (shoulder x, shoulder z, elbow x) per side, radians
    r = (-1.15 * point - .35 * expl * wob, -.25 * point, -.9 * point - .9 * expl * wob)
    l = (-.3 * expl * (1 - wob), 0.0, -.8 * expl * (1 - wob))
    return {-1: r, 1: l}
def arms_C(t):
    shrug = mood(t, 'c13', .2, .3); ask = mood(t, 'c01', .2, .3); fair = mood(t, 'c15', .2, .4)
    wob = math.sin(t * 4.3) * .5 + .5
    a = (-.45 * shrug - .5 * ask * wob - .35 * fair, .25 * shrug, -.9 * shrug - .8 * ask * wob - .6 * fair)
    return {-1: a, 1: (-.45 * shrug, -.25 * shrug, -.9 * shrug)}

# ---------- expressions ----------
EYES = {k: [bpy.data.objects[f'{k}_eye{s}'] for s in (-1, 1)] for k in 'TC'}
GLINT = {k: [bpy.data.objects[f'{k}_glint{s}'] for s in (-1, 1)] + [bpy.data.objects[f'{k}_glint2{s}'] for s in (-1, 1)] for k in 'TC'}
BROWS = {k: [bpy.data.objects[f'{k}_brow{s}'] for s in (-1, 1)] for k in 'TC'}
EZ = {k: [e.scale[2] for e in EYES[k]] for k in 'TC'}
BZ0 = {k: [b.location[2] for b in BROWS[k]] for k in 'TC'}
BR0 = {k: [b.rotation_euler[1] for b in BROWS[k]] for k in 'TC'}
MO = {k: [bpy.data.objects[n] for n in ([f'{k}_mouth', f'{k}_teeth'] + (['T_lipline'] if k == 'T' else []))] for k in 'TC'}
MC = {k: bpy.data.objects[f'{k}_mclosed'] for k in 'TC'}
MZ = {k: [o.scale[2] for o in MO[k]] for k in 'TC'}
random.seed(7); BLINKS = {k: [] for k in 'TC'}
for k in 'TC':
    x = random.uniform(.5, 2)
    while x < TOTAL: BLINKS[k].append(x); x += random.uniform(2.2, 4.8)
def blink(k, t):
    for b in BLINKS[k]:
        if b <= t <= b + .16: return 1 - abs((t - b) / .08 - 1)
    return 0.0
def lids(k, t):
    if k == 'C':
        dead = max(mood(t, 'c03'), mood(t, 'c05'), mood(t, 'c01') * .6, mood(t, 't14') * .5); soft = mood(t, 'c11', .4, .4)
        return 1 - dead * .4 - soft * .2, dead, soft
    dry = max(mood(t, 't14'), mood(t, 't16', .3, .3)); defl = max(mood(t, 'c03', .1, .2) * .7, mood(t, 't04') * .8, mood(t, 'c05', .1, .3) * .6)
    return 1 - dry * .35 - defl * .1, dry, defl

# ---------- camera ----------
HC = Vector(bpy.data.objects['C_head'].matrix_world.translation); HT = Vector(bpy.data.objects['T_head'].matrix_world.translation)
FWD = {k: (CHR[k]['root'].matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized() for k in 'TC'}
def shot(name):
    if name == 'WIDE': return Vector((0, -5.4, 1.75)), Vector((0, 2.0, 1.72)), 30, 4.5, 6.3, .45
    if name == 'BOARD': return Vector((0, -2.5, BZ)), Vector((0, WALL_Y, BZ)), 30, 4.0, 6.5, .35
    h, k, sx = (HC, 'C', .35) if name == 'CUC' else (HT, 'T', -.35)
    p = h + FWD[k] * 2.3 + Vector((sx, 0, .02)); return p, h + Vector((0, 0, -.1)), 42, 2.2, (h - p).length, .22
CUTS = TL['cuts']
def cam_at(t):
    i = 0
    while i < len(CUTS) - 1 and t >= CUTS[i + 1][0]: i += 1
    t0, name = CUTS[i]; t1 = CUTS[i + 1][0] if i < len(CUTS) - 1 else TOTAL
    p, tg, lens, fs, fd, push = shot(name); k = eio((t - t0) / max(.1, t1 - t0)); d = (tg - p).normalized()
    return p + d * push * k, tg, lens, fs, fd - push * k

BIMG = [im for im in bpy.data.images if im.filepath and os.path.basename(im.filepath) == os.path.basename(os.environ['BOARD_PNG'])][0]
def pose(t):
    for k, hf in (('T', head_T), ('C', head_C)):
        yaw, pitch, tilt = [smooth(lambda x, j=j: hf(x)[j], t) for j in range(3)]
        CHR[k]['head'].rotation_euler = (pitch, tilt, yaw)
        am = arms_T if k == 'T' else arms_C
        for s in (-1, 1):
            sx, sz, ex = [smooth(lambda x, j=j, s=s: am(x)[s][j], t, .25) for j in range(3)]
            CHR[k][f'sh{s}'].rotation_euler = (sx, 0, sz * s); CHR[k][f'el{s}'].rotation_euler = (ex, 0, 0)
        CHR[k]['root'].scale = (1, 1, 1 + .007 * math.sin(t * 2 * math.pi / 4.2 + (k == 'T')))
        a = talk(k, t) if speaking(k, t) else 0.0
        op = a > .12
        for o, z0 in zip(MO[k], MZ[k]): o.hide_render = not op; o.scale[2] = z0 * (.55 + .7 * a)
        MC[k].hide_render = op
        lid, e1, e2 = lids(k, t); bl = blink(k, t)
        for e, z0 in zip(EYES[k], EZ[k]): e.scale[2] = z0 * max(.08, lid * (1 - bl))
        for g in GLINT[k]: g.hide_render = bl > .5
        for j, b in enumerate(BROWS[k]):
            sgn = -1 if j == 0 else 1
            if k == 'C': b.location[2] = BZ0[k][j] - .012 * e1 + .01 * e2; b.rotation_euler[1] = BR0[k][j] + sgn * (-.15 * e1 + .2 * e2)
            else: b.location[2] = BZ0[k][j] + .01 * mood(t, 't06') - .006 * e1; b.rotation_euler[1] = BR0[k][j] + sgn * (.18 * e2 - .1 * e1)
    p, tg, lens, fs, fd = cam_at(t); look(cam, p, tg); cam_d.lens = lens; cam_d.dof.aperture_fstop = fs; cam_d.dof.focus_distance = fd


CROP = os.environ.get('CROP') == '1'; BOXES = {}
RW = int(S.render.resolution_x * S.render.resolution_percentage / 100); RH = int(S.render.resolution_y * S.render.resolution_percentage / 100)
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
def mouth_box():
    """One pixel box per character whose mouth is on screen (top-left origin handled by caller)."""
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for k in 'TC':
        if CHR[k]['root'].hide_render: continue
        xs, ys = [], []
        for o in [o for o in MO[k] + [MC[k]] if o.type == 'MESH']:   # curve bound boxes are stale after re-centring
            oe = o.evaluated_get(dg)
            for c in oe.bound_box:
                v = world_to_camera_view(S, cam, oe.matrix_world @ Vector(c))
                if v.z > 0: xs.append(v.x); ys.append(v.y)
        if not xs: continue
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        if not (0 <= cx <= 1 and 0 <= cy <= 1): continue
        w = max(xs) - min(xs); px, py = w * 1.0 + .012, w * .9 * RW / RH + .01   # margin from mouth width: covers open and closed shapes
        x0, x1 = max(0, min(xs) - px), min(1, max(xs) + px); y0, y1 = max(0, min(ys) - py), min(1, max(ys) + py)
        X0, X1, Y0, Y1 = int(x0 * RW), int(math.ceil(x1 * RW)), int(y0 * RH), int(math.ceil(y1 * RH))
        if X1 - X0 >= 8 and Y1 - Y0 >= 8: out.append((k, X0, Y0, X1, Y1))
    return out
FR = [int(x) for x in os.environ['FRAMES'].split(',')] if os.environ.get('FRAMES') else range(int(os.environ.get('START', '0')), int(os.environ.get('END', str(N))))
last_board = None
# board texture: Cycles persistent data caches images, so each change becomes a fresh datablock
BTEX = [n for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image == BIMG]
BDIR = os.path.join(os.path.dirname(os.environ['BOARD_PNG']), 'bframes'); os.makedirs(BDIR, exist_ok=True)
# characters leave the frame in the board close-up (their heads peeked in at the bottom)
MANAGED = set(o for k in MO for o in MO[k]) | set(MC.values()) | set(o for k in GLINT for o in GLINT[k])
CHAR_OBJS = [o for k in CHR for o in [CHR[k]['root']] + list(CHR[k]['root'].children_recursive)]
BASE_HIDE = {o: o.hide_render for o in CHAR_OBJS}
def shot_name(t):
    i = 0
    while i < len(CUTS) - 1 and t >= CUTS[i + 1][0]: i += 1
    return CUTS[i][1]
cur_img = BIMG
for f in FR:
    t = f / FPS; t0 = time.time()
    bp = os.path.join(BDIR, f'b_{f:05d}.png')
    board.draw(t, LN, bp)
    sig = open(bp, 'rb').read()
    if sig != last_board:
        old = cur_img; cur_img = bpy.data.images.load(bp, check_existing=False)
        for n in BTEX: n.image = cur_img
        if old is not BIMG and old.users == 0: bpy.data.images.remove(old)
        last_board = sig
    pose(t)
    hide = shot_name(t) == 'BOARD'
    for o in CHAR_OBJS:
        if hide: o.hide_render = True
        elif o not in MANAGED: o.hide_render = BASE_HIDE[o]
    bpy.context.view_layer.update()
    if CROP:
        boxes = mouth_box(); WANT = os.environ.get('CROP_CHARS', 'TC')
        boxes = [b for b in boxes if b[0] in WANT]
        if not boxes: print(f'SKIP {f}', flush=True); continue
        S.render.use_border = True; S.render.use_crop_to_border = True; BOXES[f] = []
        for k, x0, y0, x1, y1 in boxes:
            S.render.border_min_x, S.render.border_max_x = x0 / RW, x1 / RW
            S.render.border_min_y, S.render.border_max_y = y0 / RH, y1 / RH
            S.render.filepath = f'{OUTDIR}/p_{f:05d}_{k}.png'; bpy.ops.render.render(write_still=True)
            BOXES[f].append([k, x0, RH - y1, x1, RH - y0])   # top-left pixel box for compositing
        json.dump(BOXES, open(f'{OUTDIR}/boxes.json', 'w'))
    else:
        S.render.filepath = f'{OUTDIR}/f_{f:05d}.png'; bpy.ops.render.render(write_still=True)
    print(f'FRAME {f} {time.time() - t0:.2f}s', flush=True)
print('ANIM_DONE', flush=True)
