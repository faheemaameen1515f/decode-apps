# Y1 voice repair — hard cases

These are the cases the tests must cover. A repair that "sounds processed" on clean speech is a fail.

## Leave clean voice alone
- Clean harmonic voice, no defects: output equals input, damage near 0, no strong proposals.
- Quiet room tone in pauses, still below the noise gate: do not denoise.
- Natural /s/ and /sh/ at a normal level: do not de-ess into a lisp.
- Male f0 near 100–150 Hz with harmonics at 50/60 Hz multiples: do not treat the voice as hum.
- Loud but unclipped peaks: do not "declip".
- Short room with no delayed copy: do not invent an echo repair.

## Mouth clicks
- 1–3 sample spike in the middle of a vowel: detect and fill, leave the vowel.
- Click in a pause: detect and fill.
- Two clicks 20 ms apart: both repaired.
- A /t/ burst lasting 8–15 ms: not a click.
- Click at the first or last sample: no crash, no wrap-around.

## Plosives
- Low-frequency burst after a short dip, energy mostly under 180 Hz: attenuate the burst.
- Same burst but mid-band speech energy stays: do not high-pass the whole file.
- Plosive at 16 kHz and at 48 kHz.

## Sibilance
- 5–8 kHz noise burst louder than the surrounding speech: reduce that band only in that span.
- After repair the high band is quieter but not gone (no hollow /s/).
- 16 kHz audio: sibilance band must stay below Nyquist.

## Hum
- 50 Hz plus harmonics, present in pauses: notch, speech formants stay.
- 60 Hz plus harmonics: same.
- Hum that is only a single weak 50 Hz line, no harmonics, not in pauses: propose nothing.
- Voice harmonics near 150 Hz must survive a 50 Hz repair.

## Clipped peaks
- Flat tops at the peak, several samples long: reconstruct, peak no longer flat.
- Isolated sample at the max, not flat: not clipping.

## Room echo
- Direct sound plus a copy delayed 25–40 ms: reduce the delayed copy.
- Repair must not make the voice watery (spectral flatness jump) or hollow (high-band collapse).
- If the inverse filter raises damage above the limit, skip the echo repair and say so.

## Broadband noise
- White noise under speech, pauses available: take the print from pauses, reduce pause noise.
- Speech correlation after denoise stays high.
- No pauses: do not guess a print from speech; propose nothing or a very weak repair.
- Musical-noise / watery: gain floor and time smoothing must keep pause residual from tinkling.

## Combined and safety
- Click + hum + noise together: each defect is reduced, clean formants remain.
- Input array is never written.
- Same input gives the same output.
- Empty, one sample, NaN, Inf, wrong sample rate, stereo mistaken as mono: no crash, honest report.
- Parameters outside limits are clamped, not applied raw.
- 16 kHz and 48 kHz both work.
- Words and lines may be missing; if present they are not mutated.

## Precision and recall
- Made-up set with labelled defects and clean clips.
- Prefer a miss over a false repair on clean speech.
- Report precision and recall in NOTES.md from a real run.
