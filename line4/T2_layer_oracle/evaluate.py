"""Evaluate one T2 case."""

from __future__ import annotations

from blur import motion_blur_times
from interp import eval_keys, eval_spatial, roving_times
from layer import adjustment_targets, draw_order, map_point, nested_point, track_matte_factor
from timeops import source_time


def evaluate_case(case):
    kind = case["kind"]
    args = case["args"]
    try:
        if kind == "map_point":
            return list(map_point(args["layer"], args["point"], args.get("layers", {})))
        if kind == "map_point3":
            from layer import map_point3
            return list(map_point3(args["layer"], args["point"], args.get("layers", {})))
        if kind == "eval_keys":
            v = eval_keys(args["keys"], args["t"])
            return v
        if kind == "eval_spatial":
            return eval_spatial(args["keys"], args["t"])
        if kind == "roving_times":
            return roving_times(args["keys"])
        if kind == "source_time":
            return source_time(args["layer"], args["t"])
        if kind == "nested_point":
            return list(nested_point(args["nested"], args["child_id"], args["point"], args["precomp"], args.get("parents", {})))
        if kind == "matte":
            return track_matte_factor(args["mode"], args["rgba"])
        if kind == "adjustment":
            return adjustment_targets(args["layers"], args["id"])
        if kind == "draw_order":
            return draw_order(args["layers"])
        if kind == "blur_times":
            return motion_blur_times(args["t"], args["fps"], args["shutter_angle"], args["shutter_phase"], args["samples"])
        raise ValueError("unknown kind %s" % kind)
    except ValueError as exc:
        if "UNDEFINED" in str(exc):
            return "UNDEFINED"
        raise
