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
import bpy
from mathutils import Vector
import timeline as TL
from kit import *
from humanoid import Humanoid

FPS = TL.FPS
B = Bake()
random.seed(2003)


# ------------------------------------------------------------------ setup
def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    c = s.cycles
    c.device, c.samples, c.use_adaptive_sampling, c.use_denoising = "CPU", 4, False, False
    c.max_bounces = c.diffuse_bounces = c.glossy_bounces = c.transmission_bounces = 0
    c.use_light_tree = False
    c.pixel_filter_type, c.filter_width = "BLACKMAN_HARRIS", 1.6
    s.render.use_persistent_data = True
    s.render.resolution_x, s.render.resolution_y, s.render.fps = 1920, 1080, FPS
    s.frame_start, s.frame_end = 1, TL.FRAMES
    s.view_settings.view_transform = "Standard"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.compression = 15
    w = bpy.data.worlds.new("World")
    s.world = w
    w.cycles.sampling_method = "NONE"
    if not any(n.type == "BACKGROUND" for n in w.node_tree.nodes):
        b, o = w.node_tree.nodes.new("ShaderNodeBackground"), w.node_tree.nodes.new("ShaderNodeOutputWorld")
        w.node_tree.links.new(b.outputs[0], o.inputs[0])
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.rotation_mode = "QUATERNION"
    cam.data.clip_end = 2000
    s.collection.objects.link(cam)
    s.camera = cam
    load_fonts(semi=os.path.join(HERE, "fonts/BarlowCondensed-SemiBold.ttf"),
               med=os.path.join(HERE, "fonts/BarlowCondensed-Medium.ttf"))
    return s, cam


DAY_FAR = srgb("#BCC7C1")
DAY_SHADE = srgb("#A6B2AC")
NIGHT_FLOOR = srgb("#142422")
NIGHT_SHADE = srgb("#0A1413")


class Look:
    pass


def looks():
    L = Look()
    L.day = paint("enamel.day", (0.40, 0.49, 0.50), (1.14, 1.11, 1.04))
    L.pins = paint("enamel.pins", (0.40, 0.49, 0.50), (1.14, 1.11, 1.04), ao=0.30, ao_h=2.5, spec=0.18)
    L.night = paint("enamel.night", (0.13, 0.19, 0.22), (0.86, 0.98, 0.96), spec=0.4, rim=(0.05, 0.12, 0.11), ao=0.6)
    L.day_shadow, L.night_shadow = flat("shadow.day", DAY_SHADE), flat("shadow.night", NIGHT_SHADE)
    return L


def day_stage(L, name, k, seg, mat=None, centre=(0, 0), r=(45, 170)):
    o = (0, k * 1000, 0)
    fl = floor_mat("floor." + name, GREY, DAY_FAR, *r, centre=(centre[0], o[1] + centre[1]))
    return Stage(name, o, [TL.frames(s) for s in seg], mat or L.day, L.day_shadow, fl)


def night_stage(L, name, k, seg, centre=(0, 0), r=(14, 60)):
    o = (0, k * 1000, 0)
    fl = floor_mat("floor." + name, NIGHT_FLOOR, NIGHT, *r, centre=(centre[0], o[1] + centre[1]))
    return Stage(name, o, [TL.frames(s) for s in seg], L.night, L.night_shadow, fl)


def cam(ex, ey, ez, tx, ty, tz, lens=50):
    return Vector((ex, ey, ez)), Vector((tx, ty, tz)), lens


