"""Face tracker, started by common.track(): faces.py VIDEO MODEL FROM TO FPS ROTATE OUT.json
One row per picture: time, eyes down, blink, head pitch, head yaw, eyes sideways, nose x, nose y, jaw, change since the last picture, head tilt."""
import json, subprocess, sys
import numpy as np, mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

src, model, a, b, fps, rotate, dst = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5]), int(sys.argv[6]), sys.argv[7]
turn = {0: "", 90: "transpose=1,", 180: "hflip,vflip,", 270: "transpose=2,"}[rotate]
size = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a), "-i", src, "-frames:v", "1", "-vf", turn + "scale='if(gt(iw,ih),1280,-2)':'if(gt(iw,ih),-2,1280)'", "-f", "image2pipe", "-c:v", "ppm", "-"], capture_output=True).stdout
if not size: json.dump([], open(dst, "w")); sys.exit()
W, H = map(int, size[:30].split(b"\n")[1].split())
p = subprocess.Popen(["ffmpeg", "-v", "error", "-threads", "2", "-ss", str(a), "-t", str(b - a), "-i", src, "-an", "-vf", f"fps={fps},{turn}scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
lm = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=model), output_face_blendshapes=True, output_facial_transformation_matrixes=True))
rows, i, last = [], 0, None
while len(raw := p.stdout.read(W * H * 3)) == W * H * 3:
    pic = np.frombuffer(raw, "u1").reshape(H, W, 3).copy()
    small = pic[::20, ::20].mean(2); change = 0.0 if last is None else float(np.abs(small - last).mean()); last = small
    t = round(a + i / fps, 3); i += 1
    r = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=pic))
    if not r.face_landmarks: rows.append([t] + [None] * 8 + [round(change, 2), None]); continue
    s = {c.category_name: c.score for c in r.face_blendshapes[0]}; m = r.facial_transformation_matrixes[0]; nose = r.face_landmarks[0][1]
    both = lambda k: (s[k + "Left"] + s[k + "Right"]) / 2
    side = max(abs(s["eyeLookOutLeft"] - s["eyeLookInLeft"]), abs(s["eyeLookOutRight"] - s["eyeLookInRight"]))
    rows.append([t] + [round(float(v), 3) for v in (both("eyeLookDown"), both("eyeBlink"), np.degrees(np.arctan2(m[2, 1], m[2, 2])), np.degrees(np.arcsin(-m[2, 0])), side, nose.x, nose.y, s["jawOpen"], change, np.degrees(np.arctan2(m[1, 0], m[0, 0])))])
json.dump(rows, open(dst, "w"))
