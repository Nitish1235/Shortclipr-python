"""Self-Generating Visual Cinema Style Registry (16 signature styles + AI Auto).

Each style defines ONLY its artistic craft medium & Canvas 2D procedural grammar.
Colors, lighting, time of day, environments, characters, and objects are NEVER
hardcoded here — DeepSeek derives them 100% from the user's topic at runtime.
"""
from __future__ import annotations

import re
from typing import Any

VIDEO_FORMAT_NAMES: tuple[str, ...] = (
    "AI Auto",
    "Editorial 2D Cinema",
    "Expressive Sketch / Comic-Plus",
    "Tactile Layered Paper Diorama",
    "Isometric Miniature Cinema",
    "Graphic Novel Cinema",
    "Atmospheric 2.5D Illustration",
    "Kinetic Editorial Motion",
    "Cinematic Blueprint / Technical Drafting",
    "Generative Art Cinema",
    "Retro Risograph / Print Studio",
    "Vintage Scientific Engraving",
    "Watercolor Storybook",
    "Shadow Theatre",
    "Cinematic Pixel Art",
    "Retro-Futurist Illustration",
    "Neon Noir Motion Cinema",
)

LEGACY_CLIP_TYPE_NAMES: tuple[str, ...] = (
    "Stickman Sketch",
    "Character Story",
    "Inside-Look Cutaway",
    "Whiteboard Draw-Along",
    "Map & Territory Doc",
    "Dark Noir & Mystery",
    "Data, Money & Scale",
    "Paper-Cutout Fable",
    "Tech & Blueprint System",
    "Animated explainer",
    "Comparisons & visual facts",
    "Historical story",
    "Maps & geography",
    "Space & scale journey",
    "What-if simulation",
    "Myth-busting experiment",
    "News & event recap",
    "Character comedy",
    "Mini story or fable",
    "Mystery & suspense",
    "Horror short",
    "Animated conversation",
    "Quiz & visual puzzle",
    "Sports tactics",
    "Architecture transformation",
)

ALL_ALLOWED_CLIP_TYPES: frozenset[str] = frozenset(VIDEO_FORMAT_NAMES + LEGACY_CLIP_TYPE_NAMES)


