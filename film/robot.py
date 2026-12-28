"""The humanoid chapter: a drawing becomes a machine, comes apart, goes back
together, balances, falls, and walks."""
import math
from build import (B, TL, Light, bump, cam, cam_mix, day_stage, grow, look, through)
from kit import *
from talos import LEGS, LIFT, S, Talos
from actuator import Actuator, PLAN
import blueprint

K = LEGS  # pose space to stage units: this robot's legs are shorter than the generic figure's
NOON = Light(az=172, el=14)
LATE = Light(az=170, el=8.5, sun=11, sky=0.38, tint=(0.96, 0.95, 1.02), warm=srgb("#FF9A48"))
EMBER = Light(az=168, el=4.5, sun=6.5, sky=0.20, tint=(0.80, 0.88, 1.12), warm=srgb("#FF7030"))
WHITE = srgb("#F4F8FF")
UP = (math.pi / 2, 0, 0)
REST = {-1: (0.02, 0.10, -0.42), 1: (0.02, 0.10, -0.42)}


def set_robot(L):
    st = day_stage(L, "robot", 8, ["shape", "joint", "line", "balance", "late"], r=(60, 240),
                   light={"shape": (NOON, NOON), "joint": (NOON, NOON), "line": (NOON, NOON), "balance": (NOON, LATE), "late": (LATE, EMBER)})
    ROOT = 0.66
    tip = st.put(None, (-ROOT, 0, 0))  # the edge it will topple over
    born = {k: blueprint.appear(m, "appearing " + k) for k, m in (("white", L.shell), ("black", L.anodised), ("orange", L.accent))}
    h = Talos(st, B, (ROOT, 0, 0), parent=tip, finish=born)
    h.motors()

    # ---- the drawing: creases of the robot as it stands, traced before anything moves
    from kit import Bake
    keep, h.B = h.B, Bake()
    h.pose(1, arms=REST)
    h.B.write()
    h.B = keep
    bpy.context.view_layer.update()
    solids = [ob for obs in h.parts.values() for ob in obs]
    segs = blueprint.creases(solids, st.root.matrix_world.inverted(), angle=36, shortest=0.008)
    segs = blueprint.seen(segs, solids, st.root.matrix_world.inverted())
    TOP = float(segs[:, :, 2].max())
    pen = blueprint.ink("ink")
    drawing = blueprint.wires(st, segs, 0.0046, order=None, mat=pen)

    def strokes(points, name, radius=0.011):
        import numpy as np
        a = np.array([(p, q) for line in points for p, q in zip(line, line[1:])], "f")
        n = len(a)
        return blueprint.wires(st, a, radius, name, order=lambda mid: (np.arange(n) + 0.5) / n * 0.98, mat=pen)
    X = -3.3
    tall = strokes([[(X, -0.2, z) for z in [TOP * i / 24 for i in range(25)]], [(X - 0.35, -0.2, TOP), (X + 2.0, -0.2, TOP)],
                    [(X - 0.35, -0.2, 0.02), (X + 1.6, -0.2, 0.02)], [(X - 0.12, -0.2, 0.3), (X, -0.2, 0.02), (X + 0.12, -0.2, 0.3)],
                    [(X - 0.12, -0.2, TOP - 0.3), (X, -0.2, TOP), (X + 0.12, -0.2, TOP - 0.3)]], "dimension")
    circle = strokes([[(3.6 + 1.0 * math.cos(a), -0.2, 5.35 + 1.0 * math.sin(a)) for a in [math.tau * i / 40 for i in range(41)]],
                      [(2.62, -0.2, 5.15), (1.55, -0.2, 4.75)]], "bubble")

    # ---- the paper: floor sheet and a wall of it, hinged behind the robot
    sheet = blueprint.paper()
    HINGE = 2.4
    lay = st.put(None, (0, 0, 0.006))
    fsheet = st.put(box("sheet.f", 46, 11, 0.012, 0), (0, HINGE - 5.5, 0), parent=lay, mat=sheet)
    hinge = st.put(None, (0, HINGE, 0), parent=lay)
    st.put(box("sheet.w", 46, 17, 0.012, 0), (0, 8.5, 0), parent=hinge, mat=sheet)

    def note(s, x, z, size, align="LEFT", font="semi"):
        return st.text(s, (x, z, 0.03), size, WHITE, align=align, parent=hinge, lit=0.0, font=font, rot=(1e-6, 0, 0))
    title = [(note("TALOS", -8.6, 6.0, 1.75), 3.2), (note("PAL Robotics, Barcelona", -8.55, 5.15, 0.62, font="med"), 4.6)]
    facts = [(st.text("1.75 m", (X - 0.28, -0.22, TOP * 0.46), 0.80, WHITE, (math.pi / 2, -math.pi / 2, 0), "CENTER", lit=0.0), 7.15),
             (st.text("95 kg", (3.0, -0.22, 0.35), 0.80, WHITE, UP, "LEFT", lit=0.0), 8.6),
             (st.text("32", (3.6, -0.22, 5.08), 0.98, WHITE, UP, "CENTER", lit=0.0), 10.0),
             (st.text("JOINTS", (3.6, -0.22, 4.72), 0.34, WHITE, UP, "CENTER", lit=0.0), 10.1)]

    # ---- one joint, for the close-up
    AT, BIG = Vector((1.6, -6.0, 3.5)), 0.62
    knee = Vector((0.42, 0.0, 2.6 + 0.9))
    act = Actuator(st, B, AT, (0, math.pi / 2, 0), BIG)
    px = lambda n: AT.x + BIG * PLAN[n][1]  # noqa: E731
    names = [(st.text(s, (px(n) + dx, AT.y + dy, AT.z + dz), size, WHITE, (math.pi / 2, 0, turn), "CENTER", lit=0.0), at) for s, n, dx, dy, dz, size, turn, at in
             (("MOTOR", "stator", 0.40, 0, 0.72, 0.30, 0.1, 3.55), ("SENSORS", "encoder", 0.02, 0, 0.66, 0.26, -0.1, 4.25), ("COMPUTER", "board", 0.10, 0, 0.66, 0.24, -0.55, 5.15))]

    # ---- balance: where the weight is, and where it must stay
    holo = look.hologram("late echo")
    old = Talos(st, B, (0, 0, 0), ghost=srgb("#FFB020"), line=False, rings=False)
    for obs in old.parts.values():
        for ob in obs:
            ob.material_slots[0].material = holo
            ob.visible_shadow = False
    plumb = st.put(cyl("plumb", 0.03, 1, 0.0, v=12), (0, 0, 0), YELLOW, 0.0, shadow=False)
    spot = st.put(cyl("spot", 0.15, 0.03, 0.0), (0, 0, 0), YELLOW, 0.0, shadow=False)
    bar = box("edge", 1, 0.045, 0.02, 0.0, base=False)
    EDGE = ((0, -0.72, 1.5, 0), (0, 0.42, 1.5, 0), (-0.75, -0.15, 1.14, math.pi / 2), (0.75, -0.15, 1.14, math.pi / 2))
    edges = [st.put(bar, (x, y, 0.015), WHITE, 0.0, (0, 0, a), (l, 1, 1), shadow=False) for x, y, l, a in EDGE]
    FLAT = (1, FLOOR_STRETCH, 1)
    s2 = st.text("1 000 times a second", (0, -2.9, 0.012), 1.25, INK, align="CENTER")
    s3 = st.text("one late reading", (0, -2.9, 0.012), 1.35, RED, align="CENTER", lit=0.0)

    def hidden(f, *obs):
        for ob in obs:
            B.key(ob, "scale", (1e-3,) * 3, f)

    def plane(f, z):
        for m in born.values():
            B.key(m.node_tree, 'nodes["plane"].outputs[0].default_value', z, f)

    def props(f, drawing_on=False, paper_on=False, joint_on=False, balance_on=False):
        """Put away whatever this moment does not need."""
        B.key(tip, "rotation_euler", (0, 0, 0), f) if not balance_on else None
        if not drawing_on:
            for ob in (drawing, tall, circle):
                B.key(ob, "color", (0, 0, 0, 0), f), hidden(f, ob)
            hidden(f, *[o for o, _ in facts])
            plane(f, 99)
        if not paper_on:
            hidden(f, lay, *[o for o, _ in title])
        if not joint_on:
            hidden(f, act.root, *[o for o, _ in names])
        if not balance_on:
            hidden(f, old.root, plumb, spot, s2, s3, *edges)

    ident = (1, 1, 1)
    none = lambda *a: 0  # noqa: E731
    unlaid = lambda *a: None  # noqa: E731

    # ============================================================== drawing
    def shape(t, f):
        props(f, drawing_on=True, paper_on=True)
        end = TL.DUR["shape"]
        fall = max(0.0, t - (end + 0.95))
        solid = ease(t, end + 0.05, end + 1.35)
        h.pose(f, arms=REST)
        h.spread(f, none)
        plane(f, -0.2 + (TOP + 0.6) * solid)
        B.key(drawing, "scale", ident, f), B.key(tall, "scale", ident, f), B.key(circle, "scale", ident, f)
        B.key(drawing, "color", (lerp(0.0, 1.06, clamp((t + 0.4) / 3.3)), 0, 0, 1 - ease(t, end + 0.5, end + 1.5)), f)
        off = 1 - ease(t, end + 0.2, end + 0.7)
        B.key(tall, "color", (1.05 * ease(t, 6.7, 7.9), 0, 0, off), f)
        B.key(circle, "color", (1.05 * ease(t, 9.6, 10.4), 0, 0, off), f)
        for ob, at in title:
            grow(ob, out(t, at, at + 0.35), f, 0)
        for ob, at in facts:
            grow(ob, out(t, at, at + 0.3) * off, f, "all")
        # the wall of paper falls away and lets the evening in
        u = clamp(fall / 1.0) ** 2.3
        settle = 0.018 * math.exp(-6 * max(0, fall - 1.0)) * abs(math.sin(14 * max(0, fall - 1.0)))
        B.key(hinge, "rotation_euler", (math.pi / 2 * (1 - u) + settle, 0, 0), f)
        B.key(lay, "location", (0, 0, 0.006), f), B.key(lay, "scale", ident, f)
        order = list(h.rings)

        def ping(key):
            i = order.index(key)
            return WHITE, bump(t, 9.55 + 0.07 * i, 9.7 + 0.07 * i, end + 0.2, end + 0.7)
        h.light(f, unlaid if solid < 0.99 else none, ping)
        c = cam(1.6, -9.0, 6.9, 0.0, 0, 6.25, 60)
        for nxt, a, b in ((cam(2.2, -10.0, 4.2, 0.0, 0, 4.3, 50), -0.45, 1.6), (cam(-1.0, -25.5, 3.9, -0.6, 0, 3.75, 50), 1.0, 3.9),
                          (cam(-7.5, -24.5, 4.8, -0.2, 0, 3.65, 50), 4.0, 10.6), (cam(6.0, -22.0, 1.5, 0, 0, 3.9, 42), end - 0.2, end + 2.4)):
            c = cam_mix(c, nxt, ease(t, a, b))
        return c

    # ============================================================= exploded
    ORDER = {"torso_1": 0, "torso_2": 1, "head_1": 2, "head_2": 3, "leg_1": 1, "leg_2": 2, "leg_3": 3, "leg_4": 4, "leg_5": 5, "leg_6": 6,
             "arm_1": 2, "arm_2": 3, "arm_3": 4, "arm_4": 5, "arm_5": 6, "arm_6": 7, "arm_7": 8}

    def rank(n):
        n = n.replace("_link", "").replace("_left", "").replace("_right", "")
        return ORDER.get(n, 9)

    def joint(t, f):
        props(f, paper_on=t < 1.6, joint_on=True)
        if t < 1.6:  # the sheet is whisked from under its feet
            B.key(lay, "location", (0, 90 * clamp((t - 0.55) / 1.0) ** 2, 0.006), f), B.key(lay, "scale", ident, f)
            B.key(hinge, "rotation_euler", (0, 0, 0), f)
            for ob, _ in title:
                B.key(ob, "scale", ident, f)
        rise = ease(t, 0.35, 1.9)
        float_ = 0.06 * math.sin(1.3 * t) * rise
        h.pose(f, arms=REST, lift=LIFT * rise + float_, head=(0, 0, 0.25 * ease(t, 1.5, 4)))
        h.spread(f, lambda n: spring(t, 0.45 + 0.09 * rank(n), 0.85, 0.12))
        h.light(f, none, none)
        # the close-up joint slides out of the knee and opens
        go = ease(t, 1.5, 3.0)
        B.key(act.root, "location", tuple(knee.lerp(AT, go)), f)
        B.key(act.root, "scale", (lerp(1e-3, BIG, go),) * 3, f)
        apart = ease(t, 2.2, 3.7)
        act.open(f, apart, spin=1.6 * max(0, t - 2.2))
        for (ob, at), off in zip(names, (4.75, 5.0, 99)):
            grow(ob, out(t, at, at + 0.3) * (1 - ease(t, off, off + 0.25)), f, "all")
        beat = 0.5 + 0.5 * math.sin(2 * math.pi * 2.2 * (t - 6.0))
        on = ease(t, 6.0, 6.3)
        B.key(act.netlamp, "color", (*mix(srgb("#3A1410"), RED, max(on * beat, bump(t, 5.2, 5.4, 5.6, 5.9))), 0), f)
        for i, ob in enumerate(act.ports):
            B.key(ob, "color", (*mix(srgb("#3A2A08"), YELLOW, on * (beat if i else 1 - beat)), 0), f)
        c = cam(6.0, -22.0, 1.5, 0, 0, 3.9, 42)
        for nxt, a, b in ((cam(17.5, -21.0, 2.8, 0, 0, 5.55, 40), 0.0, 1.6),
                          (cam(px("stator") + 1.6, -11.6, 4.5, px("stator") + 0.35, AT.y, 3.66, 50, 1.5), 1.95, 3.75),
                          (cam(px("encoder") + 1.3, -10.9, 4.35, px("encoder") + 0.05, AT.y, 3.68, 54, 1.6), 3.95, 4.9),
                          (cam(px("board") - 2.35, -9.7, 4.15, px("board") + 0.1, AT.y, 3.62, 52, 1.6), 4.75, 6.1),
                          (cam(px("board") - 1.30, -7.95, 3.62, px("board") + 0.02, AT.y, 3.28, 60, 1.7), 6.0, 9.2)):
            c = cam_mix(c, nxt, ease(t, a, b))
        return c

    # ============================================================= assembly
    def snap(n, t):
        a = 1.45 + 0.13 * rank(n)
        x = clamp((t - a) / 0.42)
        return 1 - x * x * (3 - 2 * x) if x < 1 else -0.02 * math.exp(-9 * (t - a - 0.42)) * math.sin(26 * (t - a - 0.42))

    def reached(limb, s):
        """When the message gets to a place on the line."""
        if limb == "arm":
            return 4.55 + 1.05 * s / 4.1
        return 4.15 + 0.35 * s / 1.9 if s < 1.9 else 5.70 + 1.35 * (s - 1.9) / 3.4

    def line(t, f):
        props(f, joint_on=t < 2.2)
        down = ease(t, 1.5, 2.7)
        thud = 0.10 * bump(t, 2.65, 2.75, 2.75, 3.2)
        h.pose(f, (0, 0, 3.96 - thud), arms=REST, lift=(LIFT + 0.05) * (1 - down),
               head=(0.10 * bump(t, 3.0, 3.4, 7.6, 8.4), 0, lerp(0.25, 0.62, ease(t, 7.6, 9.0))))
        h.spread(f, lambda n: snap(n, t))
        if t < 2.2:
            shut, back = 1 - ease(t, -0.35, 1.0), ease(t, 0.75, 1.9)
            act.open(f, shut, spin=1.6 * (t + TL.START["line"] - TL.START["joint"] - 2.2))
            B.key(act.root, "location", tuple(AT.lerp(knee + Vector((0, 0, -0.9 * back)), back)), f)
            B.key(act.root, "scale", (lerp(BIG, 1e-3, back),) * 3, f)
            hidden(f, names[0][0], names[1][0])
            grow(names[2][0], 1 - ease(t, -0.4, 0.1), f, "all")
        laid = t > 3.6
        run = ((t - 7.2) % 0.62) / 0.62 * 7.5 - 0.6

        def lamps(limb, s):
            if not laid:
                return None
            on = ease(t, reached(limb, s) - 0.04, reached(limb, s) + 0.10)
            return on * (0.45 + 0.55 * (clamp(1 - abs(s - run) / 0.55) if t > 7.2 else bump(t, reached(limb, s), reached(limb, s) + 0.05, 7.0, 7.3)))
        h.light(f, lamps, lambda key: (RED, bump(t, reached(*h.reach(key)), reached(*h.reach(key)) + 0.12, reached(*h.reach(key)) + 0.35, reached(*h.reach(key)) + 1.0)))
        c = cam(px("board") - 1.30, -7.95, 3.62, px("board") + 0.02, AT.y, 3.28, 60, 1.7)
        for nxt, a, b in ((cam(5.5, -19.0, 1.0, 0, 0, 4.4, 35), 0.0, 2.1), (cam(10.5, -13.0, 1.2, 0, 0, 3.75, 36), 1.9, 6.8),
                          (cam(6.6, -4.6, 5.3, -0.1, 0, 5.55, 42, 1.3), 6.4, 10.2)):
            c = cam_mix(c, nxt, ease(t, a, b))
        return c

    # ============================================================== balance
    def beat(seg, t, period=0.62):
        q = ((t + TL.START[seg]) % period) / period * 7.5 - 0.6
        return lambda limb, s: 0.40 + 0.6 * clamp(1 - abs(s - q) / 0.55)

    def stand(who, f, x, y, arm=0.0, dip=0.0, head=0.0):
        """Feet planted, weight at (x, y): the upper body counters."""
        who.pose(f, (x, y, 3.94 - 0.10 * x * x - dip), (0.10 * y, -0.16 * x, 0), (0, 0, head),
                 {-1: (0.02 - 0.3 * y, 0.10 + max(0, arm) + 0.3 * abs(x), -0.42), 1: (0.02 - 0.3 * y, 0.10 + max(0, -arm) + 0.3 * abs(x), -0.42)})

    def sway(t):
        k = ease(t, -0.4, 1.2)
        return k * (0.16 * math.sin(2.1 * t) + 0.07 * math.sin(4.7 * t + 1)), k * 0.10 * math.sin(1.7 * t + 0.6)

    def extras(f, x, y, danger, show_):
        x, y = x * K, y * K
        B.key(plumb, "location", (x, y - 0.12, 0), f)
        B.key(plumb, "scale", (1, 1, 2.6) if show_ > 0.5 else (1e-3,) * 3, f)
        B.key(spot, "location", (x, y - 0.12, 0.02), f)
        B.key(spot, "scale", (max(show_, 1e-3),) * 3, f)
        for ob in (plumb, spot):
            B.key(ob, "color", (*mix(YELLOW, RED, danger), 0), f)
        for e, (_, _, l, _) in zip(edges, EDGE):
            B.key(e, "scale", (l * show_, 1, 1) if show_ > 0.01 else (1e-3,) * 3, f)

    def balance(t, f):
        props(f, balance_on=True)
        hidden(f, old.root, s3), h.spread(f, none)
        B.key(tip, "rotation_euler", (0, 0, 0), f)
        calm, y = sway(t)
        tilt = 0.98 * bump(t, 3.1, 5.3, 5.45, 6.5) - 0.34 * bump(t, 5.9, 6.7, 6.9, 7.9)
        x = calm * (1 - bump(t, 3.0, 3.6, 6.8, 7.8)) + tilt
        stand(h, f, x, y, arm=1.3 * tilt, dip=0.12 * bump(t, 5.4, 5.9, 6.3, 7.2), head=0.62 * (1 - ease(t, -0.3, 1.6)))
        extras(f, x, y, clamp((abs(x) - 0.55) / 0.4), ease(t, 1.8, 2.4))
        read, send = bump(t, 9.3, 9.7, 10.9, 11.3), bump(t, 12.8, 13.1, 99, 100)
        h.light(f, beat("balance", t), lambda key: (YELLOW, read) if read > send else (RED, max(send, 0.9 * bump(t, 5.4, 5.6, 6.2, 6.8))))
        grow(s2, out(t, 7.35, 7.8) * (1 - ease(t, 14.5, 14.95)), f, 1, FLAT)
        c = cam(6.6, -4.6, 5.3, -0.1, 0, 5.55, 42, 1.3)
        for nxt, a, b in ((cam(10.5, -16.8, 1.9, 0.1, 0, 3.5, 42), -0.45, 3.2), (cam(7.0, -20.0, 7.0, 0, -0.3, 2.95, 42), 3.2, 14.6)):
            c = cam_mix(c, nxt, ease(t, a, b))
        return c

    # ================================================================= late
    def wobble(t):
        """Correcting an old pose: every swing is larger than the last."""
        a = 0.10 + 0.13 * max(0, t - 4.0) ** 1.12
        return -a * math.sin(3.1 * (t - 4.0)) if t > 4.0 else -0.10 * math.sin(3.1 * (t - 4.0))

    FALL = 10.25

    def late(t, f):
        props(f, balance_on=True)
        hidden(f, s2), h.spread(f, none)
        join = ease(t, -0.4, 1.4)
        x0, y0 = sway(t + TL.START["late"] - TL.START["balance"])
        x = lerp(x0, clamp(wobble(min(t, FALL)), -0.95, 0.95), join)
        y = lerp(y0, 0.08 * math.sin(1.7 * t), join)
        u = max(0, t - FALL)
        drop = 1 - math.cos(min(u / 1.3, 1) ** 1.7 * math.pi / 2)
        back = 0.05 * math.sin(clamp((u - 1.3) / 0.42) * math.pi)
        B.key(tip, "rotation_euler", (0, -math.radians(81) * (drop - back), 0), f)
        fling = ease(t, FALL - 0.2, FALL + 0.9)
        h.pose(f, (x * (1 - fling), y, 3.94 - 0.1 * x * x), (0, -0.16 * x + 0.12 * fling, 0), (0.2 * fling, 0, -0.5 * fling),
               {-1: (-1.45 * fling, 0.08 + 0.25 * abs(x) * (1 - fling), -0.42), 1: (0.05, 0.10 + 0.4 * abs(x) + 1.2 * fling, -0.42)},
               {-1: (-0.56, 0, 0, 0), 1: (0.56 + 0.35 * fling, 0, 0.45 * fling, 0)})
        g = bump(t, 3.5, 4.0, FALL - 0.1, FALL + 0.3)
        xo = clamp(wobble(min(t, FALL) - 0.42), -0.95, 0.95) - 0.42 * bump(t, 3.5, 4.3, 5.0, 6.5)
        stand(old, f, xo, 0.25)
        B.key(old.root, "scale", (S,) * 3 if g > 0.02 else (1e-3,) * 3, f)
        B.key(old.root, "location", (0, 0.35 * g, 0), f)
        extras(f, x, y, clamp((abs(x) - 0.45) / 0.35), 1 - ease(t, FALL - 0.1, FALL + 0.3))
        flick, dead = 0.5 + 0.5 * math.sin(16 * t), ease(t, FALL + 1.2, FALL + 1.6)
        msg, same = beat("late", t), 1 - ease(t, 2.5, 3.1)
        h.light(f, lambda limb, s: msg(limb, s) * (1 - dead),
                lambda key: (YELLOW, (0.6 + 0.4 * flick) * (1 - dead)) if key == "knee1" and t > 3.3 else (RED, same))
        grow(s3, out(t, 3.4, 3.9), f, 1, FLAT)
        c = cam(7.0, -20.0, 7.0, 0, -0.3, 2.95, 42)
        for nxt, p, q in ((cam(6.6, -14.6, 4.4, 0.3, -0.5, 2.8, 38, 1.2), 2.4, 5.0), (cam(3.0, -18.8, 3.6, -1.0, 0, 2.9, 38), 5.4, 10.2),
                          (cam(1.5, -18.5, 1.5, -2.4, 0, 2.5, 40), 10.0, 11.7)):
            c = cam_mix(c, nxt, ease(t, p, q))
        jolt = Vector((0, 0, 0.12 * math.exp(-6 * (u - 1.3)) * math.sin(55 * u))) if u > 1.3 else Vector((0, 0, 0))
        return c[0] + jolt, c[1] + jolt, c[2], c[3]

    return st, {"shape": shape, "joint": joint, "line": line, "balance": balance, "late": late}


