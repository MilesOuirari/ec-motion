"""Render frames of the built .blend to PNG.

    python3 film/render.py film.blend outdir 1-4725            the whole film
    python3 film/render.py film.blend outdir 1-4725/8          every eighth frame first
    python3 film/render.py film.blend outdir 100,480,900 640   quick stills, 640 wide

Frames that already exist are skipped, so an interrupted render just resumes.
Several copies can share one folder: each claims a frame before drawing it.
A claim left behind by a stopped copy is ignored after five minutes.
"""
import os, sys, time
import bpy

blend, outdir, spec = sys.argv[1:4]
width = int(sys.argv[4]) if len(sys.argv) > 4 else None
frames = []
for part in spec.split(","):
    part, _, step = part.partition("/")
    a, _, b = part.partition("-")
    frames += range(int(a), int(b or a) + 1, int(step or 1))
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend))
s = bpy.context.scene
if width:  # otherwise the size saved in the file
    s.render.resolution_x, s.render.resolution_y = width, width * 9 // 16
os.makedirs(outdir, exist_ok=True)


def claim(path):
    try:
        os.close(os.open(path, os.O_CREAT | os.O_EXCL))
        return True
    except FileExistsError:
        try:
            if time.time() - os.path.getmtime(path) < 300:
                return False
            os.utime(path)
            return True
        except FileNotFoundError:
            return False


t0, n = time.time(), 0
for f in frames:
    p = os.path.join(os.path.abspath(outdir), f"{f:05d}.png")
    if os.path.exists(p) or not claim(p + ".claim"):
        continue
    if not os.path.exists(p):
        s.frame_set(f)
        s.render.filepath = p + f".{os.getpid()}.png"
        bpy.ops.render.render(write_still=True)
        os.replace(s.render.filepath, p)
        n += 1
    os.remove(p + ".claim")
    if n and n % 25 == 0:
        print(f"frame {f}  {(time.time() - t0) / n:.2f} s/frame", flush=True)
print(f"done: {n} frames in {time.time() - t0:.0f} s", flush=True)
