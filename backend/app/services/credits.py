from .video_formats import ALL_ALLOWED_CLIP_TYPES
from ..animation_director import CLIP_TYPE as DIRECTOR_CLIP_TYPE


SUPPORTED_CLIP_TYPES = set(ALL_ALLOWED_CLIP_TYPES) | {"Parallax Studio", DIRECTOR_CLIP_TYPE}


def estimate_credits(clip_type: str, duration_seconds: int, visual_style: str) -> int:
    if clip_type not in SUPPORTED_CLIP_TYPES:
        raise ValueError(f"Unsupported clip type: {clip_type}")
    return duration_seconds
