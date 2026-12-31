"""Self-Generating Visual Cinema Style Registry (16 signature styles + AI Auto).

Each style defines ONLY its artistic craft medium & Canvas 2D procedural grammar.
Colors, lighting, time of day, environments, characters, and objects are NEVER
hardcoded here — DeepSeek derives them 100% from the user's topic at runtime.
"""
from __future__ import annotations

import re
from typing import Any

from .style_registry import extract_style_modifiers

VIDEO_FORMAT_NAMES: tuple[str, ...] = (
    "AI Auto",
    # 13 Comic & Cartoon 2D Animation Styles
    "Grotesque / Gross-out Cartoon",
    "Tex Avery / Wild Take Cartoon",
    "Modern Expressive Cartoon",
    "Angular / Chaotic Cartoon",
    "Deadpan-to-Chaotic Comedy",
    "Elastic Comedy Cartoon",
    "Rubber Hose Animation",
    "Surreal Absurdist Comedy",
    "Bold Graphic Cartoon",
    "Horror-Comedy Cartoon",
    "Dark Slapstick Cartoon",
    "Wacky / Rubber-Faced Cartoon",
    "Modern Digital / Fantasy Cartoon",
    # 40 Anime, Characters & More Styles (14-53)
    "Retro 80s Anime",
    "Shonen Action Anime",
    "Shoujo / Romantic Anime",
    "Chibi Animation",
    "Black-and-White Manga",
    "Watercolor Anime",
    "Dark Seinen Anime",
    "UPA / Mid-Century Modern",
    "Fleischer-Era Vintage Cartoon",
    "60s Saturday Morning Cartoon",
    "Psychedelic Cartoon",
    "90s TV Cartoon",
    "Silent-Era Monochrome Cartoon",
    "Pop Art Comic",
    "Graphic Novel",
    "Ligne Claire / Clear Line",
    "Noir Comic",
    "Risograph Print Animation",
    "Woodcut / Linocut",
    "Newspaper Comic Strip",
    "Gouache Painting Animation",
    "Chalk / Pastel Animation",
    "Ink Wash Animation",
    "Storybook Illustration",
    "Art Nouveau Animation",
    "Folk Art Animation",
    "Pencil Sketch Animation",
    "Paper Cutout Animation",
    "Silhouette / Shadow Puppet",
    "Mixed-Media Collage",
    "Rotoscope Animation",
    "Pixel Art Animation",
    "Doodle / Scribble Animation",
    "Pop-Up Book Animation",
    "Lineless Cartoon",
    "Isometric Cartoon",
    "Cel-Shaded Animation",
    "2.5D Parallax Animation",
    "Abstract Motion Graphics",
    "Stick-Figure Animation",
    # 10 Educational & Explainer Styles
    "Whiteboard Draw-Along",
    "Animated Vector Explainer",
    "Inside-Look Cutaway",
    "Data, Money & Infographics",
    "Dark Keynote Motion",
    "Technical Blueprint & Systems",
    "Animated Maps & Geography",
    "Space & Cosmic Scale",
    "Visual Quiz & Brain Teaser",
    "Sports & Tactical Breakdown",
    # 10 Documentary, History & Mystery Styles
    "Archival Parchment History",
    "Engraved Science & Archive",
    "Cyberpunk & Neon Sci-Fi",
    "Creeping Horror & Dread",
    "Unsolved Mystery & True Crime",
    "Myth, Folklore & Fable",
    "Cut-Paper Documentary",
    "What-If Science Simulation",
    "Architecture & City Evolution",
    "News & Event Recap",
    # Specialist Visual Cinema Styles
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
            "Expressive Sketch / Comic-Plus: lively hand-drawn ink linework with varied stroke weights, expressive "
            "visual metaphors, snappy comic timing, and selective color washes "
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
            "Shadow Theatre: theatrical backlit screen storytelling featuring crisp dark "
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

_UNIVERSAL_CARTOON_MOTION_ADDON = (
    "UNIVERSAL 2D CARTOON ANIMATION QUALITY: Fluid hand-drawn 2D animation, exaggerated squash and stretch "
    "(custom squash-and-stretch), anticipation and follow-through, fast smear "
    "frames, snappy poses, dynamic camera punches (`ShortcliprStyles.cameraRig`), "
    "impact shakes, dramatic reaction close-ups, comic speed lines "
    "(custom Canvas 2D speed lines), radial burst backdrops, and consistent "
    "original unified character anatomy (never detached floating pieces)."
)

STYLE_MODIFIER_PROMPTS: dict[str, dict[str, dict[str, str]]] = {
    "expr": {
        "shock": {
            "art": "Facial expression focus: extreme shock — bulging wide eyes, tiny pupils, jaw dropped wide open, raised eyebrows, dramatic reaction close-up.",
            "motion": "Pop eyes wide with snappy elastic overshoot and sudden dramatic camera zoom-in on shock beats.",
        },
        "rage": {
            "art": "Facial expression focus: explosive rage — furrowed brows, bulging bloodshot eyes, clenched jagged teeth, flushed steam-red cheeks, veins and sweat drops.",
            "motion": "Add tense vibrating tremor, steam puffs, and explosive squash-and-stretch outburst on peak words.",
        },
        "panic": {
            "art": "Facial expression focus: extreme panic — oversized bulging bloodshot eyes, tiny quivering pupils, enormous screaming mouth, stretched cheeks, frantic raised hands.",
            "motion": "Use rapid frantic anticipation trembles, sudden close-up zoom snaps, and chaotic sweat/motion streaks.",
        },
        "laughing": {
            "art": "Facial expression focus: hysterical uncontrollable laughing — squinted crescent eyes, huge wide grin, bouncing shoulders, joyful tear drops.",
            "motion": "Animate rhythmic bouncy squash-and-stretch laughter pulses and joyful radiating comic pop lines.",
        },
        "deadpan": {
            "art": "Facial expression focus: stone-cold deadpan — flat half-lidded eyes, tiny straight mouth, blank unbothered stare contrasting with chaotic surroundings.",
            "motion": "Hold hilariously still beat pauses followed by razor-sharp comedic cut/zoom punches.",
        },
    },
    "move": {
        "squash_stretch": {
            "art": "Exaggerated elastic squash-and-stretch poses with dynamic silhouette compression and extension.",
            "motion": "Drive every jump, bounce, landing, and reaction with heavy custom Canvas 2D squash-and-stretch and anticipation follow-through.",
        },
        "smear": {
            "art": "High-speed cartoon motion energy with stretched action poses and kinetic motion arcs.",
            "motion": "Add crisp fast smear frames and custom Canvas 2D smear-frame trails on quick turns, dashes, and slapstick swings.",
        },
        "wild_take": {
            "art": "Vintage Tex Avery wild-take energy: eyes popping forward, jaw dropping to the floor, elongated neck, explosive surprise pose.",
            "motion": "Use dramatic stillness/anticipation pause followed by an explosive full-frame wild-take snap (custom camera tremor, brief impact flash, and rapid zoom).",
        },
        "rubber_bounce": {
            "art": "Continuous flowing rubber-hose rhythm with bouncy elastic limbs and playful vintage posture.",
            "motion": "Keep continuous rhythmic musical bounce (`Math.sin` sway + elastic `spring` settle) across every beat.",
        },
    },
    "bg": {
        "radial_burst": {
            "art": "Dynamic vibrant orange and yellow radial burst comic background with high-contrast dramatic rays radiating behind the character.",
            "motion": "Render a spinning/pulsing custom Canvas 2D radial sunburst rays behind the hero on peak reaction shots.",
        },
        "speed_lines": {
            "art": "High-energy anime/comic speed lines and kinetic impact streaks focusing attention directly on the subject.",
            "motion": "Animate energetic custom Canvas 2D comic speed lines radiating from the focal point during fast action beats.",
        },
        "comic_panels": {
            "art": "Bold graphic comic-book panel framing with crisp ink borders, dramatic halftone shading, and punchy color blocks.",
            "motion": "Use snappy panel wipe transitions, bold ink frame borders, and halftone accents.",
        },
        "vibrant_gradient": {
            "art": "Lush saturated cartoon gradient sky/backdrop with bold atmospheric contrast and playful environmental silhouettes.",
            "motion": "Shift saturated lighting moods and soft atmospheric glows cleanly across narrative turns.",
        },
    },
    "tone": {
        "absurd": {
            "story": "Comedy tone: Absurd & chaotic — escalate ordinary setups into completely ridiculous, outrageous visual punchlines.",
        },
        "dark": {
            "story": "Comedy tone: Dark playful comedy — pair deceptively cute/innocent setups with mischievous, twisted, non-graphic slapstick twists.",
        },
        "slapstick": {
            "story": "Comedy tone: Classic slapstick — pack the pacing with physical gags, ridiculous mishaps, exaggerated impact poses, and fast reaction timing.",
        },
        "surreal": {
            "story": "Comedy tone: Surreal & bizarre — blend deadpan everyday moments with weird, illogical, hilariously strange visual transformations.",
        },
    },
}

COMIC_FORMAT_PROFILES: dict[str, dict[str, Any]] = {
    "grotesque_cartoon": {
        "id": "grotesque_cartoon",
        "name": "Grotesque / Gross-out Cartoon",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original 2D grotesque comedy cartoon animation. Characters feature extremely exaggerated facial anatomy, "
            "oversized bulging bloodshot eyes, enormous mouths, irregular teeth, stretched cheeks, tiny pupils, and "
            "absurd facial proportions. Thick expressive ink outlines, hand-drawn imperfections, vibrant saturated "
            "colours, and dramatic orange radial burst backgrounds. Chaotic, hilarious, energetic, visually outrageous "
            "professional hand-drawn Western TV cartoon aesthetic with 100% original characters."
        ),
        "default_story_addon": (
            "Write a chaotic, hilarious, visually outrageous 2D grotesque cartoon short with original characters "
            "(never existing TV characters). Plan dramatic reaction close-ups, absurd facial extremes, and fast comedic timing. "
            "Every shot visual_description & internal_details MUST specify thick hand-drawn ink outlines, oversized bulging eyes, stretched expressive "
            "faces, vibrant saturated cartoon colours, and energetic orange/yellow radial burst or bold cartoon backgrounds."
        ),
        "default_coder_addon": (
            "Grotesque 2D cartoon motion: push facial expressions to hilarious extremes, use heavy squash-and-stretch, "
            "sudden close-up zoom snaps, dramatic reaction poses, spinning custom spinning radial burst backdrops, "
            "custom camera impact tremor, and fast comedic timing. " + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
    "tex_avery_wild_take": {
        "id": "tex_avery_wild_take",
        "name": "Tex Avery / Wild Take Cartoon",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original vintage-inspired slapstick 2D cartoon animation featuring extreme wild-take reactions. "
            "Characters have highly flexible facial features, eyes popping dramatically, jaws dropping wide open, "
            "elongated necks, exaggerated hands, and rubbery body movements. Strong hand-drawn ink outlines, expressive "
            "theatrical poses, classic stage lighting, and energetic vintage cartoon timing where every reaction is "
            "dramatically larger than the situation deserves. 100% original characters."
        ),
        "default_story_addon": (
            "Build vintage slapstick comedy around escalating wild-take reactions: calm setup, dramatic pause, then an "
            "explosive over-the-top reaction. Shot visual_description & internal_details MUST specify classic hand-drawn slapstick cartoon art "
            "with bold ink outlines, theatrical lighting, expressive wide-eyed jaw-drop poses, and vibrant vintage colors."
        ),
        "default_coder_addon": (
            "Wild-take slapstick animation: build extreme anticipation poses and dramatic beat pauses followed by explosive "
            "reactions using bespoke Canvas 2D anticipation, smear-frame trails, impact flashes, "
            "custom camera impact tremor, and elastic squash-and-stretch. " + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
    "modern_expressive_cartoon": {
        "id": "modern_expressive_cartoon",
        "name": "Modern Expressive Cartoon",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original modern Western 2D animated comedy. Characters have highly expressive faces, oversized eyes, "
            "flexible mouths, stylized playful body proportions, and exaggerated emotional reactions. Clean digital "
            "hand-drawn animation with bold outlines, vibrant saturated colours, dynamic camera angles, dramatic facial "
            "close-ups, and energetic colourful backgrounds. Colourful, playful, quirky, and highly expressive with "
            "consistent original character designs throughout."
        ),
        "default_story_addon": (
            "Write a bright, playful, quirky modern 2D animated comedy with quick emotional turns and expressive acting. "
            "Shot visual_description & internal_details MUST specify clean modern Western 2D cartoon illustration with bold outlines, oversized "
            "expressive eyes, vibrant colours, dynamic angles, and lively backgrounds."
        ),
        "default_coder_addon": (
            "Modern expressive 2D comedy: snappy emotional transitions, exaggerated gestures, smooth squash-and-stretch, "
            "dynamic camera punch-ins, and playful comic accents. " + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
    "angular_chaotic_cartoon": {
        "id": "angular_chaotic_cartoon",
        "name": "Angular / Chaotic Cartoon",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original chaotic 2D alternative cartoon with angular character designs, sharp geometric silhouettes, "
            "unusually shaped heads, oversized eyes, crooked smiles, jagged teeth, elongated limbs, asymmetrical faces, "
            "and dramatic poses. Bold ink outlines, unusual colour combinations (deep dark purples, toxic neon greens, "
            "high-contrast shadows), unpredictable energetic mood, and dramatic reaction shots. 100% original characters."
        ),
        "default_story_addon": (
            "Craft an unpredictable, offbeat, slightly bizarre alternative cartoon with sharp comic timing and dramatic "
            "reaction shots. Shot visual_description & internal_details MUST specify sharp angular geometric 2D cartoon art with bold black "
            "outlines, dark purples, toxic greens, dramatic angled shadows, and wild asymmetrical silhouettes."
        ),
        "default_coder_addon": (
            "Angular chaotic animation: abrupt snappy movements, tilted Dutch-angle camera kicks, jagged speed lines, "
            "quick high-energy transitions, and dramatic reaction punches. " + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
    "deadpan_to_chaotic_comedy": {
        "id": "deadpan_to_chaotic_comedy",
        "name": "Deadpan-to-Chaotic Comedy",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original 2D comedy cartoon featuring simple, clean character designs with minimal facial details and "
            "expressive body language. Starts with calm, ordinary deadpan expressions in simple everyday environments "
            "and escalates sharply into completely exaggerated chaotic reactions — sudden screaming, distorted faces, "
            "rubbery limbs, and absurd visual events. Flat clean colours, crisp outlines, strong comedic timing."
        ),
        "default_story_addon": (
            "Structure the story on deadpan-to-chaos contrast: open calm and understated in an ordinary everyday setting, "
            "hold an awkward beat, then explode into absurd visual chaos. Shot visual_description & internal_details MUST use clean flat 2D "
            "cartoon colors, crisp black outlines, simple everyday backdrops, and expressive comedic body language."
        ),
        "default_coder_addon": (
            "Deadpan-to-chaotic timing: keep early opening beats hilariously restrained and still, then snap abruptly into "
            "dramatic zoom-ins, custom camera impact tremor, custom spinning radial burst, and exaggerated physical "
            "comedy. " + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
    "elastic_comedy_cartoon": {
        "id": "elastic_comedy_cartoon",
        "name": "Elastic Comedy Cartoon",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original colourful, elastic 2D cartoon comedy with 100% original characters (no existing TV characters). "
            "Characters have super-flexible facial anatomy, enormous expressive eyes, stretched mouths, exaggerated teeth, "
            "and highly elastic body movements. Detailed hilarious reaction close-ups, extreme perspective distortion, "
            "hand-drawn painterly facial textures, vibrant playful backgrounds, bold outlines, and silly high-energy humour."
        ),
        "default_story_addon": (
            "Write a silly, high-energy elastic 2D cartoon comedy packed with funny visual exaggerations and detailed "
            "reaction close-ups using 100% original characters. Shot visual_description & internal_details MUST specify vibrant colourful 2D "
            "cartoon art with bold outlines, playful rich backgrounds, enormous expressive eyes, and elastic comedic poses."
        ),
        "default_coder_addon": (
            "Elastic comedy motion: heavy exaggerated squash-and-stretch, bouncy elastic reactions, dramatic perspective "
            "zoom close-ups, playful bubbles/sparkles/motion streaks, and snappy comedic timing. "
            + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
    "rubber_hose_animation": {
        "id": "rubber_hose_animation",
        "name": "Rubber Hose Animation",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original 1930s-inspired rubber hose 2D cartoon animation. Original characters feature noodle-like bendy arms "
            "and legs, oversized white gloves, classic pie-cut eyes, rounded bouncy bodies, and elastic vintage movements. "
            "Vintage hand-inked outlines, subtle aged paper grain, limited warm vintage colour palette or sepia/monochrome "
            "tones, charming hand-drawn imperfections, and theatrical vintage comedic timing."
        ),
        "default_story_addon": (
            "Write a playful 1930s-inspired vintage cartoon caper with original rubber-hose characters and theatrical "
            "physical gags. Shot visual_description & internal_details MUST specify 1930s vintage rubber-hose cartoon illustration with pie-cut "
            "eyes, white gloves, hand-inked outlines, subtle paper grain, and limited warm retro or monochrome tones."
        ),
        "default_coder_addon": (
            "1930s rubber hose motion: continuous flowing musical bounce, rhythmic knee-bend idle bobbing, swinging arms, "
            "elastic squash-and-stretch, subtle vintage film/paper grain, and playful theatrical timing. "
            + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
    "surreal_absurdist_comedy": {
        "id": "surreal_absurdist_comedy",
        "name": "Surreal Absurdist Comedy",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original surreal 2D animated comedy featuring bizarre memorable characters, unusual proportions, strange "
            "facial structures, and unexpected visual transformations. Combines ordinary everyday situations with absurd, "
            "illogical events, unconventional colour palettes, awkward expressive faces, surreal environments, and "
            "deadpan-meets-bizarre comedic delivery. Simple expressive hand-drawn 2D aesthetic."
        ),
        "default_story_addon": (
            "Write a weirdly funny, memorable surreal absurdist comedy mixing ordinary everyday setups with bizarre "
            "illogical visual gags and deadpan reactions. Shot visual_description & internal_details MUST specify quirky hand-drawn 2D surreal "
            "cartoon art with unusual character proportions, unconventional color palettes, and bizarre dreamlike details."
        ),
        "default_coder_addon": (
            "Surreal absurdist motion: weird unexpected visual gags, deadpan beats broken by bizarre sudden transformations, "
            "unconventional camera drifts, and expressive awkward timing. " + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
    "bold_graphic_cartoon": {
        "id": "bold_graphic_cartoon",
        "name": "Bold Graphic Cartoon",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original bold graphic 2D cartoon animation with strong geometric character designs, razor-clean silhouettes, "
            "thick black outlines, flat saturated colours, and minimal shading. Simple geometric facial features, "
            "expressive eyes, stylized hands, and clearly readable poses against bold colour-block backgrounds and "
            "dynamic graphic shapes. Sleek modern TV cartoon with unmistakable graphic identity."
        ),
        "default_story_addon": (
            "Write a punchy, visually iconic modern graphic cartoon with crystal-clear staging and bold visual gags. "
            "Shot visual_description & internal_details MUST specify strong geometric 2D cartoon illustration with thick black outlines, "
            "flat saturated colour blocks, crisp silhouettes, and simplified bold graphic backgrounds."
        ),
        "default_coder_addon": (
            "Bold graphic cartoon motion: ultra-snappy pose transitions, crisp geometric wipes, dynamic colour-block "
            "backdrops, bold speed lines, and razor-clean animation timing. " + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
    "horror_comedy_cartoon": {
        "id": "horror_comedy_cartoon",
        "name": "Horror-Comedy Cartoon",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original playful 2D horror-comedy cartoon animation. Characters blend cute cartoon proportions with "
            "unsettlingly funny details — oversized terrified eyes, twisted grins, exaggerated teeth, stretched mouths, "
            "and bizarre startled expressions. Dark atmospheric environments, eerie glowing lighting, dramatic long "
            "shadows, contrasting vibrant neon/acid accents, and dramatic facial close-ups. Spooky yet ridiculously funny."
        ),
        "default_story_addon": (
            "Write a spooky-silly horror-comedy cartoon balancing eerie suspenseful pauses with ridiculous absurd "
            "slapstick reactions (always playful, never realistic gore). Shot visual_description & internal_details MUST specify stylized 2D "
            "spooky cartoon art with dark atmospheric lighting, eerie glows, oversized terrified eyes, and vibrant contrasts."
        ),
        "default_coder_addon": (
            "Horror-comedy motion: eerie suspenseful camera creeps and flickering spooky glows (`ShortcliprStyles.glow`) "
            "shattered by sudden absurd slapstick scares (custom camera tremor, impact flash, rapid zoom-in, terrified tremble). "
            + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
    "dark_slapstick_cartoon": {
        "id": "dark_slapstick_cartoon",
        "name": "Dark Slapstick Cartoon",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original dark slapstick 2D cartoon with deceptively adorable, colourful characters — oversized heads, "
            "bright expressive eyes, and simple cute designs placed in chaotic, absurdly unlucky fictional mishaps. "
            "Bold outlines, saturated candy-bright colours, exaggerated impact poses, elastic body movements, and fast "
            "comedic visual punchlines. Always fictional, playful, and non-graphic."
        ),
        "default_story_addon": (
            "Write a mischievous, playful dark-slapstick cartoon contrasting adorable cheerful characters with chaotic, "
            "absurd cartoon mishaps and visual punchlines (strictly fictional and non-graphic). Shot visual_description & internal_details "
            "MUST specify cute colourful 2D cartoon characters with oversized heads, bold outlines, and saturated scenes."
        ),
        "default_coder_addon": (
            "Dark slapstick motion: crisp comedic timing, exaggerated impact poses, elastic cartoon bounces, comic dust "
            "bursts, impact flashes, and snappy reaction shots. "
            + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
    "wacky_rubber_faced_cartoon": {
        "id": "wacky_rubber_faced_cartoon",
        "name": "Wacky / Rubber-Faced Cartoon",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original wacky 2D cartoon animation with rubbery facial expressions and wildly exaggerated character "
            "proportions — long stretched faces, oversized noses, crooked teeth, enormous mouths, flexible eyebrows, "
            "tiny pupils, and exaggerated hand gestures. Colourful hand-drawn painted backgrounds, bold expressive "
            "outlines, extreme close-ups, distorted comic perspectives, and high-energy off-the-rails comedic timing."
        ),
        "default_story_addon": (
            "Write a high-energy, off-the-rails wacky cartoon where characters constantly shift into unexpected rubbery "
            "expressions and hilarious reaction poses. Shot visual_description & internal_details MUST specify colourful hand-drawn wacky 2D "
            "cartoon art with bold outlines, stretched rubbery faces, oversized noses/mouths, and vivid painted backdrops."
        ),
        "default_coder_addon": (
            "Wacky rubber-faced motion: bouncy elastic body movement, fast smear frames, "
            "extreme zoom close-ups, squash-and-stretch distortion, and high-energy comedic pacing. "
            + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
    "modern_digital_fantasy_cartoon": {
        "id": "modern_digital_fantasy_cartoon",
        "name": "Modern Digital / Fantasy Cartoon",
        "category": "comic",
        "department": "story",
        "style_id": "comic",
        "aesthetic_direction": (
            "Original modern digital 2D animated fantasy cartoon with imaginative character designs, distinctive "
            "silhouettes, vibrant luminous colours, and expressive facial animation. Polished stylized digital "
            "illustration with detailed magical/imaginative environments, dramatic lighting, oversized expressive eyes, "
            "playful magical visual effects, and dynamic sweeping camera work."
        ),
        "default_story_addon": (
            "Write an imaginative, polished modern digital fantasy cartoon with memorable original characters, magical "
            "atmosphere, and expressive personality. Shot visual_description & internal_details MUST specify contemporary stylized 2D digital "
            "animation art with vibrant colours, detailed imaginative environments, dramatic lighting, and expressive faces."
        ),
        "default_coder_addon": (
            "Modern digital fantasy motion: smooth expressive character motion, sweeping multi-plane parallax, luminous "
            "magical glows and sparkles (`ShortcliprStyles.glow`, `ShortcliprStyles.particles`), and dynamic camera moves. "
            + _UNIVERSAL_CARTOON_MOTION_ADDON
        ),
    },
}

VIDEO_FORMAT_PROFILES.update(COMIC_FORMAT_PROFILES)

# Reusable prompt engine for Styles 14–53 ("Anime, Characters & More"):
# (id, ui_name, subgroup, renderer_style_id, department, base_prompt, motion_technique)
_ANIME_AND_MORE_SPECS: tuple[tuple[str, str, str, str, str, str, str], ...] = (
    # 1. Anime and Japanese-inspired styles (14–20)
    (
        "retro_80s_anime", "Retro 80s Anime", "anime", "cinematic-editorial", "story",
        "Original 1980s-inspired Japanese 2D anime animation, traditional hand-painted cel aesthetic, detailed expressive character eyes, sharp facial features, dramatic shadows, rich vintage colour palette, painted backgrounds, subtle film grain, hand-drawn frame imperfections, cinematic camera angles, fluid character acting and nostalgic animation atmosphere. Original character designs only.",
        "Cinematic cel-anime pacing: deliberate dramatic close-ups, hair/clothing wind flutter, atmospheric light shafts, subtle vintage grain, and expressive unified character acting.",
    ),
    (
        "shonen_action_anime", "Shonen Action Anime", "anime", "comic", "story",
        "Original high-energy Japanese shonen-inspired 2D animation, dynamic character poses, sharp expressive eyes, dramatic facial expressions, energetic action choreography, powerful perspective, speed lines, impact frames, explosive visual effects, detailed character costumes, vibrant colour grading and cinematic action composition. Original character designs only.",
        "High-octane shonen action: rapid custom Canvas 2D speed lines, crisp custom impact flash & custom impact tremor impact frames, kinetic custom smear trails trails, energy glows, and dynamic camera push-ins.",
    ),
    (
        "shoujo_romantic_anime", "Shoujo / Romantic Anime", "anime", "cinematic-editorial", "story",
        "Original romantic shoujo-inspired 2D anime aesthetic, delicate character designs, large sparkling expressive eyes, elegant facial features, soft pastel colour palette, flowing hair, dreamy backgrounds, glowing light particles, floral motifs, gentle camera movement, emotional expressions and beautifully illustrated environments. Original character designs only.",
        "Dreamy romantic motion: floating pastel sparkles and petals (`ShortcliprStyles.particles`), soft radial light blooms (`glow`), gentle slow camera drifts, and tender emotional timing.",
    ),
    (
        "chibi_animation", "Chibi Animation", "anime", "comic", "story",
        "Original chibi-style 2D anime animation, oversized rounded heads, tiny bodies, miniature arms and legs, huge sparkling eyes, simplified facial features, adorable exaggerated expressions, playful bouncing movements, squash and stretch, bright pastel colours and cute comedic reactions. Original character designs only.",
        "Bouncy chibi motion: springy custom squash-and-stretch hops, sparkling comic reaction pops, energetic miniature wobbles, and bright pastel comedic timing.",
    ),
    (
        "bw_manga", "Black-and-White Manga", "anime", "line", "story",
        "Original black-and-white manga animation, expressive hand-inked character illustrations, bold black shadows, detailed cross-hatching, screentone textures, dramatic speed lines, cinematic manga panel compositions, expressive eyes, strong silhouettes, dynamic transitions and high-contrast monochrome visuals. Original character designs only.",
        "Manga panel animation: crisp monochrome contrast, halftone screentones, dramatic custom speed lines, snappy panel reveals, and stark ink impact frames.",
    ),
    (
        "watercolor_anime", "Watercolor Anime", "anime", "paper-cutout", "story",
        "Original hand-painted Japanese anime aesthetic, delicate watercolor backgrounds, visible brush textures, soft colour bleeding, organic ink outlines, natural environments, atmospheric lighting, subtle character movements, expressive hand-drawn faces, gentle wind effects and dreamy cinematic compositions. Original character designs only.",
        "Poetic watercolor motion: gentle drifting clouds and foliage, soft `watercolorBlob` atmospheric washes, subtle wind sway, sunbeams, and unhurried cinematic camera glides.",
    ),
    (
        "dark_seinen_anime", "Dark Seinen Anime", "anime", "70s-poster", "story",
        "Original dark seinen-inspired 2D anime, mature character proportions, detailed facial anatomy, intense psychological expressions, muted earthy colour palette, dramatic hard shadows, intricate environments, atmospheric lighting, cinematic close-ups, restrained character movement and serious dramatic tone. Original character designs only.",
        "Restrained psychological pacing: slow creeping camera tension, stark chiaroscuro lighting, subtle atmospheric dust/rain, and controlled intense close-up acting.",
    ),
    # 2. Vintage and classic cartoon aesthetics (21–26)
    (
        "upa_mid_century_modern", "UPA / Mid-Century Modern", "vintage", "risograph", "story",
        "Original 1950s mid-century modern 2D cartoon animation, minimalist geometric character designs, flat colour blocks, abstract backgrounds, elegant simplified shapes, unusual perspective, stylized character proportions, limited but intentional movement, clean graphic compositions, subtle vintage print texture and sophisticated retro colour palettes.",
        "Stylish limited animation: crisp geometric staging, intentional snappy pose holds, rhythmic mid-century graphic transitions, and clean flat colour-block shifts.",
    ),
    (
        "fleischer_vintage_cartoon", "Fleischer-Era Vintage Cartoon", "vintage", "comic", "story",
        "Original early 1930s theatrical cartoon aesthetic, hand-inked character outlines, rounded expressive faces, exaggerated eyes, flexible limbs, theatrical body language, vintage painted backgrounds, playful animation cycles, subtle film scratches, aged film grain and nostalgic hand-drawn visual imperfections.",
        "1930s theatrical bounce: continuous musical knee-bobbing rhythm, elastic rubber-limb cycles, theatrical gestures, and warm vintage film atmosphere.",
    ),
    (
        "60s_saturday_morning", "60s Saturday Morning Cartoon", "vintage", "comic", "story",
        "Original 1960s Saturday morning television cartoon aesthetic, bold clean outlines, simple character anatomy, flat saturated colours, minimal shading, painted backgrounds, economical limited animation, expressive poses, playful gestures, vintage television colour treatment and cheerful retro atmosphere.",
        "Cheerful 60s TV timing: snappy pose-to-pose transitions, crisp repeating background parallax pans, playful gesture accents, and upbeat retro comedic beats.",
    ),
    (
        "psychedelic_cartoon", "Psychedelic Cartoon", "vintage", "70s-poster", "story",
        "Original 1970s psychedelic 2D cartoon animation, swirling colourful patterns, fluid morphing characters, surreal environments, vibrating complementary colours, abstract geometric backgrounds, kaleidoscopic transitions, exaggerated facial expressions, flowing organic shapes and dreamlike visual movement.",
        "Hypnotic psychedelic flow: swirling kaleidoscopic custom radial burst / wave ribbons, smooth shape morphing (custom vertex morphing), vibrant colour shifts, and fluid dreamlike camera drifts.",
    ),
    (
        "90s_tv_cartoon", "90s TV Cartoon", "vintage", "comic", "story",
        "Original 1990s Western television cartoon aesthetic, bold black outlines, distinctive character silhouettes, expressive eyes and mouths, exaggerated proportions, saturated colours, hand-drawn digital cel appearance, punchy poses, fast comedic reactions, stylized backgrounds and nostalgic television animation texture.",
        "Punchy 90s TV comedy: bold squash-and-stretch snaps, fast reaction close-ups, crisp smear streaks, dynamic angle cuts, and high-energy Saturday-morning pacing.",
    ),
    (
        "silent_era_monochrome", "Silent-Era Monochrome Cartoon", "vintage", "line", "story",
        "Original silent-era black-and-white cartoon animation, monochrome hand-drawn characters, expressive theatrical gestures, exaggerated physical comedy, simple painted backgrounds, vintage film flicker, subtle scratches, high-contrast ink outlines, bouncy movement and expressive silent storytelling.",
        "Silent-era physical comedy: bouncy vintage motion, theatrical oversized gestures, subtle monochrome vignette/grain flicker, and crisp slapstick timing.",
    ),
    # 3. Comic book and graphic illustration (27–33)
    (
        "pop_art_comic", "Pop Art Comic", "comic_graphic", "comic", "engage",
        "Original pop-art comic animation, bold black ink outlines, Ben-Day halftone dot patterns, vibrant primary colours, dramatic comic compositions, oversized speech bubbles, graphic impact bursts, strong shadows, expressive character poses and animated comic-book transitions.",
        "Pop-art impact energy: bold custom Canvas 2D halftone dot overlays, spinning custom radial burst action backdrops, snappy comic-panel transitions, and graphic punch zooms.",
    ),
    (
        "graphic_novel", "Graphic Novel", "comic_graphic", "comic", "story",
        "Original graphic-novel-inspired 2D animation, detailed hand-inked characters, strong contour lines, sophisticated shadow rendering, cinematic composition, atmospheric environments, dramatic lighting, expressive facial details, illustrated textures and smooth transitions between graphic storytelling panels.",
        "Cinematic graphic-novel staging: slow dramatic parallax glides, sculpted ink shadows, atmospheric light beams, and smooth sequential panel-to-panel reveals.",
    ),
    (
        "ligne_claire", "Ligne Claire / Clear Line", "comic_graphic", "comic", "learn",
        "Original European clear-line comic animation, precise uniform black outlines, clean flat colour fills, minimal shading, carefully illustrated environments, balanced character proportions, highly readable compositions, crisp details, restrained character motion and elegant illustrated storytelling.",
        "Clear-line elegance: ultra-crisp uniform linework, smooth architectural parallax, restrained readable character motion, and spotless European album staging.",
    ),
    (
        "noir_comic", "Noir Comic", "comic_graphic", "70s-poster", "story",
        "Original noir graphic-comic animation, monochrome black-and-white palette, extreme chiaroscuro lighting, deep ink shadows, dramatic silhouettes, textured line work, atmospheric environments, cinematic camera framing, expressive faces and slow suspenseful movement.",
        "Suspenseful noir choreography: stark venetian/rim lighting beams, drifting rain or mist particles, dramatic shadow reveals, and slow brooding camera pushes.",
    ),
    (
        "risograph_print", "Risograph Print Animation", "comic_graphic", "risograph", "engage",
        "Original risograph-inspired 2D animation, layered spot-colour printing, visible paper grain, imperfect colour registration, rough ink textures, limited vibrant ink palette, handmade graphic illustrations, subtle print misalignment, flat character designs and frame-by-frame printed-paper movement.",
        "Tactile spot-ink print motion: crisp posterized frame rhythm (`ShortcliprStyles.posterize`), subtle overprint colour offset, paper grain texture, and bold graphic transitions.",
    ),
    (
        "woodcut_linocut", "Woodcut / Linocut", "comic_graphic", "engraving", "learn",
        "Original woodcut and linocut-inspired animation, bold carved-looking black outlines, rough handmade ink textures, simplified organic shapes, high-contrast compositions, visible engraving marks, limited earthy colours, layered print effects and handmade frame-by-frame movement.",
        "Hand-carved print animation: bold stark silhouettes, textured posterized movement (`posterize`), dramatic shadow contrast, and tactile block-print reveals.",
    ),
    (
        "newspaper_comic_strip", "Newspaper Comic Strip", "comic_graphic", "line", "story",
        "Original vintage newspaper comic-strip animation, hand-inked expressive characters, simple clean line work, minimal shading, sequential comic panels, subtle newsprint texture, monochrome or limited colours, clear visual storytelling, humorous facial expressions and simple frame-to-frame transitions.",
        "Comic-strip timing: crisp sequential panel beats, expressive deadpan-to-punchline reactions, warm newsprint paper texture, and clean snappy cuts.",
    ),
    # 4. Hand-painted and artistic animation (34–40)
    (
        "gouache_painting", "Gouache Painting Animation", "painterly", "cinematic-editorial", "story",
        "Original hand-painted gouache 2D animation, opaque layered paint textures, rich saturated colours, visible brush strokes, softly imperfect edges, illustrated character designs, painterly backgrounds, organic shapes, warm atmospheric lighting and subtle hand-painted frame variations.",
        "Painterly gouache motion: lush multi-plane parallax layers, warm directional sunbeams, soft organic breathing/sway, and tactile volumetric `shadedShape` brushwork.",
    ),
    (
        "chalk_pastel", "Chalk / Pastel Animation", "painterly", "paper-cutout", "story",
        "Original pastel and chalk-drawn 2D animation, soft dusty colour palette, visible chalk strokes, textured paper surfaces, smudged edges, hand-drawn character outlines, organic imperfect shapes, gentle shading, subtle drawing flicker and expressive illustrated movement.",
        "Soft pastel storybook motion: dusty floating motes, gentle organic `sketchPath` contours, subtle posterized hand-drawn warmth, and smooth drifting camera motion.",
    ),
    (
        "ink_wash", "Ink Wash Animation", "painterly", "engraving", "story",
        "Original East Asian ink-wash-inspired 2D animation, expressive black ink brush strokes, flowing watercolor diffusion, varying ink density, textured rice paper, minimalist compositions, atmospheric mist, organic character silhouettes, elegant brush movement and poetic environmental animation.",
        "Poetic ink-wash flow: drifting atmospheric mist bands, graceful brush-stroke reveals (custom progressive ink draw-on), serene slow parallax, and fluid minimalist elegance.",
    ),
    (
        "storybook_illustration", "Storybook Illustration", "painterly", "paper-cutout", "story",
        "Original illustrated storybook animation, charming hand-painted characters, whimsical proportions, warm pastel colours, textured paper, decorative illustrated environments, soft painterly lighting, delicate outlines, gentle character movements, magical atmosphere and expressive visual storytelling.",
        "Whimsical storybook motion: warm glowing fireflies/sparkles, gentle swaying foliage, charming character breathing/glides, and soft storybook page transitions.",
    ),
    (
        "art_nouveau", "Art Nouveau Animation", "painterly", "cinematic-editorial", "story",
        "Original Art Nouveau-inspired 2D animation, elegant flowing organic outlines, decorative floral motifs, intricate ornamental patterns, graceful character silhouettes, symmetrical compositions, muted jewel tones, vintage illustrated textures, flowing hair and fabric movements and sophisticated decorative backgrounds.",
        "Graceful ornamental motion: flowing whiplash curves (custom Bezier splines), rhythmic hair/fabric/floral sway, luminous jewel-tone glows, and elegant symmetrical staging.",
    ),
    (
        "folk_art", "Folk Art Animation", "painterly", "layered-paper", "story",
        "Original folk-art-inspired 2D animation, handcrafted decorative character designs, stylized flat figures, repeating geometric patterns, vibrant traditional-inspired colours, ornamental backgrounds, symmetrical compositions, simplified facial features, patterned costumes and rhythmic expressive movement.",
        "Rhythmic folk-tale motion: ornamental patterned layering, playful rhythmic bounces, decorative framing transitions, and charming storybook choreography.",
    ),
    (
        "pencil_sketch", "Pencil Sketch Animation", "painterly", "line", "story",
        "Original pencil-sketch 2D animation, visible graphite strokes, loose hand-drawn construction lines, imperfect contours, monochrome shading, expressive pencil marks, rough character drawings, textured paper backgrounds, subtle line boil and natural frame-by-frame sketch movement.",
        "Hand-sketched pencil animation: expressive `sketchPath` & custom progressive ink draw-on linework, subtle posterized line-boil energy, paper grain backdrop, and fluid gestural acting.",
    ),
    # 5. Experimental and mixed-media animation (41–47)
    (
        "paper_cutout", "Paper Cutout Animation", "mixed_media", "layered-paper", "story",
        "Original handmade paper-cutout animation, layered coloured paper characters, visible scissor-cut edges, subtle paper fibres, flat illustrated body parts, jointed puppet movement, layered paper environments, soft cast shadows, slight frame-by-frame imperfections and tactile handmade appearance.",
        "Cutout puppet depth: crisp `ShortcliprStyles.paperLayer` / `paperParallax` stacked planes with directional drop shadows and tactile posterized puppet motion.",
    ),
    (
        "silhouette_shadow_puppet", "Silhouette / Shadow Puppet", "mixed_media", "layered-paper", "story",
        "Original silhouette shadow-puppet animation, completely dark flat character silhouettes, expressive readable body poses, intricate cutout shapes, luminous coloured backgrounds, layered theatrical scenery, backlit compositions, graceful puppet movements and handcrafted shadow-play aesthetics.",
        "Theatrical shadow-play motion: razor-sharp dark silhouettes against luminous glowing backlit gradients, dramatic light shafts, and graceful theatrical parallax.",
    ),
    (
        "mixed_media_collage", "Mixed-Media Collage", "mixed_media", "layered-paper", "engage",
        "Original mixed-media collage animation, combination of illustrated characters, torn paper, vintage magazine clippings, photographic textures, newspaper print, hand-cut shapes, masking tape, layered paper surfaces and frame-by-frame collage movement. Playful handmade editorial aesthetic with intentionally imperfect edges.",
        "Tactile collage motion: snappy posterized stop-motion jumps (`posterize`), layered `paperLayer` cutouts with drop shadows, halftone textures, and playful editorial pop-ins.",
    ),
    (
        "rotoscope_animation", "Rotoscope Animation", "mixed_media", "cinematic-editorial", "story",
        "Original hand-drawn rotoscope-inspired animation, natural human movement translated into stylized 2D illustrations, realistic body mechanics, fluid gestures, expressive hand-drawn contours, controlled colour palette, slight frame-by-frame line variation and cinematic illustrated environments. Original characters only.",
        "Fluid naturalistic rotoscope motion: grounded realistic weight shifts, smooth continuous arcs, subtle hand-drawn contour variation, and cinematic camera tracking.",
    ),
    (
        "pixel_art_animation", "Pixel Art Animation", "mixed_media", "pixel-art", "engage",
        "Original pixel-art 2D animation, carefully arranged pixel grids, limited retro colour palette, expressive pixel characters, crisp pixel edges, sprite-based character movement, frame-by-frame pixel animation, retro game environments, pixelated visual effects and nostalgic 16-bit aesthetics.",
        "Crisp 16-bit sprite animation: pixel-snapped integer coordinates (`ShortcliprStyles.pixelSnap`), posterized sprite frame steps (`posterize`), retro multi-layer parallax scrolling, and arcade FX.",
    ),
    (
        "doodle_scribble", "Doodle / Scribble Animation", "mixed_media", "line", "engage",
        "Original hand-drawn doodle animation, spontaneous black marker lines, loose sketchy characters, simple expressive faces, rough imperfect outlines, playful scribbles, animated line transformations, white or paper-textured backgrounds, rapidly evolving hand-drawn shapes and energetic spontaneous movement.",
        "Spontaneous doodle energy: lively custom progressive ink draw-on draw-ons, energetic `sketchPath` marker lines, bouncy scribble transformations, and fast playful timing.",
    ),
    (
        "pop_up_book", "Pop-Up Book Animation", "mixed_media", "layered-paper", "story",
        "Original pop-up storybook animation, intricate layered paper environments, three-dimensional folded cardboard structures, paper characters emerging from pages, hinged paper mechanisms, decorative cutout shapes, soft realistic paper shadows, colourful illustrated surfaces and theatrical unfolding transitions.",
        "Theatrical pop-up unfolds: spring-driven vertical pop-up reveals (`ShortcliprStyles.spring`), stacked `paperLayer` depth planes with cast shadows, and smooth storybook tilts.",
    ),
    # 6. Modern digital and stylized animation (48–53)
    (
        "lineless_cartoon", "Lineless Cartoon", "modern_digital", "cinematic-editorial", "learn",
        "Original lineless 2D cartoon animation, characters constructed entirely from clean coloured shapes, no visible black outlines, smooth organic silhouettes, subtle colour transitions, expressive simplified faces, modern editorial illustration aesthetic, soft shadows and fluid character movement.",
        "Silky modern lineless motion: clean gradient-filled silhouettes (no black ink strokes), smooth spring easing, subtle multi-plane parallax, and polished editorial polish.",
    ),
    (
        "isometric_cartoon", "Isometric Cartoon", "modern_digital", "isometric-technical", "learn",
        "Original isometric 2D cartoon animation, fixed 30-degree perspective, miniature geometric environments, stylized buildings and objects, clean vector shapes, vibrant colours, simplified character designs, miniature world storytelling, smooth object movement and consistent isometric camera composition.",
        "Crisp 30° isometric diorama motion: living miniature vehicles/gears/props moving along isometric axes (`isoBox`/`isoProject`), gentle floating camera pan, and clean 3-face shading.",
    ),
    (
        "cel_shaded_animation", "Cel-Shaded Animation", "modern_digital", "cinematic-editorial", "story",
        "Original cel-shaded cartoon animation, stylized dimensional characters with flat colour regions, sharp shadow boundaries, graphic highlights, bold contour lines, simplified surface details, dynamic character poses, illustrated lighting and a seamless combination of 2D graphic aesthetics with dimensional depth.",
        "Dimensional cel-shaded motion: crisp 2-tone lit/shadow planes, bold rim highlights, dynamic camera angles, and smooth expressive character animation.",
    ),
    (
        "25d_parallax_animation", "2.5D Parallax Animation", "modern_digital", "cinematic-editorial", "story",
        "Original 2.5D illustrated animation, layered 2D characters and backgrounds arranged in dimensional depth, cinematic parallax movement, foreground and background separation, atmospheric perspective, smooth camera pans, illustrated textures, subtle lighting and depth-based transitions.",
        "Deep cinematic 2.5D parallax: distinct far (0.25x), midground (0.65x), and foreground (1.3x) depth speeds, aerial haze, motivated sunbeams, and sweeping camera pushes.",
    ),
    (
        "abstract_motion_graphics", "Abstract Motion Graphics", "modern_digital", "risograph", "engage",
        "Original abstract 2D motion graphics animation, geometric shapes, flowing lines, morphing objects, vibrant colour combinations, rhythmic movement, smooth transitions, dynamic composition, visual patterns, kinetic graphic elements and seamless looping animation. No characters required.",
        "Hypnotic kinetic graphics: smooth geometric morphs (custom vertex morphing), rhythmic beat-synced pulses (`Motion.pulse`), flowing `flowPath` ribbons, and sleek modern transitions.",
    ),
    (
        "stick_figure_animation", "Stick-Figure Animation", "modern_digital", "line", "engage",
        "Original expressive stick-figure 2D animation, minimalist black line characters, simple circular heads, clean hand-drawn outlines, exaggerated poses, fluid action movement, dynamic fight choreography, expressive body language, minimal backgrounds, simple visual storytelling and playful timing.",
        "High-energy stick-figure action: crisp expressive silhouettes, rapid custom smear trails & custom speed lines action choreography, snappy custom impact tremor & custom dust burst hits, and ultra-readable timing.",
    ),
)

_SUBGROUP_STORY_GUIDANCE: dict[str, str] = {
    "anime": "Plan cinematic anime framing, emotional close-ups, and strong visual atmosphere. When the film has characters, keep them 100% original (never copyrighted characters).",
    "vintage": "Plan classic vintage cartoon staging, readable silhouettes, and charming retro pacing. When the film has characters, keep them 100% original and use expressive theatrical acting.",
    "comic_graphic": "Plan bold comic-book/graphic-novel panel compositions, crisp ink contrast, and striking graphic silhouettes.",
    "painterly": "Plan rich hand-painted atmospheric compositions, tactile textures, poetic lighting, and warm expressive storytelling.",
    "mixed_media": "Plan tactile handmade/experimental visual staging that celebrates physical craft, layered depth, or distinctive animation technique.",
    "modern_digital": "Plan sleek contemporary digital animation staging with crystal-clear focal hierarchy, vibrant colour design, and kinetic precision.",
}

ANIME_AND_MORE_PROFILES: dict[str, dict[str, Any]] = {
    fid: {
        "id": fid,
        "name": ui_name,
        "category": "anime_more",
        "subgroup": subgroup,
        "department": dept,
        "style_id": renderer_style_id,
        "aesthetic_direction": base_prompt,
        "default_story_addon": (
            f"{_SUBGROUP_STORY_GUIDANCE[subgroup]} Every shot visual_description & Canvas 2D craft MUST reflect: {base_prompt}"
        ),
        "default_coder_addon": (
            f"{motion_cue} Keep any character drawn as ONE solid, connected figure (never detached floating pieces). "
            "Respect depth parallax, occlusion ordering, and motivated lighting."
        ),
    }
    for fid, ui_name, subgroup, renderer_style_id, dept, base_prompt, motion_cue in _ANIME_AND_MORE_SPECS
}

VIDEO_FORMAT_PROFILES.update(ANIME_AND_MORE_PROFILES)

# 20 Educational, Explainer, Documentary, History & Mystery Styles
# (id, ui_name, category, renderer_style_id, department, base_prompt, motion_technique)
_EDU_AND_DOC_SPECS: tuple[tuple[str, str, str, str, str, str, str], ...] = (
    # Educational & Explainers (10)
    (
        "whiteboard_draw_along", "Whiteboard Draw-Along", "educational", "line", "learn",
        "Original crisp 2D whiteboard explainer animation on clean warm-white paper/board. Expressive black ink marker outlines with selective vibrant highlighter accents (cobalt blue, coral red, amber gold), clear hand-drawn diagrams, icons, arrows, and uncluttered teaching composition designed for mobile readability.",
        "Real-time marker draw-on animation using custom Canvas 2D progressive stroke-reveal and hand-drawn marker paths, progressive step-by-step diagram reveals, bouncing callout arrows, and crisp highlighter sweeps (`kineticHighlight`).",
    ),
    (
        "animated_vector_explainer", "Animated Vector Explainer", "educational", "cinematic-editorial", "learn",
        "Original modern science & concept 2D vector explainer animation. Bold flat-to-volumetric geometric silhouettes, vibrant high-contrast colour coding, clean layered backgrounds, the real mechanism or scientific metaphor, luminous glow accents, and crystal-clear visual hierarchy. Add a character only when the topic needs a person.",
        "Fluid modern explainer motion: spring-eased icon/object entrances (`spring`), smooth scale transitions, glowing energy/data flows (`flowPath`), subtle multi-plane parallax, and spotless uncluttered framing.",
    ),
    (
        "inside_look_cutaway", "Inside-Look Cutaway", "educational", "cinematic-editorial", "learn",
        "Original 2D cross-section & mechanical/anatomical cutaway illustration. Clean outer casing sliced open to reveal detailed internal chambers, gears, valves, organs, or circuits in colour-coded layers, rich volumetric shading, crisp callout brackets, and luminous flow indicators.",
        "Live internal-mechanism animation: animated fluid/signal streams along `flowPath`, rotating gears/pistons, magnifying `ShortcliprStyles.zoomLens` callouts, and `calloutBracket` labels synced to narration.",
    ),
    (
        "data_money_infographics", "Data, Money & Infographics", "educational", "risograph", "learn",
        "Original Swiss-editorial 2D infographic & data visualization animation. High-contrast typographic hierarchy, crisp animated bar/line charts, stacked scale comparisons, clean grid backgrounds, metallic gold/emerald/coral stat highlights, and razor-sharp visual clarity.",
        "Kinetic data choreography: animated charts (`ShortcliprStyles.animatedChart`), `compareCard` side-by-side scale jumps, `graphGrid` backdrops, spring-driven number/bar growth, and punchy stat reveals.",
    ),
    (
        "dark_keynote_motion", "Dark Keynote Motion", "educational", "70s-poster", "engage",
        "Original dark-mode keynote motion graphics animation. Deep obsidian/midnight slate canvas, sleek frosted glass cards, razor-sharp bold typography, luminous electric cyan/amber/violet rim glows, minimal geometric accents, and premium product-launch polish.",
        "Sleek dark-keynote choreography: smooth `glassCard` slides, `kineticHighlight` sweeps, glowing `flowPath` connectors, subtle bokeh particles, and buttery cubic-bezier camera pushes.",
    ),
    (
        "technical_blueprint_systems", "Technical Blueprint & Systems", "educational", "blueprint", "learn",
        "Original precision technical blueprint & CAD engineering 2D animation. Deep Prussian blueprint grid, crisp white and cyan drafting lines, exploded mechanical/architectural assemblies, callout leader lines, glowing electrical/data pulses, and crisp isometric details.",
        "Engineering CAD motion: animated `graphGrid`, exploded part separations, pulsing `flowPath` circuit signals, rotating schematic gauges, `hudReticle` target locks, and clean `calloutBracket` annotations.",
    ),
    (
        "animated_maps_geography", "Animated Maps & Geography", "educational", "cinematic-editorial", "learn",
        "Original animated cartographic & geography documentary 2D illustration. Crisp stylized continents, terrain contours, oceanic depth shading, highlighted territory borders, glowing travel/trade routes, compass accents, and clear geopolitical focal framing.",
        "Cartographic motion: animated route lines via custom progressive ink draw-on & `flowPath`, glowing pulsing location pins, smooth sweeping map camera zooms (`cameraRig`), and clean territory highlight fills.",
    ),
    (
        "space_cosmic_scale", "Space & Cosmic Scale", "educational", "70s-poster", "learn",
        "Original cosmic scale-journey 2D illustration. Deep starfield cosmos, luminous planetary atmospheres, glowing nebulae, orbital rings, dramatic solar rim-lighting, and awe-inspiring continuous scale comparisons from subatomic particles to galaxy clusters.",
        "Continuous cosmic scale choreography: smooth deep-space camera push/pull zoom transitions, orbiting bodies, shimmering starfield `particles`, glowing planetary halos (`glow`), and dramatic light shafts.",
    ),
    (
        "visual_quiz_brain_teaser", "Visual Quiz & Brain Teaser", "educational", "risograph", "engage",
        "Original high-retention 2D visual quiz & puzzle animation. Bold high-contrast game-show cards, crisp A/B/C visual choices, clean visual riddle staging, vibrant accent colours, uncluttered countdown space, and unmistakable answer-reveal spotlight.",
        "Interactive quiz pacing: animated countdown progress bar, ticking suspense pulse (`Motion.pulse`), bouncy option card reveals (`stagger`), and celebratory custom impact flash + sparkle burst on the answer reveal.",
    ),
    (
        "sports_tactical_breakdown", "Sports & Tactical Breakdown", "educational", "blueprint", "engage",
        "Original overhead 2D sports tactical analysis animation. Crisp stylized pitch/court geometry, high-contrast team player markers, glowing passing triangles, highlighted press/space zones, dashed movement arrows, and clean broadcast sports-analytics aesthetic.",
        "Tactical play choreography: smooth player marker movement along custom path interpolation, animated passing lanes (`flowPath`), expanding zone-control highlights, `hudReticle` focus locks, and crisp play-by-play pauses.",
    ),
    # Documentary, History & Mystery (10)
    (
        "archival_parchment_history", "Archival Parchment History", "documentary", "engraving", "learn",
        "Original vintage hand-drawn historical documentary 2D animation. Warm textured archival parchment aesthetic, expressive ink outlines, earthy ochre/sepia/crimson washes, dramatic side-lighting, dusty sun-drenched historic scenes, and cinematic documentary framing.",
        "Historical documentary motion: slow authoritative camera glides, drifting dust/smoke motes (`particles`), subtle warm vignette, timeline progress tracks (`timelineTrack`), and stately cross-fade transitions.",
    ),
    (
        "engraved_science_archive", "Engraved Science & Archive", "documentary", "engraving", "learn",
        "Original 19th-century copperplate scientific engraving 2D animation. Fine directional crosshatching, antique botanical/astronomical/anatomical plate composition, cream cotton-paper texture, sepia ink linework, and selective delicate hand-tinted watercolour washes.",
        "Archival plate animation: delicate custom progressive ink draw-on ink drawing, subtle magnifying `zoomLens` inspection sweeps, gentle orbital/mechanical rotations, and warm museum lighting.",
    ),
    (
        "cyberpunk_neon_scifi", "Cyberpunk & Neon Sci-Fi", "documentary", "70s-poster", "story",
        "Original futuristic 2D cel-shaded cyberpunk & sci-fi animation. Rain-soaked neon megacities, glowing cyan and magenta holographic UIs, dark reflective wet surfaces, dramatic backlit silhouettes, flying transit streaks, and sleek high-contrast futuristic atmosphere.",
        "Neon sci-fi motion: glowing `neonGrid` perspectives, falling rain streaks (`drawImageAtmosphere`), pulsing `hudReticle` & `glassCard` holograms, additive `glow` blooms, and kinetic camera pushes.",
    ),
    (
        "creeping_horror_dread", "Creeping Horror & Dread", "documentary", "70s-poster", "story",
        "Original unsettling 2D horror-suspense animation. Claustrophobic vertical composition, deep chiaroscuro shadows, harsh flickering flashlight/lantern beams, cold desaturated blue and sickly green colour grading, eerie silhouettes, grainy film texture, and high suspense.",
        "Suspenseful horror pacing: slow creeping camera zoom-ins, flickering `lightBeam` & `glow` instability, drifting fog/dust particles, sudden tense stillness, and sharp custom impact tremor scare beats.",
    ),
    (
        "unsolved_mystery_true_crime", "Unsolved Mystery & True Crime", "documentary", "70s-poster", "story",
        "Original investigative mystery & true-crime documentary 2D animation. Moody noir shadows, warm desk-lamp spotlights, pinned evidence-board silhouettes, red-string clue connections, misty night streets, dramatic silhouette framing, and cinematic tension.",
        "Investigative documentary motion: animated clue-connection threads (custom progressive ink draw-on), sweeping spotlight `lightBeam`, slow rack-focus camera pushes, `timelineTrack` timestamps, and moody atmospheric haze.",
    ),
    (
        "myth_folklore_fable", "Myth, Folklore & Fable", "documentary", "paper-cutout", "story",
        "Original timeless illustrated folklore & mythic fable 2D animation. Rich warm golden-hour lighting, legendary creatures and heroic silhouettes, ornate storybook landscapes, glowing magical embers, atmospheric mist, and poetic epic visual storytelling.",
        "Epic fable motion: sweeping multi-plane landscape parallax, drifting golden embers/fireflies (`particles`), volumetric sunbeams (`lightBeam`), and graceful unified character motion.",
    ),
    (
        "cut_paper_documentary", "Cut-Paper Documentary", "documentary", "layered-paper", "learn",
        "Original tactile cut-paper diorama documentary 2D animation. Stacked coloured cardstock planes with visible matte paper texture, crisp directional drop shadows, warm backlit atmospheric depth, and handcrafted editorial magazine-cutout storytelling.",
        "Tactile diorama parallax: stacked `ShortcliprStyles.paperLayer` and `paperParallax` depth planes moving at distinct speeds, crisp cast shadows, and smooth theatrical scene transitions.",
    ),
    (
        "what_if_science_simulation", "What-If Science Simulation", "documentary", "cinematic-editorial", "learn",
        "Original dramatic 2D hypothetical 'What-If' science simulation animation. High-contrast planetary/environmental disaster or futuristic scenario staging, bold before-and-after visual contrast, glowing physics indicators, dramatic lighting, and high-stakes visual clarity.",
        "Dynamic simulation motion: escalating environmental evolution across the shot, `compareCard` before/after splits, animated physics arcs (`parabola`), shockwave rings, and energetic camera pulls.",
    ),
    (
        "architecture_city_evolution", "Architecture & City Evolution", "documentary", "isometric-technical", "learn",
        "Original 2D architectural & urban time-lapse transformation illustration. Crisp isometric/elevation buildings, shifting daylight-to-dusk skies, evolving city skylines across historical eras, clean structural silhouettes, and living miniature street activity.",
        "Time-lapse construction choreography: spring-driven rising buildings (`spring`), smoothly shifting sky lighting gradients, living miniature vehicles along custom path interpolation, and `timelineTrack` era markers.",
    ),
    (
        "news_event_recap", "News & Event Recap", "documentary", "risograph", "engage",
        "Original punchy editorial news & event recap 2D motion graphics. High-contrast magazine broadcast layout, bold graphic colour blocks, crisp timeline markers, callout brackets, clean illustrated event scenes, and fast authoritative visual pacing.",
        "Editorial broadcast choreography: snappy `timelineTrack` milestones, `calloutBracket` & `kineticHighlight` emphasis, crisp wipe transitions, and energetic headline-driven camera cuts.",
    ),
)

EDU_AND_DOC_PROFILES: dict[str, dict[str, Any]] = {
    fid: {
        "id": fid,
        "name": ui_name,
        "category": cat,
        "department": dept,
        "style_id": renderer_style_id,
        "aesthetic_direction": base_prompt,
        "default_story_addon": (
            f"Plan high-retention vertical storytelling tailored for `{ui_name}`: clear visual hierarchy, uncluttered "
            f"mobile framing, and strong visual progression across every beat. Every shot visual_description & Canvas 2D craft MUST reflect: {base_prompt}"
        ),
        "default_coder_addon": (
            f"{motion_cue} Keep any character drawn as ONE solid connected figure (never detached floating pieces). "
            "Respect depth parallax, occlusion ordering, and crisp mobile-readable staging."
        ),
    }
    for fid, ui_name, cat, renderer_style_id, dept, base_prompt, motion_cue in _EDU_AND_DOC_SPECS
}

VIDEO_FORMAT_PROFILES.update(EDU_AND_DOC_PROFILES)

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
    """Resolve explicit UI style cards or legacy clip types; keep AI Auto completely free."""
    raw_type = (clip_type or "").strip()
    lowered_type = raw_type.lower()

    if lowered_type in _FORMAT_BY_UI_NAME and _FORMAT_BY_UI_NAME[lowered_type] != "ai_auto":
        format_key = _FORMAT_BY_UI_NAME[lowered_type]
        return dict(VIDEO_FORMAT_PROFILES[format_key])

    clean_style = (visual_style or "").split("|", 1)[0].strip()
    if clean_style.lower() in _FORMAT_BY_UI_NAME and _FORMAT_BY_UI_NAME[clean_style.lower()] != "ai_auto":
        return dict(VIDEO_FORMAT_PROFILES[_FORMAT_BY_UI_NAME[clean_style.lower()]])

    if lowered_type in _LEGACY_CLIP_TYPE_TO_FORMAT:
        return dict(VIDEO_FORMAT_PROFILES[_LEGACY_CLIP_TYPE_TO_FORMAT[lowered_type]])

    # AI Auto: do NOT force a fixed format via keyword matching — let the AI freely invent
    # the best visual style, medium, palette, and staging for the user's exact topic.
    return dict(VIDEO_FORMAT_PROFILES["ai_auto"])


# Languages that passed the forced look check. Failed languages stay unmapped.
PASSED_LOOK_LANGUAGES: frozenset[str] = frozenset({
    "cosmos",
    "editorial",
    "cartoon_world",
    "isometric",
    "paper_cutout",
    "blueprint_schematic",
    "tech_glass",
    "noir_documentary",
    "anatomical_bio",
    "retro_pixel_arcade",
    "storybook_myth",
})

# Passing format id -> existing visual language. AI Auto is intentionally absent.
FORMAT_LANGUAGE_BY_ID: dict[str, str] = {
    "grotesque_cartoon": "cartoon_world",
    "tex_avery_wild_take": "cartoon_world",
    "modern_expressive_cartoon": "cartoon_world",
    "angular_chaotic_cartoon": "cartoon_world",
    "deadpan_to_chaotic_comedy": "cartoon_world",
    "bold_graphic_cartoon": "cartoon_world",
    "horror_comedy_cartoon": "cartoon_world",
    "dark_slapstick_cartoon": "cartoon_world",
    "modern_digital_fantasy_cartoon": "cartoon_world",
    "bw_manga": "cartoon_world",
    "psychedelic_cartoon": "cartoon_world",
    "90s_tv_cartoon": "cartoon_world",
    "silent_era_monochrome": "cartoon_world",
    "graphic_novel": "cartoon_world",
    "ligne_claire": "cartoon_world",
    "cel_shaded_animation": "cartoon_world",
    "graphic_novel_cinema": "cartoon_world",
    "paper_cutout": "paper_cutout",
    "cut_paper_documentary": "paper_cutout",
    "tactile_paper_diorama": "paper_cutout",
    "folk_art": "paper_cutout",
    "storybook_illustration": "storybook_myth",
    "atmospheric_25d_illustration": "storybook_myth",
    "isometric_miniature_cinema": "isometric",
    "architecture_city_evolution": "isometric",
    "pixel_art_animation": "retro_pixel_arcade",
    "cinematic_pixel_art": "retro_pixel_arcade",
    "technical_blueprint_systems": "blueprint_schematic",
    "cinematic_blueprint_drafting": "blueprint_schematic",
    "sports_tactical_breakdown": "blueprint_schematic",
    "space_cosmic_scale": "cosmos",
    "animated_vector_explainer": "editorial",
    "dark_keynote_motion": "editorial",
    "animated_maps_geography": "editorial",
    "visual_quiz_brain_teaser": "editorial",
    "news_event_recap": "editorial",
    "kinetic_editorial_motion": "editorial",
    "generative_art_cinema": "editorial",
    "abstract_motion_graphics": "editorial",
    "pencil_sketch": "editorial",
    "doodle_scribble": "editorial",
    "risograph_print": "editorial",
    "retro_risograph_print": "editorial",
    "archival_parchment_history": "editorial",
    "25d_parallax_animation": "editorial",
    "editorial_2d_cinema": "editorial",
    "retro_futurist_illustration": "editorial",
    "cyberpunk_neon_scifi": "tech_glass",
    "creeping_horror_dread": "noir_documentary",
    "unsolved_mystery_true_crime": "noir_documentary",
    "neon_noir_motion": "noir_documentary",
    "inside_look_cutaway": "anatomical_bio",
}


def locked_visual_language_for_format(
    clip_type: str | None = None,
    visual_style: str | None = None,
    format_profile: dict[str, Any] | None = None,
) -> str | None:
    """Return the locked visual language for a passing format, or None for AI Auto / unmapped formats."""
    profile = format_profile or resolve_video_format(clip_type=clip_type, visual_style=visual_style)
    if profile.get("ai_auto") or str(profile.get("id") or "") == "ai_auto":
        return None
    language = FORMAT_LANGUAGE_BY_ID.get(str(profile.get("id") or ""))
    if language in PASSED_LOOK_LANGUAGES:
        return language
    raw = (clip_type or visual_style or "").split("|", 1)[0].strip()
    if raw:
        by_name = FORMAT_LANGUAGE_BY_ID.get(_FORMAT_BY_UI_NAME.get(raw.lower(), ""))
        if by_name in PASSED_LOOK_LANGUAGES:
            return by_name
    return None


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
    raw_story = (
        str(override.get("story_prompt_addon") or "").strip()
        if isinstance(override, dict) and str(override.get("story_prompt_addon") or "").strip()
        else str(result.get("default_story_addon") or "")
    )
    raw_coder = (
        str(override.get("coder_prompt_addon") or "").strip()
        if isinstance(override, dict) and str(override.get("coder_prompt_addon") or "").strip()
        else str(result.get("default_coder_addon") or "")
    )

    # Append any user-selected composable style controls (`expr`, `move`, `bg`, `tone`)
    modifiers = extract_style_modifiers((project or {}).get("visual_style"))
    art_extras: list[str] = []
    story_extras: list[str] = []
    coder_extras: list[str] = []
    for mod_key, mod_val in modifiers.items():
        spec = STYLE_MODIFIER_PROMPTS.get(mod_key, {}).get(mod_val)
        if not spec:
            continue
        if spec.get("art"):
            art_extras.append(spec["art"])
        if spec.get("story"):
            story_extras.append(spec["story"])
        if spec.get("motion"):
            coder_extras.append(spec["motion"])
    if art_extras:
        raw_aesthetic = (raw_aesthetic + "\n" + " ".join(art_extras)).strip()
    if story_extras:
        raw_story = (raw_story + "\n" + " ".join(story_extras)).strip()
    if coder_extras:
        raw_coder = (raw_coder + "\n" + " ".join(coder_extras)).strip()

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
