"""montage verify PROJECT OUT.mp4: length, size, sound against the source, black frames, peak, and a contact sheet."""
import re, subprocess, sys
import numpy as np
from plan import Plan, probe

P, out = Plan(sys.argv[1]), sys.argv[2]
info, bad, RATE = probe(out), 0, 16000


def say(ok, message):
    global bad
    bad += not ok
    print("ok  " if ok else "BAD ", message)


def pcm(file, start, length):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", str(file), "-vn",
                          "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(float)


def shift(x, y):
    """How many ms x runs behind y, and how alike the two are (0 to 1)."""
    n = len(x)
    c = np.fft.irfft(np.fft.rfft(x, 2 * n) * np.conj(np.fft.rfft(y, 2 * n)))
    k = int(c.argmax())
    return (k - 2 * n if k > n else k) * 1000 / RATE, c.max() / np.sqrt((x ** 2).sum() * (y ** 2).sum())


say(abs(info["dur"] - P.total) < .1, f"length {info['dur']:.2f}s (plan {P.total}s)")
say((info["w"], info["h"]) == (P.W, P.H), f"{info['w']}x{info['h']}")
say(abs(info["fps"] - P.fps) < .01, f"{info['fps']} fps")

if P.info["audio"]:
    for s in P.segs:                               # the middle of each segment, against the same seconds of the source
        d = min(8, s["dur"] * .7)
        m = (s["dur"] - d) / 2
        x, y = pcm(out, s["off"] + m, d), pcm(P.source, s["in"] + m, d)
        n = min(len(x), len(y))
        if not n or not x[:n].any() or not y[:n].any():
            say(bool(n) and not y[:n].any(), f"'{s['id']}' is silent there")
            continue
        ms, alike = shift(x[:n], y[:n])
        say(abs(ms) < 45 and alike > .6, f"sound of '{s['id']}': offset {ms:.0f} ms, match {alike:.2f}")
elif not info["audio"]:
    print("     the source has no sound, and neither has the result")

wide = P.W > P.H
cols, rows = (6, 6) if wide else (10, 3)
step = max(.5, info["dur"] / (cols * rows))
look = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-i", out, "-vf", f"fps=1/{step},scale={1920 // cols}:-2,tile={cols}x{rows}",
                         "-frames:v", "1", str(P.dir / "final.jpg")])
log = subprocess.run(["ffmpeg", "-hide_banner", "-i", out, "-vf", "scale=160:-2,blackdetect=d=0.2:pix_th=0.05", "-af", "volumedetect",
                      "-f", "null", "-"] if info["audio"] else
                     ["ffmpeg", "-hide_banner", "-i", out, "-vf", "scale=160:-2,blackdetect=d=0.2:pix_th=0.05", "-f", "null", "-"],
                     stderr=subprocess.PIPE, text=True).stderr
black = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)
say(not black, "no black frames" if not black else "black: " + ", ".join(f"{float(a):.1f}-{float(b):.1f}s" for a, b in black))
if peak := re.search(r"max_volume: (-?[\d.]+)", log):
    say(float(peak[1]) < 0, f"peak {peak[1]} dB")
look.wait()
print("look at", P.dir / "final.jpg")
sys.exit(bool(bad))
