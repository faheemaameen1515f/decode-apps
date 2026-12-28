# Parts for a video editor and a compositor

Every agent works on ONE line: `tasks/LINE_<n>.md` is its complete task. Tell it: **Do tasks/LINE_2.md** (or another number).

Rules for every agent, on top of the task file
- Work on your own branch `line-<n>`, in your own folder `line<n>/` (packs, `deliver/`, `PROGRESS.md` all inside it). Never touch another line's folder or `tasks/`.
- Commit and PUSH the branch after every finished pack. Another program fetches the branch every few minutes: what is not pushed does not exist.
- No pull request is needed. Do not merge into main.
- Do not ask, do not stop until every pack of the line is finished. Started again: read `line<n>/PROGRESS.md` and go on.
- Before you say a pack is finished run its tests once more and write the real numbers in `NOTES.md`.