def cam_mix(a, b, k):
    return a[0].lerp(b[0], k), a[1].lerp(b[1], k), lerp(a[2], b[2], k)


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
    st = day_stage(L, "field", 0, ["field", "outro"], mat=L.pins)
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
    st.put(bed, (0, 0, 0), DEEP, mat=L.day)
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
        return cam_mix(cam(-9, -15, 8.5, -3, -1.5, 0.6, 46), cam(-3, -33, 23, 0, -1.0, 0, 46), k)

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
        return cam_mix(cam(-2.6, -18.0, 9.6, -2.6, -1.0, 1.0, 50), cam(5.4, -31.5, 16.6, 5.4, -0.6, 1.0, 45), k)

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
        return cam(x + w * 0.5, -d * 0.93, d * 0.47, x + w * 0.5, 1.0, 1.7, 48)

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
        c = (c[0] + Vector((drift, 0, 0)), c[1] + Vector((drift, 0, 0)), c[2])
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
            B.key(h, "color", (*mix(NIGHT_FLOOR, YELLOW, k), 0), f)
            grow(h, k, f, "all", (1, FLOOR_STRETCH, 1))
        k = ease(t, 5.0, 5.6) * (1 - ease(t, 12.3, 12.7))
        B.key(note, "color", (*mix(NIGHT_FLOOR, srgb("#9DB5AB"), k), 0), f)
        grow(note, 1 if k > 0.002 else 0, f, "all", (1, FLOOR_STRETCH, 1))
        k = ease(t, 13.7, 14.3)
        B.key(big, "color", (*mix(NIGHT_FLOOR, STEEL, k), 0), f)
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
    st = night_stage(L, "gmt", 6, ["gmt"], r=(16, 70))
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
        return cam(r * math.cos(a), r * math.sin(a), h, 0, -0.6, lerp(3.7, 3.9, ease(t, 0, 7)), 36)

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
        return cam_mix(cam(-7.5, -15.5, 5.8, -3.4, 0, 2.0, 44), cam(0, -29.0, 13.5, 0, -2.3, 0.9, 44), ease(t, 0.8, 4.6))

    return st, {"robots": pose}


# ------------------------------------- 9: one body, one line (three segments)
def bump(t, a, b, c, d):
    return ease(t, a, b) * (1 - ease(t, c, d))


