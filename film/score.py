"""Mix the soundtrack: narration, a synthesised score and effects.

Everything except the voice is generated here with numpy, so there is nothing
to license. Effects are cued from the same timeline the picture is built on.
Also writes the subtitles.   Output: audio/mix.wav, subtitles.srt
"""
import itertools, os, re, subprocess, textwrap, wave
import numpy as np
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt
import timeline as TL

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
N = int((TL.TOTAL + 0.5) * SR)
S = TL.START
rng = np.random.default_rng(2003)
dry, wet = np.zeros((N, 2)), np.zeros((N, 2))
BEAT = 0.5
GRID = S["clocks"] % BEAT  # the music sits on the clocks' tick


def note(n):
    """'D3' -> Hz"""
    k = "C C# D D# E F F# G G# A A# B".split().index(n[:-1])
    return 440 * 2 ** ((k - 9) / 12 + int(n[-1]) - 4)


def put(x, at, gain=1.0, pan=0.0, send=0.25):
    i = int(at * SR)
    if i < 0:
        x, i = x[-i:], 0
    x = x[: max(0, N - i)] * gain
    lr = np.stack([x * np.cos((pan + 1) * np.pi / 4), x * np.sin((pan + 1) * np.pi / 4)], 1)
    dry[i:i + len(x)] += lr * (1 - send * 0.5)
    wet[i:i + len(x)] += lr * send


def T(d):
    return np.arange(int(d * SR)) / SR


def fade(x, a=0.004, r=0.01):
    a, r = int(a * SR), int(r * SR)
    x[:a] *= np.linspace(0, 1, a)
    x[-r:] *= np.linspace(1, 0, r)
    return x


def mallet(f, d=0.9, bright=0.35):
    t = T(d)
    return fade(np.sin(2 * np.pi * f * t) * np.exp(-5 * t) + bright * np.sin(2 * np.pi * 3.93 * f * t) * np.exp(-22 * t))


def thud(f=62, d=0.5):
    t = T(d)
    return fade(np.sin(2 * np.pi * (f * t + 1.6 * (1 - np.exp(-28 * t)))) * np.exp(-8 * t), 0.002)


def clack(f=1500, d=0.09):
    t = T(d)
    x = rng.standard_normal(len(t)) * np.exp(-70 * t)
    return fade(sosfilt(butter(2, [f * 0.7, f * 1.5], "band", fs=SR, output="sos"), x) * 2.2, 0.001)


def swell(d, lo=300, hi=2400, peak=0.7):
    t = T(d)
    env = np.interp(t / d, [0, peak, 1], [0, 1, 0]) ** 2
    return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), rng.standard_normal(len(t))) * env


def pad(names, a, b, gain=0.05, attack=1.2, release=1.6):
    t = T(b - a + release)
    env = np.clip(t / attack, 0, 1) * np.clip((b - a + release - t) / release, 0, 1)
    env = env * env * (3 - 2 * env)
    for n in names:
        f = note(n)
        for pan, det in ((-0.6, 0.9985), (0.6, 1.0015)):
            x = sum(np.sin(2 * np.pi * f * det * h * t + rng.random() * 6.28) / h ** 2.1 for h in range(1, 6))
            put(x * env * (1 + 0.12 * np.sin(2 * np.pi * 0.23 * t + pan)), a, gain, pan, 0.5)


def pulse(names, a, b, step=0.25, gain=0.05, octave=1):
    k = int(np.ceil((a - GRID) / step))
    i = 0
    while GRID + k * step < b:
        at = GRID + k * step
        edge = min(1, (at - a) / 1.0 + 0.3, (b - at) / 0.8 + 0.2)
        put(mallet(note(names[i % len(names)]) * octave, 0.7), at, gain * edge * (1.0 if i % 4 == 0 else 0.65), 0.5 * np.sin(i * 1.3), 0.4)
        k, i = k + 1, i + 1


def hit_all(at, g=1.0):
    put(thud(55, 0.8), at, 0.55 * g, 0, 0.3)
    for p in np.linspace(-0.8, 0.8, 9):
        put(clack(900 + 900 * rng.random()), at + 0.004 * rng.random(), 0.10 * g, p, 0.3)


