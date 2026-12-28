"""Build the whole film as one Blender scene and save it as a .blend.

    python3 film/build.py out.blend        (needs `pip install bpy`)
    blender -b -P film/build.py -- out.blend

Each set_*() builds one set and returns a function of local time (seconds
since that segment's voice starts) that poses the set and returns the camera
as (eye, target, lens). The poses are then baked to ordinary keyframes.
Cue times inside the sets follow the pauses in the recorded narration.
"""
import math, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.modules.setdefault("build", sys.modules[__name__])
import bpy
from mathutils import Vector
import timeline as TL
from kit import *
import look
from look import Light, GOLDEN, DUSK

FPS = TL.FPS
B = Bake()
random.seed(2003)


# ------------------------------------------------------------------ setup
def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    _, sun = look.world(s)
    look.renderer(s)
    look.bloom(s)
    s.render.fps, s.frame_start, s.frame_end = FPS, 1, TL.FRAMES
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.rotation_mode = "QUATERNION"
    cam.data.clip_end = 3000
    cam.data.dof.use_dof = True
    s.collection.objects.link(cam)
    s.camera = cam
    load_fonts(semi=os.path.join(HERE, "fonts/BarlowCondensed-SemiBold.ttf"),
               med=os.path.join(HERE, "fonts/BarlowCondensed-Medium.ttf"))
    return s, cam, sun


DAY_FLOOR = srgb("#B9B6AE")
DUSK_FLOOR = srgb("#4A5652")


def _stage(L, name, k, seg, light, centre, r, col, dusk, **floor):
    o = (0, k * 1000, 0)
    return Stage(name, o, [TL.frames(s) for s in seg], L, light,
                 look.floor("floor." + name, col, *r, (centre[0], o[1] + centre[1]), **floor), dusk)


def day_stage(L, name, k, seg, mat=None, centre=(0, 0), r=(45, 170), light=GOLDEN, **floor):
    return _stage(L, name, k, seg, light, centre, r, DAY_FLOOR, False, **floor)


def night_stage(L, name, k, seg, centre=(0, 0), r=(14, 60), light=DUSK, **floor):
    return _stage(L, name, k, seg, light, centre, r, DUSK_FLOOR, True, **floor)


def cam(ex, ey, ez, tx, ty, tz, lens=50, blur=1.0):
    """Eye, target (also the focus), lens in mm, and depth-of-field amount."""
    return Vector((ex, ey, ez)), Vector((tx, ty, tz)), lens, blur


def cam_mix(a, b, k):
    return a[0].lerp(b[0], k), a[1].lerp(b[1], k), lerp(a[2], b[2], k), lerp(a[3], b[3], k)


def bump(t, a, b, c, d):
    return ease(t, a, b) * (1 - ease(t, c, d))


def through(points):
    """Smooth, never-reversing curve through (t, value) points."""
    T_, V_ = zip(*points)
    m = [(b - a) / (d - c) for a, b, c, d in zip(V_, V_[1:], T_, T_[1:])]
    k = [m[0]] + [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(m, m[1:])] + [m[-1]]

    def f(t):
        t = clamp(t, T_[0], T_[-1])
        i = max(0, min(len(m) - 1, sum(t >= x for x in T_) - 1))
        w = T_[i + 1] - T_[i]
        u = (t - T_[i]) / w
        return ((1 + 2 * u) * (1 - u) ** 2 * V_[i] + u * (1 - u) ** 2 * w * k[i]
                + u * u * (3 - 2 * u) * V_[i + 1] + u * u * (u - 1) * w * k[i + 1])
    return f


def grow(ob, k, f, axis=2, base=(1, 1, 1)):
    """Grow an object out of the floor along one local axis (or 'all'): k 0..1.
    Scaling rather than sinking, so its shadow grows with it."""
    if k < 2e-3:  # not there yet: shrink away entirely, or its footprint shows on the floor
        k, axis = 1e-3, "all"
    B.key(ob, "scale", tuple(b * (k if axis == "all" or i == axis else 1) for i, b in enumerate(base)), f)


# ------------------------------------------------ 1 + 9: a thousand pistons
WORD = {
    "E": ["###", "#..", "#..", "###", "#..", "#..", "###"], "T": ["###", ".#.", ".#.", ".#.", ".#.", ".#.", ".#."],
    "H": ["#.#", "#.#", "#.#", "###", "#.#", "#.#", "#.#"], "R": ["##.", "#.#", "#.#", "##.", "#.#", "#.#", "#.#"],
    "C": ["###", "#..", "#..", "#..", "#..", "#..", "###"], "A": [".#.", "#.#", "#.#", "###", "#.#", "#.#", "#.#"],
}


