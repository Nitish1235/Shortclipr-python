"""Assemble a Drawn-by-Code film from director plans and custom Canvas code."""
from __future__ import annotations

import json
import re
from typing import Any

from app.services.animation_contracts import MAX_FILM_SOURCE, MAX_SHARED_SOURCE, MAX_SHOT_SOURCE, validate_generated_fragment

from . import ENGINE
from .rig import character_fn_name, enforce_rig_usage, rig_wrapper_js

_FENCE = re.compile(r"^```(?:javascript|js|json)?\s*|\s*```$", re.I)


def strip_code(source: str) -> str:
    text = str(source or "").strip()
    text = _FENCE.sub("", text).strip()
    text = re.sub(r"^```(?:javascript|js)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def wrappers_for_plan(plan: dict[str, Any]) -> str:
    parts = []
    for character in plan.get("characters") or []:
        built = rig_wrapper_js(character)
        if built:
            parts.append(built)
    return "\n\n".join(parts)


def _speech_track(plan: dict[str, Any]) -> list[list[Any]]:
    track: list[list[Any]] = []
    for scene in plan.get("scenes") or []:
        start = int(scene.get("start_frame") or 0) / 30
        words = str(scene.get("narration") or "").split()
        if not words:
            continue
        dur = max(0.2, (int(scene.get("end_frame") or 0) - int(scene.get("start_frame") or 0)) / 30)
        weights = [max(2, len(word)) for word in words]
        total = sum(weights)
        cursor = start
        for word, weight in zip(words, weights):
            span = dur * 0.92 * weight / total
            track.append([round(cursor, 2), round(cursor + span * 0.9, 2), word[:24]])
            cursor += span
    return track


def assemble_film(plan: dict[str, Any], shared_js: str, scene_bodies: list[str]) -> str:
    duration = int(plan["duration_seconds"])
    logical = plan["logical"]
    wrappers = wrappers_for_plan(plan)
    scenes = plan["scenes"]
    if len(scene_bodies) != len(scenes):
        raise ValueError("Each scene needs a draw body")
    functions = []
    dispatch = []
    ranges = []
    for scene, body in zip(scenes, scene_bodies, strict=True):
        index = int(scene["index"])
        start = int(scene["start_frame"]) / 30
        end = int(scene["end_frame"]) / 30
        functions.append(
            f"function drawScene_{index}(g, t, env, localT, duration) {{\n{body}\n}}"
        )
        dispatch.append(
            f"if (t < {end:.4f} || {index} === {len(scenes) - 1}) {{ "
            f"drawScene_{index}(g, t, env, Math.max(0, t - {start:.4f}), {max(0.2, end - start):.4f}); return; }}"
        )
        ranges.append(f"[{start:.4f},{end:.4f},{json.dumps(scene.get('name') or f'Scene {index}')}]")
    speech = json.dumps(_speech_track(plan), ensure_ascii=True)
    source = (
        "// ShortClipr autonomous animation director film. Generated code is untrusted input.\n"
        f"{wrappers}\n\n{shared_js}\n\n" + "\n\n".join(functions) + "\n\n"
        "Motion.scene({\n"
        "  uses: ['styles/comic-rig.js', 'styles/studio-kit.js', 'styles/motion-fx.js', 'styles/draw-grammar.js'],\n"
        "  fps: 30,\n"
        f"  duration: {duration},\n"
        f"  logical: {json.dumps(logical)},\n"
        f"  shots: [{','.join(ranges)}],\n"
        f"  draw(g,t,env) {{ if (typeof ComicRig !== 'undefined' && ComicRig.setSpeech) ComicRig.setSpeech({speech}, t); {' '.join(dispatch)} }}\n"
        "});\n"
    )
    validate_film_source(source, duration, logical)
    enforce_rig_usage(source, plan.get("characters") or [])
    return source


def validate_film_source(source: str, duration: int, logical: list[int]) -> None:
    if not 200 <= len(source) <= MAX_FILM_SOURCE:
        raise ValueError("Director animation source length is outside allowed bounds")
    if len(re.findall(r"\bMotion\s*\.\s*scene\s*\(", source)) != 1:
        raise ValueError("Director source must contain exactly one Motion.scene declaration")
    if not re.search(r"\bfps\s*:\s*30\b", source):
        raise ValueError("Director source must declare fps: 30")
    if not re.search(rf"\bduration\s*:\s*{duration}(?:\.0+)?\b", source):
        raise ValueError("Director source duration does not match the project")
    compact = re.sub(r"\s+", "", source)
    if f"logical:{json.dumps(logical, separators=(',', ':'))}" not in compact:
        raise ValueError("Director canvas does not match project aspect ratio")
    validate_generated_fragment(source, "Director film", MAX_FILM_SOURCE)


def validate_shared_js(source: str) -> str:
    cleaned = strip_code(source)
    if "Motion.scene" in cleaned:
        raise ValueError("Shared director code must not call Motion.scene")
    return validate_generated_fragment(cleaned, "Director shared library", MAX_SHARED_SOURCE)


def validate_scene_body(source: str, index: int) -> str:
    cleaned = strip_code(source)
    if "Motion.scene" in cleaned:
        raise ValueError(f"Scene {index} must not call Motion.scene")
    if re.search(r"\bfunction\s+drawScene_", cleaned):
        match = re.search(r"\{([\s\S]*)\}\s*$", cleaned)
        cleaned = match.group(1).strip() if match else cleaned
    return validate_generated_fragment(cleaned, f"Director scene {index}", MAX_SHOT_SOURCE)


def scene_draws_planned_cast(body: str, scene: dict[str, Any], characters: list[dict[str, Any]]) -> None:
    by_id = {c["id"]: c for c in characters}
    for cid in scene.get("characters") or []:
        character = by_id.get(cid)
        if not character:
            continue
        if character.get("draw") == "comic_rig" or character.get("kind") in {"human", "pet"}:
            fn_name = character_fn_name(cid)
            if fn_name not in body and "ComicRig.drawCharacter" not in body and "ComicRig.drawPet" not in body:
                raise ValueError(f"Scene {scene.get('index')} must draw {cid} through the ComicRig wrapper")


def scene_stages_planned_world(body: str, scene: dict[str, Any]) -> None:
    env_id = str(scene.get("environment") or "").strip()
    if env_id and f"drawEnv_{env_id}" not in body:
        raise ValueError(f"Scene {scene.get('index')} must stage environment drawEnv_{env_id}")
    for oid in scene.get("objects") or []:
        if f"drawProp_{oid}" not in body:
            raise ValueError(f"Scene {scene.get('index')} must draw planned prop drawProp_{oid}")


def compile_generated_program(plan: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    shared = validate_shared_js(str(payload.get("shared_js") or ""))
    raw_scenes = payload.get("scenes") if isinstance(payload.get("scenes"), list) else []
    by_index = {}
    for item in raw_scenes:
        if isinstance(item, dict) and isinstance(item.get("index"), int):
            by_index[item["index"]] = item.get("draw_js") or item.get("js") or ""
    bodies = []
    for scene in plan["scenes"]:
        body = validate_scene_body(str(by_index.get(scene["index"]) or ""), scene["index"])
        scene_draws_planned_cast(body, scene, plan.get("characters") or [])
        scene_stages_planned_world(body, scene)
        bodies.append(body)
    scene_js = assemble_film(plan, shared, bodies)
    return program_from_source(plan, scene_js, compiler="director-canvas")


def program_from_source(plan: dict[str, Any], scene_js: str, compiler: str) -> dict[str, Any]:
    shots = []
    for scene in plan["scenes"]:
        shots.append({
            "index": scene["index"],
            "name": scene.get("name"),
            "start_frame": scene["start_frame"],
            "end_frame": scene["end_frame"],
        })
    return {
        "engine": ENGINE,
        "scene_js": scene_js,
        "style": "director",
        "shot_count": len(plan["scenes"]),
        "shot_manifest": shots,
        "compiler": compiler,
        "repair_bundle": None,
        "production_plan_version": plan.get("planner_version"),
    }
