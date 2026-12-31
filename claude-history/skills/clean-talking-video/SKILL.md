---
name: clean-talking-video
description: Cleans up a recording of a person talking, video or audio, Arabic (Egyptian included) or English. Finds and removes long pauses, silent moments of looking down, at a script or away from the camera, fillers (آآ، ممم، um), repeated or failed takes, and dead time at the start and end; shows a table of proposed cuts, waits for approval, then renders in one pass from the untouched original and verifies it. Use for "remove pauses", "cut the silence", "remove looking down", "remove ums", "tighten this talk", "clean this recording", "cut 1:03 where I look away", and Arabic requests such as شيل السكتات، احذف السكوت، احذف النظر لأسفل، شيل اللي باصص فيه لتحت، شيل الآآ والممم، شيل الإعادات، نضّف الفيديو، نضّف التسجيل. For captions, cards and scenes on the cleaned video use montage-styles afterwards.
---

# Clean a talking video

The scripts measure; you read and judge; the person decides. Nothing is rendered before they say yes to the table.

```bash
S=~/.claude/skills/clean-talking-video/scripts
python3 $S/analyze.py --check        # what is installed. It installs nothing: if something is missing, show the person the command and ask first
```

Speak to the person in their language. All times are times of the original file.

## 1. Analyse

```bash
python3 $S/analyze.py FILE [--times "1:03, 2:10-2:14"] [--broll DIR] [--lang ar] [--work DIR]
```

Takes about as long as a third to a half of the recording; run it in the background. If it is interrupted, the same command goes on where it stopped.

- **Times the person gives.** One moment (`1:03`) is searched two seconds either side for what stands out. A range is taken as it is. If you cannot tell whether "1:03 1:06" is two moments or one range, ask before running.
- **Which file.** If the folder holds a camera file and a separate microphone recording, or several versions, say which one you take. The skill does not join two recordings: sync them first.
- Read every `NOTE:` line. A picture that lies on its side is turned upright: tell the person. "Reading from a script" means the measured normal gaze may be wrong: check `look/`.

## 2. Read and correct the proposal

The proposal is a draft. Read `WORK/transcript.txt` from start to end, and look at every `look/overview-*.jpg` and `look/rows-*.jpg`. Then change `cuts.json` through `table.py`:

```bash
python3 $S/table.py WORK --protect "3:36-3:53=hadith"                 # do this first
python3 $S/table.py WORK --add "4:20.8-4:29.6" --why retake           # edges snap to the silence around them
python3 $S/table.py WORK --set "7=cut, 9-12=review, 5=drop"
python3 $S/table.py WORK --broll "6=clips/road.mp4@3"
```

Row numbers follow time, so they can move after a change: print the table again before the next change.

What only reading can decide:

- **Verses and hadith.** Protect each from its first word to its last, also when the speaker stops in the middle. The script only flags pauses after a lead-in such as «قال تعالى»; once the exact range is protected, set the flagged pauses outside it to `cut`. If you are not sure where one ends, leave the row on `review`.
- **Retakes.** The script finds sentences that begin alike. It misses a new attempt in other words, half sentences, and talk with the cameraman («نعيد تاني؟»): add those. Keep the last *good* take: read both, the last can be the broken one. A sentence repeated for emphasis, or parallel lines («ممكن آية… ممكن آية…»), is not a retake.
- **Pauses with a purpose**: after a question, before the answer, between two ideas. Set them to `review` or drop them, and say in the table that they stay.
- **Meaning.** Read the text on both sides of every cut as one sentence. If it says something the speaker did not say, change the cut.
- **Movements**: touching face, clothes or microphone, turning pages. The script only notices the head moving or the face disappearing. Look for the rest in the overview pictures and add them as `review` rows.
- **Held sounds** are mostly stretched vowels and recitation, not fillers. Drop the ones that belong to a word.

`cut` removes picture and sound together. `cover` keeps the sound and puts a clip of the person's over the picture: only when they gave you clips, never one you found yourself. Eyes away while the voice goes on, and no clip: `review`, which leaves the video as it is.

`FIX:` lines must be gone before you show the table. A cut that falls inside speech or a protected range is refused.

## 3. Show the table and stop

```bash
python3 $S/table.py WORK
```

Show it whole: number, from, to, reason, what is said there, confidence, action, and the length before and after. With more than about 40 rows, group plain pauses in one compact list (`--rows cut` helps), but keep every retake, look-away and review row visible. Name the pauses you keep and why. Then **stop and wait**. Silence, or a comment on another matter, is not a yes.

After the answer, change the rows they rejected or moved, show those again if the change was more than what they asked for, and record exactly what they agreed to:

```bash
python3 $S/table.py WORK --approve all --reject "3,12"
```

A row changed after its approval has to be approved again; the renderer checks.

## 4. Render and verify

```bash
python3 $S/render.py WORK            # NAME_clean.mp4 next to the original; --audio for NAME_clean.mp3 (192 kb/s)
python3 $S/verify.py WORK            # must end in OK; writes report.md
```

In the background for anything over a few minutes. The original is only read, and an existing file is never written over.

When `verify` says `BAD`:

- *joins inside speech*, or a word next to a join under `LISTEN`: transcribe or measure that second; move the edge out with `--set "7=1:03.20-1:06.10"`, ask for approval of that row, render again.
- *eyes not on the camera*: look at the picture there. A blink is fine; otherwise move the edge into the look-away.
- *sound or picture not in place*: do not hand it over. It is a fault in the script, not in the plan.

Words "heard differently" far from any join are the speech recogniser changing its mind; the sound there is a copy of the original.

## 5. Hand over

Short, in their language: the file, length before and after, how many cuts of each kind, what was covered, what was left for them with its seconds, and what you want them to listen to. You cannot hear the result, only measure it: say so for the joins.

When they say something is off ("it cuts too tight", "that was a blink"), change the threshold in `config.json`, then:

```bash
python3 $S/analyze.py --retune WORK  # proposes again in seconds, without listening again; keeps protected ranges, not hand-made rows
```

A cleaned result that exists stays; the next one is called `NAME_clean_2`.

## What it cannot do reliably

Tell the person when it matters for their file:

- **Fillers glued to a word.** Those standing alone between silences are found; «آآ» flowing into the next word is only guessed at and never cut by itself.
- **Hands.** Touching the face, clothes or microphone, and page turning, are found by looking at pictures, one every second or two; short ones slip through.
- **A pause on purpose** against a pause for thought: a guess from the length and the sentence before.
- **Where a verse or hadith ends**: read by you, not measured.
- **Small glances.** Eyes that move a little without the head, glasses with reflections, a face that is small, turned or half in shadow. If the speaker reads from a script most of the time, "normal" is measured wrong.
- **Several people** in the picture: only one face is followed.
- **Strong background noise or music**: silences are measured less exactly, and music makes every cut audible.

## Tuning

`config.json` holds every threshold with an explanation. The usual ones: `pauses.longer_than`, `pauses.padding_*` (larger = calmer), `gaze.eyes_down_offset` and `gaze.head_down_degrees` (smaller = stricter), `render.zoom` (1 = none), `render.loudness_lufs` (-15 to raise a quiet recording; off by default).
