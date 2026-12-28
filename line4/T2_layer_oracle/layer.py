"""Layer transforms, parents, nests, mattes, adjustment layers."""

from __future__ import annotations

from mat import apply, apply4, ident, layer_matrix, layer_matrix3, mul, mul4


def _layer_local(layer):
    return layer_matrix(
        layer.get("anchor", [0, 0]),
        layer.get("position", [0, 0]),
        layer.get("scale", [1, 1]),
        layer.get("rotation", 0),
    )


def layer_world_matrix(layer, layers, seen=None):
    if seen is None:
        seen = set()
    lid = layer.get("id")
    if lid is not None:
        if lid in seen:
            raise ValueError("parent cycle")
        seen.add(lid)
    local = _layer_local(layer)
    parent_id = layer.get("parent")
    if not parent_id:
        return local
    if parent_id not in layers:
        raise ValueError("missing parent %s" % parent_id)
    parent = layers[parent_id]
    if "id" not in parent:
        parent = dict(parent)
        parent["id"] = parent_id
    world_parent = layer_world_matrix(parent, layers, seen)
    return mul(world_parent, local)


def map_point(layer, point, layers):
    m = layer_world_matrix(layer, layers)
    return apply(m, float(point[0]), float(point[1]))


def _layer_local3(layer):
    return layer_matrix3(
        layer.get("anchor", [0, 0, 0]),
        layer.get("position", [0, 0, 0]),
        layer.get("scale", [1, 1, 1]),
        layer.get("rotation", [0, 0, 0]),
        layer.get("orientation", [0, 0, 0]),
    )


def layer_world_matrix3(layer, layers, seen=None):
    if seen is None:
        seen = set()
    lid = layer.get("id")
    if lid is not None:
        if lid in seen:
            raise ValueError("parent cycle")
        seen.add(lid)
    local = _layer_local3(layer)
    parent_id = layer.get("parent")
    if not parent_id:
        return local
    if parent_id not in layers:
        raise ValueError("missing parent %s" % parent_id)
    parent = layers[parent_id]
    if "id" not in parent:
        parent = dict(parent)
        parent["id"] = parent_id
    world_parent = layer_world_matrix3(parent, layers, seen)
    return mul4(world_parent, local)


def map_point3(layer, point, layers):
    m = layer_world_matrix3(layer, layers)
    z = float(point[2]) if len(point) > 2 else 0.0
    return apply4(m, float(point[0]), float(point[1]), z)


def nested_point(nested, child_id, point, precomp_layer, parent_layers):
    child = nested["layers"][child_id]
    if "id" not in child:
        child = dict(child)
        child["id"] = child_id
    if precomp_layer.get("collapse"):
        child_m = layer_world_matrix(child, nested["layers"])
        pre_m = layer_world_matrix(precomp_layer, parent_layers)
        m = mul(pre_m, child_m)
        return apply(m, float(point[0]), float(point[1]))
    # no collapse: map in nested comp, then treat as a point in the precomp layer
    nx, ny = map_point(child, point, nested["layers"])
    return map_point(precomp_layer, [nx, ny], parent_layers)


def track_matte_factor(kind, rgba):
    vals = [float(x) for x in rgba]
    if len(vals) != 4:
        raise ValueError("matte needs rgba")
    r, g, b, a = vals
    if kind == "alpha":
        return a
    if kind == "alpha_inv":
        return 1.0 - a
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    if kind == "luma":
        return luma
    if kind == "luma_inv":
        return 1.0 - luma
    raise ValueError("unknown matte %s" % kind)


def adjustment_targets(layers, adj_id):
    by_id = {L["id"]: L for L in layers}
    adj = by_id[adj_id]
    if not adj.get("adjustment"):
        return []
    out = []
    for L in layers:
        if L["id"] == adj_id:
            continue
        if not L.get("enabled", True):
            continue
        if L.get("index", 0) > adj.get("index", 0):
            out.append(L["id"])
    out.sort(key=lambda i: by_id[i].get("index", 0))
    return out


def draw_order(layers):
    # higher index is lower in the stack and is drawn first
    enabled = [L for L in layers if L.get("enabled", True)]
    return [L["id"] for L in sorted(enabled, key=lambda L: -L.get("index", 0))]
