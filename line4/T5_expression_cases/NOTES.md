# T5 expression cases

800 cases for layer expressions. A small engine checks them. No eval, no exec.

## How to use

```text
python T5_expression_cases/build_cases.py
python T5_expression_cases/test_hard_cases.py
python T5_expression_cases/run_hostile.py
```

Each case has `expression`, `scene`, `expected` or `expected_error`, `source`, `certainty`, `why`.

## Rules used

- linear, ease, easeIn, easeOut, clamp
- loopIn / loopOut: cycle, pingpong, offset, continue
- valueAtTime, posterizeTime, key, nearestKey
- seedRandom + random, wiggle
- toComp / fromComp use anchor, scale percent, clockwise rotation, and parents
- sourceRectAtTime from the scene
- text.sourceText, arrays, degrees, frames
- loopOut offset adds a vector delta on array values

## Measured speed

Replay of 800 cases: **0.0161 s**. Pack-root tests: **0.020 s**, 16 tests. Hostile run: 100 inputs, 86 ok, 14 clean errors, 0 crashes.

## WHAT DOES NOT WORK

- wiggle and random use a documented hash noise. They are **not** the vendor stream. Those cases are certainty `property`.
- The engine is a small subset. It is not a full JavaScript language.
- toComp uses a 2D parent chain. It does not project a 3D camera.
- posterizeTime changes `time` for later statements only in this engine.
- nearestKey returns a key object with time and value, not a live key index field.
- Text per-character animation is only sourceText length, not a full text animator.
- cases.json expected values come from this engine. Hand tests are the independent check.

## Example

`linear(time, 0, 1, 0, 10)` at time 0.5 is 5.