def set_body(L):
    st = night_stage(L, "body", 8, ["body", "balance", "late"], r=(16, 70))
    soft = srgb("#9DB5AB")
    tip = st.put(None, (-0.90, 0, 0))  # the edge it will topple over
    h = Humanoid(st, B, (0.90, 0, 0), skin=NIGHT_BODY, dark=srgb("#16241F"), steel=srgb("#A9BBB3"), wire=srgb("#24382F"), parent=tip)
    old = Humanoid(st, B, (0, 0, 0), ghost=srgb("#B98A12"))

    # one joint, taken apart
    J = st.put(None, (5.9, 0, 3.6))
    ax = Matrix.Rotation(math.pi / 2, 4, "Y")

    def turned(me):
        me.transform(ax)
        return me

    motor = st.put(None, (0, 0, 0), parent=J)
    st.put(turned(cyl("j.motor", 1.0, 1.5, 0.08, base=False)), (0, 0, 0), srgb("#A9BBB3"), parent=motor)
    st.put(turned(cyl("j.coil", 1.03, 0.5, 0.03, base=False)), (0, 0, 0), RED, parent=motor)
    st.put(turned(cyl("j.shaft", 0.2, 2.3, 0.03, base=False)), (0, 0, 0), STEEL, parent=motor)
    sensor = st.put(None, (0, 0, 0), parent=J)
    st.put(turned(cyl("j.disc", 0.92, 0.12, 0.02, base=False)), (0, 0, 0), YELLOW, parent=sensor)
    tick = box("j.tick", 0.16, 0.06, 0.2, 0.0, base=False)
    for i in range(24):
        a = i * math.pi / 12
        st.put(tick, (0, 0.72 * math.sin(a), 0.72 * math.cos(a)), INK, 0.0, (-a, 0, 0), parent=sensor, shadow=False)
    board = st.put(None, (0, 0, 0), parent=J)
    st.put(turned(cyl("j.board", 0.92, 0.12, 0.02, base=False)), (0, 0, 0), srgb("#3E8A5C"), parent=board)
    chip = box("j.chip", 0.16, 0.42, 0.42, 0.02, base=False)
    for y, z, c in ((-0.05, 0.1, INK), (-0.5, -0.35, INK), (0.42, -0.35, RED), (-0.5, 0.45, STEEL)):
        st.put(chip, (0.1, y, z), c, scale=1.0 if y == -0.05 else 0.6, parent=board, shadow=False)
        st.put(chip, (-0.1, y, z), c, scale=1.0 if y == -0.05 else 0.6, parent=board, shadow=False)
    up = (math.pi / 2, 0, 0)
    names = [(st.text(n, (5.9 + x, -0.6, 1.35), 0.72, STEEL, up, "CENTER"), at) for n, x, at in
             (("MOTOR", -2.35, 8.8), ("SENSORS", 0.55, 9.6), ("COMPUTER", 3.1, 10.5))]

    st_ = (1, FLOOR_STRETCH, 1)
    signs = [(st.text(n, (x, y, 0.012), size, col, align="CENTER"), at, end) for n, x, y, size, col, at, end in (
        ("30+ JOINTS", 0, -3.1, 1.5, STEEL, 3.2, 7.2), ("ONE LINE", 0, -3.1, 1.5, GLOW, 12.3, 18.4))]
    s2 = st.text("1 000 times a second", (0, -3.3, 0.012), 1.35, YELLOW, align="CENTER")
    s3 = st.text("one late reading", (0, -3.3, 0.012), 1.35, YELLOW, align="CENTER")

    # where the weight is, and where it must stay
    plumb = st.put(cyl("plumb", 0.045, 1, 0.0, v=12), (0, 0, 0), YELLOW, 0.0, shadow=False)
    spot = st.put(cyl("spot", 0.2, 0.03, 0.0), (0, 0, 0), YELLOW, 0.0, shadow=False)
    bar = box("edge", 1, 0.07, 0.02, 0.0, base=False)
    edges = [st.put(bar, (x, y, 0.015), soft, 0.0, (0, 0, a), (l, 1, 1), shadow=False)
             for x, y, l, a in ((0, -1.05, 2.3, 0), (0, 0.55, 2.3, 0), (-1.15, -0.25, 1.6, math.pi / 2), (1.15, -0.25, 1.6, math.pi / 2))]
    everything = [plumb, spot] + edges

    def stand(who, f, x, y, arm=0.0, dip=0.0):
        """Feet planted, weight at (x, y): the upper body counters."""
        who.pose(f, (x, y, 3.96 - 0.10 * x * x - dip), (0.10 * y, -0.16 * x, 0), (0, 0.10 * x, 0),
                 {-1: (0.05 - 0.3 * y, 0.10 + max(0, arm) + 0.3 * abs(x), -0.35), 1: (0.05 - 0.3 * y, 0.10 + max(0, -arm) + 0.3 * abs(x), -0.35)})

    def hidden(f, *obs):
        for ob in obs:
            B.key(ob, "scale", (1e-3,) * 3, f)

    def body(t, f):
        B.key(tip, "rotation_euler", (0, 0, 0), f)
        rest = 1 - ease(t, 17.0, 18.8)  # come to rest: the next scene picks up from here
        stand(h, f, 0.05 * rest * math.sin(0.9 * t), 0.04 * rest * math.sin(1.3 * t))
        hidden(f, old.root, s2, s3, *everything)
        # roll-call, then the line itself
        order = list(h.joints)

        def joints(key):
            i = order.index(key)
            call = bump(t, 6.3 + 0.10 * i, 6.45 + 0.10 * i, 8.0 + 0.05 * i, 8.5 + 0.05 * i)
            limb, s = h.reach(key)
            return max(call, ease(t, lit(limb, s), lit(limb, s) + 0.2))

        def lit(limb, s):
            if limb == "arm":
                return lerp(12.4, 14.6, s / 1.25) if s < 1.25 else lerp(14.6, 17.3, (s - 1.25) / 2.45)
            return lerp(13.2, 16.9, s / 1.9) if s < 1.9 else lerp(16.9, 18.9, (s - 1.9) / 3.4)

        h.light(f, lambda limb, s: ease(t, lit(limb, s) - 0.05, lit(limb, s) + 0.12), joints)
        k = spring(t, 7.9, 0.7) * (1 - ease(t, 11.75, 12.3))
        grow(J, k, f, "all")
        B.key(J, "rotation_euler", (0, 0, 0.35), f)
        apart = out(t, 8.5, 9.6)
        B.key(motor, "location", (-2.35 * apart, 0, 0), f)
        B.key(motor, "rotation_euler", (2.6 * t, 0, 0), f)
        B.key(sensor, "location", (0.55 * apart, 0, 0), f)
        B.key(sensor, "rotation_euler", (2.6 * t, 0, 0), f)
        B.key(board, "location", (3.1 * apart, 0, 0), f)
        for ob, at in names:
            grow(ob, out(t, at, at + 0.3) * (1 - ease(t, 11.7, 12.0)), f, 1)
        for ob, at, end in signs:
            grow(ob, out(t, at, at + 0.4) * (1 - ease(t, end, end + 0.4)), f, 1, st_)
        c = cam(-2.6, -8.6, 5.0, 0.0, 0, 5.5, 45)
        for nxt, a, b in ((cam(0, -23.5, 7.6, 0, 0, 3.0, 45), 1.2, 4.2), (cam(3.5, -21.0, 6.4, 3.5, 0, 3.3, 45), 7.4, 9.0),
                          (cam(0, -22.5, 7.4, 0, 0, 3.0, 45), 11.7, 13.6)):
            c = cam_mix(c, nxt, ease(t, a, b))
        return c

    def beat(seg, t, period=0.62):
        """A message going out along the line, over and over."""
        q = ((t + TL.START[seg]) % period) / period * 7.5 - 0.6
        return lambda limb, s: 0.25 + clamp(1 - abs(s - q) / 0.55)

    def extras(f, x, y, danger, show_):
        B.key(plumb, "location", (x, y - 0.5, 0), f)
        B.key(plumb, "scale", (1, 1, 3.5) if show_ > 0.5 else (1e-3,) * 3, f)
        B.key(spot, "location", (x, y - 0.5, 0.02), f)
        B.key(spot, "scale", (max(show_, 1e-3),) * 3, f)
        col = mix(YELLOW, RED, danger)
        for ob in (plumb, spot):
            B.key(ob, "color", (*col, 0), f)
        for e, l in zip(edges, (2.3, 2.3, 1.6, 1.6)):
            B.key(e, "scale", (l * show_, 1, 1) if show_ > 0.01 else (1e-3,) * 3, f)

    def quiet(f):
        hidden(f, J, *[o for o, _ in names], *[o for o, _, _ in signs])

    def sway(t):
        k = ease(t, -0.4, 1.2)
        return k * (0.16 * math.sin(2.1 * t) + 0.07 * math.sin(4.7 * t + 1)), k * 0.10 * math.sin(1.7 * t + 0.6)

    def balance(t, f):
        quiet(f), hidden(f, old.root, s3)
        B.key(tip, "rotation_euler", (0, 0, 0), f)
        calm, y = sway(t)
        fresh = 1 - ease(t, -0.4, 0.8)
        tilt = 0.98 * bump(t, 3.1, 5.3, 5.45, 6.5) - 0.34 * bump(t, 5.9, 6.7, 6.9, 7.9)
        x = calm * (1 - bump(t, 3.0, 3.6, 6.8, 7.8)) + tilt
        stand(h, f, x, y, arm=1.3 * tilt, dip=0.12 * bump(t, 5.4, 5.9, 6.3, 7.2))
        extras(f, x, y, clamp((abs(x) - 0.55) / 0.4), ease(t, 1.8, 2.4))
        out_ = beat("balance", t)
        read = bump(t, 9.3, 9.7, 10.9, 11.3)
        send = bump(t, 12.8, 13.1, 99, 100)
        h.light(f, lambda limb, s: max(out_(limb, s), fresh),
                lambda key: (YELLOW, read) if read > send else (RED, max(send, fresh, 0.9 * bump(t, 5.4, 5.6, 6.2, 6.8))))
        grow(s2, out(t, 7.35, 7.8) * (1 - ease(t, 14.5, 14.95)), f, 1, st_)
        a, b = cam(0, -22.5, 7.4, 0, 0, 3.0, 45), cam(4.6, -21.5, 9.6, 0, -0.2, 2.75, 45)
        return cam_mix(a, b, ease(t, -0.5, 14.5))

    def wobble(t):
        """Correcting an old pose: every swing is larger than the last."""
        a = 0.10 + 0.13 * max(0, t - 4.0) ** 1.12
        return -a * math.sin(3.1 * (t - 4.0)) if t > 4.0 else 0.10 * math.sin(3.1 * (t - 4.0)) * -1

    FALL = 10.25

    def late(t, f):
        quiet(f), hidden(f, s2)
        join = ease(t, -0.4, 1.4)
        x0, y0 = sway(t + TL.START["late"] - TL.START["balance"])
        x = lerp(x0, clamp(wobble(min(t, FALL)), -0.95, 0.95), join)
        y = lerp(y0, 0.08 * math.sin(1.7 * t), join)
        u = max(0, t - FALL)
        drop = 1 - math.cos(min(u / 1.35, 1) ** 1.7 * math.pi / 2)
        back = 0.045 * math.sin(clamp((u - 1.35) / 0.42) * math.pi)
        B.key(tip, "rotation_euler", (0, -math.radians(83.5) * (drop - back), 0), f)
        fling = ease(t, FALL - 0.2, FALL + 0.9)
        h.pose(f, (x * (1 - fling), y, 3.96 - 0.1 * x * x), (0, -0.16 * x + 0.12 * fling, 0), (0, 0.25 * fling, 0),
               {-1: (-1.45 * fling, 0.08 + 0.25 * abs(x) * (1 - fling), -0.35), 1: (0.05, 0.10 + 0.4 * abs(x) + 1.3 * fling, -0.35)},
               {-1: (-0.56, 0, 0, 0), 1: (0.56 + 0.35 * fling, 0, 0.45 * fling, 0)})
        g = bump(t, 3.5, 4.0, FALL - 0.1, FALL + 0.3)
        xo = clamp(wobble(min(t, FALL) - 0.42), -0.95, 0.95) - 0.42 * bump(t, 3.5, 4.3, 5.0, 6.5)
        stand(old, f, xo, 0.25)
        B.key(old.root, "scale", (1, 1, 1) if g > 0.02 else (1e-3,) * 3, f)
        B.key(old.root, "location", (0, 0.35 * g, 0), f)
        extras(f, x, y, clamp((abs(x) - 0.45) / 0.35), 1 - ease(t, FALL - 0.1, FALL + 0.3))
        flick = 0.5 + 0.5 * math.sin(16 * t)
        dead = ease(t, FALL + 1.2, FALL + 1.6)
        msg = beat("late", t)
        same = 1 - ease(t, 2.5, 3.1)

        def joints(key):
            if key == "knee1" and t > 3.3:
                return YELLOW, (0.55 + 0.45 * flick) * (1 - dead)
            return RED, same

        h.light(f, lambda limb, s: msg(limb, s) * (1 - dead), joints)
        grow(s3, out(t, 3.4, 3.9), f, 1, st_)
        a = cam(4.6, -21.5, 9.6, 0, -0.2, 2.75, 45)
        for nxt, p, q in ((cam(1.4, -20.5, 7.8, 0.1, 0, 2.95, 45), 2.6, 5.0), (cam(-2.6, -22.5, 8.4, -2.6, 0, 2.5, 45), 8.8, 11.2)):
            a = cam_mix(a, nxt, ease(t, p, q))
        shake = 0.10 * math.exp(-6 * max(0, u - 1.35)) * math.sin(55 * u) if u > 1.35 else 0
        return a[0] + Vector((0, 0, shake)), a[1] + Vector((0, 0, shake)), a[2]

    return st, {"body": body, "balance": balance, "late": late}


