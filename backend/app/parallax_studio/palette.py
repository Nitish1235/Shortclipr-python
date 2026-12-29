"""Colour helpers for Parallax Studio.

Films carry hex colours from the director model. `from_colors` assembles the
renderer role map (base, light, hero, focus, and supporting roles) from those
values. Preset tables in vocabulary.json remain for studio option previews only.
"""
from __future__ import annotations

import colorsys
import re

from . import VOCAB

PALETTES = VOCAB["palettes"]
KEYS = ("base", "shade", "light", "hero", "focus", "secondary", "scan")
LIMITS = {"min_contrast": 1.6, "hue_gap": 0.12, "focus_gap": 0.08, "temp_gap": 0.2}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def rgb(h: str) -> tuple[float, float, float]:
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))  # type: ignore[return-value]


def hexc(r: float, g: float, b: float) -> str:
    return "#" + "".join(f"{round(max(0.0, min(1.0, c)) * 255):02x}" for c in (r, g, b))


def hsv(c: str) -> tuple[float, float, float]:
    return colorsys.rgb_to_hsv(*rgb(c))


def from_hsv(h: float, s: float, v: float) -> str:
    return hexc(*colorsys.hsv_to_rgb(h % 1, max(0.0, min(1.0, s)), max(0.0, min(1.0, v))))


def mix(a: str, b: str, t: float) -> str:
    A, B = rgb(a), rgb(b)
    return hexc(*(x + (y - x) * t for x, y in zip(A, B)))


def luminance(c: str) -> float:
    f = lambda x: x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    r, g, b = (f(x) for x in rgb(c))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def hue_gap(a: str, b: str) -> float:
    ha, sa, _ = hsv(a)
    hb, sb, _ = hsv(b)
    if sa < 0.18 or sb < 0.18:
        return 0.5
    d = abs(ha - hb)
    return min(d, 1 - d)


def warmth(c: str) -> float:
    r, _, b = rgb(c)
    return r - b


FORMAT_DEFAULT = {"parallel": "midnight_gold", "what_if": "earth_cobalt", "how_it_works": "neon_grid",
                  "comparison": "clinic_teal", "history": "sand_indigo", "promo": "citrus_ink"}
NEIGHBOURS = {"dusk_ember": ("rose_twilight", "sand_indigo"), "earth_cobalt": ("sand_indigo", "sunlit_grove"),
              "midnight_gold": ("rose_twilight", "neon_grid"), "clinic_teal": ("coral_sea", "citrus_ink"),
              "neon_grid": ("midnight_gold", "clinic_teal"), "sunlit_grove": ("citrus_ink", "earth_cobalt"),
              "coral_sea": ("citrus_ink", "clinic_teal"), "citrus_ink": ("coral_sea", "sunlit_grove"),
              "rose_twilight": ("dusk_ember", "midnight_gold"), "sand_indigo": ("earth_cobalt", "dusk_ember")}


def choose(topic: str, fmt: str = "", seed: int | None = None) -> str:
    """Pick the preset whose topics best match the brief."""
    words = [w for w in re.findall(r"[a-z]+", topic.lower())]
    best, score = "dusk_ember", 0
    scores = {}
    for name, p in PALETTES.items():
        keys = p["topics"].split()
        n = sum(1 for w in words for k in keys if w == k or (len(k) > 4 and w.startswith(k)))
        scores[name] = n
        if n > score:
            best, score = name, n
    if seed is not None:
        # Several fitting presets take turns from film to film.
        fits = [k for k, n in scores.items() if n and n >= score / 2]
        if len(fits) < 2:
            near = NEIGHBOURS.get(FORMAT_DEFAULT.get(fmt, "dusk_ember") if not score else best, ())
            fits = [*(fits or [FORMAT_DEFAULT.get(fmt, "dusk_ember")]), *near]
        return fits[seed % len(fits)]
    if score == 0:
        best = FORMAT_DEFAULT.get(fmt, best)
    return best


