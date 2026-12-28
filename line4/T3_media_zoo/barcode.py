"""Draw and read a frame-number bar code. Slow and obvious."""

from __future__ import annotations

import numpy as np

# 8-bit start marker 11110000, then 16 data bits, then end marker 00001111.
# Each bit is BAR_W pixels wide. Bars sit on the top rows.

START = [1, 1, 1, 1, 0, 0, 0, 0]
END = [0, 0, 0, 0, 1, 1, 1, 1]
BAR_W = 2
BAR_H = 8
BITS = 16


def bits_for_frame(n):
    n = int(n) & 0xFFFF
    data = [(n >> (BITS - 1 - i)) & 1 for i in range(BITS)]
    return START + data + END


def draw_barcode(frame, n):
    """frame is HxWx3 uint8. Draws on a copy and returns it."""
    out = frame.copy()
    bits = bits_for_frame(n)
    x = 0
    for bit in bits:
        val = 255 if bit else 0
        out[0:BAR_H, x:x + BAR_W, :] = val
        x += BAR_W
    return out


def read_barcode(frame):
    """Return frame number or None if the markers do not match."""
    if frame is None or frame.size == 0:
        return None
    if frame.ndim == 2:
        row = frame[BAR_H // 2, :]
        def sample(x):
            return 1 if row[min(x, row.shape[0] - 1)] > 127 else 0
        width = row.shape[0]
    else:
        row = frame[BAR_H // 2, :, :]
        def sample(x):
            pix = row[min(x, row.shape[0] - 1)]
            return 1 if float(np.mean(pix[:3])) > 127 else 0
        width = row.shape[0]
    bits = []
    need = (len(START) + BITS + len(END)) * BAR_W
    if width < need:
        return None
    for i in range(len(START) + BITS + len(END)):
        x = i * BAR_W + BAR_W // 2
        bits.append(sample(x))
    if bits[:8] != START or bits[-8:] != END:
        return None
    data = bits[8:8 + BITS]
    n = 0
    for bit in data:
        n = (n << 1) | bit
    return n


def blank_picture(width, height):
    width = int(width)
    height = int(height)
    return np.zeros((max(0, height), max(0, width), 3), dtype=np.uint8)


def make_picture(width, height, frame_index, fps):
    width = int(width)
    height = int(height)
    img = np.zeros((height, width, 3), dtype=np.uint8)
    # background changes slowly so a freeze is visible
    img[:, :, 0] = (frame_index * 3) % 180
    img[:, :, 1] = 40
    img[:, :, 2] = 80
    img = draw_barcode(img, frame_index)
    # a moving block under the bars
    x = 4 + (frame_index * 3) % max(1, width - 12)
    y = min(height - 6, BAR_H + 4)
    img[y:y + 4, x:x + 4, :] = 255
    return img
