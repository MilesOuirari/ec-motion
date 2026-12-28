"""AgiBot X1, from the maker's own published body meshes (assets/x1), at the
same scale as TALOS: it really is about three quarters as tall."""
import json, math, os
import bpy, bmesh
from mathutils import Quaternion
from kit import *
from talos import S

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "x1")
DARK = ("roll", "elbow_pitch", "ankle", "wrist")


def _load(name):
    bpy.ops.wm.stl_import(filepath=os.path.join(DIR, name))
    ob = bpy.context.selected_objects[0]
    me = ob.data
    bpy.data.objects.remove(ob)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=5e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(34))
    me.name = "x1." + name[:-4]
    return me


class X1:
    def __init__(self, st, B, loc=(0, 0, 0), yaw=0.0):
        self.st, self.B = st, B
        L = st.L
        self.root = st.put(None, loc, rot=(0, 0, yaw - math.pi / 2), scale=S)
        self.link, self.parts = {}, []
        for d in json.load(open(os.path.join(DIR, "x1.json"))):
            n = d["name"]
            up = self.link[d["parent"]] if d["parent"] else self.root
            hold = st.put(None, d["pos"], parent=up)
            if d["quat"]:
                hold.rotation_euler = Quaternion(d["quat"]).to_euler()
            e = self.link[n] = st.put(None, (0, 0, 0), parent=hold, name="x1 " + n)
            if not d["parent"]:
                self.base = hold
            dark = any(k in n for k in DARK)
            for p in d["parts"]:
                ob = st.put(_load(p["mesh"]), p["pos"], srgb("#24282B") if dark else srgb("#D3D4D3"), parent=e, mat=L.anodised if dark else L.shell)
                if p["quat"]:
                    ob.rotation_euler = Quaternion(p["quat"]).to_euler()
                self.parts.append(ob)
        bpy.context.view_layer.update()
        low = min((ob.matrix_world @ v.co).z for ob in self.parts if "ankle" in ob.data.name for v in ob.data.vertices)
        self.base.location.z -= (low - self.root.matrix_world.translation.z) / S
        self.z = self.base.location.z

    def turn(self, link, angle, f):
        self.B.key(self.link[link], "rotation_euler", (0, 0, angle), f)
