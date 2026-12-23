"""Model the Showcase hall's own meshes in code and write them as glTF files (media only; plain Python, no engine).

    python -I Tools/showcase/make_meshes.py        -> GameplayLint/ArtSource/generated/<name>/<name>.gltf (+ .bin)

The library's architecture and books are this project's own geometry: the shelf bay with its brass card holders, the arched
window wall, the barrel vault, the two end walls, the reading table, the green-shaded lamp, the ladder, the open ledger and
twelve different rows of old books. Everything else in the hall is CC0 art (CREDITS.md).
All shapes are written in Unreal's axes and centimetres and converted on the way out: glTF is metres, right-handed and Y-up,
and Unreal's importer swaps Y and Z back. Every triangle is wound from its wanted normal, so the swap can't turn a face over.
Edges carry a small chamfer: real edges catch light. UVs run in "metres of texture", with V along the grain of the wood and
a random offset per board, so no two boards show the same piece of wood.
"""
import json
import math
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout as L  # noqa: E402

OUT = os.path.normpath(os.path.join(HERE, "..", "..", "GameplayLint", "ArtSource", "generated"))
WOOD_TILE = 120.0        # centimetres per texture repeat


def sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def unit(a):
    n = math.sqrt(dot(a, a)) or 1.0
    return a[0] / n, a[1] / n, a[2] / n