# ------------------------------------------------------------------- score
f, p, tr, h, c, e, g, r, o = (S[k] for k in ("field", "polling", "train", "history", "clocks", "ess", "gmt", "robots", "outro"))
bo, jo, li, ba, la, sp, wh = (S[k] for k in ("shape", "joint", "line", "balance", "late", "step", "who"))
END = TL.TOTAL
pad(["D2", "A2", "E3", "F3"], 0.0, p - 0.6, 0.045, attack=2.0)
pad(["A#1", "F2", "D3", "A3"], p - 0.4, tr - 0.6, 0.042)
pad(["D2", "A2", "D3", "F#3", "E4"], tr - 0.3, tr + 7.2, 0.040)
pad(["G2", "B2", "D3", "A3"], tr + 7.4, h - 0.6, 0.040)
for ch, a, b in ((["D2", "A2", "F#3"], -0.3, 7.4), (["G2", "D3", "B3"], 7.8, 13.8), (["A2", "E3", "C#4"], 14.3, 17.2), (["D2", "A2", "D3", "F#3"], 17.6, 20.5)):
    pad(ch, h + a, h + b, 0.042)
pad(["E2", "B2", "G3", "D4"], c - 0.3, c + 12.3, 0.036, attack=2)
pad(["D2", "A2", "F#3", "A3", "D4"], c + 12.8, e - 0.6, 0.045)
pad(["B1", "F#2", "D3", "A3"], e - 0.3, g - 0.6, 0.044)
pad(["G2", "D3", "A3", "B3"], g - 0.3, r - 0.7, 0.036)
pad(["A2", "E3", "B3", "C#4"], r - 0.3, bo - 0.8, 0.042)
RISE = bo + TL.DUR["shape"]  # the drawing turns solid
pad(["E2", "B2", "F#3", "G3"], bo - 0.3, RISE - 0.1, 0.034, attack=2)
pad(["D2", "A2", "F#3", "A3", "E4"], RISE + 0.9, jo + 1.6, 0.046, attack=1.0)
pad(["B1", "F#2", "D3", "A3"], jo + 1.8, li + 0.9, 0.040)
pad(["G2", "D3", "B3"], li + 1.2, li + 4.0, 0.042)
pad(["D2", "A2", "E3", "F#3", "A3"], li + 4.2, ba - 0.4, 0.050, attack=1.6)
pad(["G2", "D3", "A3", "B3"], ba, la - 0.4, 0.036)
pad(["E2", "B2", "F3", "A#3"], la, la + 9.8, 0.040, attack=3, release=1.2)  # uneasy, then nothing
pad(["D2", "A2", "E3", "F#3"], sp + 2.2, sp + 11.2, 0.038, attack=1.6)
pad(["G2", "D3", "B3", "D4"], sp + 11.25, wh - 0.6, 0.050, attack=0.3)
pad(["D2", "A2", "D3", "F#3"], wh - 0.3, wh + 10.3, 0.040)
pad(["A2", "E3", "A3", "C#4"], wh + 10.6, o - 0.4, 0.045, attack=0.6)
pad(["D2", "A2", "D3", "F#3", "A3", "E4"], o + 2.1, END - 1.6, 0.060, attack=0.25, release=2.0)
pulse(["D4", "A4", "E4", "F#4", "A4", "D5", "A4", "E4"], tr + 2.2, h - 0.8, 0.25, 0.060)
pulse(["D4", "F#4", "A4", "F#4"], h + 1.8, h + 7.4, 0.5, 0.045)
pulse(["D4", "G4", "B4", "G4"], h + 7.9, h + 14.0, 0.5, 0.045)
pulse(["C#4", "E4", "A4", "E4"], h + 14.3, h + 17.3, 0.25, 0.040)
pulse(["D4", "F#4", "A4", "D5"], h + 17.6, c - 0.8, 0.25, 0.045)
pulse(["B3", "F#4", "D4", "A4"], e, g - 0.8, 0.25, 0.045)
pulse(["A3", "E4", "C#4", "B4"], r, bo - 0.9, 0.25, 0.055)
pulse(["B3", "E4", "G4", "E4"], bo + 3.2, RISE - 0.2, 0.5, 0.036)
pulse(["B3", "F#4", "D4", "A4"], jo + 2.0, li + 0.8, 0.25, 0.036)
pulse(["D4", "F#4", "A4", "D5", "A4", "F#4"], li + 4.2, ba - 0.6, 0.25, 0.050)
pulse(["D4", "A4", "F#4", "A4"], wh + 4.4, wh + 10.4, 0.25, 0.042)
pulse(["A3", "E4", "A4", "C#5"], wh + 10.7, o - 0.5, 0.25 * 1.0, 0.060)

