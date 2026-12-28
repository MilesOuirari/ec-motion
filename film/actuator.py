"""The inside of a robot joint, part by part, along one axis.

A hollow-shaft servo joint as they are generally built: motor, strain-wave
gear, torque sensor, encoder, and a round controller board with the network's
in and out ports. It is a teaching model, not PAL Robotics' own design, which
is not public. Built along +Z, radius about 1.
"""
import math
from kit import *

TAU = 2 * math.pi
_m = {}


def ring(name, ro, ri, h, n=96, c=0.02, smooth=38):
    """Chamfered annulus. ro and ri are numbers or functions of the angle."""
    if name in _m:
        return _m[name]
    fo = ro if callable(ro) else lambda a: ro
    fi = ri if callable(ri) else lambda a: ri
    verts, faces = [], []
    for i in range(n):
        a = TAU * i / n
        o, k = fo(a), fi(a)
        for r, z in ((k, c), (k + c, 0), (o - c, 0), (o, c), (o, h - c), (o - c, h), (k + c, h), (k, h - c)):
            verts.append((r * math.cos(a), r * math.sin(a), z - h / 2))
    for i in range(n):
        j = (i + 1) % n
        faces += [(i * 8 + k, i * 8 + (k + 1) % 8, j * 8 + (k + 1) % 8, j * 8 + k) for k in range(8)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], [f[::-1] for f in faces])
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.set_sharp_from_angle(angle=math.radians(smooth))
    me.use_fake_user = True
    _m[name] = me
    return me


def teeth(r, depth, n, phase=0.0):
    """Radius of a gear edge: trapezoid teeth."""
    def f(a):
        x = ((a / TAU * n + phase) % 1.0)
        return r + depth * clamp((0.5 - abs(x - 0.5)) * 6 - 0.75, 0, 1)
    return f


def _box(name, *a, **k):
    if name not in _m:
        _m[name] = box(name, *a, **k)
    return _m[name]


def _cyl(name, *a, **k):
    if name not in _m:
        _m[name] = cyl(name, *a, **k)
    return _m[name]


COPPER, PCB, GOLD, DARK = srgb("#C8713A"), srgb("#1E6B45"), srgb("#E3B04B"), srgb("#23292B")
CHROME, NICKEL, WHITE = srgb("#D9DCDD"), srgb("#8F979B"), srgb("#E9E6DF")

# name: (resting place, place in the exploded view), along the axis
PLAN = {"cap": (-0.98, -4.10), "board": (-0.76, -3.05), "encoder": (-0.60, -2.25), "stator": (-0.18, -1.15), "rotor": (-0.18, 0.10),
        "housing": (-0.12, 1.25), "wave": (0.40, 2.05), "flex": (0.44, 2.70), "spline": (0.44, 3.35), "bearing": (0.66, 3.90),
        "torque": (0.78, 4.45), "flange": (0.92, 5.05)}


