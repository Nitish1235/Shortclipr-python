"""DeepSeek Vision image analyzer for hybrid Runware + Canvas 2D choreography.

Inspired by screenshot-to-code's multimodal visual-to-structured-code approach,
this service inspects each generated Runware shot image and extracts exact
normalized focal coordinates, lighting direction, palette, safe overlay zones,
and motion choreography so the animation compiler animates the real artwork
with surgical precision instead of guessing coordinates blindly.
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
from .runware_images import GeneratedShotImage

logger = logging.getLogger("shortclipr.image_analyzer")

CAMERA_MODES = {"push_in", "pull_out", "pan_left", "pan_right", "tilt_up", "drift_focus"}
SAFE_ZONES = {"top", "upper_left", "upper_right", "center_top"}
ALLOWED_FX = {
    "sunbeams", "dust_motes", "sparkles", "rain", "snow",
    "vignette", "lens_glow", "heat_shimmer", "callout_highlight",
}
LIGHT_INTENSITIES = {"soft", "medium", "strong"}

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{3,8}$")


def default_visual_analysis(scene: dict[str, Any] | None = None) -> dict[str, Any]:
    """Safe, deterministic fallback choreography if Vision analysis is disabled or fails."""
    scene = scene or {}
    return {
        "status": "fallback",
        "visual_summary": str(scene.get("visual_description") or scene.get("purpose") or "Illustrated scene")[:240],
        "focal_point": {"x": 0.5, "y": 0.42},
        "secondary_focus": {"x": 0.5, "y": 0.52},
        "horizon_y": 0.62,
        "light_source": {"x": 0.25, "y": 0.18, "color": "#ffe8a3", "intensity": "soft"},
        "dominant_palette": ["#1a2947", "#38bdf8", "#fbbf24"],
        "safe_overlay_zone": "top",
        "recommended_camera": "push_in",
        "recommended_fx": ["dust_motes", "vignette"],
    }


def _clamp01(value: Any, default: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return round(max(0.05, min(0.95, float(value))), 3)


def validate_visual_analysis(raw: Any, scene: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate and bound Vision LLM JSON output into a safe animation contract."""
    fallback = default_visual_analysis(scene)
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
        "horizon_y": _clamp01(raw.get("horizon_y"), fallback["horizon_y"]),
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
    }


class ShotImageAnalyzer:
    """Analyzes generated Runware shot images using OpenAI Vision (gpt-6-luna)."""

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
                timeout=60.0,
                max_retries=0,
            )
            if settings.OPENAI_API_KEY else None
        )

    async def analyze_image(
        self,
        image: GeneratedShotImage,
        scene: dict[str, Any],
    ) -> dict[str, Any]:
        """Extract focal coordinates, lighting, palette, and motion cues from one image."""
        if not self.enabled or self.client is None:
            return default_visual_analysis(scene)

        encoded = base64.b64encode(image.image_bytes).decode("ascii")
        prompt = f"""
Inspect this generated film frame and extract exact spatial & visual metadata for a 30 FPS 2D motion engine.

SHOT CONTEXT:
- Purpose: {scene.get("purpose", "")}
- Narration beat: {scene.get("narration_beat", "")}
- Intended camera motion: {scene.get("camera_motion", scene.get("camera", ""))}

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
  "recommended_fx": ["sunbeams", "dust_motes"]
}}

RULES:
- All x, y coordinates are normalized 0.0 (left/top) to 1.0 (right/bottom).
- `focal_point` MUST land on the main character's face/eyes or the primary hero subject.
- `light_source` MUST match the actual brightest light/sun/lamp direction in the image.
- `recommended_fx` must contain 1–3 items from {sorted(ALLOWED_FX)} that genuinely fit this scene.
""".strip()

        try:
            req_kwargs: dict[str, Any] = {
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a precise cinematography vision analyzer. Return valid JSON only.",
                    },
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{image.mime_type};base64,{encoded}",
                                    "detail": "low",
                                },
                            },
                        ],
                    },
                ],
                "response_format": {"type": "json_object"},
                "max_completion_tokens": 600,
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
                return default_visual_analysis(scene)
            parsed = json.loads(raw)
            validated = validate_visual_analysis(parsed, scene)
            logger.info(
                "image_analyzer.analyzed",
                extra={
                    "shot_index": image.shot_index,
                    "focal_point": validated["focal_point"],
                    "camera": validated["recommended_camera"],
                    "fx": validated["recommended_fx"],
                },
            )
            return validated
        except Exception as exc:
            logger.warning(
                "image_analyzer.fallback",
                extra={"shot_index": image.shot_index, "error": str(exc)[:300]},
            )
            return default_visual_analysis(scene)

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
