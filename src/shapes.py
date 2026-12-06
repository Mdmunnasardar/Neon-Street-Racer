"""Tiny procedural 3D shape builders (so the game needs no external model files)."""
import math
from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexData,
                          GeomVertexFormat, GeomVertexWriter, NodePath)


def _build(name, verts, tris):
    """verts: list of (pos, normal, color). tris: list of index triples."""
    vdata = GeomVertexData(name, GeomVertexFormat.getV3n3c4(), Geom.UHStatic)
    vdata.setNumRows(len(verts))
    vw = GeomVertexWriter(vdata, "vertex")
    nw = GeomVertexWriter(vdata, "normal")
    cw = GeomVertexWriter(vdata, "color")
    for p, n, c in verts:
        vw.addData3(*p)
        nw.addData3(*n)
        cw.addData4(*c)
    prim = GeomTriangles(Geom.UHStatic)
    for a, b, c in tris:
        prim.addVertices(a, b, c)
    geom = Geom(vdata)
    geom.addPrimitive(prim)
    node = GeomNode(name)
    node.addGeom(geom)
    np = NodePath(node)
    np.setTwoSided(True)
    return np


def make_box(sx, sy, sz, color=(1, 1, 1, 1), name="box"):
    """Box centred on its origin. sx/sy/sz are the full width/length/height."""
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    faces = [
        ((1, 0, 0), [(hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz), (hx, -hy, hz)]),
        ((-1, 0, 0), [(-hx, hy, -hz), (-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz)]),
        ((0, 1, 0), [(hx, hy, -hz), (-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz)]),
        ((0, -1, 0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
        ((0, 0, 1), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
        ((0, 0, -1), [(-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz)]),
    ]
    verts, tris = [], []
    for normal, corners in faces:
        base = len(verts)
        for p in corners:
            verts.append((p, normal, color))
        tris += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    return _build(name, verts, tris)


def make_cylinder(radius, length, segments=20, color=(1, 1, 1, 1), name="cylinder"):
    """Cylinder whose axis is Z, centred on the origin."""
    h = length / 2
    verts, tris = [], []
    for i in range(segments):
        a = 2 * math.pi * i / segments
        cx, cy = math.cos(a), math.sin(a)
        verts.append(((cx * radius, cy * radius, -h), (cx, cy, 0), color))
        verts.append(((cx * radius, cy * radius, h), (cx, cy, 0), color))
    for i in range(segments):
        j = (i + 1) % segments
        a0, a1, b0, b1 = 2 * i, 2 * i + 1, 2 * j, 2 * j + 1
        tris += [(a0, b0, b1), (a0, b1, a1)]
    for z, nz in ((h, 1), (-h, -1)):
        centre = len(verts)
        verts.append(((0, 0, z), (0, 0, nz), color))
        for i in range(segments):
            a = 2 * math.pi * i / segments
            verts.append(((math.cos(a) * radius, math.sin(a) * radius, z), (0, 0, nz), color))
        for i in range(segments):
            tris.append((centre, centre + 1 + i, centre + 1 + (i + 1) % segments))
    return _build(name, verts, tris)


def make_textured_box(sx, sy, sz, color=(1, 1, 1, 1), period=40.0, name="tbox"):
    """Box with texture coordinates. The texture repeats every `period` world units, so big and
    small boxes get the same window size. Used for the buildings."""
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    # (normal, corners a,b,c,d = bottom-left, bottom-right, top-right, top-left, width, height)
    faces = [
        ((1, 0, 0), [(hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz), (hx, -hy, hz)], sy, sz),
        ((-1, 0, 0), [(-hx, hy, -hz), (-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz)], sy, sz),
        ((0, 1, 0), [(hx, hy, -hz), (-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz)], sx, sz),
        ((0, -1, 0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)], sx, sz),
        ((0, 0, 1), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)], sx, sy),
        ((0, 0, -1), [(-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz)], sx, sy),
    ]
    vdata = GeomVertexData(name, GeomVertexFormat.getV3n3c4t2(), Geom.UHStatic)
    vdata.setNumRows(24)
    vw = GeomVertexWriter(vdata, "vertex")
    nw = GeomVertexWriter(vdata, "normal")
    cw = GeomVertexWriter(vdata, "color")
    tw = GeomVertexWriter(vdata, "texcoord")
    prim = GeomTriangles(Geom.UHStatic)
    for normal, corners, w, h in faces:
        base = vw.getWriteRow()
        uvs = ((0, 0), (w / period, 0), (w / period, h / period), (0, h / period))
        for p, uv in zip(corners, uvs):
            vw.addData3(*p)
            nw.addData3(*normal)
            cw.addData4(*color)
            tw.addData2(*uv)
        prim.addVertices(base, base + 1, base + 2)
        prim.addVertices(base, base + 2, base + 3)
    geom = Geom(vdata)
    geom.addPrimitive(prim)
    node = GeomNode(name)
    node.addGeom(geom)
    np = NodePath(node)
    np.setTwoSided(True)
    return np


def make_cone(radius, height, segments=12, color=(1, 1, 1, 1), name="cone"):
    """Cone standing on the XY plane with its base at z = 0 (used for the traffic cones)."""
    verts, tris = [], []
    for i in range(segments):
        a0 = 2 * math.pi * i / segments
        a1 = 2 * math.pi * (i + 1) / segments
        am = (a0 + a1) / 2
        n = (math.cos(am) * 0.9, math.sin(am) * 0.9, 0.4)           # slanted side normal
        base = len(verts)
        verts.append(((math.cos(a0) * radius, math.sin(a0) * radius, 0), n, color))
        verts.append(((math.cos(a1) * radius, math.sin(a1) * radius, 0), n, color))
        verts.append(((0, 0, height), n, color))
        tris.append((base, base + 1, base + 2))
    return _build(name, verts, tris)


# public name for the generic mesh builder (used by the track, environment and effects)
build_mesh = _build