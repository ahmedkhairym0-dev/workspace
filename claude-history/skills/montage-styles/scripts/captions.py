"""montage captions WORKDIR [--from S --to S --max 34]: words.json -> captions.json, a DRAFT to correct by hand.

Lines break at pauses and sentence ends, stay near one length, and never end on a word that leans on the next one."""
import argparse, json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("dir")
ap.add_argument("--from", dest="a", type=float, default=0)
ap.add_argument("--to", dest="b", type=float, default=1e9)
ap.add_argument("--max", type=int, default=34, help="characters in a line (24 suits a vertical reel)")
ap.add_argument("--out", default="captions.json", help="file name inside WORKDIR")
o = ap.parse_args()
D = Path(o.dir)
out = D / o.out
if out.exists():                                   # it may hold corrections made by hand
    raise SystemExit(f"{out} exists already; give another name with --out")
LEAN = set("من في على عن إلى الى مع بين يا لو إن أن ان لما ما لا مش لم لن كل هذا هذه ده دي هو هي أو او ثم بل قد عشان علشان بعد قبل عند أول و زي اللي الذي التي ولا كان "
           "the a an of to in on for and or with my your his her".split())

lines = []
for seg in json.loads((D / "words.json").read_text(encoding="utf-8")):
    seg = [w for w in seg if o.a - .05 <= w[1] and w[2] <= o.b + .1]
    run = []
    for w in seg:                                  # a real pause always ends a line
        if run and w[1] - run[-1][2] > .35:
            lines.append(run); run = []
        run.append(w)
    if run:
        lines.append(run)


def split(ws):
    """Best split of one phrase into lines (dynamic programming over the break points)."""
    n = len(ws)
    size = lambda i, j: len(" ".join(w[0] for w in ws[i:j]))
    target = size(0, n) / max(1, round(size(0, n) / (o.max * .8) + .25))
    best = [(0, 0)] + [(1e18, 0)] * n
    for j in range(1, n + 1):
        for i in range(j):
            c = size(i, j)
            if c > o.max and j - i > 1:
                continue
            cost = best[i][0] + (c - target) ** 2
            if j < n and ws[j - 1][0].strip("،,.") in LEAN: cost += 400
            if j < n and ws[j - 1][0][-1] in "،,.؟?!؛:": cost -= 60
            if ws[j - 1][2] - ws[i][1] < 1: cost += 250   # gone before it can be read
            if cost < best[j][0]: best[j] = (cost, i)
    out, j = [], n
    while j:
        out.append(ws[best[j][1]:j]); j = best[j][1]
    return out[::-1]


caps = [c for run in lines for c in split(run)]
rows = []
for k, c in enumerate(caps):
    nxt = caps[k + 1][0][1] if k + 1 < len(caps) else 1e9
    rows.append([round(c[0][1], 2), round(min(nxt - .02, c[-1][2] + .3), 2), " ".join(w[0] for w in c)])
out.write_text("[\n" + ",\n".join(" " + json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n", encoding="utf-8")
short = [r for r in rows if r[1] - r[0] < .5 + .3 * len(r[2].split()) and r[1] - r[0] < 1.2]
print(f"{len(rows)} draft lines -> {out}\nCorrect every line against the meaning before using it: speech-to-text mishears, above all in dialect and quoted verses."
      + (f"\n{len(short)} lines are on screen very briefly; merge or shorten: " + ", ".join(f"{r[0]}" for r in short[:20]) if short else ""))
