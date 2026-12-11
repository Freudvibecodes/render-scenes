"""5-second opener: glide into the room, Sam waves, Nora nods. env: SCALE, SAMPLES, FRAMES/START/END, OUTDIR, ENGINE, GPU_INDEX"""
import os, sys, json, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
SCALE = os.environ.get('SCALE', '1'); SAMPLES = os.environ.get('SAMPLES', '16')
os.environ['NORENDER'] = '1'; os.environ['LANDSCAPE'] = '1'
os.environ.setdefault('BOARD_PNG', os.path.join(HERE, 'board_op.png'))
sys.path.insert(0, HERE)
import board_intro as board
fp = os.path.join(HERE, 'PatrickHand-Regular.ttf')
if os.path.exists(fp): board.FONT = fp
LN = {l['id']: l for l in json.load(open(os.path.join(HERE, 'tl_lines.json')))['lines']}
board.draw(LN['L17']['s'] + LN['L17']['d'] + .5, LN, os.environ['BOARD_PNG'])   # finished logo page
sys.argv = ['scene.py', 'WIDE', '/tmp/_x.png', SCALE, SAMPLES]
exec(compile(open(os.path.join(HERE, 'scene.py')).read(), 'scene.py', 'exec'))
from mathutils import Vector, Euler
FPS = 24; N = 120
OUTDIR = os.environ.get('OUTDIR', os.path.join(HERE, 'op')); os.makedirs(OUTDIR, exist_ok=True)
clamp = lambda x, a=0.0, b=1.0: max(a, min(b, x)); eio = lambda x: .5 - .5 * math.cos(math.pi * clamp(x))
def win(t, a, b, ra=.3, rb=.35): return eio((t - (a - ra)) / ra) * (1 - eio((t - b) / rb))
def arm_geo(k, s):
    W = .86 if k == 'T' else 1.0; DZ = .05 if k == 'T' else 0.0
    return Vector((s * .25 * W, .04, 1.04 + DZ)), Vector((s * .3 * W, -.02, .8 + DZ * .6)), Vector((s * .16 * W, -.31, .645))
def fk(k, s, a):
    sh, el, hd = arm_geo(k, s); sx, sz, ex = a
    return sh + Euler((sx, 0, sz * s)).to_matrix() @ ((el - sh) + Euler((ex, 0, 0)).to_matrix() @ (hd - el))
def ik(k, s, tgt):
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
    return a
WAVE = ik('C', -1, (-.44, -.2, 1.5))
for n in ['C_bag', 'C_bagband', 'C_chip', 'C_phone', 'C_screen']: bpy.data.objects[n].hide_render = True
for k in 'TC':
    for n in ([f'{k}_mouth', f'{k}_teeth'] + (['T_lipline'] if k == 'T' else [])): bpy.data.objects[n].hide_render = True
    bpy.data.objects[f'{k}_mclosed'].hide_render = False
EYES = {k: [bpy.data.objects[f'{k}_eye{s}'] for s in (-1, 1)] for k in 'TC'}; EZ = {k: [e.scale[2] for e in EYES[k]] for k in 'TC'}
GL = {k: [bpy.data.objects[f'{k}_glint{s}'] for s in (-1, 1)] + [bpy.data.objects[f'{k}_glint2{s}'] for s in (-1, 1)] for k in 'TC'}
BROWS = {k: [bpy.data.objects[f'{k}_brow{s}'] for s in (-1, 1)] for k in 'TC'}; BZ0 = {k: [b.location[2] for b in BROWS[k]] for k in 'TC'}
BLINK = {'C': [1.1, 4.2], 'T': [.6, 3.3]}
def blink(k, t):
    for b in BLINK[k]:
        if b <= t <= b + .16: return 1 - abs((t - b) / .08 - 1)
    return 0.0
def pose(t):
    look = eio((t - .7) / .7)
    hC, hT = CHR['C']['head'], CHR['T']['head']
    nod = .1 * math.sin(clamp((t - 2.3) / .6) * math.pi)
    hC.rotation_euler = (.03 * math.sin(t * 1.3), -.05 * look, .3 * (1 - look) - .55 * look)
    hT.rotation_euler = (nod + .02 * math.sin(t), .06 * look, -.32 * (1 - look) + .42 * look)
    w = win(t, 1.9, 3.5, .35, .4); osc = .25 * math.sin((t - 1.9) * 11) * w
    CHR['C']['sh-1'].rotation_euler = (WAVE[0] * w, 0, -(WAVE[1] * w + osc)); CHR['C']['el-1'].rotation_euler = (WAVE[2] * w, 0, 0)
    for k in 'TC':
        CHR[k]['root'].scale = (1, 1, 1 + .007 * math.sin(t * 2 * math.pi / 4.2 + (k == 'T')))
        bl = blink(k, t)
        for e, z0 in zip(EYES[k], EZ[k]): e.scale[2] = z0 * max(.08, 1 - bl)
        for g in GL[k]: g.hide_render = bl > .5
        for j, b in enumerate(BROWS[k]): b.location[2] = BZ0[k][j] + .008 * look
    k = eio(t / 5.0)
    p = Vector((0, -7.0, 2.55)).lerp(Vector((0, -5.6, 1.95)), k); tg = Vector((0, 2.0, 2.05)).lerp(Vector((0, 2.0, 1.85)), k)
    look_at = tg; cam.location = p; cam.rotation_euler = (look_at - p).to_track_quat('-Z', 'Y').to_euler(); cam_d.lens = 25; cam_d.dof.use_dof = False
FR = [int(x) for x in os.environ['FRAMES'].split(',')] if os.environ.get('FRAMES') else range(int(os.environ.get('START', '0')), int(os.environ.get('END', str(N))))
for f in FR:
    t0 = time.time(); pose(f / FPS); bpy.context.view_layer.update()
    S.render.filepath = f'{OUTDIR}/o_{f:04d}.png'; bpy.ops.render.render(write_still=True)
    print(f'FRAME {f} {time.time() - t0:.2f}s', flush=True)
print('OPENER_DONE', flush=True)
