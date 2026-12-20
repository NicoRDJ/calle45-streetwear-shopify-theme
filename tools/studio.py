"""Small Blender studio toolkit: materials, mesh builders, lights, camera and render settings."""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def srgb(h):
    c = [int(h[i:i+2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)

def mat(name, color='#808080', metal=0, rough=.5, bump=None, coat=0, aniso=0, image=None,
        trans=0, ior=1.45, emit=None, strength=0, sss=0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    I = b.inputs
    I['Base Color'].default_value = srgb(color); I['Metallic'].default_value = metal
    I['Roughness'].default_value = rough; I['Coat Weight'].default_value = coat
    I['Anisotropic'].default_value = aniso; I['Transmission Weight'].default_value = trans; I['IOR'].default_value = ior
    if sss: I['Subsurface Weight'].default_value = sss; I['Subsurface Scale'].default_value = .2
    if emit: I['Emission Color'].default_value = srgb(emit); I['Emission Strength'].default_value = strength
    if image:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(image)
        nt.links.new(t.outputs['Color'], I['Base Color'])
    if bump:
        kind, scale, amount, dist = bump
        tc = nt.nodes.new('ShaderNodeTexCoord')
        t = nt.nodes.new('ShaderNodeTexVoronoi' if kind == 'cells' else 'ShaderNodeTexNoise')
        t.inputs['Scale'].default_value = scale
        nt.links.new(tc.outputs['Object'], t.inputs['Vector'])
        bn = nt.nodes.new('ShaderNodeBump'); bn.inputs['Strength'].default_value = amount; bn.inputs['Distance'].default_value = dist
        nt.links.new(t.outputs['Distance' if kind == 'cells' else 'Fac'], bn.inputs['Height'])
        nt.links.new(bn.outputs['Normal'], I['Normal'])
    return m

def set_color(m, h):
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = srgb(h)

def set_image(m, path):
    next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE').image = bpy.data.images.load(path, check_existing=True)

def link(o, parent=None):
    scene.collection.objects.link(o); o.parent = parent; return o

def empty(name, parent=None):
    return link(bpy.data.objects.new(name, None), parent)

def mesh(name, verts, faces, material, parent=None, uvs=None, sub=0, smooth=True, bevel=0):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    if uvs:
        layer = me.uv_layers.new()
        for poly in me.polygons:
            for li in poly.loop_indices:
                layer.data[li].uv = uvs[me.loops[li].vertex_index]
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = smooth
    me.materials.append(material)
    o = link(bpy.data.objects.new(name, me), parent)
    if bevel:
        md = o.modifiers.new('bevel', 'BEVEL'); md.width = bevel; md.segments = 3; md.limit_method = 'ANGLE'
        o.modifiers.new('wn', 'WEIGHTED_NORMAL')
    if sub:
        md = o.modifiers.new('sub', 'SUBSURF'); md.levels = md.render_levels = sub
    return o

def superellipse(t, a, b, n=2):
    c, s = math.cos(t), math.sin(t)
    return a * math.copysign(abs(c) ** (2 / n), c), b * math.copysign(abs(s) ** (2 / n), s)

def lathe(name, profile, material, parent=None, seg=160, closed=False, **kw):
    """profile: list of (radius, z), revolved around the Z axis."""
    verts, faces, k = [], [], len(profile)
    for i in range(seg):
        a = 2 * math.pi * i / seg
        verts += [(r * math.cos(a), r * math.sin(a), z) for r, z in profile]
    for i in range(seg):
        for j in range(k if closed else k - 1):
            a, b = i * k + j, ((i + 1) % seg) * k + j
            a2, b2 = i * k + (j + 1) % k, ((i + 1) % seg) * k + (j + 1) % k
            faces.append((a, b, b2, a2))
    return mesh(name, verts, faces, material, parent, **kw)

def sweep(name, path, section, material, parent=None, csec=32, up=(1, 0, 0), **kw):
    """path: points. section(t) -> (half width along `up`, half thickness, squareness). Capped."""
    verts, faces, N, up = [], [], len(path), Vector(up)
    for i, p in enumerate(path):
        tang = (Vector(path[min(i + 1, N - 1)]) - Vector(path[max(i - 1, 0)])).normalized()
        side = (up - tang * up.dot(tang)).normalized()
        nor = tang.cross(side).normalized()
        a, b, n = section(i / (N - 1))
        for j in range(csec):
            u, v = superellipse(2 * math.pi * j / csec, a, b, n)
            verts.append(Vector(p) + side * u + nor * v)
    for i in range(N - 1):
        for j in range(csec):
            a, b = i * csec + j, i * csec + (j + 1) % csec
            faces.append((a, b, b + csec, a + csec))
    faces.append(tuple(range(csec))[::-1]); faces.append(tuple(range((N - 1) * csec, N * csec)))
    return mesh(name, verts, faces, material, parent, **kw)

def prism(name, pts, depth, material, parent=None, z=0, bevel=.01, smooth=False, **kw):
    """Extrude a 2D outline (list of (x, y)) along Z."""
    n = len(pts)
    verts = [(x, y, z) for x, y in pts] + [(x, y, z + depth) for x, y in pts]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return mesh(name, verts, faces, material, parent, bevel=bevel, smooth=smooth, **kw)

def cyl(name, r, depth, loc, material, parent=None, axis='z', bevel=.02, seg=64):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=depth)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(material)
    for p in me.polygons: p.use_smooth = True
    o = link(bpy.data.objects.new(name, me), parent); o.location = loc
    if axis == 'x': o.rotation_euler.y = math.pi / 2
    if axis == 'y': o.rotation_euler.x = math.pi / 2
    if bevel:
        md = o.modifiers.new('bevel', 'BEVEL'); md.width = bevel; md.segments = 3; md.limit_method = 'ANGLE'
        o.modifiers.new('wn', 'WEIGHTED_NORMAL')
    return o

def text(body, size, material, parent=None, loc=(0, 0, 0), extrude=.004, font=None, spacing=1.0):
    cu = bpy.data.curves.new(body, 'FONT'); cu.body = body; cu.size = size; cu.space_character = spacing
    cu.align_x = cu.align_y = 'CENTER'; cu.extrude = extrude; cu.materials.append(material)
    if font: cu.font = bpy.data.fonts.load(font, check_existing=True)
    o = link(bpy.data.objects.new(body, cu), parent); o.location = loc; return o

# ---------------- lights and camera ----------------
def world(strength=.35, hdri=None, color=None):
    w = bpy.data.worlds.new('w'); scene.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes['Background']
    if color:
        bg.inputs['Color'].default_value = srgb(color)
    else:
        path = hdri or os.path.join(bpy.utils.system_resource('DATAFILES'), 'studiolights', 'world', 'studio.exr')
        env = nt.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(path)
        nt.links.new(env.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = strength

def look(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()

def area(loc, energy, size, size_y=None, color=(1, 1, 1), target=(0, 0, 0)):
    l = bpy.data.lights.new('a', 'AREA'); l.energy = energy; l.color = color; l.size = size
    if size_y: l.shape = 'RECTANGLE'; l.size_y = size_y
    o = link(bpy.data.objects.new('a', l)); o.location = loc; look(o, target); return o

_cam = None
def camera():
    global _cam
    if not _cam:
        d = bpy.data.cameras.new('c'); _cam = link(bpy.data.objects.new('cam', d)); scene.camera = _cam
    return _cam

def view(yaw, elev, dist, target=(0, 0, 0), lens=85, fstop=None, focus=None, ortho=None):
    """yaw 0 looks from -Y; elev 90 looks straight down with +Y up."""
    cam = camera(); y, p, t = math.radians(yaw), math.radians(elev), Vector(target)
    cam.location = t + Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p))) * dist
    cam.rotation_euler = (math.radians(90 - elev), 0, y)
    d = cam.data; d.lens = lens
    d.type = 'ORTHO' if ortho else 'PERSP'
    if ortho: d.ortho_scale = ortho
    d.dof.use_dof = fstop is not None
    if fstop: d.dof.aperture_fstop = fstop; d.dof.focus_distance = (cam.location - Vector(focus or target)).length

# ---------------- render ----------------
def setup(transparent=True, look_name='AgX - Medium High Contrast', threshold=.02):
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'; prefs.get_devices()
    for d in prefs.devices: d.use = d.type == 'METAL'
    c = scene.cycles; c.device = 'GPU'; c.use_adaptive_sampling = True; c.adaptive_threshold = threshold; c.use_denoising = True
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = 'AgX'
    if look_name: scene.view_settings.look = look_name
    s = scene.render.image_settings; s.file_format = 'PNG'; s.color_mode = 'RGBA' if transparent else 'RGB'
    scene.render.use_persistent_data = True

def render(out, name, w, h, samples):
    path = os.path.join(out, name + '.png')
    if os.path.exists(path): return
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.cycles.samples = samples; scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print('RENDERED', name, flush=True)

def args():
    return sys.argv[sys.argv.index('--') + 1:]
