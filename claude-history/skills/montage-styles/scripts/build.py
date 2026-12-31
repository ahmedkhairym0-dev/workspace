"""montage build PROJECT: plan.json -> index.html, a HyperFrames composition, plus a list of what to look at.

Each look is one function under @style. It gets the scene `e` from the plan, an id `n`, and its start and end `s`, `t`
in edit seconds; it adds clips with clip()/scene() and motion with fro()/to()/put().
Positions and sizes are in u (see assets/style.css): 1u = 1px on a frame whose short side is 1080.
Text marks: *yellow* ~red~ ^ice^. In the big-text looks * and ~ draw a box that wipes in from the right."""
import html as markup, itertools, json, math, re, shutil, sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from PIL import ImageFont
from plan import Plan, stop, timed
from verse import simple, verse

SKILL = Path(__file__).resolve().parent.parent
P = Plan(sys.argv[1])
D, W, H = P.d, P.W, P.H
K = min(W, H) / 1080
UW, UH = W / K, H / K
WIDE, TALL = W / H > 1.2, H / W > 1.5            # TALL = 9:16, where the apps draw their buttons over the frame
# On 9:16 the apps cover about the top 15% and the bottom 25% (names, buttons, the post's text) and a strip on the right
TOP, BOT = (288, 540) if TALL else (60, 60)      # the band every scene stays inside
CAPB = 620 if TALL else 78                       # bottom edge of captions and big words
ROOM = 1500 if WIDE else 840                     # widest line of text on the footage
STAGE = 1700 if WIDE else 940                    # widest line inside a full-screen scene

THEME = {"dark": "#06262b", "mid": "#0A3E45", "light": "#0F5F68", "accent": "#FFB400", "accent2": "#FFC933",
         "good": "#0B7A80", "good2": "#7FE0D4", "bad": "#D32F4A", "bad2": "#FF5C72", "font": None, **D.get("theme", {})}
A = P.dir / "assets"
(A / "fonts").mkdir(parents=True, exist_ok=True)
FONTS = {"ui": P.file(THEME["font"]) if THEME["font"] else SKILL / "assets/fonts/Cairo.ttf", "quran": SKILL / "assets/fonts/AmiriQuran.ttf"}
for f in FONTS.values():
    shutil.copy(f, A / "fonts" / f.name)
shutil.copy(SKILL / "assets/gsap.min.js", A)
ICONS = json.loads((SKILL / "assets/icons.json").read_text(encoding="utf-8"))

body, js, rings, notes = [], [], [], []
lanes = defaultdict(list)
covers, bottom, busy, bright, tag_off, zooms, shown = [], [], [], [], [], [], []   # time ranges, for the captions, the tag and the checks


# ---------- small tools ----------
def warn(m):
    if m not in notes: notes.append(m)

def px(n): return round(n * K, 2)
def u(n): return f"{px(n):g}px"
def esc(x): return markup.escape(x, quote=False)
def plain(x): return re.sub(r"[*~^]", "", x)

def mark(x):
    return re.sub(r"([*~^])(.+?)\1", lambda m: f'<b class="{ {"*": "y", "~": "r", "^": "i"}[m[1]] }">{m[2]}</b>', esc(x))

@lru_cache(None)
def face(kind, weight):
    f = ImageFont.truetype(str(FONTS[kind]), 100)
    try:
        f.set_variation_by_axes([weight if a["name"] in (b"Weight", "Weight") else a["default"] for a in f.get_variation_axes()])
    except OSError:
        pass                                      # a font with one weight
    return f

def width(x, size, weight=900, kind="ui"):
    return face(kind, weight).getlength(x) * size / 100

def fit(x, size, room, weight=900, floor=.6):
    """The size, at most `size`, at which `x` fits on one line of `room` u."""
    w = width(x, size, weight)
    if w > room and room / w < floor:
        warn(f"too long for one line, shorten or split it: {x}")
    return round(min(size, size * room / w), 1) if w else size

now = ["", 0, 0]                                 # the scene being built: its label, start and end
def at(e, x, default):
    """The edit second of a time written inside a scene; `default` when the plan gives none."""
    if x is None: return default
    a = P.T(x, e.get("seg"))
    if not now[1] - .3 <= a <= now[2] + .01: stop(f"{now[0]}: the time {x} lies outside the scene")
    return a
def items(e, key): return [timed(x)[0] for x in e.get(key, [])]
def sec(t): return f"{t:.3f}".rstrip("0").rstrip(".")
def obj(d): return json.dumps(d, ensure_ascii=False)

def to(sel, t, d, ease="power3.out", **v): js.append(f"tl.to({obj(sel)},{obj({**v, 'duration': d, 'ease': ease})},{sec(t)});")
def put(sel, t, **v): js.append(f"tl.set({obj(sel)},{obj(v)},{sec(t)});")
def fro(sel, a, b, t, d, ease="power3.out", late=False):
    js.append(f"tl.fromTo({obj(sel)},{obj(a)},{obj({**b, 'duration': d, 'ease': ease, **({'immediateRender': False} if late else {})})},{sec(t)});")
def pop(sel, t, d=.22, blur=10, y=0):
    fro(sel, {"opacity": 0, "filter": f"blur({px(blur):g}px)", "y": px(y)}, {"opacity": 1, "filter": "blur(0px)", "y": 0}, t, d)
def leave(sel, t, d=.18): to(sel, t - d - .02, d, "power2.in", opacity=0)

def clip(n, s, t, inner, cls="", z=4, style="", kind="graphics"):
    t = min(t, P.total)                           # captions have a track of their own: speech, not a reading floor, sets their length
    lane = next(i for i in itertools.count(40 if kind == "captions" else 2) if all(t <= a + .001 or s >= b - .001 for a, b in lanes[i]))
    lanes[lane].append((s, t))
    body.append(f'<div id="{n}" class="clip {cls}" data-start="{sec(s)}" data-duration="{sec(t - s)}" data-track-index="{lane}" data-track-kind="{kind}" style="z-index:{z};{style}">{inner}</div>')

def scene(n, s, t, inner, bg, enter=None):
    """A full-screen scene that dissolves in and out over the footage; enter "side" or "up": the ground dissolves, what stands on it slides in and out."""
    back = f'<div id="{n}-bg" class="fill bg-{bg}"></div>'
    stays = t > P.total - .3                      # the last scene holds to the last frame, it does not fade back to the footage
    if stays: t = P.total
    if enter:
        if enter not in ("side", "up"): stop(f'{now[0]}: enter is "side" or "up"')
        ax, far = ("x", W) if enter == "side" else ("y", H)
        fro(f"#{n}-bg", {"opacity": 0}, {"opacity": 1}, s, .2, "none")
        fro(f"#{n}-in", {ax: far}, {ax: 0}, s + .06, .5, "power3.out")
        if not stays:
            to(f"#{n}-in", t - .36, .3, "power3.in", **{ax: -far if enter == "side" else far}); leave(f"#{n}-bg", t, .2)
        clip(n, s, t, f'{back}<div id="{n}-in" class="fill">{inner}</div>', "fill", 5)
        busy.append((s, t, n)); return
    if bg == "blur":                              # fades on its own: a blur inside a fading parent sees nothing to blur
        fro(f"#{n}-bg", {"opacity": 0}, {"opacity": 1}, s, .24, "none")
        if not stays: leave(f"#{n}-bg", t, .24)
        clip(n, s, t, f'{back}<div id="{n}-in" class="fill">{inner}</div>', "fill", 5)
    else:
        clip(n, s, t, f'<div id="{n}-in" class="fill">{back}{inner}</div>', "fill", 5)
    fro(f"#{n}-in", {"opacity": 0}, {"opacity": 1}, s, .24, "none")
    if not stays: leave(f"#{n}-in", t, .24)
    busy.append((s, t, n))

def boxed(x, t, n, dark=False):
    """Turns *words* and ~words~ into boxes; a box starts later the further along the line its words stand."""
    x, count = esc(x), itertools.count()
    def one(m):
        k, bad = f"{n}h{next(count)}", m[1] == "~"
        a = t + .12 + .45 * m.start() / max(1, len(x))
        fro(f"#{k}b", {"scaleX": 0}, {"scaleX": 1}, a, .3)
        if not bad and not dark: fro(f"#{k}", {"color": "#ffffff"}, {"color": THEME["dark"]}, a + .06, .12)
        if bad and dark: fro(f"#{k}", {"color": "#0B2B3A"}, {"color": "#ffffff"}, a + .06, .12)
        return f'<span class="hl{" r" if bad else ""}"><i id="{k}b"></i><em id="{k}">{m[2]}</em></span>'
    return re.sub(r"([*~])(.+?)\1", one, x)

