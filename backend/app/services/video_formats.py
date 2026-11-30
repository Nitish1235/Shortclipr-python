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

    if lowered_type in _FORMAT_BY_UI_NAME:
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
