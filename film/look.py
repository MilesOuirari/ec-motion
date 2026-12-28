"""How the film is lit and what things are made of.

One low sun, one real sunset sky, and path-traced light. Every surface is
procedural: no image textures except the sky (Poly Haven, CC0).
"""
import math, os
import bpy
from mathutils import Vector
from kit import Nodes, srgb, lerp, mix

HERE = os.path.dirname(os.path.abspath(__file__))
SUN = srgb("#FFB058")  # sunlight through a lot of air
SKY = os.path.join(HERE, "assets", "sky", "sunset_1k.hdr")
SKY_SUN = math.pi - (0.6123 - 0.5) * 2 * math.pi  # azimuth of the sun in the panorama


class Look:
    pass


def renderer(s, width=1280, samples=4):
    s.render.engine = "CYCLES"
    c = s.cycles
    c.device, c.samples = "CPU", samples
    c.use_adaptive_sampling, c.adaptive_threshold, c.adaptive_min_samples = True, 0.04, 4
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 3, 1, 2, 2
    c.transparent_max_bounces = 32
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect, c.sample_clamp_direct = 3.0, 0.0
    c.blur_glossy = 0.6
    c.use_light_tree = False
    c.use_denoising, c.denoiser, c.denoising_quality = True, "OPENIMAGEDENOISE", "FAST"
    c.denoising_input_passes, c.denoising_prefilter = "RGB_ALBEDO_NORMAL", "FAST"
    c.denoising_use_gpu = False
    # ambient occlusion: light past the first bounce comes from the sky, dimmed by what is near
    c.use_fast_gi, c.fast_gi_method, c.ao_bounces_render = True, "REPLACE", 1
    s.world.light_settings.distance = 6.0
    s.world.light_settings.ao_factor = 0.9
    s.render.use_motion_blur, s.render.motion_blur_shutter = True, 0.5
    s.render.motion_blur_position = "CENTER"
    s.render.use_persistent_data = True
    s.render.resolution_x, s.render.resolution_y = width, width * 9 // 16
    s.view_settings.view_transform = "ACES 2.0"
    s.view_settings.exposure = 0.55
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.compression = 15


def bloom(s, threshold=1.6, strength=0.55, size=0.55):
    """Lens bloom on scene-linear light, before tone mapping."""
    g = bpy.data.node_groups.new("Bloom", "CompositorNodeTree")
    g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl, gl, out = g.nodes.new("CompositorNodeRLayers"), g.nodes.new("CompositorNodeGlare"), g.nodes.new("NodeGroupOutput")
    for name, v in (("Type", "Bloom"), ("Quality", "Medium"), ("Threshold", threshold), ("Smoothness", 0.5),
                    ("Strength", strength), ("Size", size), ("Maximum", 12.0), ("Clamp", True)):
        if name in gl.inputs:
            gl.inputs[name].default_value = v
    g.links.new(rl.outputs["Image"], gl.inputs["Image"])
    g.links.new(gl.outputs["Image"], out.inputs[0])
    s.compositing_node_group = g
    s.render.use_compositing = True


