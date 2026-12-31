---
name: montage-styles
description: >-
  Edits a video of a person speaking (lesson, talk, podcast, programme episode; above all Arabic and religious) in finished montage styles: timed captions,
  kinetic words, chapter cards, framed speaker with a list, timeline, verse card, comparison, phone and relation scenes, b-roll, zooms, cover and logo
  ending, in 16:9, 9:16 or 1:1. One plan file holds words and seconds; the skill cuts, builds, checks and renders. Use it whenever someone gives a talking
  video and wants it edited, captioned, improved, cut into reels or made like an earlier one, and to name and time the styles of a reference reel or say
  which style fits which second. Arabic cues: مونتاج، منتج الفيديو، طبّق الستايلز، كابشن، كلام على الشاشة، ريلز، هوك، قص الفيديو، زي الحلقة اللي فاتت، الستايل
  ده اسمه إيه. Use it even for a bare "edit this" (اشتغل على الفيديو ده).
---

# Montage styles

A video goes in, an edited video comes out, and everything between is one file, `plan.json`: which seconds stay, the words on screen, and which look runs when.
You make the judgements (what the speaker is doing, which sentence deserves a scene); the scripts do the cutting, layout, animation and checking the same way every time.

```bash
M=~/.claude/skills/montage-styles/scripts/montage      # full path: ImageMagick owns the bare name "montage"
$M                                                     # lists every command
```

Speak to the person in their language and use the Arabic names in `references/styles.md`; they think in "كارت الفصل" and "كابشن حركي", not in `chapter` and `kinetic`.
`assets/catalogue.jpg` shows every look with its Arabic name: give them that picture when they want to choose, or ask what there is.

## The work, in order

### 1. Look and listen

```bash
$M doctor                                              # if something is missing: $M setup (installs for good, no sudo)
$M analyze VIDEO WORK/                                 # sheets, cuts, silences, transcript; about 20 s per minute of speech, in the background for long ones
                                                       # (the very first run fetches the speech model, 1.6 GB, once)
```

