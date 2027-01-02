"""Directed Canvas sample used when live model keys are unavailable.

This is custom scene code for one topic, not a reusable template renderer.
"""
from __future__ import annotations

from typing import Any

from .compiler import compile_generated_program
from .plan import normalize_production_plan

SAMPLE_PROJECT = {
    "id": "directed-sample-harbor",
    "brief": "How a harbor town keeps time with the tide",
    "duration_seconds": 15,
    "aspect_ratio": "9:16",
    "language": "en",
    "clip_type": "Autonomous Animation Director",
    "visual_style": "Autonomous Animation Director",
    "voice_id": "ai_auto",
}

SAMPLE_PLAN_RAW: dict[str, Any] = {
    "title": "The Tide Keeps the Hour",
    "concept": "A harbor town borrows its clock from the sea.",
    "hook": "The church bell waits for the water, not the other way around.",
    "storyline": "Mara races a rising tide while the town calendar flips in the wind.",
    "conclusion": "Shared time is a pact with the harbor, not a private stopwatch.",
    "emotional_progression": "curiosity, pressure, then calm competence",
    "pacing": "quick open, held middle, settled close",
    "voice_over": {
        "script": "The harbor does not wait. Mara runs the quay before the water takes the hour.",
        "voice_id": "flux-sienna-en",
        "delivery": "warm, urgent, then settled",
    },
    "art_direction": {
        "visual_language": "salt-bleached ink with wet stone and brass fittings",
        "palette": {
            "bg": "#1c3144", "bg2": "#3d5a6c", "ink": "#f3ead7",
            "primary": "#d9784a", "accent": "#e6c36a", "secondary": "#7aa087",
        },
        "lighting": "late gold across wet planks",
        "atmosphere": "wind, gulls, and a working dock",
        "materials": "brass, rope, tide-stained wood",
    },
    "music": "cinematic",
    "characters": [{
        "id": "mara",
        "name": "Mara",
        "kind": "human",
        "role": "harbor keeper",
        "design": "young keeper in a salt coat",
        "rig": {
            "faceStyle": "storybook",
            "hairStyle": "ponytail",
            "outfit": "coat",
            "skin": "#e0ac69",
            "shirt": "#3d5a6c",
            "pants": "#2a3340",
            "dna": {"renderStyle": "painterly_soft", "hat": "beanie", "hatColor": "#d9784a"},
        },
    }],
    "environments": [{
        "id": "quay",
        "name": "Working quay",
        "design": "wet planks, bollards, a tide stair",
        "life": "gulls cross, ropes sway, water climbs the stair",
    }],
    "props": [
        {"id": "tide_clock", "name": "Tide clock", "design": "brass clock whose hands chase the waterline", "motion": "hands race then ease"},
        {"id": "wind_calendar", "name": "Wind calendar", "design": "pages tear free and tumble down the quay", "motion": "pages flip"},
    ],
    "scenes": [
        {
            "index": 0,
            "name": "Bell waits",
            "objective": "Show that town time is borrowed from the sea",
            "narration": "The harbor does not wait.",
            "composition": "Wide quay from the water, Mara small against the climbing tide",
            "characters": ["mara"],
            "objects": ["tide_clock"],
            "environment": "quay",
            "supporting_elements": ["gulls cutting the mast line", "a brass tide clock racing the water"],
            "visual_direction": "The clock hands sprint while the tide stair disappears under foam.",
            "movement": "Mara runs the quay; ropes sway; clock hands race",
            "camera": "slow push in from the water",
            "timing": "hold on the clock, then follow Mara",
            "duration_seconds": 5,
            "transition_in": "open on foam",
            "transition_out": "match the clock hand to her stride",
            "sound": "bell, gulls, running feet",
            "connection_to_next": "Her stride becomes the calendar wind",
            "character_acting": {"mara": {"start": {"pose": "run", "expr": "determined"}, "end": {"pose": "run", "expr": "worried"}, "facing": "right"}},
        },
        {
            "index": 1,
            "name": "Pages in the wind",
            "objective": "Make lost hours visible as flying days",
            "narration": "Mara runs the quay",
            "composition": "Closer track, calendar pages crossing her path in the foreground",
            "characters": ["mara"],
            "objects": ["wind_calendar", "tide_clock"],
            "environment": "quay",
            "supporting_elements": ["calendar pages tearing free", "bollards ticking like metronomes"],
            "visual_direction": "Days peel off a wind calendar while she weaves through them.",
            "movement": "pages tumble; she ducks and keeps running",
            "camera": "track right with her",
            "timing": "pages hit on the verb runs",
            "duration_seconds": 5,
            "transition_in": "carry the stride",
            "transition_out": "a page fills frame",
            "sound": "paper flutter, water slap",
            "connection_to_next": "The last page lands on the tide stair",
            "character_acting": {"mara": {"start": {"pose": "run", "expr": "worried"}, "end": {"pose": "reach", "expr": "determined"}, "facing": "right"}},
        },
        {
            "index": 2,
            "name": "Hour returned",
            "objective": "Resolve the pact between town and tide",
            "narration": "before the water takes the hour.",
            "composition": "Mara plants the clock above the waterline, then the harbor opens wide",
            "characters": ["mara"],
            "objects": ["tide_clock"],
            "environment": "quay",
            "supporting_elements": ["water easing off the stair", "gulls settling on the bollards"],
            "visual_direction": "The tide clock slows as foam retreats and the quay lights warm.",
            "movement": "she sets the clock down; hands ease",
            "camera": "pull out to the whole harbor",
            "timing": "settle after the last spoken word",
            "duration_seconds": 5,
            "transition_in": "page wipe",
            "transition_out": "hold",
            "sound": "clock tick softening",
            "connection_to_next": "",
            "character_acting": {"mara": {"start": {"pose": "put_down", "expr": "determined"}, "end": {"pose": "idle", "expr": "happy"}, "facing": "left"}},
        },
    ],
}