def set_field(L):
    st = day_stage(L, "field", 0, ["field", "outro"])
    NX, NY = 40, 25  # exactly a thousand
    pin = box("pin", 0.93, 0.93, 3.0, 0.055)
    pin.transform(Matrix.Translation((0, 0, -3.0)))  # origin on the top face
    letters = set()
    for n, ch in enumerate("ETHERCAT"):
        for r, row in enumerate(WORD[ch]):
            letters |= {(5 + n * 4 + c, 15 - r) for c, p in enumerate(row) if p == "#"}
    pins = []
    for i in range(NX):
        for j in range(NY):
            tone = mix(GREEN, STEEL, random.choice((0.0, 0.0, 0.06, 0.12, 0.2)))
            ob = st.put(pin, (i - 19.5, j - 12, 1.2), tone, shadow=False)
            pins.append((ob, i, j, tone, random.uniform(0.35, 0.95), random.random() * 6.283, (i, j) in letters))
    bed = box("bed", 41.2, 26.2, 0.5, 0.12)
    st.put(bed, (0, 0, 0), DEEP)
    block = box("block", 40, 25, 1.3)
    bpy.context.view_layer.update()
    b = st.put(block, (0, 0, 0), DEEP)
    b.hide_render = b.hide_viewport = True
    b["always_hidden"] = True

    def opening(t, f):
        for ob, i, j, tone, w, ph, _ in pins:
            own = 1.35 + 0.85 * math.sin(w * 6.283 * t + ph)
            hear = 3.35 + (i + 0.35 * j) / 48 * 1.75  # the message sweeping across
            z = lerp(own, 1.0, ease(t, hear - 0.05, hear + 0.45))
            flash = 0
            for hit in (5.75, 7.05):
                flash = max(flash, 0.9 * (out(t, hit, hit + 0.12) - ease(t, hit + 0.2, hit + 0.95)))
                z += 1.35 * (out(t, hit, hit + 0.16) - ease(t, hit + 0.42, hit + 1.0))
            glow = clamp(1 - abs(t - hear) / 0.22) if t < 5.6 else 0
            glow = max(glow, flash, 0)
            B.key(ob, "location", (ob.location.x, ob.location.y, z), f)
            B.key(ob, "color", (*mix(tone, RED, glow), 1 - 0.55 * glow), f)
        k = ease(t, -1.5, 5.6)
        return cam_mix(cam(-9, -15, 8.5, -3, -1.5, 0.6, 46), cam(-3, -34, 19, 0, -1.0, 0, 44), k)

    def ending(t, f):
        for ob, i, j, tone, w, ph, on in pins:
            d = math.hypot(i - 19.5, j - 12)
            wave = 1.35 + 0.6 * math.sin(2.6 * t - 0.42 * i) * math.cos(0.18 * j)
            # one message, one line: it draws itself across, then becomes the word
            row = clamp(((t - 0.05) / 1.5 - i / 40) * 12) * (1 - ease(t, 2.0, 2.5)) if j == 12 else 0
            settle = ease(t, 1.75, 2.45)
            up = spring(t, 2.25 + 0.004 * d, 0.6) if on else 0
            z = lerp(wave, 0.75, settle) + (2.55 - 0.75) * up + 0.75 * row
            c = mix(tone, RED, max(row, clamp(up)))
            B.key(ob, "location", (ob.location.x, ob.location.y, z), f)
            B.key(ob, "color", (*c, 1), f)
        a, b = cam(-17, -24, 13, -2, -1, 0.5, 46), cam(0, -31, 36, 0, -0.2, 0.6, 47)
        c = cam(0, -29.5, 34.5, 0, -0.2, 0.6, 47)
        return cam_mix(cam_mix(a, b, ease(t, -0.8, 2.7)), c, clamp((t - 2.7) / 5))

    return st, {"field": opening, "outro": ending}


# ------------------------------------------------------ 2: one at a time
def set_polling(L):
    st = day_stage(L, "polling", 1, ["polling"], centre=(4, 0))
    ctrl = box("controller", 3.0, 3.0, 3.4, 0.12)
    dev = box("device", 1.5, 1.5, 1.9, 0.09)
    lamp = cyl("lamp", 0.34, 0.16, 0.05)
    lane = box("lane", 24, 0.5, 0.08, 0.02)
    stub = box("stub", 0.5, 2.2, 0.08, 0.02)
    msg = box("parcel", 0.72, 0.72, 0.62, 0.08)
    X = [0.6 + 2.35 * i for i in range(8)]
    YB, LANE = 1.9, -1.0
    st.put(ctrl, (-5.2, 0.2, 0), INK)
    st.put(box("panel", 1.9, 0.08, 1.1, 0.02), (-5.2, -1.32, 1.75), GREY, 0.0, shadow=False)
    st.put(box("panel.bar", 1.4, 0.05, 0.2, 0.02), (-5.2, -1.38, 2.2), RED, 0.0, shadow=False)
    st.put(lane, (7.0, LANE, 0), STEEL, shadow=False)
    st.text("CONTROLLER", (-6.65, -2.35, 0.012), 0.66)
    lamps = []
    for i, x in enumerate(X):
        st.put(stub, (x, LANE + 1.1, 0.0), STEEL, shadow=False)
        st.put(dev, (x, YB, 0), GREEN)
        lamps.append(st.put(lamp, (x, YB, 1.88), DEEP, shadow=False))
        st.text(str(i + 1), (x, YB - 0.78, 0.72), 0.85, STEEL, (math.pi / 2, 0, 0), "CENTER")
    p = st.put(msg, (-3.4, LANE, 0.1), RED)
    # the running bill for all that waiting
    st.text("TIME", (-6.65, -4.55, 0.012), 0.66)
    bar = box("bar", 1, 0.62, 0.16, 0.0)
    bar.transform(Matrix.Translation((0.5, 0, 0)))
    tick = st.put(bar, (-4.9, -4.33, 0), RED)
    home, v, t0 = -3.4, 11.5, 0.9
    legs, t = [], t0
    for x in X:
        d = (x - home) + 1.35
        legs.append((t, d, x))
        t += 2 * d / v + 0.34

    def pose(t, f):
        pos, col = (home, LANE, 0.1), RED
        for (s, d, x) in legs:
            u = t - s
            if u < 0:
                break
            go, hold = d / v, 0.22
            if u < go:
                q, col = u * v, RED
            elif u < go + hold:
                q, col = d, mix(RED, YELLOW, clamp((u - go) / hold))
            else:
                q, col = max(0, d - (u - go - hold) * v), YELLOW
            if q == 0:
                col = mix(YELLOW, RED, clamp((u - 2 * go - hold) / 0.1))
            run = x - home
            pos = (home + min(q, run), LANE + max(0, q - run), 0.1)
        B.key(p, "location", pos, f)
        B.key(p, "color", (*col, 1), f)
        for (s, d, x), lm in zip(legs, lamps):
            u = t - s - d / v
            on = out(u, 0, 0.12)
            c = mix(DEEP, YELLOW, on) if u > 0 else DEEP
            B.key(lm, "color", (*c, 1 - on), f)
        B.key(tick, "scale", (max(0.02, (t - t0) * 2.02), 1, 1), f)
        k = ease(t, 0.2, 9.2)
        return cam_mix(cam(-5.6, -17.5, 5.2, -2.4, -0.8, 1.35, 50), cam(6.4, -31.5, 13.6, 4.7, -1.1, 1.0, 43), k)

    return st, {"polling": pose}


