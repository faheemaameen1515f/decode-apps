# T3 hard cases (written before tests and code)

1. Frame 0 barcode reads back as 0. Frame 17 reads back as 17. Frame 255 reads back as 255.
2. A blank picture does not decode as a valid frame number.
3. A beep at t=1.0 is found near 1.0. Silence is not a beep.
4. 23.976, 29.97 and 59.94 files report those rates in expected.json.
5. Variable frame rate file has more than one frame duration.
6. Rotated phone file stores a rotation of 90.
7. Odd size 161x91 is kept.
8. A file with no sound has audio stream count 0.
9. Sound that starts later than picture has a positive audio start.
10. Sound longer than picture has audio duration > video duration.
11. 5.1 file has 6 channels. Mono has 1. 44.1 kHz is stored.
12. 10-bit and HLG files are written.
13. Alpha file has an alpha pixel format.
14. One-frame file has exactly one video frame.
15. Cut-off file is shorter than the original.
16. Wrong header file does not start with the original magic.
17. Long GOP, open GOP and B-frame files exist.
18. Edit list / negative first time is recorded when ffmpeg can write it.
19. Names with spaces, Hindi and emoji are created.
20. Zero-byte file has size 0 and expected.json says unreadable.
21. Same seed / same catalog gives the same file list.
22. Reader returns the frame number from a decoded picture, not from the container index alone.
