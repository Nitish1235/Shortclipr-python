"""Non-blocking Visual Video Format registry pairing each aesthetic medium with universal storytelling principles."""
from __future__ import annotations

import re
from typing import Any

VIDEO_FORMAT_NAMES: tuple[str, ...] = (
    "AI Auto",
    "Stickman Sketch",
    "Character Story",
    "Inside-Look Cutaway",
    "Whiteboard Draw-Along",
    "Map & Territory Doc",
    "Dark Noir & Mystery",
    "Data, Money & Scale",
    "Paper-Cutout Fable",
    "Tech & Blueprint System",
)

LEGACY_CLIP_TYPE_NAMES: tuple[str, ...] = (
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
        "default_palette": {
            "bg": "#0d0d0d",
            "bg2": "#1a1a2e",
            "ink": "#f8f8f8",
            "primary": "#6c63ff",
            "accent": "#ff6584",
            "secondary": "#43e97b",
        },
        "lighting_mood": "topic_native",
        "camera_style": "topic_native",
        "motion_feel": "topic_native",
        "aesthetic_direction": (
            "AI Auto Director: no fixed visual style. "
            "The AI analyses the topic, mood, and audience of {{brief}} and autonomously selects the most "
            "appropriate visual format from the 9 specialist styles (Stickman Sketch, Character Story, "
            "Inside-Look Cutaway, Whiteboard Draw-Along, Map & Territory Doc, Dark Noir & Mystery, "
            "Data Money & Scale, Paper-Cutout Fable, Tech & Blueprint System). "
            "All lighting, palette, and motion decisions are topic-native — nothing is forced."
        ),
        "ai_auto": True,  # sentinel so pipeline can detect and route to best-fit format
    },
    "stickman_sketch": {
        "id": "stickman_sketch",
        "name": "Stickman Sketch",
        "department": "story",
        "style_id": "comic",
        "default_palette": {
            "bg": "#FAF7F0",
            "bg2": "#EFE9DA",
            "ink": "#18181B",
            "primary": "#2563EB",
            "accent": "#EF4444",
            "secondary": "#F59E0B",
        },
        "lighting_mood": "bright_editorial",
        "camera_style": "snappy_cut",
        "motion_feel": "snappy_expressive",
        "aesthetic_direction": (
            "Expressive hand-drawn ink stickman animation on warm sketch paper (#FAF7F0 -> #EFE9DA). "
            "Use bold dark ink contours (#18181B, lineWidth 6–9), 2-bone IK limbs (ShortcliprStyles.solveIK) with "
            "lively gestures, expressive facial features (brows, pupils, mouth states), and vibrant accent color pops "
            "for props, cutaways, maps, or visual gags."
        ),
    },
    "character_story": {
        "id": "character_story",
        "name": "Character Story",
        "department": "story",
        "style_id": "cinematic-editorial",
        "default_palette": {
            "bg": "#132238",
            "bg2": "#1E3A5F",
            "ink": "#F8FAFC",
            "primary": "#38BDF8",
            "accent": "#FF6B4A",
            "secondary": "#FBBF24",
        },
        "lighting_mood": "warm_sunlit_shadows",
        "camera_style": "multiplane_parallax",
        "motion_feel": "smooth_fluid",
        "aesthetic_direction": (
            "Full-color 2D illustrated character & world animation (Kurzgesagt / TED-Ed aesthetic). "
            "When characters appear, build anatomically tapered 2-bone limbs (ShortcliprStyles.solveIK + "
            "ShortcliprStyles.limbPath) with distinct hair, expressive eyes/brows, clothed torsos, and grounded shoes "
            "inside multi-plane parallax environments."
        ),
    },
    "inside_cutaway": {
        "id": "inside_cutaway",
        "name": "Inside-Look Cutaway",
        "department": "learn",
        "style_id": "cinematic-editorial",
        "default_palette": {
            "bg": "#0F1E2E",
            "bg2": "#1B334B",
            "ink": "#F4F6F8",
            "primary": "#38BDF8",
            "accent": "#F43F5E",
            "secondary": "#F59E0B",
        },
        "lighting_mood": "dramatic_internal_glow",
        "camera_style": "macro_zoom_cutaway",
        "motion_feel": "continuous_organic_flow",
        "aesthetic_direction": (
            "Cinematic science & inside-look cutaway illustration. Establish the recognizable whole subject in its "
            "natural context first, then smoothly push the camera in (ShortcliprStyles.cameraRig) to peel open an "
            "internal cross-section while keeping the subject's outer silhouette walls visible around the internal "
            "chambers, vessels, strata, and pointOnPath particle/cell flows."
        ),
    },
    "whiteboard_draw": {
        "id": "whiteboard_draw",
        "name": "Whiteboard Draw-Along",
        "department": "learn",
        "style_id": "line",
        "default_palette": {
            "bg": "#FCFBF7",
            "bg2": "#F3EFE4",
            "ink": "#1E293B",
            "primary": "#0284C7",
            "accent": "#F59E0B",
            "secondary": "#10B981",
        },
        "lighting_mood": "bright_editorial",
        "camera_style": "clean_board_pan",
        "motion_feel": "progressive_sketch",
        "aesthetic_direction": (
            "Live progressive marker & highlighter drawing on a studio board (#FCFBF7 -> #F3EFE4). "
            "Progressively draw bold dark ink outlines (#1E293B, lineWidth 5–7) over local shot time using "
            "setLineDash/lineDashOffset, then fade in warm highlighter accent fills (#F59E0B, #0284C7, #10B981) "
            "and curved causal arrows connecting the visual metaphors."
        ),
    },
    "map_history": {
        "id": "map_history",
        "name": "Map & Territory Doc",
        "department": "learn",
        "style_id": "cinematic-editorial",
        "default_palette": {
            "bg": "#0D1B2A",
            "bg2": "#1B263B",
            "ink": "#F4F1EA",
            "primary": "#D4C5A9",
            "accent": "#FF5A36",
            "secondary": "#38BDF8",
        },
        "lighting_mood": "editorial_cartographic",
        "camera_style": "map_flyover_zoom",
        "motion_feel": "strategic_sweep",
        "aesthetic_direction": (
            "Editorial documentary cartography & spatial storytelling (Vox / Johnny Harris aesthetic). "
            "Combine sculpted landmass coastlines (ShortcliprStyles.smoothPath), shallow-water contour rings, "
            "animated route vectors (ShortcliprStyles.pointOnPath), pulsing beacons, and smooth cameraRig flyovers "
            "with close-up ground/cutaway vignettes whenever the story zooms into a location."
        ),
    },
    "dark_noir": {
        "id": "dark_noir",
        "name": "Dark Noir & Mystery",
        "department": "story",
        "style_id": "70s-poster",
        "default_palette": {
            "bg": "#070A10",
            "bg2": "#111827",
            "ink": "#E5E7EB",
            "primary": "#38BDF8",
            "accent": "#E11D48",
            "secondary": "#F59E0B",
        },
        "lighting_mood": "noir_chiaroscuro",
        "camera_style": "slow_creeping_push",
        "motion_feel": "tense_measured",
        "aesthetic_direction": (
            "Atmospheric dark-mode investigative noir (LEMMiNO / Fern aesthetic). "
            "Use deep midnight slate depth planes (#070A10 -> #111827), dramatic rim-lit silhouettes, additive "
            "volumetric light cones (globalCompositeOperation = 'screen' in cyan/amber/crimson), drifting fog/dust "
            "motes, and measured cameraRig push-ins."
        ),
    },
    "data_scale": {
        "id": "data_scale",
        "name": "Data, Money & Scale",
        "department": "engage",
        "style_id": "risograph",
        "default_palette": {
            "bg": "#0B111E",
            "bg2": "#162033",
            "ink": "#F8FAFC",
            "primary": "#38BDF8",
            "accent": "#A3E635",
            "secondary": "#F97316",
        },
        "lighting_mood": "high_contrast_editorial",
        "camera_style": "scale_pullback",
        "motion_feel": "crisp_spring_quant",
        "aesthetic_direction": (
            "High-contrast editorial scale & comparison motion graphics. "
            "Make quantities and contrasts physically tangible: side-by-side reference objects on a calibrated "
            "baseline, stacking structures/towers, spring-animated trajectories, cameraRig scale pull-backs, and "
            "concise 1–2 token bold numeric/unit callouts anchored to the visual objects."
        ),
    },
    "paper_fable": {
        "id": "paper_fable",
        "name": "Paper-Cutout Fable",
        "department": "story",
        "style_id": "layered-paper",
        "default_palette": {
            "bg": "#F3EAD8",
            "bg2": "#E4D5B7",
            "ink": "#2C2520",
            "primary": "#4A7C74",
            "accent": "#D96B43",
            "secondary": "#D4A03E",
        },
        "lighting_mood": "warm_backlit_diorama",
        "camera_style": "multiplane_parallax",
        "motion_feel": "gentle_poetic_drift",
        "aesthetic_direction": (
            "Tactile multi-plane cut-paper diorama (#F3EAD8 -> #E4D5B7). "
            "Stack 4–5 overlapping paper silhouette planes (ShortcliprStyles.smoothPath) with soft physical cardstock "
            "drop shadows (shadowBlur 18, shadowOffsetY 9), warm sun/moon/lantern radial backlighting, and gentle "
            "multi-plane parallax movement."
        ),
    },
    "tech_blueprint": {
        "id": "tech_blueprint",
        "name": "Tech & Blueprint System",
        "department": "engage",
        "style_id": "isometric-technical",
        "default_palette": {
            "bg": "#0B192C",
            "bg2": "#132A4A",
            "ink": "#E2E8F0",
            "primary": "#38BDF8",
            "accent": "#A3E635",
            "secondary": "#F59E0B",
        },
        "lighting_mood": "technical_clean",
        "camera_style": "exploded_assembly",
        "motion_feel": "precision_mechanical",
        "aesthetic_direction": (
            "Precision engineering & system architecture visualization (#0B192C -> #132A4A). "
            "Render multi-part mechanical, architectural, or system assemblies with clear top/side face value steps, "
            "exploded-view component transitions, and glowing acid-lime (#A3E635) signal/force pulses traveling along "
            "conduits via ShortcliprStyles.pointOnPath."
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
    "animated explainer": "inside_cutaway",
    "comparisons & visual facts": "data_scale",
    "historical story": "map_history",
    "maps & geography": "map_history",
    "space & scale journey": "data_scale",
    "what-if simulation": "inside_cutaway",
    "myth-busting experiment": "whiteboard_draw",
    "news & event recap": "map_history",
    "character comedy": "stickman_sketch",
    "mini story or fable": "paper_fable",
    "mystery & suspense": "dark_noir",
    "horror short": "dark_noir",
    "animated conversation": "stickman_sketch",
    "quiz & visual puzzle": "whiteboard_draw",
    "sports tactics": "tech_blueprint",
    "architecture transformation": "tech_blueprint",
}

_AUTO_KEYWORD_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "stickman_sketch",
        (
            "stickman", "stick figure", "stick-figure", "sam o'nella", "casually explained",
            "paint explained", "funny", "comedy", "humor", "joke", "sarcastic", "awkward",
            "procrastinat", "relatable", "toxic people", "habit", "dating", "coworker", "boss",
        ),
    ),
    (
        "map_history",
        (
            "map", "border", "empire", "geopolit", "country", "countries", "continent",
            "invasion", "trade route", "silk road", "strait", "canal", "island", "territory",
            "war", "dynasty", "roman", "ottoman", "mongol", "colonial", "geography",
        ),
    ),
    (
        "dark_noir",
        (
            "mystery", "unsolved", "disappear", "crime", "detective", "horror", "creepy",
            "eerie", "ghost", "haunted", "noir", "conspiracy", "murder", "vanished",
            "anomaly", "bermuda", "dyatlov", "scary", "nightmare", "shadow",
        ),
    ),
    (
        "data_scale",
        (
            "money", "billion", "million", "trillion", "wealth", "salary", "tax", "inflation",
            "compound", "invest", "stock", "economy", "gdp", "vs ", " versus ", "compare",
            "comparison", "scale", "biggest", "smallest", "richest", "ranked", "ranking",
        ),
    ),
    (
        "whiteboard_draw",
        (
            "whiteboard", "draw-along", "sketchnote", "framework", "mental model", "step-by-step",
            "3 rules", "5 rules", "4 rules", "productivity", "study", "checklist", "lesson",
            "formula", "pareto", "feynman", "pomodoro", "how to learn",
        ),
    ),
    (
        "paper_fable",
        (
            "stoic", "stoicism", "marcus aurelius", "seneca", "epictetus", "philosophy",
            "fable", "parable", "monk", "zen", "buddha", "wisdom", "mindful", "poem",
            "poetic", "myth", "folklore", "paper cutout", "cut-paper",
        ),
    ),
    (
        "tech_blueprint",
        (
            "algorithm", "software", "code", "cpu", "gpu", "transistor", "circuit", "microchip",
            "engine", "turbine", "gearbox", "hydraulic", "blueprint", "isometric", "architecture",
            "skyscraper", "bridge", "lock", "server", "database", "blockchain", "network",
        ),
    ),
    (
        "inside_cutaway",
        (
            "anatomy", "body", "organ", "heart", "brain", "kidney", "liver", "lung", "bone",
            "joint", "knee", "muscle", "vein", "artery", "blood", "cell", "dna", "virus",
            "bacteria", "immune", "glacier", "volcano", "tectonic", "magma", "ocean", "cutaway",
            "inside", "beneath", "cross-section", "photosynthesis",
        ),
    ),
    (
        "character_story",
        (
            "character", "boy", "girl", "man", "woman", "hero", "journey", "explorer",
            "child", "father", "mother", "friend", "story of", "biography", "inventor",
        ),
    ),
)