# ------------------------------------------- 3: the train that never stops
def rail(st, x0, x1, body=DEEP, tie=True):
    n = x1 - x0
    st.put(box(f"bed{n}", n, 1.9, 0.16, 0.03), ((x0 + x1) / 2, 0, 0), body)
    r = box(f"rail{n}", n, 0.14, 0.14, 0.02)
    for y in (-0.5, 0.5):
        st.put(r, ((x0 + x1) / 2, y, 0.16), STEEL, shadow=False)


CAR_Z = 0.30


def set_train(L):
    st = day_stage(L, "train", 2, ["train"], centre=(18, 0), r=(70, 200))
    rail(st, -40, 110)
    N, PITCH, V, BAY = 6, 8.0, 6.0, 1.5
    car = box("car", 1.42, 1.36, 0.36, 0.06)
    lip = box("car.lip", 0.09, 1.2, 0.2, 0.03)
    nose = box("nose", 2.0, 1.36, 1.0, 0.16)
    cargo = box("cargo", 0.92, 0.92, 0.92, 0.09)
    column = box("column", 3.0, 1.2, 3.9, 0.10)
    arm = box("arm", 0.62, 2.1, 0.34, 0.05)
    pad = cyl("pad", 0.30, 0.16, 0.03)
    wheel = cyl("wheel", 0.86, 0.30, 0.05)
    spoke = box("spoke", 0.18, 0.66, 0.12, 0.03)
    lamp = box("status", 0.9, 0.08, 0.26, 0.03)
    LIFT, DROP, HOLD = -0.78, 0.78, 2.98 - 0.16 - 0.92
    floor_z = CAR_Z + 0.36

    st.put(box("controller2", 4.4, 3.4, 3.6, 0.14), (-26.6, 1.9, 0), INK)
    st.put(box("hood", 4.4, 2.2, 0.5, 0.1), (-26.6, -0.4, 2.2), INK)
    st.put(box("hood.bar", 3.2, 0.06, 0.16, 0.02), (-26.6, -1.52, 2.37), RED, 0.0, shadow=False)
    st.text("CONTROLLER", (-28.7, -2.75, 0.012), 0.8)

    engine = st.put(nose, (0, 0, CAR_Z), RED)
    cars = []
    for i in range(N):
        c = st.put(car, (0, 0, CAR_Z), RED)
        cars.append(c)
    out_, in_, wheels, lamps = [], [], [], []
    for k in range(N):
        gx = k * PITCH
        st.put(column, (gx, 1.95, 0), GREEN)
        for dx, c in ((LIFT, STEEL), (DROP, YELLOW)):
            st.put(arm, (gx + dx, 0.55, 2.98), DEEP)
            st.put(pad, (gx + dx, 0, 2.84), c, shadow=False)
        w = st.put(wheel, (gx, 1.95, 3.9), STEEL)
        st.put(spoke, (0, 0.4, 0.26), RED, parent=w, shadow=False)
        wheels.append(w)
        lamps.append(st.put(lamp, (gx, 1.31, 2.35), DEEP, shadow=False))
        st.text(str(k + 1), (gx, 1.33, 1.0), 1.25, STEEL, (math.pi / 2, 0, 0), "CENTER")
        out_.append(st.put(cargo, (0, 0, floor_z), STEEL))
        in_.append(st.put(cargo, (gx + DROP, 0, HOLD), YELLOW))
    GO, X0 = 2.25, -22.6

    def front(t):
        u = t - GO
        if u <= 0:
            return X0
        return X0 + (V * u * u / 1.2 if u < 0.6 else V * (u - 0.3))

    def when(x):  # time at which the nose is at x
        return GO + 0.3 + (x - X0) / V

    def bay(t, i):
        return front(t) - 2.0 - BAY * (i + 0.5) - 0.06

    W = 0.32

    def pose(t, f):
        B.key(engine, "location", (front(t) - 1.0, 0, CAR_Z), f)
        for i, c in enumerate(cars):
            B.key(c, "location", (bay(t, i), 0, CAR_Z), f)
        for k in range(N):
            gx = k * PITCH
            off = 2.0 + BAY * (k + 0.5) + 0.06
            # lift: brake over W seconds while rising
            s = when(gx + LIFT - V * W / 2 + off)
            u = t - s
            if u <= 0:
                pos = (bay(t, k), 0, floor_z)
            else:
                b = clamp(u / W)
                pos = (gx + LIFT - V * W / 2 + V * W * (b - b * b / 2), 0, lerp(floor_z, HOLD, out(b, 0, 1)))
            B.key(out_[k], "location", pos, f)
            # drop: the exact mirror image
            e = when(gx + DROP + V * W / 2 + off)
            u = e - t
            if u <= 0:
                pos = (bay(t, k), 0, floor_z)
            else:
                b = clamp(u / W)
                pos = (gx + DROP + V * W / 2 - V * W * (b - b * b / 2), 0, lerp(floor_z, HOLD, out(b, 0, 1)))
            B.key(in_[k], "location", pos, f)
            got = t - (s + W)
            B.key(lamps[k], "color", (*mix(DEEP, RED, out(got, 0, 0.15)), 1 - out(got, 0, 0.15)), f)
            B.key(wheels[k], "rotation_euler", (0, 0, -3.6 * max(0, got) + 1.1 * (1 - math.exp(-3 * max(0, got)))), f)
        x = front(t) - 5.0
        wide = cam(-24.2 + 0.35 * t, -17.0, 7.2, -24.2 + 0.35 * t, 0, 1.2, 48)
        side = cam(x + 2.6, -18.0, 7.2, x + 2.6, 0.2, 1.7, 46)
        stop = 33.6
        xs = x if x < stop - 6 else stop - 6 * math.exp(-(x - stop + 6) / 6)
        close = cam(xs + 3.6, -13.2, 5.6, xs + 3.6, 0.4, 1.9, 44)
        return cam_mix(cam_mix(wide, side, ease(t, 2.3, 5.0)), close, ease(t, 8.0, 10.6))

    return st, {"train": pose}