# ------------------------------------------------------------ 10: one good step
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


def set_step(L):
    st = day_stage(L, "step", 9, ["step"], centre=(3, 0), r=(60, 200))
    STRIDE, NEAR = 1.95, -1
    h = Humanoid(st, B, yaw=math.pi / 2, side=True)
    ring = st.put(torus("shock", 1.0, 0.045), (STRIDE, -0.52, 0.02), RED, 0.0, shadow=False)
    note = st.text("1 ms later", (STRIDE + 1.9, -2.0, 0.012), 0.95, RED, align="CENTER")
    phase = through([(-0.6, 0.30), (0.8, 0.66), (2.25, 1.0), (4.8, 1.05), (8.5, 1.30), (11.25, 2.0), (12.6, 2.48), (14.2, 3.0)])

    def pose(t, f):
        p = phase(t)
        n = int(p)
        u = p - n
        feet, xs = {}, {}
        for q in (-1, 1):
            odd = q == NEAR
            if (n % 2 == 1) == odd:  # standing foot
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
        pz = 3.84 + 0.17 * math.sin(math.pi * u) - soft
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
        B.key(ring, "scale", ((0.3 + 2.4 * (1 - math.exp(-2.2 * r))) if 0 < r < 2.2 else 1e-3,) * 2 + (1,), f)
        B.key(ring, "color", (*mix(RED, GREY, clamp(r / 1.6)), 0), f)
        grow(note, out(t, 5.0, 5.4) * (1 - ease(t, 10.6, 11.0)), f, 1, (1, FLOOR_STRETCH, 1))
        c = cam(px * 0.4 + 2.2, -9.6, 2.5, px * 0.4 + 1.6, 0, 1.45, 42)
        for nxt, a, b in ((cam(px + 1.1, -14.5, 4.0, px + 0.7, 0, 2.1, 42), 3.9, 6.4), (cam(px + 0.6, -19.5, 5.4, px + 0.4, 0, 3.05, 42), 7.6, 10.4)):
            c = cam_mix(c, nxt, ease(t, a, b))
        return c

    return st, {"step": pose}


