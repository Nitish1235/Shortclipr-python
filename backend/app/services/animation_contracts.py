"""Contracts and guardrails for ShortClipr's shot-based 2D animation pipeline."""
from __future__ import annotations

import re
from typing import Any

STYLE_IDS = {"paper-cutout", "risograph", "comic", "70s-poster", "engraving", "blueprint", "line", "pixel-art", "cinematic-editorial", "isometric-technical", "layered-paper"}
ASPECT_LOGICAL = {"9:16": [900, 1600], "1:1": [1000, 1000], "16:9": [1600, 900]}
MAX_SCENES = 12
MAX_SHARED_SOURCE = 100_000
MAX_SHOT_SOURCE = 45_000
MAX_FILM_SOURCE = 500_000

# Generated code runs in a browser page with a restrictive CSP. These lexical
# checks are defense in depth, not a substitute for process/container isolation.
_BLOCKED_PATTERNS = (
    r"\b(?:fetch|XMLHttpRequest|WebSocket|EventSource|Worker|SharedWorker)\s*\(",
    r"\b(?:eval|Function)\s*\(",
    r"(?<![.\w$])\b(?:globalThis|localStorage|sessionStorage|navigator)\b",
    r"(?<![.\w$])\b(?:process|location)\s*\.",
    r"(?<![.\w$])\brequire\s*\(",
    r"\b(?:Date|performance)\s*\.",
    r"\bMath\s*\.\s*random\s*\(",
    r"\bimport\s*(?:\(|[('\"{*])",
    r"\b(?:setTimeout|setInterval|requestAnimationFrame)\s*\(",
)


KINEMATIC_MOTION_TYPES = {"pivot", "translation", "slider", "gear", "pulley", "cable", "actuator"}


def _finite_number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite number")
    number = float(value)
    if not number == number or number in (float("inf"), float("-inf")):
        raise ValueError(f"{label} must be a finite number")
    return number


def _kinematic_point(value: Any, label: str) -> dict[str, float]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a point object")
    return {
        "x": _finite_number(value.get("x"), f"{label} x"),
        "y": _finite_number(value.get("y"), f"{label} y"),
    }


def validate_kinematics(value: Any, component_parts: set[str]) -> dict[str, Any]:
    """Validate explicit 2D motion geometry; never infer geometry from prose."""
    if not isinstance(value, dict):
        raise ValueError("Mechanism kinematics entries must be objects")
    kind = value.get("type")
    if not isinstance(kind, str) or kind not in KINEMATIC_MOTION_TYPES:
        raise ValueError("Unsupported kinematics type")
    result = dict(value)
    part = result.get("part")
    if not isinstance(part, str) or part not in component_parts:
        raise ValueError("Kinematics part must reference a declared mechanism component")

    if kind == "pivot":
        anchor = _kinematic_point(result.get("anchor"), "Pivot anchor")
        start = _finite_number(result.get("start_angle_deg", 0), "Pivot start_angle_deg")
        end = _finite_number(result.get("end_angle_deg"), "Pivot end_angle_deg")
        if not -360 <= start <= 360 or not -360 <= end <= 360:
            raise ValueError("Pivot angles must be between -360 and 360 degrees")
        result.update(anchor=anchor, start_angle_deg=start, end_angle_deg=end)

    elif kind in {"translation", "slider"}:
        start = _kinematic_point(result.get("start"), "Translation start")
        end = _kinematic_point(result.get("end"), "Translation end")
        result.update(start=start, end=end)

    elif kind == "gear":
        driver_part = result.get("driver_part")
        if not isinstance(driver_part, str) or driver_part not in component_parts or driver_part == part:
            raise ValueError("Gear driver_part must reference a different declared mechanism component")
        driver_anchor = _kinematic_point(result.get("driver_anchor"), "Gear driver_anchor")
        anchor = _kinematic_point(result.get("anchor"), "Gear anchor")
        driver_radius = _finite_number(result.get("driver_radius"), "Gear driver_radius")
        driven_radius = _finite_number(result.get("driven_radius"), "Gear driven_radius")
        if driver_radius <= 0 or driven_radius <= 0:
            raise ValueError("Gear pitch radii must be positive")
        mesh = result.get("mesh", "external")
        if not isinstance(mesh, str) or mesh not in {"external", "internal"}:
            raise ValueError("Gear mesh must be external or internal")
        center_distance = ((anchor["x"] - driver_anchor["x"]) ** 2
                           + (anchor["y"] - driver_anchor["y"]) ** 2) ** 0.5
        expected_distance = (driver_radius + driven_radius if mesh == "external"
                             else abs(driver_radius - driven_radius))
        tolerance = max(0.5, expected_distance * 0.02)
        if abs(center_distance - expected_distance) > tolerance:
            raise ValueError("Gear center distance must match the declared pitch radii and mesh")
        driver_start = _finite_number(result.get("driver_start_angle_deg", 0), "Gear driver_start_angle_deg")
        driver_end = _finite_number(result.get("driver_end_angle_deg"), "Gear driver_end_angle_deg")
        driven_start = _finite_number(result.get("driven_start_angle_deg", 0), "Gear driven_start_angle_deg")
        result.update(
            driver_anchor=driver_anchor, anchor=anchor, driver_radius=driver_radius,
            driven_radius=driven_radius, mesh=mesh, driver_start_angle_deg=driver_start,
            driver_end_angle_deg=driver_end, driven_start_angle_deg=driven_start,
        )

    elif kind == "pulley":
        pulley_part = result.get("pulley_part")
        if not isinstance(pulley_part, str) or pulley_part not in component_parts or pulley_part == part:
            raise ValueError("Pulley pulley_part must reference a different declared mechanism component")
        anchor = _kinematic_point(result.get("anchor"), "Pulley anchor")
        start_position = _kinematic_point(result.get("start_position"), "Pulley start_position")
        axis = _kinematic_point(result.get("axis"), "Pulley travel axis")
        axis_length = (axis["x"] ** 2 + axis["y"] ** 2) ** 0.5
        if axis_length <= 1e-9:
            raise ValueError("Pulley travel axis must be non-zero")
        radius = _finite_number(result.get("radius"), "Pulley radius")
        if radius <= 0:
            raise ValueError("Pulley radius must be positive")
        start = _finite_number(result.get("start_angle_deg", 0), "Pulley start_angle_deg")
        end = _finite_number(result.get("end_angle_deg"), "Pulley end_angle_deg")
        direction = result.get("direction", 1)
        if isinstance(direction, bool) or not isinstance(direction, int) or direction not in {-1, 1}:
            raise ValueError("Pulley direction must be -1 or 1")
        axis = {"x": axis["x"] / axis_length, "y": axis["y"] / axis_length}
        result.update(
            anchor=anchor, start_position=start_position, axis=axis, radius=radius,
            start_angle_deg=start, end_angle_deg=end, direction=direction,
        )

    elif kind == "cable":
        points_start = result.get("points_start")
        points_end = result.get("points_end")
        if (not isinstance(points_start, list) or not isinstance(points_end, list)
                or not 2 <= len(points_start) <= 24 or len(points_start) != len(points_end)):
            raise ValueError("Cable paths need matching arrays of 2–24 start/end points")
        result["points_start"] = [
            _kinematic_point(point, f"Cable start point {index}")
            for index, point in enumerate(points_start)
        ]
        result["points_end"] = [
            _kinematic_point(point, f"Cable end point {index}")
            for index, point in enumerate(points_end)
        ]

    else:  # hydraulic/pneumatic linear actuator
        base = _kinematic_point(result.get("base_anchor"), "Actuator base_anchor")
        rod = _kinematic_point(result.get("rod_anchor"), "Actuator rod_anchor")
        if ((rod["x"] - base["x"]) ** 2 + (rod["y"] - base["y"]) ** 2) <= 1e-18:
            raise ValueError("Actuator extension axis must be non-zero")
        minimum = _finite_number(result.get("min_length"), "Actuator min_length")
        maximum = _finite_number(result.get("max_length"), "Actuator max_length")
        if minimum <= 0 or maximum < minimum:
            raise ValueError("Actuator lengths must satisfy 0 < min_length <= max_length")
        result.update(base_anchor=base, rod_anchor=rod, min_length=minimum, max_length=maximum)
    return result


