"""Cinematic render helpers: real motion blur + automatic depth of field for our per-frame render loop.
Usage in the render loop, instead of  `name = pose(t)`:
    name = cine.frame(pose, t, FPS)
Motion blur: poses the scene half a frame either side of t, keys only what moved (linear keys around the
current scene frame, which the loop never changes), renders with Cycles motion blur, then removes those keys.
Depth of field: focuses on the character head nearest the centre of frame, else on whatever the centre ray hits."""
import os, math, bpy
from mathutils import Vector

S = bpy.context.scene
SHUTTER = float(os.environ.get('CINE_SHUTTER', '.5'))      # 180-degree shutter
FSTOP = float(os.environ.get('CINE_FSTOP', '3.2'))
BLUR = os.environ.get('CINE_BLUR', '1') == '1'
DOF = os.environ.get('CINE_DOF', '1') == '1'
HEADS = []          # filled by setup(): list of objects to prefer as focus targets

def setup(CHR=None, extra=()):
    S.render.use_motion_blur = BLUR
    S.render.motion_blur_shutter = SHUTTER
    try: S.render.motion_blur_position = 'CENTER'
    except Exception: pass
    HEADS.clear()
    if CHR:
        for k, d in CHR.items():
            if 'head' in d: HEADS.append(d['head'])
    HEADS.extend(extra)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'

def _snap():
    return {o: (o.location.copy(), o.rotation_euler.copy(), o.scale.copy()) for o in S.objects if not o.hide_render or o.type == 'CAMERA'}

PATHS = ('location', 'rotation_euler', 'scale')
def _differs(a, b, eps=1e-5):
    return any((x - y).length > eps for x, y in ((a[0], b[0]), (Vector(a[1]), Vector(b[1])), (a[2], b[2])))

def focus(cam=None):
    cam = cam or S.camera
    if not cam or not DOF: return None
    d = cam.data; d.dof.use_dof = True; d.dof.aperture_fstop = FSTOP
    m = cam.matrix_world; p = m.translation; fwd = (m.to_3x3() @ Vector((0, 0, -1))).normalized()
    best = None
    for h in HEADS:
        if h.hide_render: continue
        v = h.matrix_world.translation - p; dist = v.length
        if dist < .05: continue
        ang = fwd.angle(v)
        if ang < math.radians(14) and (best is None or ang < best[0]): best = (ang, v.dot(fwd))
    if best: d.dof.focus_distance = max(.1, best[1]); return best[1]
    hit, loc, *_ = S.ray_cast(bpy.context.view_layer.depsgraph, p + fwd * .05, fwd)
    dist = (loc - p).length if hit else 6.0
    d.dof.focus_distance = max(.1, dist); return dist

def frame(pose, t, fps):
    """Pose the scene for time t (with motion-blur keys) and set focus. Returns pose(t)'s return value."""
    if not BLUR:
        name = pose(t); bpy.context.view_layer.update(); focus(); return name
    h = SHUTTER / fps / 2.0
    pose(t - h); a = _snap()
    pose(t + h); b = _snap()
    name = pose(t)
    F0 = S.frame_current; keyed = []
    for o, ta in a.items():
        tb = b.get(o)
        if tb is None or not _differs(ta, tb): continue
        cur = (o.location.copy(), o.rotation_euler.copy(), o.scale.copy())
        for fr, tr in ((F0 - SHUTTER / 2, ta), (F0 + SHUTTER / 2, tb)):
            o.location, o.rotation_euler, o.scale = tr
            for pth in PATHS: o.keyframe_insert(pth, frame=fr)
        o.location, o.rotation_euler, o.scale = cur
        keyed.append(o)
    frame.keyed = keyed
    bpy.context.view_layer.update(); focus()
    return name

def cleanup():
    """Call after the render: removes the temporary motion-blur keys (other animation on the object is kept)."""
    F0 = S.frame_current
    for o in getattr(frame, 'keyed', []):
        for pth in PATHS:
            for fr in (F0 - SHUTTER / 2, F0 + SHUTTER / 2):
                try: o.keyframe_delete(pth, frame=fr)
                except Exception: pass
    frame.keyed = []

# ---------- camera motion helpers (call after the shot's camera is placed each frame) ----------
def _smooth_noise(t, seed):
    # sum of a few slow sines = cheap smooth 'handheld' noise, repeatable per seed
    return sum(math.sin(t * f + seed * p) * a for f, p, a in ((.7, 1.3, .5), (1.3, 2.1, .3), (2.9, .7, .2)))

def drift(cam, t, amp=.012, rot=.0035):
    """Subtle living-camera float so no shot is ever perfectly static."""
    cam.location.x += amp * _smooth_noise(t, 1); cam.location.z += amp * .7 * _smooth_noise(t, 2)
    cam.rotation_euler.x += rot * _smooth_noise(t, 3); cam.rotation_euler.z += rot * _smooth_noise(t, 4)

def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

def move(p0, p1, t, a, b):
    """Eased position between two camera positions over [a, b] seconds (push-ins, slides, pull-backs)."""
    u = ease((t - a) / max(1e-6, b - a)); return Vector(p0).lerp(Vector(p1), u)

def orbit(center, radius, height, ang0, ang1, t, a, b):
    """Eased orbit around a point (angles in degrees, 0 = in front of the character, i.e. -y)."""
    u = ease((t - a) / max(1e-6, b - a)); ang = math.radians(ang0 + (ang1 - ang0) * u)
    c = Vector(center); return c + Vector((math.sin(ang) * radius, -math.cos(ang) * radius, height))

def punch(cam, t, at, dur=.25, amount=.06):
    """Quick lens punch-in on a beat (comedy hit / realisation)."""
    if at <= t <= at + dur:
        k = math.sin(math.pi * (t - at) / dur); cam.data.lens *= (1 + amount * k)