def problems(p: dict) -> list[str]:
    out = []
    if contrast(p["hero"], p["base"]) < LIMITS["min_contrast"] and hue_gap(p["hero"], p["base"]) < LIMITS["hue_gap"] * 2:
        out.append("hero colour blends into the base")
    if hue_gap(p["focus"], p["hero"]) < LIMITS["focus_gap"]:
        out.append("focus accent is too close to the hero colour")
    if hue_gap(p["focus"], p["base"]) < LIMITS["focus_gap"] and contrast(p["focus"], p["base"]) < LIMITS["min_contrast"]:
        out.append("focus accent blends into the base")
    if abs(warmth(p["light"]) - warmth(p["base"])) < LIMITS["temp_gap"]:
        out.append("light and base share the same temperature")
    if hsv(p["focus"])[1] < 0.5 or hsv(p["focus"])[2] < 0.7:
        out.append("focus accent is too dull")
    return out


def repair(p: dict) -> dict:
    """Adjust a colour system until its roles separate."""
    p = dict(p)
    bh, bs, bv = hsv(p["base"])
    p["base"] = from_hsv(bh, min(bs, 0.75), min(max(bv, 0.22), 0.72))
    bh, bs, bv = hsv(p["base"])
    if luminance(p["shade"]) >= luminance(p["base"]):
        p["shade"] = from_hsv(bh, min(1, bs + 0.1), bv * 0.45)

    if abs(warmth(p["light"]) - warmth(p["base"])) < LIMITS["temp_gap"]:
        p["light"] = "#8fd3ff" if warmth(p["base"]) > 0.1 else "#ffb35c"
    lh, ls, lv = hsv(p["light"])
    p["light"] = from_hsv(lh, min(ls, 0.75), max(lv, 0.92))

    hh, hs, hv = hsv(p["hero"])
    if hs >= 0.18:
        if hue_gap(p["hero"], p["base"]) < LIMITS["hue_gap"]:
            hh = (bh + 0.5) % 1
        p["hero"] = from_hsv(hh, max(hs, 0.6), max(hv, 0.78))
    elif contrast(p["hero"], p["base"]) < LIMITS["min_contrast"]:
        p["hero"] = "#f4efe6" if luminance(p["base"]) < 0.3 else "#1f2433"

    fh, fs, fv = hsv(p["focus"])
    fh = fh if fs > 0.15 else (bh + 0.42) % 1
    for _ in range(12):
        cand = from_hsv(fh, max(fs, 0.72), max(fv, 0.92))
        if hue_gap(cand, p["hero"]) >= LIMITS["focus_gap"] + 0.02 and (
                hue_gap(cand, p["base"]) >= LIMITS["focus_gap"] or contrast(cand, p["base"]) >= LIMITS["min_contrast"]):
            break
        fh = (fh + 0.083) % 1
    p["focus"] = cand

    sh, ss, sv = hsv(p["secondary"])
    if hue_gap(p["secondary"], p["focus"]) < LIMITS["focus_gap"]:
        sh = (bh + 0.15) % 1
    p["secondary"] = from_hsv(sh, max(0.3, min(ss, 0.7)), max(0.45, min(sv, 0.92)))
    xh, xs, xv = hsv(p["scan"])
    p["scan"] = from_hsv(xh, max(0.35, xs), max(0.9, xv))
    return p


def _valid_hex(val: object) -> str | None:
    if isinstance(val, str) and HEX.match(val):
        return val.lower()
    return None


def from_colors(raw: dict | None, story_palette: dict | None = None) -> dict:
    """Build the compose palette from model-supplied hex colours."""
    raw = raw or {}
    story = story_palette or {}
    hero = _valid_hex(raw.get("hero")) or _valid_hex(story.get("primary"))
    focus = _valid_hex(raw.get("focus")) or _valid_hex(story.get("accent"))
    base = _valid_hex(raw.get("base")) or _valid_hex(story.get("secondary"))
    if not hero and focus:
        hero = from_hsv((hsv(focus)[0] + 0.5) % 1, 0.55, 0.75)
    if not focus and hero:
        focus = from_hsv((hsv(hero)[0] + 0.42) % 1, 0.72, 0.92)
    if not base and hero:
        bh, bs, bv = hsv(hero)
        base = from_hsv(bh, min(bs, 0.5), max(0.22, bv * 0.35))
    hero = hero or "#4a7fd4"
    focus = focus or from_hsv((hsv(hero)[0] + 0.42) % 1, 0.72, 0.92)
    base = base or from_hsv(hsv(hero)[0], 0.35, 0.28)
    bh, bs, bv = hsv(base)
    shade = _valid_hex(raw.get("shade")) or from_hsv(bh, min(1, bs + 0.1), bv * 0.45)
    light = _valid_hex(raw.get("light")) or ("#8fd3ff" if warmth(base) > 0.1 else "#ffb35c")
    secondary = _valid_hex(raw.get("secondary")) or mix(hero, base, 0.45)
    scan = _valid_hex(raw.get("scan")) or mix(focus, light, 0.35)
    out = {"base": base, "shade": shade, "light": light, "hero": hero, "focus": focus, "secondary": secondary, "scan": scan}
    out["keyword"] = "#ffd23f" if luminance(focus) < 0.55 else focus
    out["name"] = "custom"
    return out


