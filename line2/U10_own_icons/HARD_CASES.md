# U10 own_icons — hard cases

Written before tests and code.

- At least 220 names.
- Every name unique.
- Every value is a non-empty SVG path string.
- Paths use a 20×20 grid: numbers stay inside 0..20.
- One colour: paths are fill/stroke shapes, no embedded colours.
- Names cover tools and panels named in LINE_2: colour, mixer, project, monitor, scopes, audio editors, multicam, plus transport and edit tools.
- Contact sheet draws every icon at 100, 125, 150, 200 %.
- Unknown name returns empty, does not throw.
- Same name always returns the same path.
- No Adobe marks, no copied icon fonts.
