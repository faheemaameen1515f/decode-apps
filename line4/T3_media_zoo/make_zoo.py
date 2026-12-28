"""Build the media zoo with a local ffmpeg. No network."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

from barcode import make_picture
from beep import write_wav
from catalog import catalog

HERE = os.path.dirname(os.path.abspath(__file__))


def fps_float(text):
    if isinstance(text, (int, float)):
        return float(text)
    text = str(text)
    if "/" in text:
        a, b = text.split("/", 1)
        return float(a) / float(b)
    return float(text)


def run(cmd):
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace")[-2000:]
        raise RuntimeError("ffmpeg failed: %s\n%s" % (" ".join(cmd[:8]), err))
    return proc


def encode_frames(ffmpeg, path, spec, pix_fmt="rgb24", extra_out=None):
    width = int(spec["width"])
    height = int(spec["height"])
    fps = fps_float(spec.get("fps", 30))
    seconds = float(spec.get("seconds", 1))
    nframes = max(1, int(round(seconds * fps)))
    if spec.get("kind") == "one_frame":
        nframes = 1
    cmd = [
        ffmpeg, "-y",
        "-f", "rawvideo",
        "-pix_fmt", pix_fmt,
        "-s", "%sx%s" % (width, height),
        "-r", str(spec.get("fps", fps)),
        "-i", "pipe:0",
    ]
    if extra_out:
        cmd.extend(extra_out)
    cmd.append(path)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for i in range(nframes):
            frame = make_picture(width, height, i, fps)
            if pix_fmt == "rgba":
                rgba = np.zeros((height, width, 4), dtype=np.uint8)
                rgba[:, :, :3] = frame
                rgba[:, :, 3] = 255
                rgba[height // 2:, :, 3] = 128
                proc.stdin.write(rgba.tobytes())
            else:
                proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        stderr = proc.stderr.read()
        code = proc.wait()
    except Exception:
        proc.kill()
        raise
    if code != 0:
        raise RuntimeError(stderr.decode("utf-8", "replace")[-2000:])
    return nframes


def mux(ffmpeg, video, wav, out, extra=None):
    cmd = [ffmpeg, "-y", "-i", video, "-i", wav, "-c:v", "copy", "-c:a", "aac", "-shortest"]
    if extra:
        cmd.extend(extra)
    cmd.append(out)
    run(cmd)


def probe_file(ffmpeg, path):
    probe = ffmpeg.replace("ffmpeg", "ffprobe")
    if not os.path.isfile(probe) and probe == ffmpeg:
        probe = "ffprobe"
    cmd = [probe, "-v", "error", "-show_streams", "-show_format", "-of", "json", path]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        return {"probe_ok": False}
    data = json.loads(proc.stdout.decode("utf-8", "replace") or "{}")
    streams = data.get("streams", [])
    video = [s for s in streams if s.get("codec_type") == "video"]
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    out = {
        "probe_ok": True,
        "video_streams": len(video),
        "audio_streams": len(audio),
    }
    if video:
        out["probe_width"] = video[0].get("width")
        out["probe_height"] = video[0].get("height")
        out["probe_codec"] = video[0].get("codec_name")
        out["probe_pix_fmt"] = video[0].get("pix_fmt")
    if audio:
        out["probe_channels"] = audio[0].get("channels")
        out["probe_sample_rate"] = audio[0].get("sample_rate")
    fmt = data.get("format", {})
    if fmt.get("duration"):
        out["probe_duration"] = fmt.get("duration")
    return out


def write_expected(folder, spec, extra):
    data = {
        "name": spec["name"],
        "kind": spec["kind"],
        "width": spec.get("width"),
        "height": spec.get("height"),
        "fps": spec.get("fps"),
        "seconds": spec.get("seconds"),
        "readable_barcode": spec["kind"] not in ("zero", "wrong_header", "cut_off"),
        "has_beep": spec["kind"] not in ("nosound", "zero", "wrong_header", "cut_off"),
    }
    data.update(extra)
    with open(os.path.join(folder, "expected.json"), "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
        fh.write("\n")


def build_one(ffmpeg, root, spec):
    name = spec["name"]
    folder = os.path.join(root, name + ".d")
    os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, name)
    kind = spec["kind"]
    extra = {}

    if kind == "zero":
        with open(out, "wb") as fh:
            fh.write(b"")
        extra = {"bytes": 0, "readable_barcode": False, "has_beep": False, "probe_ok": False}
        write_expected(folder, spec, extra)
        return out

    tmp = tempfile.mkdtemp(prefix="zoo_")
    try:
        raw_video = os.path.join(tmp, "v.mp4")
        wav = os.path.join(tmp, "a.wav")
        channels = int(spec.get("channels", 2))
        sample_rate = int(spec.get("sample_rate", 48000))
        seconds = float(spec.get("seconds", 1) or 0.1)

        if kind == "tenbit":
            encode_frames(ffmpeg, raw_video, spec, extra_out=["-c:v", "libx265", "-pix_fmt", "yuv420p10le", "-x265-params", "log-level=error"])
        elif kind == "hlg":
            encode_frames(ffmpeg, raw_video, spec, extra_out=[
                "-c:v", "libx265", "-pix_fmt", "yuv420p10le",
                "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc",
                "-x265-params", "log-level=error",
            ])
        elif kind == "alpha":
            raw_video = os.path.join(tmp, "v.mov")
            encode_frames(ffmpeg, raw_video, spec, pix_fmt="rgba", extra_out=["-c:v", "qtrle"])
        elif kind == "long_gop":
            encode_frames(ffmpeg, raw_video, spec, extra_out=["-c:v", "libx264", "-g", "48", "-bf", "0", "-pix_fmt", "yuv420p"])
        elif kind == "open_gop":
            encode_frames(ffmpeg, raw_video, spec, extra_out=["-c:v", "libx264", "-g", "30", "-flags", "-cgop", "-pix_fmt", "yuv420p"])
        elif kind == "b_frames":
            encode_frames(ffmpeg, raw_video, spec, extra_out=["-c:v", "libx264", "-bf", "3", "-pix_fmt", "yuv420p"])
        elif kind == "vfr":
            # two halves at different rates, then concat
            a = dict(spec)
            a["fps"] = "30"
            a["seconds"] = 0.5
            b = dict(spec)
            b["fps"] = "15"
            b["seconds"] = 0.5
            va = os.path.join(tmp, "a.mp4")
            vb = os.path.join(tmp, "b.mp4")
            encode_frames(ffmpeg, va, a, extra_out=["-c:v", "libx264", "-pix_fmt", "yuv420p"])
            encode_frames(ffmpeg, vb, b, extra_out=["-c:v", "libx264", "-pix_fmt", "yuv420p"])
            lst = os.path.join(tmp, "list.txt")
            with open(lst, "w", encoding="utf-8") as fh:
                fh.write("file '%s'\nfile '%s'\n" % (va.replace("\\", "/"), vb.replace("\\", "/")))
            run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", raw_video])
            extra["vfr"] = True
        else:
            pix = "yuv444p" if (int(spec["width"]) % 2 or int(spec["height"]) % 2) else "yuv420p"
            encode_frames(ffmpeg, raw_video, spec, extra_out=["-c:v", "libx264", "-pix_fmt", pix])

        if kind == "nosound":
            run([ffmpeg, "-y", "-i", raw_video, "-c", "copy", "-an", out])
            extra["audio_streams"] = 0
        else:
            audio_seconds = float(spec.get("audio_seconds", seconds))
            delay = float(spec.get("audio_delay", 0))
            write_wav(wav, audio_seconds + delay, sample_rate, channels, delay=delay)
            if kind == "sound_long":
                cmd = [ffmpeg, "-y", "-i", raw_video, "-i", wav, "-c:v", "copy", "-c:a", "aac", out]
                run(cmd)
                extra["audio_longer"] = True
            elif kind == "sound_late":
                # delay audio with adelay
                ms = int(delay * 1000)
                cmd = [ffmpeg, "-y", "-i", raw_video, "-i", wav, "-c:v", "copy", "-af", "adelay=%s|%s" % (ms, ms), "-c:a", "aac", out]
                run(cmd)
                extra["audio_delay"] = delay
            else:
                mux(ffmpeg, raw_video, wav, out)
            extra["channels"] = channels
            extra["sample_rate"] = sample_rate

        if kind == "rotate":
            rotated = os.path.join(tmp, "rot.mp4")
            run([ffmpeg, "-y", "-i", out, "-c", "copy", "-metadata:s:v:0", "rotate=%s" % spec["rotate"], rotated])
            os.replace(rotated, out)
            extra["rotate"] = spec["rotate"]

        if kind == "edit_list":
            edited = os.path.join(tmp, "el.mp4")
            run([ffmpeg, "-y", "-i", out, "-c", "copy", "-output_ts_offset", "0.5", edited])
            os.replace(edited, out)
            extra["edit_list"] = True

        if kind == "negative_start":
            edited = os.path.join(tmp, "neg.mov")
            run([ffmpeg, "-y", "-i", out, "-c", "copy", "-output_ts_offset", "-0.2", edited])
            os.replace(edited, out)
            extra["negative_start"] = True

        if kind == "cut_off":
            with open(out, "rb") as fh:
                data = fh.read()
            with open(out, "wb") as fh:
                fh.write(data[: max(32, len(data) // 3)])
            extra["cut_off"] = True
            extra["readable_barcode"] = False

        if kind == "wrong_header":
            with open(out, "rb") as fh:
                data = fh.read()
            with open(out, "wb") as fh:
                fh.write(b"NOTMEDIA" + data[8:])
            extra["wrong_header"] = True
            extra["readable_barcode"] = False

        extra["bytes"] = os.path.getsize(out)
        extra.update(probe_file(ffmpeg, out))
        write_expected(folder, spec, extra)
        return out
    finally:
        # leave temp files for the OS to clean; do not fail the zoo on cleanup
        pass


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--ffmpeg", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    items = catalog()
    if args.limit:
        items = items[: args.limit]
    index = []
    for spec in items:
        path = build_one(args.ffmpeg, args.out, spec)
        index.append({"name": spec["name"], "path": path, "kind": spec["kind"]})
        print("wrote", spec["name"])
    with open(os.path.join(args.out, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print("count", len(index))
    return 0


if __name__ == "__main__":
    sys.exit(main())