VIDEO_FORMAT_PROFILES: dict[str, dict[str, Any]] = {
    "ai_auto": {
        "id": "ai_auto",
        "name": "✦ AI Auto Director",
        "department": "learn",
        "style_id": "ai-auto",
        "aesthetic_direction": (
            "AI Auto Director: analyzes {{brief}} and autonomously selects the single best visual cinema style "
            "from the 16 signature craft styles, inventing 100% topic-native colors, lighting, objects, and "
            "multi-plane worlds with zero forced palette or mood."
        ),
        "ai_auto": True,
    },
    "editorial_2d_cinema": {
        "id": "editorial_2d_cinema",
        "name": "Editorial 2D Cinema",
        "department": "learn",
        "style_id": "cinematic-editorial",
        "aesthetic_direction": (
            "Editorial 2D Cinema (Kurzgesagt / TED-Ed craft): bold, crisp vector silhouettes with soft volumetric "
            "shading, clean inner highlights, multi-plane parallax worlds, and fluid scale-shifting cinematography. "
            "Invent 100% topic-native colors, lighting, and surroundings."
        ),
    },
    "expressive_sketch_comic": {
        "id": "expressive_sketch_comic",
        "name": "Expressive Sketch / Comic-Plus",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Expressive Sketch / Comic-Plus: lively hand-drawn ink linework with varied stroke weights, energetic "
            "2-bone IK character acting, expressive faces/hands, snappy comic timing, and selective color washes "
            "for hero props and gags. Derive paper/backdrop tone and palette purely from the topic."
        ),
    },
    "tactile_paper_diorama": {
        "id": "tactile_paper_diorama",
        "name": "Tactile Layered Paper Diorama",
        "department": "story",
        "style_id": "layered-paper",
        "aesthetic_direction": (
            "Tactile Layered Paper Diorama: 4–5 physically separated cut-paper silhouette planes with crisp deckled "
            "edges, consistent soft directional cardstock drop shadows, atmospheric backlighting, and gentle "
            "multi-plane parallax. Derive paper colors and lighting temperature 100% from the topic."
        ),
    },
    "isometric_miniature_cinema": {
        "id": "isometric_miniature_cinema",
        "name": "Isometric Miniature Cinema",
        "department": "learn",
        "style_id": "isometric-technical",
        "aesthetic_direction": (
            "Isometric Miniature Cinema: true 30-degree isometric floating diorama worlds and cutaways with crisp "
            "3-face value shading (top lit, left mid, right shadow), miniature living details, and smooth camera "
            "glides/zooms. Derive all materials, time of day, and colors 100% from the topic."
        ),
    },
    "graphic_novel_cinema": {
        "id": "graphic_novel_cinema",
        "name": "Graphic Novel Cinema",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Graphic Novel Cinema: dramatic sequential comic-book staging with bold ink contours, sculpted deep "
            "shadow shapes, dynamic diagonal compositions, cinematic close-ups, and selective halftone texture. "
            "Derive the color palette and lighting mood purely from the topic's drama."
        ),
    },
    "atmospheric_25d_illustration": {
        "id": "atmospheric_25d_illustration",
        "name": "Atmospheric 2.5D Illustration",
        "department": "story",
        "style_id": "cinematic-editorial",
        "aesthetic_direction": (
            "Atmospheric 2.5D Illustration: lush painterly layered environments with strong aerial/atmospheric "
            "perspective, volumetric sunbeams or mist shafts, soft rim lighting, and drifting foreground/midground "
            "parallax depth. Derive sky, light temperature, and palette 100% from the topic."
        ),
    },
    "kinetic_editorial_motion": {
        "id": "kinetic_editorial_motion",
        "name": "Kinetic Editorial Motion",
        "department": "engage",
        "style_id": "risograph",
        "aesthetic_direction": (
            "Kinetic Editorial Motion (Vox / Swiss modernist craft): bold asymmetric graphic hierarchy, spring-driven "
            "geometric transformations, physical scale comparisons, sweeping motion trajectories, and razor-sharp "
            "visual metaphors. Derive background and accent colors purely from the topic."
        ),
    },
    "cinematic_blueprint_drafting": {
        "id": "cinematic_blueprint_drafting",
        "name": "Cinematic Blueprint / Technical Drafting",
        "department": "learn",
        "style_id": "blueprint",
        "aesthetic_direction": (
            "Cinematic Blueprint / Technical Drafting: precision architectural and mechanical drafting with "
            "exploded-view assemblies, section cutaways, calibrated construction marks, and luminous energy/signal "
            "flows along conduits. Adapt drafting surface tone and highlight colors naturally to the topic."
        ),
    },
    "generative_art_cinema": {
        "id": "generative_art_cinema",
        "name": "Generative Art Cinema",
        "department": "engage",
        "style_id": "cinematic-editorial",
        "aesthetic_direction": (
            "Generative Art Cinema: mesmerizing mathematical flow-fields, harmonic wave ribbons, emergent particle "
            "swarms, and hypnotic procedural geometry synchronized to narration beats using deterministic noise "
            "and additive light blending. Derive color harmony and mood 100% from the topic."
        ),
    },
    "retro_risograph_print": {
        "id": "retro_risograph_print",
        "name": "Retro Risograph / Print Studio",
        "department": "engage",
        "style_id": "risograph",
        "aesthetic_direction": (
            "Retro Risograph / Print Studio: tactile soy-ink printmaking with bold graphic silhouettes, deliberate "
            "2–3px color-plate misregistration, multiply/screen overprint intersections, and restrained halftone "
            "dot grain. Choose 3–4 topic-authentic spot inks and paper tone."
        ),
    },
    "vintage_scientific_engraving": {
        "id": "vintage_scientific_engraving",
        "name": "Vintage Scientific Engraving",
        "department": "learn",
        "style_id": "engraving",
        "aesthetic_direction": (
            "Vintage Scientific Engraving: 19th-century copperplate natural-history etching where tonal volume is "
            "built from clipped directional crosshatching and fine ink contour density, paired with selective "
            "hand-tinted color washes on focal subjects. Derive parchment/ink tones from the topic."
        ),
    },
    "watercolor_storybook": {
        "id": "watercolor_storybook",
        "name": "Watercolor Storybook",
        "department": "story",
        "style_id": "paper-cutout",
        "aesthetic_direction": (
            "Watercolor Storybook: delicate layered translucent pigment washes composited with multiply blending, "
            "organic perturbed edges that pool naturally like wet paint on textured paper, and expressive fine "
            "ink/brush accents. Derive every wash color and daylight/twilight mood 100% from the topic."
        ),
    },
    "shadow_theatre": {
        "id": "shadow_theatre",
        "name": "Shadow Theatre",
        "department": "story",
        "style_id": "layered-paper",
        "aesthetic_direction": (
            "Shadow Theatre: theatrical backlit screen storytelling featuring crisp articulated 2-bone IK dark "
            "silhouettes, ornate cutout scenery layers, luminous rim highlights, and glowing atmospheric smoke "
            "or embers behind the screen. Derive the backlit screen hue and mood 100% from the topic."
        ),
    },
    "cinematic_pixel_art": {
        "id": "cinematic_pixel_art",
        "name": "Cinematic Pixel Art",
        "department": "engage",
        "style_id": "pixel-art",
        "aesthetic_direction": (
            "Cinematic Pixel Art: high-craft 16-bit/32-bit pixel cinema built strictly on a crisp integer-snapped "
            "virtual pixel grid with intentional pixel clusters, discrete 3–4 step color ramps, parallax pixel "
            "layers, and zero blurry anti-aliased gradients. Derive the pixel palette 100% from the topic."
        ),
    },
    "retro_futurist_illustration": {
        "id": "retro_futurist_illustration",
        "name": "Retro-Futurist Illustration",
        "department": "story",
        "style_id": "70s-poster",
        "aesthetic_direction": (
            "Retro-Futurist Illustration: 1970s Syd Mead / space-age gouache poster craft with sweeping aerodynamic "
            "curves, monumental architectural horizons, bold sunlit/shadow graphic blocking, and nostalgic analog "
            "speculative-design flair. Derive palette and atmosphere 100% from the topic."
        ),
    },
    "neon_noir_motion": {
        "id": "neon_noir_motion",
        "name": "Neon Noir Motion Cinema",
        "department": "story",
        "style_id": "70s-poster",
        "aesthetic_direction": (
            "Neon Noir Motion Cinema: sleek high-contrast neo-noir cinematography with volumetric light beams, "
            "additive neon blooms ('screen'), rain-slicked or reflective ground planes, razor-sharp silhouettes, "
            "and moody atmospheric depth. Derive the neon accents and ambient hue 100% from the topic."
        ),
    },
}

