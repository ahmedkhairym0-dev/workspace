"""verify.py WORK      checks the result against the original and writes report.md
Lengths, size and frame rate, sync of every piece, words lost at the joins, pauses left, black pictures, and eyes on both sides of every gaze cut."""
import json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from fractions import Fraction
from pathlib import Path
from common import *

run_in("python_speech")
import numpy as np
if len(sys.argv) != 2: sys.exit(__doc__)
work = Path(sys.argv[1]).resolve(); A, C = analysis_of(work), cuts_of(work)
if not (work / "render.json").exists(): stop("nothing rendered yet")
J = json.loads((work / "render.json").read_text()); src, res = C["source"], J["out"]; I, O = A["info"], probe(res); V = CFG["verify"]; bad = []; ear = []
def say(ok, m):
    print("ok  " if ok else "BAD ", m)
    if not ok: bad.append(m)
pieces, at = J["pieces"], J["at"]; joins = at[1:]
def origin(t): k = max(i for i, s in enumerate(at) if s <= t + 1e-6); return pieces[k][0] + t - at[k]

x, y = pcm(src), pcm(res)
if not J["sound_only"]:
    s = {q["codec_type"]: q for q in json.loads(out(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration,nb_frames,start_time", "-of", "json", res]).stdout)["streams"]}
    v, a = float(s["video"]["duration"]), float(s["audio"]["duration"]); say(abs(v - a) < .06, f"picture {v:.3f}s, sound {a:.3f}s"); say(abs(v - J["seconds"]) < .06, f"length as planned ({J['seconds']:.3f}s)")
    w, h = (I["height"], I["width"]) if C["rotate"] in (90, 270) else (I["width"], I["height"]); say(abs(O["width"] - w) < 2 and abs(O["height"] - h) < 2, f"size {O['width']}x{O['height']}"); say(abs(Fraction(O["fps"]) / Fraction(I["fps"]) - 1) < .001, f"{float(Fraction(O['fps'])):.3f} pictures a second")
else: say(abs(O["duration"] - J["seconds"]) < .1, f"length {O['duration']:.2f}s")

# ---------- sync: every piece against its place in the original ----------
def shift(p, q):
    m = min(len(p), len(q)); N = 1 << int(np.ceil(np.log2(2 * m))); X = np.fft.rfft(q[:m], N) * np.conj(np.fft.rfft(p[:m], N)); X /= np.abs(X) + 1e-6; f = np.fft.rfftfreq(N, 1 / 16000); X[(f < 150) | (f > 4000)] = 0
    c = np.fft.irfft(X, N); k = int(c.argmax()); return (k if k < N / 2 else k - N) / 16
off = [shift(x[int(a * 16000):int(min(b, a + 20) * 16000)], y[int(s * 16000):int((s + min(b - a, 20)) * 16000)]) for (a, b), s in zip(pieces, at) if b - a > .6]
if off: say(max(map(abs, off)) < V["sync_limit_ms"], f"sound in place, at most {max(map(abs, off)):.1f} ms away in {len(off)} pieces")
if not J["sound_only"]:
    fps = Fraction(O["fps"]); turn = {0: "", 90: "transpose=1,", 180: "hflip,vflip,", 270: "transpose=2,"}[C["rotate"]]
    def pic(f, t, r=""): return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t):.4f}", "-i", f, "-frames:v", "1", "-vf", r + "scale=96:96", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout, "u1").astype(float)
    plain = [(s + (b - a) / 2, (a + b) / 2) for (a, b), s in zip(pieces, at) if b - a > .6 and not any(p <= s + (b - a) / 2 < q for p, q in J["zoomed"] + J["covers"])][:: max(1, len(pieces) // 12)]
    def compare(p):
        g = float(1 / fps); q = pic(res, round(p[0] * fps) * g - g / 2); e = [np.abs(q - pic(src, round(p[0] * fps) * g + (p[1] - p[0]) + (k - .5) * g, turn)).mean() for k in range(-3, 4)]
        return 0 if e[3] < min(e) + .15 else int(np.argmin(e)) - 3        # a still picture matches its neighbours just as well
    with ThreadPoolExecutor(4) as pool: d = list(pool.map(compare, plain))
    say(all(abs(k) <= 1 for k in d), f"picture in place in {len(d)} samples" + (f", off by {d}" if any(d) else ""))
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", res, "-vf", "scale=160:-2,blackdetect=d=0.03", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    black = [float(t) for t in re.findall(r"black_start:([\d.]+)", e)]; say(not black, "no black pictures" if not black else f"black pictures at {[clock(t) for t in black]} (also black in the original?)")

# ---------- words ----------
speech = [(s["from"], s["to"]) for s in A["speech"] if s["words"]]; edges = [t for p in pieces for t in p]; lev = level(x)
gone = [t for t in edges if 0 < t < I["duration"] - .05 and any(p + .03 < t < q - .03 for p, q in speech)]; say(not gone, "no join falls inside speech" if not gone else f"joins inside speech, listen: {[clock(t) for t in gone]}")
z = level(y); quiet = [(a / 100, b / 100) for a, b in (lambda m: [(p, q) for p, q in zip(np.flatnonzero(np.diff(np.r_[0, m, 0]) == 1), np.flatnonzero(np.diff(np.r_[0, m, 0]) == -1))])((z < A["level"]["limit"]).astype(int))]
heard, _ = transcribe(y, [q for q in quiet if q[1] - q[0] > .25], A["lang"])
inside = lambda t: any(a - .05 <= t <= b + .05 for a, b in pieces)
want = [(w, (p + q) / 2) for w, p, q in A["words"] if bare(w) and inside((p + q) / 2)]; got = [bare(w) for w, *_ in heard if bare(w)]
close = lambda p, q: SequenceMatcher(None, p, q).ratio() >= .6; lost = []
def place(t): return next((s + max(0, min(t, b) - a) for (a, b), s in zip(pieces, at) if t <= b + .05), J["seconds"])
for op, i, j, k, m in SequenceMatcher(None, [bare(w) for w, _ in want], got, autojunk=False).get_opcodes():
    if op in ("equal", "insert"): continue
    rest = "".join(got[max(0, k - 1):m + 1])
    for w, t in want[i:j]:
        b = bare(w)
        if len(b) > 1 and b not in rest and not any(close(b, g) for g in got[max(0, k - 2):m + 2]): lost.append((w, t, place(t)))
near = [q for q in lost if any(abs(q[2] - t) < .7 for t in joins)]
print(f"     {len(want)} words expected, {len(got)} heard, {len(lost)} heard differently, {len(near)} of them next to a join")
if near: ear += [f"{clock(p)} «{w}» ({clock(t)} in the original)" for w, t, p in near]
say(len(got) > .9 * len(want), "the talk is complete" if len(got) > .9 * len(want) else "many words are missing")
left = [(p, q) for p, q in quiet if q - p > CFG["pauses"]["longer_than"] and p > .05 and q < J["seconds"] - .05]
print(f"     pauses over {CFG['pauses']['longer_than']}s still in the result: {len(left)}", [f"{clock(p, 1)} ({q - p:.1f}s)" for p, q in left])
step = [float(np.abs(np.diff(y[int((t - .004) * 16000):int((t + .004) * 16000)])).max(initial=0)) for t in joins]
if step and max(step) > .2: ear += [f"{clock(joins[int(np.argmax(step))])} possible click"]

# ---------- eyes ----------
if not J["sound_only"] and A["gaze"]:
    cuts = [r for r in C["rows"] if r.get("approved") and r["action"] == "cut" and (r["why"] in ("look_down", "look_away", "manual", "retake", "off_topic", "end", "start") or any(p < r["to"] and q > r["from"] for p, q, _ in A["away"]))]
    spots = sorted({round(s, 3) for (a, b), s, (p, q) in zip(pieces[1:], joins, pieces) if any(r["from"] < a + .1 and r["to"] > q - .1 for r in cuts)}); g = V["gaze_check_seconds"]
    if spots:
        spans = [(max(0, t - g), min(J["seconds"], t + g)) for t in spots]; rows = track(res, work / "tmp", spans, 0, 15); (work / "tmp").rmdir(); G = CFG["gaze"]; b = A["gaze"]; wrong = []
        on_word = []; covers = [r for r in C["rows"] if r.get("approved") and r["action"] == "cover"]
        for t in spots:
            for name, r in (("before", [r for r in rows if t - g <= r[0] < t - .02]), ("after", [r for r in rows if t + .02 <= r[0] < t + g])):
                r = [q for q in r if not any(min(q[0], t) < u < max(q[0], t) for u in joins if abs(u - t) > .02) and not any(c["from"] <= origin(q[0]) <= c["to"] for c in covers)]
                off_ = [q for q in r if q[1] is None or q[1] > b["down"] + G["eyes_down_offset"] or q[3] > b["pitch"] + G["head_down_degrees"] or abs(q[4] - b["yaw"]) > G["head_turn_degrees"]]
                if len(off_) / 15 <= G["longer_than"] - .04: continue                      # a blink
                silent = sum(not any(s_["words"] and s_["from"] - .03 <= origin(q[0]) <= s_["to"] + .03 for s_ in A["speech"]) for q in off_) / 15
                (wrong if silent > .15 else on_word).append(f"{clock(t)} {name} the join ({clock(origin(t + (.05 if name == 'after' else -.05)))} in the original)")
        say(not wrong, f"he faces the camera on both sides of {len(spots)} gaze cuts" + (f", except {len(on_word)} where the eyes are down on the word itself" if on_word else "") if not wrong else f"eyes not on the camera while silent: {wrong}")
        if on_word: ear += [f"{q}: eyes away while a word is spoken; cutting it would cut the word" for q in on_word]

# ---------- report ----------
ar = A["lang"] == "ar"; t = lambda a, e: a if ar else e; rows = C["rows"]; done = [r for r in rows if r.get("approved")]
def block(title, rr): return [f"\n## {title} ({len(rr)})"] + [f"- {clock(r['from'], 1)}–{clock(r['to'], 1)}: {r['why']}. {r['said']}" for r in rr]
rep = [f"# {Path(res).name}", "", t(f"المدة: {clock(I['duration'], 1)} ← {clock(J['seconds'], 1)}. الأوقات كلها بتوقيت الملف الأصلي.", f"Length: {clock(I['duration'], 1)} → {clock(J['seconds'], 1)}. All times are times of the original.")]
rep += block(t("اتقص", "Cut"), [r for r in done if r["action"] == "cut"]) + block(t("اتغطى", "Covered"), [r for r in done if r["action"] == "cover"]) + block(t("اتساب ومحتاج مراجعتك", "Left for your review"), [r for r in rows if not r.get("approved")])
rep += [f"\n## {t('الفحص', 'Checks')}", *(f"- ⚠ {m}" for m in bad), *([] if bad else [t("- كل الفحوصات سليمة.", "- All checks passed.")]), *(f"- {t('بص واسمع', 'look and listen')}: {m}" for m in ear)]
(work / "report.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
if ear: print("LOOK AND LISTEN:", *ear, sep="\n  ")
print(f"{'FIX AND RENDER AGAIN' if bad else 'OK'}; report: {work / 'report.md'}"); sys.exit(1 if bad else 0)
