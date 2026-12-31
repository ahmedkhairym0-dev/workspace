"""montage verse 12:4 [12:5 ...]: the Uthmani text from two sources, compared, with its words numbered.

A plan names a verse as "verse": "12:4" and build.py takes the text from here, so nobody retypes Qur'an."""
import json, re, sys, unicodedata, urllib.error, urllib.request
from pathlib import Path

CACHE = Path.home() / ".cache/montage-styles/verses.json"
DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def fetch(url):
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20))
    except urllib.error.HTTPError as x:
        sys.exit(f"no such verse, or the site refused: {url} ({x.code})")
    except OSError as x:
        sys.exit(f"cannot reach {url.split('/')[2]}: {x}. Verses already used are kept in {CACHE}")


def tidy(s):       # the source's own spelling, untouched; only each pause mark is kept on its word
    return re.sub(r"\s+([\u06D6-\u06DB])", r"\1", s.replace("\ufeff", "").strip())


def bare(s):       # letters and vowels only: the two sources differ in pause marks and in the order of shadda and vowel
    s = re.sub(r"\u0640([\u064B-\u0652]*)\u0654", "\u0621\\1", s)          # one hamza, two spellings
    return re.sub(r"[\u06D6-\u06ED\u0640\u200c-\u200f\ufeff\s]", "", unicodedata.normalize("NFD", s))


def everyday(s):   # what the two everyday spellings may differ in: written sukun, doubled first letters, small signs
    s = re.sub(r"[\u0652\u0640\u06D6-\u06ED\u200c-\u200f\ufeff]", "", unicodedata.normalize("NFD", s))
    return " ".join(re.sub(r"^(.)([\u064B-\u0650]*)\u0651", r"\1\2", w) for w in s.split())


def simple(key):
    """The same verse in everyday (imla'i) spelling: الْقُرْآنَ, not ٱلْقُرْءَانَ."""
    known = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if key + " simple" not in known:
        base = verse(key)
        known = json.loads(CACHE.read_text(encoding="utf-8"))
        q = fetch(f"https://api.quran.com/api/v4/verses/by_key/{key}?fields=text_imlaei")["verse"]["text_imlaei"]
        other = fetch(f"https://api.alquran.cloud/v1/ayah/{key}/quran-simple")["data"]["text"]
        c, v = key.split(":")
        if v == "1" and c not in ("1", "9") and re.sub(r"[^\u0621-\u064A]", "", other.split()[0]) == "بسم":
            other = " ".join(other.split()[4:])
        known[key + " simple"] = {**base, "text": tidy(other), "match": everyday(q) == everyday(other)}
        CACHE.write_text(json.dumps(known, ensure_ascii=False, indent=1), encoding="utf-8")
    return known[key + " simple"]


def verse(key):
    """'12:4' -> {'text', 'surah', 'number', 'match'}; kept on disk after the first time."""
    if not re.fullmatch(r"\d{1,3}:\d{1,3}", key):
        sys.exit(f"verse must look like 12:4, not {key!r}")
    known = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if key not in known:
        c, v = key.split(":")
        q = next((x["text_uthmani"] for x in fetch(f"https://api.quran.com/api/v4/quran/verses/uthmani?verse_key={key}")["verses"] if x["verse_key"] == key), None)
        if not q:
            sys.exit(f"there is no verse {key}")
        r = fetch(f"https://api.alquran.cloud/v1/ayah/{key}/quran-uthmani")["data"]
        other = r["text"]
        if v == "1" and c not in ("1", "9") and re.sub(r"[^\u0621-\u064A]", "", other.split()[0]) == "بسم":
            other = " ".join(other.split()[4:])               # this source puts the basmala before verse 1
        name = re.sub(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]", "", r["surah"]["name"].replace("\u0627\u0653", "آ")).replace("ٱ", "ا")
        known[key] = {"text": tidy(q), "surah": name, "number": v.translate(DIGITS), "match": bare(q) == bare(other)}
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(known, ensure_ascii=False, indent=1), encoding="utf-8")
    return known[key]


if __name__ == "__main__":
    for key in [x for x in sys.argv[1:] if x != "--simple"]:
        r = (simple if "--simple" in sys.argv else verse)(key)
        print(f"{key}  {r['surah']} - {r['number']}  sources match: {'YES' if r['match'] else 'NO - do not use before checking a mushaf'}")
        print(r["text"])
        print("  " + "  ".join(f"{i}={w}" for i, w in enumerate(r["text"].split(), 1)))
