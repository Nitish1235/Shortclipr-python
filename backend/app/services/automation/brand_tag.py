"""Composite the reusable 2D ShortClipr brand tag onto automation exports."""

from __future__ import annotations

import os
from pathlib import Path

from ..quality import QualityError, run
from .constants import (
    BRAND_TAG_APPEAR_AT,
    BRAND_TAG_DISAPPEAR_AT,
    BRAND_TAG_TEXT,
    BRAND_TAG_VISIBLE_SECONDS,
    BRAND_TAG_WIDTH_PX,
    BRAND_TAG_Y_RATIO,
)

ASSET_PATH = Path(__file__).resolve().parents[3] / "assets" / "brand-tag-shortclipr.png"


def brand_tag_window() -> dict[str, float]:
    return {
        "hidden_until": BRAND_TAG_APPEAR_AT,
        "appear_at": BRAND_TAG_APPEAR_AT,
        "visible_seconds": BRAND_TAG_VISIBLE_SECONDS,
        "disappear_at": BRAND_TAG_DISAPPEAR_AT,
        "y_ratio": BRAND_TAG_Y_RATIO,
        "width_px": BRAND_TAG_WIDTH_PX,
        "text": BRAND_TAG_TEXT,
    }


def overlay_filter() -> str:
    appear = BRAND_TAG_APPEAR_AT
    disappear = BRAND_TAG_DISAPPEAR_AT
    fade = 0.35
    fade_out_start = disappear - fade
    y = f"H*{BRAND_TAG_Y_RATIO}"
    return (
        f"[1:v]scale={BRAND_TAG_WIDTH_PX}:-1,format=rgba,fade=t=in:st={appear}:d={fade}:alpha=1,"
        f"fade=t=out:st={fade_out_start}:d={fade}:alpha=1[tag];"
        f"[0:v][tag]overlay=(W-w)/2:{y}:enable='between(t,{appear},{disappear})':shortest=1"
    )


async def apply_brand_tag(video_path: Path, asset_path: Path | None = None) -> dict:
    source = asset_path or ASSET_PATH
    if not source.is_file():
        raise QualityError("Brand tag asset is missing")
    if not video_path.is_file():
        raise QualityError("Video is missing for brand tag compositing")
    ffmpeg = os.getenv("FFMPEG_PATH", "ffmpeg")
    tagged = video_path.with_name(f"{video_path.stem}.brand.mp4")
    try:
        await run(
            ffmpeg, "-y", "-v", "error",
            "-i", str(video_path),
            "-loop", "1",
            "-i", str(source),
            "-filter_complex", overlay_filter(),
            "-shortest",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-c:a", "copy",
            "-movflags", "+faststart",
            str(tagged),
            timeout=180,
        )
        if not tagged.is_file() or tagged.stat().st_size == 0:
            raise QualityError("Brand tag compositing produced no output")
        os.replace(tagged, video_path)
        return brand_tag_window()
    finally:
        tagged.unlink(missing_ok=True)
