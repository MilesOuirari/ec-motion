"""Small toolkit on top of bpy: palette, easing, a terse shader-graph builder,
shared meshes, stages, and baking of plain Python motion into keyframes.
Light and materials live in look.py.
"""
import math
import bpy
from mathutils import Matrix, Vector


def srgb(h):
    """'#rrggbb' -> linear RGB tuple."""
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


# Cabinet grey, machine-enamel green, vermilion signal, yellow reply.
GREY = srgb("#D3D9D5")
GREEN = srgb("#5E8268")
DEEP = srgb("#2F4A3C")
INK = srgb("#1E2925")
STEEL = srgb("#EDF1EE")
RED = srgb("#F2401B")
YELLOW = srgb("#FFC526")
NIGHT = srgb("#0C1716")
NIGHT_BODY = srgb("#3C5A4C")
GLOW = srgb("#FF6A3D")


# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease(t, a=0.0, b=1.0):
    """Smootherstep of t between a and b."""
    x = clamp((t - a) / (b - a))
    return x * x * x * (x * (x * 6 - 15) + 10)


def out(t, a, b):
    """Cubic ease-out, for things that arrive."""
    x = clamp((t - a) / (b - a))
    return 1 - (1 - x) ** 3


def spring(t, a, dur=0.7, bounce=0.18):
    """0 -> 1 with one small overshoot."""
    x = (t - a) / dur
    if x <= 0:
        return 0.0
    if x >= 1.6:
        return 1.0
    return 1 - math.exp(-5.5 * x) * math.cos(7.5 * x) * (1 + bounce * x)


def lerp(a, b, k):
    return a + (b - a) * k


def mix(c1, c2, k):
    return tuple(lerp(a, b, k) for a, b in zip(c1, c2))


# ------------------------------------------------------------- materials
class Nodes:
    """Terse node-graph builder for shader maths."""

    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.t = self.mat.node_tree
        self.t.nodes.clear()

    def add(self, kind):
        return self.t.nodes.new(kind)

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=0.0, c=None, clamp_=False):
        n = self.add("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp_
        self.set(n.inputs[0], a), self.set(n.inputs[1], b)
        if c is not None:
            self.set(n.inputs[2], c)
        return n.outputs[0]

    def vec(self, op, a, b=None, out="Vector"):
        n = self.add("ShaderNodeVectorMath")
        n.operation = op
        self.set(n.inputs[0], a)
        if b is not None:
            self.set(n.inputs[1], b)
        return n.outputs[out]

    def mixc(self, f, a, b, blend="MIX"):
        n = self.add("ShaderNodeMix")
        n.data_type, n.blend_type, n.clamp_factor = "RGBA", blend, True
        self.set(n.inputs[0], f), self.set(n.inputs[6], a), self.set(n.inputs[7], b)
        return n.outputs[2]


# ---------------------------------------------------------------- meshes
def _mesh(name, bevel=0.0, seg=3, smooth=35):
    """Turn the active primitive into a shared, bevelled mesh datablock."""
    ob = bpy.context.object
    if bevel:
        m = ob.modifiers.new("b", "BEVEL")
        m.width, m.segments, m.limit_method, m.angle_limit = bevel, seg, "ANGLE", math.radians(40)
        bpy.ops.object.modifier_apply(modifier="b")
    me = ob.data
    me.name = name
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(smooth))
    bpy.data.objects.remove(ob)
    me.use_fake_user = True
    return me


