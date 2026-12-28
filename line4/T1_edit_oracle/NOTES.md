# T1 edit oracle

Reference timeline for finding mistakes in the editor. Pure Python. Times are exact fractions.

## How to use

```text
cd T1_edit_oracle
python test_hard_cases.py
python run_tests.py
python run_hostile.py
python build_cases.py
```

Apply one gesture:

```python
from apply import apply_command
from model import empty_state

state = empty_state()
state = apply_command(state, {
    "op": "insert",
    "time": "0",
    "clips": [{
        "id": "a", "track": "V1", "start": "0",
        "in": "0", "out": "4", "speed": "1",
        "link": None, "media_length": "10", "enabled": True
    }]
})
```

Check rules:

```python
from checker import check_state
print(check_state(state))  # empty list means the rules hold
```

Random commands and shrink:

```python
from generate import generate_commands
from shrink import shrink_commands
cmds = generate_commands(seed=1, count=20)
```

`cases.json` holds 600 fixed cases `{before, command, after, why}`. Rejected edits keep `after` equal to `before` and set `"reject": true`.

Time values are strings: `"3"`, `"1/3"`, `"1001/30000"`. Floats are rejected.

Tracks: V1..V8 and A1..A8. Each track has `locked`, `sync_lock`, `targeted`, `clips`.

Default targets: V1 and A1. Default sync lock: on for every track. A locked track never changes.

## Rules used

- Clip duration = `(out - in) / abs(speed)`.
- Reverse speed: media at the clip start is `out`, media at the clip end is `in`.
- Insert ripples every unlocked track that is targeted or sync-locked. A clip that spans the insert time is split first.
- Overwrite does not ripple.
- Three-point: source in/out plus sequence in, or sequence out (backtimed).
- Four-point: fit-to-fill, speed = source span / sequence span.
- Trim does not move neighbours. Ripple trim keeps the clip start; `to` on the head is the amount cut from the head, in timeline units.
- Roll, slip, slide, rate stretch follow the usual editor meanings. Slide needs touching neighbours.
- Lift leaves a gap. Extract and ripple delete close the gap.
- Linked selection is on by default.
- Markers at or after a ripple point move with the ripple.
- Same input always gives the same output. The input state is not changed.
- `add_transition` needs a cut and enough handles. Nest writes a linked audio clip when audio was selected.

Where public editor docs do not fix a choice, the case is rejected as UNDEFINED (move-insert destination inside the moving clip).

## Measured speed

On this machine (Windows, Python 3.12.10): replay of all 600 cases plus checker took **0.1959 s** (about **0.327 ms** per case). Pack-root tests: **0.380 s**, 71 tests. Hostile run: 100 inputs, 9 ok, 91 clean errors, 0 crashes.

## WHAT DOES NOT WORK

- `add_transition` stores a centered dissolve and checks handles. It does not render pictures.
- Move rearrange packs every clip on that track from the earliest start and removes gaps on that track.
- Ripple trim of the head uses a different `to` meaning than trim of the head. Trim head `to` is a timeline time. Ripple trim head `to` is the amount cut from the head.
- The random generator does not filter illegal commands. Many generated commands fail (missing clip id). Use it with the shrinker after a real failure, not as a clean session.
- The shrinker only drops commands. It does not simplify times or ids.
- Frame rate is not part of the state. Nudge uses a time delta, not a frame count.
- Audio sample alignment is not modelled. Time is continuous fractions, not samples.
- Multi-camera, merged clips, and nested-sequence playback are not modelled. Nest only stores inner clips and a duration.
- This machine has Python 3.12, not 3.13. The code uses only the standard library.
- Hostile inputs that are empty, null, NaN text, or missing clip fields are rejected. They are not repaired into a guessed edit.

## Example

See `example_input.json` and `example_output.json`: insert a 1-long clip at time 2 into a 4-long clip. The long clip splits, the right piece starts at 3.
