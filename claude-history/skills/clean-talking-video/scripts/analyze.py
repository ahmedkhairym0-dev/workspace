"""analyze.py FILE [--work DIR] [--times "1:03, 2:10-2:14"] [--broll DIR] [--lang ar] [--rotate 90]
analyze.py --check            what is installed (installs nothing)
analyze.py --retune WORK      propose again with new thresholds, without listening and tracking again

Writes into WORK (default: NAME_clean_work next to the file): analysis.json, transcript.txt, look/*.jpg and cuts.json, the proposal.
The original file is only read. All seconds are seconds of the original."""
import argparse, json, os, re, shutil, subprocess, sys, time
from difflib import SequenceMatcher
from pathlib import Path
from common import *

ap = argparse.ArgumentParser(prog="analyze.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("file", nargs="?"); ap.add_argument("--work"); ap.add_argument("--times", default=""); ap.add_argument("--broll"); ap.add_argument("--lang")
ap.add_argument("--rotate", type=int, choices=(0, 90, 180, 270)); ap.add_argument("--check", action="store_true"); ap.add_argument("--retune", metavar="WORK")
o = ap.parse_args()

if o.check:
    ok = True
    def have(name, good, hint):
        global ok; ok &= bool(good); print("ok  " if good else "MISS", name, "" if good else "-> " + hint)
    lib = lambda py, m: os.path.exists(py) and subprocess.run([py, "-I", "-c", f"import {m}"], capture_output=True).returncode == 0
    for x in ("ffmpeg", "ffprobe"): have(x, shutil.which(x), "install FFmpeg, 6 or later")
    s, v = tool("python_speech"), tool("python_vision")
    have("faster-whisper, numpy, pillow", lib(s, "faster_whisper, numpy, PIL"), f"uv venv -p 3.12 {Path(s).parents[1]} && uv pip install -p {s} faster-whisper numpy pillow")
    have("mediapipe", lib(v, "mediapipe, numpy"), f"uv venv -p 3.12 {Path(v).parents[1]} && uv pip install -p {v} mediapipe")
    have("face model", os.path.exists(tool("face_model")), f"curl -L -o {tool('face_model')} https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task")
    hub = Path(os.environ.get("HF_HOME", Path.home() / ".cache/huggingface")) / "hub"
    have("speech model " + CFG["tools"]["whisper_model"], any(hub.glob(f"*faster-whisper-{CFG['tools']['whisper_model']}/snapshots/*/model.bin")), "it downloads itself on first use, about 1.6 GB")
    sys.exit(0 if ok else 1)
if not (o.file or o.retune): ap.error("give a file")
MOMENT = r"\s*([\d:.٠-٩٫]+)\s*(?:(?:-|–|to|ل|إلى|الى)\s*([\d:.٠-٩٫]+))?\s*"
for t in re.split(r"[,،;\n]+", o.times):                   # before the long listening, not after it
    if t.strip() and not re.fullmatch(MOMENT, t): stop(f'"{t.strip()}": is it one moment, two moments or a range? Ask, then write 1:03, 1:06 or 1:03-1:06')
run_in("python_speech")
import numpy as np
began = time.time()
def done(what): print(f"[{time.time() - began:4.0f}s] {what}", flush=True)
P, S, G, M = CFG["pauses"], CFG["speech"], CFG["gaze"], CFG["movement"]

# ---------- what is in the file: heard and seen once, kept in raw.json ----------
if o.retune:
    work = Path(o.retune).resolve(); raw = json.loads((work / "raw.json").read_text()); src = Path(raw["source"]); info = raw["info"]
    opt = raw["options"]
    if not src.exists(): stop(f"the original has moved: {src}")
else:
    src = Path(o.file).resolve(); info = probe(src)
    if not info["audio"]: stop("this file has no sound")
    work = Path(o.work).resolve() if o.work else src.parent / f"{src.stem}_clean_work"
    if (work / "cuts.json").exists(): stop(f"{work} already holds a proposal. Use --retune on it, or another --work")
    work.mkdir(parents=True, exist_ok=True); opt = {"times": o.times, "broll": os.path.abspath(o.broll) if o.broll else None}
    raw = {"source": str(src), "size": src.stat().st_size, "info": info, "options": opt, "second": {}, "rotate": o.rotate or 0}
    if (work / "raw.json").exists():                       # an analysis that was interrupted goes on where it stopped
        old = json.loads((work / "raw.json").read_text(encoding="utf-8"))
        if (old["source"], old["size"]) == (raw["source"], raw["size"]): raw = {**old, "options": opt}; print("going on with the interrupted analysis")
save_raw = lambda: (work / "raw.json").write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
total = info["duration"]
x = pcm(src); d = level(x); n = len(d)

from faster_whisper.vad import VadOptions, get_speech_timestamps
if "vad" not in raw:
    raw["vad"] = [[round(q["start"] / 16000, 3), round(q["end"] / 16000, 3)] for q in get_speech_timestamps(x, VadOptions(threshold=.5, min_silence_duration_ms=100, speech_pad_ms=0, min_speech_duration_ms=80))]
if not raw["vad"]: stop("no speech found in this file")
said_by_vad = np.zeros(n, bool)
for a, b in raw["vad"]: said_by_vad[int(a * 100):int(b * 100)] = True
voice, floor = float(np.median(d[said_by_vad])), float(max(-90, np.percentile(d[~said_by_vad], 20) if (~said_by_vad).any() else -90))
limit = min(voice - 10, max(floor + S["above_noise_db"], voice - S["below_voice_db"]))
print(f"voice {voice:.0f} dB, background {floor:.0f} dB, anything under {limit:.0f} dB counts as silence")
noisy = voice - floor < S["noisy_below_db"]
if noisy: print("NOTE: noisy recording: loudness cannot tell speech from silence here, so the voice detector decides alone; edges are less exact")

def runs_of(mask, gap):
    r, s = [], None
    for i in range(n + 1):
        v = i < n and mask[i]
        if v and s is None: s = i
        if not v and s is not None:
            if r and s / 100 - r[-1][1] < gap: r[-1][1] = i / 100
            else: r.append([s / 100, i / 100])
            s = None
    return r
# a stretch is speech when the voice detector agrees; its edges come from the loudness, so soft word endings stay whole
islands, noises = [], []
heard = (d > limit) | said_by_vad
if noisy: k = int(S["noisy_margin"] * 100); heard = np.convolve(said_by_vad, np.ones(2 * k + 1), "same") > 0
for a, b in runs_of(heard, S["join_gap"]):
    i, j = int(a * 100), int(b * 100)
    if b - a < .08: continue
    (islands if said_by_vad[i:j].sum() >= 10 else noises).append([a, b])

jobs = []
if "words" not in raw:
    raw["words"], raw["lang"] = transcribe(x, [(p[1], q[0]) for p, q in zip(islands, islands[1:])], o.lang); save_raw()
lang = raw["lang"]; print("language:", lang); done("transcribed")
keys = [f"{a:.2f}-{b:.2f}" for a, b in islands]
if S["second_pass"]:
    miss = [(k, i) for i, k in enumerate(keys) if k not in raw["second"]]
    if miss:
        hint = "آآآ.. ممم.. يعني، آآ، إحنا.." if lang == "ar" else "Um, uh... I, I mean, hmm, so uh..."
        for part in range(0, len(miss), 40):
            some = miss[part:part + 40]; texts, _ = transcribe(x, None, lang, hint, [tuple(islands[i]) for _, i in some])
            raw["second"].update({k: t for (k, _), t in zip(some, texts)}); save_raw()
        done(f"listened again to {len(miss)} stretches")

states, away_runs, base, rows_seen = [], [], None, []
if info["video"]:
    if "faces" not in raw:
        if o.rotate is None:                       # a phone laid on its side, without the flag that says so
            t = [total * q for q in (.15, .3, .45, .6, .75, .9)]; found = {}
            for r in (0, 90, 270, 180):
                got = track(src, work / "tmp", [(q, q + .25) for q in t], r); found[r] = sum(g[1] is not None and abs(g[10]) < 45 for g in got) / max(1, len(got))
                if r == 0 and found[0] >= .5: break
            raw["rotate"] = max(found, key=found.get) if max(found.values()) > found[0] + .3 else 0
            if raw["rotate"]: print(f"NOTE: the picture lies on its side; it stands upright when turned by {raw['rotate']} degrees. Tell the person; cuts.json turns it")
        raw["faces"] = track(src, work / "tmp", [(0, total)], raw["rotate"]); save_raw(); shutil.rmtree(work / "tmp", ignore_errors=True); done("followed the face")
    rows_seen = raw["faces"]
    talk = np.array([r[:9] for r in rows_seen if r[1] is not None and any(a <= r[0] <= b for a, b in islands)], float)
    if len(talk) < 20: print("NOTE: no face could be followed; gaze and movements are not checked"); rows_seen = []
    else:
        q = np.median(talk, 0); base = {k: round(float(q[i]), 3) for k, i in (("down", 1), ("pitch", 3), ("yaw", 4), ("side", 5), ("x", 6), ("y", 7))}
        states, away_runs = away(rows_seen, base)
        spread = np.percentile(talk[:, 3], 75) - np.percentile(talk[:, 3], 25)
        print("normal gaze of this speaker:", base)
        if spread > 2 * G["head_down_degrees"] * .6: print("NOTE: the head goes up and down a lot while talking (reading from a script?); the measured normal may be wrong, check the pictures in look/")

# ---------- text of every stretch ----------
words = raw["words"]; first = [[] for _ in islands]
for w, a, b in words:
    k = min(range(len(islands)), key=lambda i: 0 if islands[i][0] - .15 <= a <= islands[i][1] else min(abs(islands[i][0] - a), abs(islands[i][1] - a))); first[k].append(w)
text = [(raw["second"].get(k) or " ".join(first[i])).strip() for i, k in enumerate(keys)]
filler = re.compile("(" + "|".join(CFG["fillers"]["words"]) + ")", re.I)
is_filler = lambda t: bool(t) and all(filler.fullmatch(re.sub(r"[^\w]", "", re.sub(r"[\u064B-\u065F\u0640]", "", w)) or "-") for w in t.split() if re.sub(r"[^\w]", "", w)) and bool(re.search(r"\w", t))
for i in range(len(islands)):                             # invited to hear fillers, the second pass sometimes hears nothing else
    if is_filler(text[i]) and any(not is_filler(w) for w in first[i]): text[i] = " ".join(first[i])
skip = {}                                                 # stretches that are not words: index -> why
for i, (a, b) in enumerate(islands):
    if is_filler(text[i]) and not [w for w in first[i] if not is_filler(w)]: skip[i] = ("filler", text[i])
    elif not text[i] and b - a < 1.2: skip[i] = ("noise", "")
talking = [i for i in range(len(islands)) if i not in skip]
if not talking: stop("only noises and fillers were found")

zone = []
for i in talking:
    t = " ".join(bare(w) for w in text[i].split())
    before = " ".join(bare(w) for w in " ".join(text[j] for j in talking if j < i and islands[i][0] - islands[j][1] < 3).split()[-4:])
    if any(re.search(p, before + " " + t) for p in CFG["scripture"]["lead_ins"]): zone.append([islands[i][0], islands[i][1] + CFG["scripture"]["zone_seconds"]])
in_zone = lambda a, b: any(a < q and b > p for p, q in zone)

# ---------- proposal ----------
rows = []
def row(a, b, why, action, sure, said="", **more): rows.append({"from": round(max(0, a), 3), "to": round(min(total, b), 3), "why": why, "said": said, "confidence": sure, "action": action, **more})
def seen(a, b, kinds="DA?"):
    """Seconds of looking away inside [a, b]."""
    return sum(max(0, min(b, q) - max(a, p)) for p, q, k in away_runs if k in kinds)
def is_away(t): return any(p <= t < q for p, q, _ in away_runs)
def after(t):                                             # padding behind the last word, shorter when the eyes leave the camera
    k = 0
    while k < P["padding_after_speech"] - 1e-6 and not is_away(t + k + .05): k += .05
    return max(P["smallest_padding"], min(k, P["padding_after_speech"]))
def before(t):
    k = 0
    while k < P["padding_before_speech"] - 1e-6 and not is_away(t - k - .05): k += .05
    return max(P["smallest_padding"], min(k, P["padding_before_speech"]))
tail = lambda i, k=4: " ".join(text[i].split()[-k:]); head = lambda i, k=4: " ".join(text[i].split()[:k])

a = islands[talking[0]][0]; a -= before(a)
if a >= P["smallest_cut"]: row(0, a, "start", "cut", "high", "⟂ " + head(talking[0]))
for i, j in zip(talking, talking[1:]):
    a0, b0 = islands[i][1], islands[j][0]; gap = b0 - a0; gone = seen(a0, b0)
    if gap <= P["longer_than"] and gone < G["longer_than"]: continue
    a, b = a0 + after(a0), b0 - before(b0)
    if b - a < P["smallest_cut"]: continue
    odd = [skip[k] for k in range(i + 1, j) if k in skip]; loud = any(p > a and q < b for p, q in noises)
    fill = " ".join(t for w, t in odd if w == "filler"); why = "filler" if fill else "look_down" if gone >= G["longer_than"] and seen(a0, b0, "D") >= gone / 2 else "look_away" if gone >= G["longer_than"] else "pause"
    sure, action, note = ("medium" if odd or loud else "high"), "cut", ""
    if in_zone(a, b) and gap < 3: action, sure, note = "review", "low", "scripture?"
    elif why == "pause" and gap <= P["maybe_intentional_up_to"] and re.search(r"[؟?:]\W*$|\.\.$|…$", text[i]): action, sure, note = "review", "low", "intentional?"
    row(a, b, why, action, sure, f"{tail(i)} ⟂ {(fill + ' ⟂ ') if fill else ''}{head(j)}", **({"note": note} if note else {}))
z = islands[talking[-1]][1]; z += after(z)
if total - z >= P["smallest_cut"]: row(z, total, "end", "cut", "high", tail(talking[-1]) + " ⟂")

# a sentence that starts again: keep the last take
R = CFG["retakes"]; tok = [(bare(w), i) for i in talking for w in text[i].split() if bare(w) and not filler.fullmatch(bare(w))]
same = lambda p, q: p == q or (len(p) > 2 and SequenceMatcher(None, p, q).ratio() >= .72)
start_at = {}
for k, (_, i) in enumerate(tok): start_at.setdefault(i, k)
settled = -1
for i in talking:
    if i <= settled or i not in start_at: continue
    best = None
    for j in talking:
        if j <= i or j not in start_at: continue
        if islands[j][0] - islands[i][0] > R["look_ahead_seconds"]: break
        A, B = [w for w, _ in tok[start_at[i]:start_at[j]]], [w for w, _ in tok[start_at[j]:]]
        if len(A) < R["smallest_words"]: continue
        k = min(6, len(A)); beginning = sum(any(same(w, v) for v in B[max(0, q - 1):q + 3]) for q, w in enumerate(A[:k])) / k
        if beginning < R["same_start"]: continue
        pool, hit = B[:int(len(A) * 1.5) + 4], 0
        for w in A:
            m = next((q for q, v in enumerate(pool) if same(w, v)), None)
            if m is not None: hit += 1; pool.pop(m)
        if hit / len(A) >= R["repeated_share_to_review"]: best = (j, hit / len(A), " ".join(text[m] for m in talking if i <= m < j), any(same(A[0], v) for v in B[:2]) or len(A) >= 6 and beginning >= .8)
    if best:
        j, share, gone, opens = best; p = max((m for m in talking if m < i), default=None); settled = j - 1
        a = islands[p][1] + after(islands[p][1]) if p is not None else 0
        certain = share >= R["repeated_share_to_cut"] and opens   # a sentence that only ends alike may be a parallel, not a retake
        row(a, islands[j][0] - before(islands[j][0]), "retake", "cut" if certain and not in_zone(islands[i][0], islands[i][0] + .1) else "review", "medium" if certain else "low", f"[{gone[:90]}] ⟂ {head(j, 5)}", share=round(share, 2))
rows = [r for r in rows if r["why"] in ("retake", "start", "end") or not any(q["why"] == "retake" and q["action"] == "cut" and q["from"] - .01 <= r["from"] and r["to"] <= q["to"] + .01 for q in rows)]

broll = sorted(str(f) for f in Path(opt["broll"]).iterdir() if f.suffix.lower() in PIC | {".mp4", ".mov", ".mkv", ".webm", ".m4v"}) if opt["broll"] else []
cut_now = lambda: merged([r for r in rows if r["action"] == "cut"], [islands[i] for i in talking], total)
covered = lambda a, b, c: sum(max(0, min(b, q) - max(a, p)) for p, q in c) >= .7 * (b - a)
if base:
    c = cut_now(); spoken = lambda a, b: " ".join(w for w, p, q in words if p < b and q > a)
    for p, q, k in away_runs:                              # eyes away while the voice goes on: the words stay
        for i in talking:
            a, b = max(p, islands[i][0]), min(q, islands[i][1])
            if b - a >= G["speaking_overlap"] and not covered(a, b, c):
                row(a, b, {"D": "speak_down", "A": "speak_away", "?": "face_hidden"}[k], "cover" if broll and k != "?" else "review", "medium" if k == "D" else "low", spoken(a, b))
    last = None                                            # the head settles somewhere else: a change of posture
    for r, s in zip(rows_seen + [[total] + [None] * 9], states + ["?"]):
        off = r[6] is not None and s == "." and max(abs(r[6] - base["x"]), abs(r[7] - base["y"])) > M["head_shift"]
        if off: last = last or r[0]
        elif last is not None:
            if r[0] - last >= M["longer_than"] and not covered(last, r[0], c): row(last, r[0], "movement", "review", "low", spoken(last, r[0]))
            last = None

def steady(a, b):
    """Longest flat held sound inside [a, b]: the same pitch and the same colour of sound."""
    y = x[int(a * 16000):int(b * 16000)]; f = np.lib.stride_tricks.sliding_window_view(y, 640)[::160] if len(y) > 640 else np.zeros((0, 640))
    if len(f) < 10: return None
    F = np.fft.rfft(f * np.hanning(640), 1280); ac = np.fft.irfft(np.abs(F) ** 2)[:, :400]; lag = 45 + ac[:, 45:230].argmax(1); firm = ac[np.arange(len(f)), lag] > .5 * ac[:, 0]
    mel = np.log(np.abs(F[:, 1:321]).reshape(len(f), 20, 16).mean(2) + 1e-4); mel -= mel.mean(1, keepdims=True); best = (0, 0); s = 0
    for k in range(1, len(f) + 1):
        if k == len(f) or not firm[k] or abs(lag[k] / np.median(lag[s:k]) - 1) > .06 or np.abs(mel[k] - mel[s:k].mean(0)).mean() > .55:
            if k - s > best[1] - best[0] and firm[s]: best = (s, k)
            s = k
    return (a + best[0] / 100, a + best[1] / 100 + .03) if (best[1] - best[0]) / 100 >= CFG["fillers"]["steady_sound_longer_than"] else None
c = cut_now()
for i in talking:
    q = steady(*islands[i])
    if q and not covered(*q, c) and not in_zone(*q): row(*q, "held_sound", "review", "low", " ".join(w for w, p, r in words if p < q[1] + .2 and r > q[0] - .2))
    if not text[i] or (not first[i] and islands[i][1] - islands[i][0] > .5 and not covered(*islands[i], c)): row(*islands[i], "unclear", "review", "low", text[i])
norm = [(bare(w), a, b) for w, a, b in words]
for (w, a, b), (v, p, q) in zip(norm, norm[1:]):
    if w and w == v and p - a < 1 and not covered(a, p, c): row(a, p, "stutter", "review", "low", f"{w} {v}")

# ---------- moments the person named ----------
times = [t for t in re.split(r"[,،;\n]+", opt["times"]) if t.strip()]
for t in times:
    m = re.fullmatch(MOMENT, t)
    a = sec(m[1]); b = sec(m[2]) if m[2] else None
    if (b or a) > total or b is not None and b <= a: stop(f'"{t.strip()}" does not fit a file of {clock(total)}')
    if b is None:                                          # one moment: what stands out within two seconds of it?
        w = CFG["manual"]["search_either_side"]
        near = [(p, q, k) for p, q, k in away_runs if p < a + w and q > a - w] + [(islands[i][1] + after(islands[i][1]), islands[j][0] - before(islands[j][0]), "gap") for i, j in zip(talking, talking[1:]) if islands[i][1] < a + w and islands[j][0] > a - w and islands[j][0] - islands[i][1] > .4] + [(*islands[i], "sound") for i in skip if islands[i][0] < a + w and islands[i][1] > a - w]
        if not near: row(a - .5, a + .5, "manual", "review", "low", " ".join(w_ for w_, p, q in words if p < a + 1 and q > a - 1), note="nothing stands out here; look and listen"); continue
        p, q, _ = min(near, key=lambda r: 0 if r[0] <= a <= r[1] else min(abs(r[0] - a), abs(r[1] - a))); a, b = max(p, a - 6), min(q, a + 6)
    talk_in = sum(max(0, min(b, islands[i][1]) - max(a, islands[i][0])) for i in talking)
    for r in [r for r in rows if r["from"] < b and r["to"] > a and r["why"] != "manual" and r["action"] != "cut"]: rows.remove(r)
    if not any(r["action"] == "cut" and r["from"] <= a + .1 and r["to"] >= b - .1 for r in rows):
        row(a, b, "manual", "cut" if talk_in < .05 else "cover" if broll else "review", "medium", " ".join(w_ for w_, p, q in words if p < b and q > a), **({} if talk_in < .05 else {"note": "he speaks here"}))

# ---------- write ----------
A = {"source": str(src), "size": raw["size"], "info": info, "rotate": raw["rotate"], "lang": lang, "level": {"voice": voice, "background": floor, "limit": limit}, "gaze": base, "away": away_runs, "broll": broll,
     "speech": [{"from": a, "to": b, "text": text[i], "words": i not in skip} for i, (a, b) in enumerate(islands)], "words": words, "scripture_zones": zone}
(work / "analysis.json").write_text(json.dumps(A, ensure_ascii=False), encoding="utf-8")
C = {"source": str(src), "duration": total, "rotate": raw["rotate"], "protected": [], "rows": rows}
if (work / "cuts.json").exists():
    old = cuts_of(work); C["protected"] = old["protected"]; shutil.copy(work / "cuts.json", work / "cuts.previous.json"); print("the earlier proposal is kept in cuts.previous.json; rows changed by hand must be changed again")
save_cuts(work, C)
lines = []
for i, (a, b) in enumerate(islands):
    gone = seen(a, b); flags = [*([skip[i][0].upper()] if i in skip else []), *([f"AWAY {gone:.1f}s"] if gone >= .3 else []), *(["VERSE/HADITH?"] if in_zone(a, b) else [])]
    if i and a - islands[i - 1][1] > P["longer_than"]: lines.append(f"        ({a - islands[i - 1][1]:.2f}s)")
    lines.append(f"{clock(a)}-{clock(b)}  {text[i] or '(no words)'}" + (f"   [{', '.join(flags)}]" if flags else ""))
(work / "transcript.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

if info["video"]:                                          # pictures to judge by eye: the whole talk, and every doubtful row
    from PIL import Image, ImageDraw
    from concurrent.futures import ThreadPoolExecutor
    look = work / "look"; shutil.rmtree(look, ignore_errors=True); look.mkdir()
    turn = {0: "", 90: "transpose=1,", 180: "hflip,vflip,", 270: "transpose=2,"}[raw["rotate"]]; tall = info["height"] > info["width"] if raw["rotate"] in (0, 180) else info["width"] > info["height"]
    w = 150 if tall else 240; h = round(w * (max if tall else min)(info["width"], info["height"]) / (min if tall else max)(info["width"], info["height"]) / 2) * 2
    def shots(a, length, count):
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{length:.3f}", "-i", str(src), "-an", "-vf", f"fps={count / length:.6f},{turn}scale={w}:{h}", "-frames:v", str(count), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        return [Image.frombytes("RGB", (w, h), r[k * w * h * 3:(k + 1) * w * h * 3]) for k in range(len(r) // (w * h * 3))]
    cols = 1950 // w; many = cols * max(1, 1500 // (h + 16)); step = max(1.5, total / (4 * many)); sheets = [i * many * step for i in range(int(total / (many * step)) + 1)]
    def overview(k):
        a = sheets[k]; L = min(many * step, total - a)
        if L < step: return
        got = shots(a, L, max(1, int(L / step))); im = Image.new("RGB", (cols * w, -(-len(got) // cols) * (h + 16))); dr = ImageDraw.Draw(im)
        for q, g in enumerate(got): X, Y = q % cols * w, q // cols * (h + 16); im.paste(g, (X, Y + 16)); dr.text((X + 3, Y + 2), clock(a + q * step, 1), fill="yellow")
        im.save(look / f"overview-{k + 1}.jpg", quality=84)
    doubt = [r for r in C["rows"] if r["action"] != "cut" and r["why"] not in ("pause", "stutter", "held_sound")][:60]
    def strip(r):
        a = max(0, r["from"] - .4); return r, a, shots(a, min(total - a, r["to"] - a + .4), cols)
    with ThreadPoolExecutor(6) as pool: list(pool.map(overview, range(len(sheets)))); strips = list(pool.map(strip, doubt))
    per = max(1, 1500 // (h + 16))
    for k in range(0, len(strips), per):
        im = Image.new("RGB", (cols * w, len(strips[k:k + per]) * (h + 16))); dr = ImageDraw.Draw(im)
        for q, (r, a, got) in enumerate(strips[k:k + per]):
            dr.text((3, q * (h + 16) + 2), f"row {r['n']}  {clock(r['from'])}-{clock(r['to'])}  {r['why']}   (0.4 s before and after)", fill="yellow")
            for m, g in enumerate(got): im.paste(g, (m * w, q * (h + 16) + 16))
        im.save(look / f"rows-{k // per + 1}.jpg", quality=84)
done("proposal written")
count = {k: sum(r["action"] == k for r in rows) for k in ("cut", "cover", "review")}
print(f"{work}\n{count}; read transcript.txt and look/, then: python3 {HERE / 'table.py'} '{work}'")