SHARED_JS = r"""
function harborFill(g, W, H) {
  const sky = g.createLinearGradient(0, 0, 0, H);
  sky.addColorStop(0, '#24384a');
  sky.addColorStop(0.42, '#c9844a');
  sky.addColorStop(1, '#e6c36a');
  g.fillStyle = sky;
  g.fillRect(0, 0, W, H);
}
function harborCamera(g, W, H, cx, cy, zoom) {
  g.translate(W * 0.5, H * 0.5);
  g.scale(zoom, zoom);
  g.translate(-cx, -cy);
}
function drawGull(g, x, y, t, i) {
  const flap = Math.sin(t * 9 + i * 1.7) * 11;
  g.save();
  g.translate(x, y);
  g.strokeStyle = '#f3ead7';
  g.lineWidth = 3.2;
  g.lineCap = 'round';
  g.beginPath();
  g.moveTo(-18, flap * 0.2);
  g.quadraticCurveTo(-6, -10 - flap, 0, 0);
  g.quadraticCurveTo(6, -10 - flap, 18, flap * 0.2);
  g.stroke();
  g.restore();
}
function drawEnv_quay(g, W, H, t, tide) {
  const waterY = H * (0.50 + tide * 0.18);
  const sky = g.createLinearGradient(0, -H, 0, H);
  sky.addColorStop(0, '#24384a');
  sky.addColorStop(0.42, '#c9844a');
  sky.addColorStop(1, '#e6c36a');
  g.fillStyle = sky;
  g.fillRect(-W, -H, W * 3, H * 3);
  g.fillStyle = '#1a2c3a';
  g.fillRect(40, H * 0.22, 78, H * 0.28);
  g.fillRect(140, H * 0.18, 58, H * 0.32);
  g.fillRect(700, H * 0.20, 96, H * 0.30);
  g.fillStyle = '#d9784a';
  g.fillRect(156, H * 0.14, 18, 18);
  g.fillStyle = '#1d4d66';
  g.beginPath();
  g.moveTo(-W, waterY);
  for (let x = -W; x <= W * 2; x += 16) {
    g.lineTo(x, waterY + Math.sin(t * 2.4 + x * 0.025) * 14 + Math.sin(t * 1.2 + x * 0.012) * 8);
  }
  g.lineTo(W * 2, H * 2); g.lineTo(-W, H * 2); g.closePath(); g.fill();
  g.strokeStyle = 'rgba(243,234,215,0.55)';
  g.lineWidth = 4;
  g.beginPath();
  for (let x = -40; x <= W + 40; x += 16) {
    const y = waterY + Math.sin(t * 2.4 + x * 0.025) * 14;
    if (x === -40) g.moveTo(x, y); else g.lineTo(x, y);
  }
  g.stroke();
  g.fillStyle = '#6b5340';
  g.beginPath();
  g.moveTo(-W, H * 0.60);
  g.lineTo(W * 0.78, H * 0.56);
  g.lineTo(W * 0.78, H * 2);
  g.lineTo(-W, H * 2);
  g.closePath(); g.fill();
  g.strokeStyle = '#3d2c22';
  g.lineWidth = 2;
  for (let i = 0; i < 18; i++) {
    const y = H * 0.62 + i * 30;
    g.beginPath(); g.moveTo(-40, y); g.lineTo(W * 0.78, y - 16); g.stroke();
  }
  g.fillStyle = 'rgba(40, 70, 82, 0.28)';
  g.fillRect(-40, H * 0.60, W * 0.82, 18);
  for (let s = 0; s < 7; s++) {
    const sy = H * (0.84 - s * 0.04);
    const submerged = waterY > sy;
    g.fillStyle = submerged ? '#3d5c6c' : '#9a7854';
    g.fillRect(W * 0.74, sy, W * 0.28, 18);
    g.fillStyle = submerged ? 'rgba(180,220,230,0.25)' : 'rgba(243,234,215,0.12)';
    g.fillRect(W * 0.74, sy, W * 0.28, 4);
  }
  for (let b = 0; b < 5; b++) {
    const x = 70 + b * 130;
    g.fillStyle = '#2b241f';
    g.fillRect(x, H * 0.68, 18, 58);
    g.beginPath(); g.ellipse(x + 9, H * 0.68, 18, 9, 0, 0, Math.PI * 2); g.fill();
  }
  g.strokeStyle = '#cbb89a';
  g.lineWidth = 3;
  for (let r = 0; r < 4; r++) {
    const x0 = 88 + r * 130;
    g.beginPath();
    g.moveTo(x0, H * 0.68);
    g.quadraticCurveTo(x0 + 60, H * 0.68 + Math.sin(t * 2.6 + r) * 18, x0 + 130, H * 0.68);
    g.stroke();
  }
  for (let i = 0; i < 6; i++) {
    const gx = ((t * (46 + i * 9) + i * 150) % (W + 120)) - 50;
    const gy = H * (0.12 + (i % 3) * 0.05) + Math.sin(t * 1.5 + i) * 14;
    drawGull(g, gx, gy, t, i);
  }
}
function drawProp_tide_clock(g, x, y, t, speed) {
  g.save();
  g.translate(x, y);
  g.fillStyle = '#5a4634';
  g.fillRect(-8, 10, 16, 90);
  g.fillStyle = '#c9a15a';
  g.beginPath(); g.arc(0, 0, 52, 0, Math.PI * 2); g.fill();
  g.strokeStyle = '#6d4b22'; g.lineWidth = 6; g.stroke();
  g.fillStyle = '#f3ead7';
  g.beginPath(); g.arc(0, 0, 40, 0, Math.PI * 2); g.fill();
  g.strokeStyle = '#1c3144'; g.lineWidth = 4; g.lineCap = 'round';
  const spin = t * speed;
  g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.cos(spin) * 18, Math.sin(spin) * 18); g.stroke();
  g.lineWidth = 3;
  g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.cos(spin * 0.35 - 1.1) * 28, Math.sin(spin * 0.35 - 1.1) * 28); g.stroke();
  g.restore();
}
function drawProp_wind_calendar(g, x, y, t, gust) {
  g.save();
  g.translate(x, y);
  g.fillStyle = '#f3ead7';
  g.fillRect(-34, -46, 68, 92);
  g.fillStyle = '#d9784a';
  g.fillRect(-34, -46, 68, 18);
  g.fillStyle = '#1c3144';
  for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) g.fillRect(-22 + c * 16, -18 + r * 18, 10, 10);
  for (let p = 0; p < 4; p++) {
    const px = 20 + ((t * (50 + p * 12) * gust + p * 40) % 220);
    const py = -20 + Math.sin(t * 3 + p) * 28 + p * 10;
    g.save();
    g.translate(px, py);
    g.rotate(Math.sin(t * 2 + p) * 0.6);
    g.fillStyle = '#f7f0de';
    g.fillRect(-16, -20, 32, 40);
    g.restore();
  }
  g.restore();
}
"""