# --------------------------------------------------------------- 4: history
def set_history(L):
    st = day_stage(L, "history", 3, ["history"], centre=(34, 0), r=(80, 220))
    rail(st, -40, 130)
    X = {"1989": 0.0, "2003": 27.0, "33": 45.0, "2007": 61.0}
    up = (math.pi / 2, 0, 0)
    years = {y: st.text(y, (X[y], 2.7, 0), 6.4, INK, up, "LEFT", extrude=0.42, lit=1.0, shadow=True, bevel=0.04)
             for y in ("1989", "2003", "2007")}
    # a small run of the same message, always moving on
    car = box("h.car", 1.42, 1.36, 0.7, 0.10)
    cars = [st.put(car, (0, 0, CAR_Z), RED) for _ in range(3)]

    # 1989: modules on a ring of fibre
    cx, cy, R = X["1989"] + 14.6, 4.2, 2.7
    st.put(torus("fibre", R, 0.09), (cx, cy, 0.95), GLOW, 0.0)
    mod = box("module", 1.0, 1.0, 1.5, 0.08)
    for i in range(6):
        a = i * math.pi / 3 + 0.26
        st.put(mod, (cx + R * math.cos(a), cy + R * math.sin(a), 0), GREEN, rot=(0, 0, a))
    light = [st.put(ball("photon", 0.26), (cx, cy, 0.95), RED, 0.0) for _ in range(2)]
    st.text("LIGHTBUS", (X["1989"] + 1.0, -2.75, 0.012), 1.25)
    st.text("optical fibre, 2.5 Mbit/s", (X["1989"] + 6.4, -2.75, 0.012), 1.0, DEEP, font="med")

    # 2003: an ordinary network plug finds its socket
    px, py = X["2003"] + 14.8, 4.9
    st.put(box("socket", 2.6, 3.4, 3.0, 0.12), (px + 1.6, py, 0), GREEN)
    st.put(box("mouth", 0.1, 1.7, 1.5, 0.02), (px + 0.28, py, 0.75), INK, 0.0, shadow=False)
    link = st.put(box("link", 0.9, 0.3, 0.12, 0.03), (px + 1.6, py - 1.2, 2.98), DEEP, shadow=False)
    plug = st.put(None, (px - 5, py, 0.9))
    st.put(box("plug", 2.0, 1.4, 1.15, 0.07), (0, 0, 0), STEEL, parent=plug)
    st.put(box("latch", 1.3, 0.5, 0.12, 0.03), (-0.15, 0, 1.2), STEEL, rot=(0, 0.12, 0), parent=plug)
    for i in range(8):
        st.put(box("contact", 0.75, 0.09, 0.05, 0.0), (0.62, -0.49 + 0.14 * i, 1.14), YELLOW, 0.0, parent=plug, shadow=False)
    cord = cyl("cord", 0.36, 12, 0.02)
    cord.transform(Matrix.Rotation(-math.pi / 2, 4, "Y"))
    st.put(cord, (-0.9, 0, 0.55), RED, parent=plug)
    st.text("ETHERCAT", (X["2003"] + 1.0, -2.75, 0.012), 1.25)
    st.text("shown in Hannover, April", (X["2003"] + 6.4, -2.75, 0.012), 1.0, DEEP, font="med")

    # November 2003: thirty-three founders
    pawn = lathe("pawn", [(0, 0), (0.46, 0), (0.46, 0.14), (0.34, 0.24), (0.2, 0.75), (0.2, 0.9), (0.3, 0.98), (0.2, 1.04)]
                 + [(0.34 * math.sin(a), 1.32 - 0.34 * math.cos(a)) for a in [0.62 + i * 0.252 for i in range(11)]])
    pawns = []
    for i in range(33):
        r, c = divmod(i, 11)
        pawns.append((st.put(pawn, (X["33"] + 0.7 + c * 1.12, 2.4 + r * 1.35, 0), RED if i == 16 else (STEEL if (r + c) % 2 else GREEN)),
                      15.35 + 0.035 * c + 0.09 * r))
    st.text("33 FOUNDING MEMBERS", (X["33"] + 1.0, -2.75, 0.012), 1.25)
    st.text("November", (X["33"] + 10.6, -2.75, 0.012), 1.0, DEEP, font="med")

    # 2007: the standard
    slab = st.put(box("slab", 7.4, 0.7, 4.3, 0.10), (X["2007"] + 15.2, 2.7, 0), GREEN)
    st.text("IEC", (0, -0.37, 2.35), 1.7, STEEL, up, "CENTER", parent=slab)
    st.text("61158", (0, -0.37, 0.7), 1.9, STEEL, up, "CENTER", parent=slab)
    st.text("INTERNATIONAL STANDARD", (X["2007"] + 1.0, -2.75, 0.012), 1.25)

    TOP = {"1989": 2.0, "2003": 7.9, "2007": 17.6}

    def stop(x, w):  # frame a section starting at x, w wide
        d = w * 1.42
        return cam(x + w * 0.5, -d * 0.93, d * 0.34, x + w * 0.5 - 0.35, 0.9, 1.75, 44)

    A, C, D, E = stop(X["1989"], 17.5), stop(X["2003"], 18.6), stop(X["33"], 14.0), stop(X["2007"], 19.8)
    lead = stop(-15, 17.5)

    def pose(t, f):
        for y, ob in years.items():
            grow(ob, spring(t, TOP[y], 0.75), f, 1)
        grow(slab, spring(t, 18.55, 0.6), f)
        c = lead
        for nxt, a, b in ((A, -0.3, 2.7), (C, 6.9, 9.1), (D, 13.75, 15.4), (E, 17.2, 18.7)):
            c = cam_mix(c, nxt, ease(t, a, b))
        drift = 0.03 * t
        c = (c[0] + Vector((drift, 0, 0)), c[1] + Vector((drift, 0, 0)), c[2], c[3])
        x = -16 + 5.05 * (t + 0.5)
        for i, k in enumerate(cars):
            B.key(k, "location", (x - 1.5 * i, 0, CAR_Z), f)
        for i, b in enumerate(light):
            a = 2.4 * t + math.pi * i
            B.key(b, "location", (cx + R * math.cos(a), cy + R * math.sin(a), 0.95), f)
        g = ease(t, 10.5, 11.95)
        B.key(plug, "location", (lerp(px - 5.0, px - 0.45, g), py, 0.0 + 0.62), f)
        on = out(t, 12.0, 12.2)
        B.key(link, "color", (*mix(DEEP, RED, on), 1 - on), f)
        for p, at in pawns:
            k = spring(t, at, 0.5)
            grow(p, k, f, "all")
        return c

    return st, {"history": pose}