# ----------------------------------------------------------------- effects
# 1: a thousand parts, each to its own time - then together
for _ in range(300):
    at = rng.uniform(0.0, 5.0)
    keep = max(0, 1 - max(0, at - 3.2) / 1.8)
    if rng.random() < keep:
        put(clack(rng.uniform(700, 2600), 0.06), f - 1.3 + at + 1.1, rng.uniform(0.010, 0.035), rng.uniform(-0.9, 0.9), 0.3)
put(swell(1.9, 400, 3000), f + 3.35, 0.05, 0, 0.5)
hit_all(f + 5.75, 0.7), hit_all(f + 7.05, 1.0)

# 2: ask, wait, answer (same arithmetic as build.set_polling)
t = 0.9
for i in range(8):
    d = 0.6 + 2.35 * i + 3.4 + 1.35
    for at, n, amp in ((t, "D4", 0.09), (t + d / 11.5, "A4", 0.10), (t + 2 * d / 11.5 + 0.22, "F4", 0.08)):
        if at < TL.DUR["polling"] + 0.2:
            put(mallet(note(n), 0.5), p + at, amp, -0.6 + 0.16 * i if n == "A4" else -0.6, 0.3)
    t += 2 * d / 11.5 + 0.34

# 3: the train (same arithmetic as build.set_train)
roll = sosfilt(butter(2, [90, 520], "band", fs=SR, output="sos"), rng.standard_normal(int(12.6 * SR)))
tt = np.arange(len(roll)) / SR
put(roll * np.clip(tt / 0.8, 0, 1) * np.clip((12.6 - tt) / 0.8, 0, 1) * (0.8 + 0.2 * np.sin(2 * np.pi * 8 * tt)), tr + 2.25, 0.045, 0, 0.15)
put(thud(70), tr + 2.25, 0.35)
for k in range(6):
    off = 2.0 + 1.5 * (k + 0.5) + 0.06
    lift = 2.55 + (k * 8 - 0.78 + off + 22.6) / 6
    drop = 2.55 + (k * 8 + 0.78 + 0.96 + off + 22.6) / 6
    put(mallet(note("D5"), 0.4, 0.8), tr + lift, 0.10, -0.2, 0.35), put(clack(2200), tr + lift, 0.10, -0.2)
    put(mallet(note("A4"), 0.5, 0.5), tr + drop, 0.12, 0.2, 0.35), put(clack(1100), tr + drop, 0.14, 0.2)

# 4: milestones
for at, amp in ((2.0, 0.5), (7.9, 0.5), (17.6, 0.5), (18.55, 0.4)):
    put(thud(52, 0.7), h + at + 0.12, amp, -0.2, 0.35)
put(clack(1900), h + 11.75, 0.40, 0.3, 0.3), put(clack(900), h + 11.79, 0.35, 0.3, 0.3)
put(mallet(note("D5"), 1.4), h + 12.0, 0.14, 0.3, 0.6), put(mallet(note("A5"), 1.4), h + 12.12, 0.09, 0.4, 0.6)
for i in range(33):
    row, col = divmod(i, 11)
    put(mallet(note(["A4", "C#5", "E5"][row]) * (1 + 0.0), 0.25, 0.6), h + 15.42 + 0.035 * col + 0.09 * row, 0.030, -0.6 + 0.12 * col, 0.4)