def boxes(x): return 38 * (x.count("*") + x.count("~")) / 2   # the width the boxes add, in u

_star = " ".join(f"{'ML'[i > 0]}{12 + r * math.sin(i * math.pi / 8):.2f} {12 - r * math.cos(i * math.pi / 8):.2f}" for i in range(16) for r in [11 if i % 2 == 0 else 8.42])
def ornament(n, size): return f'<svg id="{n}" class="orn" width="{px(size):g}" height="{px(size):g}" viewBox="0 0 24 24"><path d="{_star}Z"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="3"/></svg>'
def icon(name, size, cls="ic", n=""):
    if name not in ICONS: stop(f'no icon "{name}"; icons: {", ".join(k for k in ICONS if k != "_")}')
    return f'<svg {f"id={chr(34)}{n}{chr(34)}" if n else ""} class="{cls}" width="{px(size):g}" height="{px(size):g}" viewBox="0 0 24 24">{ICONS[name]}</svg>'
def drawn(n, name, size, a):
    """An icon that a pen draws at second `a`."""
    fro(f"#{n}", {"opacity": 0}, {"opacity": 1}, a, .05, "none")      # a round cap leaves a dot before the stroke starts
    fro(f"#{n} *", {"strokeDashoffset": 101}, {"strokeDashoffset": 0}, a, .7, "power1.inOut")
    return re.sub(r"<(path|circle|rect|line|polyline|polygon|ellipse)\b", r'<\1 pathLength="100"', icon(name, size, "wi", n))
CHECK = '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="11" fill="{}"/><path d="M7 12.500l3.500 3.500L17 9" fill="none" stroke="{}" stroke-width="2.600"/></svg>'
CROSS = '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="11" fill="{}"/><path d="M8 8l8 8M16 8l-8 8" fill="none" stroke="{}" stroke-width="2.600"/></svg>'

SPIN = '<g id="{}-sp"><circle class="spin" cx="50" cy="50" r="44" pathLength="1000"/></g>'

copied = {}
def asset(p):
    """Copies a picture or a sound into the project under a plain name."""
    p = P.file(p)
    if not p.exists(): stop(f"file not found: {p}")
    if p not in copied:
        copied[p] = f"assets/m{len(copied)}{p.suffix.lower()}"
        shutil.copy(p, P.dir / copied[p])
    return copied[p]


# ---------- the looks ----------
STYLES = {}
def style(names, keys):
    def add(f):
        for n in names.split(): STYLES[n] = (f, {"style", "at", "to", "seg", "captions", "note", *keys.split()})
        return f
    return add


@style("kinetic stacked title", "lines ornament each bottom")
def big_words(e, n, s, t):
    kind = e["style"]
    rows = [timed(x) for x in e["lines"]]
    size = {"kinetic": 100, "stacked": 78, "title": 124}[kind] * (1 if WIDE else .94)
    sizes = [fit(" ".join(plain(x) for x, _ in r), size, ROOM - sum(boxes(x) + 20 for x, _ in r)) for r in rows]
    size = min(sizes)                             # one size for all lines; "each": every line as large as it can be
    h, k, last = "", 0, s
    if e.get("ornament", kind == "title" and WIDE):   # on a close vertical shot it would land on the face
        h = ornament(f"{n}-o", 78)
        fro(f"#{n}-o", {"opacity": 0, "rotation": -45}, {"opacity": 1, "rotation": 0}, s + .05, .7)
    for r, own in zip(rows, sizes):
        h += f'<div class="kl" style="font-size:{u(own)}">' if e.get("each") else '<div class="kl">'
        for x, a in r:
            a = last = at(e, a, last + .3)
            h += f'<span id="{n}w{k}" class="w">{boxed(x, a, f"{n}w{k}")}</span> '
            pop(f"#{n}w{k}", a, .2, 12)
            shown.append((x, a, t)); k += 1
        h += "</div>"
    clip(n, s, t, f'<div id="{n}-in" style="font-size:{u(size)}">{h}</div>', "low", 9, f"bottom:{u(e['bottom'])}" if e.get("bottom") else "")
    leave(f"#{n}-in", t)
    covers.append((s, t, n, e)); bottom.append((s, t, n))


@style("chapter", "n label title tag tag_to")
def chapter(e, n, s, t):
    size = fit(plain(e["title"]), 104 if WIDE else 92, 900 if WIDE else 640)
    label = f'<small id="{n}-s">{mark(e["label"])}</small>' if e.get("label") else ""
    where = ("right:" + u(400 if D.get("burned_logo") == "bottom-right" else 120) + ";bottom:" + u(90)) if WIDE else ""
    clip(n, s, t, f'<div id="{n}-in" class="chap"><div id="{n}-n" class="num">{str(e["n"]).zfill(2)}</div><div>{label}'
                  f'<strong id="{n}-t" style="font-size:{u(size)}">{mark(e["title"])}</strong></div></div>', "chapbox", 8, where)
    fro(f"#{n}-n", {"opacity": 0, "scale": .4}, {"opacity": 1, "scale": 1}, s + .05, .45, "back.out(1.5)")
    if label: pop(f"#{n}-s", s + .2, .25)
    fro(f"#{n}-t", {"clipPath": "inset(-20% 0% -30% 100%)"}, {"clipPath": "inset(-20% -5% -30% -5%)"}, s + .4, .6, "power2.out")
    leave(f"#{n}-in", t)
    covers.append((s, t, n, e)); bottom.append((s, t, n))


def frame(e, place):
    """Where the framed speaker sits, in u: scale k, x, y, the strips cut off top and bottom (ct, cb), and where it ends (below)."""
    if WIDE:
        k = {"side": .55, "top": .56, "center": .74}[place]
        w, h = UW * k, UH * k
        x = 90 if e.get("side", "left") == "left" else UW - 90 - w
        x, y = {"side": (x, (UH - h) / 2), "top": ((UW - w) / 2, 54), "center": ((UW - w) / 2, 62)}[place]
        return {"k": k, "x": x, "y": y, "ct": 0, "cb": 0, "below": y + h, "beside": x + w, "alone": place == "center"}
    # vertical: a window on the speaker's head and shoulders; the rest of the band is left for a list or a caption
    k, room = (.76, UH - CAPB - 220 - TOP + 38) if place == "center" else (.66, UH - BOT - e.get("room", 390) - TOP + 38)
    part = min(1, room / (UH * k))
    ct = min(e.get("cut_top", .05), 1 - part)
    top = TOP - 38
    return {"k": k, "x": UW * (1 - k) / 2, "y": top - ct * UH * k, "ct": ct, "cb": 1 - part - ct, "below": top + part * UH * k, "alone": place == "center"}

def hold(e, n, s, t, g):
    """The speaker's picture shrinks into frame g over the background for [s, t], then grows back."""
    if e.get("bg"): clip(n + "-bg", s, t + .45, f'<div class="fill bg-{e["bg"]}"></div>', "fill", 0)
    # Both ends of both moves are written out (read back from the page, clip-path comes shortened and the tween tears),
    # and without trailing zeros: GSAP takes the unit of "5.00%" to be ".00%" and then jumps instead of moving.
    pc = lambda x: f"{round(x * 100, 2):g}%"
    inset = lambda a, b, r: f"inset({pc(a)} 0% {pc(b)} 0% round {r:g}px)"
    full = {"scale": 1, "x": 0, "y": 0, "clipPath": inset(0, 0, 0)}
    framed = {"scale": g["k"], "x": px(g["x"]), "y": px(g["y"]), "clipPath": inset(g["ct"], g["cb"], px(36))}
    fro("#foot", full, framed, s, .6, "power3.inOut", late=True)
    fro("#foot", framed, full, t - .1, .55, "power3.inOut", late=True)
    rings.append(f'<div id="{n}-ring" class="ring" style="top:{pc(g["ct"])};height:{pc(1 - g["ct"] - g["cb"])}"></div>')
    cropped = g["ct"] + g["cb"] > .001            # then the border waits until the crop has closed on it
    to(f"#{n}-ring", s + (.42 if cropped else .1), .2 if cropped else .3, opacity=1)
    to(f"#{n}-ring", t - (.1 if cropped else 0), .1 if cropped else .3, opacity=0)
    to("#scrim", s, .3, opacity=0); to("#scrim", t + .3, .3, opacity=1)
    busy.append((s, t + .45, n))
    if g["alone"] or not WIDE: tag_off.append((s, t + .3))      # the frame reaches the tag's corner