_DEFAULT_PALETTES_BY_STYLE: dict[str, dict[str, str]] = {
    "paper-cutout": {"bg": "#f2ead8", "bg2": "#e4d6bb", "ink": "#2c2722", "primary": "#547f77", "accent": "#d86b45", "secondary": "#8c6d53"},
    "risograph": {"bg": "#f4ecd9", "bg2": "#e7dcc2", "ink": "#25223b", "primary": "#287f83", "accent": "#ef5b45", "secondary": "#d9a441"},
    "comic": {"bg": "#fff3d6", "bg2": "#f5dfad", "ink": "#171717", "primary": "#2474bd", "accent": "#e84437", "secondary": "#f2b84b"},
    "70s-poster": {"bg": "#f0dfbd", "bg2": "#dec598", "ink": "#3d3028", "primary": "#4d6f64", "accent": "#c85a36", "secondary": "#d99b38"},
    "engraving": {"bg": "#f1eadb", "bg2": "#e2d7c2", "ink": "#2a2722", "primary": "#5c6854", "accent": "#8b4937", "secondary": "#7a6f5d"},
    "blueprint": {"bg": "#0e2845", "bg2": "#163c66", "ink": "#f1f4e8", "primary": "#78c9d0", "accent": "#f2c86a", "secondary": "#4682b4"},
    "line": {"bg": "#f8f7f1", "bg2": "#ece9de", "ink": "#202628", "primary": "#557d79", "accent": "#d56b4b", "secondary": "#8a9996"},
    "pixel-art": {"bg": "#162030", "bg2": "#22334a", "ink": "#f2f0d5", "primary": "#69c5a6", "accent": "#f2b84b", "secondary": "#e06343"},
    "cinematic-editorial": {"bg": "#0D1526", "bg2": "#1A2947", "ink": "#F8FAFC", "primary": "#38BDF8", "accent": "#FF5C4D", "secondary": "#FBBF24"},
    "isometric-technical": {"bg": "#0B192C", "bg2": "#132A4A", "ink": "#E2E8F0", "primary": "#38BDF8", "accent": "#A3E635", "secondary": "#F59E0B"},
    "layered-paper": {"bg": "#F3EAD8", "bg2": "#E4D5B7", "ink": "#2C2520", "primary": "#4A7C74", "accent": "#D96B43", "secondary": "#D4A03E"},
}