class Mesh:
    def __init__(self, name, seed=1):
        self.name, self.parts, self.rnd = name, {}, random.Random(seed)

    def tri(self, mat, pts, normals, uvs, color=(1.0, 1.0, 1.0)):
        a, b, c = pts
        face = cross(sub(b, a), sub(c, a))
        if dot(face, face) < 1e-12:
            return
        # In glTF's axes (Y and Z swapped) a front face runs counter-clockwise, which is clockwise in Unreal's.
        order = (0, 2, 1) if dot(face, normals[0]) + dot(face, normals[1]) + dot(face, normals[2]) > 0 else (0, 1, 2)
        part = self.parts.setdefault(mat, [])
        for i in order:
            part.append((pts[i], normals[i], uvs[i], color))

    def quad(self, mat, pts, normals, uvs, color=(1.0, 1.0, 1.0)):
        if not isinstance(normals[0], tuple):
            normals = [normals] * 4
        self.tri(mat, (pts[0], pts[1], pts[2]), (normals[0], normals[1], normals[2]), (uvs[0], uvs[1], uvs[2]), color)
        self.tri(mat, (pts[0], pts[2], pts[3]), (normals[0], normals[2], normals[3]), (uvs[0], uvs[2], uvs[3]), color)

    def flat(self, mat, pts, normal, uv_of, color=(1.0, 1.0, 1.0)):
        self.quad(mat, pts, [normal] * 4, [uv_of(p) for p in pts], color)

    def box(self, mat, x0, x1, y0, y1, z0, z1, grain="x", chamfer=0.35, color=(1.0, 1.0, 1.0), tile=WOOD_TILE):
        lo, hi = (x0, y0, z0), (x1, y1, z1)
        c = min(chamfer, 0.45 * min(hi[i] - lo[i] for i in range(3)))
        g = "xyz".index(grain)
        off = (self.rnd.random(), self.rnd.random())

        def uv_for(axis):
            plane = [i for i in range(3) if i != axis]
            v = g if g in plane else plane[1]
            u = plane[0] if plane[1] == v else plane[1]
            return lambda p: (p[u] / tile + off[0], p[v] / tile + off[1])

        def corner(sx, sy, sz, axis):
            """The corner of the face across `axis` at the box corner (sx, sy, sz): inset by the chamfer in the other two."""
            s = (sx, sy, sz)
            return tuple((hi[i] if s[i] else lo[i]) - (0.0 if i == axis else (c if s[i] else -c)) for i in range(3))

        for axis in range(3):
            a, b = [i for i in range(3) if i != axis]
            uv = uv_for(axis)
            for side in (0, 1):
                n = tuple((1.0 if side else -1.0) if i == axis else 0.0 for i in range(3))
                pts = []
                for sa, sb in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    s = [0, 0, 0]
                    s[axis], s[a], s[b] = side, sa, sb
                    pts.append(corner(*s, axis))
                self.flat(mat, pts, n, uv, color)
        if c <= 0.0:
            return
        for axis in range(3):                                  # the 12 edges run along `axis`
            a, b = [i for i in range(3) if i != axis]
            for sa in (0, 1):
                for sb in (0, 1):
                    ends = []
                    for t in (0, 1):
                        s = [0, 0, 0]
                        s[axis], s[a], s[b] = t, sa, sb
                        ends.append((corner(*s, a), corner(*s, b)))
                    na = tuple((1.0 if sa else -1.0) if i == a else 0.0 for i in range(3))
                    nb = tuple((1.0 if sb else -1.0) if i == b else 0.0 for i in range(3))
                    uv = uv_for(a)
                    pts = [ends[0][0], ends[1][0], ends[1][1], ends[0][1]]
                    self.quad(mat, pts, [na, na, nb, nb], [uv(p) for p in pts], color)
        for sx in (0, 1):
            for sy in (0, 1):
                for sz in (0, 1):
                    pts = [corner(sx, sy, sz, i) for i in range(3)]
                    ns = [tuple((1.0 if (sx, sy, sz)[i] else -1.0) if j == i else 0.0 for j in range(3)) for i in range(3)]
                    self.tri(mat, pts, ns, [uv_for(0)(p) for p in pts], color)

    def lathe(self, mat, profile, centre=(0.0, 0.0), segments=32, sweep=(0.0, 360.0), axis="z", color=(1.0, 1.0, 1.0), tile=WOOD_TILE, base=0.0):
        """A profile [(radius, height)] turned round an axis. Normals are smooth along the profile where it bends softly."""
        ns = []
        for i in range(len(profile) - 1):
            dr, dz = profile[i + 1][0] - profile[i][0], profile[i + 1][1] - profile[i][1]
            n = math.hypot(dr, dz) or 1.0
            ns.append((dz / n, -dr / n))
        run = 0.0
        rmax = max(r for r, _ in profile)

        def at(r, h, ang):
            c, s = math.cos(ang), math.sin(ang)
            if axis == "z":
                return centre[0] + r * c, centre[1] + r * s, base + h
            if axis == "x":
                return base + h, centre[0] + r * c, centre[1] + r * s
            return centre[0] + r * c, base + h, centre[1] + r * s

        def nrm(nr, nh, ang):
            c, s = math.cos(ang), math.sin(ang)
            return (nr * c, nr * s, nh) if axis == "z" else ((nh, nr * c, nr * s) if axis == "x" else (nr * c, nh, nr * s))

        for i in range(len(profile) - 1):
            (r0, h0), (r1, h1) = profile[i], profile[i + 1]
            step = math.hypot(r1 - r0, h1 - h0)
            na = ns[i] if i == 0 or ns[i][0] * ns[i - 1][0] + ns[i][1] * ns[i - 1][1] < 0.6 else unit((ns[i][0] + ns[i - 1][0], ns[i][1] + ns[i - 1][1], 0))[:2]
            nb = ns[i] if i == len(ns) - 1 or ns[i][0] * ns[i + 1][0] + ns[i][1] * ns[i + 1][1] < 0.6 else unit((ns[i][0] + ns[i + 1][0], ns[i][1] + ns[i + 1][1], 0))[:2]
            for k in range(segments):
                a0 = math.radians(sweep[0] + (sweep[1] - sweep[0]) * k / segments)
                a1 = math.radians(sweep[0] + (sweep[1] - sweep[0]) * (k + 1) / segments)
                pts = [at(r0, h0, a0), at(r0, h0, a1), at(r1, h1, a1), at(r1, h1, a0)]
                nn = [nrm(*na, a0), nrm(*na, a1), nrm(*nb, a1), nrm(*nb, a0)]
                uv = [(a0 * rmax / tile, run / tile), (a1 * rmax / tile, run / tile), (a1 * rmax / tile, (run + step) / tile), (a0 * rmax / tile, (run + step) / tile)]
                self.quad(mat, pts, nn, uv, color)
            run += step

    def rod(self, mat, a, b, r, segments=14):
        """A round bar between two points."""
        d = unit(sub(b, a))
        u = unit(cross(d, (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0)))
        v = cross(d, u)
        length = math.sqrt(dot(sub(b, a), sub(b, a)))
        for k in range(segments):
            a0, a1 = 2 * math.pi * k / segments, 2 * math.pi * (k + 1) / segments
            n0 = tuple(math.cos(a0) * u[i] + math.sin(a0) * v[i] for i in range(3))
            n1 = tuple(math.cos(a1) * u[i] + math.sin(a1) * v[i] for i in range(3))
            pts = [tuple(a[i] + r * n0[i] for i in range(3)), tuple(a[i] + r * n1[i] for i in range(3)),
                   tuple(b[i] + r * n1[i] for i in range(3)), tuple(b[i] + r * n0[i] for i in range(3))]
            t0, t1 = a0 * r / WOOD_TILE, a1 * r / WOOD_TILE
            self.quad(mat, pts, [n0, n1, n1, n0], [(t0, 0), (t1, 0), (t1, length / WOOD_TILE), (t0, length / WOOD_TILE)])
            for end, sign in ((a, -1.0), (b, 1.0)):
                n = tuple(sign * x for x in d)
                self.tri(mat, (end, tuple(end[i] + r * n0[i] for i in range(3)), tuple(end[i] + r * n1[i] for i in range(3))), (n, n, n), ((0, 0), (0.01, 0), (0, 0.01)))

    def moulding(self, mat, profile, x0, x1, grain="x"):
        """A profile [(y, z)] extruded along X, listed so that the outside lies to the left of its direction (towards -Y going up)."""
        off = (self.rnd.random(), self.rnd.random())
        run = 0.0
        for (ya, za), (yb, zb) in zip(profile, profile[1:]):
            step = math.hypot(yb - ya, zb - za)
            if step < 1e-6:
                continue
            n = (0.0, -(zb - za) / step, (yb - ya) / step)
            pts = [(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)]
            u = [(run / WOOD_TILE + off[0], x0 / WOOD_TILE + off[1]), (run / WOOD_TILE + off[0], x1 / WOOD_TILE + off[1]),
                 ((run + step) / WOOD_TILE + off[0], x1 / WOOD_TILE + off[1]), ((run + step) / WOOD_TILE + off[0], x0 / WOOD_TILE + off[1])]
            self.quad(mat, pts, [n] * 4, u)
            run += step

    def arch_wall(self, mat, x0, x1, z0, z1, y0, y1, half, sill, spring, cx=0.0, segments=40, reveal=None):
        """A wall from y0 (the room side) to y1 with a round-arched opening: half width, sill height, height where the arch starts."""
        reveal = reveal or mat
        uv = lambda p: (p[0] / 100.0, p[2] / 100.0)
        for y, n in ((y0, (0.0, -1.0, 0.0)), (y1, (0.0, 1.0, 0.0))):
            for a, b in ((x0, cx - half), (cx + half, x1)):
                self.flat(mat, [(a, y, z0), (b, y, z0), (b, y, z1), (a, y, z1)], n, uv)
            self.flat(mat, [(cx - half, y, z0), (cx + half, y, z0), (cx + half, y, sill), (cx - half, y, sill)], n, uv)
            for k in range(segments):
                t0, t1 = math.pi * k / segments, math.pi * (k + 1) / segments
                xa, xb = cx - half * math.cos(t0), cx - half * math.cos(t1)
                za, zb = spring + half * math.sin(t0), spring + half * math.sin(t1)
                self.flat(mat, [(xa, y, za), (xb, y, zb), (xb, y, z1), (xa, y, z1)], n, uv)
        side = lambda p: (p[1] / 100.0, p[2] / 100.0)
        self.flat(reveal, [(cx - half, y0, sill), (cx - half, y1, sill), (cx - half, y1, spring), (cx - half, y0, spring)], (1.0, 0.0, 0.0), side)
        self.flat(reveal, [(cx + half, y0, sill), (cx + half, y1, sill), (cx + half, y1, spring), (cx + half, y0, spring)], (-1.0, 0.0, 0.0), side)
        self.flat(reveal, [(cx - half, y0, sill), (cx + half, y0, sill), (cx + half, y1, sill), (cx - half, y1, sill)], (0.0, 0.0, 1.0), lambda p: (p[0] / 100.0, p[1] / 100.0))
        for k in range(segments):
            t0, t1 = math.pi * k / segments, math.pi * (k + 1) / segments
            p0 = (cx - half * math.cos(t0), spring + half * math.sin(t0))
            p1 = (cx - half * math.cos(t1), spring + half * math.sin(t1))
            n0, n1 = (math.cos(t0), 0.0, -math.sin(t0)), (math.cos(t1), 0.0, -math.sin(t1))
            self.quad(reveal, [(p0[0], y0, p0[1]), (p1[0], y0, p1[1]), (p1[0], y1, p1[1]), (p0[0], y1, p0[1])], [n0, n1, n1, n0],
                      [(half * t0 / 100, 0), (half * t1 / 100, 0), (half * t1 / 100, 0.5), (half * t0 / 100, 0.5)])

    def arch_ring(self, mat, r0, r1, cx, cz, y0, y1, sweep=(0.0, 180.0), segments=40):
        """A flat arch band (radius r0 to r1) standing in the XZ plane, from y0 (front) to y1."""
        for k in range(segments):
            t0, t1 = (math.radians(sweep[0] + (sweep[1] - sweep[0]) * (k + j) / segments) for j in (0, 1))
            d0, d1 = (-math.cos(t0), math.sin(t0)), (-math.cos(t1), math.sin(t1))
            p = lambda r, d, y: (cx + r * d[0], y, cz + r * d[1])
            v0, v1 = r1 * t0 / WOOD_TILE, r1 * t1 / WOOD_TILE
            w = (r1 - r0) / WOOD_TILE
            self.quad(mat, [p(r0, d0, y0), p(r1, d0, y0), p(r1, d1, y0), p(r0, d1, y0)], [(0.0, -1.0, 0.0)] * 4, [(0, v0), (w, v0), (w, v1), (0, v1)])
            self.quad(mat, [p(r0, d0, y1), p(r1, d0, y1), p(r1, d1, y1), p(r0, d1, y1)], [(0.0, 1.0, 0.0)] * 4, [(0, v0), (w, v0), (w, v1), (0, v1)])
            for r, s in ((r0, -1.0), (r1, 1.0)):
                n0, n1 = (s * d0[0], 0.0, s * d0[1]), (s * d1[0], 0.0, s * d1[1])
                h = abs(y1 - y0) / WOOD_TILE
                self.quad(mat, [p(r, d0, y0), p(r, d1, y0), p(r, d1, y1), p(r, d0, y1)], [n0, n1, n1, n0], [(0, v0), (0, v1), (h, v1), (h, v0)])

    def write(self):
        folder = os.path.join(OUT, self.name)
        os.makedirs(folder, exist_ok=True)
        blob, views, accessors, prims, count = b"", [], [], [], 0

        def add(fmt, rows, kind, component, target, limits=False):
            nonlocal blob
            data = b"".join(struct.pack(fmt, *r) for r in rows)
            views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target})
            blob += data + b"\0" * (-len(data) % 4)
            acc = {"bufferView": len(views) - 1, "componentType": component, "count": len(rows), "type": kind}
            if limits:
                acc["min"], acc["max"] = [min(c) for c in zip(*rows)], [max(c) for c in zip(*rows)]
            accessors.append(acc)
            return len(accessors) - 1

        for m, (mat, verts) in enumerate(sorted(self.parts.items())):
            index, unique, order = {}, [], []
            for p, n, uv, color in verts:
                k = (tuple(round(x, 4) for x in p), tuple(round(x, 4) for x in n), tuple(round(x, 5) for x in uv), color)
                if k not in index:
                    index[k] = len(unique)
                    unique.append(k)
                order.append(index[k])
            pos = [(p[0] / 100.0, p[2] / 100.0, p[1] / 100.0) for p, _, _, _ in unique]
            nor = [unit((n[0], n[2], n[1])) for _, n, _, _ in unique]
            prims.append({"material": m, "attributes": {
                "POSITION": add("<3f", pos, "VEC3", 5126, 34962, True), "NORMAL": add("<3f", nor, "VEC3", 5126, 34962),
                "TEXCOORD_0": add("<2f", [uv for _, _, uv, _ in unique], "VEC2", 5126, 34962),
                "COLOR_0": add("<4f", [(*c, 1.0) for _, _, _, c in unique], "VEC4", 5126, 34962)},
                "indices": add("<I", [(i,) for i in order], "SCALAR", 5125, 34963)})
            count += len(order) // 3
        doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": self.name}],
               "meshes": [{"name": self.name, "primitives": prims}],
               "materials": [{"name": mat, "pbrMetallicRoughness": {"baseColorFactor": [0.5, 0.5, 0.5, 1.0]}} for mat in sorted(self.parts)],
               "buffers": [{"uri": self.name + ".bin", "byteLength": len(blob)}], "bufferViews": views, "accessors": accessors}
        with open(os.path.join(folder, self.name + ".bin"), "wb") as f:
            f.write(blob)
        with open(os.path.join(folder, self.name + ".gltf"), "w", encoding="utf-8") as f:
            json.dump(doc, f)
        print(f"{self.name}: {count} triangles, {sorted(self.parts)}")