@style("pip", "title steps marker bg side cut_top room text")
def pip(e, n, s, t):
    steps, title = items(e, "steps"), e.get("title")
    g = frame(e, "side" if steps or title else "center")
    hold(e, n, s, t, g)
    if not steps and not title: return            # the frame alone; captions run under it
    marker = e.get("marker", "check")
    most, room = (46, 620) if WIDE else (44 if len(steps) < 4 else 38, 860)
    sub = lambda x: plain(x) + "." * (3 if marker == "both" else 0)
    size = min([most] + [fit(sub(x), most, room - most * (3.6 if marker == "both" else 2.6), 800) for x, _ in steps])
    size, wrap = e.get("text", size), ";white-space:normal;text-wrap:balance" if e.get("text") else ""     # "text": a fixed size, long steps take two lines
    h = ""
    if title:
        x, a = timed(title)[0]
        h = f'<h3 id="{n}-h" style="font-size:{u(fit(plain(x), max(58 if WIDE else 52, e.get("text", 0) * 1.12), room))}">{mark(x)}</h3>'
        pop(f"#{n}-h", at(e, a, s + .45), .3)
    for i, (x, a) in enumerate(steps):
        a = at(e, a, s + .9 + i * .8)
        lead = f'<span class="dot"><b>{i + 1}</b></span>' if marker in ("number", "both") else (CROSS if marker == "cross" else CHECK).format(*(("var(--bad)", "#fff") if marker == "cross" else ("var(--accent)", "var(--dark)")))
        done = f'<span id="{n}-d{i}" class="done">{CHECK.format("#23A55A", "#fff")}</span>' if marker == "both" else ""
        h += f'<div id="{n}-s{i}" class="step" style="font-size:{u(size)}{wrap}">{lead}<span>{mark(x)}</span>{done}</div>'
        pop(f"#{n}-s{i}", a, .3, 8, 18)
        if done: fro(f"#{n}-d{i}", {"opacity": 0, "scale": .3}, {"opacity": 1, "scale": 1}, a + .35, .3, "back.out(2)")
        shown.append((x, a, t))
    if WIDE:
        free = (g["beside"], UW) if e.get("side", "left") == "left" else (0, g["x"])
        where = f"left:{u((free[0] + free[1]) / 2 - 310)};width:{u(620)};top:0;height:100%"
    else:
        where = f"left:{u((UW - 860) / 2)};width:{u(860)};top:{u(g['below'] + 14)}"
    clip(n, s + .3, t, f'<div id="{n}-in" class="list" style="{where}">{h}</div>', "fill", 6)
    leave(f"#{n}-in", t, .2)
    covers.append((s, t, n, e))


@style("timeline", "points bg cut_top")
def timeline(e, n, s, t):
    pts = [(*x.partition("|")[::2], a) for x, a in items(e, "points")]
    if len(pts) < 2: stop("a timeline needs at least two points")
    g = frame(e, "top")
    hold(e, n, s, t, g)
    side = 330 if WIDE else 190
    gap = (UW - 2 * side) / (len(pts) - 1)
    size = min(fit(plain(x), 60 if WIDE else 54, min(gap * .94, 2 * side - 60 if i in (0, len(pts) - 1) else 1e4)) for i, (x, _, _) in enumerate(pts))
    y, h = g["below"] + (44 if WIDE else 30), ""
    for i, (x, sub, a) in enumerate(pts):
        a, cx = at(e, a, s + .8 + i), UW - side - i * gap
        if i:
            h += f'<div id="{n}-g{i}" class="seg" style="left:{u(cx)};width:{u(gap)};top:{u(y + size * 1.4 + 32)}"></div>'
            fro(f"#{n}-g{i}", {"scaleX": 0}, {"scaleX": 1}, max(s + .5, a - .45), .45, "power2.inOut")
        h += f'<div id="{n}-p{i}" class="pt" style="left:{u(cx - gap / 2)};width:{u(gap)};top:{u(y)}"><strong style="font-size:{u(size)}">{mark(x)}</strong><i></i><small>{mark(sub)}</small></div>'
        pop(f"#{n}-p{i}", a, .3, 8)
        shown.append((x, a, t))
    clip(n, s + .3, t, f'<div id="{n}-in" class="fill">{h}</div>', "fill", 6)
    leave(f"#{n}-in", t, .2)
    covers.append((s, t, n, e))


@style("verse", "verse words marks checked text lines ref tag cards bg low stars stars_at sun_at moon_at dusk_at")
def verse_scene(e, n, s, t):
    bg = e.get("bg", "sky" if e.get("stars") else "blur")
    under, h, low = bg == "sky", "", e.get("low")   # low: the card stands under the face, the speaker stays in the picture
    if under:
        for i in range(e.get("stars", 0)):
            x = UW * (.105 + .79 * i / max(1, e["stars"] - 1)); y = (TOP if TALL else 60) + [110, 35, 155, 50, 175, 30, 145, 45, 165, 60, 200][i % 11]
            h += f'<svg id="{n}-st{i}" class="star" style="left:{u(x - 38)};top:{u(y - 38)}" viewBox="-10 -10 20 20"><circle r="9" fill="#FFD76A" opacity=".13"/><path fill="#FFE39A" d="M0-8 1.500-1.500 8 0 1.500 1.500 0 8-1.500 1.500-8 0-1.500-1.500z"/></svg>'
            fro(f"#{n}-st{i}", {"opacity": .08, "scale": .4}, {"opacity": 1, "scale": 1}, at(e, e.get("stars_at"), s + .6) + i * .11, .35, "back.out(1.6)")
        for name, x, shape in (("sun", .155 if WIDE else .13, '<div id="{}" class="sun" style="{}"></div>'),
                               ("moon", .78 if WIDE else .75, '<svg id="{}" class="moon" style="{}" viewBox="0 0 24 24"><path fill="#F3F1E0" d="M20 14.500A8.500 8.500 0 0 1 9.500 4a8.500 8.500 0 1 0 10.500 10.500z"/></svg>')):
            if e.get(name + "_at") is not None:
                h += shape.format(f"{n}-{name}", f"left:{u(UW * x)};top:{u(TOP + 210)}")
                fro(f"#{n}-{name}", {"opacity": 0, "scale": .5}, {"opacity": 1, "scale": 1}, at(e, e[name + "_at"], s), .5)
        if e.get("dusk_at") is not None:
            h = f'<div id="{n}-dusk" class="fill bg-dusk"></div>' + h
            fro(f"#{n}-dusk", {"opacity": 0}, {"opacity": 1}, at(e, e["dusk_at"], s), 3.5, "power1.inOut")
        tag_off.append((s, t))
    cards = e.get("cards") or [e]
    inner = 1270 if WIDE else 806
    high = UH - 2 * 60 - 190 if not under else (UH - 380 - 30 - 190 if WIDE else UH - TOP - 300 - BOT + 40 - 190)
    if low: high = 300
    starts = [at(e, c.get("at") if c is not e else None, s + (.02 if low else .15)) for c in cards] + [t]
    for i, c in enumerate(cards):
        a, b, k = starts[i], at(e, c.get("to") if c is not e else None, starts[i + 1]), f"{n}-c{i}"
        if c.get("verse"):
            v = (simple if D.get("spelling") == "simple" else verse)(c["verse"])
            if not v["match"] and not c.get("checked"):
                stop(f'verse {c["verse"]}: the two sources differ. Have it checked in a mushaf, then add "checked": true')
            words = v["text"].split()
            lo, hi = [int(x) for x in str(c.get("words", f"1-{len(words)}")).split("-")]
            if not 1 <= lo <= hi <= len(words): stop(f'verse {c["verse"]} has words 1-{len(words)}, not {c["words"]}')
            for j, m in enumerate(c.get("marks", [])):
                q = re.fullmatch(r"(\d+)(?:-(\d+))?(?:\s+(gold|good|bad))?@([\d.]+)", m) or stop(f'verse mark "{m}": write "8-10@57.8" or "2-7 good@63.7"')
                x, y, tone = int(q[1]), int(q[2] or q[1]), q[3] or "gold"
                if not lo <= x <= y <= hi: stop(f'verse mark "{m}" is outside words {lo}-{hi}')
                words[x - 1] = f'<span id="{k}m{j}" class="vm {tone}">' + words[x - 1]; words[y - 1] += "</span>"
                fro(f"#{k}m{j}", {"backgroundSize": "0% 56%", "color": "#0B2B3A"},
                    {"backgroundSize": "100% 56%", "color": {"gold": "#8A5200", "good": "#0A5F64", "bad": "#B02440"}[tone]}, P.T(float(q[4]), e.get("seg")), .5, "power2.out")
            bare, line, lead = " ".join(v["text"].split()[lo - 1:hi]), " ".join(words[lo - 1:hi]), 2.05
            ref, tag, kind = f'{v["surah"]} - آية {v["number"]}', c.get("tag", "قال الله تعالى"), "quran"
        else:
            rows = [timed(x) for x in c.get("lines", [])]       # a long quotation stands there faintly and lights up part by part, on the voice
            full = [" ".join(plain(x) for x, _ in r) for r in rows] or [plain(c["text"])]
            bare, line, lead, ref, tag, kind = " ".join(full), "" if rows else mark(c["text"]), 1.75, c.get("ref", ""), c.get("tag", ""), "ui"
            for j, r in enumerate(rows):
                line += "<span class=ln>"
                for q, (x, y) in enumerate(r):
                    y = at(e, y, a + .1 + j); line += f'<span id="{k}l{j}{q}" class="lp">{mark(x)}</span> '
                    fro(f"#{k}l{j}{q}", {"opacity": .2}, {"opacity": 1}, y, .3); shown.append((x, y, b))
                line += "</span>"
            warn(f"quotation typed by hand, have its wording and source checked: {bare[:60]}")
        size = 66 if WIDE else 62
        while size > 32 and math.ceil(width(bare, size, 800, kind) * 1.06 / inner) * lead * size > high: size -= 2
        if kind == "ui" and rows:
            size = min(fit(x, 60 if WIDE else 56, inner, 800) for x in full)
            size = min(size, high * 1.15 / len(full) / 1.6)
        if size < 40: warn(f"{ref or bare[:30]}: long text, small letters ({size}). Show it in two cards, one after the other")
        h += (f'<div class="vwrap{" under" if under else " lower" if low else ""}"><div id="{k}" class="vcard{" paper" if low and kind == "ui" else ""}">{f"<div class=vtag><b>{esc(tag)}</b></div>" if tag else ""}'
              f'<p {"" if kind == "quran" else "class=said "}style="font-size:{u(size)}">{line}</p>{f"<small>{esc(ref)}</small>" if ref else ""}</div></div>')
        pop(f"#{k}", a, .4, 10, 30)
        if b < t - .01: leave(f"#{k}", b, .22)
        if not (kind == "ui" and rows): shown.append((bare, a, b))
    if low:
        clip(n, s, t, f'<div id="{n}-in" class="fill">{h}</div>', "fill", 8)
        leave(f"#{n}-in", t, .22); bottom.append((s, t, n))
    else: scene(n, s, t, h, bg)
    covers.append((s, t, n, e))


