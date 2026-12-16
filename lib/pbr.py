"""Real-world surface detail (Poly Haven, CC0) layered onto our existing materials, plus HDRI bounce light.
Keeps the channel's colour palette: each texture adds grain, weave and bumps on top of the colour the
material already has, instead of replacing it. Missing assets -> materials are left untouched.
    import pbr; pbr.apply()            # after the scene is built
Asset folder: env ASSETS (default ./assets next to this file) with tex/<id>_{Diffuse,nor_gl,Rough}.jpg and hdri/<id>.hdr"""
import os, bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.environ.get('ASSETS', os.path.join(HERE, 'assets'))

# material name (or prefix ending in '_') -> (texture id, tiles per metre, detail strength 0..1, bump strength, real colour 0..1)
MAP = {
    'couch': ('poly_wool_herringbone', 5.0, .35, .8, 0), 'couch2': ('poly_wool_herringbone', 5.0, .35, .8, 0),
    'chair': ('velour_velvet', 3.0, .5, .5, 0), 'chair2': ('velour_velvet', 3.0, .5, .5, 0),
    'pillow': ('poly_wool_herringbone', 4.0, .5, .6, 0), 'blanket': ('velour_velvet', 4.0, .4, .6, 0),
    'rug': ('poly_wool_herringbone', 2.5, .45, .6, 0), 'rugring': ('poly_wool_herringbone', 2.5, .45, .6, 0),
    'curtain': ('velour_velvet', 2.0, .45, .5, 0),
    'wall': ('white_stucco', .9, .35, .35, 0), 'ceil': ('white_stucco', .9, .3, .3, 0),
    'floor': ('oak_wood_planks', .55, .6, .5, .55),
    'wood_dark': ('oak_wood_planks', 1.6, .45, .35, 0), 'wood_mid': ('oak_wood_planks', 1.6, .45, .35, 0), 'teac': ('oak_wood_planks', 1.6, .45, .35, 0),
    'top_': ('cotton_jersey', 14.0, .25, .45, 0), 'topd_': ('cotton_jersey', 14.0, .25, .45, 0),
    'pants_': ('denim_fabric', 10.0, .3, .45, 0),
    'brick': ('brick_wall_02', 1.2, .6, .7, .5), 'street': ('asphalt_02', .8, .6, .6, .5), 'sidewalk': ('asphalt_02', .8, .5, .6, .4),
}
EXTRA = {}  # per-Short additions, e.g. pbr.EXTRA['club_wall'] = ('brick_wall_02', 1.2, .6, .7, .6)

def _tex(tid, kind):
    p = os.path.join(ASSETS, 'tex', f'{tid}_{kind}.jpg')
    return p if os.path.exists(p) else None

def _mean(im):
    import numpy as np
    px = np.empty(len(im.pixels), dtype=np.float32); im.pixels.foreach_get(px)
    px = px.reshape(-1, im.channels)[::7, :3] ** 2.2  # pixels are sRGB-encoded; the shader sees linear
    return float(max(.03, (px @ np.array([.2126, .7152, .0722], dtype=np.float32)).mean()))

def _img(nt, path, scale, colour):
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    it = nt.nodes.new('ShaderNodeTexImage'); it.image = bpy.data.images.load(path, check_existing=True)
    it.projection = 'BOX'; it.projection_blend = .25
    if not colour: it.image.colorspace_settings.name = 'Non-Color'
    nt.links.new(mp.outputs['Vector'], it.inputs['Vector']); return it

def upgrade(m, spec):
    tid, scale, detail, bump, real = spec
    if not m.use_nodes: return False
    nt = m.node_tree; b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    dif, nor, rou = _tex(tid, 'Diffuse'), _tex(tid, 'nor_gl'), _tex(tid, 'Rough')
    if not b or not dif: return False
    # existing colour (linked node or flat value)
    bc = b.inputs['Base Color']; src = bc.links[0].from_socket if bc.links else None
    if src is None:
        rgb = nt.nodes.new('ShaderNodeRGB'); rgb.outputs[0].default_value = bc.default_value; src = rgb.outputs[0]
    d = _img(nt, dif, scale, True)
    # detail = texture brightness variation around 1.0 (so the palette colour stays the same on average)
    bw = nt.nodes.new('ShaderNodeRGBToBW'); nt.links.new(d.outputs['Color'], bw.inputs[0])
    norm = nt.nodes.new('ShaderNodeMath'); norm.operation = 'DIVIDE'; nt.links.new(bw.outputs[0], norm.inputs[0])
    norm.inputs[1].default_value = _mean(d.image)
    pw = nt.nodes.new('ShaderNodeMix'); pw.data_type = 'FLOAT'; pw.inputs['Factor'].default_value = detail
    pw.inputs['A'].default_value = 1.0; nt.links.new(norm.outputs[0], pw.inputs['B'])
    mul = nt.nodes.new('ShaderNodeVectorMath'); mul.operation = 'MULTIPLY'
    nt.links.new(src, mul.inputs[0]); nt.links.new(pw.outputs['Result'], mul.inputs[1])
    out = mul.outputs[0]
    if real:  # blend toward the real photo colour, tinted by the palette colour
        tint = nt.nodes.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'COLOR'; tint.inputs['Factor'].default_value = .85
        nt.links.new(d.outputs['Color'], tint.inputs['A']); nt.links.new(src, tint.inputs['B'])
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs['Factor'].default_value = real
        nt.links.new(out, mx.inputs['A']); nt.links.new(tint.outputs['Result'], mx.inputs['B']); out = mx.outputs['Result']
    nt.links.new(out, bc)
    if nor and bump > 0:
        n = _img(nt, nor, scale, False); nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = bump
        nt.links.new(n.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    if rou and not b.inputs['Roughness'].links:
        r0 = b.inputs['Roughness'].default_value
        r = _img(nt, rou, scale, False); mr = nt.nodes.new('ShaderNodeMapRange')
        mr.inputs['To Min'].default_value = max(0, r0 - .15); mr.inputs['To Max'].default_value = min(1, r0 + .1)
        nt.links.new(r.outputs['Color'], mr.inputs['Value']); nt.links.new(mr.outputs['Result'], b.inputs['Roughness'])
    return True

def hdri(name='cayley_interior', strength=.35):
    """Real-world bounce light and reflections from an HDRI; the camera still sees the original background."""
    p = os.path.join(ASSETS, 'hdri', name + '.hdr')
    W = bpy.context.scene.world
    if not os.path.exists(p) or not W or not W.use_nodes: return False
    nt = W.node_tree; bg = next(n for n in nt.nodes if n.type == 'BACKGROUND'); out = next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD')
    env = nt.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(p, check_existing=True)
    bg2 = nt.nodes.new('ShaderNodeBackground'); bg2.inputs['Strength'].default_value = strength; nt.links.new(env.outputs['Color'], bg2.inputs['Color'])
    lp = nt.nodes.new('ShaderNodeLightPath'); mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs['Fac']); nt.links.new(bg2.outputs[0], mix.inputs[1]); nt.links.new(bg.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface']); return True

def apply(hdri_name='cayley_interior', hdri_strength=.35):
    done = []
    table = {**MAP, **EXTRA}
    for m in list(bpy.data.materials):
        spec = table.get(m.name) or next((v for k, v in table.items() if k.endswith('_') and m.name.startswith(k)), None)
        if spec and upgrade(m, spec): done.append(m.name)
    h = hdri(hdri_name, hdri_strength) if hdri_name else False
    print('PBR upgraded:', ', '.join(done), '| hdri:', h, flush=True)
    return done
