"""Render frames of the built .blend to PNG.

    python3 film/render.py film.blend outdir 1-4725            the whole film
    python3 film/render.py film.blend outdir 1-4725/8          every eighth frame first
    python3 film/render.py film.blend outdir 100,480,900 640   quick stills, 640 wide

Frames that already exist are skipped, so an interrupted render just resumes.
Several copies can share one folder: each claims a frame before drawing it.
A claim left behind by a stopped or crashed copy is ignored.
Cycles keeps scene data between frames for speed, except around a cut, where
carrying it into the next frame can crash Blender.
"""
import os, sys, time
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timeline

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
CUTS = {f for i in timeline.IDS for f in timeline.frames(i)}  # first and last frame of every shot
os.makedirs(outdir, exist_ok=True)


def claim(path):
    try:
        with open(path, "x") as fh:
            fh.write(str(os.getpid()))
        return True
    except FileExistsError:
        try:
            pid = open(path).read()
            if not pid:  # just being written
                return False
            os.kill(int(pid), 0)
            return False
        except FileNotFoundError:
            return False
        except ProcessLookupError:  # its owner is gone: take it over
            with open(path, "w") as fh:
                fh.write(str(os.getpid()))
            return True


t0, n = time.time(), 0
for f in frames:
    p = os.path.join(os.path.abspath(outdir), f"{f:05d}.png")
    if os.path.exists(p) or not claim(p + ".claim"):
        continue
    if not os.path.exists(p):
        s.render.use_persistent_data = f not in CUTS
        s.frame_set(f)
        s.render.filepath = p + f".{os.getpid()}.png"
        bpy.ops.render.render(write_still=True)
        os.replace(s.render.filepath, p)
        n += 1
    os.remove(p + ".claim")
    if n and n % 25 == 0:
        print(f"frame {f}  {(time.time() - t0) / n:.2f} s/frame", flush=True)
print(f"done: {n} frames in {time.time() - t0:.0f} s", flush=True)