SCENE_0 = r"""
const W = env.W, H = env.H;
const u = Math.max(0, Math.min(1, localT / duration));
harborFill(g, W, H);
g.save();
harborCamera(g, W, H, W * (0.36 + u * 0.16), H * 0.60, 1.00 + u * 0.08);
drawEnv_quay(g, W, H, t, 0.28 + u * 0.50);
drawProp_tide_clock(g, W * 0.70, H * 0.42, t, 2.6);
const maraX = W * (0.08 + u * 0.58);
const acting = ComicRig.act(localT, duration, {
  setup: { pose: 'run', expr: 'determined', facing: 1, speaking: true },
  action: { u: 0.7, pose: 'run', expr: 'worried' }
});
acting.scale = 0.86;
acting.showShadow = true;
acting.t = t;
drawChar_mara(g, maraX, H * 0.80, acting);
g.restore();
"""

SCENE_1 = r"""
const W = env.W, H = env.H;
const u = Math.max(0, Math.min(1, localT / duration));
harborFill(g, W, H);
g.save();
harborCamera(g, W, H, W * (0.34 + u * 0.24), H * 0.64, 1.22);
drawEnv_quay(g, W, H, t, 0.86);
drawProp_tide_clock(g, W * 0.90, H * 0.38, t, 3.0);
drawProp_wind_calendar(g, W * 0.16, H * 0.30, t, 1.5);
const maraX = W * (0.22 + u * 0.40);
const duck = u > 0.32 && u < 0.58;
const acting = ComicRig.act(localT, duration, {
  setup: { pose: 'run', expr: 'worried', facing: 1, speaking: true },
  action: { u: 0.48, pose: duck ? 'crouch' : 'run', expr: 'determined' },
  settle: { u: 0.86, pose: 'reach', expr: 'determined' }
});
acting.scale = 1.18;
acting.showShadow = true;
acting.t = t;
drawChar_mara(g, maraX, H * 0.86, acting);
g.restore();
if (u > 0.88) {
  g.fillStyle = '#f3ead7';
  g.globalAlpha = (u - 0.88) / 0.12;
  g.fillRect(0, 0, W, H);
  g.globalAlpha = 1;
}
"""