# --- The hall ---------------------------------------------------------------------------------------------------------------------
def shelf_bay():
    """One bay of bookcase. The front edge is y = 0, the wall is behind it (+y); x = 0 is the middle of the bay."""
    m = Mesh("shelf_bay", 3)
    half, open_ = L.BAY / 2, L.HALF_OPEN
    top = L.ROW_Z + L.ROWS * L.ROW_H
    m.box("wood", -open_, open_, 3.0, 40.0, 0.0, L.ROW_Z - L.LIP, "x")
    m.box("wood", -half, half, -4.0, 4.0, 0.0, 12.0, "x", 0.8)
    for s in (-1, 1):                                          # half a pilaster at each end: two bays make a whole one
        a, b = sorted((s * open_, s * half))
        m.box("wood", a, b, -3.0, L.DEPTH, 0.0, top, "z", 0.5)
        a, b = sorted((s * (open_ + 4.0), s * (half - 0.0)))
        m.box("wood", a, b, -5.5, -3.0, 34.0, top - 24.0, "z", 0.9)
        a, b = sorted((s * (half - 7.0), s * half))
        m.box("wood", a, b, -7.0, -5.5, 40.0, top - 30.0, "z", 0.7)
        a, b = sorted((s * (open_ - 1.0), s * half))
        m.box("wood", a, b, -8.5, 0.0, 0.0, 30.0, "z", 1.2)
        m.box("wood", a, b, -6.5, 0.0, 30.0, 34.0, "x", 1.2)
        m.box("wood", a, b, -7.0, 0.0, top - 24.0, top - 20.0, "x", 1.4)
        m.box("wood", a, b, -9.5, 0.0, top - 12.0, top, "x", 1.4)
    plank = 2.0 * open_ / 12
    for k in range(12):
        m.box("wood_dark", -open_ + k * plank, -open_ + (k + 1) * plank, L.DEPTH - 2.0, L.DEPTH, 14.0, top + 2.0, "z", 0.4)
    for r in range(L.ROWS):
        z = L.ROW_Z + r * L.ROW_H
        m.box("wood", -open_ - 0.5, open_ + 0.5, 0.0, L.DEPTH, z - L.LIP, z, "x", 0.7)
        for c in range(L.COLS):                                # a brass holder round every card
            x = -open_ + L.SLOT_W * (c + 0.5)
            w, h, zc = L.CARD_W / 2, L.CARD_H / 2, z - L.LIP / 2
            for a, b, za, zb in ((-w - 0.7, w + 0.7, h, h + 0.6), (-w - 0.7, w + 0.7, -h - 0.6, -h), (-w - 0.7, -w, -h, h), (w, w + 0.7, -h, h)):
                m.box("brass", x + a, x + b, -0.75, 0.05, zc + za, zc + zb, "x", 0.15)
    m.box("wood", -half, half, -6.0, L.DEPTH, top, top + 16.0, "x", 0.6)
    z = top + 16.0
    m.moulding("wood", [(-6.0, z), (-8.0, z + 1.0), (-8.0, z + 3.0), (-11.0, z + 5.5), (-15.5, z + 8.0), (-18.5, z + 11.0), (-19.5, z + 14.0),
                        (-22.0, z + 14.8), (-22.0, L.SHELF_TOP - 1.0), (-21.0, L.SHELF_TOP), (50.0, L.SHELF_TOP)], -half, half)
    for k in range(20):                                       # dentils under the cornice
        x = -half + L.BAY * (k + 0.5) / 20
        m.box("wood", x - 4.0, x + 4.0, -12.5, -6.0, z - 6.5, z - 0.5, "z", 0.4)
    m.rod("brass", (-half, -15.0, top - 6.0), (half, -15.0, top - 6.0), 1.5)       # the ladder's rail
    m.rod("brass", (-half, -15.0, top - 6.0), (-half, -5.0, top - 6.0), 1.0)
    m.box("shell", -half, half, 48.0, 70.0, -10.0, L.SHELF_TOP, "x", 0.0)
    m.write()


