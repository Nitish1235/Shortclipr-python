"""Music and sound effects for 2D films, using the same soundtrack engine as 2.5D."""
from __future__ import annotations

import asyncio
import hashlib
import os
import re
from pathlib import Path
from typing import Any

from ..parallax_studio.audio import MOODS, render_soundtrack

MUSIC_MOODS = set(MOODS) | {"none"}

MUSIC_FOR_MODE = {
    "story": "warm",
    "human_behavior": "warm",
    "explainer": "bright",
    "history": "cinematic",
    "data": "corporate",
    "motivation": "uplifting",
    "promo": "bright",
}

# Longer phrases first so "paper boat" does not become a generic pop.
ACTION_SOUNDS: tuple[tuple[str, str], ...] = (
    ("splash", r"splash|wave|ocean|sea|rain|water|boat"),
    ("crash", r"crash|break|shatter|explode|smash|collapse"),
    ("thud", r"land|drop|fall|hit|slam|step|foot"),
    ("whoosh", r"whoosh|whip|fly|throw|rush|glide|travel|zoom|pass"),
    ("paper", r"paper|letter|page|book|note"),
    ("glass", r"glass|bottle|flask|cup"),
    ("metal", r"metal|key|coin|gear|lock"),
    ("wood", r"wood|door|box|crate"),
    ("engine", r"engine|car|train|rocket|motor"),
    ("beep", r"phone|signal|wifi|computer|screen|beep"),
    ("boing", r"bounce|jump|spring"),
    ("chime", r"sparkle|glow|shine|magic|success|light"),
    ("click", r"click|switch|button|tap|activate"),
    ("rise", r"grow|rise|fill|lift|open"),
    ("fall", r"shrink|close|fade|sink"),
    ("pop", r"appear|pop|reveal|show"),
)

PLACE_KINDS: tuple[tuple[str, str], ...] = (
    ("underwater", r"underwater|ocean floor"),
    ("beach", r"beach|shore|coast|sea|ocean"),
    ("forest", r"forest|jungle|woods|tree"),
    ("meadow", r"meadow|field|garden|park"),
    ("city", r"city|street|traffic"),
    ("factory", r"factory|workshop|machine"),
    ("lab", r"lab|laboratory"),
    ("office", r"office|desk"),
    ("space", r"space|orbit|planet|cosmos|star"),
    ("cave", r"cave"),
    ("mountains", r"mountain|cliff"),
    ("snow", r"snow|ice|winter"),
    ("desert", r"desert|sand"),
    ("cafe", r"cafe|kitchen|room|bedroom|house|home"),
)

WEATHER: tuple[tuple[str, str], ...] = (
    ("rain", r"rain|storm"),
    ("wind", r"wind|gale"),
    ("snow", r"snow"),
    ("embers", r"fire|ember|flame"),
)


def normalize_mood(value: Any, content_mode: str = "explainer") -> str:
    mood = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    if mood in MUSIC_MOODS:
        return mood
    return MUSIC_FOR_MODE.get(str(content_mode or "").strip().lower(), "bright")


def normalize_shift(value: Any, music: str) -> str | None:
    shift = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    if shift in MOODS and shift != music:
        return shift
    return None


def seed_for(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)


def _text(*parts: Any) -> str:
    return " ".join(str(part or "") for part in parts).lower()


def _syllables(word: str) -> int:
    return len(re.findall(r"[aeiouy]+", word))


def _inflections(stem: str) -> set[str]:
    """Regular forms of one action word, including a dropped e and a doubled consonant."""
    forms = {stem, stem + "s"}
    if stem.endswith(("s", "x", "z", "ch", "sh")):
        forms.add(stem + "es")
    if stem.endswith("e"):
        forms.update({stem + "d", stem[:-1] + "ing"})
    else:
        forms.update({stem + "ed", stem + "ing", stem + "d"})
        if (
            len(stem) >= 3
            and _syllables(stem) == 1
            and stem[-1] not in "aeiouwxy"
            and stem[-2] in "aeiou"
            and stem[-3] not in "aeiou"
        ):
            forms.update({stem + stem[-1] + "ed", stem + stem[-1] + "ing"})
    if stem.endswith("y") and len(stem) > 1 and stem[-2] not in "aeiou":
        forms.update({stem[:-1] + "ies", stem[:-1] + "ied"})
    return forms


def _action_pattern(pattern: str) -> re.Pattern[str]:
    words = sorted({form for stem in pattern.split("|") for form in _inflections(stem)}, key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(re.escape(word) for word in words) + r")\b")


_ACTION_PATTERNS = tuple((name, _action_pattern(pattern)) for name, pattern in ACTION_SOUNDS)


def sound_for_action(text: str, peak: bool = False) -> str:
    blob = text.lower()
    for name, matcher in _ACTION_PATTERNS:
        # Whole inflected words, so "sea" does not match "searching".
        if matcher.search(blob):
            return name
    return "crash" if peak else "pop"


def _place(text: str) -> tuple[str, str]:
    kind = "office"
    for name, pattern in PLACE_KINDS:
        if re.search(rf"\b(?:{pattern})\b", text):
            kind = name
            break
    weather = "clear"
    for name, pattern in WEATHER:
        if re.search(rf"\b(?:{pattern})\b", text):
            weather = name
            break
    return kind, weather


def _cue(cues: list[dict[str, Any]], t: float, name: str, gain: float, duration: float) -> None:
    if not name or t < 0 or t >= duration - 0.1:
        return
    if any(cue["sfx"] == name and abs(cue["t"] - t) < 0.12 for cue in cues[-4:]):
        return
    cues.append({"t": round(t, 3), "sfx": name, "gain": gain})


