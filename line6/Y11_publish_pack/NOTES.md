# Y11 publish pack

## How to use

```python
import publish
result = publish.pack(words, lines, shorts=shorts, title="Dar kyun lagta hai")
print(result["chapters"])
print(result["description"])
print(result["search_words"])
print(result["pinned_question"])
print(result["subtitles_roman"])
print(result["shorts_subtitles"])
print(result["checklist"])
```

Chapters, description, search words, and the pinned question use only words from the transcript. Each Short gets a subtitle file whose times start at 0.

## Measured numbers

Run on this VM, 28 Dec 2026. `python test_publish.py`: all 6 tests passed.

| check | value |
| --- | ---: |
| search words on the made-up talk | precision 1.000, recall 1.000 |
| 80 words, 8 lines, one Short | 0.47 ms |

## Example

`example_input.json` is a short talk that asks "kyun dar lagta hai". `example_output.json` has chapters, a spoken description, search words, the pinned question, roman subtitles, and a shifted Short file.

## WHAT DOES NOT WORK

- Chapter titles are the first five spoken words. They are plain, not a written headline.
- Search words drop a short stop list. A useful short word such as "dar" is kept only because it has 3 letters; "hum" is dropped.
- The pinned question is the first spoken line that looks like a question. If the talk never asks one, the first six words get a question mark.
- Description is the transcript joined with spaces. It is a skeleton, not a finished YouTube description.
- Subtitles group words on the same line, up to 42 characters or 2.4 s. A fast talker can still get a cue that is hard to read on a phone.
- The checklist does not know thumbnail, end screen, or cards. It only checks title, words, chapters, subtitles, description length, and a question.
- Python 3.12 was used here. The line asks for 3.13.
