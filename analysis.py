"""Evaluation helpers for the Constraint Poem & Colour Lab (FGCT6020).

Kept free of Streamlit / API imports so the logic can be unit-tested
(see test_analysis.py) and reused in the documentation as evidence.
"""
import colorsys
import json
import re
from statistics import mean

BASELINE = "No constraint (Baseline)"
LIPOGRAM = "Lipogram: Do NOT use the letter 'e'"
HAIKU = "Haiku (exactly 3 short lines)"
TAUTOGRAM = "Tautogram: Start as many words as possible with 'S'"
CONCRETE = "Concrete objects only (avoid emotion words like sad/lonely)"

CONSTRAINTS = [BASELINE, LIPOGRAM, HAIKU, TAUTOGRAM, CONCRETE]
PERSONAS = [
    "Neutral literary poet",
    "Minimalist brutalist architect",
    "Nostalgic 1970s film director",
    "Detached scientific observer",
]

HAIKU_TARGET = [5, 7, 5]
TAUTOGRAM_THRESHOLD = 0.8  # share of words that must start with 'S'
FALLBACK_PALETTE = ["#222222", "#555555", "#888888", "#CCCCCC"]

EMOTION_WORDS = {
    "sad", "sadness", "lonely", "loneliness", "lonesome", "happy", "happiness",
    "angry", "anger", "fear", "afraid", "love", "loved", "grief", "joy",
    "joyful", "sorrow", "sorrowful", "hope", "hopeful", "despair",
    "melancholy", "nostalgia", "nostalgic", "anxious", "anxiety", "longing",
    "miserable", "heartbroken", "depressed", "bitter", "regret", "wistful",
    "gloom", "gloomy", "yearning", "tender", "weary", "mourning", "bliss",
}

_WORD_RE = re.compile(r"[A-Za-z']+")


# ---------------------------------------------------------------- text
def words(text):
    return _WORD_RE.findall(text)


def count_syllables(word):
    """Rough English syllable estimate (vowel groups). Heuristic only."""
    w = word.lower().strip("'")
    if not w:
        return 0
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and not w.endswith("le") and n > 1:
        n -= 1
    return max(n, 1)


def check_constraint(constraint, poem):
    """Return {"passed": bool, "score": 0..1, "detail": str} for a poem."""
    lines = [ln for ln in poem.splitlines() if ln.strip()]
    ws = words(poem)

    if constraint == LIPOGRAM:
        e_count = poem.lower().count("e")
        letters = sum(ch.isalpha() for ch in poem)
        return {
            "passed": e_count == 0,
            "score": 1 - e_count / max(letters, 1),
            "detail": f"{e_count} occurrence(s) of the letter 'e'",
        }

    if constraint == HAIKU:
        syl = [sum(count_syllables(w) for w in words(ln)) for ln in lines]
        if len(lines) != 3:
            return {
                "passed": False,
                "score": 0.0,
                "detail": f"{len(lines)} lines (expected 3)",
            }
        error = sum(abs(a - b) for a, b in zip(syl, HAIKU_TARGET))
        return {
            "passed": error <= 2,  # tolerance: the syllable counter is a heuristic
            "score": max(0.0, 1 - error / 17),
            "detail": f"3 lines, approx. syllables {'/'.join(map(str, syl))} (target 5/7/5)",
        }

    if constraint == TAUTOGRAM:
        s_words = sum(1 for w in ws if w.lower().startswith("s"))
        share = s_words / max(len(ws), 1)
        return {
            "passed": share >= TAUTOGRAM_THRESHOLD,
            "score": share,
            "detail": f"{s_words}/{len(ws)} words start with 'S' ({share:.0%})",
        }

    if constraint == CONCRETE:
        hits = [w for w in ws if w.lower() in EMOTION_WORDS]
        return {
            "passed": not hits,
            "score": 1 - len(hits) / max(len(ws), 1),
            "detail": "no emotion words found" if not hits
            else f"emotion words used: {', '.join(sorted(set(h.lower() for h in hits)))}",
        }

    return {"passed": True, "score": 1.0, "detail": "no constraint applied"}


# -------------------------------------------------------------- colour
def clean_hex(code, fallback="#888888"):
    s = str(code).strip().lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{3}", s):
        s = "".join(c * 2 for c in s)
    if re.fullmatch(r"[0-9a-fA-F]{6}", s):
        return "#" + s.upper()
    return fallback


def hex_to_rgb(code):
    s = clean_hex(code).lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def rel_luminance(rgb):
    """WCAG relative luminance."""
    def channel(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def palette_metrics(palette):
    """Descriptive metrics: warmth share, brightness, saturation, WCAG contrast."""
    rgbs = [hex_to_rgb(c) for c in palette]
    hsvs = [colorsys.rgb_to_hsv(*(v / 255 for v in rgb)) for rgb in rgbs]
    warm = sum(
        1 for h, s, _ in hsvs
        if s > 0.15 and (h <= 70 / 360 or h >= 330 / 360)
    )
    lums = [rel_luminance(rgb) for rgb in rgbs]
    return {
        "warmth": warm / len(hsvs),
        "brightness": mean(v for _, _, v in hsvs),
        "saturation": mean(s for _, s, _ in hsvs),
        "contrast": (max(lums) + 0.05) / (min(lums) + 0.05),
    }


# ----------------------------------------------------------------- I/O
def parse_model_json(text):
    """Parse model output as JSON, tolerating Markdown code fences."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip())
    return json.loads(cleaned)