_FORMAT_BY_UI_NAME: dict[str, str] = {
    profile["name"].lower(): key
    for key, profile in VIDEO_FORMAT_PROFILES.items()
}
_FORMAT_BY_UI_NAME.update({
    key.lower(): key
    for key in VIDEO_FORMAT_PROFILES
})

_LEGACY_CLIP_TYPE_TO_FORMAT: dict[str, str] = {
    "stickman sketch": "expressive_sketch_comic",
    "character story": "editorial_2d_cinema",
    "inside-look cutaway": "editorial_2d_cinema",
    "whiteboard draw-along": "expressive_sketch_comic",
    "map & territory doc": "kinetic_editorial_motion",
    "dark noir & mystery": "neon_noir_motion",
    "data, money & scale": "kinetic_editorial_motion",
    "paper-cutout fable": "tactile_paper_diorama",
    "tech & blueprint system": "cinematic_blueprint_drafting",
    "animated explainer": "editorial_2d_cinema",
    "comparisons & visual facts": "kinetic_editorial_motion",
    "historical story": "vintage_scientific_engraving",
    "maps & geography": "kinetic_editorial_motion",
    "space & scale journey": "retro_futurist_illustration",
    "what-if simulation": "editorial_2d_cinema",
    "myth-busting experiment": "expressive_sketch_comic",
    "news & event recap": "kinetic_editorial_motion",
    "character comedy": "expressive_sketch_comic",
    "mini story or fable": "watercolor_storybook",
    "mystery & suspense": "graphic_novel_cinema",
    "horror short": "shadow_theatre",
    "animated conversation": "expressive_sketch_comic",
    "quiz & visual puzzle": "retro_risograph_print",
    "sports tactics": "cinematic_blueprint_drafting",
    "architecture transformation": "isometric_miniature_cinema",
}