def soundtrack_for_plan(plan: dict[str, Any], duration: float, seed_text: str) -> dict[str, Any]:
    """Build the film dict the shared soundtrack renderer expects."""
    scenes = [scene for scene in plan.get("scenes") or [] if isinstance(scene, dict)]
    environments = {
        str(env.get("id")): env
        for env in (plan.get("visual_bible") or {}).get("environments") or []
        if isinstance(env, dict) and env.get("id")
    }
    music = normalize_mood(plan.get("music"), str(plan.get("content_mode") or "explainer"))
    shift = normalize_shift(plan.get("music_shift"), music)
    sets: list[dict[str, Any]] = []
    shots: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    cues: list[dict[str, Any]] = []
    seen_sets: set[str] = set()

    for index, scene in enumerate(scenes):
        start = float(scene.get("start_frame") or 0) / 30
        end = float(scene.get("end_frame") or 0) / 30
        if end <= start:
            end = start + 1
        env_id = str(scene.get("environment") or f"place_{index}")
        env = environments.get(env_id) or {}
        place_text = _text(env_id, env.get("name"), env.get("design"), env.get("background"), env.get("atmosphere"), scene.get("visual_description"))
        kind, weather = _place(place_text)
        if env_id not in seen_sets:
            sets.append({"id": env_id, "kind": kind, "time": "night" if "night" in place_text else "day", "weather": weather})
            seen_sets.add(env_id)
        shots.append({"set": env_id, "start": start, "end": end, "beat": index})
        role = str(scene.get("story_role") or "").strip() or ("hook" if index == 0 else "setup")
        sections.append({"t": round(start, 3), "role": role})

        shot_dur = end - start
        trigger = scene.get("trigger_t")
        if not isinstance(trigger, (int, float)) or isinstance(trigger, bool):
            trigger = shot_dur * 0.34
        action = _text(scene.get("visual_change"), scene.get("action"), " ".join(scene.get("motion_fx") or []), scene.get("visual_proof"))
        peak = bool(scene.get("is_peak_accent"))
        _cue(cues, start + float(trigger), sound_for_action(action, peak), 0.9 if peak else 0.7, duration)
        # The last shot has no outgoing transition in the picture.
        if index < len(scenes) - 1:
            transition = str(scene.get("transition_out") or "")
            if transition in {"whip_pan", "zoom_through"}:
                _cue(cues, max(start, end - 0.18), "whoosh", 0.8, duration)
            elif transition == "match_glide":
                _cue(cues, max(start, end - 0.16), "whoosh", 0.45, duration)

    if shift and sections and not any(section["role"] in {"turn", "payoff"} for section in sections):
        # Short arcs can skip both labels. Shift on the last beat before the ending.
        target = sections[-2] if len(sections) > 1 else sections[-1]
        target["role"] = "turn"

    return {
        "duration": float(duration),
        "seed": seed_for(seed_text),
        "sets": sets,
        "shots": shots,
        "sound": {
            "enabled": music != "none" or bool(cues),
            "music": music,
            "shift": shift,
            "cues": cues,
            "sections": sections or [{"t": 0, "role": "setup"}],
            "tempo": 1.0,
        },
    }


def soundtrack_from_program(program: dict[str, Any], duration: float, seed_text: str) -> dict[str, Any] | None:
    stored = program.get("soundtrack")
    if isinstance(stored, dict) and isinstance(stored.get("sound"), dict):
        stored = dict(stored)
        stored["duration"] = float(duration)
        return stored
    bundle = program.get("repair_bundle") if isinstance(program.get("repair_bundle"), dict) else {}
    scenes = bundle.get("scenes") if isinstance(bundle.get("scenes"), list) else None
    if not scenes:
        return None
    bible = bundle.get("visual_bible") if isinstance(bundle.get("visual_bible"), dict) else {}
    return soundtrack_for_plan(
        {
            "scenes": scenes,
            "visual_bible": bible,
            "music": program.get("music") or bible.get("music"),
            "music_shift": program.get("music_shift"),
            "content_mode": bible.get("content_mode") or program.get("content_mode"),
        },
        duration,
        seed_text,
    )


async def mix_under_narration(film: dict[str, Any], narration: Path, out: Path) -> Path:
    """Lay the soundtrack under the narration, ducked while the voice speaks."""
    sound = film.get("sound") or {}
    duration = float(film["duration"])
    ffmpeg = os.getenv("FFMPEG_PATH", "ffmpeg")
    bed = await asyncio.to_thread(render_soundtrack, film, out.with_suffix(".bed.wav"))
    voice = f"[0:a]aresample=44100,aformat=channel_layouts=stereo,apad,atrim=0:{duration}[v]"
    cmd = [ffmpeg, "-y", "-v", "error", "-i", str(narration)]
    if bed and sound.get("enabled", True):
        cmd += ["-i", str(bed)]
        graph = (
            voice + ";[v]asplit=2[vo][sc];[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.55[b];"
            "[b][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[duck];"
            "[vo][duck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=11,aresample=44100[a]"
        )
    else:
        graph = voice + ";[v]loudnorm=I=-15:TP=-1.5:LRA=11,aresample=44100[a]"
    cmd += ["-filter_complex", graph, "-map", "[a]", "-t", str(duration), "-c:a", "pcm_s16le", str(out)]
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE, start_new_session=True,
    )
    try:
        _, err = await asyncio.wait_for(proc.communicate(), timeout=180)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        proc.kill()
        raise
    if proc.returncode != 0 or not out.is_file():
        raise RuntimeError("2D soundtrack mix failed: " + err.decode(errors="replace")[-800:])
    return out