def window_bay():
    """The wall above one bookcase, with its arched window. y = 0 is the room side."""
    m = Mesh("window_bay", 4)
    half, w, sill, spring = L.BAY / 2, 80.0, 428.0, 636.0
    m.arch_wall("plaster", -half, half, L.SHELF_TOP - 20.0, L.SPRING + 10.0, 0.0, 46.0, w, sill, spring, reveal="white")
    m.arch_ring("white", w + 1.0, w + 15.0, 0.0, spring, -4.0, 1.0)
    m.arch_ring("white", w + 11.0, w + 17.0, 0.0, spring, -6.5, 1.0)
    for s in (-1, 1):
        a, b = sorted((s * (w + 1.0), s * (w + 15.0)))
        m.box("white", a, b, -4.0, 1.0, sill, spring, "z", 0.5)
        a, b = sorted((s * (half - 15.0), s * half))          # half a pilaster
        m.box("white", a, b, -7.0, 1.0, L.SHELF_TOP, L.SPRING - 34.0, "z", 0.6)
        a, b = sorted((s * (half - 19.0), s * half))
        m.box("white", a, b, -11.0, 1.0, L.SPRING - 40.0, L.SPRING - 26.0, "z", 1.5)
        m.box("white", a, b, -10.0, 1.0, L.SHELF_TOP, L.SHELF_TOP + 26.0, "z", 1.5)
    m.box("white", -w - 22.0, w + 22.0, -9.0, 46.0, sill - 8.0, sill, "x", 1.2)
    m.box("white", -9.0, 9.0, -9.0, 1.0, spring + w - 2.0, spring + w + 24.0, "z", 1.5)            # the keystone
    z = L.SPRING - 26.0
    m.moulding("white", [(1.0, z), (-9.0, z), (-9.0, z + 5.0), (-12.0, z + 8.0), (-17.0, z + 12.0), (-20.0, z + 17.0), (-24.0, z + 18.0),
                         (-24.0, z + 24.0), (-22.0, z + 26.0), (1.0, z + 26.0)], -half, half)
    glazing(m, 0.0, w, sill, spring, 26.0, 2, 4)
    m.write()


def glazing(m, cx, w, sill, spring, y, uprights, rows):
    """A window's frame: outer frame, glazing bars and the fan in its arch (open panes: nothing to reflect or refract)."""
    f, d = 6.0, 7.0
    m.arch_ring("frame", w - f, w + 0.5, cx, spring, y, y + d)
    for s in (-1, 1):
        a, b = sorted((cx + s * (w - f), cx + s * (w + 0.5)))
        m.box("frame", a, b, y, y + d, sill, spring, "z", 0.6)
    m.box("frame", cx - w, cx + w, y - 1.0, y + d + 1.0, sill - 0.5, sill + f + 1.0, "x", 0.6)
    m.box("frame", cx - w, cx + w, y, y + d, spring - 3.5, spring + 3.5, "x", 0.6)
    for k in range(1, uprights + 1):
        x = cx - w + 2.0 * w * k / (uprights + 1)
        m.box("frame", x - 1.8, x + 1.8, y + 1.0, y + d - 1.0, sill, spring, "z", 0.5)
    for k in range(1, rows):
        z = sill + (spring - sill) * k / rows
        m.box("frame", cx - w, cx + w, y + 1.4, y + d - 1.4, z - 1.4, z + 1.4, "x", 0.5)
    m.arch_ring("frame", 0.36 * w, 0.36 * w + 3.0, cx, spring, y + 1.0, y + d - 1.0, segments=24)
    for k in range(1, 6):
        t = math.pi * k / 6
        a, b = 0.36 * w, w - 2.0
        m.rod("frame", (cx - a * math.cos(t), y + d / 2, spring + a * math.sin(t)), (cx - b * math.cos(t), y + d / 2, spring + b * math.sin(t)), 1.6, 8)


