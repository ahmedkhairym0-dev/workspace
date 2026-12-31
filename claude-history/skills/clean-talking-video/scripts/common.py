"""Shared by all scripts: settings, tools, times and media facts."""
import json, os, re, subprocess, sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE.parent / "config.json").read_text(encoding="utf-8"))
PIC = {".jpg", ".jpeg", ".png", ".webp"}


def tool(name): return os.path.expanduser(CFG["tools"][name])

def stop(m): sys.exit("STOP: " + m)

def run_in(which):
    """Carries on in the environment that holds the libraries, whatever python started the script."""
    py = tool(which)
    if not os.path.exists(py): stop(f"{py} is missing. Run: python3 {HERE / 'analyze.py'} --check")
    if os.path.abspath(sys.prefix) != os.path.dirname(os.path.dirname(os.path.abspath(py))):
        os.execv(py, [py, *sys.argv])

def sec(x):
    """'1:03', '1:02:03.5' or '63.5' -> seconds"""
    x = x.strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789."))
    if not re.fullmatch(r"(\d+:){0,2}\d+(\.\d+)?", x): stop(f'cannot read the time "{x}"; write 1:03 or 63.5')
    t = 0.0
    for p in x.split(":"): t = t * 60 + float(p)
    return t

def clock(t, digits=2):
    t = max(0, round(t, digits)); h, m = int(t // 3600), int(t % 3600 // 60)
    s = f"{t % 60:0{3 + digits if digits else 2}.{digits}f}"
    return f"{h}:{m:02d}:{s}" if h else f"{m}:{s}"

def out(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: stop(f"{cmd[0]} failed: {r.stderr.strip()[-700:]}")
    return r

def probe(path):
    if not os.path.isfile(path): stop(f"file not found: {path}")
    j = json.loads(out(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]).stdout)
    v = next((s for s in j["streams"] if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    d = {"duration": float(j["format"]["duration"]), "video": bool(v), "audio": bool(a)}
    if a: d.update(rate=int(a["sample_rate"]), channels=min(2, int(a["channels"])))
    if v:
        turn = next((int(x.get("rotation", 0)) for x in v.get("side_data_list", []) if "rotation" in x), 0) % 360
        w, h = (v["height"], v["width"]) if turn in (90, 270) else (v["width"], v["height"])
        r, avg = Fraction(v["r_frame_rate"]), Fraction(v["avg_frame_rate"]) if v["avg_frame_rate"] != "0/0" else 0
        steady = avg and abs(r / avg - 1) < .004
        fps = r if steady else Fraction(avg or r).limit_denominator(1001)
        d.update(width=w, height=h, fps=f"{fps.numerator}/{fps.denominator}", steady=bool(steady), pix=v.get("pix_fmt", ""), sar=v.get("sample_aspect_ratio", "1:1"),
                 colour={k: v[k] for k in ("color_range", "color_space", "color_transfer", "color_primaries") if v.get(k) and v[k] != "unknown"})
    return d

def pcm(path, rate=16000, channels=1, start=0, length=None, dtype="f4"):
    """Sound as numpy, laid out from second 0 of the file even when the sound track starts late."""
    import numpy as np
    fmt = {"f4": "f32le", "i2": "s16le"}[dtype]
    cut = (["-ss", str(start)] if start else []) + (["-t", str(length)] if length else [])
    r = subprocess.run(["ffmpeg", "-v", "error", *cut, "-i", str(path), "-vn", "-af", "aresample=async=1:first_pts=0" if not start else "anull",
                        "-ac", str(channels), "-ar", str(rate), "-f", fmt, "-"], capture_output=True)
    if r.returncode: stop("ffmpeg could not read the sound: " + r.stderr.decode()[-400:])
    x = np.frombuffer(r.stdout, dtype)
    return x.reshape(-1, channels) if channels > 1 else x

def level(x, rate=16000):
    """Loudness in dB every 10 ms, lightly smoothed."""
    import numpy as np
    h = rate // 100; n = len(x) // h
    d = 20 * np.log10(np.sqrt((x[:n * h].reshape(n, h).astype("f4") ** 2).mean(1)) + 1e-6)
    return np.convolve(d, np.ones(3) / 3, "same")

def bare(w):
    """A word without vowels, punctuation or spelling variants, for comparing."""
    w = re.sub(r"[\u064B-\u065F\u0670\u0640\u06D6-\u06ED]", "", w.lower())
    w = re.sub(r"[أإآٱ]", "ا", w).replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return re.sub(r"[^\w]", "", w)

def transcribe(x, silences, lang=None, prompt=None, spans=None):
    """Words with times. `spans`: listen to each span on its own; otherwise the sound is split in silences near every minute."""
    import numpy as np
    from concurrent.futures import ThreadPoolExecutor
    from faster_whisper import WhisperModel
    R, cores = 16000, os.cpu_count() or 4
    workers = max(1, min(4, cores // 6))
    m = WhisperModel(tool("whisper_model"), device="cpu", compute_type="int8", cpu_threads=max(2, min(6, cores // workers)), num_workers=workers)
    total = len(x) / R
    if not lang:
        heard = {}
        for part in (.15, .4, .65, .9):
            a = int(part * max(0, total - 25)) * R; k, p = m.detect_language(x[a:a + 25 * R])[:2]; heard[k] = heard.get(k, 0) + p
        lang = max(heard, key=heard.get)
    if spans is None:
        cut = [0.0]
        while total - cut[-1] > 75:
            mid = [(a + b) / 2 for a, b in silences if cut[-1] + 35 < (a + b) / 2 < cut[-1] + 75]
            cut.append(min(mid, key=lambda t: abs(t - cut[-1] - 60)) if mid else cut[-1] + 60)
        cut.append(total); jobs = list(zip(cut, cut[1:]))
    else: jobs = spans
    def one(j):
        a, b = j; lead = .25 if spans else 0
        y = x[max(0, int((a - (.1 if spans else 0)) * R)):int((b + (.15 if spans else 0)) * R)]
        if spans: y = np.concatenate([np.zeros(int(lead * R), "f4"), y, np.zeros(int(lead * R), "f4")])
        g, _ = m.transcribe(y, language=lang, vad_filter=spans is None, word_timestamps=spans is None, condition_on_previous_text=False, initial_prompt=prompt, without_timestamps=spans is not None,
                            **({"beam_size": 2, "temperature": 0.0} if spans else {}))
        if spans: return " ".join(s.text.strip() for s in g if s.no_speech_prob < .9)
        return [(w.word.strip(), round(w.start + a, 3), round(w.end + a, 3)) for s in g for w in s.words]
    with ThreadPoolExecutor(workers) as pool: r = list(pool.map(one, jobs))
    return (r if spans else [w for p in r for w in p]), lang

def track(video, folder, spans, rotate=0, fps=None):
    """Runs the face tracker over the spans, several at a time -> rows of numbers (see faces.py)."""
    from concurrent.futures import ThreadPoolExecutor
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True)
    fps = fps or CFG["gaze"]["frames_per_second"]; many = max(1, min(10, (os.cpu_count() or 4) // 3)); parts = []
    for a, b in spans:
        n = max(1, round((b - a) / 45)); parts += [(a + (b - a) * i / n, a + (b - a) * (i + 1) / n) for i in range(n)]
    def one(k):
        a, b = parts[k]; f = folder / f"part{k}.json"
        r = subprocess.run([tool("python_vision"), "-I", str(HERE / "faces.py"), str(video), tool("face_model"), f"{a:.3f}", f"{b:.3f}", str(fps), str(rotate), str(f)], capture_output=True, text=True)
        if r.returncode: stop("the face tracker failed: " + r.stderr[-500:])
        rows = json.loads(f.read_text()); f.unlink(); return rows
    with ThreadPoolExecutor(many) as pool: got = list(pool.map(one, range(len(parts))))
    return [r for p in got for r in p]

def away(rows, base):
    """For every tracked picture: '.' to the camera, 'D' down, 'A' to the side, '?' no face. Blinks are taken out."""
    g = CFG["gaze"]; s = []
    for t, down, blink, pitch, yaw, side, *_ in rows:
        if down is None: s.append("?")
        elif down > base["down"] + g["eyes_down_offset"] or pitch > base["pitch"] + g["head_down_degrees"]: s.append("D")
        elif abs(yaw - base["yaw"]) > g["head_turn_degrees"] or side > base["side"] + g["eyes_side_offset"]: s.append("A")
        else: s.append(".")
    runs, i = [], 0
    while i < len(s):
        j = i
        while j < len(s) and (s[j] != ".") == (s[i] != "."): j += 1
        length = rows[j - 1][0] - rows[i][0] + 1 / g["frames_per_second"]
        if s[i] != "." and length <= g["longer_than"] + .001: s[i:j] = "." * (j - i)        # a blink or a glance
        elif s[i] != ".": runs.append([round(rows[i][0], 2), round(rows[i][0] + length, 2), max("DA?", key=s[i:j].count)])
        i = j
    return s, runs

def analysis_of(work):
    f = Path(work) / "analysis.json"
    if not f.exists(): stop(f"no analysis.json in {work}: run analyze.py first")
    return json.loads(f.read_text(encoding="utf-8"))

def cuts_of(work):
    f = Path(work) / "cuts.json"
    if not f.exists(): stop(f"no cuts.json in {work}: run analyze.py first")
    return json.loads(f.read_text(encoding="utf-8"))

def save_cuts(work, c):
    c["rows"].sort(key=lambda r: (r["from"], r["to"]))
    for i, r in enumerate(c["rows"], 1): r["n"] = i
    (Path(work) / "cuts.json").write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")

def stamp(r): return f'{r["from"]:.3f}-{r["to"]:.3f}-{r["action"]}-{(r.get("broll") or {}).get("src", "")}'

def merged(rows, speech, duration):
    """Cut rows -> sorted ranges; two cuts with only a short silent part between them become one."""
    lim, o = CFG["merge_cuts_closer_than"], []
    for a, b in sorted((r["from"], r["to"]) for r in rows):
        a, b = max(0, a), min(duration, b)
        if o and a - o[-1][1] < lim and not any(min(a, y) - max(o[-1][1], x) > .02 for x, y in speech): o[-1][1] = max(b, o[-1][1])
        elif o and a <= o[-1][1]: o[-1][1] = max(b, o[-1][1])
        else: o.append([a, b])
    return o

def kept(cuts, duration):
    k, t = [], 0.0
    for a, b in cuts:
        if a - t > .02: k.append([t, a])
        t = b
    if duration - t > .02: k.append([t, duration])
    return k
