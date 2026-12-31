"""montage cut PROJECT: plan.json -> assets/base.mp4 (kept segments, joined) and assets/broll<i>.mp4."""
import re, subprocess, sys
from plan import Plan, probe, stop

P = Plan(sys.argv[1])
A = P.dir / "assets"
A.mkdir(exist_ok=True)
F, W, H = P.fps, P.W, P.H
ENCODE = ["-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-g", str(F), "-pix_fmt", "yuv420p"]   # a keyframe a second: the renderer seeks


# HDR clips (the iPhone's default) come out washed and grey unless they are brought down to ordinary colours
SDR = "zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,"


def cover(focus, zoom=1, hdr=False):
    """Fill the frame; focus = the point (0-1, 0-1) that must survive the crop, zoom > 1 crops closer."""
    x, y = focus
    w, h = round(W * zoom / 2) * 2, round(H * zoom / 2) * 2
    return (f"{SDR if hdr else ''}fps={F},scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={W}:{H}:'max(0,min(iw-{W},iw*{x}-{W}/2))':'max(0,min(ih-{H},ih*{y}-{H}/2))',setsar=1,setpts=PTS-STARTPTS")


view = cover(P.d.get("focus", [.5, .5]), P.d.get("zoom", 1), P.info["hdr"])
if P.d.get("grade"):                          # an ffmpeg colour filter for the speaker, e.g. curves=...; b-roll keeps its own colours
    view += "," + P.d["grade"]
sound = P.info["audio"] > 0
inputs, graph, vs, as_ = [], [], "", ""
for i, s in enumerate(P.segs):
    after = P.segs[i + 1] if i + 1 < len(P.segs) else None
    # video_in: the sound of a segment starts first and the previous picture plays on under it
    frames = round((s["dur"] - (s["vin"] - s["in"]) + (after["vin"] - after["in"] if after else 0)) * F)
    first = round(s["vin"] * F)
    inputs += ["-ss", f"{max(0, (first - .5) / F):.4f}", "-t", f"{frames / F + .5:.3f}", "-i", str(P.source)]
    v = f"[{len(inputs) // 6 - 1}:v]{view}"
    for a, b in P.d.get("freeze", []):         # an old dissolve inside the shot becomes a clean cut
        fa, fb = round(a * F) - first, round(b * F) - first
        if 1 <= fa and fb + 1 < frames:
            mid = (fa + fb) // 2
            for j, (p, q, r) in enumerate(((fa, mid, fa - 1), (mid + 1, fb, fb + 1))):
                t = f"z{i}_{fa}_{j}"
                v += f",split[{t}a][{t}b];[{t}a][{t}b]freezeframes=first={p}:last={q}:replace={r}"
    graph.append(v + f",tpad=stop_mode=clone:stop_duration=1,trim=end_frame={frames},setpts=PTS-STARTPTS[v{i}]")
    vs += f"[v{i}]"
    if sound:
        inputs += ["-ss", f"{s['in']:.4f}", "-t", f"{s['dur'] + .2:.3f}", "-i", str(P.source)]
        fi, fo = s.get("fade_in", .04), s.get("fade_out", .08)
        graph.append(f"[{len(inputs) // 6 - 1}:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,apad,atrim=0:{s['dur']:.4f},"
                     f"afade=t=in:d={fi},afade=t=out:st={s['dur'] - fo:.4f}:d={fo}[a{i}]")
        as_ += f"[a{i}]"
hold = P.tail + .12
graph.append(f"{vs}concat=n={len(P.segs)}:v=1[vc];[vc]tpad=stop_mode=clone:stop_duration={hold}[vo]")
if sound:
    graph.append(f"{as_}concat=n={len(P.segs)}:v=0:a=1[ac];[ac]apad=pad_dur={hold}[ao]")
jobs = [["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(graph), "-map", "[vo]",
         *(["-map", "[ao]", "-c:a", "aac", "-b:a", "256k"] if sound else []), *ENCODE, str(A / "base.mp4")]]

for i, e in enumerate(e for e in P.scenes if e.get("style") == "broll"):
    src = P.file(e["src"]) if e.get("src") else P.source
    if not src.exists():
        stop(f"b-roll not found: {src}")
    need, start = P.T(e["to"], e.get("seg")) - P.T(e["at"], e.get("seg")) + .1, e.get("in", 0)
    hdr = False
    if src.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
        pre = ["-loop", "1", "-framerate", str(F)]
    else:
        pre, clip = ["-ss", str(start)], probe(src)
        left, hdr = clip["dur"] - start, clip["hdr"]
        if left < need - .15:
            stop(f"b-roll at {e['at']} needs {need:.1f}s but {src.name} has {max(0, left):.1f}s after second {start}")
    jobs.append(["ffmpeg", "-v", "error", "-y", *pre, "-t", f"{need:.3f}", "-i", str(src), "-an", "-vf",
                 cover(e.get("focus", [.5, .5]), hdr=hdr), *ENCODE, str(A / f"broll{i}.mp4")])

running = [subprocess.Popen(j) for j in jobs]
if any([p.wait() for p in running]):
    sys.exit("ffmpeg failed")
if sound and P.d.get("loudness") is not None:    # bring the voice to this loudness (LUFS), with the peaks held under -1.5 dB
    base, tmp = A / "base.mp4", A / "base-loud.mp4"
    def loud(p):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-vn", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
        return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1])
    was, gain = loud(base), 0
    for _ in range(3):                           # the limiter takes a little back: correct for it
        gain += P.d["loudness"] - (loud(tmp) if gain else was)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(base), "-c:v", "copy", "-af", f"volume={gain:.2f}dB,alimiter=limit=0.84:level=0:latency=1,aresample=48000",
                        "-c:a", "aac", "-b:a", "256k", str(tmp)], check=True)
    now = loud(tmp); tmp.replace(base)
    print(f"voice: {was:.1f} -> {now:.1f} LUFS ({gain:+.1f} dB)")
print(f"assets ready: {P.total}s, {F} fps, {W}x{H}, {len(jobs) - 1} b-roll")
for s in P.segs:
    print(f"  {s['id']}: source {s['in']:g}-{s['out']:g} -> edit {s['off']:.2f}-{s['off'] + s['dur']:.2f}")
