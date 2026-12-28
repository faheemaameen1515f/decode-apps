# S1_pixels hard cases

These cases are written before tests and code. Each one must be covered by a test.

## Shape, memory, and threading

1. 1x1 pictures, 1xN rows, Nx1 columns, odd widths (3, 5, 7, 15, 17, 31, 33).
2. Pointers that are 4-byte aligned but not 32-byte aligned (AVX2 unaligned loads).
3. Row stride larger than width*4 (padding at the end of each row).
4. Non-contiguous numpy arrays (every other pixel, Fortran order, sliced views): copy or refuse, never read the wrong bytes.
5. Empty rectangle (w=0 or h=0): destination stays unchanged.
6. Rectangle partly outside the destination: clip, do not write outside.
7. Rectangle fully outside: destination stays unchanged.
8. Source placed with a negative offset so only a corner overlaps.
9. threads=1, 2, and 4 must give bit-identical results.
10. Two callers at the same time must not share mutable state.
11. Destination overlapping source in memory: refuse (inputs are never changed; overlap would read written pixels).
12. Wrong dtype, wrong channel count, NULL where a picture is required: refuse with an error, do not crash.

## Conversion and alpha

13. uint8 0 and 255 round-trip through float32.
14. float32 values below 0 and above 1 clamp on write to uint8.
15. Premultiply of alpha 0 yields RGB 0.
16. Unpremultiply of alpha 0 yields RGB 0 and does not produce NaN or Inf.
17. Unpremultiply of tiny alpha (1e-8) stays finite.
18. sRGB <-> linear at 0, 1, the knee (0.04045 / 0.0031308), and a dense sweep: max error against the analytic curve below 1/4096.
19. sRGB conversion on premultiplied pixels: unpremultiply, convert RGB, leave alpha, re-premultiply. Alpha 0 stays 0.
20. Values slightly outside 0..1 on the sRGB path stay finite.

## Blend, opacity, matte, rectangle

21. Opacity 0 leaves the destination unchanged.
22. Opacity 1 with opaque source and Normal equals the source (clipped to the rectangle).
23. Fully transparent source leaves destination unchanged for Normal.
24. Fully transparent destination with Normal equals the (opacity-scaled) source.
25. Optional matte all 0, all 1, and mixed; matte size must match the source.
26. Writes happen only inside the given rectangle; pixels outside keep their old values, including padding.
27. Divide by zero: Divide with source channel 0.
28. Color Dodge / Color Burn / Classic variants at 0 and 1.
29. Hard Mix at the 0.5 threshold.
30. Hue / Saturation / Color / Luminosity when backdrop or source is gray (hue is undefined).
31. Dissolve and Dancing Dissolve: same seed (and frame) always gives the same pixels; a different seed changes the pattern.
32. Stencil and Silhouette (alpha and luma) only change coverage, with the documented RGB/alpha rule for premultiplied pixels.
33. Alpha Add and Luminescent Premul with values that would push alpha or RGB above 1.
34. Darker Color / Lighter Color when luminances are equal: keep a documented choice (backdrop).
35. All 38 modes on random premultiplied pixels, compared with the numpy reference (max abs diff 1e-5 for float).
36. AVX2 path and plain C path: max abs diff 1e-6 for float, 0 for uint8.

## Blend mode list (38)

Normal, Dissolve, Dancing Dissolve, Darken, Multiply, Color Burn, Classic Color Burn, Linear Burn, Darker Color, Add, Lighten, Screen, Color Dodge, Classic Color Dodge, Linear Dodge, Lighter Color, Overlay, Soft Light, Hard Light, Linear Light, Vivid Light, Pin Light, Hard Mix, Difference, Classic Difference, Exclusion, Subtract, Divide, Hue, Saturation, Color, Luminosity, Stencil Alpha, Stencil Luma, Silhouette Alpha, Silhouette Luma, Alpha Add, Luminescent Premul.