# ------------------------------------------------------- 5: clocks at night
def set_clocks(L):
    st = night_stage(L, "clocks", 4, ["clocks"], r=(16, 60))
    N, P = 7, 4.2
    X = [(i - 3) * P for i in range(N)]
    TILT = math.radians(58)
    post = box("post", 1.0, 0.7, 1.5, 0.08)
    dial = cyl("dial", 1.42, 0.26, 0.05, v=72)
    face = cyl("face", 1.20, 0.02, 0.0, v=72)
    mark = box("mark", 0.07, 0.22, 0.03, 0.0)
    hand = box("hand", 0.13, 1.0, 0.07, 0.02)
    hand.transform(Matrix.Translation((0, 0.38, 0)))
    ring = torus("ring", 1.42, 0.05)
    hub = cyl("hub", 0.15, 0.14, 0.02)
    cable = box("cable", 60, 0.16, 0.12, 0.02)
    st.put(cable, (0, -1.3, 0), srgb("#5B2A1D"), 0.0, shadow=False)
    pulse = st.put(ball("pulse", 0.24), (0, -1.3, 0.16), GLOW, 0.0, shadow=False)
    tail = st.put(box("tail", 1, 0.2, 0.15, 0.0), (0, -1.3, 0), RED, 0.0, shadow=False)
    hands, rings, hops = [], [], []
    for i, x in enumerate(X):
        st.put(post, (x, 0.35, 0), NIGHT_BODY)
        st.put(box("drop", 0.12, 1.2, 0.08, 0.0), (x, -0.7, 0), srgb("#5B2A1D"), 0.0, shadow=False)
        h = st.put(None, (x, 0, 2.05), rot=(TILT, 0, 0))
        st.put(dial, (0, 0, 0), NIGHT_BODY, parent=h)
        st.put(face, (0, 0, 0.26), srgb("#0F1C1A"), 0.0, parent=h, shadow=False)
        for m in range(12):
            a = m * math.pi / 6
            st.put(mark, (1.02 * math.sin(a), 1.02 * math.cos(a), 0.28), STEEL if m % 3 == 0 else srgb("#6F8A80"), 0.0,
                   (0, 0, -a), parent=h, shadow=False)
        hands.append(st.put(hand, (0, 0, 0.31), YELLOW, 0.0, parent=h, shadow=False))
        st.put(hub, (0, 0, 0.28), YELLOW, 0.0, parent=h, shadow=False)
        rings.append(st.put(ring, (0, 0, 0.13), NIGHT_BODY, 0.0, parent=h, shadow=False))
        if i:
            hops.append(st.text("5 ns", (x - P / 2, -3.0, 0.012), 1.15, YELLOW, align="CENTER"))
    note = st.text("for every metre of cable", (0, -4.75, 0.012), 1.0, srgb("#9DB5AB"), align="CENTER", font="med")
    big = st.text("in step to within 1 µs", (0, -5.0, 0.012), 3.0, STEEL, align="CENTER")
    off = [0.0, 0.31, -0.42, 0.55, -0.2, 0.47, -0.36]  # seconds of error per clock
    TICK, EDGE = 0.5, 17.0  # the pulse enters and leaves beyond the edge of frame

    def ticked(u):  # a hand that steps, with a little recoil
        n = math.floor(u / TICK)
        return (n + spring(u - n * TICK, 0, 0.22, 0.25)) * math.pi / 6

    def sweep(t, a, b, back=False):
        k = clamp((t - a) / (b - a))
        return -EDGE + 2 * EDGE * (k if not back else (2 * k if k < 0.5 else 2 - 2 * k))

    def pose(t, f):
        if t < 2.3:
            x, vis, d = -40, 0, 1
        elif t < 7.7:
            x, vis, d = sweep(t, 2.4, 7.3), 1, 1
        elif t < 10.4:
            x, vis, d = sweep(t, 7.95, 10.2, True), 1, 1 if t < 9.07 else -1
        else:
            x, vis, d = sweep(t, 10.35, 12.35), 1, 1
        if x <= -EDGE or x >= EDGE:
            x, vis = -60, 0
        B.key(pulse, "location", (x, -1.3, 0.16), f)
        B.key(tail, "location", (x - d * 1.1, -1.3, 0), f)
        B.key(tail, "scale", (2.2, 1, 1), f)
        for i, (h, r) in enumerate(zip(hands, rings)):
            fix = 10.35 + 2.0 * (X[i] + EDGE) / (2 * EDGE)
            e = off[i] * (1 - ease(t, fix, fix + 0.5))
            u = t + 20 + e
            B.key(h, "rotation_euler", (0, 0, -ticked(u)), f)
            beat = math.exp(-9 * (u % TICK)) * ease(t, 12.6, 13.0)
            near = clamp(1 - abs(x - X[i]) / 1.1) * vis
            B.key(r, "color", (*mix(NIGHT_BODY, GLOW if near > beat else YELLOW, max(near, beat)), 0), f)
        for i, h in enumerate(hops):
            at = 2.4 + 4.9 * (X[i + 1] - P / 2 + EDGE) / (2 * EDGE)
            k = out(t, at, at + 0.3) * (1 - ease(t, 12.3, 12.7))
            B.key(h, "color", (*mix(DUSK_FLOOR, YELLOW, k), 0), f)
            grow(h, k, f, "all", (1, FLOOR_STRETCH, 1))
        k = ease(t, 5.0, 5.6) * (1 - ease(t, 12.3, 12.7))
        B.key(note, "color", (*mix(DUSK_FLOOR, srgb("#9DB5AB"), k), 0), f)
        grow(note, 1 if k > 0.002 else 0, f, "all", (1, FLOOR_STRETCH, 1))
        k = ease(t, 13.7, 14.3)
        B.key(big, "color", (*mix(DUSK_FLOOR, STEEL, k), 0), f)
        grow(big, 1 if k > 0.002 else 0, f, "all", (1, FLOOR_STRETCH, 1))
        a = cam(-9.6, -11.5, 5.2, -9.6, 0, 1.2, 46)
        b = cam(0, -29.0, 12.8, 0, -0.9, 0.5, 38)
        c = cam(0, -29.6, 13.8, 0, -1.4, 0.3, 38)
        return cam_mix(cam_mix(a, b, ease(t, 1.6, 7.6)), c, ease(t, 7.6, 14.0))

    return st, {"clocks": pose}