def vault():
    """One bay of the barrel vault: plaster shell, an oak rib at each end (half of it here) and oak purlins between them."""
    m = Mesh("vault", 5)
    a, b, n, half = L.WALL + 1.0, L.RISE, 56, L.BAY / 2

    def ring(scale_in, t):                                     # a point of the ellipse, moved inwards along its normal
        y, z = -a * math.cos(t), b * math.sin(t)
        nn = unit((0.0, y / (a * a), z / (b * b)))
        return y - scale_in * nn[1], L.SPRING + z - scale_in * nn[2], nn

    def strip(mat, x0, x1, depth, inside=True, t0=0.0, t1=math.pi, steps=n, tile=100.0):
        off = m.rnd.random()
        for k in range(steps):
            u0, u1 = t0 + (t1 - t0) * k / steps, t0 + (t1 - t0) * (k + 1) / steps
            (ya, za, na), (yb, zb, nb) = ring(depth, u0), ring(depth, u1)
            s = -1.0 if inside else 1.0
            n0, n1 = tuple(s * x for x in na), tuple(s * x for x in nb)
            v0, v1 = a * u0 / tile + off, a * u1 / tile + off
            m.quad(mat, [(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)], [n0, n0, n1, n1], [(x0 / tile, v0), (x1 / tile, v0), (x1 / tile, v1), (x0 / tile, v1)])

    def side(mat, x, sign, d0, d1):
        for k in range(n):
            u0, u1 = math.pi * k / n, math.pi * (k + 1) / n
            p = [ring(d0, u0), ring(d1, u0), ring(d1, u1), ring(d0, u1)]
            m.quad(mat, [(x, q[0], q[1]) for q in p], [(sign, 0.0, 0.0)] * 4,
                   [(d0 / WOOD_TILE, a * u0 / WOOD_TILE), (d1 / WOOD_TILE, a * u0 / WOOD_TILE), (d1 / WOOD_TILE, a * u1 / WOOD_TILE), (d0 / WOOD_TILE, a * u1 / WOOD_TILE)])

    strip("vault_plaster", -half, half, 0.0)
    strip("shell", -half, half, -26.0, inside=False)
    for s in (-1, 1):
        x0, x1 = sorted((s * (half - 16.0), s * half))
        strip("wood", x0, x1, 18.0, tile=WOOD_TILE)
        side("wood", s * (half - 16.0), -s, 0.0, 18.0)
        x0, x1 = sorted((s * (half - 9.0), s * half))
        strip("wood", x0, x1, 23.0, tile=WOOD_TILE)
        side("wood", s * (half - 9.0), -s, 18.0, 23.0)
    for k in range(1, 12):
        t = math.pi * k / 12
        w = 0.0095 if k != 6 else 0.016
        d = 9.0 if k != 6 else 13.0
        strip("wood", -half + 16.0, half - 16.0, d, t0=t - w, t1=t + w, steps=1, tile=WOOD_TILE)
        for u, sg in ((t - w, 1.0), (t + w, -1.0)):
            (ya, za, nn), (yb, zb, _) = ring(0.0, u), ring(d, u)
            tangent = unit((0.0, nn[2], -nn[1]))
            nrm = tuple(sg * x for x in tangent)
            m.quad("wood", [(-half + 16.0, ya, za), (half - 16.0, ya, za), (half - 16.0, yb, zb), (-half + 16.0, yb, zb)],
                   [nrm if dot(nrm, (0.0, ring(0.0, u - sg * 0.01)[0] - ya, ring(0.0, u - sg * 0.01)[1] - za)) > 0 else tuple(-x for x in nrm)] * 4,
                   [(0, -half / WOOD_TILE), (0, half / WOOD_TILE), (d / WOOD_TILE, half / WOOD_TILE), (d / WOOD_TILE, -half / WOOD_TILE)])
    m.write()


def panelling(m, x0, x1, top, y, count):
    """Raised-and-fielded oak panels from the floor to `top`; the wall is behind y = 0."""
    m.box("wood", x0, x1, y, 1.0, 0.0, top, "z", 0.0)
    m.box("wood", x0, x1, y - 6.0, y, 0.0, 22.0, "x", 1.2)
    m.moulding("wood", [(y, top - 14.0), (y - 3.0, top - 13.0), (y - 3.0, top - 8.0), (y - 8.0, top - 4.0), (y - 11.0, top), (1.0, top)], x0, x1)
    w = (x1 - x0) / count
    for k in range(count + 1):
        x = x0 + k * w
        m.box("wood", max(x0, x - 7.0), min(x1, x + 7.0), y - 3.0, y, 22.0, top - 14.0, "z", 0.8)
    for za, zb in ((22.0, 34.0), (0.36 * top, 0.36 * top + 12.0), (top - 26.0, top - 14.0)):
        m.box("wood", x0, x1, y - 2.8, y, za, zb, "x", 0.8)
    for k in range(count):
        a, b = x0 + k * w + 7.0, x0 + (k + 1) * w - 7.0
        for za, zb in ((34.0, 0.36 * top), (0.36 * top + 12.0, top - 26.0)):
            m.box("wood", a + 6.0, b - 6.0, y - 2.2, y, za + 6.0, zb - 6.0, "z", 2.0)


def end_walls():
    """East: the great window over the panelling. West: the door. Both are modelled facing -y (the scene turns them)."""
    m = Mesh("wall_east", 6)
    w = L.WALL + 60.0
    m.arch_wall("plaster", -w, w, -10.0, 1240.0, 0.0, 60.0, 210.0, 335.0, 690.0, reveal="white", segments=64)
    m.arch_ring("white", 211.0, 238.0, 0.0, 690.0, -6.0, 1.0, segments=64)
    m.arch_ring("white", 232.0, 243.0, 0.0, 690.0, -10.0, 1.0, segments=64)
    for s in (-1, 1):
        a, b = sorted((s * 211.0, s * 238.0))
        m.box("white", a, b, -6.0, 1.0, 335.0, 690.0, "z", 0.8)
    m.box("white", -250.0, 250.0, -14.0, 60.0, 322.0, 335.0, "x", 2.0)
    m.box("white", -15.0, 15.0, -14.0, 1.0, 896.0, 940.0, "z", 2.0)
    glazing(m, 0.0, 210.0, 335.0, 690.0, 30.0, 5, 5)
    panelling(m, -w, w, 300.0, -4.0, 9)
    m.write()

    m = Mesh("wall_west", 7)
    m.arch_wall("plaster", -w, w, -10.0, 1240.0, 0.0, 60.0, 130.0, 560.0, 760.0, reveal="white", segments=48)
    m.arch_ring("white", 131.0, 150.0, 0.0, 760.0, -6.0, 1.0, segments=48)
    for s in (-1, 1):
        a, b = sorted((s * 131.0, s * 150.0))
        m.box("white", a, b, -6.0, 1.0, 560.0, 760.0, "z", 0.8)
    m.box("white", -160.0, 160.0, -10.0, 60.0, 548.0, 560.0, "x", 2.0)
    glazing(m, 0.0, 130.0, 560.0, 760.0, 30.0, 3, 4)
    panelling(m, -w, -170.0, 300.0, -4.0, 4)
    panelling(m, 170.0, w, 300.0, -4.0, 4)
    for s in (-1, 1):                                         # the door: two leaves of four panels in a carved frame
        a, b = sorted((s * 1.0, s * 118.0))
        m.box("wood", a, b, -6.0, 2.0, 1.0, 330.0, "z", 1.0)
        for za, zb in ((22.0, 80.0), (92.0, 175.0), (187.0, 270.0), (282.0, 314.0)):
            c, d = sorted((s * 14.0, s * 104.0))
            m.box("wood", c, d, -9.5, -6.0, za, zb, "z", 2.4)
        a, b = sorted((s * 119.0, s * 170.0))
        m.box("wood", a, b, -16.0, 2.0, 0.0, 352.0, "z", 2.0)
        a, b = sorted((s * 128.0, s * 160.0))
        m.box("wood", a, b, -20.0, -16.0, 36.0, 330.0, "z", 1.5)
        m.lathe("brass", [(0.0, 0.0), (3.2, 0.5), (4.6, 3.0), (3.8, 5.5), (1.6, 6.5), (1.6, 9.0), (4.0, 10.0)], (s * 8.0, 128.0), 20, axis="y", base=-19.0)
    m.box("wood", -170.0, 170.0, -18.0, 2.0, 331.0, 366.0, "x", 1.5)
    m.moulding("wood", [(-18.0, 366.0), (-22.0, 369.0), (-28.0, 376.0), (-34.0, 380.0), (-34.0, 388.0), (2.0, 388.0)], -186.0, 186.0)
    m.box("wood", -186.0, 186.0, -33.5, 2.0, 366.5, 387.5, "x", 0.0)
    m.write()


