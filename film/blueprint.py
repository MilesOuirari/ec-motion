"""A drawing of a real object: every crease of its meshes as a thin white
line in space, drawn on stroke by stroke, over blue drafting paper.
"""
import math, random
import numpy as np
import bpy
from kit import *
from look import _noise, _range, _bsdf

CYAN = srgb("#0F4C8C")
CHALK = srgb("#DCEBFA")


def creases(objects, inverse, angle=30, shortest=0.004):
    """Feature edges of posed objects, as an array of segments (n, 2, 3)."""
    out_ = []
    for ob in objects:
        me, M_ = ob.data, np.array(inverse @ ob.matrix_world)
        co = np.empty(len(me.vertices) * 3, "f")
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3) @ M_[:3, :3].T + M_[:3, 3]
        no = np.empty(len(me.polygons) * 3, "f")
        me.polygons.foreach_get("normal", no)
        no = no.reshape(-1, 3)
        side = {}
        for i, p in enumerate(me.polygons):
            for k in p.edge_keys:
                side.setdefault(k, []).append(i)
        c = math.cos(math.radians(angle))
        for (a, b), f in side.items():
            if len(f) != 2 or float(no[f[0]] @ no[f[1]]) < c:
                if np.linalg.norm(co[a] - co[b]) > shortest * M_[0, 0].__abs__() + 0.008:
                    out_.append((co[a], co[b]))
    return np.array(out_, "f")


def seen(segs, objects, inverse, views=((0, -1, 0.02), (0.35, -1, 0.05), (-0.35, -1, 0.10))):
    """Hidden-line removal: keep the strokes a viewer in front could see."""
    from mathutils.bvhtree import BVHTree
    vs, fs = [], []
    for ob in objects:
        k, M_ = len(vs), inverse @ ob.matrix_world
        vs += [M_ @ v.co for v in ob.data.vertices]
        fs += [[k + i for i in p.vertices] for p in ob.data.polygons]
    tree = BVHTree.FromPolygons(vs, fs)
    dirs = [Vector(v).normalized() for v in views]
    keep = np.zeros(len(segs), bool)
    for i, (a, b) in enumerate(segs):
        m = Vector(((a + b) / 2).tolist())
        keep[i] = any(tree.ray_cast(m + d * 0.03, d)[0] is None for d in dirs)
    return segs[keep]


