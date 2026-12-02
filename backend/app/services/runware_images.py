"""Runware AI REST image generation client for ShortClipr hybrid visual shots."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import httpx

from ..core.config import Settings

logger = logging.getLogger("shortclipr.runware")

# Runware FLUX/SDXL models require dimensions divisible by 64.
ASPECT_IMAGE_DIMENSIONS: dict[str, tuple[int, int]] = {
    "9:16": (768, 1344),
    "1:1": (1024, 1024),
    "16:9": (1344, 768),
}

DEFAULT_NEGATIVE_PROMPT = (
    "text, watermark, logo, subtitle, caption, signature, border, frame, "
    "split screen, collage, blurry, low quality, deformed, distorted face"
)


@dataclass(frozen=True)
class GeneratedShotImage:
    shot_index: int
    image_bytes: bytes
    mime_type: str
    extension: str
    width: int
    height: int
    prompt: str
    model: str
    seed: int | None = None


class RunwareImageGenerator:
    """Generates full-bleed per-shot illustrations via Runware's REST API."""

    def __init__(self, settings: Settings):
        self.api_key = (settings.RUNWARE_API_KEY or "").strip()
        self.api_url = (settings.RUNWARE_API_URL or "https://api.runware.ai/v1").rstrip("/")
        self.model = (settings.RUNWARE_IMAGE_MODEL or "runware:400@6").strip()
        self.enabled = bool(self.api_key and getattr(settings, "RUNWARE_ENABLE_IMAGE_GEN", True))
        self.steps = max(1, min(50, int(getattr(settings, "RUNWARE_IMAGE_STEPS", 4))))
        self.cfg_scale = float(getattr(settings, "RUNWARE_CFG_SCALE", 1.0))
        self.max_parallel = max(1, min(8, int(getattr(settings, "RUNWARE_MAX_PARALLEL_IMAGES", 4))))

    @staticmethod
    def dimensions_for_aspect(aspect_ratio: str) -> tuple[int, int]:
        return ASPECT_IMAGE_DIMENSIONS.get(aspect_ratio, (768, 1344))

    @staticmethod
    def _film_base_seed(plan: dict[str, Any]) -> int:
        key = f"{plan.get('title', '')}|{plan.get('core_premise', '')}"
        digest = hashlib.sha256(key.encode("utf-8", errors="ignore")).digest()
        return (int.from_bytes(digest[:4], "big") % 900_000_000) + 100_000

    @staticmethod
    def build_shot_prompt(
        scene: dict[str, Any],
        plan: dict[str, Any],
        aspect_ratio: str,
    ) -> str:
        """Assemble a FLUX.2 natural-prose visual-graphy prompt (positive framing, no tag salad)."""
        shot_prompt = str(scene.get("image_prompt") or "").strip()
        if not shot_prompt:
            shot_prompt = str(scene.get("visual_description") or scene.get("purpose") or "").strip()

        style_prefix = str(plan.get("image_style_prefix") or "").strip()
        if not style_prefix:
            bible = plan.get("visual_bible") if isinstance(plan.get("visual_bible"), dict) else {}
            style_notes = str(bible.get("style_notes") or "").strip()
            vd = bible.get("visual_direction") if isinstance(bible.get("visual_direction"), dict) else {}
            mood = str(vd.get("lighting_mood") or "").strip()
            style_prefix = ", ".join(part for part in (style_notes[:260], mood[:100]) if part)

        # FLUX.2 [klein] uses a T5 encoder with no negative prompt channel; describe the desired
        # positive visual state directly (avoid "no text / no watermark" which can backfire).
        framing_hint = (
            "Vertical 9:16 full-bleed animation film keyframe with the primary subject and face composed in the "
            "upper-middle frame, clear foreground-midground-background separation, uncluttered visual breathing room "
            "in the lower third, and clean unbranded surfaces."
            if aspect_ratio == "9:16"
            else "Full-bleed cinematic animation film keyframe with strong focal hierarchy, clear "
            "foreground-midground-background depth, and clean unbranded surfaces."
        )

        # Word order matters in FLUX.2: visual style/medium first, then concrete scene prose, then framing.
        parts = [p.rstrip(". ") for p in (style_prefix, shot_prompt, framing_hint) if p and p.strip()]
        return ". ".join(parts)[:2200]

    async def _post_inference(
        self,
        client: httpx.AsyncClient,
        payload: list[dict[str, Any]],
    ) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                response = await client.post(self.api_url, json=payload, headers=headers, timeout=90.0)
                if response.status_code in {429, 500, 502, 503, 504} and attempt == 0:
                    await asyncio.sleep(1.5)
                    continue
                response.raise_for_status()
                body = response.json()
                if isinstance(body, dict) and body.get("errors"):
                    raise RuntimeError(f"Runware API error: {body['errors']}")
                items = body.get("data") if isinstance(body, dict) else body
                if not isinstance(items, list) or not items or not isinstance(items[0], dict):
                    raise RuntimeError("Runware API returned no image inference result")
                return items[0]
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                last_error = exc
                if attempt == 0:
                    await asyncio.sleep(1.5)
                    continue
                raise RuntimeError(f"Runware image inference failed: {exc}") from exc
        raise RuntimeError(f"Runware image inference failed: {last_error}")

    async def generate_image(
        self,
        *,
        shot_index: int,
        prompt: str,
        aspect_ratio: str,
        seed: int | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> GeneratedShotImage:
        if not self.enabled:
            raise RuntimeError("RUNWARE_API_KEY is not configured or image generation is disabled")

        width, height = self.dimensions_for_aspect(aspect_ratio)
        task: dict[str, Any] = {
            "taskType": "imageInference",
            "taskUUID": str(uuid4()),
            "model": self.model,
            "positivePrompt": prompt,
            "width": width,
            "height": height,
            "numberResults": 1,
            "outputType": "URL",
            "outputFormat": "JPG",
            "steps": self.steps,
            "CFGScale": self.cfg_scale,
            "deliveryMethod": "sync",
        }
        if seed is not None:
            task["seed"] = int(seed)
        # FLUX / FLUX.2 Klein models do not use negativePrompt; omit for those AIR IDs.
        is_flux = (
            "flux" in self.model.lower()
            or self.model.startswith(("runware:100@", "runware:101@", "runware:400@"))
        )
        if not is_flux:
            task["negativePrompt"] = DEFAULT_NEGATIVE_PROMPT

        owns_client = client is None
        http_client = client or httpx.AsyncClient()
        try:
            item = await self._post_inference(http_client, [task])
            image_bytes: bytes | None = None
            if isinstance(item.get("imageBase64Data"), str) and item["imageBase64Data"]:
                image_bytes = base64.b64decode(item["imageBase64Data"])
            elif isinstance(item.get("imageURL"), str) and item["imageURL"]:
                img_resp = await http_client.get(item["imageURL"], timeout=60.0)
                img_resp.raise_for_status()
                image_bytes = img_resp.content
            if not image_bytes or len(image_bytes) < 512:
                raise RuntimeError(f"Runware returned empty or invalid image for shot {shot_index}")

            mime_type = "image/jpeg"
            extension = ".jpg"
            if image_bytes.startswith(b"\x89PNG"):
                mime_type = "image/png"
                extension = ".png"
            elif image_bytes[:4] == b"RIFF" and image_bytes[8:12] == b"WEBP":
                mime_type = "image/webp"
                extension = ".webp"

            logger.info(
                "runware.image_generated",
                extra={
                    "shot_index": shot_index,
                    "model": self.model,
                    "width": width,
                    "height": height,
                    "bytes": len(image_bytes),
                    "seed": item.get("seed", seed),
                },
            )
            return GeneratedShotImage(
                shot_index=shot_index,
                image_bytes=image_bytes,
                mime_type=mime_type,
                extension=extension,
                width=width,
                height=height,
                prompt=prompt,
                model=self.model,
                seed=item.get("seed", seed),
            )
        finally:
            if owns_client:
                await http_client.aclose()

    async def generate_shot_images(
        self,
        plan: dict[str, Any],
        aspect_ratio: str,
    ) -> dict[int, GeneratedShotImage]:
        """Generate images in parallel for all hybrid shots marked visual_mode='image'."""
        if not self.enabled:
            return {}
        scenes = plan.get("scenes") if isinstance(plan.get("scenes"), list) else []
        image_scenes = [
            scene for scene in scenes
            if isinstance(scene, dict) and str(scene.get("visual_mode") or "coded").lower() == "image"
        ]
        if not image_scenes:
            return {}

        base_seed = self._film_base_seed(plan)
        semaphore = asyncio.Semaphore(self.max_parallel)

        async with httpx.AsyncClient() as client:
            async def _gen_one(scene: dict[str, Any]) -> GeneratedShotImage | None:
                idx = int(scene["index"])
                prompt = self.build_shot_prompt(scene, plan, aspect_ratio)
                async with semaphore:
                    try:
                        return await self.generate_image(
                            shot_index=idx,
                            prompt=prompt,
                            aspect_ratio=aspect_ratio,
                            seed=base_seed + idx,
                            client=client,
                        )
                    except Exception as exc:
                        # If one shot image fails, log and let that shot fall back cleanly to coded Canvas 2D.
                        logger.warning(
                            "runware.shot_image_failed_fallback_to_coded",
                            extra={"shot_index": idx, "error": str(exc)[:400]},
                        )
                        return None

            results = await asyncio.gather(*(_gen_one(scene) for scene in image_scenes))

        return {item.shot_index: item for item in results if item is not None}