SCENE_2 = r"""
const W = env.W, H = env.H;
const u = Math.max(0, Math.min(1, localT / duration));
harborFill(g, W, H);
g.save();
harborCamera(g, W, H, W * (0.58 - u * 0.08), H * (0.66 - u * 0.06), 1.28 - u * 0.30);
drawEnv_quay(g, W, H, t, 0.78 - u * 0.55);
const clockX = W * 0.70;
const clockY = H * (0.46 + Math.min(1, u * 1.6) * 0.22);
drawProp_tide_clock(g, clockX, clockY, t, 2.4 - u * 1.8);
const maraX = W * (0.52 - u * 0.04);
const acting = ComicRig.act(localT, duration, {
  setup: { pose: 'carry', expr: 'determined', facing: 1, speaking: true },
  action: { u: 0.50, pose: 'put_down', expr: 'determined' },
  settle: { u: 0.84, pose: 'idle', expr: 'happy' }
});
acting.scale = 1.12 - u * 0.18;
acting.showShadow = true;
acting.t = t;
drawChar_mara(g, maraX, H * 0.84, acting);
g.restore();
"""


def sample_plan() -> dict[str, Any]:
    return normalize_production_plan(SAMPLE_PLAN_RAW, SAMPLE_PROJECT)


def sample_code_payload() -> dict[str, Any]:
    return {
        "shared_js": SHARED_JS,
        "scenes": [
            {"index": 0, "draw_js": SCENE_0},
            {"index": 1, "draw_js": SCENE_1},
            {"index": 2, "draw_js": SCENE_2},
        ],
    }


def compile_directed_sample() -> tuple[dict[str, Any], dict[str, Any]]:
    plan = sample_plan()
    program = compile_generated_program(plan, sample_code_payload())
    program["compiler"] = "directed-sample"
    return plan, program
