"""Compare two cuts and write a short human change list. Inputs stay unchanged."""

from __future__ import annotations

import math

import numpy as np

PARAM_LIMITS = {
    "move_s": (0.08, 0.02, 0.40),
    "loud_db": (1.5, 0.4, 6.0),
    "colour_delta": (0.06, 0.02, 0.30),
    "picture_delta": (12.0, 4.0, 40.0),
    "max_offset_s": (2.0, 0.2, 8.0),
}


def clamp_params(params):
    src = params or {}
    out = {}
    for name, (default, lo, hi) in PARAM_LIMITS.items():
        v = src.get(name, default)
        try:
            v = float(v)
        except (TypeError, ValueError):
            v = default
        if not math.isfinite(v):
            v = default
        if v < lo:
            v = lo
        if v > hi:
            v = hi
        out[name] = v
    return out


def _norm(w):
    return "".join(ch for ch in str(w).lower() if ch.isalnum())


def _copy_words(words):
    out = []
    for item in words or []:
        out.append(
            {
                "w": _norm(item.get("w", "")),
                "raw": str(item.get("w", "")),
                "a": float(item.get("a", 0.0)),
                "b": float(item.get("b", 0.0)),
            }
        )
    return out


def _change(kind, text, score, why):
    return {"kind": kind, "text": text, "score": float(score), "why": why}


def _lcs_pairs(a, b):
    n, m = len(a), len(b)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            if a[i]["w"] == b[j]["w"] and a[i]["w"]:
                dp[i][j] = 1 + dp[i + 1][j + 1]
            else:
                dp[i][j] = dp[i + 1][j] if dp[i + 1][j] >= dp[i][j + 1] else dp[i][j + 1]
    pairs = []
    i = j = 0
    while i < n and j < m:
        if a[i]["w"] == b[j]["w"] and a[i]["w"]:
            pairs.append((i, j))
            i += 1
            j += 1
        elif dp[i + 1][j] >= dp[i][j + 1]:
            i += 1
        else:
            j += 1
    return pairs


def _prefix_close(a, b):
    if not a or not b:
        return False
    n = min(len(a), len(b))
    same = 0
    for i in range(n):
        if a[i] == b[i]:
            same += 1
        else:
            break
    return same >= 3 and abs(len(a) - len(b)) <= 4


def _audio(cut):
    audio = cut.get("audio") if cut else None
    if audio is None:
        return None
    x = np.array(audio, dtype=np.float64, copy=True)
    if x.ndim != 1:
        x = x.reshape(-1)
    return x


def _rms(x):
    if x is None or x.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(x * x)))


def _db(a, b):
    if a <= 1e-9 or b <= 1e-9:
        return 0.0
    return 20.0 * math.log10(b / a)


