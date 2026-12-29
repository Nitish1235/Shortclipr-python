"""Validation and normalization for the Parallax Studio film document.

Each validator returns a usable document plus a list of issues. Issues are fed
back to the model for a repair; whatever remains is coerced to safe values so
the compiler always receives a valid document.
"""
from __future__ import annotations

import re
from typing import Any

from . import VOCAB

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
SKINS = ["#f6d2b8", "#eab48f", "#c98d64", "#a86e4a", "#7d4e33", "#5a3624"]
HAIRS = ["#2a1c16", "#4a2e1e", "#8a5a2e", "#d9b46a", "#b8482e", "#1c1c24", "#e8e4dc"]
FURS = {"dog": "#c08a52", "cat": "#e0a060", "rabbit": "#e8e4e0", "bear": "#8a5a3a", "fox": "#e07a3a", "bird": "#5aa0e0", "mouse": "#a8a0a8"}


def _s(v: Any, limit: int = 200, default: str = "") -> str:
    if not isinstance(v, (str, int, float)) or isinstance(v, bool):
        return default
    return " ".join(str(v).split())[:limit] or default


def _id(v: Any, fallback: str) -> str:
    s = re.sub(r"[^a-z0-9_]+", "_", _s(v, 40).lower()).strip("_")
    return s or fallback


def _hex(v: Any, default: str) -> str:
    return v.lower() if isinstance(v, str) and HEX.match(v) else default


def _list(v: Any) -> list:
    return v if isinstance(v, list) else []


def _dict(v: Any) -> dict:
    return v if isinstance(v, dict) else {}


def _num(v: Any, lo: float, hi: float, default: float) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if f != f:
        return default
    return max(lo, min(hi, f))


class Checker:
    def __init__(self) -> None:
        self.issues: list[str] = []

    def issue(self, msg: str) -> None:
        if len(self.issues) < 40:
            self.issues.append(msg)

    def enum(self, v: Any, allowed, default: str, where: str, required: bool = True) -> str:
        key = _s(v, 40).lower().replace(" ", "_").replace("-", "_")
        if key in allowed:
            return key
        if required or v not in (None, ""):
            self.issue(f"{where}: '{_s(v, 40)}' is not an allowed value")
        return default


MONTAGE_WORDS = 1.15


def word_budget(duration: int, fmt: str, mode: str = "narrative") -> tuple[int, int]:
    if mode == "montage":
        lo, hi = beat_budget(duration, fmt)
        return max(4, int(duration * 0.35)), max(lo * 3, int(duration * MONTAGE_WORDS * 1.6))
    wps = VOCAB["formats"][fmt]["words_per_second"]
    target = duration * wps
    return int(target * 0.85), int(target * 1.05)


def beat_budget(duration: int, fmt: str) -> tuple[int, int]:
    n = duration / VOCAB["formats"][fmt]["beat_seconds"]
    return max(4, round(n * 0.8)), max(5, round(n * 1.2))


CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")


def tokenize(text: str) -> list[str]:
    """Split narration into timing units; unspaced scripts are cut into short chunks."""
    out: list[str] = []
    for chunk in text.split():
        if CJK.search(chunk) and len(chunk) > 4:
            for part in re.findall(r".{1,4}[。、！？,.!?]*", chunk):
                out.append(part)
        else:
            out.append(chunk)
    return out


LABELS = {"narrator", "voiceover", "scene", "shot", "beat", "visual", "action", "audio", "sfx"}


def clean_narration(v: Any, names: tuple[str, ...] = ()) -> str:
    text = _s(v, 400)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\[[^\]]*\]|\([^)]*\)|\*[^*]{1,60}\*", " ", text).strip()
    m = re.match(r"^([^\W\d][\w ]{0,24}?)\s*:\s+", text)
    if m:
        lead = m.group(1)
        if lead.lower() in LABELS or lead.lower() in {n.lower() for n in names}:
            text = text[m.end():]
        elif re.fullmatch(r"[A-Z][a-z]{1,18}", lead):
            # Keep a lead-in such as "Remember:" that the voice engine would drop.
            text = f"{lead}, {text[m.end():]}"
    text = re.sub(r"[*_`#<>]", "", text)
    text = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]", "", text)
    text = " ".join(text.split())
    if len(text) > 1 and text[0] in '"“' and text[-1] in '"”':
        text = text[1:-1].strip()
    if text and text.rstrip('"”’\'')[-1:] not in tuple(".!?…。！？।"):
        text = text.rstrip(",;:—–- ") + ("。" if CJK.search(text) else ".")
    return text


def count_words(text: str) -> int:
    cjk = len(CJK.findall(text))
    if cjk:
        return max(1, round(cjk / 2.2))
    return len(tokenize(text))


_STOP = {
    "a", "an", "the", "and", "or", "but", "so", "of", "to", "in", "on", "at", "for", "with", "from",
    "into", "was", "were", "is", "are", "be", "been", "it", "its", "that", "this", "then", "than",
    "as", "by", "up", "out", "all", "again", "whole", "once", "into", "onto", "over", "across",
}


