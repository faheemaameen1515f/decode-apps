"""Timecode, feet+frames, samples, ticks, subtitle times. Exact integers."""

from __future__ import annotations

from fractions import Fraction


RATES = {
    "23.976": (Fraction(24000, 1001), 24, False),
    "24": (Fraction(24, 1), 24, False),
    "25": (Fraction(25, 1), 25, False),
    "29.97nd": (Fraction(30000, 1001), 30, False),
    "29.97df": (Fraction(30000, 1001), 30, True),
    "30": (Fraction(30, 1), 30, False),
    "50": (Fraction(50, 1), 50, False),
    "59.94nd": (Fraction(60000, 1001), 60, False),
    "59.94df": (Fraction(60000, 1001), 60, True),
    "60": (Fraction(60, 1), 60, False),
}


def wrap_frames(frame, nominal, drop):
    day = frames_per_day(nominal, drop)
    return int(frame) % day


def frames_per_day(nominal, drop):
    if not drop:
        return nominal * 60 * 60 * 24
    drop_n = 2 if nominal == 30 else 4
    per_min = nominal * 60 - drop_n
    per_10 = per_min * 9 + nominal * 60
    per_hour = per_10 * 6
    return per_hour * 24


def frame_to_tc(frame, rate_name):
    real, nominal, drop = RATES[rate_name]
    frame = wrap_frames(frame, nominal, drop)
    if not drop:
        ff = frame % nominal
        ss = (frame // nominal) % 60
        mm = (frame // (nominal * 60)) % 60
        hh = frame // (nominal * 3600)
        sep = ":"
        return "%02d:%02d:%02d%s%02d" % (hh, mm, ss, sep, ff)
    drop_n = 2 if nominal == 30 else 4
    frames_per_min = nominal * 60 - drop_n
    frames_per_10 = frames_per_min * 9 + nominal * 60
    frames_per_hour = frames_per_10 * 6
    hh = frame // frames_per_hour
    rest = frame % frames_per_hour
    ten = rest // frames_per_10
    rest = rest % frames_per_10
    if rest < nominal * 60:
        mm = 0
        ss = rest // nominal
        ff = rest % nominal
    else:
        rest2 = rest - nominal * 60
        mm = 1 + rest2 // frames_per_min
        rest3 = rest2 % frames_per_min + drop_n
        ss = rest3 // nominal
        ff = rest3 % nominal
    mm = ten * 10 + mm
    return "%02d:%02d:%02d;%02d" % (hh, mm, ss, ff)


def tc_to_frame(tc, rate_name):
    real, nominal, drop = RATES[rate_name]
    if not isinstance(tc, str):
        raise ValueError("timecode must be text")
    tc = tc.strip()
    parts = tc.replace(";", ":").split(":")
    if len(parts) != 4:
        raise ValueError("timecode needs hh:mm:ss:ff")
    try:
        hh, mm, ss, ff = [int(x) for x in parts]
    except ValueError:
        raise ValueError("timecode has a bad field")
    if not drop:
        return ((hh * 3600 + mm * 60 + ss) * nominal) + ff
    drop_n = 2 if nominal == 30 else 4
    total_minutes = hh * 60 + mm
    dropped = drop_n * (total_minutes - total_minutes // 10)
    return ((hh * 3600 + mm * 60 + ss) * nominal + ff) - dropped


def frame_to_seconds(frame, rate_name):
    real, nominal, drop = RATES[rate_name]
    return Fraction(int(frame), 1) / real


def seconds_to_frame(seconds, rate_name, mode="floor"):
    real, nominal, drop = RATES[rate_name]
    x = Fraction(seconds) * real
    if mode == "floor":
        return x.numerator // x.denominator
    if mode == "round":
        # half away from zero for non-negative
        return (x.numerator * 2 + x.denominator) // (x.denominator * 2)
    raise ValueError(mode)


def frame_to_sample(frame, rate_name, sample_rate):
    sec = frame_to_seconds(frame, rate_name)
    return int(sec * int(sample_rate))


def sample_to_frame(sample, rate_name, sample_rate):
    real, nominal, drop = RATES[rate_name]
    return int((Fraction(int(sample), int(sample_rate)) * real))


def frame_to_tick(frame, rate_name, ticks_per_second):
    sec = frame_to_seconds(frame, rate_name)
    return sec * int(ticks_per_second)


def feet_frames(frame, frames_per_foot=16):
    frame = int(frame)
    frames_per_foot = int(frames_per_foot)
    if frames_per_foot <= 0:
        raise ValueError("frames per foot must be positive")
    return frame // frames_per_foot, frame % frames_per_foot


def mixed_rate_frame(src_frame, src_rate, dst_rate):
    sec = frame_to_seconds(src_frame, src_rate)
    return seconds_to_frame(sec, dst_rate, "floor")


def parse_srt_time(text):
    text = text.strip().replace(".", ",")
    hms, ms = text.split(",")
    parts = [int(x) for x in hms.split(":")]
    if len(parts) == 2:
        hh = 0
        mm, ss = parts
    else:
        hh, mm, ss = parts
    return Fraction(hh * 3600 + mm * 60 + ss, 1) + Fraction(int(ms), 1000)


def format_srt_time(seconds):
    seconds = Fraction(seconds)
    if seconds < 0:
        raise ValueError("negative")
    ms = int(seconds * 1000)
    hh = ms // 3600000
    ms %= 3600000
    mm = ms // 60000
    ms %= 60000
    ss = ms // 1000
    ms %= 1000
    return "%02d:%02d:%02d,%03d" % (hh, mm, ss, ms)


def parse_vtt_time(text):
    text = text.strip()
    if text.count(":") == 1:
        text = "00:" + text
    text = text.replace(",", ".")
    hms, frac = text.split(".")
    hh, mm, ss = [int(x) for x in hms.split(":")]
    # frac may be 3 digits
    scale = 10 ** len(frac)
    return Fraction(hh * 3600 + mm * 60 + ss, 1) + Fraction(int(frac), scale)


def parse_ass_time(text):
    # H:MM:SS.cs
    text = text.strip()
    h, rest = text.split(":", 1)
    mm, rest = rest.split(":", 1)
    ss, cs = rest.split(".")
    return Fraction(int(h) * 3600 + int(mm) * 60 + int(ss), 1) + Fraction(int(cs), 100)


def parse_srt(text):
    cues = []
    blocks = text.replace("\r\n", "\n").strip().split("\n\n")
    for block in blocks:
        lines = [ln for ln in block.split("\n") if ln.strip() != ""]
        if len(lines) < 2:
            continue
        if "-->" not in lines[0] and len(lines) > 1 and "-->" in lines[1]:
            lines = lines[1:]
        if "-->" not in lines[0]:
            continue
        a, b = [x.strip() for x in lines[0].split("-->")]
        cues.append({"start": parse_srt_time(a), "end": parse_srt_time(b.split()[0]), "text": "\n".join(lines[1:])})
    return cues
