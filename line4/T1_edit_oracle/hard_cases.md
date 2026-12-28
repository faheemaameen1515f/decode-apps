# T1 hard cases (written before tests and code)

These are the cases a timeline oracle must get right. Each one is later a test.

## Time and media
1. All times are exact fractions. 1/3 + 1/3 + 1/3 == 1. No float drift.
2. Clip duration is (out - in) / abs(speed). Speed 2 halves duration. Speed -1 keeps duration and reverses media.
3. Speed 0 is rejected.
4. in < 0, out > media_length, in >= out are rejected.
5. Negative start is rejected.
6. Reverse clip: media at start is `out`, media at end is `in`.

## Overlap and gaps
7. Two clips on the same track may touch (end == next start) and must not overlap.
8. Same times on different tracks are allowed.
9. Disabled clips still occupy time.

## Insert
10. Insert into empty track places the clip and does not invent other clips.
11. Insert at a clip start shifts that clip and every later clip by the insert duration.
12. Insert in the middle of a clip splits it, then shifts the right piece and later clips.
13. Insert uses only targeted tracks. Untargeted tracks stay, unless sync-locked.
14. Sync-locked untargeted track: clips at or after the insert point shift; a clip spanning the point is split, then the right piece shifts.
15. Locked track never changes, even if targeted or sync-locked.
16. Linked insert writes one clip per given track and they share start, duration, speed, link id.
17. Insert duration is the timeline duration of the inserted clips. Linked clips must share that duration.
18. Markers at or after the insert time move with the ripple. Markers before stay.

## Overwrite
19. Overwrite in a gap just places the clip.
20. Overwrite covering a whole clip deletes that clip.
21. Overwrite covering the head of a clip trims the remaining tail.
22. Overwrite covering the tail of a clip trims the remaining head.
23. Overwrite in the middle of a clip leaves head and tail.
24. Overwrite does not ripple. Sync locks do not move other tracks.
25. Overwrite on a locked targeted track is rejected; state stays unchanged.

## Three-point and four-point
26. Three-point with source in/out and sequence in: duration comes from the source.
27. Three-point with sequence out (backtimed): clip ends at sequence out.
28. Three-point without sequence in or out is rejected.
29. Four-point fit-to-fill: speed = source_duration / sequence_duration, timeline duration equals sequence duration.
30. Four-point with zero sequence duration is rejected.

## Move
31. Move overwrite leaves a gap at the old place and overwrites at the new place.
32. Move insert extracts (closes the gap) then inserts at the destination. If the destination was after the old place on the same track, destination time shifts left by the extracted duration.
33. Move rearrange reorders clips on a track and packs the moved block without overwriting media.
34. Linked selection moves the partner by the same delta.
35. Move that would start before 0 is rejected.

## Trim family
36. Trim tail later: end moves, gap or neighbour limit. Neighbours do not move.
37. Trim head later: start moves, end stays, gap opens on the left.
38. Trim cannot pass a neighbour, cannot pass media ends, cannot make duration <= 0.
39. Ripple trim tail: duration changes, later clips and sync-locked tracks shift by the delta.
40. Ripple trim head: start stays, in-point and duration change, later clips shift.
41. Roll moves the cut: left out and right in change, outer edges stay. Needs handles.
42. Roll with a gap between the two clips is rejected.
43. Slip changes in and out by the same media delta. Start and duration stay. Media bounds hold.
44. Slide moves the clip; previous clip tail and next clip head trim. Outer span stays.
45. Slide without both neighbours touching is rejected.
46. Rate stretch changes duration and speed. Media in/out stay. Later clips do not move (gap or reject if overlap).

## Razor, lift, extract, delete, gap, nudge
47. Razor at a clip edge does nothing.
48. Razor in the middle splits one clip into two with continuous media.
49. Razor all tracks splits every unlocked track at that time.
50. Lift clears [in, out) on targeted tracks and leaves a gap.
51. Extract clears [in, out) and closes the gap on targeted and sync-locked tracks.
52. Ripple delete removes selected clips and closes each gap.
53. Close gap at a hole shifts later clips left by the hole length.
54. Close gap inside a clip is rejected.
55. Nudge moves selection by delta. Hitting a neighbour or time 0 stops the nudge (reject).

## Link, nest, replace, paste
56. Link assigns one link id. Unlink clears it.
57. Linked clips that share start, duration and speed are in sync. After a one-sided trim they are out of sync and the checker reports it.
58. Nest replaces selected clips with one nest clip whose media length is the nest duration.
59. Replace keeps start and timeline duration; new in/out must fit the new media.
60. Paste overwrites at the playhead / given time. Paste insert ripples.

## Checker, generator, shrinker, cases
61. Checker flags overlap, negative time, media overrun, zero duration, unknown track.
62. Same seed gives the same command list. Inputs are not mutated.
63. Shrinker turns a failing list into a shorter failing list.
64. 600 JSON cases: apply(before, command) equals after, or the documented reject leaves before unchanged.
65. Locked-track reject, missing clip, and bad args never change the input state object.