def validate_visual_direction(value: Any, style_id: str) -> dict[str, Any]:
    """Preserve DeepSeek's topic-native visual direction & self-generated craft blueprint without forcing palettes."""
    raw = value if isinstance(value, dict) else {}
    default_pal = _DEFAULT_PALETTES_BY_STYLE.get(style_id, _DEFAULT_PALETTES_BY_STYLE["cinematic-editorial"])
    raw_pal = raw.get("palette") if isinstance(raw.get("palette"), dict) else {}

    def clean_color(key: str) -> str:
        candidate = raw_pal.get(key)
        if isinstance(candidate, str) and re.fullmatch(r"#[0-9a-fA-F]{3,8}|rgba?\([^)]+\)", candidate.strip()):
            return candidate.strip()
        return default_pal[key]

    palette = {key: clean_color(key) for key in ("bg", "bg2", "ink", "primary", "accent", "secondary")}
    for optional_key in ("highlight", "shadow"):
        candidate = raw_pal.get(optional_key)
        if isinstance(candidate, str) and re.fullmatch(r"#[0-9a-fA-F]{3,8}|rgba?\([^)]+\)", candidate.strip()):
            palette[optional_key] = candidate.strip()

    genre = str(raw.get("visual_genre") or "").strip() or "topic_native_cinema"
    lighting = str(raw.get("lighting_mood") or "").strip() or "topic_native"
    camera_style = str(raw.get("camera_style") or "").strip() or "cinematic_motivated"
    motion_feel = str(raw.get("motion_feel") or "").strip() or "expressive_dynamic"
    result: dict[str, Any] = {
        "visual_genre": genre[:80],
        "palette": palette,
        "lighting_mood": lighting[:80],
        "camera_style": camera_style[:80],
        "motion_feel": motion_feel[:80],
    }
    craft = raw.get("style_craft_blueprint")
    if isinstance(craft, dict):
        result["style_craft_blueprint"] = {
            k: str(v).strip()[:280]
            for k, v in craft.items()
            if isinstance(k, str) and isinstance(v, str) and v.strip()
        }
    return result


