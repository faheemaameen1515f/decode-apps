# T5 hard cases (written before tests and code)

1. `linear(time, 0, 1, 0, 10)` at time 0.5 is 5.
2. `clamp(value, 0, 1)` clips below 0 and above 1.
3. `ease`, `easeIn`, `easeOut` stay inside the end values and hit the ends.
4. `loopOut("cycle")` repeats the keyed span.
5. `loopOut("pingpong")` reverses on the way back.
6. `loopOut("offset")` adds the span delta each cycle.
7. `loopOut("continue")` follows the end slope.
8. `loopIn` does the same before the first key.
9. `valueAtTime(t)` reads the property at t, not at the current time.
10. `posterizeTime(2)` holds the value for half-second steps when fps is ignored and the step is 1/2.
11. `seedRandom(1, true)` then `random()` is repeatable.
12. `wiggle` with the same seed is repeatable, stays inside amp, and changes smoothly.
13. `toComp` / `fromComp` invert each other on a simple layer.
14. `sourceRectAtTime` returns width and height from the scene.
15. `key(1)` is the first key. `nearestKey(t)` picks the closer key.
16. Text per character: `text.sourceText` length and `character` index.
17. Arrays: `[1,2] + [3,4]` is `[4,6]`. `length` works.
18. Units: a value tagged as degrees stays a number in the case file.
19. Unknown name gives error class `NameError`.
20. 800 cases, each with expression, scene, expected or error class, source link, certainty.
21. Vendor-private random streams are marked certainty `property`, not a fake exact number.
