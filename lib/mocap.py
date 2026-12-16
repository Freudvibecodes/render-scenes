"""Mixamo mocap -> our pivot rig (hip/knee/sh/el/head empties).
load(fbx) samples the clip into per-joint quaternions (in our rig's local frames);
pose(kind, clip, t, w, joints) blends the clip into the current rotations at time t (seconds into the clip).
Joints: sh, el (arms, relative to chest), hip, knee (legs, relative to pelvis), head (relative to chest)."""
import bpy, math
from mathutils import Vector, Quaternion, Matrix

P = 'mixamorig:'
ARM_FRAME = 'pelvis'  # our torso is rigid/upright, so arms follow the pelvis frame (keeps hands where the mocap actor's hands really are)
def _rest_dirs(kind):
    W = .86 if kind == 'T' else 1.0; DZ = .05 if kind == 'T' else 0.0
    d = {}
    for s in (-1, 1):
        sh = Vector((s * .25 * W, .04, 1.04 + DZ)); el = Vector((s * .3 * W, -.02, .8 + DZ * .6)); hd = Vector((s * .16 * W, -.31, .645))
        hip = Vector((s * .11 * W, .02, .56)); kn = Vector((s * .12 * W, -.37, .55)); ft = Vector((s * .125 * W, -.42, .14))
        d[f'sh{s}'] = (el - sh).normalized(); d[f'el{s}'] = (hd - el).normalized()
        d[f'hip{s}'] = (kn - hip).normalized(); d[f'knee{s}'] = (ft - kn).normalized()
    return d

def load(path):
    """Returns dict: fps, n, frames=[{bone: (head, tail, rot)}] in world space of the imported armature."""
    before = set(bpy.data.objects); acts = set(bpy.data.actions)
    bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=True)
    new = [o for o in bpy.data.objects if o not in before]
    arm = [o for o in new if o.type == 'ARMATURE'][0]
    a = arm.animation_data.action; f0, f1 = int(a.frame_range[0]), int(a.frame_range[1])
    sc = bpy.context.scene; keep = sc.frame_current
    names = ['Hips', 'Spine2', 'Head', 'LeftArm', 'LeftForeArm', 'LeftHand', 'RightArm', 'RightForeArm', 'RightHand',
             'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'RightUpLeg', 'RightLeg', 'RightFoot']
    mw = arm.matrix_world.to_quaternion()
    rest = {n: (mw @ arm.data.bones[P + n].matrix_local.to_quaternion()) for n in ('Hips', 'Spine2', 'Head')}
    frames = []
    for f in range(f0, f1 + 1):
        sc.frame_set(f); fr = {}
        for n in names:
            pb = arm.pose.bones[P + n]; m = arm.matrix_world @ pb.matrix
            fr[n] = (m.to_translation(), m.to_quaternion())
        frames.append(fr)
    sc.frame_set(keep)
    for o in new: bpy.data.objects.remove(o, do_unlink=True)
    for ac in set(bpy.data.actions) - acts: bpy.data.actions.remove(ac)
    return {'fps': 30, 'n': len(frames), 'frames': frames, 'rest': rest, 'cache': {}}

def _solve(clip, kind, i):
    key = (kind, i, ARM_FRAME)
    if key in clip['cache']: return clip['cache'][key]
    fr = clip['frames'][i]; R = clip['rest']; RD = _rest_dirs(kind)
    chest = R['Spine2'] @ fr['Spine2'][1].inverted()   # undo chest motion -> chest at rest (upright, facing -y)
    pelv = R['Hips'] @ fr['Hips'][1].inverted()
    out = {}
    for s, side in ((1, 'Left'), (-1, 'Right')):
        af = chest if ARM_FRAME == 'chest' else pelv
        ua = af @ (fr[side + 'ForeArm'][0] - fr[side + 'Arm'][0]); fa = af @ (fr[side + 'Hand'][0] - fr[side + 'ForeArm'][0])
        qs = RD[f'sh{s}'].rotation_difference(ua.normalized())
        qe = RD[f'el{s}'].rotation_difference((qs.inverted() @ fa).normalized())
        th = pelv @ (fr[side + 'Leg'][0] - fr[side + 'UpLeg'][0]); sn = pelv @ (fr[side + 'Foot'][0] - fr[side + 'Leg'][0])
        qh = RD[f'hip{s}'].rotation_difference(th.normalized())
        qk = RD[f'knee{s}'].rotation_difference((qh.inverted() @ sn).normalized())
        out[f'sh{s}'], out[f'el{s}'], out[f'hip{s}'], out[f'knee{s}'] = qs, qe, qh, qk
    out['head'] = chest @ fr['Head'][1] @ R['Head'].inverted()
    # chest lean relative to pelvis (optional, for a root sway)
    out['lean'] = pelv.inverted() @ chest.inverted()
    clip['cache'][key] = out; return out

def sample(clip, kind, t, loop=True):
    x = t * clip['fps']; n = clip['n']
    if loop: x = x % (n - 1)
    else: x = max(0.0, min(n - 1.001, x))
    i = int(x); u = x - i
    a, b = _solve(clip, kind, i), _solve(clip, kind, min(i + 1, n - 1))
    return {k: a[k].slerp(b[k], u) for k in a}

def pose(CHR, kind, clip, t, w=1.0, joints=('sh', 'el', 'hip', 'knee', 'head'), head_w=.6, loop=True):
    if w <= 0: return
    q = sample(clip, kind, t, loop)
    for k, ob in CHR[kind].items():
        base = k[:-2] if k.endswith('-1') else (k[:-1] if k[-1] == '1' else k)
        if base not in joints or k not in q: continue
        cur = ob.rotation_euler.to_quaternion(); ww = w * (head_w if base == 'head' else 1.0)
        tgt = q[k]
        if cur.dot(tgt) < 0: tgt = -tgt
        ob.rotation_euler = cur.slerp(tgt, ww).to_euler('XYZ', ob.rotation_euler)