@style("flow", "title cards bg")
def flow(e, n, s, t):
    bg = e.get("bg", "light"); light = bg == "light"
    title, cards = timed(e["title"])[0], items(e, "cards")
    k = {1: 1, 2: 1, 3: 1, 4: .84}.get(len(cards), .7)
    size = min(fit(plain(x), 74 * k, STAGE - 100 - boxes(x)) for x, _ in cards)
    h = ornament(f"{n}-o", 130 * k) + f'<h2 id="{n}-h" style="font-size:{u(fit(plain(title[0]), 84 * k, STAGE))}">{boxed(title[0], at(e, title[1], s + .3), n + "t", light)}</h2>'
    fro(f"#{n}-o", {"rotation": 0}, {"rotation": 45}, s, round(t - s, 2), "none")
    pop(f"#{n}-h", at(e, title[1], s + .3), .35, 10, 20)
    for i, (x, a) in enumerate(cards):
        a = at(e, a, s + 1 + i * .9)
        h += f'<div id="{n}-l{i}" class="link"></div><div id="{n}-c{i}" class="card" style="font-size:{u(size)}">{boxed(x, a + .1, f"{n}c{i}", True)}</div>'
        fro(f"#{n}-l{i}", {"scaleY": 0}, {"scaleY": 1}, a - .2, .25, "power2.out")
        pop(f"#{n}-c{i}", a, .3, 10, 16)
        shown.append((x, a, t))
    scene(n, s, t, f'<div class="stage flow">{h}</div>', bg)
    covers.append((s, t, n, e))
    if light: bright.append((s, t))


@style("burst", "title sub icon count bg")
def burst(e, n, s, t):
    title, sub = timed(e["title"])[0], timed(e["sub"])[0] if e.get("sub") else None
    a = at(e, title[1], s + .15)
    h = ""
    if e.get("icon"):
        c = e.get("count", 1)
        h = '<div class="icons">' + "".join(icon(e["icon"], min(120, STAGE / (c * 1.4)), n=f"{n}-i{i}") for i in range(c)) + "</div>"
        for i in range(c): fro(f"#{n}-i{i}", {"opacity": 0, "scale": .3}, {"opacity": 1, "scale": 1}, a + .3 + i * .12, .4, "back.out(1.8)")
    h += f'<h2 id="{n}-h" style="font-size:{u(fit(plain(title[0]), 190 if WIDE else 160, STAGE))}">{mark(title[0])}</h2>'
    fro(f"#{n}-h", {"opacity": 0, "scale": .8, "filter": f"blur({px(14):g}px)"}, {"opacity": 1, "scale": 1, "filter": "blur(0px)"}, a, .4)
    shown.append((title[0], a, t))
    if sub:
        h += f'<p id="{n}-p" style="font-size:{u(fit(plain(sub[0]), 84, STAGE))}">{mark(sub[0])}</p>'
        pop(f"#{n}-p", at(e, sub[1], a + .7), .3, 8, 14); shown.append((sub[0], at(e, sub[1], a + .7), t))
    fro(f"#{n}-r", {"rotation": 0}, {"rotation": 12}, s, round(t - s, 2), "none")
    scene(n, s, t, f'<div id="{n}-r" class="rays" data-layout-ignore></div><div class="stage burst">{h}</div>', e.get("bg", "warm"))
    covers.append((s, t, n, e))


@style("split", "panels bg")
def split(e, n, s, t):
    h = ""
    for i, p in enumerate(e["panels"]):
        if odd := set(p) - {"mark", "title", "items", "icons", "glow_at"}: stop(f'{now[0]}: unknown key in a panel: {", ".join(sorted(odd))}')
        good = p.get("mark", "good") == "good"
        tone, tone2 = ("var(--good)", THEME["good2"]) if good else ("var(--bad)", "var(--bad2)")
        title, rows = timed(p["title"])[0], items(p, "items")
        a, wide = at(e, title[1], s + .3 + i * .8), 690 if WIDE else 780
        size = min([62 if WIDE else 56] + [fit(plain(x), 62 if WIDE else 56, wide, 800) for x, _ in rows])
        art = "".join(drawn(f"{n}-p{i}i{j}", x, 150 if WIDE else 140, a + .15 + j * .35) for j, x in enumerate(p.get("icons", "").split()))
        lead = f'<div class="art">{art}</div>' if art else (CHECK if good else CROSS).format(tone, "#fff")      # drawings take the place of the tick or the cross
        h += (f'<div id="{n}-p{i}" class="panel" style="--c:{tone};--c2:{tone2}"><h3 style="font-size:{u(fit(plain(title[0]), 104 if WIDE else 84, wide))}">'
              f'{lead}<span>{mark(title[0])}</span></h3>')
        pop(f"#{n}-p{i}", a, .35, 10, 24)
        for j, (x, b) in enumerate(rows):
            b = at(e, b, a + .5 + j * .6)
            h += f'<div id="{n}-p{i}r{j}" class="row" style="font-size:{u(size)}">{mark(x)}</div>'
            pop(f"#{n}-p{i}r{j}", b, .25, 8, 12); shown.append((x, b, t))
        h += "</div>"
        if p.get("glow_at") is not None:          # this is the one to choose: it lights up in gold, the others step back
            g = at(e, p["glow_at"], t)
            to(f"#{n}-p{i}", g, .4, borderColor=THEME["accent"], boxShadow=f"0 0 {px(70):g}px {THEME['accent']}", scale=1.03)
            for j in range(len(e["panels"])):
                if j != i: to(f"#{n}-p{j}", g, .4, opacity=.45)
    scene(n, s, t, f'<div class="stage"><div class="panels">{h}</div></div>', e.get("bg", "brand"))
    covers.append((s, t, n, e))