# 5: seven clocks drift, then tick as one (offsets as in build.set_clocks)
OFF, X = [0.0, 0.31, -0.42, 0.55, -0.2, 0.47, -0.36], [(i - 3) * 4.2 for i in range(7)]
for i in range(7):
    prev = None
    fixed = 10.35 + 2 * (X[i] + 17) / 34
    for q in np.arange(-0.4, 16.8, 1 / 240):
        k = min(1, max(0, (q - fixed) / 0.5))
        n_ = np.floor((q + 20 + OFF[i] * (1 - k * k * k * (k * (k * 6 - 15) + 10))) / 0.5)
        if prev is not None and n_ != prev and n_ > prev:
            put(clack(2600 if q > 12.8 else 1700 + 170 * i, 0.05), c + q, 0.055 if q < 12.6 else 0.038, -0.75 + 0.25 * i, 0.3)
        prev = n_
for a, b in ((2.4, 7.3), (7.95, 10.2), (10.35, 12.35)):
    put(swell(b - a, 500, 2600, 0.5), c + a, 0.030, 0, 0.6)
put(mallet(note("D5"), 2.0), c + 13.75, 0.12, 0, 0.7), put(mallet(note("A5"), 2.0), c + 13.75, 0.08, 0, 0.7)

# 6: bunches passing down the accelerator
for i in range(18):
    for k in range(3):
        at = (i * 3.3 - 8 + 20 + k * 21) / 13 - 1.0
        if -0.4 < at < 7.6:
            put(mallet(note("B2") * 2 ** (min(i, 14) / 14), 0.35, 0.2), e + at, 0.050 * (1 - i / 24), -0.6 + i * 0.07, 0.5)

# 7: seven notes slide into tune as seven mirrors settle
tt = T(7.6)
for i, (n, det) in enumerate(zip(["G3", "B3", "D4", "F#4", "A4", "D5", "G4"], [0.93, 1.06, 0.95, 1.045, 0.94, 1.05, 0.965])):
    x = np.clip((tt + 0.3 - (3.9 + 0.12 * i)) / 1.5, 0, 1)
    k = x * x * x * (x * (x * 6 - 15) + 10)
    fr = note(n) * (det + (1 - det) * k) * (1 + 0.004 * (1 - k) * np.sin(2 * np.pi * (0.7 + 0.13 * i) * tt))
    env = np.clip(tt / 1.2, 0, 1) * np.clip((7.6 - tt) / 1.4, 0, 1)
    put(np.sin(2 * np.pi * np.cumsum(fr) / SR) * env, g - 0.3, 0.022, -0.7 + 0.23 * i, 0.6)
put(mallet(note("G5"), 2.2), g + 6.05, 0.13, 0, 0.8)

# 8: robots, all on one beat
for k in range(5):
    at = 1.7 * k - 0.6
    for q, amp, fr in ((0.36, 0.16, 1500), (1.0, 0.07, 500)):
        if -0.4 < at + q * 1.7 < 6.9:
            put(clack(fr, 0.1), r + at + q * 1.7, amp, 0, 0.3)
put(thud(52, 0.7), r + 3.85, 0.45, 0, 0.35), put(mallet(note("A4"), 1.2), r + 3.85, 0.10, 0, 0.5)

# 9: a drawing becomes a machine
def scratch(d, rate=9, seed=0):
    """A pencil on paper: strokes of high noise."""
    t = T(d)
    x = sosfilt(butter(2, [2600, 7500], "band", fs=SR, output="sos"), rng.standard_normal(len(t)))
    stroke = np.abs(np.sin(np.pi * rate * t + seed + 1.4 * np.sin(5.1 * t + seed))) ** 1.5
    return fade(x * stroke, 0.03, 0.08)