# ----------------------------------------------------- 11: who is built this way
def set_who(L):
    st = day_stage(L, "who", 10, ["who"], centre=(0, 0), r=(60, 200))
    W = 6.0
    crew = []
    for i, (name, where, at) in enumerate((("TALOS", "PAL Robotics", 4.65), ("LOLA", "TU Munich", 6.35), ("AGIBOT", "several models", 7.75))):
        x = (i - 1) * W
        st.put(cyl("stand", 1.75, 0.22, 0.05), (x, -0.15, 0), DEEP)
        crew.append((Humanoid(st, B, (x, 0, 0.22)), at, st.text(name, (x, -3.2, 0.012), 1.7, INK, align="CENTER"),
                     st.text(where, (x, -4.75, 0.012), 1.1, DEEP, align="CENTER", font="med"), x))

    def pose(t, f):
        jog = bump(t, 10.7, 11.4, 99, 100)
        w = 2 * math.pi * 1.35 * (t - 10.7)
        for h, at, a, b, x in crew:
            wave = bump(t, at, at + 0.45, at + 1.5, at + 2.0) * (1 - jog)
            lift = {q: jog * max(0, math.sin(w) * q) for q in (-1, 1)}
            feet = {q: (q * 0.52, -0.12 * lift[q], 0.95 * lift[q], 0.35 * lift[q]) for q in (-1, 1)}
            arms = {q: (0.05 - 0.75 * jog * math.sin(w) * -q, 0.10, -0.35 - 1.0 * jog) for q in (-1, 1)}
            arms[1] = (arms[1][0] * (1 - wave), lerp(0.10, 2.15, wave) + 0.16 * wave * math.sin(9 * t), lerp(arms[1][2], -0.25, wave))
            h.pose(f, (0.10 * jog * -math.sin(w), 0, 3.96 - 0.10 * jog + 0.10 * jog * abs(math.sin(w))),
                   (0, 0.03 * math.sin(1.1 * t + x), 0), (0, 0, 0.10 * math.sin(0.7 * t + x)), arms, feet)
            on = ease(t, at, at + 0.35)
            run = ((t - at) % 0.62) / 0.62 * 7.5 - 0.6
            h.light(f, lambda limb, s: on * (0.35 + clamp(1 - abs(s - run) / 0.6)), lambda key: bump(t, at + 0.05, at + 0.3, at + 1.3, at + 1.9))
            grow(a, spring(t, at, 0.5), f, 1, (1, FLOOR_STRETCH, 1))
            grow(b, spring(t, at + 0.25, 0.5), f, 1, (1, FLOOR_STRETCH, 1))
        return cam_mix(cam(-5.0, -19.0, 6.0, -3.0, 0, 3.4, 42), cam(0, -26.5, 9.2, 0, -0.6, 2.7, 42), ease(t, 1.0, 5.6))

    return st, {"who": pose}