@style("paper", "lines bg enter")
def paper(e, n, s, t):
    """A torn sheet on the brand colour: *words* get a marker stroke, ~words~ are crossed out in red."""
    rows = [timed(x) for x in e["lines"]]
    room, most = (1240, 120) if WIDE else (800, 104)
    h, last = "", s
    for j, r in enumerate(rows):
        size = fit(" ".join(plain(x) for x, _ in r), most, room - 30 * sum(boxes(x) > 0 for x, _ in r), 900, .4)
        h += f'<div class="pl" style="font-size:{u(size)}">'
        for q, (x, a) in enumerate(r):
            a = last = at(e, a, last + .4); k = f"{n}w{j}{q}"; c = itertools.count()
            def one(m):
                i = f"{k}m{next(c)}"
                fro(f"#{i}", {"scaleX": 0}, {"scaleX": 1}, a + .28, .35, "power2.inOut")
                return f'<span class="{"mk" if m[1] == "*" else "sk"}"><i id="{i}" data-layout-ignore></i><em>{m[2]}</em></span>'
            h += f'<span id="{k}" class="w">{re.sub(r"([*~])(.+?)[*~]", one, esc(x))}</span> '
            pop(f"#{k}", a, .2, 10); shown.append((x, a, t))
        h += "</div>"
    edge = lambda i, m: 50 + 49 * math.sin(i * 2.399 + m) * math.sin(i * .77 + 2 * m)      # a fixed ragged edge, the same in every render
    top = [f"{i * 2.5:g}% {edge(i, 1) * .028:.2f}%" for i in range(41)]
    low = [f"{100 - i * 2.5:g}% {100 - edge(i, 4) * .028:.2f}%" for i in range(41)]
    scene(n, s, t, f'<div class="stage"><div id="{n}-sh" class="sheet"><div class="torn" style="clip-path:polygon({",".join(top + low)})"></div><div class="tape"></div>{h}</div></div>', e.get("bg", "brand"), e.get("enter"))
    fro(f"#{n}-sh", {"y": 0 if e.get("enter") else px(70), "rotation": -4}, {"y": 0, "rotation": -1.5}, s, .65 if e.get("enter") else .5)
    covers.append((s, t, n, e))


@style("whiteboard", "title items bg enter")
def whiteboard(e, n, s, t):
    """Drawings that a marker draws while they are named: "icon|text@second", up to four."""
    rows = [(*x.partition("|")[::2], a) for x, a in items(e, "items")]
    if any(not text for _, text, _ in rows): stop('a whiteboard item is "icon|text@second"')
    big = min([84 if WIDE else 70] + [fit(plain(x), 84, 1000 if WIDE else 590, 800) for _, x, _ in rows])
    h = ""
    if e.get("title"):
        x, a = timed(e["title"])[0]
        h = f'<h3 id="{n}-h" style="font-size:{u(fit(plain(x), 76, 1200 if WIDE else 780))}">{mark(x)}</h3>'; pop(f"#{n}-h", at(e, a, s + .3)); shown.append((x, at(e, a, s + .3), t))
    for i, (name, x, a) in enumerate(rows):
        a = at(e, a, s + .5 + i)
        art = drawn(f"{n}-i{i}", name, 170 if WIDE else 150, a)
        h += f'<div class="wr" style="font-size:{u(big)}">{art}<span id="{n}-t{i}">{mark(x)}</span></div>'
        fro(f"#{n}-t{i}", {"clipPath": "inset(-20% 0% -30% 100%)"}, {"clipPath": "inset(-20% -5% -30% -5%)"}, a + .1, .6, "power2.out")
        shown.append((x, a, t))
    scene(n, s, t, f'<div class="stage"><div class="board">{h}</div></div>', e.get("bg", "brand"), e.get("enter"))
    covers.append((s, t, n, e))


@style("beside", "items top")
def beside(e, n, s, t):
    """One or two drawn icons in the empty space beside the speaker's head, the first on the right; the captions keep running."""
    row, h = items(e, "items"), ""
    if len(row) > 2: stop("beside takes one or two icons")
    d, edge = (240, 190) if WIDE else (200, 54)
    for i, (name, a) in enumerate(row):
        a = at(e, a, s + .1 + i)
        h += f'<div id="{n}-b{i}" class="badge" style="{("right", "left")[i]}:{u(edge)};top:{u(e.get("top", 400 if WIDE else 560))};width:{u(d)};height:{u(d)}">{drawn(f"{n}-i{i}", name, d * .68, a + .12)}</div>'
        fro(f"#{n}-b{i}", {"opacity": 0, "scale": .5}, {"opacity": 1, "scale": 1}, a, .4, "back.out(1.6)")
    clip(n, s, t, f'<div id="{n}-in" class="fill">{h}</div>', "fill", 7)
    leave(f"#{n}-in", t, .22)


@style("pills", "items")
def pills(e, n, s, t):
    row = [(*x.partition("|")[::2], a) for x, a in items(e, "items")]
    size = min(fit("  ".join(plain(x) for x, _, _ in row), 72 if WIDE else 58, ROOM - len(row) * 124), 72)
    h = ""
    for i, (x, sub, a) in enumerate(row):
        a = at(e, a, s + .1 + i * .5)
        h += f'<div id="{n}-p{i}" class="pill" style="font-size:{u(size)}">{mark(x)}{f"<small>{mark(sub)}</small>" if sub else ""}</div>'
        fro(f"#{n}-p{i}", {"opacity": 0, "scale": .6, "y": px(20)}, {"opacity": 1, "scale": 1, "y": 0}, a, .35, "back.out(1.7)")
        shown.append((x + " " + sub, a, t))
    clip(n, s, t, f'<div id="{n}-in" class="pills">{h}</div>', "low", 8, f"bottom:{u(CAPB + 105)}")
    leave(f"#{n}-in", t)


@style("phone", "header messages notifications clock texts cross_at counter counter_label spin bg")
def phone(e, n, s, t):
    h = '<div class="isl"></div>'
    if e.get("counter"):                          # screen time: a ring that fills, the last value in red
        vals = items(e, "counter"); top = float(re.match(r"\d+", vals[-1][0])[0]) * 1.25; was = 0
        h += f'<div class="ctl">{mark(e.get("counter_label", "مدة استخدام الموبايل"))}</div><div class="ctr"><svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="44"/><circle id="{n}-ring" class="on" cx="50" cy="50" r="44" pathLength="1000" transform="rotate(-90 50 50)"/>{SPIN.format(n) if e.get("spin") else ""}</svg>'
        if e.get("spin"):                         # the question is still being asked: a turning arc and a question mark until the first value
            a = at(e, vals[0][1], s + 1)
            h += f'<div id="{n}-q" class="cv q"><b>؟</b></div>'
            fro(f"#{n}-sp", {"rotation": 0, "svgOrigin": "50 50"}, {"rotation": round(300 * (a - s)), "svgOrigin": "50 50"}, s, round(a - s, 2), "none")
            pop(f"#{n}-q", s + .3, .25, 12)
            fro(f"#{n}-ring", {"opacity": 0}, {"opacity": 1}, a, .05, "none")      # at zero it still draws a hairline
            to(f"#{n}-q", a - .1, .1, "none", opacity=0); to(f"#{n}-sp", a - .1, .1, "none", opacity=0)
        for i, (x, a) in enumerate(vals):
            num, _, unit = x.partition(" "); a = at(e, a, s + 1 + i); end = i == len(vals) - 1
            h += f'<div id="{n}-v{i}" class="cv{" end" if end else ""}"><b>{esc(num)}</b><small>{esc(unit)}</small></div>'
            fro(f"#{n}-v{i}", {"opacity": 0, "filter": f"blur({px(12):g}px)"}, {"opacity": 1, "filter": "blur(0px)"}, a, .2)
            if not end: to(f"#{n}-v{i}", at(e, vals[i + 1][1], a + 1) - .1, .1, "none", opacity=0)
            fro(f"#{n}-ring", {"strokeDashoffset": round(1000 - 1000 * was), "stroke": THEME["accent"]}, {"strokeDashoffset": round(1000 - 1000 * float(num) / top), "stroke": THEME["bad"] if end else THEME["accent"]}, a, .5, "power2.out", late=i > 0)
            was = float(num) / top; shown.append((x, a, at(e, vals[i + 1][1], t) if not end else t))
        h += "</div>"
    elif e.get("notifications") or not e.get("messages"):
        h += f'<div class="clock">{esc(e.get("clock", "9:41"))}</div>'
        for i, (x, a) in enumerate(items(e, "notifications")):
            x, _, sub = x.partition("|"); a = at(e, a, s + 1 + i * .7)
            h += f'<div id="{n}-m{i}" class="note">{mark(x)}{f"<small>{mark(sub)}</small>" if sub else ""}</div>'
            pop(f"#{n}-m{i}", a, .3, 6, -40)
    else:
        h += f'<div class="chead">{esc(e.get("header", ""))}</div>'
        for i, (x, a) in enumerate(items(e, "messages")):
            if x[0] not in "<>": stop(f'message "{x}": start with ">" for the phone\'s owner or "<" for the other side')
            a = at(e, a, s + .9 + i * .8)
            h += f'<div id="{n}-m{i}" class="msg{" me" if x[0] == ">" else ""}">{mark(x[1:].strip())}</div>'
            pop(f"#{n}-m{i}", a, .25, 4, 24); shown.append((x[1:], a, t))
    if e.get("cross_at") is not None:
        h += f'<div id="{n}-x" class="cross"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><path d="M8.200 8.200l7.600 7.600M15.800 8.200l-7.600 7.600"/></svg></div>'
        fro(f"#{n}-x", {"opacity": 0, "scale": 1.7}, {"opacity": 1, "scale": 1}, at(e, e["cross_at"], s), .3, "back.out(1.6)")
    x = "" if WIDE and e.get("texts") else f"left:{u((UW - 560) / 2)};"
    if not WIDE and not e.get("texts"): x += f"top:{u(TOP + 20)};"
    out = f'<div id="{n}-ph" class="phone{" lock" if not e.get("messages") else ""}" style="{x}">{h}</div>'
    texts = items(e, "texts")
    if texts:
        big = min(fit(plain(x), 96 if WIDE else 66, 860) for x, _ in texts)
        out += f'<div class="ptxt" style="font-size:{u(big)}">'
        for i, (x, a) in enumerate(texts):
            a = at(e, a, s + .4 + i * .9)
            out += f'<div id="{n}-t{i}">{mark(x)}</div>'
            pop(f"#{n}-t{i}", a, .25, 12); shown.append((x, a, t))
        out += "</div>"
    fro(f"#{n}-ph", {"y": px(160), "opacity": 0}, {"y": 0, "opacity": 1}, s + .05, .5, "power4.out")
    scene(n, s, t, out, e.get("bg", "brand"))
    if texts or WIDE: covers.append((s, t, n, e))
    if texts and not WIDE: tag_off.append((s, t))