def table():
    m = Mesh("table", 8)
    x, y, z = 150.0, 58.0, 78.0
    m.box("wood", -x, x, -y, y, z - 5.0, z, "x", 1.1)
    m.box("wood", -x + 1.5, x - 1.5, -y + 1.5, y - 1.5, z - 7.0, z - 5.0, "x", 0.9)
    m.box("leather", -x + 13.0, x - 13.0, -y + 13.0, y - 13.0, z - 0.5, z + 0.12, "x", 0.1, tile=60.0)
    for (a, b, c, d) in ((-x + 11.6, x - 11.6, -y + 11.6, -y + 12.4), (-x + 11.6, x - 11.6, y - 12.4, y - 11.6),
                         (-x + 11.6, -x + 12.4, -y + 11.6, y - 11.6), (x - 12.4, x - 11.6, -y + 11.6, y - 11.6)):
        m.box("brass", a, b, c, d, z - 0.5, z + 0.1, "x", 0.0)
    m.box("wood", -x + 10, x - 10, -y + 9, -y + 12, z - 20.0, z - 7.0, "x", 0.6)
    m.box("wood", -x + 10, x - 10, y - 12, y - 9, z - 20.0, z - 7.0, "x", 0.6)
    m.box("wood", -x + 9, -x + 12, -y + 10, y - 10, z - 20.0, z - 7.0, "y", 0.6)
    m.box("wood", x - 12, x - 9, -y + 10, y - 10, z - 20.0, z - 7.0, "y", 0.6)
    for s in (-1, 1):
        for k in (-1, 0, 1):
            m.box("wood", k * 88.0 - 34.0, k * 88.0 + 34.0, s * (y - 8.0) - 1.0, s * (y - 8.0) + 1.0, z - 18.0, z - 9.0, "x", 0.8)
            m.lathe("brass", [(1.7, 0.0), (1.7, 1.2), (0.0, 1.8)] if s > 0 else [(0.0, -1.8), (1.7, -1.2), (1.7, 0.0)], (k * 88.0, z - 13.5), 16, axis="y", base=s * (y - 7.0))
    leg = [(3.6, 0.0), (4.4, 1.0), (4.4, 4.0), (3.0, 6.0), (3.4, 8.0), (4.8, 14.0), (5.3, 22.0), (4.8, 32.0), (3.4, 42.0), (2.9, 45.0), (4.6, 46.5), (4.6, 48.5), (3.2, 50.0), (4.8, 52.0), (4.8, 54.0)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.lathe("wood", leg, (sx * (x - 12.0), sy * (y - 12.0)), 28)
            m.box("wood", sx * (x - 12.0) - 5.2, sx * (x - 12.0) + 5.2, sy * (y - 12.0) - 5.2, sy * (y - 12.0) + 5.2, 53.5, z - 7.0, "z", 0.6)
    m.write()


def lamp():
    """A banker's lamp: brass foot, stem and yoke, green glass shade (white inside) and a bulb. Its length runs along x."""
    m = Mesh("lamp", 9)
    m.lathe("brass", [(9.6, 0.0), (9.6, 0.8), (9.0, 1.3), (8.2, 1.5), (7.9, 2.1), (5.4, 2.8), (2.6, 3.8), (1.5, 5.2), (1.9, 6.0), (1.1, 7.0),
                      (0.85, 9.0), (0.85, 28.0), (1.5, 28.8), (1.5, 30.0), (0.8, 30.8), (0.8, 36.5), (1.3, 37.0), (1.0, 38.4), (0.0, 38.9)], segments=40)
    r, z, half = 8.6, 28.6, 13.0
    m.rod("brass", (-half - 0.5, 0.0, z + 1.0), (half + 0.5, 0.0, z + 1.0), 0.45)
    for mat, rr, flip in (("shade", r, 1.0), ("shade_inside", r - 0.35, -1.0)):
        seg = 30
        for k in range(seg):
            t0, t1 = math.radians(8.0 + 164.0 * k / seg), math.radians(8.0 + 164.0 * (k + 1) / seg)
            p = lambda x, t: (x, -rr * math.cos(t), z + rr * 0.98 * math.sin(t))
            n0, n1 = (0.0, -flip * math.cos(t0), flip * math.sin(t0)), (0.0, -flip * math.cos(t1), flip * math.sin(t1))
            m.quad(mat, [p(-half, t0), p(half, t0), p(half, t1), p(-half, t1)], [n0, n0, n1, n1], [(0, k / seg), (1, k / seg), (1, (k + 1) / seg), (0, (k + 1) / seg)])
            for s in (-1, 1):                                  # rounded ends
                for j in range(8):
                    a0, a1 = math.pi / 2 * j / 8, math.pi / 2 * (j + 1) / 8
                    q = lambda a, t: (s * (half + 4.2 * math.sin(a)), -rr * math.cos(a) * math.cos(t), z + rr * 0.98 * math.cos(a) * math.sin(t))
                    nn = lambda a, t: tuple(flip * v for v in unit((s * 2.0 * math.sin(a), -math.cos(a) * math.cos(t), math.cos(a) * math.sin(t))))
                    m.quad(mat, [q(a0, t0), q(a1, t0), q(a1, t1), q(a0, t1)], [nn(a0, t0), nn(a1, t0), nn(a1, t1), nn(a0, t1)], [(0, 0), (0, 1), (1, 1), (1, 0)])
    m.lathe("bulb", [(0.0, -8.0), (1.5, -7.0), (1.7, 0.0), (1.5, 7.0), (0.0, 8.0)], (0.0, z + 3.2), 16, axis="x")
    m.rod("brass", (6.5, 5.0, z + 1.0), (6.5, 5.0, z - 7.0), 0.12, 6)
    m.lathe("brass", [(0.0, -1.0), (0.5, -0.5), (0.5, 0.3), (0.0, 0.9)], (6.5, 5.0), 10, base=z - 7.6)
    m.write()


def ladder():
    """A library ladder; x is its width, it leans towards +y. The scene hangs it on the brass rail."""
    m = Mesh("ladder", 10)
    height, lean = 335.0, 72.0
    at = lambda z: lean * z / height
    for s in (-1, 1):
        steps = 12
        for k in range(steps):
            z0, z1 = height * k / steps, height * (k + 1) / steps
            x0, x1 = sorted((s * 22.0, s * 25.5))
            y0, y1 = at(z0), at(z1)
            v = lambda p: (p[1] / WOOD_TILE, p[2] / WOOD_TILE)
            for x, n in ((x0, (-1.0, 0.0, 0.0)), (x1, (1.0, 0.0, 0.0))):
                m.flat("wood", [(x, y0 - 5, z0), (x, y0 + 5, z0), (x, y1 + 5, z1), (x, y1 - 5, z1)], n, v)
            nn = unit((0.0, -height, lean))
            u = lambda p: (p[0] / WOOD_TILE, p[2] / WOOD_TILE)
            m.flat("wood", [(x0, y0 - 5, z0), (x1, y0 - 5, z0), (x1, y1 - 5, z1), (x0, y1 - 5, z1)], nn, u)
            m.flat("wood", [(x0, y0 + 5, z0), (x1, y0 + 5, z0), (x1, y1 + 5, z1), (x0, y1 + 5, z1)], tuple(-c for c in nn), u)
        m.lathe("brass", [(0.0, -1.6), (4.5, -1.6), (5.0, 0.0), (4.5, 1.6), (0.0, 1.6)], (at(0) + 0.0, 5.0), 24, axis="x", base=s * 28.0)
        m.rod("brass", (s * 23.7, at(height) - 3.0, height - 4.0), (s * 23.7, at(height) - 3.0, height + 8.0), 1.1)
    for k in range(1, 11):
        z = height * k / 11.0 - 6.0
        m.box("wood", -22.5, 22.5, at(z) - 7.0, at(z) + 6.5, z - 1.5, z + 1.5, "x", 0.6)
    m.write()


def runner():
    """The carpet down the nave: 1 cm thick, UV 0 to 1 over its whole length and width."""
    m = Mesh("runner", 11)
    x, y = L.HX - 130.0, 105.0
    m.flat("carpet", [(-x, -y, 1.1), (x, -y, 1.1), (x, y, 1.1), (-x, y, 1.1)], (0.0, 0.0, 1.0), lambda p: ((p[0] + x) / (2 * x), (p[1] + y) / (2 * y)))
    for a, b, n in (((-x, -y), (x, -y), (0.0, -1.0, 0.0)), ((-x, y), (x, y), (0.0, 1.0, 0.0)), ((-x, -y), (-x, y), (-1.0, 0.0, 0.0)), ((x, -y), (x, y), (1.0, 0.0, 0.0))):
        m.flat("carpet", [(*a, 0.0), (*b, 0.0), (*b, 1.1), (*a, 1.1)], n, lambda p: (0.001, 0.001))
    m.write()


def card():
    m = Mesh("card", 12)
    w, h = L.CARD_W / 2, L.CARD_H / 2
    m.quad("card", [(-w, 0.0, -h), (w, 0.0, -h), (w, 0.0, h), (-w, 0.0, h)], [(0.0, -1.0, 0.0)] * 4, [(1.0, 1.0), (0.0, 1.0), (0.0, 0.0), (1.0, 0.0)])     # seen from -y, Unreal's +x points left
    m.write()


def ledger():
    """A big open book on a low stand: the "dictionary" the shelves refer to. The pages carry their own texture (UV 0 to 1)."""
    m = Mesh("ledger", 13)
    w, d = 34.0, 46.0
    curve = lambda t: 0.8 + 4.6 * math.sin(math.pi * min(1.0, 0.10 + 0.9 * t) ** 0.62) * (1.0 - 0.45 * t)
    n = 24
    for s in (-1, 1):
        for k in range(n):
            t0, t1 = k / n, (k + 1) / n
            x0, x1, z0, z1 = s * w * t0, s * w * t1, curve(t0), curve(t1)
            nn = unit((-(z1 - z0) * s, 0.0, abs(x1 - x0)))
            u = (lambda t: 0.5 - 0.5 * t) if s > 0 else (lambda t: 0.5 + 0.5 * t)
            m.quad("page", [(x0, -d / 2, z0), (x1, -d / 2, z1), (x1, d / 2, z1), (x0, d / 2, z0)], [nn] * 4, [(u(t0), 1.0), (u(t1), 1.0), (u(t1), 0.0), (u(t0), 0.0)])
            for y, ny in ((-d / 2, -1.0), (d / 2, 1.0)):
                m.quad("paper", [(x0, y, 0.4), (x1, y, 0.4), (x1, y, z1), (x0, y, z0)], [(0.0, ny, 0.0)] * 4, [(0, 0), (0.1, 0), (0.1, 0.1), (0, 0.1)])
        a, b = sorted((s * w, s * w * 0.999))
        m.quad("paper", [(s * w, -d / 2, 0.4), (s * w, d / 2, 0.4), (s * w, d / 2, curve(1.0)), (s * w, -d / 2, curve(1.0))], [(float(s), 0.0, 0.0)] * 4, [(0, 0), (1, 0), (1, 0.1), (0, 0.1)])
    m.box("leather", -w - 1.4, w + 1.4, -d / 2 - 1.2, d / 2 + 1.2, -0.3, 0.5, "x", 0.25, tile=60.0)
    m.write()


# --- Books ------------------------------------------------------------------------------------------------------------------------
def book(m, x0, thick, height, depth, color, place=None, bands=5, label=True):
    """One old leather-bound book standing on z = 0 with its spine at y = 1 towards -y. `place` moves every point (leaning, lying)."""
    place = place or (lambda p: p)
    origin = place((0.0, 0.0, 0.0))
    turn = lambda n: unit(sub(place(n), origin))
    cx, half, y0, bulge = x0 + thick / 2, thick / 2, 1.0 + 0.24 * thick, 0.24 * thick
    seg = 10

    def arc(z0, z1, out, mat, lid=True):
        pts = []
        for k in range(seg + 1):
            t = -1.0 + 2.0 * k / seg
            ang = t * math.radians(68)
            pts.append(((cx + (half + out) * math.sin(ang) / math.sin(math.radians(68)), y0 - (bulge + out) * (math.cos(ang) - math.cos(math.radians(68))) / (1.0 - math.cos(math.radians(68)))),
                        unit((math.sin(ang) * 0.9, -math.cos(ang), 0.0))))
        for (pa, na), (pb, nb) in zip(pts, pts[1:]):
            q = [(pa[0], pa[1], z0), (pb[0], pb[1], z0), (pb[0], pb[1], z1), (pa[0], pa[1], z1)]
            m.quad(mat, [place(p) for p in q], [turn(na), turn(nb), turn(nb), turn(na)], [(p[0] / 40.0, p[2] / 40.0) for p in q], color)
            if lid:
                for z, nz in ((z0, -1.0), (z1, 1.0)):
                    q = [(pa[0], pa[1], z), (pb[0], pb[1], z), (pb[0], y0 + 0.5, z), (pa[0], y0 + 0.5, z)]
                    m.quad(mat, [place(p) for p in q], [turn((0.0, 0.0, nz))] * 4, [(p[0] / 40.0, p[1] / 40.0) for p in q], color)

    def slab(mat, a, b, c, d, z0, z1):
        for axis in range(3):
            lo, hi = (a, c, z0), (b, d, z1)
            i, j = [k for k in range(3) if k != axis]
            for v, s in ((lo[axis], -1.0), (hi[axis], 1.0)):
                q = []
                for p, r in ((lo[i], lo[j]), (hi[i], lo[j]), (hi[i], hi[j]), (lo[i], hi[j])):
                    pt = [0.0, 0.0, 0.0]
                    pt[axis], pt[i], pt[j] = v, p, r
                    q.append(tuple(pt))
                n = [0.0, 0.0, 0.0]
                n[axis] = s
                m.quad(mat, [place(p) for p in q], [turn(tuple(n))] * 4, [((p[0] + p[1]) / 40.0, p[2] / 40.0) for p in q], color)

    arc(0.0, height, 0.0, "cover")
    slab("cover", x0, x0 + 0.32, y0, y0 + depth, 0.0, height)
    slab("cover", x0 + thick - 0.32, x0 + thick, y0, y0 + depth, 0.0, height)
    slab("paper", x0 + 0.32, x0 + thick - 0.32, y0 + 0.2, y0 + depth - 0.5, 0.35, height - 0.45)
    if bands:
        zs = [height * (0.10 + 0.78 * k / (bands - 1)) for k in range(bands)]
        for z in zs:
            arc(z - 0.42, z + 0.42, 0.22, "cover")
            for o in (-0.95, 0.80):
                arc(z + o, z + o + 0.15, 0.05, "gilt", False)
        if label:
            arc(zs[-2] + 1.2, zs[-1] - 1.2, 0.045, "label", False)
            mid = (zs[-2] + zs[-1]) / 2
            for o, w in ((1.1, 0.35), (0.2, 0.35), (-0.9, 0.22)):
                arc(mid + o, mid + o + w, 0.075, "gilt", False)
    for o in (0.5, height - 0.8):
        arc(o, o + 0.22, 0.05, "gilt", False)


def book_rows():
    """Twelve different slots full of books: matched sets, mixed rows, rows that lean, and rows with a lying stack."""
    width = L.SLOT_W - 3.2
    for v in range(12):
        m = Mesh(f"books_{v:02d}", 100 + v)
        r = m.rnd
        x = -width / 2 + r.uniform(0.0, 0.8)
        kind = ("set", "mixed", "mixed", "lean", "stack", "set")[v % 6]
        if kind == "set":
            t, h, d, c = r.uniform(3.6, 5.0), r.uniform(26.0, 34.0), r.uniform(19.0, 25.0), (r.random(), r.random(), 0.5)
            count = int((width - 0.6) // (t + 0.12))
            for k in range(count):
                book(m, x, t, h, d, (c[0], c[1] + 0.03 * r.random(), r.random()), bands=5)
                x += t + 0.12
        else:
            limit = width / 2 - (17.5 if kind == "stack" else (9.5 if kind == "lean" else 0.3))
            while True:
                t = r.choice((2.4, 3.0, 3.6, 4.4, 5.4)) * r.uniform(0.92, 1.1)
                if x + t > limit:
                    break
                book(m, x, t, r.uniform(21.0, 36.0), r.uniform(17.0, 26.0), (r.random(), r.random(), r.random()), bands=r.choice((4, 5, 5, 0)), label=r.random() < 0.7)
                x += t + 0.15
            if kind == "lean":
                t, h, a = 3.4, 27.0, math.radians(13.0)
                px = x + 0.4 + h * math.sin(a)
                move = lambda p, px=px, a=a: (px + p[0] * math.cos(a) - p[2] * math.sin(a), p[1], p[0] * math.sin(a) + p[2] * math.cos(a))
                book(m, 0.0, t, h, 21.0, (r.random(), r.random(), r.random()), move)
            if kind == "stack":
                z = 0.0
                for k in range(3):
                    t, h = r.uniform(2.8, 4.6), r.uniform(21.0, 24.0)
                    left = width / 2 - 0.5 - 16.5 + r.uniform(-0.4, 0.4)
                    # Lying on its side, fore-edge to the wall, spine to the room: thickness goes up, height goes along x.
                    move = lambda p, z=z, left=left, s=16.5 / h: (left + p[2] * s, p[1], z + p[0])
                    book(m, 0.0, t, h, 23.0, (r.random(), r.random(), r.random()), move)
                    z += t + 0.05
        m.write()


if __name__ == "__main__":
    shelf_bay()
    window_bay()
    vault()
    end_walls()
    table()
    lamp()
    ladder()
    runner()
    card()
    ledger()
    book_rows()