# ------------------------------------------------------------------- sky
def world(s):
    w = bpy.data.worlds.new("Sunset")
    s.world = w
    w.cycles.sampling_method = "NONE"  # the sun is a lamp; the rest of the sky is smooth
    t = w.node_tree
    t.nodes.clear()
    n = t.nodes.new
    tc, mp, env = n("ShaderNodeTexCoord"), n("ShaderNodeMapping"), n("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(SKY)
    cap, tint = n("ShaderNodeVectorMath"), n("ShaderNodeVectorMath")
    cap.operation, tint.operation = "MINIMUM", "MULTIPLY"
    cap.inputs[1].default_value = (9, 9, 9)
    tint.name = "tint"
    tint.inputs[1].default_value = (1, 1, 1)
    mp.name = "turn"
    bg, o = n("ShaderNodeBackground"), n("ShaderNodeOutputWorld")
    for a, b in ((tc.outputs["Generated"], mp.inputs[0]), (mp.outputs[0], env.inputs[0]), (env.outputs[0], cap.inputs[0]),
                 (cap.outputs[0], tint.inputs[0]), (tint.outputs[0], bg.inputs[0]), (bg.outputs[0], o.inputs[0])):
        t.links.new(a, b)
    lamp = bpy.data.lights.new("Sun", "SUN")
    lamp.angle = math.radians(2.2)  # a wide, hazy sun: shadows soften with distance
    lamp.use_shadow = True
    sun = bpy.data.objects.new("Sun", lamp)
    sun.rotation_mode = "QUATERNION"
    s.collection.objects.link(sun)
    return w, sun


class Light:
    """Time of day for one set: sun azimuth (degrees, 0 = +X, 90 = away from
    camera), elevation, strength, and the sky's level and tint."""

    def __init__(self, az=168, el=15, sun=15, sky=0.52, tint=(1.12, 0.98, 0.86), warm=SUN):
        self.az, self.el, self.sun, self.sky, self.tint, self.warm = math.radians(az), math.radians(el), sun, sky, tint, warm

    def direction(self):
        c = math.cos(self.el)
        return Vector((c * math.cos(self.az), c * math.sin(self.az), math.sin(self.el)))


def aim(tree, light, bake=None, f=0):
    """Turn a sky lookup so its sun sits where the lamp does, and grade it."""
    rot = (0, 0, SKY_SUN - light.az)
    tint = tuple(c * light.sky for c in light.tint)
    if bake:
        bake.key(tree, 'nodes["turn"].inputs[2].default_value', rot, f)
        bake.key(tree, 'nodes["tint"].inputs[1].default_value', tint, f)
    else:
        tree.nodes["turn"].inputs[2].default_value = rot
        tree.nodes["tint"].inputs[1].default_value = tint


GOLDEN = Light(az=132, el=13, sun=17, sky=0.60)
DUSK = Light(az=150, el=8, sun=2.6, sky=0.17, tint=(0.70, 0.86, 1.10), warm=srgb("#FF7A3C"))


# ------------------------------------------------------------- materials
def _bsdf(g, **v):
    b = g.add("ShaderNodeBsdfPrincipled")
    for k, x in v.items():
        g.set(b.inputs[k.replace("_", " ")], x)
    return b


def _noise(g, vec, scale, detail=2.0, rough=0.5, stretch=None):
    if stretch:
        vec = g.vec("MULTIPLY", vec, stretch)
    n = g.add("ShaderNodeTexNoise")
    g.set(n.inputs["Vector"], vec)
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = scale, detail, rough
    return n.outputs[0]


def _bump(g, h, strength, dist=0.02):
    b = g.add("ShaderNodeBump")
    b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = strength, dist
    g.set(b.inputs["Height"], h)
    return b.outputs[0]


def _range(g, x, lo, hi, a=0.3, b=0.7):
    n = g.add("ShaderNodeMapRange")
    n.inputs[1].default_value, n.inputs[2].default_value, n.inputs[3].default_value, n.inputs[4].default_value = a, b, lo, hi
    g.set(n.inputs[0], x)
    return n.outputs[0]


def _finish(g, bsdf, glow=2.4):
    """Object colour alpha: 1 is the material itself, 0 is a lamp of that colour."""
    info = g.info
    em, mx, o = g.add("ShaderNodeEmission"), g.add("ShaderNodeMixShader"), g.add("ShaderNodeOutputMaterial")
    path = g.add("ShaderNodeLightPath")
    # lamps are seen, mirrored and spill a little onto their neighbours
    s = g.math("MULTIPLY", glow, g.math("SUBTRACT", 1.0, g.math("MULTIPLY", path.outputs["Is Diffuse Ray"], 0.55)))
    g.set(em.inputs[0], info.outputs["Color"]), g.set(em.inputs[1], s)
    g.set(mx.inputs[0], info.outputs["Alpha"])
    g.t.links.new(em.outputs[0], mx.inputs[1]), g.t.links.new(bsdf.outputs[0], mx.inputs[2])
    g.t.links.new(mx.outputs[0], o.inputs[0])
    g.mat.cycles.emission_sampling = "NONE"
    return g.mat


def _start(name):
    g = Nodes(name)
    g.info = g.add("ShaderNodeObjectInfo")
    tc = g.add("ShaderNodeTexCoord")
    # every object gets its own piece of the pattern
    r = g.add("ShaderNodeCombineXYZ")
    for i in range(3):
        g.set(r.inputs[i], g.math("MULTIPLY", g.info.outputs["Random"], 37.0 + 11 * i))
    g.p = g.vec("ADD", tc.outputs["Object"], r.outputs[0])
    return g


def enamel(name, glow=2.4, sss=0.0, scale=1.0, coat=0.35):
    """Stoved machine enamel: mottled gloss, a trace of orange peel, thin clear coat."""
    g = _start(name)
    blot = _noise(g, g.p, 1.7 * scale, 4, 0.6)
    peel = _noise(g, g.p, 34 * scale, 1)
    col = g.vec("SCALE", g.info.outputs["Color"])
    g.set(col.node.inputs["Scale"], _range(g, blot, 0.90, 1.05))
    b = _bsdf(g, Base_Color=col, Roughness=_range(g, blot, 0.52, 0.27), Normal=_bump(g, peel, 0.10, 0.012 / scale),
              Coat_Weight=coat, Coat_Roughness=0.12)
    if sss:
        b.subsurface_method = "BURLEY"
        g.set(b.inputs["Subsurface Weight"], sss)
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.55, 0.32)
        b.inputs["Subsurface Scale"].default_value = 0.16 / scale
    return _finish(g, b, glow)


