example_dst.npy  float32 (4,4,4) filled with [0.10, 0.20, 0.30, 1.0]
example_src.npy  float32 (4,4,4) zero, with [0.80, 0.10, 0.05, 0.50] in rows 1..2, cols 1..2
call             blend(dst, src, mode=normal, opacity=1, rect=(1,1,2,2))
example_out.npy  the 2x2 block is [0.85, 0.20, 0.20, 1.0]; outside pixels unchanged
