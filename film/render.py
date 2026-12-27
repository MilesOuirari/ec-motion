"""Render frames of the built .blend to PNG.

    python3 film/render.py film.blend outdir 1-2545            full film
    python3 film/render.py film.blend outdir 100,480,900 640   quick stills

Frames that already exist are skipped, so an interrupted render just resumes.
"""
import os, sys, time
import bpy

blend, outdir, spec = sys.argv[1:4]
width = int(sys.argv[4]) if len(sys.argv) > 4 else 1920
frames = []
for part in spec.split(","):
    a, _, b = part.partition("-")
    frames += range(int(a), int(b or a) + 1)
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend))
s = bpy.context.scene
s.render.resolution_x, s.render.resolution_y = width, width * 9 // 16
os.makedirs(outdir, exist_ok=True)
t0, n = time.time(), 0
for f in frames:
    p = os.path.join(os.path.abspath(outdir), f"{f:05d}.png")
    if os.path.exists(p):
        continue
    s.frame_set(f)
    s.render.filepath = p + ".part.png"
    bpy.ops.render.render(write_still=True)
    os.rename(p + ".part.png", p)
    n += 1
    if n % 25 == 0 or f == frames[-1]:
        print(f"frame {f}  {(time.time() - t0) / n:.2f} s/frame", flush=True)
