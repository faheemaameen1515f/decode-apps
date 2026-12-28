# Y4 mistake finder — hard cases

## Must find
- False start: "aaj hum" then the full line "aaj hum baat karenge".
- Repeated beginning: "the mind the mind works".
- Restart in the middle: "baat karenge is baat karenge is baare mein".
- Again words: "again", "dobara", "phir se", "sorry", "ek minute".
- Cough: short broadband burst with no word.
- Breath: quiet noise in a pause, longer than a click.
- Lip smack: very short spike in a pause.
- Off-topic: "hold on", "camera theek", words that do not belong to the nearby line.

## Must keep
- A full sentence said twice on purpose, both complete, no again-word: both survive.
- A normal breath between two good sentences is marked breath only if the audio shows it; it is not a false start.

## Edges
- Empty words, one word, missing audio.
- Hindi/Urdu roman words and English mixed.
- Inputs not mutated.
- Same input, same output.
- Spans have class, confidence, why.
- Precision and recall on made-up takes: prefer a miss over cutting a good sentence.