# ------------------------------------------------------------------ one good step
def set_step(L):
    st = day_stage(L, "step", 9, ["step"], centre=(3, 0), r=(60, 200), light=Light(az=118, el=11, sun=16))
    STRIDE, NEAR = 1.95, -1
    h = Talos(st, B, yaw=math.pi / 2)
    ring = st.put(torus("shock", 1.0, 0.045), (STRIDE * K, -0.40, 0.02), RED, 0.0, shadow=False)
    note = st.text("1 ms later", (STRIDE * K + 2.3, -2.3, 0.012), 0.95, RED, align="CENTER")
    phase = through([(-0.6, 0.30), (0.8, 0.66), (2.25, 1.0), (4.8, 1.05), (8.5, 1.30), (11.25, 2.0), (12.6, 2.48), (14.2, 3.0)])

    def pose(t, f):
        p = phase(t)
        n = int(p)
        u = p - n
        feet, xs = {}, {}
        for q in (-1, 1):
            if (n % 2 == 1) == (q == NEAR):  # standing foot
                x, z, pitch = n * STRIDE, 0.0, 0.0
                if u > 0.75:
                    pitch, z = 0.45 * ease(u, 0.75, 1.0), 0.14 * ease(u, 0.75, 1.0)
            else:
                e = ease(u, 0.0, 1.0)
                x = (n - 1 + 2 * lerp(u, e, 0.75)) * STRIDE
                z = 0.62 * math.sin(math.pi * clamp(u)) ** 1.2 + 0.14 * (1 - ease(u, 0, 0.3))
                pitch = 0.45 * (1 - ease(u, 0.0, 0.45)) - 0.26 * bump(u, 0.5, 0.8, 0.93, 1.0)
            feet[q] = (q * 0.52, -x, z, pitch)
            xs[q] = x
        px = (p - 0.5) * STRIDE
        soft = 0.26 * bump(t, 6.2, 7.2, 8.4, 10.6)
        pz = 3.80 + 0.15 * math.sin(math.pi * u) - soft
        side = 0.12 * math.sin(math.pi * (p - 0.5))
        swing = {q: (0.42 * (xs[q] - px) / STRIDE * 1.5, 0.12, -0.55) for q in (-1, 1)}
        h.pose(f, (side, -px, pz), (-0.07 - 0.10 * bump(t, 7.2, 8.2, 8.8, 10.5), 0, 0.10 * (xs[1] - xs[-1]) / STRIDE), (0.05, 0, 0), swing, feet)
        cue = {"ankle-1": 3.3, "knee-1": 6.2, "hip-1": 7.35, "waist": 8.0, "shoulder-1": 8.8, "shoulder1": 8.9, "elbow-1": 9.2, "elbow1": 9.3}
        whole = max(bump(t, 11.2, 11.4, 11.9, 12.2), bump(t, 12.35, 12.5, 99, 100))

        def joints(key):
            own = bump(t, cue[key], cue[key] + 0.25, 10.4, 11.0) if key in cue else 0
            return (YELLOW if key == "ankle-1" and t < 4.9 else RED), max(own, whole)

        # the news travels up the leg to the chest, and the answer comes back
        rise, fall_ = 5.6 - 6.2 * (t - 4.2) / 0.75, 6.2 * (t - 5.15) / 0.9 - 0.4
        run = (t % 0.62) / 0.62 * 7.5 - 0.6

        def lamps(limb, s):
            k = clamp(1 - abs(s - run) / 0.55) if t > 10.8 else 0
            if limb == "leg" and 4.0 < t < 5.05:
                k = clamp(1 - abs(s - rise) / 0.7)
            if 5.1 < t < 6.3:
                k = clamp(1 - abs(s - fall_) / 0.7)
            return max(k, 0.25)

        h.light(f, lamps, joints)
        r = max(0, t - 2.25)
        B.key(ring, "scale", ((0.3 + 2.0 * (1 - math.exp(-2.2 * r))) if 0 < r < 2.2 else 1e-3,) * 2 + (1,), f)
        B.key(ring, "color", (*mix(RED, GREY, clamp(r / 1.6)), 0), f)
        grow(note, out(t, 5.0, 5.4) * (1 - ease(t, 10.6, 11.0)), f, 1, (1, FLOOR_STRETCH, 1))
        x = px * K
        c = cam(x * 0.4 + 4.6, -8.4, 1.5, x * 0.4 + 1.1, 0, 1.15, 42, 1.3)
        for nxt, a, b in ((cam(x + 4.4, -13.2, 2.2, x + 0.5, 0, 2.1, 42), 3.9, 6.4), (cam(x + 1.5, -18.8, 3.6, x + 0.3, 0, 3.15, 42), 7.6, 10.4)):
            c = cam_mix(c, nxt, ease(t, a, b))
        return c

    return st, {"step": pose}


