"""Build 3000 time vectors."""

from __future__ import annotations

import json
import os
import sys
from fractions import Fraction

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from timecode import (
    RATES,
    feet_frames,
    format_srt_time,
    frame_to_sample,
    frame_to_seconds,
    frame_to_tc,
    frame_to_tick,
    mixed_rate_frame,
    parse_ass_time,
    parse_srt_time,
    parse_vtt_time,
    sample_to_frame,
    seconds_to_frame,
    tc_to_frame,
)


def S(frac):
    frac = Fraction(frac)
    if frac.denominator == 1:
        return str(frac.numerator)
    return "%s/%s" % (frac.numerator, frac.denominator)


def build():
    rows = []

    def add(kind, inp, expected, why):
        rows.append({"kind": kind, "in": inp, "expected": expected, "why": why})

    rates = list(RATES.keys())
    for rate in rates:
        for frame in range(0, 120):
            tc = frame_to_tc(frame, rate)
            add("frame_to_tc", {"frame": frame, "rate": rate}, {"tc": tc, "back": tc_to_frame(tc, rate)}, "tc %s %s" % (rate, frame))
        # wrap
        real, nominal, drop = RATES[rate]
        day = (nominal * 60 * 60 * 24) if not drop else None
        add("wrap", {"frame": 0, "rate": rate}, {"tc": frame_to_tc(0, rate)}, "wrap start %s" % rate)

    # drop frame landmark
    add("frame_to_tc", {"frame": 1800, "rate": "29.97df"}, {"tc": frame_to_tc(1800, "29.97df"), "back": tc_to_frame(frame_to_tc(1800, "29.97df"), "29.97df")}, "df minute skip")

    for frame in range(0, 80):
        ft, fr = feet_frames(frame)
        add("feet", {"frame": frame}, {"feet": ft, "frames": fr}, "feet %s" % frame)

    for rate in ("24", "25", "30"):
        for frame in range(0, 40):
            add("sample", {"frame": frame, "rate": rate, "sample_rate": 48000},
                {"sample": frame_to_sample(frame, rate, 48000), "back": sample_to_frame(frame_to_sample(frame, rate, 48000), rate, 48000)},
                "sample %s %s" % (rate, frame))
            add("tick", {"frame": frame, "rate": rate, "tps": 254016000000},
                {"tick": S(frame_to_tick(frame, rate, 254016000000))},
                "tick %s %s" % (rate, frame))

    for frame in range(0, 60):
        add("mixed", {"frame": frame, "src": "24", "dst": "30"},
            {"frame": mixed_rate_frame(frame, "24", "30")},
            "mixed 24 to 30 #%s" % frame)

    srt_samples = [
        "00:00:00,000",
        "00:00:01,500",
        "01:02:03,004",
        "00:59:59,999",
    ]
    for t in srt_samples:
        sec = parse_srt_time(t)
        add("srt", {"text": t}, {"seconds": S(sec), "back": format_srt_time(sec)}, "srt %s" % t)
    add("srt", {"text": "00:01,000"}, {"seconds": S(parse_srt_time("00:01,000"))}, "srt missing hour")

    vtt_samples = ["00:00:00.000", "00:01.250", "01:00:00.5"]
    for t in vtt_samples:
        add("vtt", {"text": t}, {"seconds": S(parse_vtt_time(t))}, "vtt %s" % t)

    ass_samples = ["0:00:00.00", "0:00:01.50", "1:02:03.04"]
    for t in ass_samples:
        add("ass", {"text": t}, {"seconds": S(parse_ass_time(t))}, "ass %s" % t)

    n = 0
    while len(rows) < 3000:
        rate = rates[n % len(rates)]
        frame = n % 500
        add("seconds", {"frame": frame, "rate": rate}, {"seconds": S(frame_to_seconds(frame, rate)), "floor": seconds_to_frame(frame_to_seconds(frame, rate), rate)}, "sec %s %s" % (rate, frame))
        n += 1

    if len(rows) > 3000:
        rows = rows[:3000]
    return rows


def main():
    rows = build()
    if len(rows) != 3000:
        raise RuntimeError(len(rows))
    path = os.path.join(ROOT, "vectors.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("wrote", path, len(rows))


if __name__ == "__main__":
    main()
