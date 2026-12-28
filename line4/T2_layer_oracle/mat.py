"""2D affine matrices. Slow and exact enough for 1e-9."""

from __future__ import annotations

import math


def ident():
    return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


def mul(a, b):
    out = [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]
    for i in range(3):
        for j in range(3):
            s = 0.0
            for k in range(3):
                s += a[i][k] * b[k][j]
            out[i][j] = s
    return out


def apply(m, x, y):
    return (
        m[0][0] * x + m[0][1] * y + m[0][2],
        m[1][0] * x + m[1][1] * y + m[1][2],
    )


def translate(tx, ty):
    m = ident()
    m[0][2] = float(tx)
    m[1][2] = float(ty)
    return m


def scale(sx, sy):
    m = ident()
    m[0][0] = float(sx)
    m[1][1] = float(sy)
    return m


def rotate_deg(deg):
    r = math.radians(float(deg))
    c = math.cos(r)
    s = math.sin(r)
    # Positive rotation is clockwise, as in common compositor docs.
    return [[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]]


def ident4():
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def mul4(a, b):
    out = [[0.0, 0.0, 0.0, 0.0] for _ in range(4)]
    for i in range(4):
        for j in range(4):
            s = 0.0
            for k in range(4):
                s += a[i][k] * b[k][j]
            out[i][j] = s
    return out


def apply4(m, x, y, z):
    return (
        m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
        m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
        m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3],
    )


def translate4(tx, ty, tz):
    m = ident4()
    m[0][3] = float(tx)
    m[1][3] = float(ty)
    m[2][3] = float(tz)
    return m


def scale4(sx, sy, sz):
    m = ident4()
    m[0][0] = float(sx)
    m[1][1] = float(sy)
    m[2][2] = float(sz)
    return m


def rotate_x(deg):
    r = math.radians(float(deg))
    c = math.cos(r)
    s = math.sin(r)
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, c, s, 0.0],
        [0.0, -s, c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def rotate_y(deg):
    r = math.radians(float(deg))
    c = math.cos(r)
    s = math.sin(r)
    return [
        [c, 0.0, -s, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [s, 0.0, c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def rotate_z(deg):
    r = math.radians(float(deg))
    c = math.cos(r)
    s = math.sin(r)
    # Same clockwise sense as the 2D matrix: (1,0) -> (0,-1) at 90 deg.
    return [
        [c, s, 0.0, 0.0],
        [-s, c, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _xyz(value, default):
    if value is None:
        return list(default)
    if isinstance(value, (int, float)):
        return [float(value), 0.0, 0.0]
    vals = [float(x) for x in value]
    while len(vals) < 3:
        vals.append(0.0)
    return vals[:3]


def layer_matrix3(anchor, position, scale_xyz, rotation, orientation):
    ax, ay, az = _xyz(anchor, [0, 0, 0])
    px, py, pz = _xyz(position, [0, 0, 0])
    sx, sy, sz = _xyz(scale_xyz, [1, 1, 1])
    rx, ry, rz = _xyz(rotation, [0, 0, 0])
    ox, oy, oz = _xyz(orientation, [0, 0, 0])
    m = translate4(-ax, -ay, -az)
    m = mul4(scale4(sx, sy, sz), m)
    m = mul4(rotate_z(rz), m)
    m = mul4(rotate_y(ry), m)
    m = mul4(rotate_x(rx), m)
    m = mul4(rotate_z(oz), m)
    m = mul4(rotate_y(oy), m)
    m = mul4(rotate_x(ox), m)
    m = mul4(translate4(px, py, pz), m)
    return m


def layer_matrix(anchor, position, scale_xy, rotation):
    ax, ay = float(anchor[0]), float(anchor[1])
    px, py = float(position[0]), float(position[1])
    sx, sy = float(scale_xy[0]), float(scale_xy[1])
    # T(position) * R * S * T(-anchor)
    m = translate(-ax, -ay)
    m = mul(scale(sx, sy), m)
    m = mul(rotate_deg(rotation), m)
    m = mul(translate(px, py), m)
    return m