def validate_visual_bible(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("Visual bible must be an object")
    style = value.get("style_id", "paper-cutout")
    if style not in STYLE_IDS:
        raise ValueError(f"Unsupported visual style: {style}")
    characters = value.get("characters", [])
    props = value.get("props", [])
    environments = value.get("environments", [])
    mechanisms = value.get("mechanisms", [])
    if not all(isinstance(x, list) for x in (characters, props, environments, mechanisms)):
        raise ValueError("Visual bible characters, props and environments must be arrays")
    if len(characters) > 20 or len(props) > 40 or len(environments) > 20 or len(mechanisms) > 20:
        raise ValueError("Visual bible exceeds entity limits")
    seen: set[str] = set()
    for group_name, group in (("character", characters), ("prop", props), ("environment", environments)):
        for idx, item in enumerate(group):
            if not isinstance(item, dict):
                raise ValueError(f"Visual bible {group_name} entries must be objects")
            entity_id = item.get("id")
            if not isinstance(entity_id, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{1,63}", entity_id):
                sanitized = re.sub(r"[^a-zA-Z0-9_-]", "_", str(entity_id or ""))[:48].strip("_")
                if not sanitized or not sanitized[0].isalpha():
                    sanitized = f"{group_name}_{idx}_{sanitized}"[:60].rstrip("_")
                entity_id = sanitized if len(sanitized) >= 2 else f"{group_name}_{idx}"
                while entity_id in seen:
                    entity_id = f"{entity_id}_{idx}"
                item["id"] = entity_id
            if entity_id in seen:
                entity_id = f"{entity_id}_{idx}"
                item["id"] = entity_id
            seen.add(entity_id)
            if not isinstance(item.get("design", item.get("appearance", "")), (str, dict)):
                item["design"] = str(item.get("design", item.get("appearance", "")) or "")
    # Additive VisualBible v2 fields. Legacy persisted plans receive safe defaults.
    for environment in environments:
        environment.setdefault("spatial_layout", "clear foreground, midground and background")
        environment.setdefault("foreground", "")
        environment.setdefault("midground", str(environment.get("design", "")))
        environment.setdefault("background", "")
        environment.setdefault("scale_reference", "")
        environment.setdefault("atmosphere", "")
        for key in ("spatial_layout", "foreground", "midground", "background", "scale_reference", "atmosphere"):
            if not isinstance(environment[key], str):
                environment[key] = str(environment[key] or "")
    for prop in props:
        prop.setdefault("material", "")
        prop.setdefault("relative_scale", "")
        prop.setdefault("components", [])
        prop.setdefault("anchors", [])
        prop.setdefault("moving_parts", [])
        for key in ("material", "relative_scale"):
            if not isinstance(prop[key], str):
                prop[key] = str(prop[key] or "")
        for key in ("components", "anchors", "moving_parts"):
            if not isinstance(prop[key], list):
                prop[key] = []
            else:
                prop[key] = [str(x) for x in prop[key] if x is not None]
    for character in characters:
        character.setdefault("scale_reference", "")
        if not isinstance(character["scale_reference"], str):
            character["scale_reference"] = str(character["scale_reference"] or "")
    value["schema_version"] = max(2, int(value.get("schema_version", 1)))
    value["style_id"] = style
    value["characters"] = characters
    value["props"] = props
    mechanism_ids: set[str] = set()
    prop_ids = {item["id"] for item in props}
    valid_mechanisms: list[dict[str, Any]] = []
    for mechanism in mechanisms:
        try:
            if not isinstance(mechanism, dict):
                raise ValueError("Visual bible mechanisms must contain objects")
            mechanism_id = mechanism.get("id")
            if not isinstance(mechanism_id, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{1,63}", mechanism_id):
                raise ValueError("Invalid mechanism ID")
            if mechanism_id in seen or mechanism_id in mechanism_ids:
                raise ValueError(f"Duplicate visual bible ID: {mechanism_id}")
            for key in ("name", "principle"):
                if not isinstance(mechanism.get(key, ""), str):
                    raise ValueError(f"Mechanism {key} must be text")
            components = mechanism.setdefault("components", [])
            if not isinstance(components, list) or not components or len(components) > 20:
                raise ValueError("Mechanism components must contain 1–20 entries")
            component_parts: set[str] = set()
            for component in components:
                if not isinstance(component, dict) or component.get("prop_id") not in prop_ids:
                    raise ValueError("Mechanism component must reference a declared prop_id")
                if not isinstance(component.get("part"), str) or not component["part"].strip():
                    raise ValueError("Mechanism component part must be named")
                if component["part"] in component_parts:
                    raise ValueError("Mechanism component part names must be unique")
                component_parts.add(component["part"])
                if not isinstance(component.get("role", ""), str):
                    raise ValueError("Mechanism component role must be text")
            if "kinematics" in mechanism:
                kinematics = mechanism["kinematics"]
                if not isinstance(kinematics, list) or not 1 <= len(kinematics) <= 20:
                    raise ValueError("Mechanism kinematics must contain 1–20 motion definitions")
                mechanism["kinematics"] = [
                    validate_kinematics(item, component_parts) for item in kinematics
                ]
            joints = mechanism.setdefault("joints", [])
            if not isinstance(joints, list) or len(joints) > 20:
                raise ValueError("Mechanism joints must be an array of at most 20 entries")
            for joint in joints:
                if not isinstance(joint, dict) or not isinstance(joint.get("type"), str) or not isinstance(joint.get("anchor"), str):
                    raise ValueError("Mechanism joints require a type and anchor")
                between = joint.get("between")
                if not isinstance(between, list) or len(between) != 2 or not all(isinstance(x, str) and x.strip() for x in between):
                    raise ValueError("Mechanism joint between must name exactly two parts")
            constraints = mechanism.setdefault("motion_constraints", [])
            if not isinstance(constraints, list) or not all(isinstance(x, str) for x in constraints):
                raise ValueError("Mechanism motion_constraints must be an array of text")
            patterns = mechanism.setdefault("action_patterns", [])
            if not isinstance(patterns, list) or len(patterns) > 12:
                raise ValueError("Mechanism action_patterns must be an array of at most 12 entries")
            pattern_ids: set[str] = set()
            for pattern in patterns:
                if not isinstance(pattern, dict):
                    raise ValueError("Mechanism action patterns must be objects")
                pattern_id = pattern.get("id")
                if not isinstance(pattern_id, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{1,63}", pattern_id) or pattern_id in pattern_ids:
                    raise ValueError("Invalid or duplicate mechanism action pattern ID")
                pattern_ids.add(pattern_id)
                for key in ("description", "driver", "relationship"):
                    if not isinstance(pattern.get(key), str) or not pattern[key].strip():
                        raise ValueError(f"Mechanism action pattern {key} is required")
                followers = pattern.get("followers")
                if not isinstance(followers, list) or not all(isinstance(x, str) and x.strip() for x in followers):
                    raise ValueError("Mechanism action pattern followers must be an array of named parts")
            mechanism_ids.add(mechanism_id)
            valid_mechanisms.append(mechanism)
        except ValueError:
            # Drop malformed or qualitative-only mechanism entries instead of aborting planning.
            continue
    value["mechanisms"] = valid_mechanisms
    value["environments"] = environments
    value["visual_direction"] = validate_visual_direction(value.get("visual_direction"), style)
    return value


def analyze_mechanism_motion(visual_bible: dict[str, Any], scenes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return non-blocking diagnostics for mechanism integration across shots.

    Structural references are validated separately and remain fatal. These
    diagnostics identify motion that is only qualitative and progress jumps
    between adjacent shots; they never rewrite authored motion.
    """
    mechanisms = {item["id"]: item for item in visual_bible.get("mechanisms", [])}
    diagnostics: list[dict[str, Any]] = []
    previous: dict[tuple[str, str], tuple[int, float]] = {}

    for scene in scenes:
        scene_index = scene["index"]
        for action in scene.get("mechanism_actions", []):
            mechanism_id = action["mechanism_id"]
            pattern_id = action["pattern_id"]
            mechanism = mechanisms.get(mechanism_id)
            if mechanism is None:
                continue
            key = (mechanism_id, pattern_id)
            start = float(action.get("start_progress", 0))
            end = float(action.get("end_progress", 1))

            if not mechanism.get("kinematics"):
                diagnostics.append({
                    "code": "qualitative_motion_only",
                    "severity": "info",
                    "scene_index": scene_index,
                    "mechanism_id": mechanism_id,
                    "pattern_id": pattern_id,
                    "message": "Mechanism action has no numeric kinematics; render it as qualitative motion only.",
                })

            prior = previous.get(key)
            if prior and prior[0] == scene_index - 1 and abs(prior[1] - start) > 1e-6:
                diagnostics.append({
                    "code": "progress_discontinuity",
                    "severity": "warning",
                    "scene_index": scene_index,
                    "previous_scene_index": prior[0],
                    "mechanism_id": mechanism_id,
                    "pattern_id": pattern_id,
                    "previous_end_progress": prior[1],
                    "next_start_progress": start,
                    "message": "Adjacent shots continue the same mechanism action with a progress discontinuity.",
                })
            previous[key] = (scene_index, end)

    return diagnostics


def validate_scene_plan(scenes: Any, total_frames: int) -> list[dict[str, Any]]:
    if not isinstance(scenes, list) or not 3 <= len(scenes) <= MAX_SCENES:
        raise ValueError(f"Scene plan must contain 3–{MAX_SCENES} shots")
    cursor = 0
    normalized = []
    for index, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            raise ValueError("Every shot must be an object")
        start = scene.get("start_frame")
        end = scene.get("end_frame")
        if not isinstance(start, int) or not isinstance(end, int):
            raise ValueError("Shot frame boundaries must be integers")
        if start != cursor or end <= start or end > total_frames:
            raise ValueError("Shot ranges must be contiguous, non-overlapping and within film duration")
        scene["index"] = index
        scene["start_frame"] = start
        scene["end_frame"] = end
        scene.setdefault("purpose", f"Shot {index + 1}")
        scene.setdefault("visual_description", scene["purpose"])
        scene.setdefault("complexity", "medium")
        scene.setdefault("characters", [])
        scene.setdefault("props", [])
        scene.setdefault("environment", "")
        scene.setdefault("action", scene["visual_description"])
        scene.setdefault("camera", "locked composition")
        scene.setdefault("transition_out", "cut")
        # Storyboard v2 direction. Defaults preserve old saved plans.
        scene.setdefault("visual_objective", scene["visual_description"])
        scene.setdefault("composition", "clear focal hierarchy with intentional negative space")
        scene.setdefault("shot_scale", "medium")
        scene.setdefault("camera_angle", "eye_level")
        scene.setdefault("energy", "building")
        if scene["camera_angle"] not in {"low_angle", "eye_level", "high_angle", "overhead", "dutch_tilt", "macro_closeup", "isometric"}:
            scene["camera_angle"] = "eye_level"
        scene["energy"] = {
            "warm": "calm", "curious": "building", "tense": "building",
            "punchy": "action", "dramatic": "action",
        }.get(str(scene["energy"]).strip().lower(), scene["energy"])
        if scene["energy"] not in {"calm", "building", "action", "climax"}:
            scene["energy"] = "building"
        scene.setdefault("camera_position", scene["camera"])
        scene.setdefault("depth_layers", ["background", "subject", "foreground"])
        scene.setdefault("focal_entity", "")
        scene.setdefault("visual_change", scene["action"])
        scene.setdefault("continuity_note", "")
        scene.setdefault("environment_motion", "")
        scene.setdefault("camera_motion", scene["camera"])
        scene.setdefault("subject_pose", "")
        scene.setdefault("subject_micro_motion", "")
        scene.setdefault("internal_details", [])
        scene.setdefault("mechanism_actions", [])
        raw_visual_mode = str(scene.get("visual_mode") or "coded").strip().lower()
        scene["visual_mode"] = raw_visual_mode if raw_visual_mode in {"image", "coded"} else "coded"
        scene["image_prompt"] = str(scene.get("image_prompt") or "").strip()[:1500]
        for key in (
            "visual_objective", "composition", "camera_position", "focal_entity",
            "visual_change", "continuity_note", "environment_motion",
            "camera_motion", "subject_pose", "subject_micro_motion",
        ):
            if not isinstance(scene[key], str):
                scene[key] = str(scene[key] or "")
        raw_internal = scene.get("internal_details")
        if isinstance(raw_internal, list):
            scene["internal_details"] = [str(x).strip() for x in raw_internal if isinstance(x, str) and x.strip()][:10]
        elif isinstance(raw_internal, str) and raw_internal.strip():
            scene["internal_details"] = [raw_internal.strip()]
        else:
            scene["internal_details"] = []
        if scene["shot_scale"] not in {
            "extreme_wide", "wide", "medium", "close_up", "extreme_close_up",
            "extreme_closeup", "cutaway", "macro", "aerial", "detail", "overhead", "isometric",
        }:
            scene["shot_scale"] = "medium"
        raw_layers = scene.get("depth_layers")
        if isinstance(raw_layers, list):
            clean_layers = [str(x).strip() for x in raw_layers if isinstance(x, str) and x.strip()][:6]
            scene["depth_layers"] = clean_layers or ["background", "subject", "foreground"]
        else:
            scene["depth_layers"] = ["background", "subject", "foreground"]
        raw_actions = scene.get("mechanism_actions")
        clean_actions: list[dict[str, Any]] = []
        if isinstance(raw_actions, list):
            for action in raw_actions[:8]:
                if not isinstance(action, dict):
                    continue
                if not all(isinstance(action.get(k), str) and action[k].strip() for k in ("mechanism_id", "pattern_id", "action")):
                    continue
                try:
                    sp = _finite_number(action.get("start_progress", 0), "start_progress")
                    ep = _finite_number(action.get("end_progress", 1), "end_progress")
                    if not (0 <= sp < ep <= 1):
                        continue
                except ValueError:
                    continue
                if "easing" in action and action["easing"] not in {"linear", "in_out", "ease_in", "ease_out"}:
                    action["easing"] = "in_out"
                clean_actions.append(action)
        scene["mechanism_actions"] = clean_actions
        if scene["complexity"] not in {"light", "medium", "heavy"}:
            scene["complexity"] = "medium"
        for key in ("characters", "props"):
            raw_ids = scene.get(key)
            scene[key] = [x for x in raw_ids if isinstance(x, str)] if isinstance(raw_ids, list) else []
        normalized.append(scene)
        cursor = end
    if cursor != total_frames:
        raise ValueError("Shot plan must cover the complete film duration")
    return normalized


_DRAW_HELPER_CALL = re.compile(r"(?<![\w$.])\b(draw[A-Z][A-Za-z0-9_]*)\s*(?:\?\.)?\s*\(")
_DRAW_HELPER_DECL = re.compile(
    r"\bfunction\s+(draw[A-Z][A-Za-z0-9_]*)\s*\(|"
    r"\b(?:const|let|var)\s+(draw[A-Z][A-Za-z0-9_]*)\s*=\s*(?:function\b|\([^)]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>)"
)


def _mask_js_comments_and_strings(source: str) -> str:
    """Mask JS comments and literal text while retaining executable template expressions.

    Template literal text is not executable JavaScript, but expressions inside
    `${...}` are. Preserve those expressions so helper-reference validation sees
    the same calls that the JavaScript runtime will execute.
    """
    chars = list(source)
    index = 0
    length = len(source)
    state = "code"
    escaped = False
    template_expression_depths: list[int] = []

    while index < length:
        char = source[index]
        next_char = source[index + 1] if index + 1 < length else ""

        if state in {"single", "double"}:
            if char != "\n":
                chars[index] = " "
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif (state == "single" and char == "'") or (state == "double" and char == '"'):
                state = "code"
            index += 1
            continue

        if state == "template":
            if char == "\\":
                chars[index] = " "
                if index + 1 < length:
                    if source[index + 1] != "\n":
                        chars[index + 1] = " "
                    index += 2
                else:
                    index += 1
                continue
            if char == "`":
                chars[index] = " "
                state = "code"
                index += 1
                continue
            if char == "$" and next_char == "{":
                chars[index] = " "
                template_expression_depths.append(1)
                state = "code"
                index += 2
                continue
            if char != "\n":
                chars[index] = " "
            index += 1
            continue

        if char == "/" and next_char == "/":
            comment_end = source.find("\n", index + 2)
            comment_end = length if comment_end < 0 else comment_end
            for pos in range(index, comment_end):
                chars[pos] = " "
            index = comment_end
            continue
        if char == "/" and next_char == "*":
            comment_end = source.find("*/", index + 2)
            comment_end = length if comment_end < 0 else comment_end + 2
            for pos in range(index, comment_end):
                if chars[pos] != "\n":
                    chars[pos] = " "
            index = comment_end
            continue
        if char == "'":
            chars[index] = " "
            state = "single"
            escaped = False
            index += 1
            continue
        if char == '"':
            chars[index] = " "
            state = "double"
            escaped = False
            index += 1
            continue
        if char == "`":
            chars[index] = " "
            state = "template"
            index += 1
            continue

        if template_expression_depths:
            if char == "{":
                template_expression_depths[-1] += 1
            elif char == "}":
                template_expression_depths[-1] -= 1
                if template_expression_depths[-1] == 0:
                    template_expression_depths.pop()
                    state = "template"
        index += 1

    return "".join(chars)

def _declared_draw_helpers(masked_source: str) -> set[str]:
    """Return all drawX function/const-fn declarations in a masked JS fragment."""
    return {
        name
        for match in _DRAW_HELPER_DECL.finditer(masked_source)
        for name in match.groups()
        if name
    }


def extract_shared_function_signatures(shared_source: str) -> list[dict[str, str]]:
    """Extract every top-level function declaration and its exact signature from shared_js.

    Used so shot code receives the real declared helper API rather than guessing names
    or being forced into rigid backend-invented signatures.
    """
    masked = _mask_js_comments_and_strings(shared_source)
    depth = 0
    brace_depth = [0] * (len(masked) + 1)
    for index, char in enumerate(masked):
        brace_depth[index] = depth
        if char == "{":
            depth += 1
        elif char == "}":
            depth = max(0, depth - 1)

    results: list[dict[str, str]] = []
    seen: set[str] = set()
    fn_pattern = re.compile(
        r"\bfunction\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\(([^)]*)\)\s*\{|"
        r"\b(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:function\s*)?\(([^)]*)\)\s*(?:=>|\{)"
    )
    for match in fn_pattern.finditer(masked):
        if brace_depth[match.start()] != 0:
            continue
        name = match.group(1) or match.group(3)
        if not name or name in seen or name.startswith("drawShot_"):
            continue
        seen.add(name)
        raw_params = shared_source[match.start(2) if match.group(1) else match.start(4):match.end(2) if match.group(1) else match.end(4)]
        clean_params = re.sub(r"\s+", " ", raw_params).strip()
        # Capture an optional single-line comment right above the declaration.
        prefix = shared_source[:match.start()].rstrip()
        doc = ""
        if prefix:
            last_line = prefix.splitlines()[-1].strip()
            if last_line.startswith("//"):
                doc = last_line.lstrip("/ ").strip()[:180]
        results.append({
            "name": name,
            "signature": f"function {name}({clean_params})",
            "doc": doc,
        })
    return results


def find_unresolved_film_draw_helpers(source: str) -> list[str]:
    """Find drawX calls not backed by either a shared or local declaration in the film."""
    masked = _mask_js_comments_and_strings(source)
    declared = _declared_draw_helpers(masked)
    unresolved = {
        name
        for name in _DRAW_HELPER_CALL.findall(masked)
        if not name.startswith("drawShot_") and name not in declared
    }
    return sorted(unresolved)


def find_unresolved_draw_helpers(shared_source: str, shot_sources: list[str]) -> list[str]:
    """Return drawX calls not defined in shared_source or locally within their own shot."""
    masked_shared = _mask_js_comments_and_strings(shared_source)
    shared = _declared_draw_helpers(masked_shared)
    unresolved: set[str] = set()
    for name in _DRAW_HELPER_CALL.findall(masked_shared):
        if not name.startswith("drawShot_") and name not in shared:
            unresolved.add(name)
    for source in shot_sources:
        masked = _mask_js_comments_and_strings(source)
        local_declared = shared | _declared_draw_helpers(masked)
        for name in _DRAW_HELPER_CALL.findall(masked):
            if not name.startswith("drawShot_") and name not in local_declared:
                unresolved.add(name)
    return sorted(unresolved)

def top_level_draw_helper_names(source: str) -> list[str]:
    """Return unique drawX declarations available in the shared lexical scope."""
    masked = _mask_js_comments_and_strings(source)
    depth = 0
    brace_depth = [0] * (len(masked) + 1)
    for index, char in enumerate(masked):
        brace_depth[index] = depth
        if char == "{":
            depth += 1
        elif char == "}":
            depth = max(0, depth - 1)
    return sorted({
        name
        for match in _DRAW_HELPER_DECL.finditer(masked)
        if brace_depth[match.start()] == 0
        for name in match.groups()
        if name
    })


def validate_draw_helper_definitions(
    source: str,
    required_names: list[str],
    specifications: list[dict[str, Any]] | None = None,
) -> None:
    """Ensure every requested helper is a unique top-level implementation."""
    masked = _mask_js_comments_and_strings(source)
    all_declarations = [
        name
        for match in _DRAW_HELPER_DECL.finditer(masked)
        for name in match.groups()
        if name
    ]
    top_level = set(top_level_draw_helper_names(source))
    required = set(required_names)
    missing = sorted(required - top_level)
    if missing:
        raise ValueError(
            "Generated helper library did not define top-level functions: "
            + ", ".join(missing)
        )
    duplicates = sorted(name for name in required if all_declarations.count(name) != 1)
    if duplicates:
        raise ValueError(
            "Generated helper library must define each requested helper exactly once: "
            + ", ".join(duplicates)
        )
    unexpected = sorted(set(all_declarations) - required)
    if unexpected:
        raise ValueError("Generated helper library defined unrequested functions: " + ", ".join(unexpected))
    for name in required_names:
        signature = re.search(
            rf"\bfunction\s+{re.escape(name)}\s*\(\s*g\s*(?:,|\))",
            masked,
        )
        if not signature:
            raise ValueError(f"Generated helper {name} must accept the Canvas context as its first argument")
        declaration = re.search(
            rf"\bfunction\s+{re.escape(name)}\s*\([^)]*\)\s*\{{",
            masked,
        )
        if not declaration:
            raise ValueError(f"Generated helper {name} must be an ordinary function declaration")
        depth = 1
        body_start = declaration.end()
        body_end = body_start
        for position in range(body_start, len(masked)):
            if masked[position] == "{":
                depth += 1
            elif masked[position] == "}":
                depth -= 1
                if depth == 0:
                    body_end = position
                    break
        body = masked[body_start:body_end]
        if depth != 0 or not body.strip():
            raise ValueError(f"Generated helper {name} has an empty or incomplete implementation")
        if re.search(r"\b(?:TODO|FIXME|placeholder|not\s+implemented)\b", body, re.IGNORECASE):
            raise ValueError(f"Generated helper {name} contains placeholder implementation code")
        if re.search(rf"(?<![\w$.]){re.escape(name)}\s*\(", body):
            raise ValueError(f"Generated helper {name} must not recursively call itself")
        drawing_work = re.search(
            r"\bg\.(?:beginPath|closePath|moveTo|lineTo|bezierCurveTo|quadraticCurveTo|"
            r"arc|ellipse|rect|roundRect|fillRect|strokeRect|clearRect|fill|stroke|"
            r"fillText|strokeText|drawImage|clip|createLinearGradient|createRadialGradient)\s*\("
            r"|\b(?:StudioKit|StudioCam|ComicRig|MotionFX|DrawGrammar|ShortcliprStyles)\.[A-Za-z_$][\w$]*\s*\("
            r"|\bdraw[A-Z][A-Za-z0-9_]*\s*\(",
            body,
        )
        if not drawing_work:
            raise ValueError(f"Generated helper {name} contains no Canvas drawing operation or helper delegation")
        if specifications is not None:
            spec = next((item for item in specifications if item.get("name") == name), None)
            if spec is None:
                raise ValueError(f"Generated helper {name} has no matching function specification")
            expected = re.search(r"\(([^)]*)\)", str(spec.get("signature", "")))
            actual = re.search(
                rf"\bfunction\s+{re.escape(name)}\s*\(([^)]*)\)",
                masked,
            )
            if not expected or not actual:
                raise ValueError(f"Generated helper {name} has an invalid declared signature")
            expected_params = [part.strip() for part in expected.group(1).split(",")]
            actual_params = [part.strip() for part in actual.group(1).split(",")]
            if actual_params != expected_params:
                raise ValueError(
                    f"Generated helper {name} signature does not match its specification: "
                    f"expected ({', '.join(expected_params)})"
                )


_DRAW_HELPER_CATEGORIES = {"visual", "animation", "effect"}


def validate_draw_helper_specs(value: Any, required_names: list[str]) -> list[dict[str, Any]]:
    """Validate DeepSeek's visual implementation contracts against exact call-site names."""
    if not isinstance(value, dict) or not isinstance(value.get("functions"), list):
        raise ValueError("Drawing helper specification response must contain a functions array")
    if not 1 <= len(required_names) <= 32:
        raise ValueError("Drawing helper specification request must contain 1–32 names")

    required = set(required_names)
    normalized: dict[str, dict[str, Any]] = {}
    for item in value["functions"]:
        if not isinstance(item, dict):
            raise ValueError("Drawing helper specifications must be objects")
        name = item.get("name")
        if not isinstance(name, str) or name not in required:
            raise ValueError("Drawing helper specification contains an unexpected function name")
        if name in normalized:
            raise ValueError(f"Duplicate drawing helper specification: {name}")

        category = item.get("category")
        if not isinstance(category, str) or category not in _DRAW_HELPER_CATEGORIES:
            raise ValueError(f"Drawing helper {name} has an unsupported category")

        signature = item.get("signature")
        if (not isinstance(signature, str)
                or not re.fullmatch(
                    rf"function\s+{re.escape(name)}\s*\(\s*g(?:\s*,[^)]*)?\)",
                    signature.strip(),
                )):
            raise ValueError(f"Drawing helper {name} must specify a named function signature with g first")

        text_fields = (
            "purpose", "coordinate_system", "origin", "visual_target",
            "style_requirements", "animation_behavior",
        )
        normalized_item: dict[str, Any] = {"name": name, "category": category, "signature": signature.strip()}
        for field in text_fields:
            field_value = item.get(field)
            if not isinstance(field_value, str) or not field_value.strip():
                raise ValueError(f"Drawing helper {name} requires {field}")
            if len(field_value) > 1200:
                raise ValueError(f"Drawing helper {name} {field} exceeds the length limit")
            normalized_item[field] = field_value.strip()

        dependencies = item.get("dependencies", [])
        if (not isinstance(dependencies, list) or len(dependencies) > 16
                or not all(
                    isinstance(dep, str) and re.fullmatch(r"draw[A-Z][A-Za-z0-9_]*", dep)
                    and dep != name for dep in dependencies
                )):
            raise ValueError(f"Drawing helper {name} has invalid dependencies")
        normalized_item["dependencies"] = sorted(set(dependencies))

        criteria = item.get("acceptance_criteria")
        if (not isinstance(criteria, list) or not 2 <= len(criteria) <= 8
                or not all(isinstance(entry, str) and entry.strip() and len(entry) <= 300 for entry in criteria)):
            raise ValueError(f"Drawing helper {name} requires 2–8 concrete acceptance criteria")
        normalized_item["acceptance_criteria"] = [entry.strip() for entry in criteria]
        normalized[name] = normalized_item

    missing = sorted(required - set(normalized))
    if missing:
        raise ValueError("Missing drawing helper specifications: " + ", ".join(missing))
    return [normalized[name] for name in required_names]




def extract_shared_draw_helpers(shared_source: str, helper_names: list[str]) -> dict[str, str]:
    """Extract exact top-level helper declarations for targeted model context."""
    masked = _mask_js_comments_and_strings(shared_source)
    depth = 0
    brace_depth = [0] * (len(masked) + 1)
    for index, char in enumerate(masked):
        brace_depth[index] = depth
        if char == "{":
            depth += 1
        elif char == "}":
            depth = max(0, depth - 1)

    result: dict[str, str] = {}
    for name in helper_names:
        matches = [
            match for match in re.finditer(
                rf"\bfunction\s+{re.escape(name)}\s*\([^)]*\)\s*\{{",
                masked,
            )
            if brace_depth[match.start()] == 0
        ]
        if len(matches) != 1:
            raise ValueError(
                f"Expected exactly one top-level shared declaration for {name}; found {len(matches)}"
            )
        declaration = matches[0]
        body_depth = 1
        body_end = None
        for position in range(declaration.end(), len(masked)):
            if masked[position] == "{":
                body_depth += 1
            elif masked[position] == "}":
                body_depth -= 1
                if body_depth == 0:
                    body_end = position + 1
                    break
        if body_end is None:
            raise ValueError(f"Existing shared helper {name} has an incomplete body")
        result[name] = shared_source[declaration.start():body_end]
    return result

def replace_shared_draw_helpers(
    shared_source: str,
    replacement_source: str,
    helper_names: list[str],
) -> str:
    """Replace exact top-level named helper declarations without touching other code."""
    original_mask = _mask_js_comments_and_strings(shared_source)
    replacement_mask = _mask_js_comments_and_strings(replacement_source)
    replacements: dict[str, str] = {}
    for name in helper_names:
        declaration = re.search(
            rf"\bfunction\s+{re.escape(name)}\s*\([^)]*\)\s*\{{",
            replacement_mask,
        )
        if not declaration:
            raise ValueError(f"Replacement helper {name} is not a named function declaration")
        depth = 1
        body_end = None
        for position in range(declaration.end(), len(replacement_mask)):
            if replacement_mask[position] == "{":
                depth += 1
            elif replacement_mask[position] == "}":
                depth -= 1
                if depth == 0:
                    body_end = position + 1
                    break
        if body_end is None:
            raise ValueError(f"Replacement helper {name} has an incomplete body")
        replacements[name] = replacement_source[declaration.start():body_end]

    ranges: dict[str, tuple[int, int]] = {}
    depth = 0
    brace_depth = [0] * (len(original_mask) + 1)
    for index, char in enumerate(original_mask):
        brace_depth[index] = depth
        if char == "{":
            depth += 1
        elif char == "}":
            depth = max(0, depth - 1)

    for name in helper_names:
        matches = [
            match for match in re.finditer(
                rf"\bfunction\s+{re.escape(name)}\s*\([^)]*\)\s*\{{",
                original_mask,
            )
            if brace_depth[match.start()] == 0
        ]
        if len(matches) != 1:
            raise ValueError(
                f"Expected exactly one top-level shared declaration for {name}; found {len(matches)}"
            )
        declaration = matches[0]
        depth = 1
        body_end = None
        for position in range(declaration.end(), len(original_mask)):
            if original_mask[position] == "{":
                depth += 1
            elif original_mask[position] == "}":
                depth -= 1
                if depth == 0:
                    body_end = position + 1
                    break
        if body_end is None:
            raise ValueError(f"Existing shared helper {name} has an incomplete body")
        ranges[name] = (declaration.start(), body_end)

    updated = shared_source
    for name, (start, end) in sorted(ranges.items(), key=lambda item: item[1][0], reverse=True):
        updated = updated[:start] + replacements[name] + updated[end:]
    return updated

def validate_draw_helper_dependency_graph(specifications: list[dict[str, Any]]) -> None:
    """Reject circular dependencies among generated shared drawing helpers."""
    graph = {
        item["name"]: [
            dependency for dependency in item.get("dependencies", [])
            if dependency in {spec.get("name") for spec in specifications}
        ]
        for item in specifications
    }
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(name: str, path: list[str]) -> None:
        if name in visiting:
            cycle_start = path.index(name) if name in path else 0
            cycle = path[cycle_start:] + [name]
            raise ValueError("Circular drawing helper dependency: " + " -> ".join(cycle))
        if name in visited:
            return
        visiting.add(name)
        for dependency in graph.get(name, []):
            visit(dependency, [*path, name])
        visiting.remove(name)
        visited.add(name)

    for name in graph:
        visit(name, [])

def validate_generated_fragment(source: Any, label: str, max_chars: int) -> str:
    if not isinstance(source, str) or not 20 <= len(source) <= max_chars:
        raise ValueError(f"{label} source length is outside allowed bounds")
    masked = _mask_js_comments_and_strings(source)
    for pattern in _BLOCKED_PATTERNS:
        match = re.search(pattern, masked)
        if match:
            line_no = source.count("\n", 0, match.start()) + 1
            snippet = source[match.start():match.end()].strip()
            raise ValueError(
                f"{label} contains a disallowed runtime capability '{snippet}' at line {line_no}"
            )
    return source