# ------------------------------------------------------- 6: the accelerator
def set_ess(L):
    st = night_stage(L, "ess", 5, ["ess"], centre=(6, 0), r=(20, 85))
    N, P = 18, 3.3
    ZB = 2.3
    tank = cyl("tank", 1.25, 1.9, 0.08, v=64)
    tank.transform(Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Translation((0, 0, -0.95)))
    flange = cyl("flange", 1.45, 0.22, 0.05, v=64)
    flange.transform(Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Translation((0, 0, -0.11)))
    leg = box("leg", 1.5, 1.7, 1.25, 0.06)
    drive = box("drive", 0.9, 0.9, 0.55, 0.06)
    rod = cyl("rod", 0.17, 1.7, 0.03)
    cap = cyl("cap", 0.42, 0.26, 0.05)
    halo = torus("halo", 1.47, 0.07)
    halo.transform(Matrix.Rotation(math.pi / 2, 4, "Y"))
    beam = cyl("beam", 0.07, 110, 0.0, v=16)
    beam.transform(Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Translation((0, 0, -55)))
    st.put(beam, (20, 0, ZB), GLOW, 0.0, shadow=False)
    bunch = [st.put(ball("bunch", 0.3), (0, 0, ZB), STEEL, 0.0, shadow=False) for _ in range(3)]
    parts = []
    for i in range(N):
        x = i * P - 8
        st.put(leg, (x, 0, 0), srgb("#2A3F37"))
        st.put(tank, (x, 0, ZB), NIGHT_BODY)
        for dx in (-0.95, 0.95):
            st.put(flange, (x + dx, 0, ZB), srgb("#A9BBB3"))
        st.put(drive, (x, 0, ZB + 1.2), srgb("#2A3F37"))
        r = st.put(rod, (x, 0, ZB + 1.6), srgb("#C9D6D0"))
        c = st.put(cap, (0, 0, 1.6), YELLOW, parent=r)
        hs = [st.put(halo, (x + dx, 0, ZB), NIGHT_BODY, 0.0, shadow=False) for dx in (-0.95, 0.95)]
        parts.append((x, r, hs))
    st.text("EUROPEAN SPALLATION SOURCE", (-6.2, -4.1, 0.012), 1.5, STEEL)
    st.text("Lund, Sweden", (-6.2, -6.0, 0.012), 1.2, srgb("#9DB5AB"), font="med")
    V, GAPX = 13.0, 21.0

    def pose(t, f):
        xs = [-20 + (V * (t + 1.0) - k * GAPX) % (3 * GAPX) for k in range(3)]
        for b, x in zip(bunch, xs):
            B.key(b, "location", (x, 0, ZB), f)
        for x, r, hs in parts:
            d = min((x0 - x) if x0 > x else 99 for x0 in xs)
            hit = math.exp(-d / 3.2) if d < 40 else 0
            ahead = min((x - x0) if x0 <= x else 99 for x0 in xs)
            hit = max(hit, clamp(1 - ahead / 1.2))
            B.key(r, "location", (x, 0, ZB + 1.62 - 1.0 * hit), f)
            for h in hs:
                B.key(h, "color", (*mix(srgb("#A9BBB3"), GLOW, hit), 0), f)
        return cam_mix(cam(-19.5, -11.5, 6.4, -2.6, -0.2, 1.4, 38), cam(-14.5, -16.5, 9.6, 0.6, -1.4, 0.8, 38), ease(t, -0.6, 7.6))

    return st, {"ess": pose}


