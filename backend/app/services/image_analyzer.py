"""OpenAI Vision (gpt-6-luna) + real foreground-segmentation spatial analyzer.

Extracts full 2.5D cinematography & animation metadata for every generated Runware shot image:
- Core framing: focal_point, secondary_focus, horizon_y, light_source, dominant_palette,
  safe_overlay_zone, recommended_camera, recommended_fx
- Movable subjects & continuity: subject_boxes, characters (position, scale, facing, anchor),
  objects (vehicles, machinery, props with position, pivot, motion_type, motion_vector)
- True depth & parallax: background_regions, depth_estimates (layers, parallax_speed, blur_px, camera_dof),
  occlusion_relationships (strict front/back painter's ordering)
- Motion origins: animation_anchors (pivot, ground_contact, light_emitter, particle_origin, breathing_center)
- Real pixel-accurate foreground_mask: sourced directly from GPU background-removal segmentation
  (Runware removeBackground), NEVER guessed by the Vision LLM.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
from typing import Any

from openai import AsyncOpenAI

from ..core.config import Settings
from .runware_images import GeneratedShotImage, default_foreground_mask_info

logger = logging.getLogger("shortclipr.image_analyzer")

CAMERA_MODES = {"push_in", "pull_out", "pan_left", "pan_right", "tilt_up", "drift_focus"}
SAFE_ZONES = {"top", "upper_left", "upper_right", "center_top"}
ALLOWED_FX = {
    "sunbeams", "dust_motes", "sparkles", "rain", "snow",
    "vignette", "lens_glow", "heat_shimmer", "callout_highlight",
}
LIGHT_INTENSITIES = {"soft", "medium", "strong"}
DEPTH_LAYERS = {"background", "midground", "foreground"}
SUBJECT_CATEGORIES = {"character", "vehicle", "prop", "machinery", "nature", "architecture", "other"}
REGION_TYPES = {"sky", "horizon", "midground_env", "ground_plane", "distant_structures", "water", "interior_wall"}
CHAR_FACINGS = {"left", "right", "front", "back", "three_quarter_left", "three_quarter_right"}
OBJECT_KINDS = {"vehicle", "machinery", "prop", "foliage", "water", "light_fixture", "celestial", "other"}
MOTION_TYPES = {"translate", "rotate", "sway", "pulse", "float", "wheel_spin", "orbit", "flicker", "static"}
OCCLUSION_RELATIONS = {"in_front_of", "partially_occludes", "grounded_on", "behind"}
ANCHOR_TYPES = {
    "pivot", "ground_contact", "light_emitter", "particle_origin",
    "breathing_center", "camera_target", "motion_origin",
}
MOTION_AXES = {"vertical", "horizontal", "radial", "rotational"}
DOF_MODES = {"shallow", "medium", "deep"}

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{3,8}$")


def _clamp(value: Any, lo: float, hi: float, default: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return round(max(lo, min(hi, float(value))), 3)


def _clamp01(value: Any, default: float) -> float:
    return _clamp(value, 0.05, 0.95, default)


def _validate_bbox(raw: Any) -> dict[str, float] | None:
    if not isinstance(raw, dict):
        return None
    x = _clamp(raw.get("x"), 0.0, 0.98, -1.0)
    y = _clamp(raw.get("y"), 0.0, 0.98, -1.0)
    w = _clamp(raw.get("w"), 0.02, 1.0, -1.0)
    h = _clamp(raw.get("h"), 0.02, 1.0, -1.0)
    if x < 0 or y < 0 or w < 0 or h < 0:
        return None
    w = round(min(w, max(0.02, 1.0 - x)), 3)
    h = round(min(h, max(0.02, 1.0 - y)), 3)
    return {"x": x, "y": y, "w": w, "h": h}


def _validate_point(raw: Any, default_x: float = 0.5, default_y: float = 0.5) -> dict[str, float]:
    if not isinstance(raw, dict):
        return {"x": default_x, "y": default_y}
    return {
        "x": _clamp(raw.get("x"), 0.0, 1.0, default_x),
        "y": _clamp(raw.get("y"), 0.0, 1.0, default_y),
    }


def _sanitize_id(raw: Any, fallback: str) -> str:
    text = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(raw or "").strip().lower()).strip("_")
    return text[:40] or fallback


def _merge_foreground_mask(
    mask_info: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build a strictly validated foreground_mask payload from REAL segmentation output."""
    base = default_foreground_mask_info()
    if not isinstance(mask_info, dict) or not mask_info.get("has_mask"):
        return base
    bbox = _validate_bbox(mask_info.get("bbox"))
    centroid = _validate_point(mask_info.get("centroid")) if isinstance(mask_info.get("centroid"), dict) else None
    et = mask_info.get("edge_touch") if isinstance(mask_info.get("edge_touch"), dict) else {}
    return {
        "has_mask": True,
        "usable": bool(mask_info.get("usable", False) and bbox is not None),
        "method": str(mask_info.get("method") or "runware_remove_background")[:64],
        "bbox": bbox,
        "centroid": centroid,
        "coverage": _clamp(mask_info.get("coverage"), 0.0, 1.0, 0.0),
        "edge_touch": {
            "top": bool(et.get("top", False)),
            "bottom": bool(et.get("bottom", False)),
            "left": bool(et.get("left", False)),
            "right": bool(et.get("right", False)),
        },
    }


