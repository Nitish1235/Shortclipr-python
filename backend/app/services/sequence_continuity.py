"""Carry visual state from one shot into the next so a film reads as one sequence."""
from __future__ import annotations

import re
from typing import Any

from .character_rig import normalize_acting

SEQUENCE_LINKS = ("open", "continue", "new_angle", "new_place", "time_jump", "insert")
CONTINUOUS_LINKS = {"continue", "new_angle"}

_LINK_ALIASES = {
    "continuation": "continue", "continuous": "continue", "same": "continue", "follow": "continue",
    "angle": "new_angle", "reframe": "new_angle", "close_up": "new_angle", "reaction": "new_angle",
    "location": "new_place", "new_location": "new_place", "travel": "new_place",
    "later": "time_jump", "time_skip": "time_jump", "flashback": "time_jump",
    "cutaway": "insert", "aside": "insert", "example": "insert",
}

_PROP_SIZES = {"handheld": 0.55, "small": 0.7, "medium": 1.0, "large": 1.2}


def _text(value: Any, limit: int = 280) -> str:
    if value is None or isinstance(value, (dict, list)):
        return ""
    return str(value).strip()[:limit]


def _unit(value: Any, default: float) -> float:
    if isinstance(value, bool):
        return default
    try:
        n = float(value)
    except (TypeError, ValueError):
        return default
    if n != n:
        return default
    return round(max(0.0, min(1.0, n)), 3)


def prop_size_factor(prop: dict[str, Any]) -> float:
    size = _text(prop.get("size") or prop.get("relative_scale")).lower()
    for name, factor in _PROP_SIZES.items():
        if name in size:
            return factor
    return 1.0


def normalize_prop_states(raw: Any, prop_ids: list[str]) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for pid in prop_ids:
        item = raw.get(pid)
        if isinstance(item, (int, float)) and not isinstance(item, bool):
            item = {"start": item, "end": item}
        if not isinstance(item, dict):
            continue
        start = _unit(item.get("start"), 0.0)
        entry: dict[str, Any] = {"start": start, "end": _unit(item.get("end"), start)}
        note = _text(item.get("note"), 140)
        if note:
            entry["note"] = note
        out[pid] = entry
    return out


_ACCENT_TAGS = ("popup:", "chat:", "notify:", "color:")
_ACCENT_SUPPORT = {
    "chat": re.compile(r"\b(chat|chats|chatting|text|texts|texted|texting|sms|dm|dms|imessage|whatsapp)\b", re.I),
    "popup": re.compile(r"\b(message|messages|messaged|messaging|popup|pop-up|inbox)\b", re.I),
    "notify": re.compile(r"\b(alert|alerts|notify|notifies|notification|notifications|ping|alarm|reminder)\b", re.I),
    "color": re.compile(
        r"\b(color|colour|colors|colours|highlight|highlighted|hue|shade|tint|"
        r"red|blue|green|yellow|orange|purple|pink|gold|golden)\b",
        re.I,
    ),
}


def is_frame_accent(text: str) -> bool:
    lower = str(text or "").strip().lower()
    return any(lower.startswith(tag) for tag in _ACCENT_TAGS)


def accent_supported_by_narration(tagged: str, narration: str) -> bool:
    """Keep a tagged accent only when the spoken line is actually about that accent."""
    tag = str(tagged or "").strip().split(":", 1)[0].lower()
    pattern = _ACCENT_SUPPORT.get(tag)
    if pattern is None:
        return False
    return bool(pattern.search(str(narration or "")))


def drop_unsupported_accents(objects: list[str], narration: str) -> list[str]:
    kept: list[str] = []
    for item in objects:
        if is_frame_accent(item) and not accent_supported_by_narration(item, narration):
            continue
        kept.append(item)
    return kept


def normalize_scene_objects(raw: Any) -> list[str]:
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    accents = 0
    for item in raw:
        if isinstance(item, dict):
            item = " — ".join(v for v in (_text(item.get("name")), _text(item.get("design"))) if v)
        text = _text(item, 160)
        if not text or text in out:
            continue
        if is_frame_accent(text):
            if accents >= 2:
                continue
            accents += 1
        out.append(text)
    return out[:4]


def _entities(scene: dict[str, Any]) -> set[str]:
    return {str(x) for x in (scene.get("characters") or []) + (scene.get("props") or [])}


