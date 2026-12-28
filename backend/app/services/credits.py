from .video_formats import ALL_ALLOWED_CLIP_TYPES


SUPPORTED_CLIP_TYPES = set(ALL_ALLOWED_CLIP_TYPES) | {"Parallax Studio"}


def estimate_credits(clip_type: str, duration_seconds: int, visual_style: str) -> int:
    if clip_type not in SUPPORTED_CLIP_TYPES:
        raise ValueError(f"Unsupported clip type: {clip_type}")
    return duration_seconds