def ink(name, colour=CHALK, glow=1.15):
    """Lines whose 'birth' has passed. Object colour: r = how much is drawn, a = strength."""
    g = Nodes(name)
    info, at = g.add("ShaderNodeObjectInfo"), g.add("ShaderNodeAttribute")
    at.attribute_name = "birth"
    sep = g.add("ShaderNodeSeparateColor")
    g.set(sep.inputs[0], info.outputs["Color"])
    drawn = sep.outputs[0]
    on = g.math("LESS_THAN", at.outputs["Fac"], drawn)
    # the newest strokes are the brightest, like a pen still wet
    fresh = g.math("SUBTRACT", 1.0, g.math("DIVIDE", g.math("SUBTRACT", drawn, at.outputs["Fac"]), 0.05), clamp_=True)
    em, tr, mx, o = (g.add(k) for k in ("ShaderNodeEmission", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader", "ShaderNodeOutputMaterial"))
    em.inputs[0].default_value = (*colour, 1)
    g.set(em.inputs[1], g.math("MULTIPLY", g.math("MULTIPLY_ADD", fresh, 5.0, glow), 1.0))
    g.set(mx.inputs[0], g.math("MULTIPLY", on, info.outputs["Alpha"]))
    for a, b in ((tr.outputs[0], mx.inputs[1]), (em.outputs[0], mx.inputs[2]), (mx.outputs[0], o.inputs[0])):
        g.t.links.new(a, b)
    g.mat.cycles.emission_sampling = "NONE"
    return g.mat


def wires(st, segs, radius=0.006, name="drawing", order=None, mat=None):
    """The segments as one hair-curve object with a drawing order."""
    n = len(segs)
    cu = bpy.data.hair_curves.new(name)
    cu.add_curves([2] * n)
    cu.attributes["position"].data.foreach_set("vector", segs.reshape(-1))
    r = cu.attributes.get("radius") or cu.attributes.new("radius", "FLOAT", "POINT")
    r.data.foreach_set("value", np.full(n * 2, radius, "f"))
    mid = segs.mean(1)
    z = (mid[:, 2] - mid[:, 2].min()) / max(np.ptp(mid[:, 2]), 1e-6)
    rng = np.random.default_rng(7)
    birth = (1 - z) * 0.80 + rng.random(n) * 0.19 if order is None else order(mid)
    b = cu.attributes.new("birth", "FLOAT", "CURVE")
    b.data.foreach_set("value", birth.astype("f"))
    cu.materials.append(mat or ink("ink"))
    ob = bpy.data.objects.new(name, cu)
    ob.parent = st.root
    ob.visible_shadow = False
    ob.color = (0, 0, 0, 1)
    st.col.objects.link(ob)
    return ob


def paper(name="drafting paper", level=0.52):
    """Blue drafting paper: fibres, an uneven wash, a fine and a heavy grid, fold lines."""
    g = Nodes(name)
    tc = g.add("ShaderNodeTexCoord")
    p = tc.outputs["Object"]
    wash = _noise(g, p, 0.22, 4, 0.6)
    fibre = _noise(g, p, 9, 3, 0.7, stretch=(1, 7, 1))
    sep = g.add("ShaderNodeSeparateXYZ")
    g.set(sep.inputs[0], p)
    line = None
    for step, w, k in ((0.25, 0.006, 0.10), (1.25, 0.012, 0.34)):
        for ax in (0, 1):
            d = g.math("PINGPONG", sep.outputs[ax], step / 2)
            v = g.math("MULTIPLY", g.math("LESS_THAN", d, w), k)
            line = v if line is None else g.math("MAXIMUM", line, v)
    tone = g.math("MULTIPLY", _range(g, wash, 0.72, 1.15), _range(g, fibre, 0.90, 1.08))
    blue = g.vec("SCALE", CYAN)
    g.set(blue.node.inputs["Scale"], tone)
    col = g.mixc(line, blue, (*CHALK, 1))
    b = _bsdf(g, Base_Color=col, Roughness=0.85)
    g.set(b.inputs["Emission Color"], col)
    b.inputs["Emission Strength"].default_value = level
    o = g.add("ShaderNodeOutputMaterial")
    g.t.links.new(b.outputs[0], o.inputs[0])
    g.mat.cycles.emission_sampling = "NONE"
    return g.mat


def appear(mat, name):
    """A copy of a finish that exists only below a rising plane, hot along the cut.
    Object colour is used by the finish, so the plane's height is a node value."""
    m = mat.copy()
    m.name = name
    t = m.node_tree
    out_ = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    src = out_.inputs[0].links[0].from_socket
    new = t.nodes.new
    geo, sep, h = new("ShaderNodeNewGeometry"), new("ShaderNodeSeparateXYZ"), new("ShaderNodeValue")
    h.name = "plane"
    h.outputs[0].default_value = 99
    d = new("ShaderNodeMath")
    d.operation = "SUBTRACT"
    t.links.new(geo.outputs["Position"], sep.inputs[0])
    t.links.new(h.outputs[0], d.inputs[0]), t.links.new(sep.outputs[2], d.inputs[1])
    cut, hot = new("ShaderNodeMath"), new("ShaderNodeMapRange")
    cut.operation = "GREATER_THAN"
    cut.inputs[1].default_value = 0
    hot.inputs[1].default_value, hot.inputs[2].default_value, hot.inputs[3].default_value, hot.inputs[4].default_value = 0.0, 0.16, 1.0, 0.0
    t.links.new(d.outputs[0], cut.inputs[0]), t.links.new(d.outputs[0], hot.inputs[0])
    em, tr, a, b = new("ShaderNodeEmission"), new("ShaderNodeBsdfTransparent"), new("ShaderNodeMixShader"), new("ShaderNodeMixShader")
    em.inputs[0].default_value, em.inputs[1].default_value = (*srgb("#BFE2FF"), 1), 5.0
    t.links.new(hot.outputs[0], a.inputs[0]), t.links.new(src, a.inputs[1]), t.links.new(em.outputs[0], a.inputs[2])
    t.links.new(cut.outputs[0], b.inputs[0]), t.links.new(tr.outputs[0], b.inputs[1]), t.links.new(a.outputs[0], b.inputs[2])
    t.links.new(b.outputs[0], out_.inputs[0])
    return m
