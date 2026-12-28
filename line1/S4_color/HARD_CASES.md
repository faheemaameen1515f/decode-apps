# S4_color hard cases

1. Identity chain: all defaults, no LUT, no vignette, no grain: output equals input.
2. Exposure +1 stop doubles linear light.
3. Curves as 256-entry tables: identity table leaves values unchanged; a table that maps x to 0 zeros that channel.
4. 3D LUT identity at 17, 33 and 65 points returns the input within tetrahedral interpolation error.
5. LUT size other than 17/33/65 is refused.
6. Grain with the same seed is identical; a different seed changes the picture.
7. Vignette 0 leaves the picture unchanged; vignette 1 darkens corners more than the centre.
8. YUV round trip NV12, I420 and P010 for BT.601, BT.709 and BT.2020, limited and full: RGB error stays small on a smooth gradient.
9. Odd width or height for 4:2:0 is refused.
10. 1x1 is allowed for RGB chain; YUV needs even size.
11. threads 1/2/4 match.
12. Inputs unchanged.
13. Premultiplied input: unpremultiply, grade, premultiply. Alpha 0 stays 0.
14. 200 random sizes for the RGB chain.