def _link_for(prev: dict[str, Any], scene: dict[str, Any]) -> str:
    raw = re.sub(r"[\s-]+", "_", _text(scene.get("sequence_link")).lower())
    link = raw if raw in SEQUENCE_LINKS and raw != "open" else _LINK_ALIASES.get(raw, "")
    same_place = (prev.get("environment") or "") == (scene.get("environment") or "")
    if link in CONTINUOUS_LINKS and not same_place:
        link = "new_place"
    if link == "new_place" and same_place:
        link = ""
    if link:
        return link
    if not same_place:
        return "new_place"
    if not (_entities(prev) & _entities(scene)) and (_entities(prev) or _entities(scene)):
        return "insert"
    return "continue" if prev.get("shot_scale") == scene.get("shot_scale") else "new_angle"


def _end_state(scene: dict[str, Any]) -> str:
    timeline = scene.get("beats_timeline") if isinstance(scene.get("beats_timeline"), dict) else {}
    return (
        _text(scene.get("end_state"))
        or _text(timeline.get("settle"))
        or _text(scene.get("visual_change"))
        or _text(scene.get("visual_proof"))
        or _text(scene.get("visual_description"))
    )


def _start_state(scene: dict[str, Any]) -> str:
    timeline = scene.get("beats_timeline") if isinstance(scene.get("beats_timeline"), dict) else {}
    return (
        _text(scene.get("start_state"))
        or _text(scene.get("opening_mystery"))
        or _text(timeline.get("setup"))
        or _text(scene.get("visual_proof"))
        or _text(scene.get("visual_description"))
    )


