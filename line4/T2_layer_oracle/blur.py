"""Motion blur sample times."""

from __future__ import annotations


def motion_blur_times(t, fps, shutter_angle, shutter_phase, samples):
    t = float(t)
    fps = float(fps)
    samples = int(samples)
    if fps <= 0 or samples <= 0:
        raise ValueError("bad blur args")
    frame = 1.0 / fps
    open_t = t + (float(shutter_phase) / 360.0) * frame
    length = (float(shutter_angle) / 360.0) * frame
    if samples == 1:
        return [open_t + 0.5 * length]
    out = []
    for i in range(samples):
        u = i / (samples - 1)
        out.append(open_t + u * length)
    return out
