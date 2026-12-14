"""Blender scene builder: room, two characters, whiteboard, lights, cameras.
Usage: python3 scene.py <shot> <out.png> [scale] [samples]
"""
import bpy, bmesh, math, sys, os, time
from mathutils import Vector, Matrix, Euler

SHOT = sys.argv[1] if len(sys.argv) > 1 else 'WIDE'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/home/claude/bl/out.png'
SCALE = float(sys.argv[3]) if len(sys.argv) > 3 else .5
SAMPLES = int(sys.argv[4]) if len(sys.argv) > 4 else 48
BOARD_PNG = os.environ.get('BOARD_PNG', '/home/claude/bl/board_36.png')
ENGINE = os.environ.get('ENGINE', 'CYCLES_CPU')
ANIM = int(os.environ.get('ANIM', '0'))
OUTDIR = os.environ.get('OUTDIR', '/home/claude/bl/frames')

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
C = S.collection
rad = math.radians

# ---------------- materials ----------------
MATS = {}
def mat(name, color='#ff00ff', rough=.6, sss=0.0, metal=0.0, spec=.5, bump=0.0, bump_scale=60.0, coat=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    c = tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = tuple((x / 12.92) if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)
    b.inputs['Base Color'].default_value = (*lin, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Specular IOR Level'].default_value = spec
    if coat: b.inputs['Coat Weight'].default_value = coat
    if sss:
        b.inputs['Subsurface Weight'].default_value = sss
        b.inputs['Subsurface Radius'].default_value = (1.0, .35, .2)
        b.inputs['Subsurface Scale'].default_value = .03
    if bump:
        n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = bump_scale; n.inputs['Detail'].default_value = 8
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
        nt.links.new(n.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    MATS[name] = m; return m

def emis(name, color, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    o = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission')
    c = tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)); e.inputs['Color'].default_value = (*[x ** 2.2 for x in c], 1); e.inputs['Strength'].default_value = strength
    nt.links.new(e.outputs[0], o.inputs[0]); return m

# ---------------- geometry helpers ----------------
def new_obj(name, bm, m=None, parent=None, smooth=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth:
        for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); C.objects.link(ob)
    if m: me.materials.append(m)
    if parent: ob.parent = parent
    return ob

def rbox(name, size, loc, m, bev=.04, rot=(0, 0, 0), taper=(1, 1), parent=None, seg=5, subsurf=0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
        if v.co.z > 0: v.co.x *= taper[0]; v.co.y *= taper[1]
    ob = new_obj(name, bm, m, parent)
    ob.location = loc; ob.rotation_euler = Euler([rad(a) for a in rot])
    md = ob.modifiers.new('bev', 'BEVEL'); md.width = bev; md.segments = seg; md.limit_method = 'NONE'; md.harden_normals = True
    if subsurf: s = ob.modifiers.new('sub', 'SUBSURF'); s.levels = s.render_levels = subsurf
    return ob

def ell(name, r, loc, m, scale=(1, 1, 1), parent=None, seg=40, rot=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    ob = new_obj(name, bm, m, parent); ob.location = loc; ob.scale = scale; ob.rotation_euler = Euler([rad(a) for a in rot]); return ob

def capsule(name, p1, p2, r, m, parent=None, r2=None):
    p1, p2 = Vector(p1), Vector(p2); L = (p2 - p1).length; r2 = r if r2 is None else r2
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1)
    for v in bm.verts:
        top = v.co.z >= 0; rr = r2 if top else r
        v.co.x *= rr; v.co.y *= rr; v.co.z = v.co.z * rr + (L / 2 if top else -L / 2)
    ob = new_obj(name, bm, m, parent)
    ob.location = (p1 + p2) / 2
    ob.rotation_euler = (p2 - p1).to_track_quat('Z', 'Y').to_euler()
    return ob

def cyl(name, r, h, loc, m, parent=None, rot=(0, 0, 0), seg=40, bev=0.0):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=h)
    ob = new_obj(name, bm, m, parent); ob.location = loc; ob.rotation_euler = Euler([rad(a) for a in rot])
    if bev: md = ob.modifiers.new('bev', 'BEVEL'); md.width = bev; md.segments = 4; md.limit_method = 'ANGLE'; md.harden_normals = True
    return ob

def torus(name, R, r, loc, m, parent=None, rot=(90, 0, 0), arc=360):
    bm = bmesh.new(); segs = 48; rs = 12
    verts = []
    for i in range(segs + (0 if arc == 360 else 1)):
        a = rad(arc) * i / segs; ring = []
        for j in range(rs):
            b = 2 * math.pi * j / rs
            ring.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
        verts.append(ring)
    n = len(verts)
    for i in range(n if arc == 360 else n - 1):
        a, b2 = verts[i], verts[(i + 1) % n]
        for j in range(rs): bm.faces.new((a[j], a[(j + 1) % rs], b2[(j + 1) % rs], b2[j]))
    ob = new_obj(name, bm, m, parent); ob.location = loc; ob.rotation_euler = Euler([rad(a) for a in rot]); return ob

def curve_tube(name, pts, r, m, parent=None):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 4; cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts): bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    ob = bpy.data.objects.new(name, cu); C.objects.link(ob); cu.materials.append(m)
    if parent: ob.parent = parent
    return ob

def empty(name, loc=(0, 0, 0), rotz=0, parent=None):
    e = bpy.data.objects.new(name, None); C.objects.link(e); e.location = loc; e.rotation_euler = (0, 0, rad(rotz))
    if parent: e.parent = parent
    return e

# ---------------- ROOM ----------------
WALL_Y = 4.0
def wall_mat():
    m = bpy.data.materials.new('wall'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = -.04; mr.inputs['From Max'].default_value = .04
    nt.links.new(sep.outputs['X'], mr.inputs['Value'])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = (.62, .25, .13, 1)   # warm terracotta
    mix.inputs['B'].default_value = (.035, .075, .16, 1)  # deep blue
    nt.links.new(mr.outputs['Result'], mix.inputs['Factor'])
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3; nz.inputs['Detail'].default_value = 6
    mul = nt.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs['Factor'].default_value = .12
    nt.links.new(mix.outputs['Result'], mul.inputs['A']); nt.links.new(nz.outputs['Color'], mul.inputs['B'])
    nt.links.new(mul.outputs['Result'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .92; b.inputs['Specular IOR Level'].default_value = .2
    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 140; bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .06
    nt.links.new(n2.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m
WALL = wall_mat()

def floor_mat():
    m = bpy.data.materials.new('floor'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); br = nt.nodes.new('ShaderNodeTexBrick')
    br.offset = .5; br.inputs['Scale'].default_value = 1.0; br.inputs['Mortar Size'].default_value = .004
    br.inputs['Brick Width'].default_value = 1.6; br.inputs['Row Height'].default_value = .16
    br.inputs['Color1'].default_value = (.30, .14, .065, 1); br.inputs['Color2'].default_value = (.24, .11, .05, 1); br.inputs['Mortar'].default_value = (.06, .03, .015, 1)
    nt.links.new(tc.outputs['Object'], br.inputs['Vector'])
    wv = nt.nodes.new('ShaderNodeTexWave'); wv.inputs['Scale'].default_value = 2.5; wv.inputs['Distortion'].default_value = 6; nt.links.new(tc.outputs['Object'], wv.inputs['Vector'])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = .25
    nt.links.new(br.outputs['Color'], mx.inputs['A']); nt.links.new(wv.outputs['Color'], mx.inputs['B'])
    nt.links.new(mx.outputs['Result'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .42
    return m
FLOOR = floor_mat()

def plane(name, w, h, loc, rot, m):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=.5)
    for v in bm.verts: v.co.x *= w; v.co.y *= h
    ob = new_obj(name, bm, m, smooth=False); ob.location = loc; ob.rotation_euler = Euler([rad(a) for a in rot]); return ob

plane('floor', 14, 16, (0, -4, 0), (0, 0, 0), FLOOR)
plane('backwall', 14, 5, (0, WALL_Y, 2.5), (90, 0, 0), WALL)
plane('leftwall', 16, 5, (-4.6, -4, 2.5), (90, 0, 90), WALL)
plane('rightwall', 16, 5, (4.6, -4, 2.5), (90, 0, 90), WALL)
plane('ceiling', 14, 16, (0, -4, 4.4), (180, 0, 0), mat('ceil', '#d9cfc3', .9))
TRIM = mat('trim', '#efe6da', .5); TRIMC = mat('trimc', '#c9d3df', .5)
rbox('base_l', (4.6, .04, .14), (-2.3, WALL_Y - .02, .07), TRIM, bev=.01)
rbox('base_r', (4.6, .04, .14), (2.3, WALL_Y - .02, .07), TRIMC, bev=.01)

# whiteboard (matte, wall-mounted)
BW, BH, BZ = 2.7, 2.0, 2.5
rbox('board_frame', (BW + .1, .05, BH + .1), (0, WALL_Y - .03, BZ), mat('alu', '#a7adb6', .55, metal=.2), bev=.02)
bm = bpy.data.materials.new('board'); bm.use_nodes = True; nt = bm.node_tree; b = nt.nodes['Principled BSDF']
img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(BOARD_PNG); img.interpolation = 'Cubic'
nt.links.new(img.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = 1.0; b.inputs['Specular IOR Level'].default_value = 0.0
nt.links.new(img.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = .06
bf = plane('board', BW, BH, (0, WALL_Y - .06, BZ), (90, 0, 0), bm)
# flip UV so image reads correctly from the front
me = bf.data; uv = me.uv_layers.new()
for poly in me.polygons:
    for li in poly.loop_indices:
        co = me.vertices[me.loops[li].vertex_index].co; uv.data[li].uv = (co.x / BW + .5, co.y / BH + .5)
rbox('tray', (BW * .65, .1, .035), (0, WALL_Y - .1, BZ - BH / 2 - .06), mat('alu2', '#9198a2', .6), bev=.012)
for i, c in enumerate(['#c93a3a', '#2f5fb3', '#222222', '#2f8f4a']):
    cyl(f'marker{i}', .018, .14, (-.3 + i * .16, WALL_Y - .12, BZ - BH / 2 - .025), mat(f'mk{i}', c, .5), rot=(0, 90, 0), bev=.004)

# clock
ck = empty('clock', (0, WALL_Y - .04, BZ + BH / 2 + .42))
cyl('clock_rim', .26, .06, (0, 0, 0), mat('clockrim', '#2b2b30', .4), parent=ck, rot=(90, 0, 0), bev=.01)
cyl('clock_face', .225, .065, (0, -.003, 0), mat('clockface', '#f4eee3', .7), parent=ck, rot=(90, 0, 0))
INK = mat('ink', '#2b2b30', .5)
for i in range(12):
    a = i * math.pi / 6; big = i % 3 == 0
    ell(f'tick{i}', .016 if big else .009, (math.sin(a) * .185, -.045, math.cos(a) * .185), INK, parent=ck, seg=12)
def clock_hand(name, ang, L, r, y):
    a = math.radians(ang); return capsule(name, (0, y, 0), (math.sin(a) * L, y, math.cos(a) * L), r, INK, ck)
clock_hand('hand_h', 300, .1, .009, -.05); clock_hand('hand_m', 30, .155, .006, -.056)
ell('clock_pin', .014, (0, -.062, 0), INK, parent=ck, seg=12)

# window (right of board), night outside
WX = 3.1
rbox('win_frame_t', (1.5, .14, .08), (WX, WALL_Y - .05, 3.05), TRIMC, bev=.015)
rbox('win_frame_b', (1.6, .2, .08), (WX, WALL_Y - .08, 1.05), TRIMC, bev=.015)
for dx in (-.72, 0, .72): rbox(f'win_v{dx}', (.06 if dx else .04, .12, 2.0), (WX + dx, WALL_Y - .04, 2.05), TRIMC, bev=.01)
rbox('win_h', (1.44, .1, .04), (WX, WALL_Y - .03, 2.1), TRIMC, bev=.008)
plane('night', 1.5, 2.0, (WX, WALL_Y + .02, 2.05), (90, 0, 0), emis('nightm', '#284a86', 1.4))
for dx in (-.95, .95):
    c = rbox(f'curtain{dx}', (.36, .1, 2.6), (WX + dx, WALL_Y - .15, 2.05), mat('curtain', '#3a5d8f', .95, bump=.15, bump_scale=8), bev=.04, subsurf=1)
cyl('rod', .02, 2.6, (WX, WALL_Y - .2, 3.38), mat('rod', '#9aa3ae', .4, metal=.6), rot=(0, 90, 0))

# bookshelf (left back)
bs = empty('shelf', (-3.0, WALL_Y - .3, 0))
WOOD = mat('wood_dark', '#5b3a26', .6)
rbox('sh_back', (1.3, .04, 2.3), (0, .22, 1.15), WOOD, bev=.01, parent=bs)
for sx in (-.63, .63): rbox(f'sh_side{sx}', (.05, .5, 2.3), (sx, 0, 1.15), WOOD, bev=.01, parent=bs)
for i in range(5): rbox(f'sh_plank{i}', (1.3, .5, .045), (0, 0, .05 + i * .54), WOOD, bev=.01, parent=bs)
import random; random.seed(4)
BOOKC = ['#2f4f6f', '#8a3b3b', '#3d5f4a', '#c2a25a', '#6a4f7a', '#e0b07a', '#9c6b4a', '#4a6a8a', '#d9cbb0']
for sh in range(4):
    x = -.58
    while x < .55:
        w = .05 + random.random() * .05; h = .3 + random.random() * .14
        b_ = rbox(f'book{sh}_{x:.2f}', (w, .3, h), (x + w / 2, -.02, .075 + sh * .54 + h / 2), mat(f'book{random.randrange(9)}', BOOKC[random.randrange(9)], .7), bev=.006, parent=bs)
        if random.random() > .88: b_.rotation_euler = (0, rad(12), 0)
        x += w + .006
        if random.random() > .85: x += .12
ell('sh_vase', .08, (.35, -.05, 2.29), mat('vase', '#e9d8c0', .5), scale=(1, 1, 1.3), parent=bs)

# floor lamp (between shelf and couch)
LP = Vector((-2.25, 2.6, 0))
cyl('lamp_base', .18, .04, LP + Vector((0, 0, .02)), mat('brass', '#8a6a3e', .35, metal=.7), bev=.01)
cyl('lamp_pole', .016, 1.7, LP + Vector((0, 0, .87)), mat('brass'))
shade = bpy.data.materials.new('shade'); shade.use_nodes = True; sb = shade.node_tree.nodes['Principled BSDF']
sb.inputs['Base Color'].default_value = (.95, .85, .7, 1); sb.inputs['Transmission Weight'].default_value = .6; sb.inputs['Roughness'].default_value = .9
sb.inputs['Emission Color'].default_value = (1, .7, .4, 1); sb.inputs['Emission Strength'].default_value = 2.0
bm_ = bmesh.new(); bmesh.ops.create_cone(bm_, cap_ends=False, segments=40, radius1=.3, radius2=.2, depth=.36)
sh_ob = new_obj('lamp_shade', bm_, shade); sh_ob.location = LP + Vector((0, 0, 1.78)); sh_ob.modifiers.new('sol', 'SOLIDIFY').thickness = .01
L = bpy.data.lights.new('lampL', 'POINT'); L.energy = 70; L.color = (1, .62, .32); L.shadow_soft_size = .12
lo = bpy.data.objects.new('lampL', L); C.objects.link(lo); lo.location = LP + Vector((0, 0, 1.75))

# plant (left front of shelf)
pp = empty('plant', (-3.55, 2.2, 0))
cyl('pot', .2, .36, (0, 0, .18), mat('pot', '#c26a45', .7), parent=pp, bev=.02)
LEAF = mat('leaf', '#3f7d4a', .6, sss=.1); LEAF2 = mat('leaf2', '#55945a', .6, sss=.1)
for i in range(14):
    a = i * 2.39; t = .45 + (i % 4) * .1; h = .55 + (i % 5) * .16
    p2 = (math.cos(a) * t * .7, math.sin(a) * t * .7, .3 + h)
    capsule(f'stem{i}', (0, 0, .34), p2, .008, LEAF, parent=pp)
    lf = ell(f'leaf{i}', .1, p2, LEAF if i % 2 else LEAF2, scale=(1.8, .7, .25), parent=pp, seg=16)
    lf.rotation_euler = (rad(-25), rad(20 * math.sin(i)), a)

# rug
RUG = mat('rug', '#e8d9c4', .95, bump=.25, bump_scale=200)
cyl('rug', 1.75, .02, (0, .8, .01), RUG, seg=96)
cyl('rug_ring', 1.6, .022, (0, .8, .01), mat('rugring', '#c97a5a', .95, bump=.25, bump_scale=200), seg=96)
cyl('rug_in', 1.5, .024, (0, .8, .01), RUG, seg=96)

# coffee table + props
TW = mat('wood_mid', '#9a6a45', .45)
cyl('ct_top', .5, .05, (0, .55, .44), TW, seg=64, bev=.015)
for i in range(3):
    a = i * 2 * math.pi / 3 + .5; capsule(f'ct_leg{i}', (math.cos(a) * .36, .55 + math.sin(a) * .36, .42), (math.cos(a) * .42, .55 + math.sin(a) * .42, 0), .022, TW)
cyl('mug', .05, .1, (.18, .45, .52), mat('mug', '#e9eef5', .3), bev=.008)
torus('mug_h', .035, .009, (.235, .45, .52), mat('mug'), rot=(90, 0, 0))
cyl('tea', .045, .002, (.18, .45, .567), mat('teac', '#6b3a1e', .1))
rbox('tissue', (.22, .12, .1), (-.15, .6, .52), mat('tissue', '#f2c9a8', .6), bev=.015)
ell('tissue_puff', .045, (-.15, .6, .585), mat('paper', '#ffffff', .8), scale=(1, .6, 1.2))
cyl('succ_pot', .05, .07, (.05, .78, .505), mat('pot'), bev=.006)
for i in range(7):
    a = i * .9; ell(f'succ{i}', .028, (.05 + math.cos(a) * .025, .78 + math.sin(a) * .025, .56), LEAF2, scale=(1, .6, 1.4), rot=(30, 0, math.degrees(a)), seg=12)

# couch (left) + armchair (right)
FAB_C = mat('couch', '#d0744c', .95, bump=.3, bump_scale=90)
FAB_C2 = mat('couch2', '#bf6542', .95, bump=.3, bump_scale=90)
FAB_A = mat('chair', '#355d8f', .9, bump=.3, bump_scale=90)
FAB_A2 = mat('chair2', '#2c5080', .9, bump=.3, bump_scale=90)
COUCH = empty('couch', (-.95, 1.05, 0), rotz=36)
rbox('c_base', (1.55, .8, .3), (0, 0, .22), FAB_C2, bev=.06, parent=COUCH)
rbox('c_seat', (1.25, .7, .16), (0, -.04, .44), FAB_C, bev=.07, parent=COUCH, subsurf=1)
rbox('c_back', (1.55, .24, .62), (0, .32, .62), FAB_C2, bev=.09, parent=COUCH, subsurf=1)
rbox('c_backcush', (1.25, .16, .44), (0, .2, .7), FAB_C, bev=.07, parent=COUCH, subsurf=1)
for sx in (-.7, .7): rbox(f'c_arm{sx}', (.2, .8, .52), (sx, 0, .42), FAB_C2, bev=.08, parent=COUCH, subsurf=1)
pil = rbox('c_pillow', (.36, .12, .32), (-.5, .14, .72), mat('pillow', '#7fa9a2', 1, bump=.2), bev=.08, parent=COUCH, subsurf=2); pil.rotation_euler = (rad(-12), 0, rad(8))
blk = rbox('c_blanket', (.3, .7, .03), (-.6, .0, .66), mat('blanket', '#efe0c6', 1, bump=.6, bump_scale=30), bev=.012, parent=COUCH, subsurf=1)
for sx in (-.65, .65):
    for sy in (-.32, .32): cyl(f'c_foot{sx}{sy}', .03, .08, (sx, sy, .04), mat('wood_dark'), parent=COUCH)
CHAIR = empty('chair', (.95, 1.05, 0), rotz=-36)
rbox('a_base', (.85, .8, .3), (0, 0, .22), FAB_A2, bev=.06, parent=CHAIR)
rbox('a_seat', (.62, .7, .16), (0, -.04, .44), FAB_A, bev=.07, parent=CHAIR, subsurf=1)
rbox('a_back', (.85, .22, .95), (0, .32, .78), FAB_A2, bev=.09, parent=CHAIR, subsurf=1)
for sx in (-.36, .36): rbox(f'a_arm{sx}', (.15, .8, .55), (sx, 0, .44), FAB_A2, bev=.07, parent=CHAIR, subsurf=1)
for sx in (-.36, .36):
    for sy in (-.32, .32): cyl(f'a_foot{sx}{sy}', .025, .1, (sx, sy, .05), mat('wood_dark'), parent=CHAIR)
# side table + notebook by the chair
rbox('st_top', (.42, .42, .04), (1.75, 1.75, .56), TW, bev=.012)
for dx in (-.17, .17):
    for dy in (-.17, .17): capsule(f'st_leg{dx}{dy}', (1.75 + dx, 1.75 + dy, .55), (1.75 + dx, 1.75 + dy, 0), .016, TW)
nb = rbox('notebook', (.2, .27, .02), (1.72, 1.72, .59), mat('nb', '#2f4f6f', .6), bev=.004); nb.rotation_euler = (0, 0, rad(20))
cyl('pen', .006, .16, (1.77, 1.7, .607), mat('ink'), rot=(90, 0, 70))

# ---------------- CHARACTERS ----------------
def head_pt(H, r, sc, x, dz, out=0.0):
    """point on the front of the head ellipsoid at local x/dz (facing -y)."""
    v = r * r - (x / sc[0]) ** 2 - (dz / sc[2]) ** 2
    y = -sc[1] * math.sqrt(max(v, 0)) - out
    return (H[0] + x, H[1] + y, H[2] + dz)

def hair_cap(name, H, r, m, front_th, back_th, side_th, parent, grow=1.07, part=0.0):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=28, radius=r * grow)
    kill = []
    for v in bm.verts:
        f = (v.co.y / (r * grow) + 1) / 2          # 0 front .. 1 back
        side = abs(v.co.x) / (r * grow)
        th = front_th * (1 - f) + back_th * f
        th = th * (1 - side * .6) + side_th * side * .6
        th += part * v.co.x / (r * grow) * (1 - f)
        if v.co.z < th: kill.append(v)
    bmesh.ops.delete(bm, geom=kill, context='VERTS')
    ob = new_obj(name, bm, m, parent); ob.location = H
    so = ob.modifiers.new('sol', 'SOLIDIFY'); so.thickness = .04; so.offset = 1
    sb = ob.modifiers.new('sub', 'SUBSURF'); sb.levels = sb.render_levels = 2
    return ob

CHR = {}
def character(kind, root):
    T = kind == 'T'
    SKIN = mat('skin_' + kind, '#b07650' if T else '#e8b08a', .5, sss=.25)
    SKIN_D = mat('skind_' + kind, '#9a6342' if T else '#d79874', .55, sss=.2)
    HAIR = mat('hair_' + kind, '#160d09' if T else '#24160f', .55, spec=.3)
    TOP = mat('top_' + kind, os.environ.get('TOP_' + kind, '#7d2633' if T else '#3d6b4c'), .85, bump=.35, bump_scale=160)
    TOP_D = mat('topd_' + kind, os.environ.get('TOPD_' + kind, '#621c27' if T else '#2f5640'), .85, bump=.35, bump_scale=160)
    PANTS = mat('pants_' + kind, os.environ.get('PANTS_' + kind, '#6a6d74' if T else '#3f5a85'), .8, bump=.3, bump_scale=200)
    SHOE = mat('shoe_' + kind, '#4a2c1e' if T else '#f2f2f0', .45)
    W = .86 if T else 1.0; DZ = .05 if T else 0.0
    EYE = mat('eye', '#140d0a', .08, coat=1.0)
    WHITE = emis('glint', '#ffffff', 6.0)
    LIP = mat('lip_' + kind, '#7a3a34' if T else '#9a5a4c', .45)
    BROW = HAIR
    P = root
    # legs (seated)
    for s in (-1, 1):
        hipp = Vector((s * .11 * W, .02, .56)); knp = Vector((s * .12 * W, -.37, .55))
        hipE = empty(f'{kind}_hip{s}', hipp, parent=P); knE = empty(f'{kind}_knee{s}', knp - hipp, parent=hipE)
        th = capsule(f'{kind}_thigh{s}', (s * .11 * W, .02, .56), (s * .12 * W, -.36, .56), .095 * (.9 if T else 1), PANTS, P)
        th.parent = hipE; th.location = Vector(th.location) - hipp
        parts = [capsule(f'{kind}_shin{s}', (s * .12 * W, -.38, .54), (s * .125 * W, -.42, .14), .078 * (.88 if T else 1), PANTS, P),
                 rbox(f'{kind}_shoe{s}', (.12 if T else .13, .25, .09 if T else .1), (s * .125 * W, -.47, .055), SHOE, bev=.04, parent=P, subsurf=1)]
        if not T: parts.append(rbox(f'{kind}_sole{s}', (.135, .265, .03), (s * .125, -.47, .02), mat('sole', '#d8d4cc', .6), bev=.012, parent=P))
        for o in parts: o.parent = knE; o.location = Vector(o.location) - knp
        CHR.setdefault(kind, {})[f'hip{s}'] = hipE; CHR[kind][f'knee{s}'] = knE
    rbox(f'{kind}_hips', (.42 * W, .34, .2), (0, .02, .58), PANTS, bev=.08, parent=P, subsurf=1)
    # torso
    rbox(f'{kind}_torso', (.46 * W, .28 if T else .3, .52 + 2 * DZ), (0, .04, .88 + DZ), TOP, bev=.11, taper=(.84, .9), parent=P, subsurf=2)
    if T:
        # cream top visible in a V + cardigan edges + buttons
        bm = bmesh.new(); v1 = bm.verts.new((-.052, 0, .08)); v2 = bm.verts.new((.052, 0, .08)); v3 = bm.verts.new((0, 0, -.08)); bm.faces.new((v1, v2, v3))
        vv = new_obj(f'{kind}_vneck', bm, mat('cream', '#efe4d2', .8), P, smooth=False); vv.location = (0, -.104, 1.02 + DZ)
        vv.modifiers.new('sol', 'SOLIDIFY').thickness = .01
        for s in (-1, 1): capsule(f'{kind}_vrib{s}', (s * .056, -.106, 1.1 + DZ), (0, -.116, .935 + DZ), .011, TOP_D, P)
        rbox(f'{kind}_hem', (.44 * W * .9, .27, .05), (0, .04, .64 + DZ * .2), TOP_D, bev=.02, parent=P, subsurf=1)
        # necklace
        torus(f'{kind}_neck', .075, .004, (0, -.02, 1.11 + DZ), mat('gold', '#d4a640', .25, metal=1), P, rot=(-20, 0, 0))
    else:
        # hood behind neck, kangaroo pocket, drawstrings
        torus(f'{kind}_collar', .082, .02, (0, .02, 1.125), TOP_D, P, rot=(-8, 0, 0))
        rbox(f'{kind}_hem', (.46 * .9, .29, .05), (0, .04, .64), TOP_D, bev=.02, parent=P, subsurf=1)
    # neck
    capsule(f'{kind}_neckp', (0, .03, 1.08 + DZ), (0, .02, 1.22 + DZ), .068 if T else .075, SKIN_D, P)
    # arms (shoulder + elbow pivots so they can gesture)
    AR = .06 if T else .068
    for s in (-1, 1):
        sh = Vector((s * .25 * W, .04, 1.04 + DZ)); el = Vector((s * .3 * W, -.02, .8 + DZ * .6)); hd = Vector((s * .17 * W, -.27, .66))
        shE = empty(f'{kind}_sh{s}', sh, parent=P); elE = empty(f'{kind}_el{s}', el - sh, parent=shE)
        ua = capsule(f'{kind}_uarm{s}', sh, el, AR, TOP, P); ua.parent = shE; ua.location = Vector(ua.location) - sh
        parts = [capsule(f'{kind}_farm{s}', el, hd, AR * .92, TOP, P, r2=AR * .86),
                 ell(f'{kind}_cuff{s}', AR * .92, (el + hd * 3) / 4, TOP_D, scale=(1.05, 1.05, .7), parent=P, seg=20),
                 ell(f'{kind}_hand{s}', .062 if T else .066, (s * .16 * W, -.31, .645), SKIN, scale=(1, 1.15, .8), parent=P)]
        for o in parts: o.parent = elE; o.location = Vector(o.location) - el
        CHR.setdefault(kind, {})[f'sh{s}'] = shE; CHR[kind][f'el{s}'] = elE
    before = set(bpy.data.objects)
    # head
    H = (0, -.01, 1.42); R = .225; SC = (1.0, .94, 1.0)
    ell(f'{kind}_head', R, H, SKIN, scale=SC, parent=P, seg=56)
    for s in (-1, 1): ell(f'{kind}_ear{s}', .05, (s * .218, .0, 1.41), SKIN, scale=(.45, .8, 1.1), parent=P, seg=20)
    # eyes
    ex = .078; edz = .025
    for s in (-1, 1):
        p = head_pt(H, R, SC, s * ex, edz, out=-.004)
        e = ell(f'{kind}_eye{s}', .034, p, EYE, scale=(.85, .45, 1.15), parent=P, seg=24)
        g = head_pt(H, R, SC, s * ex + .011, edz + .016, out=.008); ell(f'{kind}_glint{s}', .0085, g, WHITE, parent=P, seg=10)
        g2 = head_pt(H, R, SC, s * ex - .01, edz - .014, out=.006); ell(f'{kind}_glint2{s}', .0045, g2, WHITE, parent=P, seg=8)
        bp = head_pt(H, R, SC, s * ex, edz + .075, out=.004)
        br = rbox(f'{kind}_brow{s}', (.07, .02, .017), bp, BROW, bev=.008, parent=P)
        br.rotation_euler = (0, rad(s * (-8 if T else 6)), 0)
        ch = head_pt(H, R, SC, s * .125, -.035, out=-.008)
        ell(f'{kind}_cheek{s}', .035, ch, mat('blush_' + kind, '#c46a5a' if T else '#ee9a86', .6, sss=.2), scale=(1, .35, .7), parent=P, seg=16)
    ell(f'{kind}_nose', .026, head_pt(H, R, SC, 0, -.03, out=.012), SKIN_D, scale=(1, .8, .85), parent=P, seg=20)
    # mouth
    if T:  # talking: small open mouth
        mp = head_pt(H, R, SC, 0, -.105, out=-.006)
        ell(f'{kind}_mouth', .036, mp, mat('mouthin', '#3a1414', .5), scale=(1.15, .35, .65), parent=P, seg=24)
        ell(f'{kind}_teeth', .03, (mp[0], mp[1] - .006, mp[2] + .014), mat('teeth', '#f4efe6', .4), scale=(1, .3, .3), parent=P, seg=16)
        curve_tube(f'{kind}_lipline', [head_pt(H, R, SC, -.045, -.098, .0), head_pt(H, R, SC, 0, -.082, .004), head_pt(H, R, SC, .045, -.098, .0)], .0045, LIP, P)
        curve_tube(f'{kind}_mclosed', [head_pt(H, R, SC, -.04, -.098, .002), head_pt(H, R, SC, 0, -.106, .004), head_pt(H, R, SC, .04, -.098, .002)], .0065, LIP, P)
    else:  # smirk
        curve_tube(f'{kind}_mclosed', [head_pt(H, R, SC, -.05, -.1, .002), head_pt(H, R, SC, -.005, -.118, .004), head_pt(H, R, SC, .055, -.088, .002)], .0075, LIP, P)
        mp = head_pt(H, R, SC, 0, -.108, out=-.006)
        ell(f'{kind}_mouth', .038, mp, mat('mouthin', '#3a1414', .5), scale=(1.2, .35, .7), parent=P, seg=24)
        ell(f'{kind}_teeth', .032, (mp[0], mp[1] - .006, mp[2] + .016), mat('teeth', '#f4efe6', .4), scale=(1, .3, .3), parent=P, seg=16)
    # hair
    if T:
        hair_cap(f'{kind}_hair', H, R, HAIR, front_th=.11, back_th=-.17, side_th=-.04, parent=P, grow=1.004, part=.04)
        ell(f'{kind}_bun', .1, (.05, .2, 1.31), HAIR, scale=(1.1, .9, .95), parent=P)
        for s_ in (-1, 1):
            curve_tube(f'{kind}_wisp{s_}', [(s_ * .165, -.15, 1.53), (s_ * .2, -.14, 1.42), (s_ * .185, -.13, 1.31)], .016, HAIR, P)
            lp = head_pt(H, R, SC, s_ * (ex + .036), edz + .02, out=.0)
            curve_tube(f'{kind}_lash{s_}', [lp, (lp[0] + s_ * .012, lp[1] - .004, lp[2] + .012)], .0045, HAIR, P)
        torus(f'{kind}_tie', .055, .012, (.04, .16, 1.32), mat('tie', '#2a1a12', .6), P, rot=(70, 0, 0))
        # swoop of hair across forehead (side part)
        sw = ell(f'{kind}_swoop', .14, (-.04, -.1, 1.565), HAIR, scale=(1.3, .75, .42), parent=P); sw.rotation_euler = (rad(-28), rad(-8), rad(-10))
        sw2 = ell(f'{kind}_swoop2', .12, (.1, -.05, 1.58), HAIR, scale=(1.0, .9, .4), parent=P); sw2.rotation_euler = (rad(-20), rad(12), rad(15))
        for s_ in (-1, 1):
            capsule(f'{kind}_tuck{s_}', (s_ * .195, -.06, 1.5), (s_ * .12, .17, 1.37), .055, HAIR, P)
            sv = ell(f'{kind}_side{s_}', .1, (s_ * .185, -.06, 1.5), HAIR, scale=(.5, .9, 1.0), parent=P); sv.rotation_euler = (rad(-15), rad(s_ * 12), 0)
        # glasses
        G = mat('frame', '#1d1d22', .3, coat=.5)
        for s in (-1, 1):
            c = head_pt(H, R, SC, s * ex, edz, out=.035); torus(f'{kind}_lens{s}', .05, .0065, c, G, P, rot=(90, 0, 0))
            capsule(f'{kind}_temple{s}', (s * .125, c[1] + .01, c[2] + .01), (s * .215, .02, 1.43), .005, G, P)
        bl = head_pt(H, R, SC, -.028, edz + .01, out=.038); br_ = head_pt(H, R, SC, .028, edz + .01, out=.038)
        curve_tube(f'{kind}_bridge', [bl, (0, bl[1] - .004, bl[2] + .008), br_], .0055, G, P)
        for s in (-1, 1): ell(f'{kind}_earring{s}', .014, (s * .232, -.01, 1.36), mat('gold'), parent=P, seg=12)
    else:
        hair_cap(f'{kind}_hair', H, R, HAIR, front_th=.1, back_th=-.14, side_th=.0, parent=P, grow=1.004)
        # chunky fringe
        for i, (x, y, z, sc, rx, rz) in enumerate([(-.1, -.14, 1.545, 1.0, -40, 25), (-.02, -.165, 1.555, 1.1, -45, 8), (.075, -.15, 1.545, 1.0, -40, -20), (.0, -.05, 1.63, 1.4, -10, 0), (-.1, .03, 1.62, 1.2, 10, 20), (.1, .02, 1.615, 1.2, 10, -20)]):
            f = ell(f'{kind}_fringe{i}', .08, (x, y, z), HAIR, scale=(1.1 * sc, .75, .5), parent=P); f.rotation_euler = (rad(rx), 0, rad(rz))
    pivot = Vector((0, .02, 1.2))
    he = empty(f'{kind}_headpivot', pivot + Vector((0, 0, DZ)), parent=P)
    for ob in set(bpy.data.objects) - before:
        if ob.parent == P and ob is not he:
            ob.parent = he; ob.location = Vector(ob.location) - pivot
    CHR[kind].update({'head': he, 'root': P})

# place characters on the seats
CL = empty('client', (0, 0, 0)); CL.parent = COUCH; CL.location = (.18, -.06, 0)
TH = empty('therapist', (0, 0, 0)); TH.parent = CHAIR; TH.location = (0, -.04, 0)
character('C', CL); character('T', TH)
for n in ('C_mouth', 'C_teeth', 'T_mclosed'): bpy.data.objects[n].hide_render = True
CL.rotation_euler = (0, 0, rad(-8))

# ---------------- PROPS (children of the forearm pivots) ----------------
def prop_on(kind, side, ob):
    W_ = .86 if kind == 'T' else 1.0; DZ_ = .05 if kind == 'T' else 0.0
    el = Vector((side * .3 * W_, -.02, .8 + DZ_ * .6))
    ob.parent = CHR[kind][f'el{side}']; ob.location = Vector(ob.location) - el; return ob
PAPER = mat('notepaper', '#f6f1e4', .8); PADB = mat('padback', '#3b5b84', .6)
pad = rbox('T_pad', (.15, .2, .012), (.07, -.33, .7), PAPER, bev=.003); pad.rotation_euler = (rad(-38), 0, rad(-10)); prop_on('T', 1, pad)
padb = rbox('T_padback', (.152, .202, .008), (.07, -.326, .695), PADB, bev=.002); padb.rotation_euler = (rad(-38), 0, rad(-10)); prop_on('T', 1, padb)
for i in range(4):
    ln = rbox(f'T_padline{i}', (.1, .003, .002), (.07, -.36 + i * .035, .735 - i * .027), mat('padink', '#7d8fa8', .6), bev=0, seg=1); ln.rotation_euler = (rad(-38), 0, rad(-10)); prop_on('T', 1, ln)
pen = cyl('T_pen', .007, .15, (-.12, -.34, .69), mat('penm', '#1d1d22', .4), rot=(70, 0, 35)); prop_on('T', -1, pen)
BAGM = mat('bag', '#f2b632', .35, coat=.6); BAGR = mat('bagr', '#d23b2f', .4, coat=.6)
bag = rbox('C_bag', (.17, .07, .24), (.19, -.36, .79), BAGM, bev=.03, subsurf=2, taper=(1.0, .6)); prop_on('C', 1, bag)
bagb = rbox('C_bagband', (.172, .072, .07), (.19, -.36, .81), BAGR, bev=.02, subsurf=2); prop_on('C', 1, bagb)
chip = ell('C_chip', .03, (-.15, -.36, .7), mat('chipm', '#e8b44a', .5), scale=(1, .25, .8), seg=16); prop_on('C', -1, chip)
phone = rbox('C_phone', (.075, .012, .15), (-.15, -.37, .72), mat('phonem', '#16181d', .3, coat=.8), bev=.008); prop_on('C', -1, phone)
scr = rbox('C_screen', (.066, .004, .135), (-.15, -.377, .72), emis('screenm', '#9cc7ff', 2.2), bev=.004); prop_on('C', -1, scr)

# ---------------- LIGHTS ----------------
def area(name, loc, rot, size, energy, color, shape='RECTANGLE', size_y=None):
    l = bpy.data.lights.new(name, 'AREA'); l.energy = energy; l.color = color; l.shape = shape; l.size = size
    if size_y: l.size_y = size_y
    o = bpy.data.objects.new(name, l); C.objects.link(o); o.location = loc; o.rotation_euler = Euler([rad(a) for a in rot]); return o
area('ceiling_soft', (0, .5, 4.3), (0, 0, 0), 4.0, 260, (1, .93, .86), size_y=4.0)
area('key_front', (-.6, -3.2, 2.9), (62, 0, -8), 2.2, 220, (1, .9, .8))
area('window_cool', (WX, WALL_Y + .6, 2.1), (-90, 0, 0), 1.6, 380, (.45, .6, 1.0), size_y=2.0)
area('rim_right', (2.6, 3.0, 2.4), (60, 0, 140), 1.0, 160, (.55, .7, 1.0))
area('rim_left', (-2.4, 3.0, 2.4), (60, 0, -140), 1.0, 120, (1, .65, .4))
area('board_wash', (0, 2.2, 3.6), (40, 0, 180), 1.4, 12, (1, .97, .92))
W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True; W.node_tree.nodes['Background'].inputs['Color'].default_value = (.06, .07, .1, 1); W.node_tree.nodes['Background'].inputs['Strength'].default_value = .4

# ---------------- CAMERA ----------------
cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); C.objects.link(cam); S.camera = cam
cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 24 if not os.environ.get('LANDSCAPE') else 13.5
def look(cam, pos, tgt):
    cam.location = pos; d = Vector(tgt) - Vector(pos); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
bpy.context.view_layer.update()
def world_of(name):
    return bpy.data.objects[name].matrix_world.translation.copy()
if SHOT == 'WIDE':
    look(cam, (0, -5.4, 1.95), (0, 2.0, 1.95)); cam_d.lens = 26 if os.environ.get('LANDSCAPE') else 30
    cam_d.dof.use_dof = True; cam_d.dof.focus_distance = 6.3; cam_d.dof.aperture_fstop = 4.5
elif SHOT == 'BOARD':
    look(cam, (0, -2.5, BZ), (0, WALL_Y, BZ)); cam_d.lens = 30
    cam_d.dof.use_dof = True; cam_d.dof.focus_distance = 6.5; cam_d.dof.aperture_fstop = 4
elif SHOT in ('CUC', 'CUT'):
    hn = 'C_head' if SHOT == 'CUC' else 'T_head'
    h = world_of(hn); root = bpy.data.objects['client' if SHOT == 'CUC' else 'therapist']
    fwd = (root.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
    side = Vector((.35 if SHOT == 'CUC' else -.35, 0, 0))
    pos = h + fwd * 2.3 + side + Vector((0, 0, .02)); tgt = h + Vector((0, 0, -.1))
    look(cam, pos, tgt); cam_d.lens = 42
    cam_d.dof.use_dof = True; cam_d.dof.focus_distance = (h - pos).length; cam_d.dof.aperture_fstop = 2.2

# ---------------- RENDER ----------------
S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'
S.cycles.samples = SAMPLES; S.cycles.use_denoising = True; S.cycles.use_adaptive_sampling = True
S.cycles.max_bounces = 6; S.cycles.diffuse_bounces = 3; S.cycles.glossy_bounces = 2; S.cycles.transmission_bounces = 4
S.render.resolution_x, S.render.resolution_y = (1920, 1080) if os.environ.get('LANDSCAPE') else (1080, 1920); S.render.resolution_percentage = int(SCALE * 100)
S.view_settings.view_transform = 'AgX'
try: S.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    try: S.view_settings.look = 'Medium High Contrast'
    except Exception: pass
S.view_settings.exposure = .15
S.render.film_transparent = False
S.render.image_settings.file_format = 'PNG'
S.render.filepath = OUT
if '--save' in sys.argv: bpy.ops.wm.save_as_mainfile(filepath='/home/claude/bl/scene.blend')
def setup_engine():
    if ENGINE == 'EEVEE':
        ids = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
        S.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in ids else 'BLENDER_EEVEE'
        ev = S.eevee
        for k, v in [('taa_render_samples', 48), ('use_raytracing', True), ('use_shadows', True), ('shadow_ray_count', 2), ('shadow_step_count', 6), ('use_gtao', True), ('fast_gi_method', 'GLOBAL_ILLUMINATION'), ('use_fast_gi', True), ('volumetric_tile_size', '8')]:
            try: setattr(ev, k, v)
            except Exception as e: print('eevee skip', k, e)
        try: ev.ray_tracing_options.resolution_scale = '2'
        except Exception: pass
    elif ENGINE == 'CYCLES_GPU':
        pr = bpy.context.preferences.addons['cycles'].preferences
        for dt in ('OPTIX', 'CUDA'):
            try:
                pr.compute_device_type = dt; pr.get_devices(); devs = [d for d in pr.devices if d.type == dt]
                if devs:
                    gi = os.environ.get('GPU_INDEX')
                    for d in pr.devices: d.use = d.type == dt
                    if gi is not None:
                        for j, d in enumerate(devs): d.use = (j == int(gi))
                    print('GPU', dt, [d.name for d in devs]); break
            except Exception as e: print('dev err', dt, e)
        S.cycles.device = 'GPU'
        S.render.use_persistent_data = True
        try: S.cycles.denoising_use_gpu = True
        except Exception: pass
def _center_origin(name):
    from mathutils import Vector, Matrix
    o = bpy.data.objects[name]
    if o.type not in ('MESH', 'CURVE'): return
    c = sum((Vector(v) for v in o.bound_box), Vector()) / 8  # local-space center
    if c.length < 1e-6: return
    o.data.transform(Matrix.Translation(-c))
    o.matrix_world = o.matrix_world @ Matrix.Translation(c)
for _n in ('T_lipline', 'T_mclosed', 'C_mclosed', 'T_mouth', 'T_teeth', 'C_mouth', 'C_teeth'):
    _center_origin(_n)
setup_engine()
if os.environ.get('PERSIST'): S.render.use_persistent_data = True
if os.environ.get('NORENDER'):
    pass
elif ANIM:
    os.makedirs(OUTDIR, exist_ok=True)
    S.render.fps = 30; S.frame_start = 1; S.frame_end = ANIM
    hC, hT = CHR['C']['head'], CHR['T']['head']
    def kf(ob, path, f, val, idx=None):
        v = getattr(ob, path)
        if idx is None: setattr(ob, path, val); ob.keyframe_insert(path, frame=f)
        else: v[idx] = val; ob.keyframe_insert(path, index=idx, frame=f)
    # client: looks at therapist, nods, then looks at camera-ish
    for f, rz, rx in [(1, .25, 0), (40, .32, -.05), (55, .32, .08), (70, .32, -.04), (100, .1, 0), (ANIM, .05, .02)]:
        kf(hC, 'rotation_euler', f, rz, 2); kf(hC, 'rotation_euler', f, rx, 0)
    # therapist: talks with small head tilts toward client
    for f, rz, ry in [(1, -.2, 0), (30, -.28, .06), (60, -.18, -.05), (90, -.3, .07), (120, -.25, 0), (ANIM, -.25, 0)]:
        kf(hT, 'rotation_euler', f, rz, 2); kf(hT, 'rotation_euler', f, ry, 1)
    # mouths: therapist talks 10-110, client talks 115-end
    import random; random.seed(2)
    def talk(kind, f0, f1):
        op = [bpy.data.objects[f'{kind}_mouth'], bpy.data.objects[f'{kind}_teeth']] + ([bpy.data.objects['T_lipline']] if kind == 'T' else [])
        cl = [bpy.data.objects[f'{kind}_mclosed']]
        f = f0; state = True
        while f < f1:
            for o in op: o.hide_render = not state; o.keyframe_insert('hide_render', frame=f)
            for o in cl: o.hide_render = state; o.keyframe_insert('hide_render', frame=f)
            f += random.choice([3, 4, 5, 6]); state = not state
        for o in op: o.hide_render = True; o.keyframe_insert('hide_render', frame=f1)
        for o in cl: o.hide_render = False; o.keyframe_insert('hide_render', frame=f1)
    for o in ('T_mclosed',): ob = bpy.data.objects[o]; ob.hide_render = False; ob.keyframe_insert('hide_render', frame=1)
    for o in ('T_mouth', 'T_teeth', 'T_lipline'): ob = bpy.data.objects[o]; ob.hide_render = True; ob.keyframe_insert('hide_render', frame=1)
    for o in ('C_mclosed',): ob = bpy.data.objects[o]; ob.hide_render = False; ob.keyframe_insert('hide_render', frame=1)
    for o in ('C_mouth', 'C_teeth'): ob = bpy.data.objects[o]; ob.hide_render = True; ob.keyframe_insert('hide_render', frame=1)
    talk('T', 10, 110); talk('C', 118, ANIM - 5)
    # blinks
    for kind, frames in (('C', [25, 96, 140]), ('T', [48, 125])):
        for s_ in (-1, 1):
            e = bpy.data.objects[f'{kind}_eye{s_}']; z0 = e.scale[2]
            for bf in frames:
                for f, z in [(bf - 2, z0), (bf, z0 * .08), (bf + 2, z0 * .08), (bf + 4, z0)]: kf(e, 'scale', f, z, 2)
    # breathing
    for kind in ('C', 'T'):
        r = CHR[kind]['root']
        for f in range(1, ANIM + 1, 45): kf(r, 'scale', f, 1.0, 2); kf(r, 'scale', min(ANIM, f + 22), 1.012, 2)
    # camera slow push
    p0 = Vector(cam.location); d = (Vector((0, 2.0, 1.72)) - p0).normalized()
    kf(cam, 'location', 1, p0.copy()); kf(cam, 'location', ANIM, p0 + d * .6)
    times = []
    FR = [int(x) for x in os.environ['FRAMES'].split(',')] if os.environ.get('FRAMES') else range(1, ANIM + 1)
    for f in FR:
        S.frame_set(f); S.render.filepath = f'{OUTDIR}/f_{f:04d}.png'; t0 = time.time()
        bpy.ops.render.render(write_still=True); times.append(time.time() - t0)
        print(f'FRAME {f} {times[-1]:.2f}s', flush=True)
    print('AVG', sum(times[1:]) / max(1, len(times) - 1))
else:
    t0 = time.time(); bpy.ops.render.render(write_still=True); print('DONE', OUT, round(time.time() - t0, 2), 's')