Read every `sheet_*.jpg` (what the picture offers: the face's place, burned-in logos and texts, old transitions, footage that can serve as b-roll) and `transcript.txt`.

Then check two things before anything else, because everything later rests on them:

- **`SPOKEN LANGUAGE`.** A downloaded file can carry a dubbed track. If it is not the language the person expects, stop and tell them; an edit on the wrong sound is lost work.
- **Whether it is the right, best copy.** If the folder holds several versions, compare size and sound with `ffprobe`, and say which one you took.

### 2. Decide the edit

Read `references/styles.md`. Go through the transcript sentence by sentence and ask what the speaker is *doing* there; the table at its top turns that into a look. Then thin it out: the "Enough" column and the rhythm rules matter more than any single scene.

- For something longer than about three minutes, make the first one or two minutes first and let the person judge the taste there. Changing a look after nine minutes costs far more than after two.
- If they asked for a plan or want to think together, answer with a table (from–to in seconds, look, words, why) and wait. If they asked for the edit, make it and put the short table in the delivery.
- Look for the hook: the sharpest sentence anywhere in the talk, 2 to 4 seconds, played first.
- Reels: pick stretches of 20 to 60 s that stand alone, start on the strongest sentence and end on a finished thought. A 9:16 crop enlarges a 1080p picture 1.8 times and looks a little soft; ask whether a 4K original exists.

### 3. Write the plan

Read `references/plan.md` (the format) and open `assets/example-plan.json` (a finished two-minute edit). Make one project folder `P/` per output, next to the source, with the analysis inside it, and keep it: the next change is one line in its plan.

```bash
$M captions WORK/ --from 30 --to 130                   # draft lines from the transcript; --max 24 for vertical
$M verse 12:4                                          # verse text with numbered words, for "words" and "marks"
```

- **Correct every caption line by line.** Speech-to-text mishears dialect and mangles verses. The captions are the speaker's own words, dialect included: viewers hear them while they read, so a paraphrase or a "corrected" فصحى feels like a mistake. Trim only stammers and repeats.
- **Qur'an goes in by number, never typed**, not even when you are sure: one wrong mark in a verse is worse than any flaw in the edit. Check that the part and the marks match what the speaker recites. A hadith typed by hand needs its source from the person.
- Take each word's second from `words.txt`; words that land on the voice are most of what makes this look professional.
- Cut inside silences (`silences.txt`). A fast speaker may leave none: then cut where `words.txt` ends the last word, with a `fade_out` of about 0.12. Let the sound lead the picture by a few tenths (`video_in`) where a hard cut would jump.
- Colours and logo come from the person's own identity (`theme`, `logo`). Ask for the logo if none is to be found.

### 4. Build and look

```bash
$M cut P/ && $M build P/ && $M check P/
$M shots P/                                            # a still of every text and scene -> P/shots-1.jpg, shots-2.jpg ...
$M shots P/ 12.4,13.1                                  # or chosen seconds of the EDIT, after a small change
```

`build` prints `LOOK:` lines and the captions it left out because a scene shows the same words. Fix them or decide they are fine; each is a judgement, not an error. `check` must end in `OK`.

Then read every sheet of stills. No check sees what a person sees at once:

- words over the face, or an ornament on it
- two things in one place: caption and label, tag and title, scene and a logo that is in the footage
- Arabic with broken joins, or a line cut at its edge
- a small lonely element in a large empty frame
- the wrong moment: a card about a sentence that has not come yet

Vertical: the band kept free at the top and bottom is where the apps draw their buttons; leave it empty.

### 5. Render and verify

```bash
$M render P/ OUT.mp4                                   # about as long as the video itself; in the background when over a few minutes
$M verify P/ OUT.mp4                                   # length, size, sound against the source, black frames -> P/final.jpg
```

Use `draft` as a third argument for a quick look. `render` refuses to write over a file that exists: give each version a new name and never touch the person's originals. Read `final.jpg` before saying it is done.

### 6. Hand over

Short, in their language: the file, its length, the scenes with their seconds, then what only they can judge:

- the verse and hadith cards, to be compared with a mushaf or the source
- every word on screen that the speaker did not say (chat messages, orders, titles): list them
- the joins, by ear: you cannot hear the result, only measure it
- one question about taste, and what you would do next

When they say something is off, change that line in the plan, run `build` (and `cut` if segments or b-roll changed), then `shots` on the changed seconds before rendering again.

## Taste, briefly

- The speaker is the video. A scene shows what the words mean and then gets out of the way.
- Say no to a look rather than repeat it. "أوفر" is the complaint this kind of edit gets most.
- Prophets are never pictured, in drawings, silhouettes or b-roll. Show what the words name: stars, a road, a well.
- No music unless asked; ask first on religious programmes. Never use another channel's name, logo or artwork.

## Naming the styles of a reference video

When they give a reel and ask what its styles are, run `analyze`, then look closer at each change:

```bash
ffmpeg -ss 21 -t 3 -i VIDEO -vf "fps=8,scale=240:-2,tile=8x3" -frames:v 1 look.jpg      # 24 frames of seconds 21-24
```

Answer in one table, in Arabic:

| من – إلى (ث) | اسم الستايل | بيتعمل إزاي | بيستخدم في إيه | حلو إمتى | كام مرة عشان ما يبقاش أوفر |

Then say which of them this skill already has, and offer to add the rest.

## Adding a look

A look that is missing goes into the skill, so the next video has it: one function under `@style` in `scripts/build.py`, its CSS in `assets/style.css`, a line in both references. Copy the closest existing function. What cost time before:

- Sizes in `u` (1u = 1px when the short side is 1080), text sizes through `fit()`, every position with a `WIDE` and a vertical value.
- Animate a child, never the `.clip` itself. Write both ends of a move with `fro()`. For `clip-path` pass percentages without trailing zeros (`5%`, not `5.00%`), or GSAP jumps.
- `backdrop-filter` sees nothing inside a parent that is fading: the blurred layer fades by itself.
- Append to `covers` when the scene shows the spoken words (captions step aside), to `busy` when it fills the screen, to `shown` for every text (the reading-time check).
- Never split Arabic words into letters.
- Test it in 1920×1080 and 1080×1920, and look at the stills.

For something these looks cannot do, the project folder is an ordinary HyperFrames composition; the `hyperframes` skills cover the rest.

## Files

- `references/styles.md`: which look for which moment, how much is enough, rhythm, colour. Read before planning.
- `references/plan.md`: every key of `plan.json` with examples. Read before writing one.
- `assets/example-plan.json`: a finished edit. `assets/catalogue.jpg`: all looks in one picture.
- `scripts/`: `montage` runs the others. The video never leaves the computer: speech-to-text and rendering run here. Only the verse number goes to quran.com and alquran.cloud; the rest is downloads (setup, the speech model once). HyperFrames runs with its usage tracking off, so send none of the usage notes its own skills mention.