@style("relation", "a b titles apart_at closer_at orders bg")
def relation(e, n, s, t):
    size, edge, move = (250, 210, 330) if WIDE else (200, 80, 150)
    y, ax, wx = 625 if WIDE else TOP + 610, UW - edge - size, edge + size - 60
    titles = items(e, "titles"); h = ""
    starts = [at(e, a, s + .25 + i * 3) for i, (_, a) in enumerate(titles)] + [t]
    for i, (x, _) in enumerate(titles):
        h += f'<h2 id="{n}-t{i}" style="top:{u(140 if WIDE else TOP + 120)};font-size:{u(fit(plain(x), 120, STAGE))}">{mark(x)}</h2>'
        pop(f"#{n}-t{i}", starts[i], .3, 12); shown.append((x, starts[i], starts[i + 1]))
        if starts[i + 1] < t: leave(f"#{n}-t{i}", starts[i + 1] - .05, .2)
    name = min(fit(e[k], 66, size * .8) for k in "ab")
    h += f'<div id="{n}-w" class="wire" style="left:{u(wx)};width:{u(UW - 2 * wx)};top:{u(y - 5)}"></div>'
    for k, x in (("a", ax), ("b", edge)):
        h += f'<div id="{n}-{k}" class="node {k}" style="left:{u(x)};top:{u(y - size / 2)};width:{u(size)};height:{u(size)};line-height:{u(size * .95)};font-size:{u(name)}">{esc(e[k])}</div>'
    closer = e.get("closer_at") is not None
    when = at(e, e.get("closer_at") if closer else e.get("apart_at"), s + .5)
    full = UW - 2 * wx
    near = ({"x": -px(move)}, {"x": px(move)}, {"scaleX": round((full - 2 * move) / full, 3), "backgroundColor": THEME["accent"]})
    far = ({"x": 0}, {"x": 0}, {"scaleX": 1, "backgroundColor": "#5E7F92"})
    for sel, p, q in zip("abw", *((far, near) if closer else (near, far))): fro(f"#{n}-{sel}", p, q, when, 2.4, "power2.inOut")
    orders = items(e, "orders")
    if orders:
        w = 400 if WIDE else 300
        x0, x1 = ax - w * .65, edge + size - 20
        big, ends = min(fit(plain(x), 54, w - 60) for x, _ in orders), [at(e, a, s + 1 + i * .66) for i, (_, a) in enumerate(orders)]
        for i, (x, _) in enumerate(orders):
            h += f'<div id="{n}-o{i}" class="order" style="left:{u(x0)};top:{u(y - 50)};width:{u(w)};font-size:{u(big)}">{esc(x)}</div>'
            fro(f"#{n}-o{i}", {"opacity": 0, "x": 0, "scale": .7}, {"opacity": 1, "x": px((x1 - x0) * .57), "scale": 1}, ends[i], .4)
            if i + 1 < len(orders): to(f"#{n}-o{i}", max(ends[i] + .41, ends[i + 1] - .24), .24, "power2.in", opacity=0, x=px(x1 - x0), scale=.8)
    scene(n, s, t, f'<div class="fill rel">{h}</div>', e.get("bg", "cold"))
    covers.append((s, t, n, e))


brolls = itertools.count()
@style("broll", "src in label big focus zoom")
def broll(e, n, s, t):
    i = next(brolls)                              # cut.py numbers the files in the same order
    if not (A / f"broll{i}.mp4").exists(): stop(f"assets/broll{i}.mp4 is missing: run montage cut first")
    body.append(f'<div id="{n}-w" class="fill" style="z-index:3;opacity:0"><video id="{n}" class="fill" src="assets/broll{i}.mp4" muted playsinline '
                f'data-start="{sec(s)}" data-duration="{sec(t - s)}" data-track-index="1"></video></div>')
    to(f"#{n}-w", s, .24, "none", opacity=1); to(f"#{n}-w", t - .26, .24, "none", opacity=0)
    still = str(e.get("src", "")).lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
    a, b = e.get("zoom") or ([1, 1.09] if still else [1, 1])
    if a != b: fro(f"#{n}-w", {"scale": a}, {"scale": b}, s, round(t - s, 2), "none", late=True)
    if e.get("label"):
        x, _, sub = e["label"].partition("|")
        clip(n + "-l", s + .4, t, f'<div id="{n}-li" class="loc"><svg viewBox="0 0 24 24" width="{px(58):g}" height="{px(58):g}"><path fill="var(--accent)" d="M12 1.500a8 8 0 0 0-8 8c0 5.600 8 13 8 13s8-7.400 8-13a8 8 0 0 0-8-8zm0 11a3 3 0 1 1 0-6 3 3 0 0 1 0 6z"/></svg>'
                                  f'<div><strong>{mark(x)}</strong>{f"<small>{mark(sub)}</small>" if sub else ""}</div></div>', "locbox", 6,
             "bottom:" + u((110 if WIDE else CAPB) + (150 if any(a < t and b > s for a, b, _ in spoken) else 0)))   # above a caption
        pop(f"#{n}-li", s + .45, .35, 10, 24); leave(f"#{n}-li", t)
        shown.append((x + " " + sub, s + .45, t))
    if e.get("big"):
        rows = items(e, "big"); size = min(fit(plain(x), 110 if WIDE else 92, ROOM - boxes(x)) for x, _ in rows)
        h = ""
        for j, (x, a) in enumerate(rows):
            a = at(e, a, s + .3 + j * 1.2)
            if j:
                h += f'<div id="{n}-k{j}" class="link"></div>'; fro(f"#{n}-k{j}", {"scaleY": 0}, {"scaleY": 1}, a - .3, .3, "power2.out")
            h += f'<div id="{n}-b{j}" class="kl w">{boxed(x, a, f"{n}b{j}")}</div>'
            pop(f"#{n}-b{j}", a, .25, 12); shown.append((x, a, t))
        clip(n + "-t", s, t, f'<div id="{n}-ti" class="fill"><div class="fill veil"></div><div class="stage big" style="font-size:{u(size)}">{h}</div></div>', "fill", 6)
        fro(f"#{n}-ti", {"opacity": 0}, {"opacity": 1}, s, .24, "none"); leave(f"#{n}-ti", t, .24)
        covers.append((s, t, n, e))
    busy.append((s, t, n)); bright.append((s, t))


