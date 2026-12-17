"""Shaded picture of build123d shapes without a CAD program or a graphics card.

    from render3d import render
    render([(shape, (r, g, b)), ...], "view.png", view=(-1, -1.2, 0.9))

`view` points from the model towards the camera. The projection is parallel, so lengths can be
compared across the picture. Each shape is turned into triangles and drawn into a depth buffer
with numpy; edges are darkened where depth or surface direction jumps. It is slow (seconds per
view) and plain, and it needs nothing beyond what build123d already installs.
"""
import weakref

import numpy as np
from PIL import Image

LIGHT = np.array([-0.35, -0.55, 0.75])
BACKGROUND = (255, 255, 255)
_MESH_CACHE = weakref.WeakKeyDictionary()


def _unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.linalg.norm(v)


def _triangles(shape, tolerance=0.05, angular_tolerance=0.4):
    """Triangles of a shape as an (n, 3, 3) array, wound so that the normal points out of the solid.

    build123d's own tessellate() stops at a face the mesher left empty; this skips such a face.
    Results are cached per shape object so multiple views reuse the same mesh.
    """
    cached = _MESH_CACHE.get(shape)
    if cached is not None:
        return cached
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location

    BRepMesh_IncrementalMesh(shape.wrapped, tolerance, True, angular_tolerance, True)
    out = []
    for face in shape.faces():
        location = TopLoc_Location()
        poly = BRep_Tool.Triangulation_s(face.wrapped, location)
        if poly is None:
            continue
        trsf = location.Transformation()
        n_nodes = poly.NbNodes()
        nodes = np.empty((n_nodes, 3), dtype=float)
        for i in range(1, n_nodes + 1):
            p = poly.Node(i).Transformed(trsf)
            nodes[i - 1] = (p.X(), p.Y(), p.Z())
        n_tris = poly.NbTriangles()
        index = np.array([poly.Triangle(i).Get() for i in range(1, n_tris + 1)], dtype=np.int32) - 1
        if face.wrapped.Orientation() == TopAbs_REVERSED:
            index = index[:, ::-1]
        out.append(nodes[index])
    tris = np.concatenate(out) if out else np.empty((0, 3, 3))
    try:
        _MESH_CACHE[shape] = tris
    except TypeError:
        pass
    return tris