def link_scene_sequence(scenes: list[dict[str, Any]], visual_bible: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalize and chain each shot's opening state to the previous shot's closing state."""
    prop_ids = {str(p.get("id")) for p in visual_bible.get("props") or [] if isinstance(p, dict)}
    env_ids = [str(e.get("id")) for e in visual_bible.get("environments") or [] if isinstance(e, dict) and e.get("id")]
    last_prop_state: dict[str, float] = {}
    prev: dict[str, Any] | None = None

    for scene in scenes:
        env = scene.get("environment")
        if env_ids and (not isinstance(env, str) or env not in env_ids):
            scene["environment"] = prev.get("environment") if prev and prev.get("environment") in env_ids else env_ids[0]

        chars = [c for c in scene.get("characters") or [] if isinstance(c, str)]
        props = [p for p in scene.get("props") or [] if isinstance(p, str) and p in prop_ids]
        acting = normalize_acting(scene.get("character_acting"), chars)
        for act in acting.values():
            held = act.get("holds")
            if held in prop_ids and held not in props:
                props.append(held)
        scene["props"] = props
        scene["prop_states"] = normalize_prop_states(scene.get("prop_states"), props)
        scene["scene_objects"] = drop_unsupported_accents(
            normalize_scene_objects(scene.get("scene_objects")),
            scene.get("narration_beat") or "",
        )
        scene["character_acting"] = acting

        link = "open" if prev is None else _link_for(prev, scene)
        scene["sequence_link"] = link
        scene["end_state"] = _end_state(scene)
        scene["start_state"] = _start_state(scene)

        for pid in props:
            if pid not in scene["prop_states"]:
                held_state = last_prop_state.get(pid, 0.0)
                scene["prop_states"][pid] = {"start": held_state, "end": held_state}

        if prev is not None:
            prev_end = prev["end_state"]
            if link in CONTINUOUS_LINKS:
                if prev_end:
                    scene["start_state"] = prev_end
                _carry_characters(prev, scene, chars)
                for pid in props:
                    before = prev["prop_states"].get(pid)
                    if before is not None:
                        state = scene["prop_states"][pid]
                        if state["start"] == state["end"]:
                            state["end"] = before["end"]
                        state["start"] = before["end"]
                _carry_anchors(prev, scene, same_framing=link == "continue")
                shared_chars = set(prev.get("characters") or []) & set(chars)
                if shared_chars and str(prev.get("transition_out") or "").lower() in {"whip_pan", "whip", "zoom_through", "zoom", "iris"}:
                    prev["transition_out"] = "cut" if link == "new_angle" else "match_glide"
            elif link == "new_place":
                # Travel keeps the character's mood and what they carry.
                for cid in chars:
                    before = prev["character_acting"].get(cid)
                    now = acting.get(cid)
                    if before and now and before.get("holds") and not now.get("holds") and before["holds"] in props:
                        now["holds"] = before["holds"]
            if not _text(scene.get("continuity_note")):
                scene["continuity_note"] = f"{link}: follows shot {int(prev.get('index', 0)) + 1}, which ended with {prev_end}"[:320]

        for pid, state in scene["prop_states"].items():
            last_prop_state[pid] = state["end"]
        prev = scene
    return scenes


# One-shot actions settle into a resting pose before the next shot begins.
_SETTLED_POSES = {"pick_up": "hold_prop", "put_down": "idle", "jump": "idle", "throw": "idle"}


def _carry_characters(prev: dict[str, Any], scene: dict[str, Any], chars: list[str]) -> None:
    before_acting = prev["character_acting"]
    acting = scene["character_acting"]
    prev_chars = [c for c in prev.get("characters") or [] if c in chars]
    # Keep the established left-to-right order of returning characters.
    scene["characters"] = prev_chars + [c for c in chars if c not in prev_chars]
    for cid in prev_chars:
        before = before_acting.get(cid)
        if not before:
            continue
        now = acting.get(cid)
        if now is None:
            now = acting[cid] = {"start": dict(before["end"]), "end": dict(before["end"])}
        now["start"] = dict(before["end"])
        ended = before["end"]["pose"]
        now["start"]["pose"] = _SETTLED_POSES.get(ended, ended)
        if "facing" not in now and before.get("facing"):
            now["facing"] = before["facing"]
        if "holds" not in now and before.get("holds") in scene["props"] and ended not in {"put_down", "throw"}:
            now["holds"] = before["holds"]


def _carry_anchors(prev: dict[str, Any], scene: dict[str, Any], *, same_framing: bool) -> None:
    exits = prev.get("exit_anchors") if isinstance(prev.get("exit_anchors"), dict) else {}
    entries = scene.get("entry_anchors") if isinstance(scene.get("entry_anchors"), dict) else {}
    entities = _entities(scene)
    for eid, anchor in exits.items():
        if eid not in entities or not isinstance(anchor, dict):
            continue
        if same_framing or eid not in entries:
            entries[eid] = dict(anchor)
    scene["entry_anchors"] = entries
    if isinstance(scene.get("exit_anchors"), dict):
        for eid, anchor in entries.items():
            if eid in entities and eid not in scene["exit_anchors"]:
                scene["exit_anchors"][eid] = dict(anchor)


def sequence_prompt(scenes: list[dict[str, Any]], position: int) -> str:
    """Describe the neighboring shots so an independently compiled shot joins them cleanly."""
    scene = scenes[position]
    prev = scenes[position - 1] if position > 0 else None
    nxt = scenes[position + 1] if position + 1 < len(scenes) else None
    link = scene.get("sequence_link") or "open"
    lines = [f"SEQUENCE CONTINUITY (shot {position + 1} of {len(scenes)}, link = {link}):"]
    if prev is not None:
        lines.append(f"- Previous shot line: \"{_text(prev.get('narration_beat'), 220)}\"")
        lines.append(f"- Previous shot ended with: {_text(prev.get('end_state'))}")
        returning = sorted(_entities(prev) & _entities(scene))
        if returning:
            lines.append(f"- Already on screen from the previous shot: {', '.join(returning)}. Draw them fully visible at `t = 0`; never pop, slam, or fade them in.")
        if link in CONTINUOUS_LINKS:
            lines.append("- This shot continues the same moment. Open on that exact situation and move forward from it.")
        elif link == "new_place":
            lines.append("- This is a new place. Establish it immediately and keep returning subjects in their carried state.")
        elif link == "time_jump":
            lines.append("- Time has passed. Show the changed situation clearly.")
        else:
            lines.append("- This is a brief insert that supports the previous moment.")
    else:
        lines.append("- This is the opening shot. Show the main subject and situation in the very first frame.")
    lines.append(f"- START STATE (t = 0): {_text(scene.get('start_state'))}")
    lines.append(f"- END STATE (hold until the cut): {_text(scene.get('end_state'))}")
    if nxt is not None:
        lines.append(f"- Next shot line: \"{_text(nxt.get('narration_beat'), 220)}\"")
        lines.append(f"- Next shot will show: {_text(nxt.get('visual_proof') or nxt.get('visual_description'), 220)}. Finish this shot so that follows naturally.")
    objects = scene.get("scene_objects") or []
    if objects:
        lines.append("- Only these one-off objects may be added: " + "; ".join(objects))
    lines.append("- Animate only the change described in `visual_change`. Do not invent extra objects, effects, or actions.")
    return "\n".join(lines)