def _content_words(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9']+", text.lower())
    out = set()
    for word in words:
        stem = word[:-1] if word.endswith("s") and len(word) > 4 else word
        if stem not in _STOP and len(stem) > 2:
            out.add(stem)
    return out


def script_issues(lines: list[str], c: Checker, beats: list[dict] | None = None, motif: str = "", fmt: str = "", mode: str = "") -> None:
    if not lines:
        return
    if re.match(r"(?i)(welcome|hello|hey guys|in this video|today we|did you know|once upon|this is the story|there was once)\b", lines[0]):
        c.issue("narration: the opening is a generic introduction; start in the action")
    if re.search(r"(?i)like and subscribe|smash that|hit the bell", lines[-1]):
        c.issue("narration: the ending is a generic call to subscribe")
    for i, line in enumerate(lines):
        if re.search(r"(?i)\band then\b", line):
            c.issue(f"narration: line {i + 1} is linked with 'and then'; use but or so")
    for i in range(1, len(lines)):
        if lines[i].lower() == lines[i - 1].lower():
            c.issue(f"narration: line {i + 1} repeats the line before it")
            continue
        before, after = _content_words(lines[i - 1]), _content_words(lines[i])
        shared = before & after
        if len(shared) >= 3 and len(shared) / len(before | after) >= 0.6:
            c.issue(f"narration: line {i + 1} restates the line before it; show the next change")
    if len(lines) >= 2 and mode != "montage":
        opened, closed = _content_words(lines[0]), _content_words(lines[-1])
        motif_words = _content_words(motif.replace("_", " "))
        if opened and not (closed & (opened | motif_words)):
            c.issue("narration: the ending does not answer the opening or bring the motif back")
    if beats and len(beats) >= 5:
        roles = {b.get("role") for b in beats}
        structure = VOCAB["formats"].get(fmt, {}).get("structure", [])
        if "turn" in structure and "turn" not in roles:
            c.issue("narration: the story has no turn")
        if "payoff" in structure and "payoff" not in roles:
            c.issue("narration: the story has no payoff")


STORY_MODES = ("narrative", "dialogue", "montage")
MONTAGE_ALIASES = ("silent", "text", "text_and_music", "text_music", "no_voice", "silent_montage")


def story_mode_of(source: dict | None) -> str:
    mode = _s((source or {}).get("story_mode"), 20).lower().replace(" ", "_").replace("-", "_")
    if mode in ("narration", "narrator", "voiceover"):
        return "narrative"
    if mode in ("characters", "talking", "character_dialogue"):
        return "dialogue"
    if mode in MONTAGE_ALIASES:
        return "montage"
    return mode if mode in STORY_MODES else "narrative"


def _story_mode_key(value: Any) -> str:
    return _s(value, 40).lower().replace(" ", "_").replace("-", "_")


def choose_story_mode(options: dict, chosen: dict, checker: Checker | None = None, fmt: str = "") -> str:
    requested = _s(options.get("story"), 20).lower() or "auto"
    if requested in STORY_MODES:
        return requested
    raw = chosen.get("story_mode")
    if raw in (None, ""):
        return "narrative"
    key = _story_mode_key(raw)
    mode = story_mode_of({"story_mode": raw})
    aliases = {"narration", "narrator", "voiceover", "characters", "talking", "character_dialogue", *MONTAGE_ALIASES}
    if key in STORY_MODES or key in aliases:
        # Auto only drops the voice for formats that read well as captions and music.
        if mode == "montage" and not VOCAB["formats"].get(fmt, {}).get("montage"):
            return "narrative"
        return mode
    if checker:
        checker.issue(f"concept.story_mode: '{_s(raw, 40)}' is not an allowed value")
    return "narrative"


def mode_issues(mode: str, beats: list[dict], cast: list[dict], c: Checker, speech: bool = True) -> None:
    speakers = [b.get("speaker") for b in beats]
    spoken = [s for s in speakers if s]
    silent = [s for s in speakers if not s]
    if mode == "montage":
        if spoken:
            c.issue("script: a montage film has no spoken lines; set every speaker to null")
        for i, beat in enumerate(beats):
            line = beat.get("narration") or ""
            if count_words(line) > 9:
                c.issue(f"beats[{i}].narration: a montage caption is at most 8 words")
            elif _NARRATOR.search(line) or _TALKING.search(line):
                c.issue(f"beats[{i}].narration: a montage caption cannot use narrator framing")
        return
    if spoken and silent:
        c.issue("script: do not mix narrator lines and character dialogue in the same film")
    if mode == "narrative":
        if spoken:
            c.issue("script: a narrative film is told by the narrator; do not add character dialogue")
        return
    if silent:
        c.issue("script: a dialogue film has no narrator; every line is spoken by a character")
    if len(cast) < 2:
        c.issue("cast: character dialogue needs at least two characters who can speak to each other")
    if len(set(spoken)) < 2:
        c.issue("script: character dialogue needs at least two characters speaking to each other")
    if speech:
        dialogue_speech_issues(beats, cast, c)


_REPORT_VERBS = r"said|says|replied|replies|asked|asks|answered|answers|whispered|whispers|shouted|shouts|told|tells"
_TALKING = re.compile(r"(?i)\b(?:he|she|they|someone)(?:\s+(?:is|are)|['’]s|['’]re)\s+talking\b")
_REPORTS = re.compile(rf"(?i)\b(?:he|she|they)\s+(?:{_REPORT_VERBS})\b")
_NARRATOR = re.compile(
    r"(?i)(?:\b(?:narrator|voiceover|voice-over)\b|\bin this scene\b|^meanwhile\b|^we see\b|\bthe camera\s+(?:pans|cuts|shows|zooms|drifts|moves|follows|tilts)\b)"
)
_STAGE = re.compile(r"(?i)(\[[^\]]+\]|\([^)]*\)|\*[^*]+\*|stage direction)")
_ACTION = re.compile(
    r"(?i)^(?:walks|runs|picks|holds|turns|looks|goes|comes|stands|sits|starts|begins|nods|smiles|points|takes|puts|opens|closes)\b"
)
_MODAL_NAMES = {"will", "may", "can", "must", "shall", "might", "would", "could", "should"}


def _cast_names(cast: list[dict]) -> list[str]:
    return [m.get("name") or "" for m in cast if m.get("name")]


def _name_alt(names: list[str], flags: str = "") -> str:
    ordered = sorted({n for n in names if n}, key=len, reverse=True)
    return "|".join(re.escape(n) for n in ordered)


def _reports_speech(line: str, names: list[str]) -> bool:
    if _REPORTS.search(line):
        return True
    for name in names:
        verb = rf"\s+(?:{_REPORT_VERBS})\b"
        if name.lower() in _MODAL_NAMES:
            pattern = rf"\b{re.escape(name)}{verb}"
        else:
            pattern = rf"(?i)\b{re.escape(name)}{verb}"
        if re.search(pattern, line):
            return True
    return False


def _narrates_action(line: str, names: list[str]) -> bool:
    alt = _name_alt(names)
    if not alt:
        return False
    if re.search(rf"(?i)\b(?:{alt})(?:\s+is|['’]s)\s+talking\b", line):
        return True
    if re.match(rf"(?i)^(?:{alt})\s+(?:is|was|are|were)\s+\w+ing\b", line):
        return True
    return bool(re.match(rf"(?i)^(?:{alt})\s+(?:walks|runs|picks|holds|turns|looks|goes|comes|stands|sits|starts|begins|nods|smiles|points|takes|puts|opens|closes)\b", line))


def raw_dialogue_issues(index: int, raw: Any, c: Checker, names: list[str] | None = None) -> None:
    """Flag stage directions before cleaning strips labels, brackets, and asterisks."""
    text = _s(raw, 400)
    if not text:
        return
    where = f"beats[{index}].narration"
    if _STAGE.search(text):
        c.issue(f"{where}: dialogue cannot include a stage direction or scene description")
        return
    alt = _name_alt(names or [])
    labeled = re.match(rf"(?i)^(?:{alt})\s*:\s*(.+)$", text) if alt else None
    if labeled and (_ACTION.search(labeled.group(1)) or _narrates_action(labeled.group(1), names or [])):
        c.issue(f"{where}: dialogue cannot include a stage direction or scene description")


def dialogue_speech_issues(beats: list[dict], cast: list[dict], c: Checker) -> None:
    """Reject dialogue lines that narrate the scene instead of speaking it."""
    names = _cast_names(cast)
    for i, beat in enumerate(beats):
        line = beat.get("narration") or ""
        where = f"beats[{i}].narration"
        if _TALKING.search(line) or (names and re.search(rf"(?i)\b(?:{_name_alt(names)})(?:\s+is|['’]s)\s+talking\b", line)):
            c.issue(f"{where}: dialogue cannot narrate that someone is talking; write the spoken words")
        elif _reports_speech(line, names):
            c.issue(f"{where}: dialogue cannot report what someone said; let that character speak")
        elif _NARRATOR.search(line):
            c.issue(f"{where}: dialogue cannot use narrator framing")
        elif _STAGE.search(line) or _narrates_action(line, names):
            c.issue(f"{where}: dialogue cannot include a stage direction or scene description")


def dialogue_locked(concept: dict | None) -> bool:
    return _s((concept or {}).get("story"), 20).lower() == "dialogue"


def enforce_story_mode(mode: str, beats: list[dict], cast: list[dict], locked: bool = False) -> str:
    """Coerce a film to one storytelling mode so narration and dialogue never mix."""
    cast_ids = [m["id"] for m in cast]
    # Auto may fall back only when dialogue was not locked and two characters cannot talk.
    if mode == "dialogue" and len(cast_ids) < 2 and not locked:
        mode = "narrative"
    if mode in ("narrative", "montage"):
        for beat in beats:
            beat["speaker"] = None
        return mode
    previous = None
    for beat in beats:
        pool = [cid for cid in beat.get("cast") or [] if cid in cast_ids] or cast_ids
        speaker = beat.get("speaker") if beat.get("speaker") in pool else None
        if not speaker and pool:
            speaker = next((cid for cid in pool if cid != previous), pool[0])
        if speaker and speaker not in beat["cast"] and len(beat["cast"]) < 3:
            beat["cast"] = [*beat["cast"], speaker]
        beat["speaker"] = speaker
        previous = speaker
    speakers = {b.get("speaker") for b in beats if b.get("speaker")}
    if len(cast_ids) >= 2 and len(speakers) < 2 and beats:
        other = next((cid for cid in cast_ids if cid != beats[-1].get("speaker")), None)
        if other:
            target = beats[-1]
            if other not in target["cast"] and len(target["cast"]) < 3:
                target["cast"] = [*target["cast"], other]
            if other in target["cast"]:
                target["speaker"] = other
    return mode


def validate_concept(data: Any, options: dict) -> tuple[dict, list[str]]:
    c = Checker()
    data = _dict(data)
    concepts = [x for x in _list(data.get("concepts")) if isinstance(x, dict)]
    if len(concepts) < 2:
        c.issue("concepts: provide three candidate concepts")
    if not concepts:
        concepts = [{}]
    idx = int(_num(data.get("chosen"), 0, len(concepts) - 1, 0))
    chosen = concepts[idx]
    fmt = options["format"] if options["format"] != "auto" else c.enum(chosen.get("format"), VOCAB["formats"], "story", "concept.format")
    look = options["look"] if options["look"] != "auto" else c.enum(chosen.get("look"), VOCAB["looks"], "storybook", "concept.look")
    story_mode = choose_story_mode(options, chosen, c, fmt)
    structure = VOCAB["formats"][fmt]["structure"]
    out = {
        "format": fmt,
        "look": look,
        "story": _s(options.get("story"), 20).lower() or "auto",
        "story_mode": story_mode,
        "title": _s(chosen.get("title"), 90, "Untitled"),
        "logline": _s(chosen.get("logline"), 300),
        "hook": _s(chosen.get("hook"), 240),
        "stakes": _s(chosen.get("stakes"), 240),
        "turn": _s(chosen.get("turn"), 240),
        "payoff": _s(chosen.get("payoff"), 240),
        "motif": _s(chosen.get("motif"), 160),
        "why": _s(data.get("why"), 300),
    }
    for key in ("logline", "hook", "stakes", "turn", "payoff", "motif"):
        if key in ("turn", "payoff") and key not in structure and VOCAB["formats"][fmt].get("composition"):
            continue
        if not out[key]:
            c.issue(f"concept.{key}: missing")
    if options.get("palette", "auto") in VOCAB["palettes"]:
        out["palette"] = options["palette"]
    return out, c.issues


MUSIC_FOR = {"story": "warm", "explainer": "bright", "history": "cinematic", "motivation": "uplifting", "promo": "corporate"}


def _names(cast: list[dict]) -> tuple[str, ...]:
    return tuple(x for m in cast for x in (m["id"], m["name"]))


def validate_story(data: Any, concept: dict, duration: int) -> tuple[dict, list[str]]:
    c = Checker()
    data = _dict(data)
    fmt = concept["format"]
    pal = _dict(data.get("palette"))
    palette = {
        "primary": _hex(pal.get("primary"), "#3d6fd8"),
        "accent": _hex(pal.get("accent"), "#f2a93b"),
        "secondary": _hex(pal.get("secondary"), "#4fb39a"),
    }
    if any(not HEX.match(str(pal.get(k, ""))) for k in palette):
        c.issue("palette: primary, accent and secondary must be #rrggbb")

    cast, seen = [], set()
    for i, raw in enumerate(_list(data.get("cast"))[:4]):
        raw = _dict(raw)
        cid = _id(raw.get("id") or raw.get("name"), f"c{i}")
        if cid in seen:
            c.issue(f"cast[{i}].id: duplicate '{cid}'")
            continue
        seen.add(cid)
        w = f"cast.{cid}"
        kind = c.enum(raw.get("kind"), VOCAB["cast_kinds"], "human", f"{w}.kind")
        species = c.enum(raw.get("species"), VOCAB["species"], "dog", f"{w}.species", required=kind == "animal")
        age = c.enum(raw.get("age"), VOCAB["ages"], "adult", f"{w}.age", required=kind == "human")
        member = {
            "id": cid,
            "name": _s(raw.get("name"), 40, cid.title()),
            "kind": kind,
            "species": species,
            "age": age,
            "build": c.enum(raw.get("build"), VOCAB["builds"], "average", f"{w}.build", required=False),
            "skin": _hex(raw.get("skin"), FURS[species] if kind == "animal" else SKINS[i % len(SKINS)]),
            "hair": _hex(raw.get("hair"), "#d8d4cc" if age == "elder" else HAIRS[i % len(HAIRS)]),
            "hair_style": c.enum(raw.get("hair_style"), VOCAB["hair_styles"], "short", f"{w}.hair_style", required=kind == "human"),
            "outfit": c.enum(raw.get("outfit"), VOCAB["outfits"], "tshirt", f"{w}.outfit", required=kind == "human"),
            "shirt": _hex(raw.get("shirt"), [palette["primary"], palette["secondary"], palette["accent"], "#c45a7a"][i]),
            "pants": _hex(raw.get("pants"), "#3a4258"),
            "accent": _hex(raw.get("accent"), palette["accent"]),
            "accessory": c.enum(raw.get("accessory") or "none", VOCAB["accessories"], "none", f"{w}.accessory", required=False),
            "face_shape": c.enum(raw.get("face_shape"), VOCAB["face_shapes"], "round", f"{w}.face_shape", required=False),
            "eyes": c.enum(raw.get("eyes"), VOCAB["eye_styles"], "round", f"{w}.eyes", required=False),
            "personality": _s(raw.get("personality"), 160),
            "voice": _s(raw.get("voice"), 60),
        }
        cast.append(member)
    # An empty cast is valid when the props carry the film.

    sets = []
    for i, raw in enumerate(_list(data.get("sets"))[:4]):
        raw = _dict(raw)
        sid = _id(raw.get("id") or raw.get("kind"), f"set{i}")
        if any(s["id"] == sid for s in sets):
            continue
        w = f"sets.{sid}"
        sets.append({
            "id": sid,
            "kind": c.enum(raw.get("kind"), VOCAB["sets"], "studio", f"{w}.kind"),
            "time": c.enum(raw.get("time") or "day", VOCAB["times"], "day", f"{w}.time"),
            "weather": c.enum(raw.get("weather") or "clear", VOCAB["weather"], "clear", f"{w}.weather"),
            "tint": _hex(raw.get("tint"), palette["primary"]),
            "description": _s(raw.get("description"), 200),
        })
    if not sets:
        c.issue("sets: at least one set is required")
        sets.append({"id": "main", "kind": "studio", "time": "day", "weather": "clear", "tint": palette["primary"], "description": ""})

    props, custom = [], 0
    for i, raw in enumerate(_list(data.get("props"))[:12]):
        raw = _dict(raw)
        pid = _id(raw.get("id") or raw.get("name") or raw.get("kind"), f"p{i}")
        if pid in seen:
            c.issue(f"props[{i}].id: '{pid}' is already used")
            continue
        seen.add(pid)
        kind = c.enum(raw.get("kind"), VOCAB["props"], "custom", f"props.{pid}.kind")
        if kind == "custom":
            custom += 1
            if custom > 3:
                c.issue(f"props.{pid}: at most three custom props; use a library kind")
                kind = "box"
        size = VOCAB["props"][kind]
        if kind == "custom":
            size = c.enum(raw.get("size") or "small", VOCAB["prop_sizes"], "small", f"props.{pid}.size")
        props.append({
            "id": pid,
            "name": _s(raw.get("name"), 40, pid.replace("_", " ")),
            "kind": kind,
            "size": size,
            "color": _hex(raw.get("color"), [palette["accent"], palette["primary"], palette["secondary"]][i % 3]),
            "accent": _hex(raw.get("accent"), palette["secondary"] if i % 2 == 0 else palette["accent"]),
            "description": _s(raw.get("description"), 240),
        })

    cast_ids = [m["id"] for m in cast]
    set_ids = [s["id"] for s in sets]
    prop_ids = [p["id"] for p in props]
    roles = set(VOCAB["formats"][fmt]["structure"]) | {"hook", "setup", "rising", "mechanism", "turn", "payoff", "ending"}
    names = _names(cast)
    by_name = {_id(m["name"], ""): m["id"] for m in cast}
    beats = []
    dialogue_script = story_mode_of(concept) == "dialogue" and not (
        len(cast) < 2 and not dialogue_locked(concept)
    )
    mode_in = story_mode_of(concept)
    for i, raw in enumerate(_list(data.get("beats"))[:30]):
        raw = _dict(raw)
        if dialogue_script:
            raw_dialogue_issues(i, raw.get("narration"), c, names)
        text = clean_narration(raw.get("narration"), names)
        if not text:
            c.issue(f"beats[{i}].narration: missing")
            continue
        sid = _id(raw.get("set"), "")
        if sid not in set_ids:
            c.issue(f"beats[{i}].set: unknown set '{_s(raw.get('set'), 40)}'")
            sid = beats[-1]["set"] if beats else set_ids[0]
        bc = [_id(x, "") for x in _list(raw.get("cast"))]
        bp = [_id(x, "") for x in _list(raw.get("props"))]
        for x in bc:
            if x not in cast_ids:
                c.issue(f"beats[{i}].cast: unknown character '{x}'")
        for x in bp:
            if x not in prop_ids:
                c.issue(f"beats[{i}].props: unknown prop '{x}'")
        bc = list(dict.fromkeys(x for x in bc if x in cast_ids))[:3]
        bp = list(dict.fromkeys(x for x in bp if x in prop_ids))[:5]
        if not bc and not bp:
            c.issue(f"beats[{i}]: nothing is on screen")
            if cast_ids:
                bc = [cast_ids[0]]
            elif prop_ids:
                bp = [prop_ids[0]]
        speaker = _id(raw.get("speaker"), "") or None
        if speaker in ("narrator", "none", "null") and speaker not in cast_ids:
            speaker = None
        if speaker and speaker not in cast_ids:
            speaker = by_name.get(speaker, speaker)
        if speaker in cast_ids and speaker not in bc and len(bc) < 3:
            bc.append(speaker)
        if speaker and speaker not in bc:
            c.issue(f"beats[{i}].speaker: '{speaker}' is not in this beat's cast")
            speaker = None
        intent = _s(raw.get("intent"), 240)
        if not intent:
            c.issue(f"beats[{i}].intent: name the subject that changes in this beat")
        beats.append({
            "role": c.enum(raw.get("role"), roles, "rising", f"beats[{i}].role"),
            "narration": text,
            "set": sid,
            "cast": bc,
            "props": bp,
            "speaker": speaker,
            "intent": intent,
            "_raw": raw,
        })
    lo, hi = beat_budget(duration, fmt)
    if not lo <= len(beats) <= hi:
        c.issue(f"beats: {len(beats)} beats; write between {lo} and {hi}")
    words = sum(count_words(b["narration"]) for b in beats)
    wlo, whi = word_budget(duration, fmt, mode_in)
    if not wlo * 0.9 <= words <= whi * 1.1:
        c.issue(f"narration: {words} words; the budget is {wlo} to {whi}")
    if beats and beats[0]["role"] != "hook":
        c.issue("beats[0].role: the first beat must be the hook")
        beats[0]["role"] = "hook"
    if len(beats) > 1 and beats[-1]["role"] != "ending":
        c.issue("beats[-1].role: the last beat must be the ending")
        beats[-1]["role"] = "ending"
    motif_hint = _s(_dict(data.get("motif")).get("prop") or data.get("motif"), 40)
    mode = story_mode_of(concept)
    declared = data.get("story_mode")
    if declared not in (None, "") and story_mode_of({"story_mode": declared}) != mode:
        c.issue(f"story_mode: this film is {mode}; do not switch modes")
    falls_back = mode == "dialogue" and len(cast) < 2 and not dialogue_locked(concept)
    mode_issues(mode, beats, cast, c, speech=not falls_back)
    mode = enforce_story_mode(mode, beats, cast, locked=dialogue_locked(concept))
    script_issues([b["narration"] for b in beats], c, beats, motif_hint, fmt, mode)

    motif = _id(_dict(data.get("motif")).get("prop") or data.get("motif"), "")
    if motif not in prop_ids:
        c.issue("motif.prop: must name one of the props")
        motif = prop_ids[0] if prop_ids else None
    elif sum(motif in b["props"] for b in beats) < 2:
        c.issue(f"motif.prop: '{motif}' should appear in at least two beats")

    story = {
        "title": _s(data.get("title"), 90, concept["title"]),
        "format": fmt,
        "look": concept["look"],
        "story_mode": mode,
        "logline": concept["logline"],
        "arc": {k: concept.get(k, "") for k in ("hook", "stakes", "turn", "payoff")},
        "palette": palette,
        "music": c.enum(data.get("music"), VOCAB["music_moods"], MUSIC_FOR.get(fmt) or VOCAB["formats"][fmt].get("music", "bright"), "music"),
        "music_shift": c.enum(data.get("music_shift"), VOCAB["music_moods"], "", "music_shift", required=False) or None,
        "stick_style": c.enum(data.get("stick_style"), VOCAB["stick_styles"], "", "stick_style", required=False) or None,
        "motif": {"prop": motif, "meaning": _s(_dict(data.get("motif")).get("meaning"), 160, concept["motif"])},
        "narrator_voice": _s(data.get("narrator_voice"), 60),
        "cast": cast,
        "sets": sets,
        "props": props,
        "beats": beats,
    }
    from . import composition
    if mode == "montage":
        story["narrator_voice"] = ""
        for m in cast:
            m["voice"] = ""
        if story["music"] == "none":
            story["music"] = VOCAB["formats"][fmt].get("music", "energetic")
    if composition.wanted(data, concept, mode):
        composition.validate(data, story, concept, c)
    for b in beats:
        b.pop("_raw", None)
    return story, c.issues


def apply_edit(story: dict, data: Any, duration: int) -> tuple[dict, list[str]]:
    """Apply the script editor's rewritten narration, one line per beat."""
    c = Checker()
    data = _dict(data)
    lines = _list(data.get("narration"))
    if len(lines) != len(story["beats"]):
        c.issue(f"narration: expected {len(story['beats'])} lines, got {len(lines)}")
        return story, c.issues
    names = _names(story["cast"])
    if story_mode_of(story) == "dialogue":
        for i, line in enumerate(lines):
            raw_dialogue_issues(i, line, c, list(names))
    new = [clean_narration(x, names) for x in lines]
    if any(not x for x in new):
        c.issue("narration: every line must have text")
        return story, c.issues
    words = sum(count_words(x) for x in new)
    wlo, whi = word_budget(duration, story["format"], story_mode_of(story))
    if not wlo * 0.85 <= words <= whi * 1.1:
        c.issue(f"narration: {words} words; the budget is {wlo} to {whi}")
    out = dict(story)
    out["beats"] = [{**b, "narration": n} for b, n in zip(story["beats"], new)]
    motif = ""
    if isinstance(story.get("motif"), dict):
        motif = str(story["motif"].get("prop") or "")
    mode = story_mode_of(story)
    if story.get("composition"):
        from .composition import refresh_keywords
        refresh_keywords(out)
    mode_issues(mode, out["beats"], out.get("cast") or [], c)
    # The editor rewrites lines only, so missing beat roles stay a director check.
    script_issues(new, c, motif=motif, mode=mode)
    scores = _dict(data.get("scores"))
    out["review"] = {k: _num(v, 0, 10, 0) for k, v in scores.items() if isinstance(k, str)}
    for key in ("hook", "clarity", "pacing", "causality", "specificity", "payoff"):
        if key in scores and out["review"].get(key, 0) < 6:
            c.issue(f"narration: {key} is still weak; rewrite that part")
    return out, c.issues


SHAPES = {"rect", "ellipse", "triangle", "line", "star", "polygon"}
MOTIONS = {"none", "spin", "swing", "bob", "pulse", "slide"}


def validate_parts(data: Any, prop: dict) -> tuple[list[dict], list[str]]:
    c = Checker()
    parts = []
    for i, raw in enumerate(_list(_dict(data).get("parts"))[:24]):
        raw = _dict(raw)
        shape = c.enum(raw.get("shape"), SHAPES, "rect", f"parts[{i}].shape")
        part = {
            "name": _s(raw.get("name"), 30, f"part{i}"),
            "shape": shape,
            "x": _num(raw.get("x"), 0, 100, 0),
            "y": _num(raw.get("y"), 0, 100, 0),
            "w": _num(raw.get("w"), 1, 100, 10),
            "h": _num(raw.get("h"), 1, 100, 10),
            "color": _hex(raw.get("color"), prop["color"]),
            "rotate": _num(raw.get("rotate"), -180, 180, 0),
            "round": _num(raw.get("round"), 0, 0.5, 0.15),
            "thickness": _num(raw.get("thickness"), 1, 20, 5),
            "motion": c.enum(raw.get("motion") or "none", MOTIONS, "none", f"parts[{i}].motion"),
        }
        if shape == "polygon":
            pts = [_num(v, 0, 100, 50) for v in _list(raw.get("points"))[:40]]
            pts = pts[: len(pts) // 2 * 2]
            if len(pts) < 6:
                c.issue(f"parts[{i}].points: a polygon needs at least three points")
                continue
            part["points"] = pts
            xs, ys = pts[0::2], pts[1::2]
            part.update(x=min(xs), y=min(ys), w=max(1, max(xs) - min(xs)), h=max(1, max(ys) - min(ys)))
        parts.append(part)
    if len(parts) < 3:
        c.issue("parts: draw the object from at least three named parts")
        return [], c.issues
    # Normalize so the drawing fills the box and rests on the floor.
    x0 = min(p["x"] for p in parts); x1 = max(p["x"] + p["w"] for p in parts)
    y0 = min(p["y"] for p in parts); y1 = max(p["y"] + p["h"] for p in parts)
    span = max(x1 - x0, y1 - y0, 1)
    if span < 40:
        c.issue("parts: the object should fill most of the 0..100 box")
    k = 96 / span
    ox = 50 - (x0 + x1) / 2 * k
    oy = 100 - y1 * k
    for p in parts:
        p["x"] = round(p["x"] * k + ox, 2); p["y"] = round(p["y"] * k + oy, 2)
        p["w"] = round(p["w"] * k, 2); p["h"] = round(p["h"] * k, 2)
        if "points" in p:
            p["points"] = [round(v * k + (oy if j % 2 else ox), 2) for j, v in enumerate(p["points"])]
    return parts, c.issues


def norm_word(w: str) -> str:
    return re.sub(r"[^\w']+", "", w.lower())


def find_word(tokens: list[str], at: Any, start: int = 0) -> int | None:
    """Resolve an event anchor to a word index within the beat."""
    if isinstance(at, (int, float)) and not isinstance(at, bool):
        return int(max(0, min(len(tokens) - 1, at)))
    target = [norm_word(x) for x in tokenize(_s(at, 60))]
    target = [x for x in target if x]
    if not target:
        return None
    normed = [norm_word(t) for t in tokens]
    for begin in (start, 0):
        for i in range(begin, len(normed)):
            if normed[i:i + len(target)] == target:
                return i
    for i, t in enumerate(normed):
        if t and (t.startswith(target[0]) or target[0].startswith(t)) and min(len(t), len(target[0])) >= 3:
            return i
    return None


def validate_choreography(data: Any, story: dict) -> tuple[list[dict], list[str]]:
    c = Checker()
    raw_beats = _list(_dict(data).get("beats"))
    if len(raw_beats) != len(story["beats"]):
        c.issue(f"beats: expected {len(story['beats'])} entries, got {len(raw_beats)}")
    props = {p["id"]: p for p in story["props"]}
    out = []
    for i, beat in enumerate(story["beats"]):
        raw = _dict(raw_beats[i]) if i < len(raw_beats) else {}
        w = f"beats[{i}]"
        tokens = tokenize(beat["narration"])
        cast, objs = set(beat["cast"]), set(beat["props"])
        everyone = cast | objs

        blocking = {}
        for b in _list(raw.get("blocking")):
            b = _dict(b)
            bid = _id(b.get("id"), "")
            if bid not in everyone:
                c.issue(f"{w}.blocking: '{bid}' is not in this beat")
                continue
            on = _id(b.get("on"), "") or None
            if on and (on not in objs or props[on]["kind"] not in VOCAB["surfaces"]):
                c.issue(f"{w}.blocking.{bid}.on: '{on}' is not a surface in this beat")
                on = None
            blocking[bid] = {
                "mark": c.enum(b.get("mark"), VOCAB["marks"], "center", f"{w}.blocking.{bid}.mark"),
                "depth": c.enum(b.get("depth") or "middle", VOCAB["depths"], "middle", f"{w}.blocking.{bid}.depth"),
                "on": on,
                "hidden": bool(b.get("hidden")),
            }

        shots = []
        rule = VOCAB["rules"]["roles"].get(beat["role"]) or VOCAB["rules"]["roles"]["rising"]
        for j, s in enumerate(_list(raw.get("shots"))[:3]):
            s = _dict(s)
            focus = _id(s.get("focus"), "")
            if focus not in everyone and focus != "all":
                c.issue(f"{w}.shots[{j}].focus: '{focus}' is not in this beat")
                focus = beat["speaker"] or (beat["cast"] or beat["props"])[0]
            at = 0 if j == 0 else find_word(tokens, s.get("at"))
            if at is None:
                c.issue(f"{w}.shots[{j}].at: '{_s(s.get('at'), 40)}' is not in the narration")
                continue
            shots.append({
                "at": at,
                "size": c.enum(s.get("size"), VOCAB["shot_sizes"], rule["size"], f"{w}.shots[{j}].size"),
                "focus": focus,
                "move": c.enum(s.get("move"), VOCAB["camera_moves"], rule["moves"][0], f"{w}.shots[{j}].move"),
                "angle": c.enum(s.get("angle"), VOCAB["camera_angles"], "", f"{w}.shots[{j}].angle", required=False) or None,
                "transition": c.enum(s.get("transition") or "cut", VOCAB["transitions"], "cut", f"{w}.shots[{j}].transition"),
            })
        if not shots:
            c.issue(f"{w}.shots: at least one shot is required")
            shots.append({"at": 0, "size": rule["size"], "focus": beat["speaker"] or (beat["cast"] or beat["props"])[0],
                          "move": rule["moves"][i % len(rule["moves"])], "angle": rule["angle"], "transition": "cut"})

        events, cursor = [], 0
        for j, e in enumerate(_list(raw.get("events"))[:10]):
            e = _dict(e)
            ew = f"{w}.events[{j}]"
            at = find_word(tokens, e.get("at"), cursor)
            if at is None:
                c.issue(f"{ew}.at: '{_s(e.get('at'), 40)}' is not in the narration")
                at = cursor
            cursor = max(cursor, at)
            actor = _id(e.get("actor"), "")
            do = _s(e.get("do"), 30).lower()
            target = _id(e.get("target"), "") or None
            value = _s(e.get("value"), 40)
            to = _s(e.get("to"), 20).lower() or None
            if target and target not in everyone:
                c.issue(f"{ew}.target: '{target}' is not in this beat")
                target = None
            if to and to not in VOCAB["marks"]:
                c.issue(f"{ew}.to: '{to}' is not a mark")
                to = None
            ev = {"at": at, "actor": actor, "do": do, "target": target, "value": value.lower(), "to": to}
            if do == "effect":
                ev["value"] = c.enum(value, VOCAB["effects"], "", f"{ew}.value")
                ev["target"] = target or (actor if actor in everyone else None)
                if not ev["value"] or not ev["target"]:
                    continue
                if ev["value"] in ("flow", "connect") and (actor not in everyone or actor == ev["target"]):
                    c.issue(f"{ew}: {ev['value']} needs a different actor and target")
                    ev["value"] = "highlight"
            elif do == "label":
                text = _s(e.get("value"), 28)
                if not text:
                    continue
                ev["value"] = text
                ev["target"] = target or (actor if actor in everyone else None)
            elif actor in cast:
                if do not in VOCAB["actions"]:
                    c.issue(f"{ew}.do: '{do}' is not a character action")
                    continue
                if do == "pose":
                    ev["value"] = c.enum(value, VOCAB["poses"], "idle", f"{ew}.value")
                elif do == "feel":
                    ev["value"] = c.enum(value, VOCAB["emotions"], "neutral", f"{ew}.value")
                elif do in ("move", "run") and not to and not target:
                    c.issue(f"{ew}: {do} needs `to` or `target`")
                    continue
                elif do in ("pick_up", "use", "sit_on") and target not in objs:
                    c.issue(f"{ew}: {do} needs a prop target")
                    continue
                elif do == "pick_up" and props[target]["size"] not in ("handheld", "small"):
                    c.issue(f"{ew}: '{target}' is too big to pick up")
                    ev["do"] = "use"
                elif do == "sit_on" and props[target]["kind"] not in VOCAB["seats"]:
                    c.issue(f"{ew}: '{target}' is not a seat")
                    ev.update(do="pose", value="sit")
                elif do == "give" and (target not in cast or target == actor):
                    c.issue(f"{ew}: give needs another character as target")
                    continue
                elif do == "face" and not target:
                    continue
            elif actor in objs:
                if do not in VOCAB["prop_actions"]:
                    c.issue(f"{ew}.do: '{do}' is not a prop action")
                    continue
                if do == "move" and not to and not target:
                    c.issue(f"{ew}: move needs `to` or `target`")
                    continue
            else:
                c.issue(f"{ew}.actor: '{actor}' is not in this beat")
                continue
            events.append(ev)
        if not events:
            c.issue(f"{w}.events: add at least one visible action")
        elif not any(e["do"] not in ("feel", "face", "label") for e in events):
            c.issue(f"{w}.events: a feeling is not a visible change; move, act on, or change the subject")
        events.sort(key=lambda x: x["at"])

        staging = _staging(raw.get("staging"), beat, story, tokens, c, w)
        expect = []
        for x in _list(raw.get("expect"))[:4]:
            x = _dict(x)
            xid, state = _id(x.get("id"), ""), _s(x.get("state"), 40).lower()
            if xid in everyone and state:
                expect.append({"id": xid, "state": state})
        entry = {"blocking": blocking, "shots": shots, "events": events, "expect": expect}
        if staging:
            entry["staging"] = staging
        out.append(entry)
    return out, c.issues


def _staging(raw: Any, beat: dict, story: dict, tokens: list[str], c: Checker, where: str) -> dict:
    """The choreographer's timing for this beat's composition blocks."""
    comp = story.get("composition")
    raw = _dict(raw)
    if not comp or not raw:
        return {}
    from .composition import focus_of
    out: dict[str, Any] = {}
    ids = beat["cast"] + beat["props"]
    focus = focus_of(raw.get("focus"), ids, [m["id"] for m in story["cast"]], c, f"{where}.staging")
    if focus:
        out["focus"] = focus
    for key in ("focus_at", "cutaway_at", "reveal_at", "count_at"):
        if raw.get(key) in (None, ""):
            continue
        at = find_word(tokens, raw[key])
        if at is None:
            c.issue(f"{where}.staging.{key}: '{_s(raw[key], 40)}' is not in the narration")
            continue
        out[key] = at
    return out