def default_visual_analysis(
    scene: dict[str, Any] | None = None,
    foreground_mask: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Safe, deterministic fallback choreography if Vision analysis is disabled or fails."""
    scene = scene or {}
    fg_mask = _merge_foreground_mask(foreground_mask)
    focal_x = fg_mask["centroid"]["x"] if fg_mask.get("usable") and fg_mask.get("centroid") else 0.5
    focal_y = fg_mask["centroid"]["y"] if fg_mask.get("usable") and fg_mask.get("centroid") else 0.42
    default_boxes: list[dict[str, Any]] = []
    if fg_mask.get("usable") and fg_mask.get("bbox"):
        default_boxes.append({
            "id": "primary_subject",
            "label": str(scene.get("focal_entity") or "primary subject")[:60],
            "category": "character",
            "bbox": fg_mask["bbox"],
            "depth_layer": "foreground",
            "z_order": 0.85,
            "movable": True,
            "motion_hint": "subtle breathing and parallax drift",
        })
    return {
        "status": "fallback",
        "visual_summary": str(scene.get("visual_description") or scene.get("purpose") or "Illustrated scene")[:240],
        "focal_point": {"x": focal_x, "y": focal_y},
        "secondary_focus": {"x": 0.5, "y": 0.52},
        "horizon_y": 0.62,
        "light_source": {"x": 0.25, "y": 0.18, "color": "#ffe8a3", "intensity": "soft"},
        "dominant_palette": ["#1a2947", "#38bdf8", "#fbbf24"],
        "safe_overlay_zone": "top",
        "recommended_camera": "push_in",
        "recommended_fx": ["dust_motes", "vignette"],
        "subject_boxes": default_boxes,
        "foreground_mask": fg_mask,
        "background_regions": [
            {"name": "sky_backdrop", "region_type": "sky", "y_min": 0.0, "y_max": 0.62, "depth_layer": "background", "parallax_factor": 0.25},
            {"name": "ground_plane", "region_type": "ground_plane", "y_min": 0.62, "y_max": 1.0, "depth_layer": "midground", "parallax_factor": 0.65},
        ],
        "characters": [],
        "objects": [],
        "depth_estimates": {
            "layers": [
                {"name": "far_background", "depth_z": 0.15, "parallax_speed": 0.35, "blur_px": 1.2},
                {"name": "midground_world", "depth_z": 0.55, "parallax_speed": 0.75, "blur_px": 0.0},
                {"name": "hero_foreground", "depth_z": 0.90, "parallax_speed": 1.25, "blur_px": 0.0},
            ],
            "focal_depth": 0.85,
            "camera_dof": "medium",
        },
        "occlusion_relationships": [],
        "animation_anchors": [
            {
                "id": "anchor_hero",
                "target_id": "primary_subject",
                "anchor_type": "breathing_center",
                "x": focal_x,
                "y": focal_y,
                "motion_axis": "vertical",
            },
            {
                "id": "anchor_light",
                "target_id": "scene_light",
                "anchor_type": "light_emitter",
                "x": 0.25,
                "y": 0.18,
                "motion_axis": "radial",
            },
        ],
    }


def validate_visual_analysis(
    raw: Any,
    scene: dict[str, Any] | None = None,
    foreground_mask: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and bound Vision LLM JSON output + real segmentation mask into a safe 2.5D animation contract."""
    fallback = default_visual_analysis(scene, foreground_mask=foreground_mask)
    if not isinstance(raw, dict):
        return fallback

    fp = raw.get("focal_point") if isinstance(raw.get("focal_point"), dict) else {}
    sf = raw.get("secondary_focus") if isinstance(raw.get("secondary_focus"), dict) else {}
    ls = raw.get("light_source") if isinstance(raw.get("light_source"), dict) else {}

    light_color = str(ls.get("color") or "").strip()
    if not _HEX_RE.match(light_color):
        light_color = fallback["light_source"]["color"]
    light_intensity = str(ls.get("intensity") or "").strip().lower()
    if light_intensity not in LIGHT_INTENSITIES:
        light_intensity = "soft"

    raw_palette = raw.get("dominant_palette") if isinstance(raw.get("dominant_palette"), list) else []
    palette = [str(c).strip() for c in raw_palette if isinstance(c, str) and _HEX_RE.match(c.strip())][:5]
    if not palette:
        palette = fallback["dominant_palette"]

    safe_zone = str(raw.get("safe_overlay_zone") or "").strip().lower()
    if safe_zone not in SAFE_ZONES:
        safe_zone = "top"

    camera = str(raw.get("recommended_camera") or "").strip().lower()
    if camera not in CAMERA_MODES:
        camera = "push_in"

    raw_fx = raw.get("recommended_fx") if isinstance(raw.get("recommended_fx"), list) else []
    fx = [str(item).strip().lower() for item in raw_fx if isinstance(item, str) and str(item).strip().lower() in ALLOWED_FX][:3]
    if not fx:
        fx = fallback["recommended_fx"]

    summary = str(raw.get("visual_summary") or "").strip()[:300] or fallback["visual_summary"]
    horizon_y = _clamp01(raw.get("horizon_y"), fallback["horizon_y"])

    # 1. Subject bounding boxes
    subject_boxes: list[dict[str, Any]] = []
    for idx, item in enumerate(raw.get("subject_boxes") if isinstance(raw.get("subject_boxes"), list) else []):
        if not isinstance(item, dict):
            continue
        bbox = _validate_bbox(item.get("bbox"))
        if bbox is None:
            continue
        cat = str(item.get("category") or "other").strip().lower()
        if cat not in SUBJECT_CATEGORIES:
            cat = "other"
        dlayer = str(item.get("depth_layer") or "midground").strip().lower()
        if dlayer not in DEPTH_LAYERS:
            dlayer = "midground"
        subject_boxes.append({
            "id": _sanitize_id(item.get("id") or item.get("label"), f"subject_{idx}"),
            "label": str(item.get("label") or f"subject {idx + 1}").strip()[:80],
            "category": cat,
            "bbox": bbox,
            "depth_layer": dlayer,
            "z_order": _clamp(item.get("z_order"), 0.0, 1.0, 0.8 if dlayer == "foreground" else 0.5 if dlayer == "midground" else 0.2),
            "movable": bool(item.get("movable", True)),
            "motion_hint": str(item.get("motion_hint") or "").strip()[:120],
        })
        if len(subject_boxes) >= 8:
            break
    if not subject_boxes and fallback["subject_boxes"]:
        subject_boxes = fallback["subject_boxes"]

    # 2. Background regions (for genuine multi-band parallax)
    background_regions: list[dict[str, Any]] = []
    for idx, item in enumerate(raw.get("background_regions") if isinstance(raw.get("background_regions"), list) else []):
        if not isinstance(item, dict):
            continue
        rtype = str(item.get("region_type") or "midground_env").strip().lower()
        if rtype not in REGION_TYPES:
            rtype = "midground_env"
        y_min = _clamp(item.get("y_min"), 0.0, 0.98, 0.0)
        y_max = _clamp(item.get("y_max"), min(1.0, y_min + 0.02), 1.0, 1.0)
        dlayer = str(item.get("depth_layer") or "background").strip().lower()
        if dlayer not in DEPTH_LAYERS:
            dlayer = "background"
        background_regions.append({
            "name": str(item.get("name") or f"region_{idx}").strip()[:60],
            "region_type": rtype,
            "y_min": y_min,
            "y_max": y_max,
            "depth_layer": dlayer,
            "parallax_factor": _clamp(item.get("parallax_factor"), 0.1, 0.9, 0.35 if dlayer == "background" else 0.65),
        })
        if len(background_regions) >= 6:
            break
    if not background_regions:
        background_regions = [
            {"name": "upper_backdrop", "region_type": "sky", "y_min": 0.0, "y_max": horizon_y, "depth_layer": "background", "parallax_factor": 0.25},
            {"name": "ground_plane", "region_type": "ground_plane", "y_min": horizon_y, "y_max": 1.0, "depth_layer": "midground", "parallax_factor": 0.65},
        ]

    # 3. Characters (position & scale for cross-shot continuity)
    characters: list[dict[str, Any]] = []
    for idx, item in enumerate(raw.get("characters") if isinstance(raw.get("characters"), list) else []):
        if not isinstance(item, dict):
            continue
        bbox = _validate_bbox(item.get("bbox"))
        pos = _validate_point(
            item.get("position"),
            default_x=(bbox["x"] + bbox["w"] * 0.5) if bbox else 0.5,
            default_y=(bbox["y"] + bbox["h"] * 0.5) if bbox else 0.5,
        )
        scale_default = bbox["h"] if bbox else 0.45
        facing = str(item.get("facing") or "front").strip().lower()
        if facing not in CHAR_FACINGS:
            facing = "front"
        anchor = _validate_point(
            item.get("anchor"),
            default_x=pos["x"],
            default_y=(bbox["y"] + bbox["h"]) if bbox else min(0.95, pos["y"] + 0.2),
        )
        characters.append({
            "id": _sanitize_id(item.get("id") or item.get("name"), f"char_{idx}"),
            "name": str(item.get("name") or f"Character {idx + 1}").strip()[:60],
            "position": pos,
            "bbox": bbox,
            "scale": _clamp(item.get("scale"), 0.05, 1.0, scale_default),
            "facing": facing,
            "pose": str(item.get("pose") or "").strip()[:100],
            "anchor": anchor,
        })
        if len(characters) >= 5:
            break

    # 4. Animatable objects (vehicles, machinery, props, foliage, water, lights)
    objects: list[dict[str, Any]] = []
    for idx, item in enumerate(raw.get("objects") if isinstance(raw.get("objects"), list) else []):
        if not isinstance(item, dict):
            continue
        bbox = _validate_bbox(item.get("bbox"))
        pos = _validate_point(
            item.get("position"),
            default_x=(bbox["x"] + bbox["w"] * 0.5) if bbox else 0.5,
            default_y=(bbox["y"] + bbox["h"] * 0.5) if bbox else 0.5,
        )
        kind = str(item.get("kind") or "prop").strip().lower()
        if kind not in OBJECT_KINDS:
            kind = "prop"
        dlayer = str(item.get("depth_layer") or "midground").strip().lower()
        if dlayer not in DEPTH_LAYERS:
            dlayer = "midground"
        mtype = str(item.get("motion_type") or "static").strip().lower()
        if mtype not in MOTION_TYPES:
            mtype = "static"
        mv = item.get("motion_vector") if isinstance(item.get("motion_vector"), dict) else {}
        pivot = _validate_point(item.get("pivot"), default_x=pos["x"], default_y=pos["y"])
        objects.append({
            "id": _sanitize_id(item.get("id") or item.get("label"), f"obj_{idx}"),
            "label": str(item.get("label") or f"object {idx + 1}").strip()[:70],
            "kind": kind,
            "position": pos,
            "bbox": bbox,
            "depth_layer": dlayer,
            "motion_type": mtype,
            "motion_vector": {
                "dx": _clamp(mv.get("dx"), -1.0, 1.0, 0.0),
                "dy": _clamp(mv.get("dy"), -1.0, 1.0, 0.0),
            },
            "pivot": pivot,
        })
        if len(objects) >= 8:
            break

    # 5. Depth estimates (2.5D camera movement & parallax speeds)
    raw_depth = raw.get("depth_estimates") if isinstance(raw.get("depth_estimates"), dict) else {}
    depth_layers: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_depth.get("layers") if isinstance(raw_depth.get("layers"), list) else []):
        if not isinstance(item, dict):
            continue
        depth_z = _clamp(item.get("depth_z"), 0.0, 1.0, 0.5)
        depth_layers.append({
            "name": str(item.get("name") or f"layer_{idx}").strip()[:50],
            "depth_z": depth_z,
            "parallax_speed": _clamp(item.get("parallax_speed"), 0.1, 1.8, round(0.25 + depth_z * 1.1, 2)),
            "blur_px": _clamp(item.get("blur_px"), 0.0, 6.0, 0.0),
        })
        if len(depth_layers) >= 5:
            break
    if not depth_layers:
        depth_layers = fallback["depth_estimates"]["layers"]
    else:
        depth_layers.sort(key=lambda item: item["depth_z"])
    dof = str(raw_depth.get("camera_dof") or "medium").strip().lower()
    if dof not in DOF_MODES:
        dof = "medium"
    depth_estimates = {
        "layers": depth_layers,
        "focal_depth": _clamp(raw_depth.get("focal_depth"), 0.0, 1.0, 0.8),
        "camera_dof": dof,
    }

    # 6. Occlusion relationships
    occlusion_relationships: list[dict[str, str]] = []
    for item in raw.get("occlusion_relationships") if isinstance(raw.get("occlusion_relationships"), list) else []:
        if not isinstance(item, dict):
            continue
        front_id = _sanitize_id(item.get("front_id"), "")
        back_id = _sanitize_id(item.get("back_id"), "")
        if not front_id or not back_id or front_id == back_id:
            continue
        relation = str(item.get("relation") or "in_front_of").strip().lower()
        if relation not in OCCLUSION_RELATIONS:
            relation = "in_front_of"
        occlusion_relationships.append({
            "front_id": front_id,
            "back_id": back_id,
            "relation": relation,
        })
        if len(occlusion_relationships) >= 10:
            break

    # 7. Animation anchors
    animation_anchors: list[dict[str, Any]] = []
    for idx, item in enumerate(raw.get("animation_anchors") if isinstance(raw.get("animation_anchors"), list) else []):
        if not isinstance(item, dict):
            continue
        atype = str(item.get("anchor_type") or "motion_origin").strip().lower()
        if atype not in ANCHOR_TYPES:
            atype = "motion_origin"
        axis = str(item.get("motion_axis") or "vertical").strip().lower()
        if axis not in MOTION_AXES:
            axis = "vertical"
        animation_anchors.append({
            "id": _sanitize_id(item.get("id"), f"anchor_{idx}"),
            "target_id": _sanitize_id(item.get("target_id"), "scene"),
            "anchor_type": atype,
            "x": _clamp(item.get("x"), 0.0, 1.0, 0.5),
            "y": _clamp(item.get("y"), 0.0, 1.0, 0.5),
            "motion_axis": axis,
        })
        if len(animation_anchors) >= 8:
            break
    if not animation_anchors:
        animation_anchors = fallback["animation_anchors"]

    # Always preserve REAL pixel-accurate segmentation mask (never let LLM overwrite it).
    fg_mask = _merge_foreground_mask(foreground_mask)

    return {
        "status": "analyzed",
        "visual_summary": summary,
        "focal_point": {
            "x": _clamp01(fp.get("x"), fallback["focal_point"]["x"]),
            "y": _clamp01(fp.get("y"), fallback["focal_point"]["y"]),
        },
        "secondary_focus": {
            "x": _clamp01(sf.get("x"), fallback["secondary_focus"]["x"]),
            "y": _clamp01(sf.get("y"), fallback["secondary_focus"]["y"]),
        },
        "horizon_y": horizon_y,
        "light_source": {
            "x": _clamp01(ls.get("x"), fallback["light_source"]["x"]),
            "y": _clamp01(ls.get("y"), fallback["light_source"]["y"]),
            "color": light_color,
            "intensity": light_intensity,
        },
        "dominant_palette": palette,
        "safe_overlay_zone": safe_zone,
        "recommended_camera": camera,
        "recommended_fx": fx,
        "subject_boxes": subject_boxes,
        "foreground_mask": fg_mask,
        "background_regions": background_regions,
        "characters": characters,
        "objects": objects,
        "depth_estimates": depth_estimates,
        "occlusion_relationships": occlusion_relationships,
        "animation_anchors": animation_anchors,
    }