def cut(items, keep):
    """Clip `items` [(shape, colour), ...] to the box `keep`, skipping boolean ops where bounding boxes decide."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    def bbox(shape):
        b = Bnd_Box()
        BRepBndLib.Add_s(shape.wrapped, b, False)
        c0, c1 = b.CornerMin(), b.CornerMax()
        return (c0.X(), c0.Y(), c0.Z(), c1.X(), c1.Y(), c1.Z())

    kx0, ky0, kz0, kx1, ky1, kz1 = bbox(keep)
    out = []
    for shape, colour in items:
        sx0, sy0, sz0, sx1, sy1, sz1 = bbox(shape)
        if sx1 < kx0 or sx0 > kx1 or sy1 < ky0 or sy0 > ky1 or sz1 < kz0 or sz0 > kz1:
            continue
        if sx0 >= kx0 and sx1 <= kx1 and sy0 >= ky0 and sy1 <= ky1 and sz0 >= kz0 and sz1 <= kz1:
            out.append((shape, colour))
            continue
        part = shape & keep
        if part is not None and part.volume > 1e-6:
            out.append((part, colour))
    return out


def _rasterize_batch(x, y, z, x0, x1, y0, y1, det, shade, normals, colour, w, depth_flat, colour_flat, normal_flat):
    """Vectorized rasterizer for triangles with small pixel bounding boxes."""
    if len(x) == 0:
        return
    dx = x1 - x0
    dy = y1 - y0
    counts = dx * dy
    total = int(counts.sum())
    if total == 0:
        return
    CHUNK = 200_000
    tri_idx = np.repeat(np.arange(len(x), dtype=np.int32), counts)
    starts = np.cumsum(counts) - counts
    local = np.arange(total, dtype=np.int32) - np.repeat(starts, counts)
    tri_dx = dx[tri_idx]
    px_i = x0[tri_idx] + (local % tri_dx)
    py_i = y0[tri_idx] + (local // tri_dx)

    for s in range(0, total, CHUNK):
        e = min(s + CHUNK, total)
        ti = tri_idx[s:e]
        gx = px_i[s:e].astype(float) + 0.5
        gy = py_i[s:e].astype(float) + 0.5
        tx0, tx1, tx2 = x[ti, 0], x[ti, 1], x[ti, 2]
        ty0, ty1, ty2 = y[ti, 0], y[ti, 1], y[ti, 2]
        inv_det = 1.0 / det[ti]
        a = ((ty1 - ty2) * (gx - tx2) + (tx2 - tx1) * (gy - ty2)) * inv_det
        b = ((ty2 - ty0) * (gx - tx2) + (tx0 - tx2) * (gy - ty2)) * inv_det
        c = 1.0 - a - b
        hit = (a >= -1e-9) & (b >= -1e-9) & (c >= -1e-9)
        if not hit.any():
            continue
        ti_h = ti[hit]
        pidx = py_i[s:e][hit].astype(np.int64) * w + px_i[s:e][hit].astype(np.int64)
        zz = a[hit] * z[ti_h, 0] + b[hit] * z[ti_h, 1] + c[hit] * z[ti_h, 2]
        beat = zz > depth_flat[pidx]
        if not beat.any():
            continue
        pidx, zz, ti_h = pidx[beat], zz[beat], ti_h[beat]
        order = np.lexsort((zz, pidx))
        pidx, zz, ti_h = pidx[order], zz[order], ti_h[order]
        last = np.empty(len(pidx), dtype=bool)
        last[:-1] = pidx[:-1] != pidx[1:]
        last[-1] = True
        pidx, zz, ti_h = pidx[last], zz[last], ti_h[last]
        depth_flat[pidx] = zz
        colour_flat[pidx] = colour * shade[ti_h, None]
        normal_flat[pidx] = normals[ti_h]


def render(items, path, view=(-1.0, -1.2, 0.9), up=(0, 0, 1), size=(1600, 1000), margin=0.06, supersample=2):
    f = _unit(view)
    r = _unit(np.cross(up, f))
    u = np.cross(f, r)
    light = _unit(LIGHT[0] * r + LIGHT[1] * -u + LIGHT[2] * f + 0.9 * u)

    meshes = []
    for shape, colour in items:
        tris = _triangles(shape)
        if len(tris):
            meshes.append((tris, np.array(colour, dtype=float)))
    if not meshes:
        raise ValueError("render: nothing to draw")

    everything = np.concatenate([m[0].reshape(-1, 3) for m in meshes])
    sx, sy = everything @ r, everything @ u
    w, h = size[0] * supersample, size[1] * supersample
    scale = min(w * (1 - 2 * margin) / (np.ptp(sx) or 1), h * (1 - 2 * margin) / (np.ptp(sy) or 1))
    cx, cy = (sx.max() + sx.min()) / 2, (sy.max() + sy.min()) / 2

    depth = np.full((h, w), -np.inf)
    colour_buf = np.empty((h, w, 3))
    colour_buf[:] = BACKGROUND
    normal_buf = np.zeros((h, w, 3))
    depth_flat = depth.ravel()
    colour_flat = colour_buf.reshape(-1, 3)
    normal_flat = normal_buf.reshape(-1, 3)

    for tris, colour in meshes:
        normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        length = np.linalg.norm(normals, axis=1)
        keep = length > 1e-12
        tris, normals = tris[keep], normals[keep] / length[keep, None]
        facing = normals @ f
        front = facing > 1e-6  # back faces are hidden by the solid they belong to
        tris, normals = tris[front], normals[front]
        if len(tris) == 0:
            continue
        px = (tris @ r - cx) * scale + w / 2
        py = h / 2 - (tris @ u - cy) * scale
        pz = tris @ f
        shade = 0.38 + 0.62 * np.clip(normals @ light, 0, 1)

        x0 = np.maximum(np.floor(px.min(axis=1)).astype(np.int32), 0)
        x1 = np.minimum(np.ceil(px.max(axis=1)).astype(np.int32) + 1, w)
        y0 = np.maximum(np.floor(py.min(axis=1)).astype(np.int32), 0)
        y1 = np.minimum(np.ceil(py.max(axis=1)).astype(np.int32) + 1, h)
        det = (py[:, 1] - py[:, 2]) * (px[:, 0] - px[:, 2]) + (px[:, 2] - px[:, 1]) * (py[:, 0] - py[:, 2])
        valid = (x0 < x1) & (y0 < y1) & (np.abs(det) >= 1e-12)
        if not valid.any():
            continue
        px, py, pz = px[valid], py[valid], pz[valid]
        x0, x1, y0, y1, det = x0[valid], x1[valid], y0[valid], y1[valid], det[valid]
        shade, normals = shade[valid], normals[valid]

        area = (x1 - x0) * (y1 - y0)
        small = area <= 64
        if small.any():
            _rasterize_batch(
                px[small], py[small], pz[small],
                x0[small], x1[small], y0[small], y1[small],
                det[small], shade[small], normals[small], colour,
                w, depth_flat, colour_flat, normal_flat,
            )
        large = np.nonzero(~small)[0]
        for i in large:
            x, y, z = px[i], py[i], pz[i]
            lx0, lx1, ly0, ly1 = int(x0[i]), int(x1[i]), int(y0[i]), int(y1[i])
            d_i = det[i]
            gx = np.arange(lx0, lx1) + 0.5
            gy = (np.arange(ly0, ly1) + 0.5)[:, None]
            a = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / d_i
            b = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / d_i
            c = 1 - a - b
            zz = a * z[0] + b * z[1] + c * z[2]
            window = depth[ly0:ly1, lx0:lx1]
            hit = (a >= -1e-9) & (b >= -1e-9) & (c >= -1e-9) & (zz > window)
            if hit.any():
                window[hit] = zz[hit]
                colour_buf[ly0:ly1, lx0:lx1][hit] = colour * shade[i]
                normal_buf[ly0:ly1, lx0:lx1][hit] = normals[i]

    # Edges: a jump in depth (silhouette, step) or in surface direction (crease).
    solid = np.isfinite(depth)
    d = np.where(solid, depth, depth[solid].min() - 50)
    edge = np.zeros((h, w), dtype=bool)
    for axis in (0, 1):
        jump = np.abs(np.diff(d, axis=axis)) > 0.6
        if axis == 0:
            crease = (normal_buf[1:] * normal_buf[:-1]).sum(axis=2) < 0.8
            both = solid[1:] & solid[:-1]
            mark = jump | (crease & both)
            edge[1:, :] |= mark
            edge[:-1, :] |= mark
        else:
            crease = (normal_buf[:, 1:] * normal_buf[:, :-1]).sum(axis=2) < 0.8
            both = solid[:, 1:] & solid[:, :-1]
            mark = jump | (crease & both)
            edge[:, 1:] |= mark
            edge[:, :-1] |= mark
    colour_buf[edge] *= 0.35

    image = Image.fromarray(np.clip(colour_buf, 0, 255).astype(np.uint8))
    image.resize(size, Image.LANCZOS).save(path)