# --------------------------------------------------------- 7: seven mirrors
def set_gmt(L):
    st = night_stage(L, "gmt", 6, ["gmt"], r=(16, 70), skyline=True)
    RM, D = 1.95, 4.05
    n = 14
    prof = [(0.0, 0.10)] + [(RM * k / n, 0.10 + 0.50 * (k / n) ** 2) for k in range(1, n + 1)]
    prof += [(RM + 0.05, 0.58), (RM + 0.05, 0.02), (RM - 0.04, -0.06), (0, -0.06)]
    mirror = lathe("mirror", prof, 96)
    deck = cyl("deck", 6.7, 0.5, 0.1, v=96)
    drum = cyl("drum", 4.6, 1.3, 0.1, v=96)
    act = cyl("actuator", 0.15, 0.75, 0.02, v=20)
    foot = cyl("act.foot", 0.24, 0.22, 0.03, v=24)
    st.put(drum, (0, 0, 0), srgb("#22342E"))
    st.put(deck, (0, 0, 1.3), NIGHT_BODY)
    spots = [(0.0, 0.0)] + [(D * math.cos(a), D * math.sin(a)) for a in [math.radians(30 + 60 * k) for k in range(6)]]
    ZM, F = 2.75, 11.4
    ray = cyl("ray", 0.035, 1, 0.0, v=12)
    mirrors, rays, acts = [], [], []
    for x, y in spots:
        m = st.put(mirror, (x, y, ZM), srgb("#D9E9E4"))
        mirrors.append((m, random.uniform(0, 6.28), random.uniform(0.7, 1.0)))
        r = st.put(ray, (x, y, ZM), YELLOW, 0.0, shadow=False)
        r.rotation_mode = "QUATERNION"
        rays.append(r)
        for k in range(6):
            a = k * math.pi / 3 + 0.5
            ax, ay = x + 1.45 * math.cos(a), y + 1.45 * math.sin(a)
            st.put(foot, (ax, ay, 1.8), srgb("#22342E"), shadow=False)
            acts.append((st.put(act, (ax, ay, 1.95), YELLOW, shadow=False), len(mirrors) - 1, a))
    star = st.put(ball("image", 0.30), (0, 0, F), STEEL, 0.0, shadow=False)
    dots = [st.put(ball("ghost", 0.12), (0, 0, F), YELLOW, 0.0, shadow=False) for _ in spots]
    sky = ball("star", 1.0)
    for _ in range(170):
        a, h = random.uniform(0.15, 2.99), random.uniform(3, 70)
        s = random.choice((0.10, 0.12, 0.15, 0.24))
        st.put(sky, (150 * math.cos(a), 150 * math.sin(a), h), mix(srgb("#5D7A72"), STEEL, random.random()), 0.0, scale=s, shadow=False)
    st.text("GIANT MAGELLAN TELESCOPE", (0, -8.2, 0.012), 1.5, STEEL, align="CENTER")
    st.text("Atacama, Chile", (0, -9.9, 0.012), 1.2, srgb("#9DB5AB"), align="CENTER", font="med")

    def pose(t, f):
        tilt = {}
        for i, (m, ph, amp) in enumerate(mirrors):
            live = 1 - ease(t, 3.9 + 0.12 * i, 5.4 + 0.12 * i)
            a = amp * live * 0.105
            tx, ty = a * math.sin(2.3 * t + ph), a * math.cos(1.9 * t + ph * 1.7)
            tilt[i] = (tx, ty)
            B.key(m, "rotation_euler", (tx, ty, 0), f)
            x, y = spots[i]
            end = Vector((2.3 * 8 * ty * 0.62, -2.3 * 8 * tx * 0.62, F))
            v = end - Vector((x, y, ZM + 0.12))
            q = Vector((0, 0, 1)).rotation_difference(v)
            B.key(rays[i], "location", (x, y, ZM + 0.12), f)
            B.key(rays[i], "rotation_quaternion", tuple(q), f)
            B.key(rays[i], "scale", (1, 1, v.length), f)
            B.key(dots[i], "location", tuple(end), f)
        for ob, i, a in acts:
            tx, ty = tilt[i]
            dz = 1.45 * (math.sin(a) * tx - math.cos(a) * ty)
            B.key(ob, "location", (ob.location.x, ob.location.y, 1.95 + dz), f)
        k = spring(t, 6.0, 0.6)
        B.key(star, "scale", (max(k, 1e-3) * (1 + 0.07 * math.sin(7 * t)),) * 3, f)
        a = math.radians(lerp(-118, -84, ease(t, -0.8, 8.2)))
        r, h = lerp(32, 34, ease(t, 0, 7)), lerp(9.5, 12.0, ease(t, 0, 7))
        return cam(r * math.cos(a), r * math.sin(a), h, 0, -0.6, lerp(3.7, 3.9, ease(t, 0, 7)), 36, 0.12)  # deep focus: the stars stay points

    return st, {"gmt": pose}


# -------------------------------------------------------- 8: robots in step
def set_robots(L):
    st = day_stage(L, "robots", 7, ["robots"], r=(50, 180))
    base = cyl("r.base", 0.95, 0.5, 0.07)
    turret = cyl("r.turret", 0.72, 0.9, 0.08)
    upper = box("r.upper", 0.62, 0.62, 2.9, 0.12)
    fore = box("r.fore", 0.5, 0.5, 2.3, 0.10)
    joint = cyl("r.joint", 0.46, 0.92, 0.05)
    joint.transform(Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Translation((0, 0, -0.46)))
    wrist = cyl("r.wrist", 0.22, 0.5, 0.04)
    finger = box("r.finger", 0.1, 0.26, 0.5, 0.02)
    part = box("r.part", 0.62, 0.62, 0.62, 0.07)
    X = [(i - 2) * 4.4 for i in range(5)]
    st.put(box("r.cable", 60, 0.24, 0.1, 0.02), (0, 1.9, 0), srgb("#7A2A18"), 1.0, shadow=False)
    msg = [st.put(box("r.msg", 1.5, 0.5, 0.3, 0.06), (0, 1.9, 0), RED) for _ in range(2)]
    st.put(box("r.belt", 60, 1.5, 0.55, 0.05), (0, -2.75, 0), DEEP)
    arms, parts = [], []
    for x in X:
        st.put(base, (x, 0.4, 0), INK)
        T = st.put(turret, (x, 0.4, 0.5), GREEN)
        S = st.put(None, (0, 0, 0.75), parent=T)
        st.put(joint, (0, 0, 0), STEEL, parent=S)
        st.put(upper, (0, 0, 0), GREEN, parent=S)
        E = st.put(None, (0, 0, 2.75), parent=S)
        st.put(joint, (0, 0, 0), STEEL, scale=0.85, parent=E)
        st.put(fore, (0, 0, 0), GREEN, parent=E)
        W = st.put(None, (0, 0, 2.25), parent=E)
        st.put(wrist, (0, 0, 0), STEEL, parent=W)
        fs = [st.put(finger, (dx, 0, 0.42), INK, parent=W) for dx in (-0.4, 0.4)]
        arms.append((T, S, E, W, fs))
        parts.append(st.put(part, (x, -2.75, 0.55), YELLOW))
    num = st.text("100 000 000+", (0, -8.3, 0.012), 3.6, RED, align="CENTER")
    sub = st.text("EtherCAT nodes installed", (0, -10.2, 0.012), 1.35, DEEP, align="CENTER", font="med")
    L1, L2, GRIP = 2.75, 2.25, 0.80

    def reach(r, z):
        """Shoulder and elbow angles that put the grip point at (r, z)."""
        z += GRIP - 1.25  # the wrist hangs straight down above the part
        d = min(math.hypot(r, z), L1 + L2 - 1e-3)
        e = math.pi - math.acos(clamp((L1 * L1 + L2 * L2 - d * d) / (2 * L1 * L2), -1, 1))
        s = math.atan2(r, z) - math.acos(clamp((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d), -1, 1))
        return s, e

    BEAT = 1.7

    def cycle(t):
        """Joint state at time t: pick from the belt, lift, swing, put back."""
        u = (t % (2 * BEAT)) / BEAT
        side = 1 if u >= 1 else 0
        u %= 1
        down = ease(u, 0.10, 0.34) * (1 - ease(u, 0.50, 0.74))
        z = lerp(3.0, 0.86, down)
        r = lerp(2.5, 3.15, down)
        turn = ease(u, 0.70, 1.0)
        ang = lerp(-0.42, 0.42, side if turn == 0 else (1 - side) * turn + side * (1 - turn))
        grip = ease(u, 0.36, 0.44)
        held = grip if side == 0 else 1 - grip
        return r, z, ang, held, side

    def pose(t, f):
        r, z, ang, held, side = cycle(t + 0.6)
        s, e = reach(r, z)
        for (T, S, E, W, fs), p, x in zip(arms, parts, X):
            B.key(T, "rotation_euler", (0, 0, ang), f)
            B.key(S, "rotation_euler", (s, 0, 0), f)
            B.key(E, "rotation_euler", (e, 0, 0), f)
            B.key(W, "rotation_euler", (math.pi - s - e, 0, 0), f)
            for g, sx in zip(fs, (-1, 1)):
                B.key(g, "location", (sx * lerp(0.50, 0.37, held), 0, 0.42), f)
            gx, gy = x + r * math.sin(ang), 0.4 - r * math.cos(ang)
            on_belt = 0.4 - 3.15 * math.cos(0.42)
            if held > 0.5:
                pos = (gx, gy, z - 0.31)
            else:
                pos = (x + (1 if side else -1) * 3.15 * math.sin(0.42), on_belt, 0.55)
            B.key(p, "location", pos, f)
            B.key(p, "rotation_euler", (0, 0, ang if held > 0.5 else (0.42 if side else -0.42)), f)
        for i, m in enumerate(msg):
            B.key(m, "location", ((-24 + 11 * (t + 2) + 26 * i) % 52 - 26, 1.9, 0), f)
        grow(num, spring(t, 3.75, 0.7), f, 1, (1, FLOOR_STRETCH, 1))
        grow(sub, spring(t, 4.5, 0.7), f, 1, (1, FLOOR_STRETCH, 1))
        return cam_mix(cam(-10.5, -13.5, 3.2, -3.4, 0, 2.2, 44), cam(3.0, -30.0, 9.4, 0, -2.0, 1.5, 44), ease(t, 0.8, 4.6))

    return st, {"robots": pose}