# ------------------------------------------------------------------- build
SETS = {set_field: ("field", "outro"), set_polling: ("polling",), set_train: ("train",), set_history: ("history",),
        set_clocks: ("clocks",), set_ess: ("ess",), set_gmt: ("gmt",), set_robots: ("robots",),
        set_body: ("body", "balance", "late"), set_step: ("step",), set_who: ("who",)}


def main(path, only=None):
    """only: build just the sets these segments need, for quick looks."""
    s, camera = setup()
    L = looks()
    segs = [i for i in TL.IDS if not only or i in only]
    sets = [fn(L) for fn, uses in SETS.items() if set(uses) & set(segs)]
    shots = {k: (st, fn) for st, fns in sets for k, fn in fns.items()}
    bg = s.world.node_tree
    bgnode = next(n for n in bg.nodes if n.type == "BACKGROUND")
    bgpath = f'nodes["{bgnode.name}"].inputs[0].default_value'
    for seg in segs:
        st, fn = shots[seg]
        a, b = TL.frames(seg)
        m = s.timeline_markers.new(seg, frame=a)
        far = NIGHT if st.mat is L.night else DAY_FAR
        for f in range(a, b + 1):
            t = (f - 1) / FPS - TL.START[seg]
            eye, tgt, lens = fn(t, f)
            eye, tgt = eye + st.o, tgt + st.o
            q = (tgt - eye).to_track_quat("-Z", "Y")
            B.key(camera, "location", tuple(eye), f)
            B.key(camera, "rotation_quaternion", tuple(q), f)
            B.key(camera.data, "lens", lens, f)
            if f in (a, b):
                B.key(bg, bgpath, (*far, 1), f)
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
    for st, _ in sets:
        share_actions(st)
    # voice on the sequencer, so the .blend plays with sound
    ed = s.sequence_editor_create()
    for name in ("mix.m4a", "mix.wav"):
        mixdown = os.path.join(HERE, "audio", name)
        if os.path.exists(mixdown):
            ed.strips.new_sound("soundtrack", mixdown, 1, 1).sound.pack()
            break
    s.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path), compress=True)
    print(f"built {len(bpy.data.objects)} objects, {n} keyframes, {TL.FRAMES} frames -> {path}")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    main(args[0] if args else "ethercat.blend", args[1].split(",") if len(args) > 1 else None)
