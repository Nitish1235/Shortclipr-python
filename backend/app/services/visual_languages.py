"""14-Language Visual Language Engine & Promptualizer for ShortClipr.

Maps any single user topic prompt into one of 14 distinct, studio-grade pure-code
visual languages backed by `StudioKit`, `StudioCam`, `ComicRig`, `DrawGrammar`,
and `MotionFX` — with zero image generation.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class VisualLanguageSpec:
    id: str
    name: str
    best_for: str
    default_palette: dict[str, str]
    backdrop_call: str
    primitives: str
    art_direction: str


VISUAL_LANGUAGES: dict[str, VisualLanguageSpec] = {
    "cosmos": VisualLanguageSpec(
        id="cosmos",
        name="Cosmic Luminous (Kurzgesagt)",
        best_for="Space, black holes, physics, quantum mechanics, astronomy, futurism, cosmic scale",
        default_palette={
            "bg": "#060818", "bg2": "#13163A", "ink": "#FFFDF8",
            "primary": "#38BDF8", "accent": "#FFB703", "secondary": "#9333EA",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'cosmos', palette)",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'cosmos', palette)` — deep nebula + 3-layer twinkling starfield\n"
            "- `StudioKit.warpedGrid(g, env, t, [{ x, y, strength, radius }], { color, alpha })` — live gravity-warped spacetime mesh\n"
            "- `StudioKit.sphere3D(g, x, y, r, { litColor, midColor, darkColor, rimColor, outerGlow, drawSurface(g, r) })`\n"
            "- `StudioKit.glowRing(g, x, y, rx, ry, tilt, t, { pass: 'back'|'front', innerColor, midColor, outerColor })`\n"
            "- `StudioKit.bezelDial(g, x, y, r, { handMin, handSec, accent })`\n"
            "- `StudioKit.studioCard(g, x, y, w, h, { accent, kicker, value, subtitle, progress })`\n"
            "- `StudioKit.flowArrow(g, [x0,y0], [cx,cy], [x1,y1], progress, { color, dashed })`"
        ),
        art_direction=(
            "Use deep luminous space with additive glow rings (draw `pass:'back'` BEFORE sphere3D, `pass:'front'` AFTER), "
            "subtle warped spacetime grids, crisp metallic dials/telemetry, and frosted dark-glass comparison cards."
        ),
    ),
    "editorial": VisualLanguageSpec(
        id="editorial",
        name="Editorial Paper & Data (Vox / NYT)",
        best_for="Finance, compound interest, economics, macro data, journalism, policy, statistics, business comparisons",
        default_palette={
            "bg": "#F7F2E7", "bg2": "#EAE0CE", "ink": "#1C1917",
            "primary": "#0F766E", "accent": "#D9381E", "secondary": "#1E3A8A",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'editorial', palette)",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'editorial', palette)` — archival paper grain + masthead rules\n"
            "- `StudioKit.lineChart(g, x, y, w, h, seriesList, progress, { theme: 'editorial', maxY, yFormatter, xLabels })`\n"
            "- `StudioKit.studioCard(g, x, y, w, h, { theme: 'editorial', accent, kicker, value, subtitle, progress })`\n"
            "- `StudioKit.highlighterSweep(g, x, y, w, h, progress, '#FDE047')`\n"
            "- `StudioKit.flowArrow(g, [x0,y0], [cx,cy], [x1,y1], progress, { color, dashed })`\n"
            "- `StudioKit.titleBanner(g, env, title, subtitle, { lightBg: true, accent })`"
        ),
        art_direction=(
            "Warm archival paper with high-contrast dark ink typography (`lightBg: true`), emerald vs. vermilion data series, "
            "animated chart curves with live value pills, and crisp offset-shadow summary cards."
        ),
    ),
    "cartoon_world": VisualLanguageSpec(
        id="cartoon_world",
        name="Cartoon Storybook Worlds & Characters",
        best_for="Daily habits, procrastination, sleep, productivity, relationships, comedy, pets, everyday human stories",
        default_palette={
            "bg": "#FDF3E1", "bg2": "#F5DEC0", "ink": "#23192D",
            "primary": "#E07A5F", "accent": "#3D6B5E", "secondary": "#F2CC8F",
        },
        backdrop_call="StudioKit.roomBackdrop(g, env, t, roomTheme) // 'cozy_living_room' | 'night_bedroom' | 'sunny_park'",
        primitives=(
            "- `StudioKit.roomBackdrop(g, env, t, 'cozy_living_room' | 'night_bedroom' | 'sunny_park')` (floor line at `env.H * 0.72`)\n"
            "- `ComicRig.drawCharacter(g, x, y, spec, acting)` — origin `(x, y)` is FEET on floor; place with `STAGE_GEO.frameChar(shotScale)`\n"
            "  - **Unique FaceDNA (`spec.dna`)**: sculpt a bespoke face per character while keeping full auto-blink/gaze/lip-sync/expression control:\n"
            "    `dna: { headWidth: 0.8..1.2, headHeight: 0.86..1.2, jawWidth: 0.35..1.05, cheekFullness: 0.7..1.25, chinRoundness: 0.1..1.0, eyeShape: 'round'|'almond'|'narrow'|'minimal_dot'|'wide_oval', noseShape: 'button'|'sharp_anime'|'straight_bridge'|'minimal_shadow'|'wide_round'|'hooked', browWeight: 0.6..1.7, wrinkles: 0..1, mustache: 'none'|'handlebar'|'walrus'|'thin', beard: 'none'|'stubble'|'goatee'|'full', glasses: 'none'|'round'|'square', hat: 'none'|'toque'|'beanie'|'fedora'|'cap'|'crown'|'hood'|'helmet'|'wizard', hatColor, renderStyle: 'cel_ink'|'editorial_flat'|'painterly_soft'|'anime_crisp' }` (plus `hairStyle: 'short_messy'|'spiky'|'pompadour'|'swept'|'bob'|'long_wavy'|'curly'|'bun'|'bun_bangs'|'ponytail'|'bald'` and optional `spec.drawOverlay(g, anchors, acting)` for scars/monocles/earrings)\n"
            "  - `expr`: 'neutral'|'happy'|'laugh'|'shock'|'panic'|'rage'|'smug'|'sad'|'deadpan'|'determined'|'curious'|'worried'|'angry'\n"
            "  - `pose`: 'idle'|'hold_prop'|'hands_on_head'|'point'|'hands_up'|'hands_on_hips'|'walk'|'recoil'|'shrug'|'wave'|'talk'|'think'|'reach'|'cheer'|'run'\n"
            "- `ComicRig.drawPet(g, x, y, { species: 'dog'|'cat'|'fox', fur, belly, collar }, { t, scale: 1.3, expr: 'happy'|'shock'|'proud'|'sad' })`\n"
            "- `StudioKit.speechBubble(g, x, y, 'Line 1\\nLine 2', { w, h })` — place its bottom edge above the character's head so it NEVER covers the face!\n"
            "- `StudioKit.studioCard(g, env.W / 2, y, env.W * 0.8, 148, { accent, kicker, value, subtitle })` — only for a real stat, never over a character"
        ),
        art_direction=(
            "When characters or pets are on screen, ground them and the furniture firmly on the floor (below `env.H * 0.72`). Change `expr` and `pose` dramatically "
            "across acts to tell an emotional arc. Keep `speechBubble` cleanly above the hair, never overlapping eyes. "
            "Tell the moment through the subjects the plan lists. Draw a character only when that shot lists one; furniture, props, and the room can carry a shot with no person. Do not cover a scene with diagrams."
        ),
    ),
    "isometric": VisualLanguageSpec(
        id="isometric",
        name="Isometric 2.5D Diorama",
        best_for="Cities, supply chains, canals/shipping, real estate, factories, server farms, infrastructure, macro systems",
        default_palette={
            "bg": "#0F172A", "bg2": "#1E293B", "ink": "#F8FAFC",
            "primary": "#38BDF8", "accent": "#F59E0B", "secondary": "#10B981",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'isometric', palette)",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'isometric', palette)` — slate diorama studio + subtle isometric diamond grid\n"
            "- `StudioKit.isoProj(ix, iy, iz, env.W / 2, env.H * 0.5, scale)` -> `[sx, sy]` (anchor origin at the stage center)\n"
            "- `StudioKit.isoBox(g, ix, iy, iz, w, d, h, env.W / 2, env.H * 0.5, scale, color)` — 3D shaded isometric block/building/container/hull\n"
            "- `StudioKit.flowArrow(g, [x0,y0], [cx,cy], [x1,y1], progress, { color })`\n"
            "- `StudioKit.studioCard(g, env.W / 2, y, env.W * 0.8, 160, { accent, kicker, value, subtitle })`"
        ),
        art_direction=(
            "Build a rich, centered 2.5D isometric diorama anchored at `(env.W / 2, env.H * 0.5)` using multi-color `isoBox` stacks "
            "(back-to-front painter's order: increasing `ix + iy`), animated flow markers, and at most one telemetry card when a real number matters."
        ),
    ),
    "paper_cutout": VisualLanguageSpec(
        id="paper_cutout",
        name="Layered Paper-Cutout Shadowbox (TED-Ed)",
        best_for="Ocean voyages, nature, folklore, geography, ecology, animal migrations, poetic journeys, cultural stories",
        default_palette={
            "bg": "#10213D", "bg2": "#1E3A5F", "horizon": "#C47E52",
            "ink": "#FFFDF8", "primary": "#2A9D8F", "accent": "#E9C46A",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'paper_cutout', palette)",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'paper_cutout', palette)` — twilight craft-paper sky + fiber grain\n"
            "- `StudioKit.paperWave(g, env, yBase, amp, freq, phase, color)` — layered paper ocean/hills with cast drop-shadows\n"
            "- `StudioKit.styledPath(g, svgD, x, y, scale, { mode: 'paper', color, rimColor, rot })` — ANY custom SVG Path2D silhouette as a physical paper cutout!\n"
            "- `StudioCam.apply(g, env, { x, y, zoom }, depth, fn)` — 4-plane parallax (`0.3` far, `0.65` mid, `1.0` hero, `1.25` foreground)\n"
            "- `StudioKit.studioCard(g, env.W / 2, y, env.W * 0.8, 150, { accent: '#E9C46A', kicker, value, subtitle })`"
        ),
        art_direction=(
            "Stack 4–5 overlapping `paperWave` planes with distinct tints and realistic drop shadows, place custom `styledPath(..., { mode:'paper' })` "
            "silhouettes (boats, birds, trees, islands, creatures) between the wave layers, and drift them with `StudioCam` parallax."
        ),
    ),
    "whiteboard": VisualLanguageSpec(
        id="whiteboard",
        name="Whiteboard Ink & Watercolor Sketch",
        best_for="Psychology, cognitive biases, mental models, study techniques, math, step-by-step frameworks, tutorials",
        default_palette={
            "bg": "#FCFBF7", "bg2": "#F3EFE4", "ink": "#1E293B",
            "primary": "#0D9488", "accent": "#F97316", "secondary": "#FDE047",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'whiteboard', palette)",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'whiteboard', palette)` — warm drafting dot-grid paper\n"
            "- `StudioKit.watercolorWash(g, x, y, rx, ry, color, alpha, seed)` — soft organic watercolor splash behind sketches\n"
            "- `StudioKit.styledPath(g, svgD, x, y, scale, { mode: 'ink_reveal', progress, ink: '#1E293B', fillColor, approxLength })` — live hand-drawn stroke reveal!\n"
            "- `StudioKit.highlighterSweep(g, x, y, w, h, progress, '#FDE047')` — marker highlight sweep behind keywords\n"
            "- `StudioKit.titleBanner(g, env, title, subtitle, { lightBg: true, accent: '#0D9488' })`"
        ),
        art_direction=(
            "Keep the canvas crisp and airy (`lightBg: true`), pair live `ink_reveal` SVG Path2D illustrations with soft `watercolorWash` accents. "
            "Illustrate the idea as a concrete scene: the real objects involved, a sketched brain or body, or a person only when that shot lists one. "
            "Use checklists, tables, or `highlighterSweep` when the narration is a list, comparison, or written phrase. Do not add a presenter to explain the drawing."
        ),
    ),
    "blueprint_schematic": VisualLanguageSpec(
        id="blueprint_schematic",
        name="Engineering CAD Blueprint Cutaway",
        best_for="How engines/rockets/bridges/planes/submarines/chips/machines work, architecture, engineering, hardware cutaways",
        default_palette={
            "bg": "#0A2240", "bg2": "#0F335E", "ink": "#E0F2FE",
            "primary": "#38BDF8", "accent": "#FB923C", "secondary": "#7DD3FC",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'blueprint_schematic', { stamp: 'SCALE 1:24 // CAD REV 04' })",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'blueprint_schematic', { stamp })` — Prussian-blue CAD grid + registration border\n"
            "- `StudioKit.styledPath(g, svgD, x, y, scale, { mode: 'cad', color: '#E0F2FE', fillAlpha: 0.14, dashed })` — technical cutaway schematics\n"
            "- `StudioKit.dimensionLine(g, x1, y1, x2, y2, label, color)` — precision CAD dimension callouts\n"
            "- `StudioKit.flowArrow(g, [x0,y0], [cx,cy], [x1,y1], progress, { color: '#FB923C' })` — force/airflow vectors\n"
            "- `StudioKit.titleBanner(g, env, title, subtitle, { mono: true, accent: '#7DD3FC' })`"
        ),
        art_direction=(
            "Center the mechanical cutaway horizontally around `(env.W / 2, env.H * 0.45)`, animate rotating turbines/gears or flowing energy particles, "
            "highlight active stages in glowing amber `#FB923C` against crisp cyan `#7DD3FC` CAD lines, and label stages with `dimensionLine`."
        ),
    ),
    "tech_glass": VisualLanguageSpec(
        id="tech_glass",
        name="Apple Keynote / Sleek Dark Glass UI",
        best_for="AI, LLMs, software architecture, algorithms, apps, cybersecurity, startups, SaaS, product explainers",
        default_palette={
            "bg": "#050814", "bg2": "#0B1226", "ink": "#F8FAFC",
            "primary": "#38BDF8", "accent": "#818CF8", "secondary": "#34D399",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'tech_glass', palette)",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'tech_glass', palette)` — obsidian studio + overhead key-light + dot matrix\n"
            "- `StudioKit.studioCard(g, x, y, w, h, { accent, kicker, value, subtitle, progress })` — frosted dark-glass UI cards\n"
            "- `StudioKit.flowArrow(g, [x0,y0], [cx,cy], [x1,y1], progress, { color: '#818CF8' })` — glowing Bezier data arcs\n"
            "- `StudioKit.titleBanner(g, env, title, subtitle, { accent: '#38BDF8' })`"
        ),
        art_direction=(
            "Ultra-clean Apple Keynote aesthetic: generous dark breathing room, glowing cyan/indigo Bezier signal arcs connecting frosted-glass "
            "token/node pills, live animated probability or latency bars, and a minimal bottom progress bar."
        ),
    ),
    "comic_pop": VisualLanguageSpec(
        id="comic_pop",
        name="Graphic Novel / Anime Kinetic Pop",
        best_for="Viral facts, sports physics, gaming moments, myth-busting, bold debates, action explainers, pop culture",
        default_palette={
            "bg": "#14112B", "bg2": "#231651", "ink": "#FFFDF8",
            "primary": "#FFE600", "accent": "#FF3B5C", "secondary": "#22D3EE",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'comic_pop', palette)",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'comic_pop', palette)` — diagonal poster slash + Ben-Day halftone + yellow comic frame\n"
            "- `DrawGrammar.speedLines(g, env.W / 2, env.H * 0.46, env.W * 0.9, t, { color: 'rgba(255,230,0,0.22)' })` — radial anime action lines\n"
            "- `StudioKit.comicBurst(g, x, y, r, 'BOOM!', { bg: '#FFE600', textColor: '#0B0914', rot })` — punchy SFX starbursts\n"
            "- `ComicRig.drawCharacter(g, x, y, spec, acting)` — expressive hero character in dynamic pose (`walk`, `point`, `recoil`, `hands_up`)\n"
            "- `StudioKit.titleBanner(g, env, title, subtitle, { accent: '#22D3EE', size: 58 })`"
        ),
        art_direction=(
            "High-energy poster framing: bold diagonal color blocks, heavy ink outlines, radial speed lines on peak moments, "
            "and 1–2 punchy `comicBurst` callouts (never clutter the screen). Use expressive `ComicRig` action poses only when the shot lists a character."
        ),
    ),
    "noir_documentary": VisualLanguageSpec(
        id="noir_documentary",
        name="Cinematic Noir / Evidence Board",
        best_for="Unsolved mysteries, true crime, espionage, historical conspiracies, investigative journalism, dramatic biographies",
        default_palette={
            "bg": "#0D0C0B", "bg2": "#1B1815", "ink": "#F5DEB3",
            "primary": "#DC2626", "accent": "#D97706", "secondary": "#EFE6D5",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'noir_documentary', { caseFile: 'CASE FILE // ARCHIVE' })",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'noir_documentary', { caseFile })` — dark archival board + spotlight + dust motes + 35mm frame\n"
            "- `StudioKit.dossierCard(g, x, y, w, h, { rot, stamp: 'EVIDENCE', kicker, value, subtitle })` — aged paper card with red pushpin & rubber stamp\n"
            "- `StudioKit.redString(g, [x0,y0], [x1,y1], sag)` — detective red yarn linking evidence pins\n"
            "- `StudioKit.styledPath(g, svgD, x, y, scale, { mode: 'fill', color: '#141210' })` — dramatic dark noir silhouettes inside the spotlight\n"
            "- `StudioKit.titleBanner(g, env, title, subtitle, { serif: true, accent: '#DC2626' })`"
        ),
        art_direction=(
            "Moody, restrained investigative cinema: place 2–3 slightly angled `dossierCard`s inside safe margins (`x` in `env.W * 0.24..0.76`), "
            "link clues with `redString`, cast a stark silhouette in the central spotlight cone, and use Georgia serif headlines."
        ),
    ),
    "anatomical_bio": VisualLanguageSpec(
        id="anatomical_bio",
        name="Organic Cellular & Medical Cutaway",
        best_for="Health, medicine, nutrition, fitness, neuroscience, immune system, DNA, sleep biology, how the human body works",
        default_palette={
            "bg": "#1A0B18", "bg2": "#2D1028", "ink": "#FFF1F2",
            "primary": "#FB7185", "accent": "#2DD4BF", "secondary": "#FBBF24",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'anatomical_bio', palette)",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'anatomical_bio', palette)` — deep organic cellular backdrop + drifting translucent cells\n"
            "- `StudioKit.sphere3D(g, x, y, r, { litColor: '#FB7185', midColor: '#9F1239', darkColor: '#3B0719', rimColor: '#FDA4AF' })` — 3D cells/organs/molecules\n"
            "- `StudioKit.styledPath(g, svgD, x, y, scale, { mode: 'fill', color: '#FB7185', stroke: '#FDA4AF' })` — clean anatomical organ/neuron/DNA silhouettes\n"
            "- `StudioKit.flowArrow(g, [x0,y0], [cx,cy], [x1,y1], progress, { color: '#2DD4BF' })` — neural/bloodstream signal flow\n"
            "- `StudioKit.studioCard(g, env.W / 2, y, env.W * 0.75, 162, { accent: '#2DD4BF', kicker, value, subtitle, progress })` — keep it wide"
        ),
        art_direction=(
            "Rich coral-rose `#FB7185` and bio-teal `#2DD4BF` contrast against deep burgundy tissue. Pulse organic structures gently with "
            "`MotionFX.breathe`, draw crisp receptor/synapse bridges, and use one wide centered `studioCard` only when a real stat is spoken."
        ),
    ),
    "retro_pixel_arcade": VisualLanguageSpec(
        id="retro_pixel_arcade",
        name="16-Bit Pixel & CRT Arcade Terminal",
        best_for="Video game history, computer science, retro tech, coding concepts, gamified habits, internet culture",
        default_palette={
            "bg": "#09061C", "bg2": "#170E3A", "ink": "#FFFFFF",
            "primary": "#22D3EE", "accent": "#FDE047", "secondary": "#EC4899",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'retro_pixel_arcade', { hudLeft: 'LVL 01', hudRight: 'SCORE 9999' })",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'retro_pixel_arcade', { hudLeft, hudRight })` — CRT scanlines + neon synthwave grid + pixel stars\n"
            "- `StudioKit.pixelSprite(g, gridRows, x, y, pxSize, paletteMap)` — crisp 8-bit/16-bit pixel-art sprites (characters, mushrooms, pipes, coins, chips!)\n"
            "- `StudioKit.pixelBar(g, x, y, w, h, progress, '#22D3EE', 'MEMORY / XP')` — chunky segmented arcade meter\n"
            "- `StudioKit.studioCard(g, env.W / 2, y, env.W * 0.8, 156, { accent: '#EC4899', kicker, value, subtitle })`\n"
            "- `StudioKit.titleBanner(g, env, title, subtitle, { mono: true, accent: '#FDE047' })`"
        ),
        art_direction=(
            "Use `StudioKit.pixelSprite` for crisp, charming 8-bit/16-bit sprites (never crude misaligned blobs), neon cyan/magenta/yellow "
            "arcade frames, segmented `pixelBar` meters, and bold monospace arcade headers."
        ),
    ),
    "minimal_kinetic_type": VisualLanguageSpec(
        id="minimal_kinetic_type",
        name="Swiss Kinetic Typography & Motion Poster",
        best_for="Philosophy, iconic quotes, speeches, bold hot takes, book summaries, marketing hooks, punchy short reels",
        default_palette={
            "bg": "#F4F1EA", "bg2": "#EAE4D8", "ink": "#111111",
            "primary": "#E63946", "accent": "#1D3557", "secondary": "#111111",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'minimal_kinetic_type', { accent: '#E63946' })",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'minimal_kinetic_type', { accent: '#E63946' })` — stark Swiss brutalist grid hairlines\n"
            "- `StudioKit.highlighterSweep(g, x, y, w, h, progress, '#E63946')` — bold graphic bar sweeps behind hero words\n"
            "- `MotionFX.popIn` / `MotionFX.slamIn` — rhythmic word-by-word kinetic type entrances\n"
            "- `StudioKit.studioCard(g, env.W / 2, y, env.W * 0.8, 156, { theme: 'editorial', accent: '#E63946', kicker, value, subtitle })`"
        ),
        art_direction=(
            "Typography IS the visual spectacle (Apple/Nike poster craft, NEVER a plain text slide!): "
            "use massive 110-150px bold hero words, giant faded graphic numerals (`01`, `02`, `03` at 240px in `rgba(230,57,70,0.14)`), "
            "bold vermilion color blocks & `highlighterSweep` bars, sharp horizontal rules, and kinetic scale-punch entrances."
        ),
    ),
    "storybook_myth": VisualLanguageSpec(
        id="storybook_myth",
        name="Golden-Hour Painterly Silhouette & Myth",
        best_for="Ancient history, mythology, empires, legends, fables, epic journeys, historical biographies, cultural heritage",
        default_palette={
            "bg": "#1C1535", "bg2": "#5B2A5A", "horizon": "#E07A5F",
            "ink": "#FFF8E7", "primary": "#F4C078", "accent": "#E07A5F",
        },
        backdrop_call="StudioKit.backdrop(g, env, t, 'storybook_myth', palette)",
        primitives=(
            "- `StudioKit.backdrop(g, env, t, 'storybook_myth', palette)` — golden-hour sunset sky, horizon sun at `env.H * 0.69`, shimmering sunset sea below `env.H * 0.69`, misty mountains, floating golden embers!\n"
            "- `StudioKit.styledPath(g, svgD, x, y, scale, { mode: 'fill', color: '#130B1D', stroke: '#F4C078', lineWidth: 2 })` — temple columns, grounded ships, mythic creatures; named human characters use the shared `drawChar_<id>` rig\n"
            "- `StudioCam.apply(g, env, { x, y, zoom }, depth, fn)` — slow cinematic pan & gentle push-in\n"
            "- `StudioKit.titleBanner(g, env, title, subtitle, { serif: true, accent: '#F4C078', size: 54 })`"
        ),
        art_direction=(
            "GROUNDING & SILHOUETTE CRAFT (CRITICAL): The sunset horizon/waterline is at `env.H * 0.69`! "
            "Ships/boats MUST sit ON the shimmering water (`env.H * 0.70..0.79`) with soft water reflections — NEVER floating in the sky! "
            "NEVER draw stick figures or thin line-legs: use the shared character rigs for people and sculpted `Path2D` forms for creatures and scenery, "
            "dramatic sunbeams (`globalCompositeOperation='lighter'`), and classic Georgia serif chapter titles."
        ),
    ),
}

VISUAL_LANGUAGE_IDS: tuple[str, ...] = tuple(VISUAL_LANGUAGES.keys())

_ALIAS_MAP: dict[str, str] = {
    "cosmic": "cosmos",
    "space": "cosmos",
    "kurzgesagt": "cosmos",
    "sci_fi": "cosmos",
    "vox": "editorial",
    "data": "editorial",
    "finance": "editorial",
    "cartoon": "cartoon_world",
    "home": "cartoon_world",
    "storybook": "storybook_myth",
    "myth": "storybook_myth",
    "ghibli": "storybook_myth",
    "iso": "isometric",
    "diorama": "isometric",
    "paper": "paper_cutout",
    "ted_ed": "paper_cutout",
    "sketch": "whiteboard",
    "blueprint": "blueprint_schematic",
    "cad": "blueprint_schematic",
    "engineering": "blueprint_schematic",
    "tech": "tech_glass",
    "keynote": "tech_glass",
    "glass": "tech_glass",
    "comic": "comic_pop",
    "anime": "comic_pop",
    "bold_poster": "comic_pop",
    "noir": "noir_documentary",
    "mystery": "noir_documentary",
    "documentary": "noir_documentary",
    "bio": "anatomical_bio",
    "medical": "anatomical_bio",
    "anatomy": "anatomical_bio",
    "pixel": "retro_pixel_arcade",
    "arcade": "retro_pixel_arcade",
    "retro": "retro_pixel_arcade",
    "kinetic": "minimal_kinetic_type",
    "typography": "minimal_kinetic_type",
    "swiss": "minimal_kinetic_type",
}


_LANGUAGE_HINTS: dict[str, tuple[str, ...]] = {
    "cosmos": ("space", "planet", "galaxy", "orbit", "astronaut", "black hole", "cosmos", "starlight", "nebula"),
    "editorial": ("finance", "money", "budget", "economy", "interest", "policy", "journal", "statistic"),
    "cartoon_world": ("habit", "sleep", "procrastinat", "pet", "cat", "dog", "roommate", "comedy", "cartoon"),
    "isometric": ("warehouse", "factory", "city block", "shipping", "architecture", "isometric", "logistics"),
    "paper_cutout": ("fable", "paper boat", "cut paper", "cut-paper", "layered paper"),
    "whiteboard": ("whiteboard", "classroom", "lesson", "remember", "study", "explain on a board"),
    "blueprint_schematic": ("blueprint", "gear", "engine", "circuit", "mechanism", "cad", "schematic"),
    "tech_glass": ("password", "software", "app", "server", "cyber", "login", "algorithm", "phone"),
    "comic_pop": ("comic", "superhero", "pop art", "free kick"),
    "noir_documentary": ("mystery", "detective", "crime", "noir", "locked room", "clue"),
    "anatomical_bio": ("muscle", "cell", "vaccine", "organ", "anatomy", "virus", "blood", "body"),
    "retro_pixel_arcade": ("arcade", "pixel", "sprite", "video game", "8-bit", "16-bit"),
    "minimal_kinetic_type": ("quote", "focus", "kinetic type", "slogan"),
    "storybook_myth": ("myth", "folklore", "lighthouse", "legend", "storybook", "fable"),
}


def infer_visual_language_from_topic(brief: Any, default: str = "editorial") -> str:
    """Pick a visual language from topic words when the planner omits or invents one."""
    text = str(brief or "").strip().lower()
    fallback = default if default in VISUAL_LANGUAGES else "editorial"
    if not text:
        return fallback
    def _hint_hit(hint: str) -> bool:
        if " " in hint or "-" in hint:
            return hint in text
        if hint in {"procrastinat"} or len(hint) >= 5:
            return re.search(rf"\b{re.escape(hint)}", text) is not None
        return re.search(rf"\b{re.escape(hint)}\b", text) is not None

    scores = {
        lang_id: sum(1 for hint in hints if _hint_hit(hint))
        for lang_id, hints in _LANGUAGE_HINTS.items()
    }
    best = max(scores, key=scores.get)
    return best if scores[best] else fallback


def normalize_visual_language(raw: Any, default: str = "editorial") -> str:
    """Resolve any LLM-emitted visual language string to one of the 14 canonical IDs."""
    key = str(raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    fallback = default if default in VISUAL_LANGUAGES else "editorial"
    if not key:
        return fallback
    if key in VISUAL_LANGUAGES:
        return key
    if key in _ALIAS_MAP:
        return _ALIAS_MAP[key]
    tokens = {part for part in re.split(r"[_\s]+", key) if part}
    for alias, target in _ALIAS_MAP.items():
        if alias in tokens or ("_" in alias and alias in key):
            return target
    return fallback


def build_router_menu() -> str:
    """Compact 14-language routing menu injected into Stage 1 (Director's Brief)."""
    lines = ["AVAILABLE VISUAL LANGUAGES (pick the SINGLE best `visual_language` for the user's topic):"]
    for idx, spec in enumerate(VISUAL_LANGUAGES.values(), 1):
        lines.append(f"{idx}. `{spec.id}` — {spec.name} | Best for: {spec.best_for}")
    lines.append(
        "Optional: also set `secondary_visual_language` (or null) ONLY if the story genuinely benefits from "
        "a mid-video world shift (e.g. `cartoon_world` hook -> `anatomical_bio` or `tech_glass` zoom-in -> back)."
    )
    return "\n".join(lines)


def build_language_prompt_pack(
    lang_id: str,
    secondary_lang_id: str | None = None,
    room_theme: str | None = None,
) -> str:
    """Focused pure-code promptualization for the chosen Visual Language(s)."""
    primary = VISUAL_LANGUAGES[normalize_visual_language(lang_id)]
    parts = [
        f"ACTIVE VISUAL LANGUAGE: `{primary.id}` ({primary.name})",
        f"- Mandatory Backdrop Call: `{primary.backdrop_call}`",
        f"- Art Direction: {primary.art_direction}",
        "- Available StudioKit Primitives (already loaded globally — DO NOT redeclare; use only those this shot's content needs):\n" + primary.primitives,
    ]
    if room_theme and primary.id == "cartoon_world":
        parts.append(f"- Preferred Cartoon Setting: `'{room_theme}'`")
    if secondary_lang_id:
        sec_id = normalize_visual_language(secondary_lang_id, default=primary.id)
        if sec_id != primary.id:
            sec = VISUAL_LANGUAGES[sec_id]
            parts.append(
                f"\nSECONDARY VISUAL LANGUAGE (for mid-video contrast/zoom-in): `{sec.id}` ({sec.name})\n"
                f"- Backdrop: `{sec.backdrop_call}`\n"
                f"- Direction: {sec.art_direction}\n"
                f"- Primitives:\n{sec.primitives}"
            )
    parts.append(
        "\nCAMERA, SCREEN-SPACE HUD & LAYOUT GUARANTEES:\n"
        "- `StudioCam.apply(g, env, { x: panX, y: panY, zoom, rot }, depth, (g) => { ... })`: `panX: 0, panY: 0` means zero camera pan; "
        "drawing coordinates inside the callback are ALWAYS full canvas pixels (`0..env.W`, `0..env.H`, screen center is `(env.W / 2, env.H / 2)`) — NEVER draw around `(0, 0)`!\n"
        "- SCREEN-SPACE HUD RULE: ALWAYS call `StudioKit.titleBanner(...)` and `StudioKit.studioCard(...)` OUTSIDE `StudioCam.apply(...)` "
        "so camera pans/zooms NEVER shift titles or cards off-screen!\n"
        "- `StudioKit.studioCard` auto-clamps and auto-fits text; keep `w` generous (`env.W * 0.65..0.85`) and space cards >= 40px apart.\n"
        "- `MotionFX.glide(t, [{ t, x, y, scale, rot }, ...])` accepts BOTH object and array keyframes.\n"
        "- PALETTE: Always pass the topic's own `PALETTE` (`{ bg, bg2, ink, primary, accent }`) into `StudioKit.backdrop(...)`.\n"
        "- Pure deterministic JS only: NO `Math.random()`, NO DOM, NO `Date`, NO external image URLs."
    )
    return "\n".join(parts)


CONTENT_MODES: tuple[str, ...] = (
    "story", "human_behavior", "explainer", "history", "data", "motivation", "promo",
)
SCENE_LAYOUTS: tuple[str, ...] = ("story_scene", "character_moment", "illustrated_scene", "object_showcase")
DIAGRAM_LAYOUTS: tuple[str, ...] = (
    "labeled_cutaway", "cause_effect_flow", "scale_comparison", "zoom_reveal", "split_contrast",
)
LAYOUT_TYPES: tuple[str, ...] = SCENE_LAYOUTS + DIAGRAM_LAYOUTS + ("character_explainer",)
LAYOUT_MENU = "|".join(LAYOUT_TYPES)

_LAYOUT_ALIASES = {
    "story": "story_scene", "narrative": "story_scene", "scene": "illustrated_scene",
    "character": "character_moment", "dialogue": "character_moment", "reaction": "character_moment",
    "illustration": "illustrated_scene", "object": "object_showcase", "hero_object": "object_showcase",
    "cutaway": "labeled_cutaway", "comparison": "scale_comparison", "flow": "cause_effect_flow",
}


def normalize_content_mode(raw: Any, default: str = "explainer") -> str:
    key = str(raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "fiction": "story", "narrative": "story", "fable": "story", "psychology": "human_behavior",
        "behavior": "human_behavior", "lifestyle": "human_behavior", "science": "explainer",
        "educational": "explainer", "finance": "data", "motivational": "motivation",
        "marketing": "promo", "advertisement": "promo", "documentary": "history",
    }
    if key in CONTENT_MODES:
        return key
    return aliases.get(key, default)


def normalize_layout_type(raw: Any, content_mode: str = "explainer", has_characters: bool = False) -> str:
    """Resolve a shot layout and keep diagram widgets out of story and character scenes."""
    key = str(raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    key = _LAYOUT_ALIASES.get(key, key)
    fallback = "story_scene" if content_mode == "story" else (
        "character_moment" if has_characters else "illustrated_scene"
    )
    if key not in LAYOUT_TYPES:
        return fallback
    if content_mode == "story" and key not in SCENE_LAYOUTS:
        return "story_scene"
    if has_characters and key in {"labeled_cutaway", "zoom_reveal", "cause_effect_flow", "scale_comparison"}:
        return "character_explainer"
    return key
