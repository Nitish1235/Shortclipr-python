"""Voice casting for Parallax Studio on the shared Deepgram voice engine."""
from __future__ import annotations

import random

from app.services.voices import DEEPGRAM_VOICES, VOICE_BY_ID, language_code, resolve_deepgram_voice_id

from .schema import tokenize


def is_auto(voice_id: str | None) -> bool:
    return str(voice_id or "").strip().lower() in ("", "ai_auto", "auto")


def catalog(language: str) -> list[dict]:
    code = language_code(language)
    voices = [v for v in DEEPGRAM_VOICES if v["id"] != "ai_auto" and v["lang_code"] == code]
    if not voices:
        voices = [VOICE_BY_ID[resolve_deepgram_voice_id("ai_auto", language)]]
    return [{k: v[k] for k in ("id", "name", "gender", "age_group", "accent", "description")} for v in voices]


AGE_FIT = {"child": ("Young",), "teen": ("Young", "Young Adult"), "adult": ("Young Adult", "Adult"), "elder": ("Mature", "Adult")}


def cast_voices(story: dict, voice_id: str | None, language: str, seed: int) -> dict:
    """Assign a narrator, or one distinct voice per speaking character."""
    if story.get("story_mode") == "montage":
        return {"narrator": None, "characters": {}, "mode": "none"}
    speakers = list(dict.fromkeys(b["speaker"] for b in story["beats"] if b.get("speaker")))
    dialogue = story.get("story_mode") == "dialogue"
    if not is_auto(voice_id):
        chosen = resolve_deepgram_voice_id(voice_id, language)
        return {"narrator": chosen, "characters": {s: chosen for s in speakers}, "mode": "single_narrator"}

    pool = catalog(language)
    ids = [v["id"] for v in pool]
    rng = random.Random(seed)
    members = {m["id"]: m for m in story["cast"]}
    narrator = story.get("narrator_voice")
    if narrator not in ids:
        narrator = rng.choice(ids)
    taken: set[str] = set()
    if not dialogue:
        taken.add(narrator)
        speakers = []
    chars: dict[str, str] = {}
    for s in speakers:
        m = members[s]
        want = m.get("voice")
        free = [v for v in pool if v["id"] not in taken] or pool
        if want in ids and want not in taken:
            pick = want
        else:
            fit = [v for v in free if v["age_group"] in AGE_FIT.get(m["age"], ())] or free
            if want in ids:
                same = [v for v in fit if v["gender"] == VOICE_BY_ID[want]["gender"]]
                fit = same or fit
            pick = rng.choice(fit)["id"]
        chars[s] = pick
        taken.add(pick)
    if dialogue and chars:
        narrator = next(iter(chars.values()))
    used = {chars[b["speaker"]] if b.get("speaker") else narrator for b in story["beats"]}
    return {"narrator": narrator, "characters": chars, "mode": "multi_voice" if len(used) > 1 else "single_narrator"}


def _beat_pause(role: str, nxt: str | None) -> int:
    if nxt in ("turn", "payoff"):
        return 300
    if role in ("hook", "turn", "payoff"):
        return 240
    return 160


def _beat_speed(role: str) -> float:
    return {"turn": 0.94, "payoff": 0.96, "ending": 0.96}.get(role, 1.0)


def _runs(beats: list[dict], segments: list[dict]) -> list[dict]:
    """Speak a narrator's beats in continuous runs, pausing only around the turn and payoff."""
    out: list[dict] = []
    for i, seg in enumerate(segments):
        words = max(1, len(tokenize(seg["text"])))
        last = out[-1] if out else None
        carried = i > 0 and beats[i - 1]["narration"].endswith(",")
        role = beats[i].get("role") or ""
        prev = (beats[i - 1].get("role") or "") if i else ""
        if last and (carried or (role not in ("turn", "payoff") and prev not in ("hook", "turn", "payoff"))) \
                and len(last["text"]) + len(seg["text"]) < 900:
            last["text"] += " " + seg["text"]
            last["beats"].append({"index": i, "words": words})
            last["pause_after_ms"] = seg["pause_after_ms"]
            continue
        out.append({**seg, "beats": [{"index": i, "words": words}]})
    return out


def narration_payload(story: dict, casting: dict) -> dict:
    """Voice the script, giving the turn and the payoff a pause to land on."""
    text = " ".join(b["narration"] for b in story["beats"])
    first = story["beats"][0].get("speaker") if story["beats"] else None
    single = casting["characters"].get(first, casting["narrator"]) if first else casting["narrator"]
    segments: list[dict] = []
    for i, b in enumerate(story["beats"]):
        sp = b.get("speaker")
        if casting["mode"] == "multi_voice":
            vid = casting["characters"].get(sp, casting["narrator"]) if sp else casting["narrator"]
            who = sp or "narrator"
        else:
            vid = casting["characters"].get(sp, single) if sp else single
            who = sp or "narrator"
        nxt = story["beats"][i + 1].get("role") if i + 1 < len(story["beats"]) else None
        raw_pause = b.get("pause_after_ms") if b.get("pause_after_ms") is not None else b.get("pause_after")
        pause = int(max(0, min(900, float(raw_pause)))) if isinstance(raw_pause, (int, float)) and not isinstance(raw_pause, bool) else _beat_pause(b.get("role") or "", nxt)
        segments.append({
            "speaker": who,
            "voice_id": vid,
            "text": b["narration"],
            "speed": _beat_speed(b.get("role") or ""),
            "pause_after_ms": pause,
            "beat_index": i,
        })
    if story.get("story_mode", "narrative") == "narrative":
        segments = _runs(story["beats"], segments)
    if segments:
        segments[-1]["pause_after_ms"] = 0
    payload = {"narration": text, "dialogue_segments": segments, "narration_mode": casting["mode"]}
    if casting["mode"] != "multi_voice":
        payload["voice_id"] = single
    return payload