def resolve_video_format(
    clip_type: str | None = None,
    brief: str | None = None,
    visual_style: str | None = None,
) -> dict[str, Any]:
    """Resolve any UI format card, `AI Auto`, or legacy clip_type into a concrete format profile."""
    raw_type = (clip_type or "").strip()
    lowered_type = raw_type.lower()

    if lowered_type in _FORMAT_BY_UI_NAME and _FORMAT_BY_UI_NAME[lowered_type] != "ai_auto":
        format_key = _FORMAT_BY_UI_NAME[lowered_type]
        return dict(VIDEO_FORMAT_PROFILES[format_key])

    clean_style = (visual_style or "").split("|captions:", 1)[0].strip()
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

    style_hint = clean_style.lower()
    if style_hint in {"paper craft", "layered-paper", "paper-cutout"}:
        return dict(VIDEO_FORMAT_PROFILES["paper_fable"])
    if style_hint in {"diagrammatic", "isometric-technical", "blueprint"}:
        return dict(VIDEO_FORMAT_PROFILES["tech_blueprint"])
    if style_hint in {"line"}:
        return dict(VIDEO_FORMAT_PROFILES["whiteboard_draw"])

    if lowered_type in _LEGACY_CLIP_TYPE_TO_FORMAT:
        return dict(VIDEO_FORMAT_PROFILES[_LEGACY_CLIP_TYPE_TO_FORMAT[lowered_type]])

    return dict(VIDEO_FORMAT_PROFILES["inside_cutaway"])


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
        raw_aesthetic, project=project, format_profile=result, caption_style=caption_style,
    )
    result["story_prompt_addon"] = render_format_placeholders(
        raw_story, project=project, format_profile=result, caption_style=caption_style,
    )
    result["coder_prompt_addon"] = render_format_placeholders(
        raw_coder, project=project, format_profile=result, caption_style=caption_style,
    )
    return result


async def ensure_format_prompts_table(pool: Any) -> None:
    if pool is None:
        return
    await pool.execute(_CREATE_TABLE_SQL)


async def load_format_prompt_overrides(pool: Any) -> dict[str, dict[str, Any]]:
    """Fetch all admin-customized visual format prompts from Postgres."""
    if pool is None:
        return {}
    await ensure_format_prompts_table(pool)
    rows = await pool.fetch(
        "SELECT format_id, aesthetic_direction, story_prompt_addon, coder_prompt_addon, updated_by, updated_at FROM video_format_prompts"
    )
    return {row["format_id"]: dict(row) for row in rows}


async def list_admin_format_prompts(pool: Any) -> list[dict[str, Any]]:
    """Return all 9 editable visual formats merged with their saved admin overrides and defaults."""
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
