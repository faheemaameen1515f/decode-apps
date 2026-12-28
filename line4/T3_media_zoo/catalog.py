"""About 150 difficult media specs. Names are stable."""

from __future__ import annotations


def catalog():
    items = []

    def add(**kwargs):
        items.append(kwargs)

    # rates
    for i, rate in enumerate(["24000/1001", "30000/1001", "60000/1001", "24", "25", "30"]):
        add(name="rate_%s.mp4" % rate.replace("/", "-"), kind="rate", fps=rate, seconds=1.0, width=160, height=90)

    # vfr
    add(name="vfr_mix.mp4", kind="vfr", fps="30", seconds=1.0, width=160, height=90)

    # rotation
    for rot in (90, 180, 270):
        add(name="rotate_%s.mp4" % rot, kind="rotate", fps="30", seconds=1.0, width=160, height=90, rotate=rot)

    # odd sizes
    for w, h in ((161, 91), (127, 73), (99, 51), (321, 181), (81, 63)):
        add(name="odd_%sx%s.mp4" % (w, h), kind="rate", fps="25", seconds=0.6, width=w, height=h)

    # audio shapes
    add(name="no_sound.mp4", kind="nosound", fps="30", seconds=1.0, width=160, height=90)
    add(name="sound_late.mp4", kind="sound_late", fps="30", seconds=1.0, width=160, height=90, audio_delay=0.25)
    add(name="sound_long.mp4", kind="sound_long", fps="30", seconds=1.0, width=160, height=90, audio_seconds=1.6)
    add(name="surround_51.mov", kind="channels", fps="30", seconds=1.0, width=160, height=90, channels=6, sample_rate=48000)
    add(name="mono.wav.mp4", kind="channels", fps="30", seconds=1.0, width=160, height=90, channels=1, sample_rate=48000)
    add(name="rate_44100.mp4", kind="channels", fps="30", seconds=1.0, width=160, height=90, channels=2, sample_rate=44100)

    # pixel formats
    add(name="tenbit.mov", kind="tenbit", fps="24", seconds=0.6, width=160, height=90)
    add(name="hlg.mp4", kind="hlg", fps="24", seconds=0.6, width=160, height=90)
    add(name="alpha.mov", kind="alpha", fps="24", seconds=0.6, width=160, height=90)

    # short / broken
    add(name="one_frame.mp4", kind="one_frame", fps="30", seconds=0.1, width=160, height=90)
    add(name="cut_off.mp4", kind="cut_off", fps="30", seconds=1.0, width=160, height=90)
    add(name="wrong_header.mp4", kind="wrong_header", fps="30", seconds=0.6, width=160, height=90)
    add(name="zero_bytes.mp4", kind="zero", fps="30", seconds=0, width=160, height=90)

    # gop / b frames
    add(name="long_gop.mp4", kind="long_gop", fps="30", seconds=1.2, width=160, height=90)
    add(name="open_gop.mp4", kind="open_gop", fps="30", seconds=1.2, width=160, height=90)
    add(name="b_frames.mp4", kind="b_frames", fps="30", seconds=1.2, width=160, height=90)

    # time
    add(name="edit_list.mp4", kind="edit_list", fps="30", seconds=1.0, width=160, height=90)
    add(name="negative_start.mov", kind="negative_start", fps="30", seconds=1.0, width=160, height=90)

    # names
    add(name="file with spaces.mp4", kind="rate", fps="30", seconds=0.5, width=160, height=90)
    add(name="नाम_हिन्दी.mp4", kind="rate", fps="30", seconds=0.5, width=160, height=90)
    add(name="clip_🎬.mp4", kind="rate", fps="30", seconds=0.5, width=160, height=90)

    # fill to about 150 with rate / size / channel variants
    n = 0
    while len(items) < 150:
        fps = ["24000/1001", "24", "25", "30000/1001", "30", "60000/1001"][n % 6]
        w = 80 + (n % 9) * 2
        h = 46 + (n % 7) * 2
        if w % 2:
            w += 1
        if h % 2:
            h += 1
        add(
            name="fill_%03d.mp4" % n,
            kind="rate",
            fps=fps,
            seconds=0.4,
            width=w,
            height=h,
            channels=1 if n % 5 == 0 else 2,
            sample_rate=44100 if n % 4 == 0 else 48000,
        )
        n += 1
    return items