@style("cover outro", "kicker title sub logo width bg")
def card(e, n, s, t):
    first = e["style"] == "cover"; h = ""; a = s + (.1 if first else .25)
    if e.get("kicker"): h += f'<div id="{n}-k" class="kick">{mark(e["kicker"])}</div>'; pop(f"#{n}-k", a, .3)
    if e.get("logo"):
        h += f'<img id="{n}-l" src="{asset(e["logo"])}" style="width:{u(e.get("width", 420))}">'
        fro(f"#{n}-l", {"opacity": 0, "scale": .86}, {"opacity": 1, "scale": 1}, a, .5)
    for i, x in enumerate(e.get("title", "").split("|") if e.get("title") else []):
        h += f'<div id="{n}-t{i}" class="title" style="font-size:{u(fit(plain(x), 150 if first else 110, STAGE - boxes(x)))}">{boxed(x, a + .3 + i * .25, f"{n}t{i}")}</div>'
        pop(f"#{n}-t{i}", a + .15 + i * .25, .35, 14, 24)
    h += f'<div id="{n}-r" class="rule"></div>'
    fro(f"#{n}-r", {"scaleX": 0}, {"scaleX": 1}, a + .4, .5, "power2.inOut")
    if e.get("sub"):
        h += f'<div id="{n}-s" class="sub" style="font-size:{u(fit(plain(e["sub"]), 64, STAGE, 800))}">{mark(e["sub"])}</div>'; pop(f"#{n}-s", a + .7, .3, 8, 14)
    scene(n, s, t, f'<div class="stage">{h}</div>', e.get("bg", "brand"))
    covers.append((s, t, n, e)); tag_off.append((s, t))


@style("punch push", "scale from origin")
def zoom(e, n, s, t): zooms.append((s, t, e))


@style("caption", "text")
def caption(e, n, s, t): pass                     # collected below with "captions"


# ---------- run the plan ----------
TOP_KEYS = {"title", "source", "size", "fps", "focus", "zoom", "segments", "tail", "freeze", "burned_logo", "logo", "theme", "scenes", "captions", "audio", "end_fade", "note", "spelling", "grade", "loudness", "shade"}
for k in D:
    if k not in TOP_KEYS: warn(f'unknown key "{k}" at the top of the plan (ignored)')
caps, spans, chapters = [], [], []
listed = D.get("captions", [])
if isinstance(listed, str): listed = json.loads(P.file(listed).read_text(encoding="utf-8"))
for c in listed:
    if not (isinstance(c, list) and len(c) in (3, 4) and isinstance(c[2], str) and all(isinstance(x, (int, float)) for x in c[:2]) and c[0] < c[1]):
        stop(f'caption {json.dumps(c, ensure_ascii=False)}: write [from, to, "text"]')
raw = [dict(zip(("at", "to", "text", "seg"), c)) for c in listed] + [e for e in P.scenes if e.get("style") == "caption"]
def lands(c):
    """Where a caption falls in the edit: in every kept segment that holds most of it (reused ones only when it names them)."""
    a, b, seg = c["at"], c["to"], c.get("seg")
    if seg == "out": return [(a, b)]
    out = []
    for k, q in enumerate(P.segs):
        if q["id"] == seg if seg else not q.get("reuse"):
            x, y = max(a, q["in"]), min(b, q["out"] + (P.tail if k == len(P.segs) - 1 else 0))
            if y - x > .6 * (b - a): out.append((round(q["off"] + x - q["in"], 3), round(q["off"] + y - q["in"], 3)))
    return out
spoken = sorted((a, b, c["text"]) for c in raw for a, b in lands(c))
cut_away = sum(not lands(c) for c in raw)
for i, e in enumerate(P.scenes):
    name = e.get("style")
    if name not in STYLES: stop(f'scene {i}: no style "{name}"; styles: {", ".join(STYLES)}')
    f, keys = STYLES[name]
    label = f'scene {i} ({name} at {e.get("at")})'
    if odd := set(e) - keys: stop(f'{label}: unknown key {", ".join(sorted(odd))}; it takes {", ".join(sorted(keys))}')
    for k in ("at", "to"):
        if not isinstance(e.get(k), (int, float)): stop(f"{label}: needs a number in {k}")
    if name == "caption": continue
    s, t = P.T(e["at"], e.get("seg")), P.T(e["to"], e.get("seg"))
    if t - s < .3: stop(f"{label}: it ends {t - s:.2f}s after it starts")
    if e.get("bg", "brand") not in ("brand", "warm", "cold", "light", "sky", "blur"): stop(f'{label}: bg is brand, warm, cold, light, sky or blur')
    now[:] = label, s, t
    try:
        f(e, f"{name}{i}", s, t)
    except KeyError as x:
        stop(f"{label}: missing {x}")
    except (ValueError, TypeError, IndexError, AttributeError) as x:
        stop(f"{label}: something in it is empty or of the wrong kind ({x})")
    spans.append((s, t, name, i))
    if name == "chapter": chapters.append((s, t, e))

def floor(x): return min(.38 + .225 * len(plain(x).split()), 3)      # the seconds a line needs before it can be read
for x, a, b in shown:
    if b - a < floor(x): warn(f'on screen {max(0, b - a):.1f}s, too short to read: "{plain(x)}" at {P.src(a)}')

def minus(s, t, holes):
    """[s, t] without the holes."""
    parts = [(s, t)]
    for a, b in holes: parts = [q for x, y in parts for q in ((x, min(y, a)), (max(x, b), y)) if q[1] - q[0] > .05]
    return parts

corner = D.get("burned_logo") or ""
logo = D.get("logo")
if logo:
    c = logo.get("corner", "top-left")
    v, h_ = c.split("-")
    body.append(f'<img id="logo" src="{asset(logo["src"])}" style="width:{u(logo.get("width", 150))};{h_}:{u(70)};{v}:{u((TOP + 6 if v == "top" else CAPB) if TALL else 54)}">')
    for s, t, name, i in spans:
        if name not in ("outro", "cover") and (WIDE or name not in (("pip", "phone", "split") if logo.get("over_scenes", True) else ("pip", "phone", "split", "paper", "whiteboard", "flow", "burst", "relation", "timeline"))): continue   # vertical: the frame and the phone reach its corner
        put("#logo", 0, opacity=0) if s < .05 else to("#logo", s, .2, opacity=0)
        back = t + {"pip": .35, "phone": .05, "split": .05}.get(name, -.2)      # not before the frame or the phone has cleared the corner
        if back < P.total - .1 and not any(m in ("outro", "cover") and a <= back < b for a, b, m, _ in spans):      # the ending brings its own logo
            to("#logo", back, .2, opacity=1)
left = "top-right" in (corner, (logo or {}).get("corner", "top-left" if logo else ""))
for i, (s, t, e) in enumerate(chapters):
    if e.get("tag") is False: continue
    end = P.T(e["tag_to"], e.get("seg")) if e.get("tag_to") else chapters[i + 1][0] if i + 1 < len(chapters) else P.end
    for j, (a, b) in enumerate(minus(t + .1, end, tag_off)):
        k = f"tag{i}_{j}"
        clip(k, a, b, f'<div id="{k}-in" class="tag"><b>{str(e["n"]).zfill(2)}</b> {mark(e.get("tag") or plain(e["title"]))}</div>', "tagbox", 8,
             ("left:" if left else "right:") + u(96 if WIDE else 80) + (f";top:{u(TOP + 12)}" if TALL else ""))
        pop(f"#{k}-in", a, .3, 6); leave(f"#{k}-in", b)

# captions give way to every scene that already shows the words
hidden, size0 = [], 58 if WIDE else 60
quiet = [(a, b) for a, b, n, e in covers if e.get("captions") is not True] + [(P.T(e["at"], e.get("seg")), P.T(e["to"], e.get("seg"))) for e in P.scenes if e.get("captions") is False]
for i, (s, t, x) in enumerate(spoken):
    if i + 1 < len(spoken): t = min(t, spoken[i + 1][0] - .01)
    a, b = max(minus(s, t, quiet), key=lambda q: q[1] - q[0], default=(0, 0))
    if b - a < .72 * (t - s) or b - a < .5:
        hidden.append(f"{plain(x)} ({s:.1f}s)"); continue
    n = f"cap{i}"; w = width(plain(x), size0, 800)
    size = size0 if w <= ROOM or not WIDE and w > ROOM / .85 else fit(plain(x), size0, ROOM, 800, .85)     # a little too long: smaller, still one line
    if not WIDE and w > ROOM * 1.8: warn(f"caption longer than two lines, split it: {plain(x)}")
    box = any(a < q and b > p for p, q in bright)
    clip(n, a, b, f'<span id="{n}-t" class="cap{" box" if box else ""}" style="font-size:{u(size)};max-width:{u(ROOM)}">{mark(x)}</span>', "low", 9, kind="captions")
    pop(f"#{n}-t", a, .16, 5); leave(f"#{n}-t", b, .12)
    bottom.append((a, b, n))
    if b - a < floor(x): warn(f'caption too brief ({b - a:.1f}s): "{plain(x)}" at {P.src(a)}')
    caps.append((a, b, x))

