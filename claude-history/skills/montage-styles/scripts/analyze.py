"""montage analyze VIDEO WORKDIR: facts, contact sheets, hard cuts, silences, spoken language and a word-timed transcript.

All seconds written here are seconds of the source, also with --from."""
import argparse, json, os, re, subprocess, sys, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw
from plan import probe

ap = argparse.ArgumentParser(prog="montage analyze")
ap.add_argument("video")
ap.add_argument("out")
ap.add_argument("--from", dest="a", type=float, default=0)
ap.add_argument("--to", dest="b", type=float)
ap.add_argument("--lang", help="ar, en, ...; detected when left out")
ap.add_argument("--model", default="large-v3-turbo")
ap.add_argument("--no-speech", action="store_true", help="pictures and silences only")
o = ap.parse_args()
out = Path(o.out)
frames = out / "frames"
frames.mkdir(parents=True, exist_ok=True)
info = probe(o.video)
start, end = o.a, min(o.b or info["dur"], info["dur"])
length = end - start
if length <= 0:
    sys.exit(f"nothing between {start} and {end}: the video is {info['dur']:.1f}s long")
print(f"{info['w']}x{info['h']} {info['fps']}fps {info['dur']:.1f}s, audio tracks: {info['audio']}")
CLIP = ["-ss", str(start), "-t", str(length), "-i", o.video]


def ffmpeg(*args):
    return subprocess.Popen(["ffmpeg", "-hide_banner", "-nostats", "-y", *args], stderr=subprocess.PIPE, text=True)


# ---------- pictures, sound and cuts, side by side ----------
for f in frames.glob("f_*.jpg"):
    f.unlink()
step = max(.5, round(length / 150 * 2) / 2)          # about 150 pictures whatever the length
jobs = [ffmpeg(*CLIP, "-vf", f"fps=1/{step},scale='if(gt(iw,ih),320,200)':-2", str(frames / "f_%04d.jpg")),
        ffmpeg(*CLIP, "-vf", "scale=320:-2,select='gt(scene,0.2)',showinfo", "-an", "-f", "null", "-")]
if info["audio"]:
    jobs.append(ffmpeg(*CLIP, "-vn", "-ac", "1", "-ar", "16000", str(out / "a.wav")))
logs = [j.communicate()[1] for j in jobs]
for j, log in zip(jobs, logs):
    if j.returncode:
        sys.exit("ffmpeg failed:\n" + log[-800:])
cuts = [round(float(x) + start, 2) for x in re.findall(r"pts_time:([\d.]+)", logs[1])]

pictures = sorted(frames.glob("f_*.jpg"))
w, h = Image.open(pictures[0]).size
cols = 1920 // w
rows = max(1, 1300 // (h + 16))
sheets = range(0, len(pictures), cols * rows)
for old in out.glob("sheet_*.jpg"):
    old.unlink()
for k in sheets:
    sheet = Image.new("RGB", (cols * w, rows * (h + 16)))
    draw = ImageDraw.Draw(sheet)
    for j, f in enumerate(pictures[k:k + cols * rows]):
        x, y = j % cols * w, j // cols * (h + 16)
        sheet.paste(Image.open(f), (x, y + 16))
        draw.text((x + 3, y + 2), f"{start + (k + j) * step:.1f}s", fill="yellow")
    sheet.save(out / f"sheet_{k // (cols * rows)}.jpg", quality=84)
print(f"sheets: {len(sheets)} (one picture every {step}s)  hard cuts: {cuts[:60]}{' ...' if len(cuts) > 60 else ''}")
if not info["audio"]:
    print("no sound in this video")
    sys.exit()

# ---------- silences: where a cut is not heard ----------
log = ffmpeg("-i", str(out / "a.wav"), "-af", "silencedetect=n=-36dB:d=0.25", "-f", "null", "-").communicate()[1]
silences = list(zip([float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", log)], [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]))
(out / "silences.txt").write_text("".join(f"{max(0, a) + start:.2f}-{b + start:.2f}\n" for a, b in silences))
print(f"silences: {len(silences)} -> silences.txt")
if o.no_speech:
    sys.exit()

# ---------- speech ----------
import numpy as np
from faster_whisper import WhisperModel

SR = 16000
with wave.open(str(out / "a.wav")) as f:             # read here: some faster-whisper and av pairs crash on file paths
    sound = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768
cores = os.cpu_count() or 4
workers = max(1, min(4, cores // 6))
model = WhisperModel(o.model, device="cpu", compute_type="int8", cpu_threads=max(2, min(6, cores // workers)), num_workers=workers)

heard = {}
for part in (.1, .35, .6, .85):                      # a dubbed file sounds different from what its name says
    a = int(part * length) * SR
    lang, sure = model.detect_language(sound[a:a + 25 * SR])[:2]
    heard[lang] = max(heard.get(lang, 0), sure)
print("SPOKEN LANGUAGE:", ", ".join(f"{k} ({v:.0%})" for k, v in heard.items()))
lang = o.lang or max(heard, key=heard.get)

pieces = [0.0]                                       # split near every 60 s, inside a silence, and run the pieces together
while length - pieces[-1] > 75:
    last = pieces[-1]
    middles = [(a + b) / 2 for a, b in silences if last + 35 < (a + b) / 2 < last + 75]
    pieces.append(min(middles, key=lambda x: abs(x - last - 60)) if middles else last + 60)
pieces.append(length)


def listen(k):
    a, b = pieces[k], pieces[k + 1]
    found, _ = model.transcribe(sound[int(a * SR):int(b * SR)], language=lang, vad_filter=True, word_timestamps=True, condition_on_previous_text=False)
    return [[(w.word.strip(), w.start + a + start, w.end + a + start) for w in s.words] for s in found]


with ThreadPoolExecutor(workers) as pool:
    lines = [x for part in pool.map(listen, range(len(pieces) - 1)) for x in part if x]


def write(name, text):
    (out / name).write_text(text, encoding="utf-8")


write("transcript.txt", "".join(f"[{x[0][1]:.2f}-{x[-1][2]:.2f}] " + " ".join(w for w, _, _ in x) + "\n" for x in lines))
write("words.txt", "".join(" ".join(f"{w}@{a:.2f}" for w, a, _ in x) + f" |{x[-1][2]:.2f}\n" for x in lines))
write("words.json", json.dumps([[[w, round(a, 2), round(b, 2)] for w, a, b in x] for x in lines], ensure_ascii=False))
print(f"transcript ({lang}): {len(lines)} lines -> transcript.txt (sentences), words.txt (each word@second)")