def _sound_offset(xa, xb, sr, max_s):
    if xa is None or xb is None or xa.size < 8 or xb.size < 8:
        return None
    hop = max(1, int(sr // 1000))
    ea = xa[::hop]
    eb = xb[::hop]
    ea = ea - float(np.mean(ea))
    eb = eb - float(np.mean(eb))
    max_lag = int(max_s * 1000)
    best = 0
    best_v = -1e18
    for lag in range(-max_lag, max_lag + 1):
        if lag >= 0:
            a = ea[: max(0, ea.size - lag)]
            b = eb[lag : lag + a.size]
        else:
            b = eb[: max(0, eb.size + lag)]
            a = ea[-lag : -lag + b.size]
        n = min(a.size, b.size)
        if n < 8:
            continue
        v = float(np.dot(a[:n], b[:n]))
        if v > best_v:
            best_v = v
            best = lag
    return best / 1000.0


def _frame_sig(frame):
    arr = np.array(frame, dtype=np.float64, copy=True)
    if arr.size == 0:
        return (0.0, 0.0, 0.0)
    if arr.ndim == 3:
        gray = np.mean(arr, axis=2)
    else:
        gray = arr
    if gray.ndim != 2 or gray.shape[1] < 2:
        m = float(np.mean(gray))
        return (m, m, m)
    mid = gray.shape[1] // 2
    return (float(np.mean(gray)), float(np.mean(gray[:, :mid])), float(np.mean(gray[:, mid:])))


def _frame_delta(a, b):
    sa = _frame_sig(a)
    sb = _frame_sig(b)
    return max(abs(sa[i] - sb[i]) for i in range(3))


def compare(old, new, params=None):
    params = clamp_params(params)
    old = old or {}
    new = new or {}
    wa = _copy_words(old.get("words"))
    wb = _copy_words(new.get("words"))
    changes = []

    pairs = _lcs_pairs(wa, wb)
    used_a = set(i for i, _ in pairs)
    used_b = set(j for _, j in pairs)

    # Nearby unmatched words with a shared start are a spelling change.
    leftover_a = [i for i in range(len(wa)) if i not in used_a]
    leftover_b = [j for j in range(len(wb)) if j not in used_b]
    paired_change = []
    taken_b = set()
    for i in leftover_a:
        for j in leftover_b:
            if j in taken_b:
                continue
            if _prefix_close(wa[i]["w"], wb[j]["w"]):
                paired_change.append((i, j))
                taken_b.add(j)
                used_a.add(i)
                used_b.add(j)
                break

    for i, j in pairs:
        dt = wb[j]["a"] - wa[i]["a"]
        if abs(dt) >= params["move_s"]:
            changes.append(
                _change(
                    "moved",
                    "Moved '%s' by %.2f s." % (wa[i]["raw"], dt),
                    0.86,
                    "same word, start time changed",
                )
            )
    for i, j in paired_change:
        changes.append(
            _change(
                "changed",
                "Changed '%s' to '%s'." % (wa[i]["raw"], wb[j]["raw"]),
                0.82,
                "nearby words share a start but not the full spelling",
            )
        )
    for i in range(len(wa)):
        if i not in used_a:
            changes.append(
                _change("removed", "Removed '%s'." % wa[i]["raw"], 0.84, "word only in the old cut")
            )
    for j in range(len(wb)):
        if j not in used_b:
            changes.append(
                _change("added", "Added '%s'." % wb[j]["raw"], 0.84, "word only in the new cut")
            )

    xa = _audio(old)
    xb = _audio(new)
    sr = int(old.get("sr") or new.get("sr") or 16000)
    offset = _sound_offset(xa, xb, sr, params["max_offset_s"])
    if xa is not None and xb is not None:
        ra, rb = _rms(xa), _rms(xb)
        db = _db(ra, rb)
        if abs(db) >= params["loud_db"]:
            direction = "louder" if db > 0 else "quieter"
            changes.append(
                _change(
                    "loudness",
                    "New cut is %.1f dB %s." % (abs(db), direction),
                    0.88,
                    "RMS loudness changed",
                )
            )
        if offset is not None and abs(offset) >= 0.02:
            changes.append(
                _change(
                    "sound_shift",
                    "Sound in the new cut sits %.0f ms later." % (offset * 1000.0)
                    if offset > 0
                    else "Sound in the new cut sits %.0f ms earlier." % (abs(offset) * 1000.0),
                    0.80,
                    "matched by sound correlation",
                )
            )

    ca = old.get("colour") or {}
    cb = new.get("colour") or {}
    if ca or cb:
        keys = ("r", "g", "b")
        delta = 0.0
        for k in keys:
            delta += abs(float(cb.get(k, 1.0)) - float(ca.get(k, 1.0)))
        if delta >= params["colour_delta"]:
            changes.append(
                _change("colour", "Colour grade changed.", 0.83, "RGB gain delta %.2f" % delta)
            )

    fa = old.get("frames") or []
    fb = new.get("frames") or []
    if fa and fb:
        n = min(len(fa), len(fb))
        diffs = 0
        for i in range(n):
            if _frame_delta(fa[i], fb[i]) >= params["picture_delta"]:
                diffs += 1
        if diffs or len(fa) != len(fb):
            changes.append(
                _change(
                    "picture",
                    "Picture changed in %s frame(s)." % (diffs if diffs else abs(len(fa) - len(fb))),
                    0.81,
                    "matched frames by look",
                )
            )

    if not changes:
        changes.append(_change("same", "The two cuts match.", 0.90, "no word, sound, colour, or picture change"))

    changes.sort(key=lambda c: (c["kind"], c["text"]))
    return {
        "changes": changes,
        "sound_offset_s": offset,
        "params": params,
    }
