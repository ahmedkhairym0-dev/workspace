# plan.json

One file holds the whole edit: which parts of the source stay, the words on screen, and when each look runs.
`assets/example-plan.json` is a finished two-minute edit in this format; start by copying its shape.

**Contents:** [Times](#times) · [Text](#text) · [Top level](#top-level) · [Words on the footage](#words-on-the-footage) · [Framed speaker](#framed-speaker) · [Full-screen scenes](#full-screen-scenes) · [B-roll](#b-roll) · [Camera](#camera) · [What the build decides by itself](#what-the-build-decides-by-itself)

## Times

- Every time is a **second of the source video**, exactly as `words.txt` shows it. The build converts, so a cut can move without retiming anything.
- `"seg": "hook"` on a scene or caption means its times belong to that segment. Needed for a segment marked `reuse`.
- `"seg": "out"` means the times are already seconds of the finished edit (rare: a logo over the tail).
- `"text@12.3"` gives a piece of text its own moment. Without `@`, items follow each other by a default step; give the real second whenever the speaker says the words, because words landing on the voice are what makes these looks feel edited.

## Text

| Write | Result |
| --- | --- |
| `*word*` | yellow; in kinetic, stacked, title, flow, b-roll `big` and cover: a yellow box that wipes in from the right |
| `~word~` | red; in the same looks: a red box |
| `^word^` | ice blue (coldness, distance) |
| `main\|small` | second line under the first, where a look has one |

Mark whole words, never part of a joined word: a mark inside `الصين` breaks the letters apart. After و or a similar letter that does not join, `و*اللطف*` is fine.

## Top level

```json
{
 "title": "the video's name",
 "source": "../episode.mp4",
 "size": [1920, 1080],
 "burned_logo": "bottom-right",
 "segments": [
  {"id": "hook", "in": 93.8, "out": 97.04, "reuse": true, "fade_out": 0.14},
  {"id": "main", "in": 29.2, "out": 130.4, "video_in": 29.64}
 ],
 "tail": 1.3,
 "captions": "captions.json",
 "scenes": []
}
```

| Key | Meaning |
| --- | --- |
| `source` | path, relative to the project folder or absolute |
| `size` | default follows the source: `[1920,1080]`, `[1080,1920]` or `[1080,1080]`. A reel from a wide video: `[1080,1920]` |
| `focus`, `zoom` | which point survives the crop, as fractions `[x, y]` (the speaker's face, e.g. `[0.46, 0.4]`); `zoom` 1.2 crops closer |
| `fps` | default follows the source |
| `segments` | what stays, in playing order. Leave it out to keep everything. `reuse`: this part also plays later, as a hook does. `video_in`: the sound starts at `in`, the previous picture stays until here. `fade_in`/`fade_out`: sound, in seconds. `scrim: false`: no shade at the bottom, for an old intro with its own graphics |
| `freeze` | `[[94.24, 94.6]]` turns an old cross-dissolve inside the source into a clean cut. Look for one in any reused hook: two faces melt into each other for a few frames |
| `tail` | seconds the last frame holds for the ending: about 1.3 for a closing fade, 3 under an `outro` so its last line can be read |
| `captions` | a list of `[from, to, "text"]` (optional 4th: `seg`), or the path of a file holding that list. The file may cover the whole source: lines from removed parts drop out |
| `burned_logo` | corner of a logo that is already in the picture. Zooms then grow from that corner so it stays whole, and cards keep clear |
| `logo` | your own watermark (on vertical video it steps aside during `pip` and `phone`): `{"src": "logo.png", "corner": "top-left", "width": 150}`; `"over_scenes": false` hides it in every full-screen scene of a vertical video |
| `theme` | colours and font: `{"dark","mid","light"` (background, dark to light)`, "accent","accent2"` (box, coloured text)`, "good","good2","bad","bad2", "font": "path.ttf"}`. Default is teal and gold. Take them from the person's logo |
| `audio` | `[{"src": "x.mp3", "at": 0, "to": 114, "volume": 0.14, "fade_in": 0.4, "fade_out": 0.8}]`; times are edit seconds. About 0.14 sits under a voice |
| `grade` | an ffmpeg colour filter for the speaker (not for b-roll), e.g. `"curves=all='0/0 0.25/0.35 0.5/0.61 1/1'"` for a dark face. Compare stills first; run `cut` after a change |
| `loudness` | brings the voice to this level in LUFS, peaks held under about -1 dB; `-14` for YouTube and reels. Run `cut` after a change |
| `shade` | vertical: the dark ground under the words, `{"from": 50, "mid": 0.42, "full": 66, "end": 0.6}` (percent of the height, strength). The default starts at 36% and covers a large face; on dark clothes start at 50 |
| `end_fade` | `false` stops the closing fade (it is off by itself when there is an outro) |
| `note` | anywhere: a remark for people, ignored. Use it to mark lines the speaker never said |

Every scene needs `style`, `at`, `to`. `"captions": true` keeps the captions running over a scene that would hide them; `false` hides them.

## Words on the footage

```json
{"style": "kinetic", "at": 108.35, "to": 111.2, "lines": ["ولا@108.35 *آخر واحد*@108.7 تفكر تحكي له@109.25", "هو والدك؟@110.2"]}
{"style": "stacked", "at": 262.9, "to": 271.1, "lines": ["يا بني.. *يا حبيبي*@262.98", "لما يكبر.. هيقول *يا أبتِ*@268.7", "وهيقدّر *أبوه*@269.5"]}
{"style": "title", "at": 0.1, "to": 3, "lines": ["*3* أعمال@0.2", "في *رجب*@1.0"]}
{"style": "chapter", "at": 72.25, "to": 76.1, "n": 1, "label": "الوقفة الأولى", "title": "صاحِب ابنك"}
{"style": "pills", "at": 459.4, "to": 463.8, "items": ["العليم|بمن يستحق@460.0", "الحكيم|كل شيء في موضعه@461.2"]}
```

- `kinetic`: one or two lines, two or three word groups each. Text longer than the line shrinks; past a limit the build asks for a split. `"each": true` sizes every line on its own (a short last line gets big); `"bottom": 545` lowers it on vertical video.
- `title`: the hook, larger, with an ornament above it (`"ornament": false` removes it; off on vertical video, where it would land on the face).
- `chapter` also leaves a small tag in the corner until the next chapter: `"tag": "short name"`, `"tag": false` for none, `"tag_to": second` to end it sooner.
- `beside`: `{"style": "beside", "at": 107.4, "to": 113.6, "items": ["cloud@107.46", "scale@110.96"]}` draws one or two icons in the empty space beside the speaker's head, the first on the right, while the captions run on. `top` (u) moves them. Only where the frame has that space: look at the still.
- `pills` sit just above the captions, and may run over a verse card.

## Framed speaker

```json
{"style": "pip", "at": 81.7, "to": 92.05, "title": "الابن لما بيشوف منام..", "marker": "check", "steps": ["بييجي يحكي لوالده@83.1", "والأب بيتقبّل كلامه@86.1"]}
{"style": "pip", "at": 245.4, "to": 249.2, "bg": "warm"}
{"style": "timeline", "at": 167.4, "to": 178.1, "points": ["إبراهيم|مع إسماعيل@168.0", "لقمان|مع ابنه@177.0"]}
```

- `pip` with `steps`: speaker on one side (`"side": "left"` or `"right"`), list on the other; on vertical video the list goes underneath. Up to 4 steps. `marker`: `check`, `cross`, `number`, or `both` (number and a green tick, for the closing recap).
- `pip` with neither title nor steps: only the frame, larger, and the captions run under it. A change of mood; `bg` carries it: `brand` calm, `warm` weight, `cold` distance.
- On vertical video the frame shows head and shoulders; `"cut_top": 0.12` moves the window down when the face sits low. For a larger list: `"text": 56` (long steps take two lines) with `"room": 540` (space under the frame).
- `timeline`: 2 to 4 points, drawn right to left.

## Full-screen scenes

`bg` for all of them: `brand`, `warm`, `cold`, `blur` (the footage, blurred). `light` only for `flow`, `sky` only for `verse`.

```json
{"style": "verse", "at": 473.3, "to": 481.5, "verse": "12:37", "words": "1-15", "marks": ["12-15@479.4"]}
{"style": "verse", "at": 55.8, "to": 70.55, "stars": 11, "stars_at": 57.5, "sun_at": 58.85, "moon_at": 59.5, "dusk_at": 65.7,
 "cards": [{"verse": "12:4", "words": "5-15", "marks": ["8-10@57.8"], "at": 56.0, "to": 62.2},
           {"verse": "12:5", "words": "2-15", "marks": ["2-7 good@63.7", "14-15 bad@69.0"], "at": 62.25}]}
{"style": "verse", "at": 20, "to": 26, "text": "نص الحديث كما في المصدر", "ref": "رواه البخاري", "tag": "قال رسول الله ﷺ"}
```

- Qur'an is named, never typed: `montage verse 12:4` prints the text with its words numbered; `words` picks a part, `marks` highlights word numbers (`gold`, `good`, `bad`) as they are recited. If the two sources differ the build stops until someone checks a mushaf and `"checked": true` is added.
- `text` with `ref` and `tag` is for a hadith or a saying. The build reminds you that its wording and source need checking.
- `"low": true` puts the card under the face and leaves the footage clear: the speaker stays in the picture. Cream for Qur'an, white for a hadith or a saying. Keep it to three lines or fewer.
- `lines` instead of `text` shows a long quotation part by part: `"lines": ["مَنْ قَامَ بِعَشْرِ آيَاتٍ@195 لَمْ يُكْتَبْ مِنَ الْغَافِلِينَ@196.7", ...]`; each part is faint until its second. Leave out `ref` when the person wants no source on the card.
- `"spelling": "simple"` at the top of the plan writes every verse in everyday spelling (الْقُرْآنَ, not ٱلْقُرْءَانَ), again from two compared sources. Word numbers can differ (يَا رَبِّ is two words): `montage verse 25:30 --simple`.
- `stars`, `sun_at`, `moon_at`, `dusk_at` draw a night sky above the card. They fit this story; do not carry them to another verse without a reason in its words.

```json
{"style": "flow", "at": 208.6, "to": 217.1, "title": "كلمة واحدة فيها..@209", "cards": ["*الرحمة*@212.9", "و*اللطف*@213.6", "و*الحنان* في الكلام@215.6"]}
{"style": "burst", "at": 437.9, "to": 440.6, "title": "مش بالعصاية@438", "sub": "ربنا بيحب.. ربنا بيكره@439.2", "icon": "heart", "count": 3}
{"style": "split", "at": 312, "to": 322.7, "panels": [
  {"mark": "good", "title": "كل خير@315", "items": ["من الله سبحانه وتعالى@317.2"]},
  {"mark": "bad", "title": "كل شر@319.3", "items": ["من الشيطان@321.5"]}]}
{"style": "phone", "at": 124.55, "to": 128.95, "header": "صاحبي", "messages": ["> شفت منام غريب امبارح!@125.5", "< بجد؟ احكيلي!@126.1"], "texts": ["ييجي يحكي لي *أنا*@126.75"]}
{"style": "phone", "at": 77, "to": 82, "notifications": ["رسالة جديدة|عندك ٣ رسائل@79"], "cross_at": 80.8, "texts": ["موبايل *مقفول*@80.8"]}
{"style": "phone", "at": 7.5, "to": 13, "texts": ["*كام ساعة* في اليوم؟@8.5"], "counter": ["3 ساعات@9.8", "5 ساعات@10.8", "8 ساعات@12"], "counter_label": "مدة استخدام الموبايل"}
{"style": "paper", "at": 73.95, "to": 79.8, "lines": ["المشكلة مش في@74.1 ~الوقت~@75.9", "المشكلة في@76.4 *القلوب*@78.3"]}
{"style": "whiteboard", "at": 141.6, "to": 148.7, "items": ["shield|آية *تمنعك* من ذنب@142.2", "heart|آية *تصبّرك* على بلاء@144.5"]}
{"style": "relation", "at": 111.25, "to": 119.95, "a": "الأب", "b": "الابن", "apart_at": 111.8, "titles": ["علاقة ^جافة^@111.5", "أوامر ~عسكرية~@116.3"], "orders": ["ذاكر!@116.75", "نام!@117.4"]}
{"style": "cover", "at": 0, "to": 2.5, "kicker": "تعلمت من يوسف", "title": "صاحِب|*ابنك*", "sub": "الحلقة الأولى"}
{"style": "outro", "at": 554.7, "to": 558, "logo": "logo.png", "title": "تعلمت من يوسف", "sub": "انتظروا الحلقة الثانية"}
```

- `paper`: `*word*` gets a marker stroke, `~word~` is crossed out in red (never cross out a verse, a hadith or a name). `paper` and `whiteboard` take `"enter": "side"` or `"up"`: they slide in instead of dissolving over the face.
- `whiteboard`: `icon|text@second`, up to four rows; the icon is drawn as its second comes.
- `burst`, `whiteboard`, `beside` and `split` icons: shield, mihrab, heart, book, moon, sun, star, clock, user, users, home, chat, lock, eye, smile, warn, phone, check, x, cloud, scale, door.
- `split`: the first panel stands on the right, so put first what the speaker says first. In a panel, `"icons": "book heart"` draws icons in place of the tick or cross, and `"glow_at": 184` lights it in gold while the others step back.
- `phone`: `>` is the phone's owner, `<` the other side; or a lock screen with `notifications` and a red cross at `cross_at`; or `counter`, screen time as a ring that fills from value to value, the last one in red (each value starts with a number). `"spin": true`: a turning arc and a question mark until the first value.
- `relation`: two people joined by a line; `apart_at` drives them apart and greys the line, `closer_at` brings them together; `orders` fly from `a` to `b`.

## B-roll

```json
{"style": "broll", "at": 39.7, "to": 43.9, "src": "media/lake.mp4", "in": 7.6, "label": "هانغتشو|الصين"}
{"style": "broll", "at": 541.2, "to": 546.2, "src": "media/book.jpg", "big": ["كل حاجة *بتعلّمها لابنك*@543.7", "في السن ده.. *بتنطبع فيه*@544.6"]}
```

Without `src` it is taken from the source itself, from second `in`. Pictures drift slowly by themselves (`"zoom": [1, 1.09]`). `focus` as at the top level. `big` puts large text over it and hides the captions; `label` is a place name. After changing any b-roll or segment run `montage cut` again.

## Camera

```json
{"style": "punch", "at": 99.4, "to": 103.9, "scale": 1.1}
{"style": "push", "at": 93.9, "to": 97.1, "scale": 1.1}
```

`punch` is an instant change of size, placed at the start of a sentence; `push` moves in slowly under a question. 1.08 to 1.14 is enough. `origin` (`"50% 35%"`) sets the point that stays still.

## What the build decides by itself

- Captions step aside for every scene that already shows the words, and the build lists the ones it left out: read that list and make sure the scene really says them.
- Captions over b-roll or a light background get a dark box.
- The chapter tag hides where a frame or a title needs its corner.
- HDR clips from phones are brought down to ordinary colours, lying phone clips are turned upright, 29.97 fps becomes 30.
- `LOOK:` lines name what to fix or accept: text on screen too briefly, two things in one place, designed scenes back to back, more than 14 s without a change, more than 6 s of speech without words, a look used too often, a hand-typed quotation.
- A caption that is half covered by a scene is dropped whole. If its first words are spoken before the scene, split it there.