# ----------------------------------------------------------- who is built this way
def set_who(L):
    """TALOS and AgiBot X1 are the makers' own models. There is no public model of
    LOLA, so it stands here as a drawing of a figure and nothing more."""
    from humanoid import Humanoid
    from x1 import X1
    st = day_stage(L, "who", 10, ["who"], centre=(0, 0), r=(60, 200), light=Light(az=160, el=12))
    W, H = 6.0, 0.22
    place = {}
    for i, (name, where, at) in enumerate((("TALOS", "PAL Robotics", 4.65), ("LOLA", "TU Munich", 6.35), ("X1", "AgiBot", 7.75))):
        x = (i - 1) * W
        st.put(cyl("stand", 1.75, H, 0.05), (x, -0.15, 0), DEEP)
        place[name] = (x, at, st.text(name, (x, -3.95, 0.012), 1.7, INK, align="CENTER"),
                       st.text(where, (x, -5.45, 0.012), 1.1, DEEP, align="CENTER", font="med"))
    talos = Talos(st, B, (-W, 0, H))
    x1 = X1(st, B, (W, 0, H))

    before = set(st.col.objects)
    lola = Humanoid(st, B, (0, 0, H), ghost=srgb("#7FB4E8"))
    glass, pen = look.hologram("drawn figure", 0.7), blueprint.ink("pen", srgb("#CFE5FF"), 1.6)
    bpy.context.view_layer.update()
    lines = []
    for ob in [o for o in st.col.objects if o not in before]:
        if ob.type != "MESH":
            continue
        ob.material_slots[0].link = "OBJECT"
        ob.material_slots[0].material = glass
        ob.visible_shadow = False
        segs = blueprint.creases([ob], ob.matrix_world.inverted(), angle=30, shortest=0.0)
        if len(segs):
            w = blueprint.wires(st, segs, 0.011, "lola lines", mat=pen)
            w.parent = ob
            lines.append(w)

    def lit(t, at):
        return ease(t, at, at + 0.35), ((t - at) % 0.62) / 0.62 * 7.5 - 0.6

    def pose(t, f):
        jog = bump(t, 10.7, 11.4, 99, 100)
        w = 2 * math.pi * 1.35 * (t - 10.7)
        up = {q: jog * max(0, math.sin(w) * q) for q in (-1, 1)}
        for name, (x, at, a, b) in place.items():
            grow(a, spring(t, at, 0.5), f, 1, (1, FLOOR_STRETCH, 1))
            grow(b, spring(t, at + 0.25, 0.5), f, 1, (1, FLOOR_STRETCH, 1))
        for h, name in ((talos, "TALOS"), (lola, "LOLA")):
            x, at = place[name][:2]
            wave = bump(t, at, at + 0.45, at + 1.5, at + 2.0) * (1 - jog)
            feet = {q: (q * 0.52, -0.12 * up[q], 0.95 * up[q], 0.35 * up[q]) for q in (-1, 1)}
            arms = {q: (0.05 - 0.75 * jog * math.sin(w) * -q, 0.10, -0.35 - 1.0 * jog) for q in (-1, 1)}
            arms[1] = (arms[1][0] * (1 - wave), lerp(0.10, 2.15, wave) + 0.16 * wave * math.sin(9 * t), lerp(arms[1][2], -0.25, wave))
            h.pose(f, (0.10 * jog * -math.sin(w), 0, 3.96 - 0.10 * jog + 0.10 * jog * abs(math.sin(w))),
                   (0, 0.03 * math.sin(1.1 * t + x), 0), (0, 0, 0.10 * math.sin(0.7 * t + x)), arms, feet)
            on, run = lit(t, at)
            if h is talos:
                h.light(f, lambda limb, s: on * (0.35 + clamp(1 - abs(s - run) / 0.6)), lambda key: bump(t, at + 0.05, at + 0.3, at + 1.3, at + 1.9))
        for w_ in lines:
            B.key(w_, "color", (1.05 * ease(t, 5.6, 7.2), 0, 0, 1), f)
        x, at = place["X1"][:2]
        wave = bump(t, at, at + 0.45, at + 1.5, at + 2.0) * (1 - jog)
        x1.turn("left_shoulder_roll", 2.05 * wave + 0.16 * wave * math.sin(9 * t), f)
        for q, side in ((1, "left"), (-1, "right")):
            k = up[q]
            x1.turn(side + "_hip_pitch", 0.75 * k * X1_TURN[side][0], f)
            x1.turn(side + "_knee_pitch", 1.35 * k * X1_TURN[side][1], f)
            x1.turn(side + "_ankle_pitch", 0.60 * k * X1_TURN[side][2], f)
            x1.turn(side + "_shoulder_pitch", -0.6 * jog * math.sin(w) * X1_TURN[side][3], f)
        B.key(x1.base, "location", (x1.base.location.x, x1.base.location.y, x1.z + 0.012 * jog * abs(math.sin(w))), f)
        return cam_mix(cam(-0.5, -16.5, 2.4, -4.2, 0, 3.6, 40, 1.2), cam(3.8, -24.8, 6.6, 0, -0.6, 2.75, 42), ease(t, 1.0, 6.4))

    return st, {"who": pose}


# which way each of X1's own axes turns for the same movement: hip, knee, ankle, shoulder
X1_TURN = {"left": (1, 1, 1, 1), "right": (1, -1, -1, 1)}
SETS = {set_robot: ("shape", "joint", "line", "balance", "late"), set_step: ("step",), set_who: ("who",)}
