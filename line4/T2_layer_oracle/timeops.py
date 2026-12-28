"""Time stretch and time remap."""

from __future__ import annotations

from interp import eval_keys


def source_time(layer, comp_time):
    t = float(comp_time)
    start = float(layer.get("start", 0))
    in_point = float(layer.get("in_point", 0))
    stretch = float(layer.get("stretch", 100))
    if stretch == 0:
        raise ValueError("UNDEFINED: stretch 0")
    local = (t - start) * (100.0 / stretch) + in_point
    remap = layer.get("time_remap")
    if remap:
        return float(eval_keys(remap, local))
    return local
