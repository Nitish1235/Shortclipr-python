"""Deterministic visual-direction resolution for new and legacy projects.

Public UI labels are separate from renderer style IDs so the UI can evolve
without changing persisted project records or old animation artifacts.
"""
from __future__ import annotations

from typing import Any

# UI choices resolve to dedicated art systems where implemented; other choices retain legacy mappings.
UI_STYLE_ALIASES: dict[str, str | None] = {
    "AI Auto": None,
    # 16 Signature Visual Cinema Styles
    "Editorial 2D Cinema": "cinematic-editorial",
    "Expressive Sketch / Comic-Plus": "comic",
    "Tactile Layered Paper Diorama": "layered-paper",
    "Isometric Miniature Cinema": "isometric-technical",
    "Graphic Novel Cinema": "comic",
    "Atmospheric 2.5D Illustration": "cinematic-editorial",
    "Kinetic Editorial Motion": "risograph",
    "Cinematic Blueprint / Technical Drafting": "blueprint",
    "Generative Art Cinema": "cinematic-editorial",
    "Retro Risograph / Print Studio": "risograph",
    "Vintage Scientific Engraving": "engraving",
    "Watercolor Storybook": "paper-cutout",
    "Shadow Theatre": "layered-paper",
    "Cinematic Pixel Art": "pixel-art",
    "Retro-Futurist Illustration": "70s-poster",
    "Neon Noir Motion Cinema": "70s-poster",
    # Legacy UI labels kept for backward compatibility
    "Editorial": "cinematic-editorial",
    "Cinematic": "70s-poster",
    "Diagrammatic": "isometric-technical",
    "Paper craft": "layered-paper",
    "Stickman Sketch": "comic",
    "Character Story": "cinematic-editorial",
    "Inside-Look Cutaway": "cinematic-editorial",
    "Whiteboard Draw-Along": "line",
    "Map & Territory Doc": "cinematic-editorial",
    "Dark Noir & Mystery": "70s-poster",
    "Data, Money & Scale": "risograph",
    "Paper-Cutout Fable": "layered-paper",
    "Tech & Blueprint System": "isometric-technical",
}

LEGACY_STYLE_IDS = frozenset({
    "paper-cutout", "risograph", "comic", "70s-poster",
    "engraving", "blueprint", "line", "pixel-art",
})

SUPPORTED_STYLE_IDS = LEGACY_STYLE_IDS | frozenset({"cinematic-editorial", "isometric-technical", "layered-paper"})

SUPPORTED_CAPTION_STYLES = frozenset({
    "off",
    "hormozi_gold",
    "pill_lime",
    "neon_cyan",
    "karaoke_coral",
    "typewriter_noir",
    "bounce_multi",
})
DEFAULT_CAPTION_STYLE = "hormozi_gold"


def strip_caption_suffix(value: Any) -> str:
    """Strip any `|captions:<style_id>` tag from a stored visual_style value."""
    if not isinstance(value, str):
        return ""
    base, *_ = value.split("|captions:", 1)
    return base.strip()


def extract_caption_style(value: Any, fallback: str = DEFAULT_CAPTION_STYLE) -> str:
    """Extract a validated caption style ID from a `visual_style` string or explicit ID."""
    if not isinstance(value, str) or not value.strip():
        return fallback
    raw = value.strip()
    if "|captions:" in raw:
        _, tag = raw.split("|captions:", 1)
        candidate = tag.strip().lower()
        if candidate in SUPPORTED_CAPTION_STYLES:
            return candidate
    lowered = raw.lower()
    if lowered in SUPPORTED_CAPTION_STYLES:
        return lowered
    return fallback


def resolve_visual_style(value: Any) -> str | None:
    """Resolve a stored UI label or legacy style ID to a renderer style ID."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Project visual_style must be a non-empty string")
    normalized = strip_caption_suffix(value)
    if normalized in UI_STYLE_ALIASES:
        return UI_STYLE_ALIASES[normalized]
    if normalized in SUPPORTED_STYLE_IDS:
        return normalized
    raise ValueError(f"Unsupported visual direction: {normalized}")


def apply_visual_direction(visual_bible: dict[str, Any], requested: str | None) -> dict[str, Any]:
    """Enforce an explicit user choice after model output has been validated."""
    if requested is not None:
        visual_bible["style_id"] = requested
    return visual_bible