def system(name: str, overrides: dict | None = None) -> dict:
    """Load a vocabulary preset (preview art and tests only)."""
    preset = PALETTES.get(name) or PALETTES["dusk_ember"]
    out = {k: preset[k] for k in KEYS}
    for k, val in (overrides or {}).items():
        if k in KEYS and isinstance(val, str) and HEX.match(val):
            out[k] = val.lower()
    out = repair(out) if problems(out) else out
    out["name"] = name if name in PALETTES else "dusk_ember"
    out["keyword"] = "#ffd23f" if luminance(out["focus"]) < 0.55 else out["focus"]
    return out


def _stands_out(c: str, p: dict) -> bool:
    return hsv(c)[1] >= 0.25 and (contrast(c, p["base"]) >= LIMITS["min_contrast"] or hue_gap(c, p["base"]) >= LIMITS["hue_gap"] * 1.5) \
        and hue_gap(c, p["focus"]) >= LIMITS["focus_gap"]


def apply_to_story(story: dict, p: dict, keep: bool = False) -> None:
    """Bring the cast, sets and props into the colour system."""
    bh, _, _ = hsv(p["base"])
    focus = p["focus"]
    protagonist = (story.get("composition") or {}).get("hero") or (story["cast"][0]["id"] if story["cast"] else None)
    others = [m for m in story["cast"] if m["id"] != protagonist]
    # Parallel stories give every traveller a clear identity; elsewhere side characters stay calmer.
    many = (story.get("composition") or {}).get("layout") == "lanes"
    identity = [p["secondary"], from_hsv((hsv(p["hero"])[0] + 0.33) % 1, 0.6, 0.85), from_hsv((bh + 0.62) % 1, 0.55, 0.8)]
    for m in story["cast"]:
        if m["id"] == protagonist:
            lead = m["pants"] if m.get("outfit") == "overalls" else m["shirt"]
            if keep and _stands_out(lead, p):
                continue
            m["shirt"] = p["hero"]
            m["accent"] = p["secondary"]
            m["pants"] = mix(p["shade"], "#5a6070", 0.35)
            if m.get("outfit") == "overalls":
                # Overalls cover most of the body, so they carry the identity colour.
                m["pants"], m["shirt"] = p["hero"], mix(p["light"], "#fff6e8", 0.6)
    for i, m in enumerate(others):
        if keep and _stands_out(m["shirt"], p):
            continue
        c = identity[i % len(identity)]
        if hue_gap(c, focus) < LIMITS["focus_gap"]:
            c = from_hsv((hsv(focus)[0] + 0.3 + 0.2 * i) % 1, 0.55, 0.8)
        if not many:
            h, s, v = hsv(c)
            c = from_hsv(h, min(s, 0.42), min(v, 0.78))
        m["shirt"] = c
        m["accent"] = mix(c, p["light"], 0.45)
        m["pants"] = mix(p["shade"], c, 0.25)
    for s in story["sets"]:
        s["tint"] = p["base"]
    motif = (story.get("motif") or {}).get("prop")
    for prop in story["props"]:
        h, s, v = hsv(prop["color"])
        if prop["id"] == motif:
            prop["accent"] = focus
            if not story["cast"]:
                prop["color"] = p["hero"] if hsv(p["hero"])[1] > 0.3 else p["secondary"]
        elif s > 0.2 and hue_gap(prop["color"], focus) < 0.05:
            prop["color"] = from_hsv((h + 0.12) % 1, min(s, 0.6), v)
        else:
            prop["color"] = from_hsv(h, min(s, 0.75), v)
        if prop["id"] != motif:
            prop["accent"] = p["secondary"] if hue_gap(p["secondary"], prop["color"]) > 0.08 else mix(p["light"], p["base"], 0.3)
    story["palette"] = {"primary": p["hero"] if hsv(p["hero"])[1] > 0.3 else p["secondary"], "accent": focus, "secondary": p["base"]}
