"""render.py WORK [--audio] [--out FILE] [--preset fast]
Cuts every approved row in one pass from the original -> NAME_clean.mp4, or NAME_clean.mp3 (--audio, or a sound file).
Without approved rows it does nothing. A file that exists is never written over."""
import argparse, json, re, subprocess, sys, wave
from fractions import Fraction
from pathlib import Path
from common import *

ap = argparse.ArgumentParser(prog="render.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("work"); ap.add_argument("--audio", action="store_true"); ap.add_argument("--out"); ap.add_argument("--preset")
o = ap.parse_args(); run_in("python_speech")
import numpy as np
A, C, R = analysis_of(o.work), cuts_of(o.work), CFG["render"]; work = Path(o.work).resolve(); src = Path(C["source"]); info = A["info"]
if not src.exists() or src.stat().st_size != A["size"]: stop(f"the original is missing or has changed since the analysis: {src}")
changed = [r["n"] for r in C["rows"] if r.get("approved") and r["approved"] != stamp(r)]
if changed: stop(f"rows {changed} were changed after they were approved; show them again")
use = [r for r in C["rows"] if r.get("approved")]
if not use: stop("no row is approved. Show the table, wait for the answer, then: table.py WORK --approve ...")
sound_only = o.audio or not info["video"]; ext = ".mp3" if sound_only else ".mp4"
dst = Path(o.out).resolve() if o.out else src.parent / f"{src.stem}_clean{ext}"; k = 2
while dst.exists() and not o.out: dst = src.parent / f"{src.stem}_clean_{k}{ext}"; k += 1
if dst.exists(): stop(f"{dst} exists; choose another name")

speech = [(s["from"], s["to"]) for s in A["speech"] if s["words"]]
keep = kept(merged([r for r in use if r["action"] == "cut"], speech, info["duration"]), info["duration"])
rate, ch = info["rate"], info["channels"]
if sound_only: F, step = None, 1
else: F = Fraction(info["fps"]); step = Fraction(rate) / F
if F:                                                      # whole pictures; the sound follows them exactly, so the two never drift apart
    pieces = [[round(a * F), round(b * F)] for a, b in keep]; last = int(info["duration"] * F); pieces = [[a, min(b, last)] for a, b in pieces if min(b, last) > a]
else: pieces = [[round(a * rate), round(b * rate)] for a, b in keep]

# ---------- sound ----------
raw = work / "sound.s16"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-map", "0:a:0", "-af", "aresample=async=1:first_pts=0", "-ac", str(ch), "-ar", str(rate), "-f", "s16le", str(raw)], check=True)
x = np.memmap(raw, "i2", "r").reshape(-1, ch); tmp = work / "sound.wav"; w = wave.open(str(tmp), "wb"); w.setparams((ch, 2, rate, 0, "NONE", ""))
offs, n, done = [], 0, 0; fade = int(rate * R["audio_fade_ms"] / 1000); ramp = np.sin(np.linspace(0, np.pi / 2, fade))[:, None]
for i, (a, b) in enumerate(pieces):
    offs.append(n); n += b - a; want = round(n * step) - done; s = round(a * step); y = x[s:s + want].astype("f4")
    if len(y) < want: y = np.concatenate([y, np.zeros((want - len(y), ch), "f4")])
    m = min(fade, len(y) // 2)
    if a > 0: y[:m] *= ramp[-m:] if m < fade else ramp
    if i + 1 < len(pieces): y[-m:] *= ramp[::-1][:m] if m < fade else ramp[::-1]
    elif b * step < len(x) - rate * .05: q = min(int(rate * R["last_fade_ms"] / 1000), len(y)); y[-q:] *= np.linspace(1, 0, q)[:, None]
    w.writeframes(np.clip(y, -32768, 32767).astype("i2").tobytes()); done += want
w.close(); del x; raw.unlink()
af = []
if R["loudness_lufs"] is not None:
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(tmp), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    af = ["-af", f"volume={R['loudness_lufs'] - float(re.findall(r'I:\s+(-?[\d.]+) LUFS', e)[-1]):.2f}dB,alimiter=limit=0.84:level=0:latency=1,aresample={rate}"]

# ---------- picture ----------
zoomed, covers = [], []
if sound_only:
    subprocess.run(["ffmpeg", "-v", "error", "-n", "-i", str(tmp), *af, "-map_metadata", "-1", "-c:a", "libmp3lame", "-b:a", f"{R['mp3_kbps']}k", str(dst)], check=True); seconds = done / rate
else:
    W, H = (info["height"], info["width"]) if C["rotate"] in (90, 270) else (info["width"], info["height"]); W, H = W // 2 * 2, H // 2 * 2; near = False; state = []
    for i, (a, b) in enumerate(pieces):
        if i and (b - a) / F >= R["zoom_shortest_piece"]: near = not near
        state.append(near)
    for i, (a, b) in enumerate(pieces):
        if state[i]: zoomed.append([offs[i], offs[i] + b - a - 1])
    f = f"{F.numerator}/{F.denominator}"; turn = {0: "", 90: "transpose=1,", 180: "hflip,vflip,", 270: "transpose=2,"}[C["rotate"]]
    even = f"crop={W}:{H}:0:0,"; fc = f"[0:v]fps={f}:start_time=0,select='{'+'.join(f'between(n,{a},{b - 1})' for a, b in pieces)}',setpts=N/({f})/TB,{turn}{even}split[p][q];"
    z = R["zoom"]; zw, zh = round(W * z / 2) * 2, round(H * z / 2) * 2; g = A["gaze"] or {"x": .5, "y": .35}      # the zoom grows from the face, so the head stays in place
    cx, cy = round((zw - W) * min(1, max(0, g["x"]))), round((zh - H) * min(1, max(0, g["y"])))
    on = "+".join(f"between(n,{a},{b})" for a, b in zoomed) or "0"
    fc += f"[q]scale={zw}:{zh}:flags=lanczos,crop={W}:{H}:{cx}:{cy}[r];[p][r]overlay=0:0:enable='{on}'[v0]"; ins, v = ["-i", str(src), "-i", str(tmp)], "v0"
    def place(t):                                          # a second of the original -> a picture of the result
        for (a, b), s in zip(pieces, offs):
            if a <= t * F <= b: return s + round(t * F) - a
            if t * F < a: return s
        return n
    for r in use:
        if r["action"] != "cover": continue
        s, t, c = place(r["from"]), place(r["to"]), r["broll"]
        if t <= s: continue
        still = Path(c["src"]).suffix.lower() in PIC; length = float((t - s) / F)
        if not still and probe(c["src"])["duration"] < c["at"] + length - .05: stop(f"row {r['n']}: the clip is shorter than the {length:.1f} s it has to cover")
        k = len(covers) + 2; ins += (["-loop", "1", "-t", f"{length + .5:.3f}"] if still else ["-ss", str(c["at"]), "-t", f"{length + .5:.3f}"]) + ["-i", c["src"]]
        fc += f";[{k}:v]fps={f},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},setsar=1,setpts=PTS-STARTPTS+{float(s / F):.6f}/TB[c{k}];[{v}][c{k}]overlay=0:0:eof_action=pass:enable='between(n,{s},{t - 1})'[v{k}]"; v = f"v{k}"; covers.append([s, t])
    fc += f";[{v}]setsar={info['sar'].replace(':', '/') if info['sar'] not in ('0:1', 'N/A') else 1},format=yuv420p[out]"
    names = {"color_range": "-color_range", "color_space": "-colorspace", "color_transfer": "-color_trc", "color_primaries": "-color_primaries"}; colour = [y for k, v_ in info["colour"].items() for y in (names[k], v_)]
    if info["colour"].get("color_transfer") in ("smpte2084", "arib-std-b67"): print("NOTE: HDR original; the 8-bit H.264 result can look flatter. Compare a picture with the original")
    subprocess.run(["ffmpeg", "-v", "error", "-n", *ins, "-filter_complex", fc, "-map", "[out]", "-map", "1:a", *af, "-r", f, "-frames:v", str(n), "-c:v", "libx264", "-preset", o.preset or R["preset"], "-crf", str(R["crf"]), *colour,
                    "-c:a", "aac", "-b:a", f"{R['audio_kbps']}k", "-movflags", "+faststart", str(dst)], check=True); seconds = float(n / F)
tmp.unlink()
unit = F if F else rate
(work / "render.json").write_text(json.dumps({"out": str(dst), "sound_only": sound_only, "pieces": [[float(a / unit), float(b / unit)] for a, b in pieces], "at": [float(s / unit) for s in offs], "zoomed": [[float(a / unit), float((b + 1) / unit)] for a, b in zoomed], "covers": [[float(a / unit), float(b / unit)] for a, b in covers], "seconds": seconds}))
print(f"{dst}\n{clock(info['duration'], 1)} -> {clock(seconds, 1)}, {len(pieces)} pieces. Now: python3 {HERE / 'verify.py'} '{work}'")
