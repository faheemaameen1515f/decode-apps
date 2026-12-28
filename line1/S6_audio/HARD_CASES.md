# S6_audio hard cases

1. Mix with constant gain: output equals input times gain.
2. Mix with a gain ramp: first sample uses start gain, last sample uses end gain.
3. Mix does not change the source buffers.
4. Resample 48 kHz to 48 kHz is identity within sinc error.
5. Resample 44.1 kHz to 48 kHz keeps a 1 kHz sine near 1 kHz.
6. Resample of a constant stays constant, including the ends.
7. Biquad low-pass cuts a high sine and passes a low sine.
8. Smooth parameter change does not click: output stays finite and continuous.
9. Compressor below threshold leaves the signal; above threshold reduces gain.
10. Limiter keeps true peak at or under the ceiling, including a sample peak that hides an inter-sample peak.
11. Limiter look-ahead delays the output by the look-ahead length.
12. EBU R128: stereo 1 kHz sine at -23 dBFS reads -23 LUFS within 0.2 LU.
13. Silence reads as very low loudness, not NaN.
14. Stretch 1.0x keeps length and pitch. Stretch 0.5x and 2.0x change length and keep a sine near the same frequency.
15. Waveform peaks: min and max of each bin, several zoom levels.
16. Denormal inputs do not produce NaN or Inf.
17. Odd lengths, 1-sample buffers, stereo and the last partial block.
18. threads 1/2/4 match.
19. 200 random sizes compared with the numpy reference.
20. Unaligned and non-contiguous arrays are copied or refused.