put(scratch(3.3, 7), bo - 0.4, 0.045, -0.2, 0.3), put(scratch(2.6, 11, 2), bo + 0.1, 0.030, 0.3, 0.3)
put(mallet(note("E4"), 1.6), bo + 3.2, 0.10, -0.4, 0.5)
put(scratch(0.9, 2), bo + 6.8, 0.045, -0.4), put(mallet(note("B4"), 1.0), bo + 7.15, 0.07, -0.4, 0.5)
put(mallet(note("G4"), 1.0), bo + 8.6, 0.07, 0.4, 0.5), put(scratch(0.6, 2), bo + 9.6, 0.045, 0.4)
for i in range(17):  # every joint answers
    put(mallet(note(["E4", "F#4", "G4", "B4", "D5"][i % 5]) * 2 ** (i // 5), 0.4, 0.5), bo + 9.55 + 0.07 * i, 0.030, -0.5 + 0.06 * i, 0.4)
put(swell(1.5, 400, 3600, 0.9), RISE - 0.05, 0.10, 0, 0.5)
put(swell(1.05, 120, 900, 0.95), RISE + 0.9, 0.20, 0, 0.3)
put(thud(46, 0.9), RISE + 1.93, 0.60, 0, 0.4), put(clack(420, 0.25), RISE + 1.94, 0.30, 0, 0.4)
for i, n in enumerate(("D4", "A4", "F#5")):
    put(mallet(note(n), 2.0), RISE + 1.95 + 0.03 * i, 0.08, -0.3 + 0.3 * i, 0.7)

# taken apart
put(swell(1.1, 500, 3000, 0.6), jo + 0.5, 0.08, 0.3, 0.3)
for k in range(10):
    put(clack(700 + 160 * k, 0.09), jo + 0.47 + 0.09 * k, 0.17, 0.5 * (-1) ** k, 0.4)
put(swell(1.9, 200, 1700, 0.75), jo + 1.85, 0.07, 0.1, 0.5)
for k in range(7):
    put(clack(1500 + 130 * k, 0.07), jo + 2.45 + 0.15 * k, 0.10, -0.4 + 0.13 * k, 0.4)
for at, n, pan in ((3.6, "D4", 0.3), (4.25, "F#4", 0), (5.15, "B4", -0.3)):
    put(mallet(note(n), 1.2), jo + at, 0.10, pan, 0.5)
for k in range(5):
    put(mallet(note("B6"), 0.12, 0.1), jo + 6.05 + k / 2.2, 0.020, -0.2, 0.5)

# and put back together: every part finds its place, then the line comes alive
for k in range(6):
    put(clack(2100 - 150 * k, 0.07), li - 0.1 + 0.16 * k, 0.12, 0.3 - 0.1 * k, 0.4)
put(swell(1.2, 200, 1500, 0.8), li + 0.7, 0.07, 0, 0.4)
for k in range(10):
    put(clack(1000 + 90 * k, 0.12), li + 1.80 + 0.13 * k, 0.26, 0.5 * (-1) ** k, 0.35), put(thud(110 - 4 * k, 0.2), li + 1.80 + 0.13 * k, 0.12, 0.4 * (-1) ** k)
put(thud(50, 0.8), li + 2.72, 0.50, 0, 0.35)
for k in range(18):
    put(mallet(note(["D4", "E4", "F#4", "A4", "B4"][k % 5]) * 2 ** (k // 5 / 1), 0.5, 0.4), li + 4.15 + 0.16 * k, 0.032, (0.5 if k % 2 else -0.5), 0.5)
put(mallet(note("D5"), 2.2), li + 7.1, 0.10, 0, 0.7), put(mallet(note("A5"), 2.2), li + 7.13, 0.05, 0.2, 0.7)

# standing still is not still: the message is its heartbeat
PERIOD = 0.62
for k in range(int((la + 11.4) / PERIOD) + 1):
    at = k * PERIOD
    if ba + 0.4 < at < la + 11.0:
        put(thud(96, 0.22), at, 0.13, 0, 0.2)
        if at > la + 3.6:  # one reading comes in late
            put(clack(1300, 0.08), at + 0.05 + min(0.24, 0.05 * (at - la - 3.6)), 0.11, 0.5, 0.4)
tt = T(3.6)
lean = np.interp(tt, [0, 2.3, 3.4], [0, 1, 0])
put(fade(np.sin(2 * np.pi * np.cumsum(170 + 120 * lean) / SR) * lean ** 1.5, 0.05, 0.05), ba + 3.1, 0.055, 0.3, 0.6)
put(thud(80), ba + 5.75, 0.28)
tt = T(1.9)
put(rng.standard_normal(len(tt)) * (np.sin(2 * np.pi * 27 * tt) > 0.93) * np.sin(np.pi * tt / 1.9), ba + 7.3, 0.030, 0, 0.3)
put(mallet(note("B4"), 0.9), ba + 9.4, 0.08, -0.3, 0.5), put(mallet(note("D5"), 0.9), ba + 12.9, 0.09, 0.3, 0.5)

# the fall, and the silence after it
tt = T(6.2)
rock = np.abs(np.sin(3.1 * (tt + 0.05))) * (tt / 6.2) ** 1.3
put(fade(np.sin(2 * np.pi * np.cumsum(150 + 90 * rock) / SR) * rock, 0.05, 0.05), la + 4.0, 0.050, -0.2, 0.5)
put(swell(1.45, 150, 1400, 0.93), la + 10.2, 0.16, -0.2, 0.3)
put(thud(44, 1.1), la + 11.6, 0.85, -0.3, 0.45), put(clack(500, 0.2), la + 11.61, 0.45, -0.3, 0.4)
put(thud(60, 0.5), la + 11.98, 0.28, -0.4, 0.4)

# one good step
put(thud(58, 0.8), sp + 2.25, 0.60, 0.1, 0.35), put(clack(700, 0.1), sp + 2.25, 0.22, 0.1)
for at, n in ((3.3, "D4"), (6.2, "F#4"), (7.35, "A4"), (8.8, "D5"), (8.95, "E5")):
    put(mallet(note(n), 1.1), sp + at, 0.10, 0.1, 0.5)
put(swell(0.8, 500, 3200), sp + 4.2, 0.05, 0, 0.5), put(swell(0.9, 500, 3200), sp + 5.15, 0.05, 0, 0.5)
put(thud(58, 0.8), sp + 11.25, 0.55, 0.2, 0.35)
for i, n in enumerate(("G4", "B4", "D5")):
    put(mallet(note(n), 1.6), sp + 11.3 + 0.03 * i, 0.09, -0.3 + 0.3 * i, 0.6)

# the ones built this way, then all of them at a run
for at, n, pan in ((4.65, "A4", -0.6), (6.35, "D5", 0), (7.75, "F#5", 0.6)):
    put(mallet(note(n), 1.6), wh + at, 0.12, pan, 0.6), put(thud(80, 0.4), wh + at, 0.20, pan)
k = 1
while 10.7 + k / 2.7 < TL.DUR["who"] + 0.4:
    put(thud(74, 0.3), wh + 10.7 + k / 2.7, 0.30 * min(1, k / 3), 0.4 * (-1) ** k, 0.25)
    put(clack(900, 0.06), wh + 10.7 + k / 2.7, 0.07 * min(1, k / 3), 0.4 * (-1) ** k, 0.25)
    k += 1

# 10: one line, then everything
for i in range(40):
    put(mallet(note("D4") * 2 ** (i / 40), 0.3, 0.3), o + 0.05 + 1.5 * i / 40, 0.028, -0.8 + 0.04 * i, 0.4)
hit_all(o + 2.36, 1.1)
for i, n in enumerate(("D4", "F#4", "A4", "D5", "E5")):
    put(mallet(note(n), 2.6), o + 2.36 + 0.02 * i, 0.13, -0.4 + 0.2 * i, 0.7)

# ------------------------------------------------------------- reverb + mix
ir_t = T(2.2)
ir = np.stack([rng.standard_normal(len(ir_t)) * np.exp(-3.2 * ir_t) for _ in range(2)], 1)
ir = np.stack([sosfilt(butter(2, [250, 5200], "band", fs=SR, output="sos"), ir[:, i]) for i in range(2)], 1)
ir /= np.sqrt((ir ** 2).sum(0))
bed = dry + 0.9 * np.stack([fftconvolve(wet[:, i], ir[:, i])[:N] for i in range(2)], 1)

voice, clips = np.zeros(N), {}
for s in TL.CFG["segments"]:
    with wave.open(os.path.join(HERE, "audio", s["id"] + ".wav")) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float).reshape(-1, w.getnchannels()).mean(1) / 32768
    clips[s["id"]] = (x, sr)
    x = resample_poly(x, SR, sr)
    x = sosfilt(butter(2, 75, "high", fs=SR, output="sos"), x)
    loud = np.abs(x) > 0.02
    x *= 0.125 / np.sqrt((x[loud] ** 2).mean())
    i = int(S[s["id"]] * SR)
    voice[i:i + len(x)] += x[: N - i]
env = np.abs(voice)
env = np.maximum.reduceat(env, np.arange(0, N, 480))
k = np.ones(35) / 35
env = np.convolve(np.clip(env / 0.08, 0, 1), k, "same")
duck = 1 - 0.62 * np.interp(np.arange(N), np.arange(len(env)) * 480, env)
mixed = voice[:, None] * 1.0 + bed * duck[:, None] * 0.90
mixed = np.tanh(mixed * 1.1) / 1.1
out_n = int(TL.FRAMES / TL.FPS * SR)
mixed = mixed[:out_n]
mixed[-int(1.2 * SR):] *= np.linspace(1, 0, int(1.2 * SR))[:, None] ** 1.5
mixed *= 0.89 / np.abs(mixed).max()
with wave.open(os.path.join(HERE, "audio", "mix.wav"), "wb") as w:
    w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
    w.writeframes((mixed * 32767).astype("<i2").tobytes())


# ---------------------------------------------------------------- subtitles
def pauses(x, sr):
    n = sr // 100
    q = np.sqrt(np.add.reduceat(x ** 2, np.arange(0, len(x), n)) / n) < 0.012
    res, a = [], None
    for i, v in enumerate(list(q) + [False]):
        if v and a is None:
            a = i
        if not v and a is not None:
            if i - a >= 14:
                res.append((a / 100, i / 100))
            a = None
    return res


def stamp(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


cues = []
for s in TL.CFG["segments"]:
    parts = []
    for sent in re.findall(r"[^.]+(?:\.(?=\S)[^.]*)*\.", s["text"]):
        chunk = ""
        for piece in re.split(r"(?<=[,:]) ", sent.strip()):
            if chunk and (len(chunk) + len(piece) > 78 or chunk[-1] == ":" and len(chunk) > 25):
                parts.append(chunk)
                chunk = piece
            else:
                chunk = (chunk + " " + piece).strip()
        parts.append(chunk)
    x, sr = clips[s["id"]]
    length = len(x) / sr
    gaps = [z for z in pauses(x, sr) if z[0] > 0.2 and z[1] < length - 0.1]
    # each break takes its own pause, in order: nearest to where the text predicts, longer ones preferred
    guess = [length * n / sum(map(len, parts)) for n in itertools.accumulate(map(len, parts[:-1]))]
    best = min(itertools.combinations(gaps, len(guess)),
               key=lambda c: sum((sum(z) / 2 - g_) ** 2 - 0.8 * (z[1] - z[0]) for z, g_ in zip(c, guess)))
    cuts = [(0, 0), *best, (length, length)]
    for i, q in enumerate(parts):
        cues.append((S[s["id"]] + cuts[i][1], S[s["id"]] + cuts[i + 1][0] + 0.15, q))
assert all(a < b for a, b, _ in cues) and all(p_[1] <= q_[0] + 0.16 for p_, q_ in zip(cues, cues[1:]))
with open(os.path.join(HERE, "subtitles.srt"), "w") as fh:
    for i, (a, b, q) in enumerate(cues, 1):
        fh.write(f"{i}\n{stamp(a)} --> {stamp(b)}\n" + "\n".join(textwrap.wrap(q, 42, break_on_hyphens=False)) + "\n\n")
# a small copy for the .blend
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(HERE, "audio", "mix.wav"), "-c:a", "aac", "-b:a", "224k",
                os.path.join(HERE, "audio", "mix.m4a")], check=True)
print(f"mix {len(mixed) / SR:.2f}s, {len(cues)} subtitle cues")