# ------------------------------------------------------------------- build
import robot  # noqa: E402  (its sets use the helpers above)

SETS = {set_field: ("field", "outro"), set_polling: ("polling",), set_train: ("train",), set_history: ("history",),
        set_clocks: ("clocks",), set_ess: ("ess",), set_gmt: ("gmt",), set_robots: ("robots",),
        **robot.SETS}


def main(path, only=None):
    """only: build just the sets these segments need, for quick looks."""
    s, camera, sun = setup()
    L = look.looks()
    segs = [i for i in TL.IDS if not only or i in only]
    sets = [fn(L) for fn, uses in SETS.items() if set(uses) & set(segs)]
    shots = {k: (st, fn) for st, fns in sets for k, fn in fns.items()}
    sky = s.world.node_tree
    for seg in segs:
        st, fn = shots[seg]
        a, b = TL.frames(seg)
        s.timeline_markers.new(seg, frame=a)
        for f in range(a, b + 1):
            t = (f - 1) / FPS - TL.START[seg]
            eye, tgt, lens, blur = fn(t, f)
            q = (tgt - eye).to_track_quat("-Z", "Y")
            far = (tgt - eye).length
            shot = ((camera, "location", tuple(eye + st.o)), (camera, "rotation_quaternion", tuple(q)), (camera.data, "lens", lens),
                    (camera.data, "dof.focus_distance", far), (camera.data, "dof.aperture_fstop", lens * 1e-3 / (2 * 0.0035 * far * blur)))
            # hold through the half frame either side of a cut, so motion blur never smears across it
            for when in ([f - 0.49] if f == a else []) + [f] + ([f + 0.49] if f == b else []):
                for ob, prop, v in shot:
                    B.key(ob, prop, v, when)
            if f in (a, b):  # time of day: one light, or a pair to move between
                now = st.light.get(seg) if isinstance(st.light, dict) else st.light
                now = now if isinstance(now, Light) else now[f == b]
                for tree in (sky, st.floor.data.materials[0].node_tree):  # the haze on the floor is the same sky
                    look.aim(tree, now, B, f)
                B.key(sun, "rotation_quaternion", tuple(now.direction().to_track_quat("Z", "Y")), f)
                B.key(sun.data, "energy", now.sun, f)
                B.key(sun.data, "color", now.warm, f)
    for st, _ in sets:
        spans = []  # segments that follow each other on one set are one visit
        for a, b in sorted(st.ranges):
            if spans and spans[-1][1] == a - 1:
                spans[-1][1] = b
            else:
                spans.append([a, b])
        for ob in st.col.objects:
            if ob.get("always_hidden"):
                continue
            for a, b in spans:
                for prop in ("hide_render", "hide_viewport"):
                    if a > 1:
                        B.key(ob, prop, 1, a - 1)
                    B.key(ob, prop, 0, a)
                    if b < TL.FRAMES:
                        B.key(ob, prop, 1, b + 1)
    n = B.write()
    # voice on the sequencer, so the .blend plays with sound
    ed = s.sequence_editor_create()
    for name in ("mix.m4a", "mix.wav"):
        mixdown = os.path.join(HERE, "audio", name)
        if os.path.exists(mixdown):
            ed.strips.new_sound("soundtrack", mixdown, 1, 1).sound.pack()
            break
    # sky and lettering travel inside the file
    for d in [i for i in bpy.data.images if i.source == "FILE"] + [f for f in bpy.data.fonts if f.filepath != "<builtin>"]:
        if not d.packed_file:
            d.pack()
    s.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path), compress=True)
    print(f"built {len(bpy.data.objects)} objects, {n} keyframes, {TL.FRAMES} frames -> {path}")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    main(args[0] if args else "ethercat.blend", args[1].split(",") if len(args) > 1 else None)