_AUTO_KEYWORD_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "expressive_sketch_comic",
        (
            "stickman", "funny", "comedy", "humor", "joke", "sarcastic", "awkward",
            "procrastinat", "relatable", "toxic people", "habit", "dating", "coworker", "boss",
        ),
    ),
    (
        "neon_noir_motion",
        (
            "cyberpunk", "neon", "heist", "hacker", "midnight", "detective", "crime",
            "conspiracy", "undercover", "noir", "city night",
        ),
    ),
    (
        "graphic_novel_cinema",
        (
            "mystery", "unsolved", "disappear", "thriller", "superhero", "villain", "comic",
            "dramatic", "murder", "vanished", "escape",
        ),
    ),
    (
        "shadow_theatre",
        (
            "legend", "myth", "folklore", "ghost", "haunted", "horror", "creepy", "shadow",
            "dragon", "ancient tale", "monster", "nightmare",
        ),
    ),
    (
        "watercolor_storybook",
        (
            "fable", "parable", "childhood", "ocean", "forest", "garden", "season", "poetry",
            "heartwarming", "gentle", "storybook", "nature", "whale", "bird",
        ),
    ),
    (
        "tactile_paper_diorama",
        (
            "stoic", "stoicism", "marcus aurelius", "seneca", "philosophy", "monk", "zen",
            "wisdom", "mindful", "paper", "diorama", "craft",
        ),
    ),
    (
        "vintage_scientific_engraving",
        (
            "history", "historical", "century", "darwin", "galileo", "newton", "ancient",
            "roman", "victorian", "alchemy", "fossil", "evolution", "expedition", "astronomy",
        ),
    ),
    (
        "isometric_miniature_cinema",
        (
            "city", "urban", "supply chain", "factory", "port", "infrastructure", "village",
            "architecture", "building", "airport", "traffic", "miniature", "isometric", "economy",
        ),
    ),
    (
        "cinematic_blueprint_drafting",
        (
            "engine", "turbine", "gearbox", "hydraulic", "blueprint", "bridge", "skyscraper",
            "lock", "cpu", "gpu", "transistor", "circuit", "microchip", "rocket", "submarine",
            "mechanism", "how it works",
        ),
    ),
    (
        "kinetic_editorial_motion",
        (
            "money", "billion", "million", "trillion", "wealth", "salary", "tax", "inflation",
            "compound", "invest", "stock", "gdp", "vs ", " versus ", "compare", "comparison",
            "scale", "ranked", "map", "border", "geopolit", "statistics",
        ),
    ),
    (
        "generative_art_cinema",
        (
            "math", "fractal", "chaos", "quantum", "frequency", "sound wave", "algorithm",
            "neural", "ai ", "music theory", "symmetry", "fibonacci", "entropy",
        ),
    ),
    (
        "retro_futurist_illustration",
        (
            "future", "mars", "colony", "space", "galaxy", "black hole", "starship", "1970",
            "sci-fi", "terraforming", "dyson", "exoplanet", "orbit",
        ),
    ),
    (
        "cinematic_pixel_art",
        (
            "video game", "gaming", "retro", "8-bit", "16-bit", "pixel", "arcade", "rpg",
            "speedrun", "console", "nintendo",
        ),
    ),
    (
        "retro_risograph_print",
        (
            "design", "poster", "culture", "brand", "psychology", "cognitive bias", "quiz",
            "paradox", "illusion", "marketing",
        ),
    ),
    (
        "atmospheric_25d_illustration",
        (
            "journey", "mountain", "expedition", "survival", "volcano", "glacier", "storm",
            "lightning", "deep sea", "desert", "climate",
        ),
    ),
)