def metal(name, glow=2.4, scale=1.0, rough=(0.22, 0.42)):
    """Brushed, bead-blasted aluminium."""
    g = _start(name)
    brush = _noise(g, g.p, 6 * scale, 3, 0.7, stretch=(1, 1, 22))
    col = g.vec("SCALE", g.info.outputs["Color"])
    g.set(col.node.inputs["Scale"], _range(g, brush, 0.74, 0.92))
    b = _bsdf(g, Base_Color=col, Metallic=0.88, Roughness=_range(g, brush, *rough), Normal=_bump(g, brush, 0.06, 0.01 / scale))
    return _finish(g, b, glow)


def rubber(name, glow=2.4, scale=1.0):
    """Moulded polymer, matt and slightly pebbled."""
    g = _start(name)
    peb = _noise(g, g.p, 90 * scale, 1)
    blot = _noise(g, g.p, 2.2 * scale, 3)
    b = _bsdf(g, Base_Color=g.info.outputs["Color"], Roughness=_range(g, blot, 0.62, 0.42), Normal=_bump(g, peb, 0.18, 0.008 / scale))
    return _finish(g, b, glow)


def hologram(name, glow=1.6):
    """An echo of a body: light at its edges, almost nothing face-on."""
    g = Nodes(name)
    info = g.add("ShaderNodeObjectInfo")
    lw = g.add("ShaderNodeLayerWeight")
    lw.inputs[0].default_value = 0.30
    em, tr, mx, o = (g.add(k) for k in ("ShaderNodeEmission", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader", "ShaderNodeOutputMaterial"))
    g.set(em.inputs[0], info.outputs["Color"])
    em.inputs[1].default_value = glow
    g.set(mx.inputs[0], g.math("MULTIPLY_ADD", lw.outputs["Facing"], 0.75, 0.12))
    for a, b in ((tr.outputs[0], mx.inputs[1]), (em.outputs[0], mx.inputs[2]), (mx.outputs[0], o.inputs[0])):
        g.t.links.new(a, b)
    g.mat.cycles.emission_sampling = "NONE"
    return g.mat


def marking(name):
    """Road-marking paint: flat, worn through a little to the concrete."""
    g = _start(name)
    geo = g.add("ShaderNodeNewGeometry")
    wear = _noise(g, geo.outputs["Position"], 5.0, 4, 0.7)
    deep = g.add("ShaderNodeGamma")  # dark paint stays dark even where the low sun rakes across it
    g.set(deep.inputs[0], g.info.outputs["Color"])
    deep.inputs[1].default_value = 1.35
    col = g.vec("SCALE", deep.outputs[0])
    g.set(col.node.inputs["Scale"], _range(g, wear, 0.80, 1.0, 0.30, 0.45))
    return _finish(g, _bsdf(g, Base_Color=col, Roughness=1.0, Specular_IOR_Level=0.0), 2.4)


def floor(name, col, r0, r1, centre, joint=6.0, wet=1.0, skyline=False):
    """Poured and polished concrete with saw-cut joints and damp patches. Far
    away it dissolves into the haze at the sky's own horizon. With `skyline` the
    haze meets the sky exactly there, for shots that look out over the edge."""
    g = Nodes(name)
    geo = g.add("ShaderNodeNewGeometry")
    p = g.vec("SUBTRACT", geo.outputs["Position"], (*centre, 0))
    big = _noise(g, p, 0.10, 4, 0.55)
    mid = _noise(g, p, 0.9, 5, 0.62)
    fine = _noise(g, p, 11, 2, 0.6)
    tone = g.math("MULTIPLY", _range(g, mid, 0.80, 1.10), _range(g, fine, 0.93, 1.05))
    damp = g.math("MULTIPLY", _range(g, big, 0.0, 1.0, 0.50, 0.62), wet, clamp_=True)
    tone = g.math("MULTIPLY", tone, g.math("SUBTRACT", 1.0, g.math("MULTIPLY", damp, 0.38)))
    # saw cuts
    sep = g.add("ShaderNodeSeparateXYZ")
    g.set(sep.inputs[0], p)
    cut = None
    for ax in (0, 1):
        d = g.math("ABSOLUTE", g.math("SUBTRACT", g.math("PINGPONG", sep.outputs[ax], joint), joint * 0.5))
        k = g.math("LESS_THAN", d, 0.022)
        cut = k if cut is None else g.math("MAXIMUM", cut, k)
    tone = g.math("MULTIPLY", tone, g.math("SUBTRACT", 1.0, g.math("MULTIPLY", cut, 0.55)))
    c = g.vec("SCALE", (*col, ))
    g.set(c.node.inputs["Scale"], tone)
    rough = g.math("MULTIPLY_ADD", damp, -0.36, _range(g, mid, 0.55, 0.36))
    b = _bsdf(g, Base_Color=c, Roughness=rough, Normal=_bump(g, g.math("ADD", mid, g.math("MULTIPLY", fine, 0.3)), 0.10, 0.05))
    # haze: look up the sky along the same line of sight, laid flat
    inc = g.vec("MULTIPLY", geo.outputs["Incoming"], (-1, -1, 0))
    flat_ = g.vec("ADD", g.vec("NORMALIZE", inc), (0, 0, 0.035))
    if skyline:
        up = g.add("ShaderNodeSeparateXYZ")
        g.set(up.inputs[0], geo.outputs["Incoming"])
        lift = g.add("ShaderNodeCombineXYZ")
        g.set(lift.inputs[2], g.math("MINIMUM", g.math("ABSOLUTE", up.outputs[2]), 0.035))
        flat_ = g.vec("ADD", g.vec("NORMALIZE", inc), lift.outputs[0])
    m = g.add("ShaderNodeMapping")
    m.name = "turn"
    g.set(m.inputs[0], flat_)
    env = g.add("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(SKY, check_existing=True)
    g.set(env.inputs[0], m.outputs[0])
    tint = g.vec("MULTIPLY", g.vec("MINIMUM", env.outputs[0], (9, 9, 9)), (1, 1, 1))
    tint.node.name = "tint"
    em, mx, o = g.add("ShaderNodeEmission"), g.add("ShaderNodeMixShader"), g.add("ShaderNodeOutputMaterial")
    g.set(em.inputs[0], tint)
    d = g.vec("LENGTH", p, out="Value")
    k = g.math("DIVIDE", g.math("SUBTRACT", d, r0), r1 - r0, clamp_=True)
    k = g.math("SMOOTH_MIN", k, 1.0, 0.2)
    g.set(mx.inputs[0], k)
    g.t.links.new(b.outputs[0], mx.inputs[1]), g.t.links.new(em.outputs[0], mx.inputs[2]), g.t.links.new(mx.outputs[0], o.inputs[0])
    g.mat.cycles.emission_sampling = "NONE"
    return g.mat


def looks():
    L = Look()
    L.enamel = enamel("enamel")
    L.metal = metal("brushed metal")
    L.resin = enamel("resin", sss=0.75, coat=0.5)
    L.rubber = rubber("rubber")
    L.lamp = enamel("enamel, lamps up", glow=5.0)
    # the robot's own finishes; its parts are metres, scaled up, so the grain is finer
    L.shell = enamel("polymer shell", sss=0.22, scale=5.0, coat=0.25)
    L.anodised = metal("anodised", scale=5.0, rough=(0.30, 0.50))
    L.accent = enamel("orange polymer", sss=0.15, scale=5.0)
    L.paint = marking("floor paint")
    return L
