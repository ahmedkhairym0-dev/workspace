"""table.py WORK                                  the table of proposed cuts, checked, ready to show
table.py WORK --add "4:20.8-4:29.6" --why retake [--action cut|cover|review]   edges move to the nearest silence
table.py WORK --protect "3:36-3:53=hadith"     nothing is cut inside; several: separate with commas
table.py WORK --set "7=cut, 9-12=review, 5=drop, 8=1:03.2-1:06"               change action or times, or drop a row
table.py WORK --broll "6=clips/road.mp4@3"      cover row 6 with this clip from its second 3 (or with a picture)
table.py WORK --approve all | "1-5,8" [--reject "3"]     ONLY after the person has said yes to these rows
Options: --lang ar|en, --rows cut|cover|review"""
import argparse, re, signal, sys
from pathlib import Path
from common import *

signal.signal(signal.SIGPIPE, signal.SIG_DFL)
ap = argparse.ArgumentParser(prog="table.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("work")
for k in ("add", "why", "action", "protect", "set", "broll", "approve", "reject", "lang", "rows"): ap.add_argument("--" + k)
o = ap.parse_args()
A, C = analysis_of(o.work), cuts_of(o.work); rows, total, P = C["rows"], C["duration"], CFG["pauses"]
speech = [(s["from"], s["to"]) for s in A["speech"] if s["words"]]
gone = lambda t: any(p <= t < q for p, q, _ in A["away"])
WHY = {"start": ("قبل أول كلمة", "before the first word"), "end": ("بعد آخر كلمة", "after the last word"), "pause": ("سكتة", "pause"), "look_down": ("باصص لتحت وهو ساكت", "looking down, silent"),
       "look_away": ("باصص بعيد وهو ساكت", "looking away, silent"), "filler": ("آآ / ممم", "filler"), "retake": ("إعادة", "repeated sentence"), "speak_down": ("باصص لتحت وهو بيتكلم", "looking down while speaking"),
       "speak_away": ("باصص بعيد وهو بيتكلم", "looking away while speaking"), "face_hidden": ("الوش مش باين", "face hidden"), "movement": ("حركة أو تغيير جلسة", "movement"), "held_sound": ("صوت ممدود، ممكن آآ", "held sound, maybe a filler"),
       "unclear": ("كلام مش واضح", "unclear speech"), "stutter": ("كلمة متكررة", "repeated word"), "manual": ("وقت إنت حددته", "you named this moment"), "off_topic": ("كلام برّه الموضوع", "off topic")}
NOTE = {"scripture?": ("ممكن يكون جوه آية أو حديث", "may be inside a verse or hadith"), "intentional?": ("ممكن وقفة مقصودة", "maybe on purpose"), "he speaks here": ("فيه كلام هنا", "there is speech here"), "nothing stands out here; look and listen": ("مفيش حاجة واضحة هنا", "nothing stands out here")}
ACT = {"cut": ("قص", "cut"), "cover": ("تغطية", "cover"), "review": ("مراجعة", "review")}
SURE = {"high": ("عالية", "high"), "medium": ("متوسطة", "medium"), "low": ("ضعيفة", "low")}
L = 0 if (o.lang or A["lang"]) == "ar" else 1

def span(t):
    m = re.fullmatch(r"\s*([\d:.]+)\s*[-–]\s*([\d:.]+)\s*", t) or stop(f'write a range like 1:03-1:06, not "{t}"')
    a, b = sec(m[1]), sec(m[2])
    if not 0 <= a < b <= total + .05: stop(f'"{t}" does not fit a file of {clock(total)}')
    return a, min(b, total)
def numbers(t):
    if t.strip() == "all": return {r["n"] for r in rows}
    s = set()
    for x in re.split(r"[,،\s]+", t.strip()):
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", x) or stop(f'row numbers look like 1-5,8, not "{x}"'); s |= set(range(int(m[1]), int(m[2] or m[1]) + 1))
    if bad := s - {r["n"] for r in rows}: stop(f"no row {sorted(bad)}")
    return s
def snap(a, b):
    """Moves the edges of a cut into the silences around it, with the usual padding."""
    before = max((q for p, q in speech if (p + q) / 2 < a or q <= a + .05), default=None); after = min((p for p, q in speech if (p + q) / 2 > b or p >= b - .05), default=None)
    x = 0 if before is None else before + min(P["padding_after_speech"], max(P["smallest_padding"], next((k / 20 for k in range(5) if gone(before + k / 20 + .05)), 1)))
    y = total if after is None else after - min(P["padding_before_speech"], max(P["smallest_padding"], next((k / 20 for k in range(5) if gone(after - k / 20 - .05)), 1)))
    return (round(x, 3), round(y, 3)) if y > x else (a, b)
said = lambda a, b: " ".join(w for w, p, q in A["words"] if p < b and q > a)

changed = False
if o.protect:
    for x in o.protect.split(","):
        t, _, what = x.partition("="); a, b = span(t); C["protected"].append({"from": a, "to": b, "what": what.strip() or "protected"}); changed = True
        inside = lambda r: r["from"] > a - .05 and r["to"] < b + .05
        rows[:] = [r for r in rows if not (inside(r) and r["why"] in ("pause", "retake"))]      # settled: the pauses inside a verse stay
        for r in rows:
            if r["action"] == "cut" and inside(r): r.update(action="review", note="scripture?")
if o.add:
    a, b = span(o.add); act = o.action or "cut"
    if act == "cut": a, b = snap(a, b)
    rows.append({"from": a, "to": b, "why": o.why or "manual", "said": f"[{said(a, b)[:90]}]", "confidence": "medium", "action": act}); changed = True
    if act == "cut": rows[:] = [r for r in rows if r is rows[-1] or not (r["from"] >= a - .01 and r["to"] <= b + .01)]
if o.set:
    for x in o.set.split(","):
        k, _, v = x.partition("="); v = v.strip()
        for r in [r for r in rows if r["n"] in numbers(k)]:
            if v == "drop": rows.remove(r)
            elif v in ACT: r["action"] = v; r.pop("note", None)
            else: r["from"], r["to"] = span(v)
        changed = True
if o.broll:
    for x in o.broll.split(","):
        k, _, v = x.partition("="); f, _, at = v.strip().rpartition("@") if re.search(r"@[\d:.]+$", v.strip()) else (v.strip(), "", "0")
        if not Path(f).expanduser().is_file(): stop(f"no such clip: {f}")
        for r in rows:
            if r["n"] in numbers(k): r["broll"] = {"src": str(Path(f).expanduser().resolve()), "at": sec(at)}; r["action"] = "cover"
        changed = True
if changed:                                                # a doubt inside something that is cut anyway is no longer a question
    rows[:] = [r for r in rows if r["action"] == "cut" or not any(q["action"] == "cut" and q["from"] - .01 <= r["from"] and r["to"] <= q["to"] + .01 for q in rows)]
    save_cuts(o.work, C)

# ---------- is every cut allowed? ----------
problems = []
for r in rows:
    a, b = r["from"], r["to"]
    if r["action"] == "cut":
        for p, q in speech:
            for e in (a, b):
                if p + .03 < e < q - .03 and e not in (0, total): problems.append(f"row {r['n']}: the edge {clock(e)} falls inside speech ({clock(p)}-{clock(q)})" + (" - a word would be cut" if any(s < e - .02 and t > e + .02 for _, s, t in A["words"]) else ""))
        for z in C["protected"]:
            if a < z["to"] - .05 and b > z["from"] + .05 and not (a <= z["from"] and b >= z["to"]): problems.append(f"row {r['n']} cuts inside {z['what']} ({clock(z['from'])}-{clock(z['to'])})")
    if r["action"] == "cover" and not r.get("broll"): problems.append(f"row {r['n']}: no clip chosen yet (--broll {r['n']}=FILE), or set it to review")
problems = list(dict.fromkeys(problems))
if o.approve:
    if problems: stop("not approved, first fix:\n  " + "\n  ".join(problems))
    yes = numbers(o.approve) - (numbers(o.reject) if o.reject else set())
    for r in rows: r["approved"] = stamp(r) if r["n"] in yes and r["action"] != "review" else None
    save_cuts(o.work, C); print("approved:", sum(bool(r["approved"]) for r in rows), "rows;", "not approved:", [r["n"] for r in rows if not r["approved"]]); sys.exit()

show = [r for r in rows if not o.rows or r["action"] == o.rows]
print(("| # | من | إلى | المدة | السبب | الكلام عنده | الثقة | الإجراء |" if not L else "| # | from | to | length | reason | what is said there | confidence | action |") + "\n|---|---|---|---|---|---|---|---|")
for r in show:
    note = f" ({NOTE.get(r['note'], (r['note'],) * 2)[L]})" if r.get("note") else ""
    print(f"| {r['n']} | {clock(r['from'], 1)} | {clock(r['to'], 1)} | {r['to'] - r['from']:.1f} | {WHY.get(r['why'], (r['why'],) * 2)[L]}{note} | {r['said'].replace('|', '/')} | {SURE[r['confidence']][L]} | {ACT[r['action']][L]} |")
after = lambda acts: total - sum(b - a for a, b in merged([r for r in rows if r["action"] in acts], speech, total))
n = {k: sum(r["action"] == k for r in rows) for k in ACT}
print(f"\nقبل: {clock(total, 1)}، بعد: {clock(after(['cut']), 1)} ({n['cut']} قص، {n['cover']} تغطية، {n['review']} مراجعة)" if not L else f"\nbefore: {clock(total, 1)}, after: {clock(after(['cut']), 1)} ({n['cut']} cuts, {n['cover']} covers, {n['review']} to review)")
for z in C["protected"]: print("protected:", clock(z["from"]), clock(z["to"]), z["what"])
if C.get("rotate"): print(f"the picture is turned by {C['rotate']} degrees")
for m in problems: print("FIX:", m)
