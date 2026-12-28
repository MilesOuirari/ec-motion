"""One-off: reduce AgiBot X1's published meshes and write its body tree as JSON.
usage: python x1_convert.py <agibot_x1_train>/resources/robots/x1 <out dir> [triangles]"""
import json, os, sys
import xml.etree.ElementTree as ET
import bpy

SRC, OUT, TOTAL = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 100000
root = ET.parse(os.path.join(SRC, "mjcf/robot/xyber_x1/xyber_x1_serial.xml")).getroot()
files = {m.get("name"): m.get("file") for m in root.iter("mesh")}
num = lambda s, d: [round(float(v), 6) for v in s.split()] if s else d  # noqa: E731
links = []


def walk(body, parent):
    n = body.get("name").replace("shoudler", "shoulder").replace("lleft", "left").replace("_link", "")
    parts = []
    for g in body.findall("geom"):
        if g.get("type") == "mesh" and g.get("class") is None:
            parts.append({"mesh": files[g.get("mesh")], "pos": num(g.get("pos"), [0, 0, 0]), "quat": num(g.get("quat"), None)})
    j = body.find("joint")
    links.append({"name": n, "parent": parent, "pos": num(body.get("pos"), [0, 0, 0]), "quat": num(body.get("quat"), None),
                  "axis": num(j.get("axis"), None) if j is not None else None, "parts": parts})
    for b in body.findall("body"):
        walk(b, n)


walk(root.find("worldbody").find("body"), None)
size = {}
bpy.ops.wm.read_factory_settings(use_empty=True)
obs = {}
for f in sorted({p["mesh"] for l in links for p in l["parts"]}):
    bpy.ops.wm.stl_import(filepath=os.path.join(SRC, "meshes", f))
    ob = obs[f] = bpy.context.selected_objects[0]
    size[f] = len(ob.data.polygons)
k = sum(v ** 0.6 for v in size.values())
for f, ob in obs.items():
    want = TOTAL * size[f] ** 0.6 / k
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    w = ob.modifiers.new("w", "WELD")
    w.merge_threshold = 2e-5
    d = ob.modifiers.new("d", "DECIMATE")
    d.ratio = min(1, want / size[f])
    bpy.ops.wm.stl_export(filepath=os.path.join(OUT, f.replace(".STL", ".stl")), export_selected_objects=True, apply_modifiers=True)
for l in links:
    for p in l["parts"]:
        p["mesh"] = p["mesh"].replace(".STL", ".stl")
json.dump(links, open(os.path.join(OUT, "x1.json"), "w"), indent=0)
print("links", len(links), "source triangles", sum(size.values()))