def box(name, x, y, z, bevel=0.04, base=True):
    """Box with its origin at the base centre (or true centre)."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    ob = bpy.context.object
    ob.data.transform(Matrix.Translation((0, 0, 0.5 if base else 0)))
    ob.data.transform(Matrix.Diagonal((x, y, z, 1)))
    return _mesh(name, bevel)


def cyl(name, r, h, bevel=0.03, v=48, base=True, r2=None):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=v)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=h, vertices=v)
    if base:
        bpy.context.object.data.transform(Matrix.Translation((0, 0, h / 2)))
    return _mesh(name, bevel)


def ball(name, r):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=40, ring_count=20)
    return _mesh(name, 0, smooth=180)


def torus(name, R, r):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=96, minor_segments=20)
    return _mesh(name, 0, smooth=180)


def lathe(name, profile, v=72):
    """Surface of revolution from [(r, z), ...]."""
    verts, faces = [], []
    n = len(profile)
    for i in range(v):
        a = 2 * math.pi * i / v
        verts += [(r * math.cos(a), r * math.sin(a), z) for r, z in profile]
    for i in range(v):
        j = (i + 1) % v
        faces += [(i * n + k, j * n + k, j * n + k + 1, i * n + k + 1) for k in range(n - 1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    return _mesh(name, 0, smooth=40)


# ----------------------------------------------------------------- stage
class Stage:
    """One set: a collection of objects standing at its own place in the world,
    visible only during its own frame range."""

    def __init__(self, name, origin, ranges, L, light, floor, dusk=False):
        self.name, self.o, self.ranges = name, Vector(origin), ranges
        self.L, self.light, self.dusk = L, light, dusk
        self.col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(self.col)
        self.root = bpy.data.objects.new(name + ".root", None)
        self.root.location = origin
        self.col.objects.link(self.root)
        self.mat = L.lamp if dusk else L.enamel
        bpy.ops.mesh.primitive_plane_add(size=1600)
        ob = bpy.context.object
        me = ob.data
        bpy.data.objects.remove(ob)
        me.materials.append(floor)
        self.floor = bpy.data.objects.new(name + ".floor", me)
        self.floor.parent = self.root
        self.col.objects.link(self.floor)

    def _stuff(self, col, lit):
        """What a part is made of, unless told: steel is metal, ink is rubber."""
        if lit > 0 and col is STEEL:
            return self.L.metal
        if lit > 0 and col is INK:
            return self.L.rubber
        return self.mat

    def put(self, data, loc=(0, 0, 0), col=GREEN, lit=1.0, rot=(0, 0, 0), scale=1.0, shadow=True,
            parent=None, mat=None, name=None):
        if data is not None and hasattr(data, "materials") and not data.materials:
            data.materials.append(None)
        ob = bpy.data.objects.new(name or (data.name if data else "pivot"), data)
        ob.location, ob.rotation_euler = loc, rot
        ob.scale = (scale,) * 3 if isinstance(scale, (int, float)) else scale
        ob.color = (*col, lit)
        ob.parent = parent or self.root
        self.col.objects.link(ob)
        if data is not None:
            ob.material_slots[0].link = "OBJECT"
            ob.material_slots[0].material = mat or self._stuff(col, lit)
            if not shadow and lit == 0:  # lamps and drawn marks cast none
                ob.visible_shadow = False
        return ob

    def text(self, s, loc, size=1.0, col=INK, rot=(0, 0, 0), align="LEFT", font="semi", extrude=0.0, lit=None,
             shadow=False, parent=None, bevel=0.0):
        cu = bpy.data.curves.new("txt " + s[:18], "FONT")
        cu.body, cu.size, cu.align_x, cu.font = s, size, align, FONTS[font]
        cu.extrude, cu.bevel_depth, cu.resolution_u = extrude, bevel, 6
        cu.materials.append(None)
        if lit is None:  # paint by day, lamps by night
            lit = 0.0 if self.dusk else 1.0
        # lettering painted on the floor is stretched, like road markings, to read upright from the camera
        k = (1, FLOOR_STRETCH, 1) if not any(rot) else 1.0
        return self.put(cu, loc, col, lit, rot, scale=k, shadow=shadow, parent=parent, mat=self.mat if any(rot) else self.L.paint)


FONTS = {}
FLOOR_STRETCH = 1.45


def load_fonts(**paths):
    for k, p in paths.items():
        FONTS[k] = bpy.data.fonts.load(p)


# ---------------------------------------------------------------- baking
class Bake:
    """Collects samples of plain Python motion and writes them as linear
    keyframes, dropping the ones that sit on a straight line."""

    def __init__(self):
        self.ch = {}

    def key(self, ob, path, value, frame):
        vals = value if hasattr(value, "__len__") else (value,)
        for i, v in enumerate(vals):
            self.ch.setdefault((ob, path, i if hasattr(value, "__len__") else -1), []).append((frame, float(v)))

    @staticmethod
    def _thin(s):
        if len(s) < 3:
            return s
        keep = [s[0]]
        for a, b, c in zip(s, s[1:], s[2:]):
            linear = a[1] + (c[1] - a[1]) * (b[0] - a[0]) / (c[0] - a[0])
            if abs(linear - b[1]) > 1e-6 or keep[-1][0] < a[0] and abs(b[1] - a[1]) > 1e-6:
                keep.append(b)
        keep.append(s[-1])
        return keep

    def write(self):
        total = 0
        for (ob, path, idx), s in self.ch.items():
            if max(v for _, v in s) - min(v for _, v in s) < 1e-7:
                if idx < 0:
                    head, _, tail = path.rpartition(".")
                    own = ob.path_resolve(head) if head else ob
                    setattr(own, tail, type(getattr(own, tail))(s[0][1]))
                else:
                    ob.path_resolve(path)[idx] = s[0][1]
                continue
            s = self._thin(s)
            ad = ob.animation_data_create()
            if ad.action is None:
                ad.action = bpy.data.actions.new(ob.name)
            fc = ad.action.fcurve_ensure_for_datablock(ob, path, index=max(idx, 0))
            fc.keyframe_points.add(len(s))
            fc.keyframe_points.foreach_set("co", [x for p in s for x in p])
            const = path in ("hide_render", "hide_viewport")
            fc.keyframe_points.foreach_set("interpolation", [0 if const else 1] * len(s))
            fc.update()
            total += len(s)
        return total