# the picture: punch-ins and slow pushes. With a burned-in logo the zoom grows from its corner, so the logo stays whole
ORIGIN = {"bottom-right": "100% 100%", "bottom-left": "0% 100%", "top-right": "100% 0%", "top-left": "0% 0%"}.get(corner, "50% 35%")
zooms.sort(key=lambda z: z[0])
for s, t, e in zooms:
    o = e.get("origin", ORIGIN)
    if e["style"] == "punch": put("#zoom", s, scale=e.get("scale", 1.1), transformOrigin=o)
    else: fro("#zoom", {"scale": e.get("from", 1), "transformOrigin": o}, {"scale": e.get("scale", 1.1)}, s, round(t - s, 2), "none", late=True)
    if not any(abs(z[0] - t) < .05 for z in zooms) and t < P.total - .05: put("#zoom", t, scale=1)
cuts = [s["off"] + s["vin"] - s["in"] for s in P.segs] + [P.total]   # when each segment's picture starts
for i, s in enumerate(P.segs):                    # a segment that brings its own graphics (an old intro) runs without our shade
    if s.get("scrim") is False:
        put("#scrim", cuts[i], opacity=0)
        if cuts[i + 1] < P.total: put("#scrim", cuts[i + 1], opacity=1)
if D.get("end_fade", not any(x[2] == "outro" for x in spans)):
    fro("#fade", {"opacity": 0}, {"opacity": 1}, P.total - .75, .7, "power1.in")
for i, m in enumerate(D.get("audio", [])):
    s, t = P.T(m.get("at", 0), m.get("seg", "out")), P.T(m.get("to", P.total), m.get("seg", "out"))
    body.append(f'<audio id="au{i}" src="{asset(m["src"])}" data-start="{sec(s)}" data-duration="{sec(t - s)}" data-track-index="{50 + i}" '
                f'data-volume="{m.get("volume", .14)}" data-fade-in="{m.get("fade_in", .4)}" data-fade-out="{m.get("fade_out", .8)}"></audio>')

# ---------- what to look at before rendering ----------
def overlaps(rows):
    rows = sorted(rows, key=lambda r: r[0])
    return [(a, b) for i, a in enumerate(rows) for b in rows[i + 1:] if b[0] < a[1] - .06]
for a, b in overlaps(bottom): warn(f"{a[2]} and {b[2]} share the bottom of the screen at {P.src(b[0])}")
for a, b in overlaps(busy): warn(f"{a[2]} and {b[2]} overlap at {P.src(b[0])}")
for s, t, e in zooms:
    for a, b, n in busy:
        if n.startswith(("pip", "timeline")) and s < b and t > a: warn(f"zoom at {P.src(s)} runs into {n}: the framed picture would grow")
for a, b, n in busy:
    for c, d, m in busy:
        if n != m and 0 <= c - b < 1.2 and not (n.startswith("broll") and m.startswith("broll")): warn(f"{m} starts {c - b:.1f}s after {n}: show the speaker in between")
edges = sorted({0, *cuts, *(x for s, t, *_ in spans for x in (s, t))})
for a, b in zip(edges, edges[1:]):
    if b - a > 14 and not any(s <= a and t >= b for s, t, *_ in spans): warn(f"nothing changes for {b - a:.0f}s from {P.src(a)}: add a punch, b-roll or kinetic line")
LIMIT = {"kinetic": 9, "stacked": 2, "title": 1, "chapter": 5, "pip": 4, "timeline": 2, "verse": 4, "flow": 2, "burst": 1, "split": 1, "pills": 2, "phone": 1, "paper": 2, "whiteboard": 1, "relation": 1, "broll": 14, "cover": 1, "outro": 1}
used, scale = Counter(name for _, _, name, _ in spans), max(1, P.total / 180)
for k, v in used.items():
    if v > math.ceil(LIMIT.get(k, 1e9) * scale): warn(f"{k} is used {v} times; about {math.ceil(LIMIT[k] * scale)} suit {P.total:.0f}s")
if raw:                                           # speech without words on screen is usually a forgotten caption
    if not spoken: warn("no caption falls inside the kept parts: does the captions file cover these seconds?")
    own, last = [(q["off"], q["off"] + q["dur"]) for q in P.segs if q.get("scrim") is False], 0
    for a, b in sorted([(a, b) for a, b, _ in caps] + [(s, t) for s, t, *_ in covers]) + [(P.end, P.end)]:
        for x, y in minus(last, a, own):
            if y - x > 6: warn(f"no words on screen for {y - x:.0f}s from {P.src(x)}: is a caption missing?")
        last = max(last, b)
loud = sum("*" in x or "~" in x for _, _, x in caps)
if caps and loud > len(caps) * .45: warn(f"{loud} of {len(caps)} captions carry colour: colour only the word that matters")

# ---------- write ----------
css = re.sub(r"(?<![\w#.-])(-?\d*\.?\d+)u\b", lambda m: u(float(m[1])), (SKILL / "assets/style.css").read_text(encoding="utf-8"))
if sh := D.get("shade"):                          # vertical: where the dark ground under the words begins (% from the top) and how strong it is
    css += f'\n.port #scrim{{background:linear-gradient(rgba(var(--shade),0) {sh.get("from", 36)}%,rgba(var(--shade),{sh.get("mid", .7)}) {sh.get("full", 60)}%,rgba(var(--shade),{sh.get("end", .94)}) 100%)}}'
shade = ",".join(str(round(int(THEME["dark"][i:i + 2], 16) * .62)) for i in (1, 3, 5))
colours = ";".join(f"--{k}:{v}" for k, v in THEME.items() if k != "font")
nl = "\n"
(P.dir / "index.html").write_text(f"""<!doctype html>
<html lang="ar"><head><meta charset="utf-8"><title>{esc(D.get("title", P.dir.name))}</title>
<script src="assets/gsap.min.js"></script>
<style>
@font-face{{font-family:UI;src:url('assets/fonts/{FONTS["ui"].name}');font-weight:200 1000}}
@font-face{{font-family:Quran;src:url('assets/fonts/{FONTS["quran"].name}')}}
:root{{{colours};--shade:{shade};--top:{u(TOP)};--bot:{u(BOT)};--capb:{u(CAPB)}}}
{css}</style></head><body>
<div id="root" class="{"wide" if WIDE else "port"}" data-composition-id="main" data-start="0" data-duration="{sec(P.total)}" data-width="{W}" data-height="{H}" style="width:{W}px;height:{H}px">
<div class="fill bg-brand" style="z-index:0"></div>
<div id="foot" class="fill"><div id="zoom" class="fill"><video id="base" class="fill" src="assets/base.mp4" playsinline {'data-has-audio="true"' if P.info["audio"] else "muted"} data-start="0" data-duration="{sec(P.total)}" data-track-index="0"></video></div>{"".join(rings)}</div>
<div id="scrim" class="fill"{'' if bottom else ' style="display:none"'}></div>
{nl.join(body)}
<div id="fade" class="fill"></div>
</div>
<script>
window.__timelines=window.__timelines||{{}};
const tl=gsap.timeline({{paused:true}});
{nl.join(js)}
window.__timelines["main"]=tl;
</script></body></html>
""", encoding="utf-8")
# the moments worth a still: every text and scene just before it leaves, b-roll in its middle, the first frame, one plain caption (the snapshot tool adds the last frame)
stills = [(0, 1)] + [(b - .35, 2) for _, _, b in shown] + [((s + t) / 2 if name == "broll" else t - .35, 1) for s, t, name, _ in spans if name not in ("punch", "push")] + [((a + b) / 2, 0) for a, b, _ in caps[:1]]
picked = []
for t, _ in sorted(stills, key=lambda x: -x[1]):
    if all(abs(t - q) > .5 for q in picked): picked.append(max(0, t))
(P.dir / "shots.txt").write_text(",".join(f"{t:.2f}" for t in sorted(picked)))
print(f"index.html: {P.total}s, {W}x{H}, {len(caps)} captions, " + (", ".join(f"{v} {k}" for k, v in used.items()) or "no scenes"))
if cut_away: print(f"{cut_away} captions belong to parts that were cut")
if hidden: print(f"{len(hidden)} captions left out, a scene shows those words (compare them): " + " | ".join(hidden))
for m in notes: print("LOOK:", m)
