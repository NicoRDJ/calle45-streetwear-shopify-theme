# Calle 45 (fictional label): flat-lay garments built from 2D patterns.  blender -b -P render.py -- <test|all> <outdir>
import os, sys, math, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from studio import *
from mathutils import Vector, noise, geometry
MODE, OUT = args()[:2]
random.seed(45)

COLOURS = {'asphalt': ('#232325', '#f4e409'), 'brick': ('#96341f', '#f2eee6'), 'cobalt': ('#2440b8', '#f2eee6'), 'bone': ('#dfd9cb', '#161616')}

def fabric(name, printed=None, rib=False, shade=1.0, rect=None):
    """Heather cotton. `printed` is a mask laid flat over rect=(x0, y0, width, height)."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']; I = b.inputs
    I['Roughness'].default_value = .92; I['Sheen Weight'].default_value = .25; I['Sheen Roughness'].default_value = .5
    I['Specular IOR Level'].default_value = .2
    pos = nt.nodes.new('ShaderNodeNewGeometry')
    def rgb(n):
        node = nt.nodes.new('ShaderNodeRGB'); node.name = n; return node
    def mix(a, bb, fac, blend='MIX'):
        x = nt.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = blend
        if isinstance(fac, float): x.inputs['Factor'].default_value = fac
        else: nt.links.new(fac, x.inputs['Factor'])
        nt.links.new(a, x.inputs['A']); nt.links.new(bb, x.inputs['B']); return x.outputs['Result']
    base = rgb('base').outputs[0]
    speck = nt.nodes.new('ShaderNodeTexNoise'); speck.inputs['Scale'].default_value = 38; speck.inputs['Detail'].default_value = 2
    nt.links.new(pos.outputs['Position'], speck.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeMapRange'); ramp.inputs['From Min'].default_value = .35; ramp.inputs['From Max'].default_value = .65
    ramp.inputs['To Min'].default_value = .86 * shade; ramp.inputs['To Max'].default_value = 1.1 * shade
    nt.links.new(speck.outputs['Fac'], ramp.inputs['Value'])
    mul = nt.nodes.new('ShaderNodeVectorMath'); mul.operation = 'SCALE'
    nt.links.new(base, mul.inputs[0]); nt.links.new(ramp.outputs['Result'], mul.inputs['Scale'])
    color = mul.outputs['Vector']
    if printed:
        x0, y0, w, h = rect
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.vector_type = 'TEXTURE'; mp.inputs['Location'].default_value = (x0, y0, 0); mp.inputs['Scale'].default_value = (w, h, 1)
        nt.links.new(pos.outputs['Position'], mp.inputs['Vector'])
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(HERE, f'print-{printed}.png')); t.extension = 'CLIP'
        nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
        color = mix(color, rgb('ink').outputs[0], t.outputs['Alpha'])
    nt.links.new(color, I['Base Color'])
    knit = nt.nodes.new('ShaderNodeBump'); knit.inputs['Strength'].default_value = .5; knit.inputs['Distance'].default_value = .02
    fine = nt.nodes.new('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 60
    nt.links.new(pos.outputs['Position'], fine.inputs['Vector']); nt.links.new(fine.outputs['Fac'], knit.inputs['Height'])
    normal = knit.outputs['Normal']
    if rib:
        wave = nt.nodes.new('ShaderNodeTexWave'); wave.inputs['Scale'].default_value = 4.6; wave.bands_direction = 'X'
        nt.links.new(pos.outputs['Position'], wave.inputs['Vector'])
        r = nt.nodes.new('ShaderNodeBump'); r.inputs['Strength'].default_value = .9; r.inputs['Distance'].default_value = .035
        nt.links.new(wave.outputs['Fac'], r.inputs['Height']); nt.links.new(normal, r.inputs['Normal']); normal = r.outputs['Normal']
    nt.links.new(normal, I['Normal'])
    return m

def paint(materials, colour):
    body, ink = COLOURS[colour] if colour in COLOURS else colour
    for m in materials:
        for n in m.node_tree.nodes:
            if n.name == 'base': n.outputs[0].default_value = srgb(body)
            if n.name == 'ink': n.outputs[0].default_value = srgb(ink)

# ---------- pattern pieces ----------
def smooth_outline(pts, step=.09):
    """Catmull-Rom through the points; a repeated point makes a sharp corner."""
    out, n = [], len(pts)
    for i in range(n):
        p0, p1, p2, p3 = (Vector(pts[(i + k - 1) % n]) for k in range(4))
        length = (p2 - p1).length
        if length < 1e-6: continue
        c1 = p1 + (p2 - p0) / 6 if (p1 - p0).length > 1e-6 else p1
        c2 = p2 - (p3 - p1) / 6 if (p3 - p2).length > 1e-6 else p2
        k = max(1, int(length / step))
        for j in range(k):
            t = j / k; u = 1 - t
            out.append(u ** 3 * p1 + 3 * u * u * t * c1 + 3 * u * t * t * c2 + t ** 3 * p2)
    return out

def inside(p, poly):
    hit = False
    for i in range(len(poly)):
        a, b = poly[i], poly[i - 1]
        if (a.y > p.y) != (b.y > p.y) and p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x: hit = not hit
    return hit

def seg_dist(p, a, b):
    ab = b - a
    t = max(0, min(1, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - a - ab * t).length, t

def piece(name, outline, material, z=0, puff=.22, folds=(), wrinkle=.045, parent=None, mirror=False, edge=.5, grid=.07):
    pts = [(-x, y) for x, y in outline][::-1] if mirror else outline
    border = smooth_outline(pts)
    if mirror: folds = [((-a[0], a[1]), (-b[0], b[1]), w, h) for a, b, w, h in folds]
    edges = [(Vector(a), Vector(b), w, h) for a, b, w, h in folds]
    xs, ys = [p.x for p in border], [p.y for p in border]
    interior = []
    y = min(ys)
    row = 0
    while y < max(ys):
        x = min(xs) + (grid / 2 if row % 2 else 0)
        while x < max(xs):
            p = Vector((x, y))
            if inside(p, border) and min((p - q).length for q in border) > grid * .6: interior.append(p)
            x += grid
        y += grid * .87; row += 1
    n = len(border)
    verts2d = border + interior
    cons = [(i, (i + 1) % n) for i in range(n)]
    V, E, F, *_ = geometry.delaunay_2d_cdt(verts2d, cons, [list(range(n))], 1, 1e-6)
    verts = []
    for v in V:
        d = min(seg_dist(v, border[i], border[i - 1])[0] for i in range(n))
        rise = math.sqrt(max(0, min(1, d / edge)) * (2 - max(0, min(1, d / edge))))
        h = puff * rise
        for a, b, w, amp in edges:
            dist, t = seg_dist(v, a, b)
            if dist < w * 3: h += 2.1 * amp * math.exp(-(dist / (w * .8)) ** 2) * math.sin(math.pi * (.08 + .84 * t)) * rise
        warp = noise.noise(Vector((v.x * .8, v.y * .8, z)))
        h += rise * wrinkle * (1.5 * noise.noise(Vector((v.x * 1.15 + warp, v.y * .9, z * 7))) + .8 * noise.noise(Vector((v.x * 1.6 + v.y * .9, (v.y - v.x * .4) * 3.6 + warp, 3))) + .25 * noise.noise(Vector((v.x * 4, v.y * 4, 9))))
        verts.append((v.x, v.y, z + .012 + h))
    return mesh(name, verts, [tuple(f) for f in F], material, parent)

def band(name, path, width, material, parent=None):
    """A flat strap lying in the picture plane."""
    pts, verts, faces = smooth_path(path), [], []
    for i, p in enumerate(pts):
        tang = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = Vector((0, 0, 1)).cross(tang).normalized()
        for u, v in ((-.5, 0), (-.46, .07), (.46, .07), (.5, 0)): verts.append(p + side * u * width + Vector((0, 0, v)))
    for i in range(len(pts) - 1):
        for j in range(3):
            a = i * 4 + j; faces.append((a, a + 1, a + 5, a + 4))
    return mesh(name, verts, faces, material, parent)

def rope(name, path, r, material, parent=None):
    return sweep(name, smooth_path(path), lambda t: (r, r, 2), material, parent, csec=12, up=(0, 0, 1))

def smooth_path(pts, k=14):
    out = []
    for i in range(len(pts) - 1):
        p0, p1, p2, p3 = (Vector(pts[max(0, min(len(pts) - 1, i + d))]) for d in (-1, 0, 1, 2))
        for j in range(k):
            t = j / k
            out.append(.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return out + [Vector(pts[-1])]

BODY_RECT = (-2.5, -3.5, 5, 6)

def hoodie(side):
    g = empty('hoodie-' + side)
    body = fabric('b-' + side, f'hoodie-{side}', rect=BODY_RECT)
    cloth = fabric('c-' + side); rib = fabric('r-' + side, rib=True, shade=.92); inner = fabric('i-' + side, shade=.62)
    cord = mat('cord-' + side, '#e8e4da', 0, .8); tip = mat('tip', '#9a9ca0', 1, .35)
    sleeve = [(-2.3, 2.45), (-3.55, 2.0), (-4.35, .6), (-4.75, -1.3), (-4.95, -3.05), (-4.95, -3.05), (-3.85, -3.2), (-3.85, -3.2), (-3.35, -1.2), (-2.55, .55), (-2.0, 1.2)]
    cuff = [(-4.96, -3.0), (-4.96, -3.0), (-3.84, -3.16), (-3.84, -3.16), (-3.9, -3.85), (-3.9, -3.85), (-4.9, -3.72), (-4.9, -3.72)]
    sleeve_folds = [((-4.3, -.7), (-3.3, -.2), .16, .13), ((-4.55, -1.6), (-3.5, -1.35), .14, .11), ((-4.7, -2.4), (-3.75, -2.55), .1, .09), ((-3.6, 1.4), (-2.7, .4), .2, .12)]
    for m in (False, True):
        piece('sleeve', sleeve, cloth, 0, .24, sleeve_folds, .07, g, m)
        piece('cuff', cuff, rib, .02, .2, (), .02, g, m, edge=.25)
    torso = [(-1.0, 2.75), (-2.45, 2.4), (-2.72, .9), (-2.55, -1.2), (-2.68, -3.45), (-2.68, -3.45), (2.68, -3.45), (2.68, -3.45), (2.55, -1.2), (2.72, .9), (2.45, 2.4), (1.0, 2.75), (0, 2.6)]
    folds = [((-2.4, 1.0), (-1.0, -.2), .22, .11), ((2.45, .8), (1.2, -.5), .2, .1), ((-2.2, -2.7), (-.6, -3.2), .15, .1), ((2.3, -2.5), (.5, -3.05), .17, .08), ((-1.6, 2.2), (-.4, 1.4), .25, .05)]
    piece('torso', torso, body, .14, .3, folds, .055, g, edge=.7)
    hem = [(-2.68, -3.42), (-2.68, -3.42), (2.68, -3.42), (2.68, -3.42), (2.55, -4.2), (2.55, -4.2), (-2.55, -4.2), (-2.55, -4.2)]
    piece('hem', hem, rib, .16, .24, (), .025, g, edge=.25)
    if side == 'front':
        piece('hood', [(-1.55, 2.45), (-1.75, 3.55), (-1.15, 4.55), (0, 4.9), (1.15, 4.55), (1.75, 3.55), (1.55, 2.45), (0, 2.3)], cloth, .05, .34, [((-1.2, 3.0), (-.7, 4.3), .18, .12), ((1.2, 3.0), (.7, 4.3), .18, .12)], .05, g)
        piece('lining', [(-1.12, 2.72), (-.95, 3.55), (0, 3.98), (.95, 3.55), (1.12, 2.72), (0, 1.98), (0, 1.98)], inner, .5, .05, (), .03, g, edge=.3)
        rope('rim', [(-1.2, 2.7, .62), (-1.0, 3.56, .62), (0, 4.03, .6), (1.0, 3.56, .62), (1.2, 2.7, .62), (.55, 2.25, .68), (0, 1.92, .7), (-.55, 2.25, .68), (-1.2, 2.7, .62)], .1, cloth, g)
        piece('pocket', [(-1.3, -1.15), (-1.3, -1.15), (1.3, -1.15), (1.3, -1.15), (1.95, -2.6), (1.95, -3.38), (1.95, -3.38), (-1.95, -3.38), (-1.95, -3.38), (-1.95, -2.6)], cloth, .46, .12, [((-1.2, -1.4), (-1.8, -2.5), .05, .07), ((1.2, -1.4), (1.8, -2.5), .05, .07)], .035, g, edge=.3)
        for s in (-1, 1):
            path = [(s * .42, 2.3, .72), (s * .52, 1.45, .66), (s * .38, .65, .62), (s * .55, -.1, .6)]
            rope('cord', path, .045, cord, g)
            cyl('tip', .065, .32, (s * .57, -.27, .6), tip, g, 'y', .02).rotation_euler.z = math.radians(s * 10)
            cyl('eyelet', .09, .05, (s * .42, 2.3, .72), tip, g, 'z', .02)
    else:
        hood = [(-1.6, 2.75), (-1.42, 1.85), (-.85, 1.15), (0, .9), (.85, 1.15), (1.42, 1.85), (1.6, 2.75), (0, 3.05)]
        cloth_back = fabric('h-' + side, f'hoodie-{side}', rect=BODY_RECT, shade=.96)
        piece('hood', hood, cloth_back, .5, .22, [((0, 2.8), (0, 1.1), .07, -.05), ((-1.2, 2.3), (-.5, 1.4), .2, .07), ((1.2, 2.3), (.5, 1.4), .2, .07)], .06, g)
        rope('hood-seam', [(0, 3.0, .76), (0, 2.0, .9), (0, 1.0, .68)], .016, inner, g)
    return g, [body, cloth, rib, inner] + [m for m in bpy.data.materials if m.name == 'h-' + side]

def tee():
    g = empty('tee')
    body = fabric('tee-b', 'tee-front', rect=(-2.5, -3.2, 5, 6)); cloth = fabric('tee-c'); rib = fabric('tee-r', rib=True, shade=.9); inner = fabric('tee-i', shade=.6)
    sleeve = [(-2.2, 2.55), (-3.3, 2.25), (-4.35, .85), (-4.35, .85), (-3.2, .2), (-3.2, .2), (-2.3, 1.1), (-1.9, 1.6)]
    for m in (False, True):
        piece('sleeve', sleeve, cloth, 0, .14, [((-3.6, 1.7), (-2.6, .9), .14, .08)], .06, g, m)
    torso = [(-1.0, 2.85), (-2.45, 2.45), (-2.6, 1.0), (-2.4, -1.3), (-2.55, -4.0), (-2.55, -4.0), (2.55, -4.0), (2.55, -4.0), (2.4, -1.3), (2.6, 1.0), (2.45, 2.45), (1.0, 2.85), (.55, 2.35), (0, 2.18), (-.55, 2.35)]
    piece('torso', torso, body, .08, .2, [((-2.3, 1.1), (-.9, .1), .2, .09), ((2.3, .6), (1.1, -.8), .22, .09), ((-2.2, -2.9), (-.4, -3.6), .18, .09), ((1.9, -2.2), (.8, -3.7), .2, .07)], .075, g, edge=.5)
    piece('neck-in', [(-.95, 2.84), (0, 3.02), (.95, 2.84), (.55, 2.38), (0, 2.2), (-.55, 2.38)], inner, .02, .05, (), .01, g, edge=.2)
    rope('collar', [(-1.02, 2.88, .2), (-.6, 2.34, .34), (0, 2.14, .36), (.6, 2.34, .34), (1.02, 2.88, .2)], .12, rib, g)
    rope('collar-back', [(-1.02, 2.88, .2), (0, 3.08, .2), (1.02, 2.88, .2)], .1, rib, g)
    return g, [body, cloth, rib, inner]

def tote():
    g = empty('tote')
    body = fabric('tote-b', 'tote-front', rect=(-2.5, -3.9, 5, 6)); strap = fabric('tote-s', rib=True, shade=.92)
    bag = [(-2.45, 1.5), (-2.45, 1.5), (2.45, 1.5), (2.45, 1.5), (2.62, -.8), (2.5, -3.9), (2.5, -3.9), (-2.5, -3.9), (-2.5, -3.9), (-2.62, -.8)]
    piece('bag', bag, body, .05, .26, [((-2.3, .2), (-1.0, -1.4), .2, .1), ((2.3, -.4), (.9, -2.2), .22, .08), ((-1.6, -3.4), (.6, -3.75), .15, .09), ((-1.45, 1.4), (-1.1, .1), .14, .08), ((1.45, 1.4), (1.1, .1), .14, .08)], .08, g, edge=.45)
    band('strap-back', [(-1.3, .9, .2), (-1.3, 1.7, .22), (-1.12, 2.85, .06), (0, 3.45, .05), (1.12, 2.85, .06), (1.3, 1.7, .22), (1.3, .9, .2)], .32, strap, g)
    band('strap-front', [(-1.55, .55, .5), (-1.55, 1.6, .48), (-1.34, 3.3, .1), (0, 4.0, .09), (1.34, 3.3, .1), (1.55, 1.6, .48), (1.55, .55, .5)], .34, strap, g)
    return g, [body, strap]

floor = mesh('floor', [(-60, -60, 0), (60, -60, 0), (60, 60, 0), (-60, 60, 0)], [(0, 1, 2, 3)], mat('floor', '#ffffff', 0, 1), smooth=False)
floor.is_shadow_catcher = True
world(.36)
area((-11, 7, 6.5), 2300, 3, color=(1, .96, .92)); area((9, -2, 7), 420, 9, color=(.9, .93, 1)); area((0, -9, 6), 160, 8)
setup(look_name='AgX - Medium High Contrast')
scene.view_settings.exposure = .05

def show(g):
    keep = {floor, g, *g.children_recursive}
    for o in scene.collection.objects:
        if o.type not in ('LIGHT', 'CAMERA'): o.hide_render = o not in keep

def shoot(name, built, colour, w, h, samples, target=(0, .25, 0), span=11.2):
    g, mats = built
    paint(mats, colour); show(g)
    view(0, 90, 40, target, 100, ortho=span)
    render(OUT, name, w, h, samples)

if MODE == 'test':
    shoot('test-front', hoodie('front'), 'cobalt', 750, 800, 24)
    shoot('test-back', hoodie('back'), 'asphalt', 750, 800, 24)
    shoot('test-tee', tee(), 'bone', 750, 800, 24, (0, -.4, 0), 10)
    shoot('test-tote', tote(), ('#d8cdb4', '#1c1c1c'), 750, 800, 24, (0, 0, 0), 9.4)
else:
    front, back = hoodie('front'), hoodie('back')
    for c in COLOURS:
        shoot(f'hoodie-{c}-front', front, c, 1400, 1500, 80)
        shoot(f'hoodie-{c}-back', back, c, 1400, 1500, 80)
    t = tee()
    for c in ('bone', 'asphalt'):
        shoot(f'tee-{c}', t, c, 1300, 1400, 80, (0, -.4, 0), 10)
    shoot('tote', tote(), ('#d8cdb4', '#1c1c1c'), 1300, 1400, 80, (0, 0, 0), 9.4)
    # close-ups of the fabric and print
    shoot('detail-chest', front, 'brick', 1400, 1100, 128, (.7, 1.0, 0), 4.2)
    shoot('detail-back', back, 'bone', 1400, 1100, 128, (0, -1.3, 0), 5)
