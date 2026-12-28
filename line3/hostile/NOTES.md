# Hostile inputs

100 inputs per pack live in this folder as `<pack>.json`. `node make_inputs.js` writes them. `node run.js` loads each pack, runs `correctState` and `set` on every input, checks that the input is not mutated, and also tries NaN, Infinity, 3000 captions, and 3000 fonts.

Result on this machine: all 1000 listed inputs passed, plus the live NaN / Infinity / 3000 cases.

The inputs cover empty, one item, one word, huge text, negative numbers, null numbers, wrong time order, Hindi, emoji, and 3 hour times.