class ShotImageAnalyzer:
    """Analyzes generated Runware shot images using OpenAI Vision (gpt-6-luna) + real foreground masks."""

    def __init__(self, settings: Settings):
        self.model = getattr(settings, "OPENAI_LUNA_MODEL", "gpt-6-luna") or "gpt-6-luna"
        self.enabled = bool(
            settings.OPENAI_API_KEY
            and getattr(settings, "DEEPSEEK_ENABLE_IMAGE_ANALYSIS", True)
        )
        self.max_parallel = max(1, min(6, int(getattr(settings, "RUNWARE_MAX_PARALLEL_IMAGES", 4))))
        self.client = (
            AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY,
                timeout=75.0,
                max_retries=0,
            )
            if settings.OPENAI_API_KEY else None
        )

    async def analyze_image(
        self,
        image: GeneratedShotImage,
        scene: dict[str, Any],
    ) -> dict[str, Any]:
        """Extract complete 2.5D spatial, depth, occlusion, continuity, and anchor metadata for one image."""
        fg_mask = image.foreground_mask_info if isinstance(image.foreground_mask_info, dict) else None
        if not self.enabled or self.client is None:
            return default_visual_analysis(scene, foreground_mask=fg_mask)

        encoded = base64.b64encode(image.image_bytes).decode("ascii")
        seg_hint = ""
        if isinstance(fg_mask, dict) and fg_mask.get("usable") and fg_mask.get("bbox"):
            seg_hint = (
                "\nREAL PIXEL SEGMENTATION MASK (from GPU background removal — treat as ground truth for foreground bounds):\n"
                f"- Foreground bbox: {json.dumps(fg_mask['bbox'])}\n"
                f"- Foreground centroid: {json.dumps(fg_mask.get('centroid'))}, coverage: {fg_mask.get('coverage')}\n"
            )

        prompt = f"""
Inspect this generated film frame at high spatial precision and extract complete 2.5D animation & cinematography metadata for a 30 FPS motion engine.

SHOT CONTEXT:
- Purpose: {scene.get("purpose", "")}
- Narration beat: {scene.get("narration_beat", "")}
- Intended camera motion: {scene.get("camera_motion", scene.get("camera", ""))}
- Expected characters: {json.dumps(scene.get("characters", []), ensure_ascii=False)}
- Expected props/objects: {json.dumps(scene.get("props", []), ensure_ascii=False)}
{seg_hint}
RETURN STRICT JSON ONLY:
{{
  "visual_summary": "1 concise sentence describing what is actually visible in this image",
  "focal_point": {{"x": 0.50, "y": 0.40}},
  "secondary_focus": {{"x": 0.65, "y": 0.55}},
  "horizon_y": 0.62,
  "light_source": {{"x": 0.22, "y": 0.16, "color": "#ffe8a3", "intensity": "soft|medium|strong"}},
  "dominant_palette": ["#hex1", "#hex2", "#hex3"],
  "safe_overlay_zone": "top|upper_left|upper_right|center_top",
  "recommended_camera": "push_in|pull_out|pan_left|pan_right|tilt_up|drift_focus",
  "recommended_fx": ["sunbeams", "dust_motes"],
  "subject_boxes": [
    {{
      "id": "hero_character",
      "label": "short description",
      "category": "character|vehicle|prop|machinery|nature|architecture|other",
      "bbox": {{"x": 0.25, "y": 0.20, "w": 0.45, "h": 0.62}},
      "depth_layer": "foreground|midground|background",
      "z_order": 0.85,
      "movable": true,
      "motion_hint": "subtle breathing and weight shift"
    }}
  ],
  "background_regions": [
    {{
      "name": "distant_sky",
      "region_type": "sky|horizon|midground_env|ground_plane|distant_structures|water|interior_wall",
      "y_min": 0.0,
      "y_max": 0.58,
      "depth_layer": "background|midground",
      "parallax_factor": 0.25
    }}
  ],
  "characters": [
    {{
      "id": "hero",
      "name": "character name or role",
      "position": {{"x": 0.48, "y": 0.52}},
      "bbox": {{"x": 0.28, "y": 0.22, "w": 0.40, "h": 0.58}},
      "scale": 0.58,
      "facing": "left|right|front|back|three_quarter_left|three_quarter_right",
      "pose": "short pose description",
      "anchor": {{"x": 0.48, "y": 0.80}}
    }}
  ],
  "objects": [
    {{
      "id": "prop_1",
      "label": "vehicle, machine, tree, lamp, or prop",
      "kind": "vehicle|machinery|prop|foliage|water|light_fixture|celestial|other",
      "position": {{"x": 0.72, "y": 0.64}},
      "bbox": {{"x": 0.60, "y": 0.54, "w": 0.24, "h": 0.20}},
      "depth_layer": "foreground|midground|background",
      "motion_type": "translate|rotate|sway|pulse|float|wheel_spin|orbit|flicker|static",
      "motion_vector": {{"dx": 0.08, "dy": 0.0}},
      "pivot": {{"x": 0.72, "y": 0.74}}
    }}
  ],
  "depth_estimates": {{
    "layers": [
      {{"name": "sky_and_far_horizon", "depth_z": 0.15, "parallax_speed": 0.30, "blur_px": 1.5}},
      {{"name": "midground_architecture", "depth_z": 0.55, "parallax_speed": 0.75, "blur_px": 0.0}},
      {{"name": "hero_foreground", "depth_z": 0.90, "parallax_speed": 1.30, "blur_px": 0.0}}
    ],
    "focal_depth": 0.85,
    "camera_dof": "shallow|medium|deep"
  }},
  "occlusion_relationships": [
    {{"front_id": "hero_character", "back_id": "distant_sky", "relation": "in_front_of|partially_occludes|grounded_on|behind"}}
  ],
  "animation_anchors": [
    {{
      "id": "anchor_hero_feet",
      "target_id": "hero_character",
      "anchor_type": "pivot|ground_contact|light_emitter|particle_origin|breathing_center|camera_target|motion_origin",
      "x": 0.48,
      "y": 0.80,
      "motion_axis": "vertical|horizontal|radial|rotational"
    }}
  ]
}}

RULES:
- All x, y, w, h coordinates are normalized 0.0 (left/top) to 1.0 (right/bottom).
- `focal_point` MUST land on the main character's face/eyes or the primary hero subject.
- `subject_boxes` MUST accurately bound every independently movable subject or major foreground/midground object.
- `characters` MUST record each visible character's center position, bbox, and `scale` (bbox height as fraction of frame) so cross-shot continuity is preserved.
- `objects` MUST identify animatable vehicles, machinery, props, foliage, water, and light fixtures with realistic `pivot` and `motion_type`.
- `depth_estimates.layers` MUST be ordered from farthest (`depth_z` near 0.1, low `parallax_speed`) to nearest (`depth_z` near 0.95, higher `parallax_speed`).
- `occlusion_relationships` MUST explicitly state which IDs sit in front of or are grounded on which other IDs so nothing ever clips through another object.
- `animation_anchors` MUST pinpoint exact contact points, pivots, breathing centers, light emitters, and particle origins.
- `recommended_fx` must contain 1–3 items from {sorted(ALLOWED_FX)} that genuinely fit this scene.
""".strip()

        try:
            req_kwargs: dict[str, Any] = {
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a precise 2.5D cinematography and spatial layout vision analyzer. Return valid JSON only.",
                    },
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{image.mime_type};base64,{encoded}",
                                    "detail": "high",
                                },
                            },
                        ],
                    },
                ],
                "response_format": {"type": "json_object"},
                "max_completion_tokens": 2200,
                "reasoning_effort": "none",
            }
            try:
                response = await self.client.chat.completions.create(**req_kwargs)
            except Exception as api_err:
                if "reasoning_effort" in str(api_err) and "reasoning_effort" in req_kwargs:
                    req_kwargs.pop("reasoning_effort", None)
                    response = await self.client.chat.completions.create(**req_kwargs)
                else:
                    raise
            message = response.choices[0].message if response.choices else None
            raw = (message.content or "").strip() if message else ""
            if not raw:
                return default_visual_analysis(scene, foreground_mask=fg_mask)
            parsed = json.loads(raw)
            validated = validate_visual_analysis(parsed, scene, foreground_mask=fg_mask)
            logger.info(
                "image_analyzer.analyzed",
                extra={
                    "shot_index": image.shot_index,
                    "focal_point": validated["focal_point"],
                    "camera": validated["recommended_camera"],
                    "fx": validated["recommended_fx"],
                    "subject_count": len(validated["subject_boxes"]),
                    "character_count": len(validated["characters"]),
                    "object_count": len(validated["objects"]),
                    "has_fg_mask": validated["foreground_mask"].get("usable", False),
                },
            )
            return validated
        except Exception as exc:
            logger.warning(
                "image_analyzer.fallback",
                extra={"shot_index": image.shot_index, "error": str(exc)[:300]},
            )
            return default_visual_analysis(scene, foreground_mask=fg_mask)

    async def analyze_shots(
        self,
        images: dict[int, GeneratedShotImage],
        scenes: list[dict[str, Any]],
    ) -> dict[int, dict[str, Any]]:
        """Analyze all generated shot images in parallel with safe per-shot fallback."""
        if not images:
            return {}
        scene_by_idx = {int(s["index"]): s for s in scenes if isinstance(s, dict) and "index" in s}
        semaphore = asyncio.Semaphore(self.max_parallel)

        async def _run_one(shot_idx: int, img: GeneratedShotImage) -> tuple[int, dict[str, Any]]:
            async with semaphore:
                return shot_idx, await self.analyze_image(img, scene_by_idx.get(shot_idx, {}))

        pairs = await asyncio.gather(*(_run_one(idx, img) for idx, img in images.items()))
        return dict(pairs)
