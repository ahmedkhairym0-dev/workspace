"""Loads plan.json. Shared by cut, build and verify.

Times in a plan are seconds of the SOURCE video: the numbers transcript.txt and words.txt show.
Plan.T() turns them into seconds of the edit, so moving a cut never means retiming the scenes."""
import json, re, subprocess, sys
from pathlib import Path


def stop(message):
    sys.exit("plan error: " + message)


def probe(path):
    r = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-of", "json", "-show_entries",
        "format=duration:stream=codec_type,width,height,avg_frame_rate,r_frame_rate,color_transfer:stream_side_data=rotation:stream_tags=rotate",
        str(path)]))
    v = next((s for s in r["streams"] if s["codec_type"] == "video"), {})
    w, h = v.get("width"), v.get("height")
    turn = next((d["rotation"] for d in v.get("side_data_list", []) if "rotation" in d), v.get("tags", {}).get("rotate", 0))
    if abs(int(float(turn))) % 180 == 90:      # phone clips: stored lying down, shown standing
        w, h = h, w
    fps = 0
    for key in ("avg_frame_rate", "r_frame_rate"):
        n, _, d = (v.get(key) or "0/1").partition("/")
        if not fps and float(d or 1) and float(n):
            fps = float(n) / float(d or 1)
    return {"dur": float(r["format"].get("duration", 0)), "w": w, "h": h, "fps": round(fps, 3),
            "audio": sum(s["codec_type"] == "audio" for s in r["streams"]),
            "hdr": v.get("color_transfer") in ("arib-std-b67", "smpte2084")}


def timed(text):
    """'words@12.3 more words@13.1' -> [('words', 12.3), ('more words', 13.1)]; no @ -> [(text, None)]"""
    found = re.findall(r"\s*(.+?)@(\d+(?:\.\d+)?)(?=\s|$)", text)
    return [(t.strip(), float(x)) for t, x in found] if found else [(text.strip(), None)]


class Plan:
    def __init__(self, path):
        self.path = Path(path).expanduser().resolve()
        if self.path.is_dir():
            self.path /= "plan.json"
        self.dir = self.path.parent
        if not self.path.exists():
            stop(f"no {self.path}")
        try:
            self.d = d = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as x:
            stop(f"{self.path.name} line {x.lineno}: {x.msg}")
        if not d.get("source"):
            stop('"source" is missing: the video this plan edits')
        self.source = self.file(d["source"])
        if not self.source.exists():
            stop(f"source not found: {self.source}")
        self.info = i = probe(self.source)
        self.fps = d.get("fps") or max(1, min(60, round(i["fps"] or 25)))   # 29.97 -> 30: sync is by time, so it holds
        ratio = i["w"] / i["h"]
        self.W, self.H = d.get("size") or ([1920, 1080] if ratio > 1.2 else [1080, 1920] if ratio < .8 else [1080, 1080])
        self.scenes = d.get("scenes", [])
        self.tail = self.snap(d.get("tail", 0))
        self.segs, off = [], 0.0
        for n, s in enumerate(d.get("segments") or [{"in": 0, "out": i["dur"]}]):
            a, b = self.snap(s["in"]), self.snap(min(s["out"], i["dur"]))
            v = self.snap(s.get("video_in", a))
            if not 0 <= a < b:
                stop(f"segment {n}: in {s['in']} must come before out {s['out']} (the source is {i['dur']:.1f}s long)")
            if v != a and n == 0:
                stop("the first segment cannot have video_in: there is no earlier picture to play on")
            if not a <= v < b:
                stop(f"segment {n}: video_in must lie between in and out")
            self.segs.append({**s, "id": s.get("id", f"seg{n}"), "in": a, "out": b, "vin": v, "off": off, "dur": b - a})
            off += b - a
        self.end = off                         # where the kept footage ends; the tail holds the last frame
        self.total = round(off + self.tail, 3)

    def snap(self, t):
        return round(t * self.fps) / self.fps

    def file(self, p):
        p = Path(p).expanduser()
        return p if p.is_absolute() else (self.dir / p).resolve()

    def T(self, t, seg=None):
        """Source second -> edit second. seg: a segment id, or "out" when t is already an edit second."""
        if seg == "out":
            return round(t, 3)
        if seg and seg not in [s["id"] for s in self.segs]:
            stop(f'seg "{seg}" does not exist; segments: {", ".join(s["id"] for s in self.segs)}')
        for i, s in enumerate(self.segs):
            extra = self.tail if i == len(self.segs) - 1 else 0
            if (s["id"] == seg if seg else not s.get("reuse")) and s["in"] - .021 <= t <= s["out"] + extra + .021:
                return round(max(0, s["off"] + t - s["in"]), 3)
        stop(f"source second {t} is in no kept segment" + (f' named "{seg}"' if seg else "")
             + "; kept: " + ", ".join(f"{s['id']} {s['in']:g}-{s['out']:g}" for s in self.segs))

    def src(self, t):
        """Edit second -> a label with the source second, for messages."""
        for s in self.segs:
            if s["off"] <= t < s["off"] + s["dur"]:
                return f"{t:.1f}s (source {s['in'] + t - s['off']:.1f}, {s['id']})"
        return f"{t:.1f}s (tail)"
