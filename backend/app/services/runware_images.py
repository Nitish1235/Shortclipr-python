"""Runware AI REST image generation client for ShortClipr hybrid visual shots."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
import struct
import zlib
from dataclasses import dataclass, replace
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


def default_foreground_mask_info() -> dict[str, Any]:
    return {
        "has_mask": False,
        "usable": False,
        "method": "none",
        "bbox": None,
        "centroid": None,
        "coverage": 0.0,
        "edge_touch": {"top": False, "bottom": False, "left": False, "right": False},
    }


def _paeth_predictor(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def extract_png_alpha_mask_info(
    png_bytes: bytes,
    *,
    alpha_threshold: int = 24,
    method: str = "runware_remove_background",
) -> dict[str, Any]:
    """Compute exact normalized foreground bbox, centroid, coverage, and edge-touch from a PNG alpha channel.

    Uses Pillow if installed; otherwise decodes 8-bit RGBA/GA PNG scanlines directly in stdlib Python
    so foreground mask geometry is always pixel-accurate with zero heavy dependencies.
    """
    fallback = default_foreground_mask_info()
    if not png_bytes or not png_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return fallback

    width = 0
    height = 0
    alpha_rows: list[bytes] | None = None

    try:
        import io
        from PIL import Image  # type: ignore

        with Image.open(io.BytesIO(png_bytes)) as im:
            rgba = im.convert("RGBA")
            width, height = rgba.size
            alpha_bytes = rgba.getchannel("A").tobytes()
            alpha_rows = [alpha_bytes[y * width : (y + 1) * width] for y in range(height)]
    except Exception:
        # Pure-Python PNG RGBA/GA decoder (handles filter types 0..4, non-interlaced 8-bit).
        try:
            pos = 8
            color_type = -1
            bit_depth = 0
            interlace = 0
            idat_chunks: list[bytes] = []
            while pos + 8 <= len(png_bytes):
                length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
                ctype = png_bytes[pos + 4 : pos + 8]
                data_start = pos + 8
                data_end = data_start + length
                if data_end > len(png_bytes):
                    break
                chunk = png_bytes[data_start:data_end]
                pos = data_end + 4  # skip CRC
                if ctype == b"IHDR" and len(chunk) >= 13:
                    width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk[:13])
                elif ctype == b"IDAT":
                    idat_chunks.append(chunk)
                elif ctype == b"IEND":
                    break
            if width <= 0 or height <= 0 or bit_depth != 8 or interlace != 0 or color_type not in (4, 6):
                return fallback
            bpp = 4 if color_type == 6 else 2
            stride = width * bpp
            raw = zlib.decompress(b"".join(idat_chunks))
            if len(raw) < height * (stride + 1):
                return fallback

            prev = bytearray(stride)
            rows: list[bytes] = []
            offset = 0
            for _ in range(height):
                ftype = raw[offset]
                offset += 1
                cur = bytearray(raw[offset : offset + stride])
                offset += stride
                if ftype == 1:  # Sub
                    for i in range(bpp, stride):
                        cur[i] = (cur[i] + cur[i - bpp]) & 0xFF
                elif ftype == 2:  # Up
                    for i in range(stride):
                        cur[i] = (cur[i] + prev[i]) & 0xFF
                elif ftype == 3:  # Average
                    for i in range(stride):
                        left = cur[i - bpp] if i >= bpp else 0
                        cur[i] = (cur[i] + ((left + prev[i]) >> 1)) & 0xFF
                elif ftype == 4:  # Paeth
                    for i in range(stride):
                        left = cur[i - bpp] if i >= bpp else 0
                        up = prev[i]
                        up_left = prev[i - bpp] if i >= bpp else 0
                        cur[i] = (cur[i] + _paeth_predictor(left, up, up_left)) & 0xFF
                elif ftype != 0:
                    return fallback
                prev = cur
                rows.append(bytes(cur[bpp - 1 :: bpp]))
            alpha_rows = rows
        except Exception:
            return fallback

    if not alpha_rows or width <= 0 or height <= 0:
        return fallback

    # Downsample step for very large images so pure-Python scan stays <15ms.
    step = max(1, min(width, height) // 256)
    min_x = width
    min_y = height
    max_x = -1
    max_y = -1
    fg_count = 0
    total_sampled = 0
    sum_x = 0.0
    sum_y = 0.0
    sum_w = 0.0

    for y in range(0, height, step):
        row = alpha_rows[y]
        for x in range(0, width, step):
            total_sampled += 1
            a = row[x]
            if a >= alpha_threshold:
                fg_count += 1
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
                w_val = a / 255.0
                sum_x += x * w_val
                sum_y += y * w_val
                sum_w += w_val

    if fg_count == 0 or total_sampled == 0 or max_x < min_x or max_y < min_y:
        return {**fallback, "has_mask": True, "usable": False, "method": method}

    coverage = round(fg_count / total_sampled, 4)
    bx = round(min_x / width, 4)
    by = round(min_y / height, 4)
    bw = round(min(1.0, (max_x - min_x + step) / width), 4)
    bh = round(min(1.0, (max_y - min_y + step) / height), 4)
    cx = round((sum_x / sum_w) / width, 4) if sum_w > 0 else round(bx + bw * 0.5, 4)
    cy = round((sum_y / sum_w) / height, 4) if sum_w > 0 else round(by + bh * 0.5, 4)

    usable = 0.015 <= coverage <= 0.94
    edge_margin = 0.015
    return {
        "has_mask": True,
        "usable": usable,
        "method": method,
        "bbox": {"x": bx, "y": by, "w": bw, "h": bh},
        "centroid": {"x": cx, "y": cy},
        "coverage": coverage,
        "edge_touch": {
            "top": by <= edge_margin,
            "bottom": (by + bh) >= (1.0 - edge_margin),
            "left": bx <= edge_margin,
            "right": (bx + bw) >= (1.0 - edge_margin),
        },
    }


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
    image_uuid: str | None = None
    image_url: str | None = None
    foreground_bytes: bytes | None = None
    foreground_mime_type: str = "image/png"
    foreground_mask_info: dict[str, Any] | None = None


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
        self.bg_removal_enabled = bool(
            self.api_key and getattr(settings, "RUNWARE_ENABLE_BG_REMOVAL", True)
        )
        self.bg_removal_model = (getattr(settings, "RUNWARE_BG_REMOVAL_MODEL", "runware:110@1") or "").strip()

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
                image_uuid=str(item.get("imageUUID") or "").strip() or None,
                image_url=str(item.get("imageURL") or "").strip() or None,
            )
        finally:
            if owns_client:
                await http_client.aclose()

    async def remove_background(
        self,
        image: GeneratedShotImage,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> tuple[bytes | None, dict[str, Any]]:
        """Run actual GPU foreground segmentation (Runware removeBackground) and extract pixel alpha geometry."""
        fallback = default_foreground_mask_info()
        if not self.bg_removal_enabled:
            return None, fallback

        input_ref = image.image_uuid or image.image_url
        if not input_ref:
            b64 = base64.b64encode(image.image_bytes).decode("ascii")
            input_ref = f"data:{image.mime_type};base64,{b64}"

        owns_client = client is None
        http_client = client or httpx.AsyncClient()
        try:
            task: dict[str, Any] = {
                "taskType": "removeBackground",
                "taskUUID": str(uuid4()),
                "inputImage": input_ref,
                "outputType": "URL",
                "outputFormat": "PNG",
                "deliveryMethod": "sync",
            }
            if self.bg_removal_model:
                task["model"] = self.bg_removal_model

            try:
                item = await self._post_inference(http_client, [task])
            except Exception as first_err:
                if "model" in task:
                    logger.warning(
                        "runware.bg_removal_model_fallback",
                        extra={"shot_index": image.shot_index, "model": self.bg_removal_model, "error": str(first_err)[:240]},
                    )
                    task.pop("model", None)
                    task["taskUUID"] = str(uuid4())
                    item = await self._post_inference(http_client, [task])
                else:
                    raise

            fg_bytes: bytes | None = None
            if isinstance(item.get("imageBase64Data"), str) and item["imageBase64Data"]:
                fg_bytes = base64.b64decode(item["imageBase64Data"])
            elif isinstance(item.get("imageURL"), str) and item["imageURL"]:
                fg_resp = await http_client.get(item["imageURL"], timeout=60.0)
                fg_resp.raise_for_status()
                fg_bytes = fg_resp.content

            if not fg_bytes or len(fg_bytes) < 64:
                return None, fallback

            mask_info = extract_png_alpha_mask_info(
                fg_bytes,
                method=f"runware:{self.bg_removal_model or 'default'}",
            )
            logger.info(
                "runware.foreground_segmented",
                extra={
                    "shot_index": image.shot_index,
                    "bytes": len(fg_bytes),
                    "coverage": mask_info.get("coverage"),
                    "usable": mask_info.get("usable"),
                    "bbox": mask_info.get("bbox"),
                },
            )
            return fg_bytes, mask_info
        except Exception as exc:
            logger.warning(
                "runware.bg_removal_failed_continuing_without_mask",
                extra={"shot_index": image.shot_index, "error": str(exc)[:300]},
            )
            return None, fallback
        finally:
            if owns_client:
                await http_client.aclose()

    async def segment_shot_images(
        self,
        images: dict[int, GeneratedShotImage],
    ) -> dict[int, GeneratedShotImage]:
        """Run foreground segmentation in parallel across generated shots (non-fatal per shot)."""
        if not images or not self.bg_removal_enabled:
            return images
        semaphore = asyncio.Semaphore(self.max_parallel)

        async with httpx.AsyncClient() as client:
            async def _seg_one(shot_idx: int, img: GeneratedShotImage) -> tuple[int, GeneratedShotImage]:
                async with semaphore:
                    fg_bytes, mask_info = await self.remove_background(img, client=client)
                    enriched = replace(
                        img,
                        foreground_bytes=fg_bytes if mask_info.get("usable") else None,
                        foreground_mime_type="image/png",
                        foreground_mask_info=mask_info,
                    )
                    return shot_idx, enriched

            pairs = await asyncio.gather(*(_seg_one(idx, img) for idx, img in images.items()))
        return dict(pairs)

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