class Actuator:
    def __init__(self, st, B, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0, parent=None, fine=True):
        self.B, L = B, st.L
        put = st.put
        self.root = put(None, loc, rot=rot, scale=scale, parent=parent)
        self.p = {n: put(None, (0, 0, a), parent=self.root) for n, (a, _) in PLAN.items()}
        p, metal, enamel_, black = self.p, L.anodised, L.enamel, L.rubber

        def add(where, me, col, mat, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0, lit=1.0):
            return put(me, loc, col, lit, rot, scale, parent=p[where], mat=mat)

        def around(n, r, z=0.0, phase=0.0):
            for i in range(n):
                a = TAU * (i + phase) / n
                yield (r * math.cos(a), r * math.sin(a), z), (0, 0, a)
        bolt = _cyl("a.bolt", 0.045, 0.09, 0.012, v=6 if fine else 6, base=False)
        # output flange
        add("flange", ring("a.flange", 0.80, 0.26, 0.13), CHROME, metal)
        for loc, r in around(12, 0.62, 0.07):
            add("flange", bolt, DARK, black, loc, r)
        # torque sensor: a wheel that twists by microns, with strain gauges on its spokes
        add("torque", ring("a.tq.rim", 0.86, 0.72, 0.10), CHROME, metal)
        add("torque", ring("a.tq.hub", 0.40, 0.26, 0.10), CHROME, metal)
        for loc, r in around(6, 0.56):
            add("torque", _box("a.tq.spoke", 0.40, 0.10, 0.08, 0.015, base=False), CHROME, metal, loc, r)
            add("torque", _box("a.tq.gauge", 0.14, 0.07, 0.012, 0.0, base=False), GOLD, enamel_, (loc[0], loc[1], 0.046), r)
        # cross-roller bearing
        add("bearing", ring("a.br.out", 0.92, 0.80, 0.14), CHROME, metal)
        add("bearing", ring("a.br.in", 0.68, 0.56, 0.14), CHROME, metal)
        for loc, r in around(30, 0.74):
            add("bearing", _cyl("a.br.roll", 0.05, 0.10, 0.008, v=14, base=False), WHITE, metal, loc, (math.pi / 4, 0, r[2]))
        # strain-wave gear: circular spline, flexspline, wave generator
        add("spline", ring("a.cs", 0.94, teeth(0.735, 0.035, 64), 0.22, n=640, c=0.012, smooth=25), NICKEL, metal)
        ov = lambda r, e: (lambda a: r + e * math.cos(2 * a))  # noqa: E731
        gear = teeth(0.70, 0.035, 62)
        add("flex", ring("a.fs", lambda a: gear(a) + 0.016 * math.cos(2 * a), ov(0.665, 0.016), 0.20, n=620, c=0.010, smooth=25), CHROME, metal)
        add("flex", ring("a.fs.cup", 0.68, 0.66, 0.42, c=0.006), CHROME, metal, (0, 0, 0.18))
        add("flex", ring("a.fs.end", 0.68, 0.30, 0.03, c=0.008), CHROME, metal, (0, 0, 0.39))
        add("wave", ring("a.wg.plug", ov(0.50, 0.022), 0.24, 0.18), NICKEL, metal)
        add("wave", ring("a.wg.race", ov(0.645, 0.020), ov(0.615, 0.020), 0.13, c=0.006), CHROME, metal)
        if fine:
            for loc, r in around(26, 0.556):
                k = 1 + 0.036 * math.cos(2 * r[2])
                add("wave", _m.setdefault("a.ball", ball("a.ball", 0.046)), WHITE, metal, (loc[0] * k, loc[1] * k, 0))
        # housing
        fins = lambda a: 1.0 + 0.045 * clamp((0.5 - abs((a / TAU * 48) % 1 - 0.5)) * 8 - 1.2, 0, 1)  # noqa: E731
        add("housing", ring("a.hs", fins, 0.95, 0.96, n=576, c=0.012, smooth=25), GREEN, enamel_)
        for z in (-0.52, 0.52):
            add("housing", ring("a.hs.lip", 1.075, 0.93, 0.10), GREEN, enamel_, (0, 0, z))
        # rotor: magnets on a hollow shaft
        add("rotor", ring("a.shaft", 0.22, 0.15, 1.75), CHROME, metal, (0, 0, 0.12))
        add("rotor", ring("a.rt.core", 0.50, 0.22, 0.46), DARK, metal)
        for i, (loc, r) in enumerate(around(20, 0.525)):
            add("rotor", _box("a.mag", 0.05, 0.135, 0.44, 0.010, base=False), NICKEL if i % 2 else srgb("#6E5A52"), metal, loc, r)
        # stator: laminated teeth, each wound with copper
        add("stator", ring("a.st.back", 0.93, 0.84, 0.46), srgb("#4A5054"), metal)
        for loc, r in around(24, 0.72):
            add("stator", _box("a.st.tooth", 0.26, 0.055, 0.44, 0.006, base=False), srgb("#5A6165"), metal, loc, r)
            add("stator", _box("a.st.coil", 0.19, 0.135, 0.60, 0.05, base=False), COPPER, metal, (loc[0] * 1.02, loc[1] * 1.02, 0), r)
        # encoder: a disc of marks and the eye that counts them
        add("encoder", ring("a.en.disc", 0.66, 0.20, 0.03, c=0.006), srgb("#E8D9A0"), enamel_)
        for loc, r in around(72 if fine else 36, 0.575, 0.017):
            add("encoder", _box("a.en.mark", 0.10, 0.020, 0.006, 0.0, base=False), DARK, black, loc, r)
            add("encoder", _box("a.en.mark", 0.10, 0.020, 0.006, 0.0, base=False), DARK, black, (loc[0], loc[1], -loc[2]), r)
        add("encoder", _box("a.en.head", 0.30, 0.26, 0.10, 0.02, base=False), DARK, black, (0.66, 0, 0.09))
        self.eye = add("encoder", _box("a.en.eye", 0.16, 0.05, 0.03, 0.0, base=False), RED, L.lamp, (0.57, 0, 0.035), lit=0.0)
        # controller board: power stage, processor, network chip, in and out
        add("board", ring("a.pcb", 0.90, 0.20, 0.045, c=0.008), PCB, enamel_)
        for loc, r in around(6, 0.70, -0.055, 0.5):
            add("board", _box("a.fet", 0.17, 0.13, 0.06, 0.010, base=False), DARK, black, loc, r)
        for loc, r in around(9, 0.44, -0.095, 0.25):
            add("board", _cyl("a.cap", 0.052, 0.15, 0.012, v=20, base=False), CHROME, metal, loc)
        for (x, y), sz, col, mat in (((0.0, 0.56), 0.26, DARK, black), ((-0.50, 0.30), 0.20, DARK, black)):
            add("board", _box("a.chip", 1, 1, 0.055, 0.04, base=False), col, mat, (x, y, -0.05), scale=(sz, sz, 1))
        self.chip = add("board", _box("a.net", 0.27, 0.27, 0.06, 0.012, base=False), DARK, black, (0.36, -0.42, -0.055))
        self.netlamp = add("board", _box("a.net.lamp", 0.10, 0.03, 0.012, 0.0, base=False), RED, L.lamp, (0.36, -0.42, -0.092), lit=0.0)
        if fine:
            for loc, r in around(40, 0.83, -0.024):
                add("board", _box("a.pad", 0.045, 0.022, 0.006, 0.0, base=False), GOLD, metal, loc, r)
            for loc, r in around(26, 0.32, -0.032, 0.3):
                add("board", _box("a.smd", 0.035, 0.05, 0.02, 0.003, base=False), srgb("#B9A58A"), enamel_, loc, r)
        self.ports = []
        for x in (-0.24, 0.10):
            add("board", _box("a.port", 0.24, 0.20, 0.17, 0.02, base=False), WHITE, L.resin, (x, -0.66, -0.10))
            self.ports.append(add("board", _box("a.port.lamp", 0.05, 0.05, 0.01, 0.0, base=False), YELLOW, L.lamp, (x + 0.07, -0.66, -0.188), lit=0.0))
        # end cap with the cable's two sockets
        add("cap", ring("a.cap.shell", 1.02, 0.17, 0.12, c=0.03), GREEN, enamel_)
        add("cap", ring("a.cap.rim", 1.02, 0.95, 0.26, c=0.02), GREEN, enamel_, (0, 0, 0.12))
        for x in (-0.24, 0.10):
            add("cap", _cyl("a.sock", 0.12, 0.16, 0.02, v=32, base=False), CHROME, metal, (x, -0.62, -0.10))
            add("cap", _cyl("a.sock.in", 0.085, 0.02, 0.0, v=24, base=False), DARK, black, (x, -0.62, -0.175))
        for loc, r in around(6, 0.86, -0.065, 0.5):
            add("cap", bolt, DARK, black, loc, r)

    def open(self, f, k, spin=0.0):
        """k 0 closed .. 1 fully apart (or a function of the part's name)."""
        for n, (a, b) in PLAN.items():
            self.B.key(self.p[n], "location", (0, 0, lerp(a, b, k(n) if callable(k) else k)), f)
        for n, rate in (("rotor", 1.0), ("encoder", 0.0), ("wave", 1.0), ("flex", -0.02), ("bearing", 0.0), ("torque", 0.02), ("flange", 0.02)):
            self.B.key(self.p[n], "rotation_euler", (0, 0, spin * rate), f)