def resolve_video_format(
    clip_type: str | None = None,
    brief: str | None = None,
    visual_style: str | None = None,
) -> dict[str, Any]:
    """Resolve any UI style card, `AI Auto`, or legacy clip_type into a concrete style profile."""
    raw_type = (clip_type or "").strip()
    lowered_type = raw_type.lower()

    if lowered_type in _FORMAT_BY_UI_NAME and _FORMAT_BY_UI_NAME[lowered_type] != "ai_auto":
        format_key = _FORMAT_BY_UI_NAME[lowered_type]
        return dict(VIDEO_FORMAT_PROFILES[format_key])

    clean_style = (visual_style or "").split("|captions:", 1)[0].strip()
    if clean_style.lower() in _FORMAT_BY_UI_NAME and _FORMAT_BY_UI_NAME[clean_style.lower()] != "ai_auto":
        return dict(VIDEO_FORMAT_PROFILES[_FORMAT_BY_UI_NAME[clean_style.lower()]])

    text = f"{brief or ''} {raw_type} {clean_style}".lower()
    best_key: str | None = None
    best_score = 0
    for format_key, keywords in _AUTO_KEYWORD_RULES:
        score = 0
        for kw in keywords:
            if re.search(rf"\b{re.escape(kw.strip())}", text):
                score += 2 if len(kw) >= 6 else 1
        if score > best_score:
            best_score = score
            best_key = format_key

    if best_key and best_score > 0:
        return dict(VIDEO_FORMAT_PROFILES[best_key])

    if lowered_type in _LEGACY_CLIP_TYPE_TO_FORMAT:
        return dict(VIDEO_FORMAT_PROFILES[_LEGACY_CLIP_TYPE_TO_FORMAT[lowered_type]])

    return dict(VIDEO_FORMAT_PROFILES["editorial_2d_cinema"])


PROMPT_PLACEHOLDERS: tuple[dict[str, str], ...] = (
    {"token": "{{brief}}", "description": "User's exact topic or creative brief"},
    {"token": "{{duration}}", "description": "Video duration in seconds (e.g. 30)"},
    {"token": "{{aspect_ratio}}", "description": "Frame aspect ratio (9:16, 1:1, 16:9)"},
    {"token": "{{language}}", "description": "Selected narration voice language"},
    {"token": "{{format_name}}", "description": "Selected visual format name"},
    {"token": "{{caption_style}}", "description": "Selected subtitle style ID or 'off'"},
)

_PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*(brief|duration|aspect_ratio|language|format_name|caption_style)\s*\}\}", re.IGNORECASE)

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS video_format_prompts (
    format_id text PRIMARY KEY,
    aesthetic_direction text NOT NULL DEFAULT '',
    story_prompt_addon text NOT NULL DEFAULT '',
    coder_prompt_addon text NOT NULL DEFAULT '',
    updated_by text,
    updated_at timestamptz NOT NULL DEFAULT now()
)
"""


def render_format_placeholders(
    template: str,
    *,
    project: dict[str, Any] | None = None,
    format_profile: dict[str, Any] | None = None,
    caption_style: str = "hormozi_gold",
) -> str:
    """Safely substitute only known `{{...}}` placeholders with the user's real inputs."""
    if not template:
        return ""
    proj = project or {}
    prof = format_profile or {}
    values = {
        "brief": str(proj.get("brief") or "").strip(),
        "duration": str(proj.get("duration_seconds") or 30),
        "aspect_ratio": str(proj.get("aspect_ratio") or "9:16"),
        "language": str(proj.get("language") or "en"),
        "format_name": str(prof.get("name") or ""),
        "caption_style": str(caption_style or "hormozi_gold"),
    }
    return _PLACEHOLDER_PATTERN.sub(lambda match: values.get(match.group(1).lower(), match.group(0)), template).strip()


def apply_format_prompt_override(
    format_profile: dict[str, Any],
    overrides: dict[str, dict[str, Any]] | None,
    *,
    project: dict[str, Any] | None = None,
    caption_style: str = "hormozi_gold",
) -> dict[str, Any]:
    """Return a copy of format_profile with any admin-saved prompt overrides rendered for this user project."""
    result = dict(format_profile)
    format_id = str(result.get("id") or "")
    override = (overrides or {}).get(format_id) if isinstance(overrides, dict) else None
    raw_aesthetic = (
        str(override.get("aesthetic_direction") or "").strip()
        if isinstance(override, dict) and str(override.get("aesthetic_direction") or "").strip()
        else str(result.get("aesthetic_direction") or "")
    )
    raw_story = str(override.get("story_prompt_addon") or "").strip() if isinstance(override, dict) else ""
    raw_coder = str(override.get("coder_prompt_addon") or "").strip() if isinstance(override, dict) else ""

    result["aesthetic_direction"] = render_format_placeholders(
        raw_aesthetic, project=project, format_profile=result, caption_style=caption_style
    )
    result["story_prompt_addon"] = render_format_placeholders(
        raw_story, project=project, format_profile=result, caption_style=caption_style
    )
    result["coder_prompt_addon"] = render_format_placeholders(
        raw_coder, project=project, format_profile=result, caption_style=caption_style
    )
    return result


