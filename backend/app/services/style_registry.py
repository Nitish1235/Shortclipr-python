"""Deterministic visual-direction resolution for new and legacy projects.

Public UI labels are separate from renderer style IDs so the UI can evolve
without changing persisted project records or old animation artifacts.
"""
from __future__ import annotations

from typing import Any

# UI choices resolve to dedicated art systems where implemented; other choices retain legacy mappings.
UI_STYLE_ALIASES: dict[str, str | None] = {
    "AI Auto": None,
    # 13 Comic & Cartoon 2D Animation Styles
    "Grotesque / Gross-out Cartoon": "comic",
    "Tex Avery / Wild Take Cartoon": "comic",
    "Modern Expressive Cartoon": "comic",
    "Angular / Chaotic Cartoon": "comic",
    "Deadpan-to-Chaotic Comedy": "comic",
    "Elastic Comedy Cartoon": "comic",
    "Rubber Hose Animation": "comic",
    "Surreal Absurdist Comedy": "comic",
    "Bold Graphic Cartoon": "comic",
    "Horror-Comedy Cartoon": "comic",
    "Dark Slapstick Cartoon": "comic",
    "Wacky / Rubber-Faced Cartoon": "comic",
    "Modern Digital / Fantasy Cartoon": "comic",
    # 40 Anime, Characters & More Styles (14-53)
    "Retro 80s Anime": "cinematic-editorial",
    "Shonen Action Anime": "comic",
    "Shoujo / Romantic Anime": "cinematic-editorial",
    "Chibi Animation": "comic",
    "Black-and-White Manga": "line",
    "Watercolor Anime": "paper-cutout",
    "Dark Seinen Anime": "70s-poster",
    "UPA / Mid-Century Modern": "risograph",
    "Fleischer-Era Vintage Cartoon": "comic",
    "60s Saturday Morning Cartoon": "comic",
    "Psychedelic Cartoon": "70s-poster",
    "90s TV Cartoon": "comic",
    "Silent-Era Monochrome Cartoon": "line",
    "Pop Art Comic": "comic",
    "Graphic Novel": "comic",
    "Ligne Claire / Clear Line": "comic",
    "Noir Comic": "70s-poster",
    "Risograph Print Animation": "risograph",
    "Woodcut / Linocut": "engraving",
    "Newspaper Comic Strip": "line",
    "Gouache Painting Animation": "cinematic-editorial",
    "Chalk / Pastel Animation": "paper-cutout",
    "Ink Wash Animation": "engraving",
    "Storybook Illustration": "paper-cutout",
    "Art Nouveau Animation": "cinematic-editorial",
    "Folk Art Animation": "layered-paper",
    "Pencil Sketch Animation": "line",
    "Paper Cutout Animation": "layered-paper",
    "Silhouette / Shadow Puppet": "layered-paper",
    "Mixed-Media Collage": "layered-paper",
    "Rotoscope Animation": "cinematic-editorial",
    "Pixel Art Animation": "pixel-art",
    "Doodle / Scribble Animation": "line",
    "Pop-Up Book Animation": "layered-paper",
    "Lineless Cartoon": "cinematic-editorial",
    "Isometric Cartoon": "isometric-technical",
    "Cel-Shaded Animation": "cinematic-editorial",
    "2.5D Parallax Animation": "cinematic-editorial",
    "Abstract Motion Graphics": "risograph",
    "Stick-Figure Animation": "line",
    # 10 Educational & Explainer Styles
    "Animated Vector Explainer": "cinematic-editorial",
    "Data, Money & Infographics": "risograph",
    "Dark Keynote Motion": "70s-poster",
    "Technical Blueprint & Systems": "blueprint",
    "Animated Maps & Geography": "cinematic-editorial",
    "Space & Cosmic Scale": "70s-poster",
    "Visual Quiz & Brain Teaser": "risograph",
    "Sports & Tactical Breakdown": "blueprint",
    # 10 Documentary, History & Mystery Styles
    "Archival Parchment History": "engraving",
    "Engraved Science & Archive": "engraving",
    "Cyberpunk & Neon Sci-Fi": "70s-poster",
    "Creeping Horror & Dread": "70s-poster",
    "Unsolved Mystery & True Crime": "70s-poster",
    "Myth, Folklore & Fable": "paper-cutout",
    "Cut-Paper Documentary": "layered-paper",
    "What-If Science Simulation": "cinematic-editorial",
    "Architecture & City Evolution": "isometric-technical",
    "News & Event Recap": "risograph",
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


SUPPORTED_STYLE_MODIFIERS: dict[str, frozenset[str]] = {
    "expr": frozenset({"auto", "shock", "rage", "panic", "laughing", "deadpan"}),
    "move": frozenset({"auto", "squash_stretch", "smear", "wild_take", "rubber_bounce"}),
    "bg": frozenset({"auto", "radial_burst", "speed_lines", "comic_panels", "vibrant_gradient"}),
    "tone": frozenset({"auto", "absurd", "dark", "slapstick", "surreal"}),
}


def strip_caption_suffix(value: Any) -> str:
    """Strip any `|captions:...` or `|expr:...` modifier tags from a stored visual_style value."""
    if not isinstance(value, str):
        return ""
    base, *_ = value.split("|", 1)
    return base.strip()


def extract_caption_style(value: Any, fallback: str = DEFAULT_CAPTION_STYLE) -> str:
    """Extract a validated caption style ID from a `visual_style` string or explicit ID."""
    if not isinstance(value, str) or not value.strip():
        return fallback
    raw = value.strip()
    for part in raw.split("|")[1:]:
        if part.startswith("captions:"):
            candidate = part.split(":", 1)[1].strip().lower()
            if candidate in SUPPORTED_CAPTION_STYLES:
                return candidate
    lowered = raw.lower()
    if lowered in SUPPORTED_CAPTION_STYLES:
        return lowered
    return fallback


def extract_style_modifiers(value: Any) -> dict[str, str]:
    """Extract optional composable style controls (`expr`, `move`, `bg`, `tone`) from visual_style."""
    result: dict[str, str] = {}
    if not isinstance(value, str) or "|" not in value:
        return result
    for part in value.split("|")[1:]:
        if ":" not in part:
            continue
        key, val = part.split(":", 1)
        k = key.strip().lower()
        v = val.strip().lower()
        allowed = SUPPORTED_STYLE_MODIFIERS.get(k)
        if allowed and v in allowed and v != "auto":
            result[k] = v
    return result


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