async def ensure_format_prompts_table(pool: Any) -> None:
    await pool.execute(_CREATE_TABLE_SQL)


async def load_format_prompt_overrides(pool: Any) -> dict[str, dict[str, Any]]:
    """Fetch all admin-customized format prompts from Postgres keyed by format_id."""
    await ensure_format_prompts_table(pool)
    rows = await pool.fetch(
        "SELECT format_id, aesthetic_direction, story_prompt_addon, coder_prompt_addon, updated_by, updated_at "
        "FROM video_format_prompts"
    )
    return {row["format_id"]: dict(row) for row in rows}


async def list_admin_format_prompts(pool: Any) -> list[dict[str, Any]]:
    """Return all 16 editable visual styles (+ AI Auto) merged with saved admin overrides and defaults."""
    overrides = await load_format_prompt_overrides(pool)
    items: list[dict[str, Any]] = []
    for format_id, profile in VIDEO_FORMAT_PROFILES.items():
        saved = overrides.get(format_id)
        default_aesthetic = str(profile["aesthetic_direction"])
        aesthetic = (
            str(saved["aesthetic_direction"]).strip()
            if saved and str(saved.get("aesthetic_direction") or "").strip()
            else default_aesthetic
        )
        story_addon = str(saved.get("story_prompt_addon") or "") if saved else ""
        coder_addon = str(saved.get("coder_prompt_addon") or "") if saved else ""
        items.append({
            "format_id": format_id,
            "name": profile["name"],
            "style_id": profile["style_id"],
            "department": profile["department"],
            "aesthetic_direction": aesthetic,
            "default_aesthetic_direction": default_aesthetic,
            "story_prompt_addon": story_addon,
            "coder_prompt_addon": coder_addon,
            "is_customized": bool(saved and (aesthetic != default_aesthetic or story_addon.strip() or coder_addon.strip())),
            "updated_by": saved.get("updated_by") if saved else None,
            "updated_at": saved.get("updated_at") if saved else None,
        })
    return items


async def upsert_admin_format_prompt(
    pool: Any,
    format_id: str,
    *,
    aesthetic_direction: str,
    story_prompt_addon: str,
    coder_prompt_addon: str,
    updated_by: str,
) -> dict[str, Any]:
    if format_id not in VIDEO_FORMAT_PROFILES:
        raise ValueError(f"Unknown visual format ID: {format_id}")
    await ensure_format_prompts_table(pool)
    await pool.execute(
        """
        INSERT INTO video_format_prompts (format_id, aesthetic_direction, story_prompt_addon, coder_prompt_addon, updated_by, updated_at)
        VALUES ($1, $2, $3, $4, $5, now())
        ON CONFLICT (format_id) DO UPDATE SET
            aesthetic_direction = EXCLUDED.aesthetic_direction,
            story_prompt_addon = EXCLUDED.story_prompt_addon,
            coder_prompt_addon = EXCLUDED.coder_prompt_addon,
            updated_by = EXCLUDED.updated_by,
            updated_at = now()
        """,
        format_id,
        aesthetic_direction.strip(),
        story_prompt_addon.strip(),
        coder_prompt_addon.strip(),
        updated_by,
    )
    items = await list_admin_format_prompts(pool)
    return next(item for item in items if item["format_id"] == format_id)


async def reset_admin_format_prompt(pool: Any, format_id: str) -> dict[str, Any]:
    if format_id not in VIDEO_FORMAT_PROFILES:
        raise ValueError(f"Unknown visual format ID: {format_id}")
    await ensure_format_prompts_table(pool)
    await pool.execute("DELETE FROM video_format_prompts WHERE format_id=$1", format_id)
    items = await list_admin_format_prompts(pool)
    return next(item for item in items if item["format_id"] == format_id)
