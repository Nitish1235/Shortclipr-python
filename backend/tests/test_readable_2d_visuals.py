"""Regression coverage for unreadable or subject-less 2D Canvas shots."""
from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import Settings
from app.services.deepseek_animation import DeepSeekAnimationCompiler, ensure_shot_draws_subjects
from app.services.deepseek_planner import _align_scenes_to_beats
from app.services.storytelling import film_topic
from app.services.visual_languages import infer_visual_language_from_topic, normalize_visual_language

KIT_PATH = Path(__file__).resolve().parents[1] / "drawn_by_code" / "styles" / "studio-kit.js"


def _compiler_with_fake(fake_create) -> DeepSeekAnimationCompiler:
    compiler = DeepSeekAnimationCompiler(Settings(OPENAI_API_KEY="sk-test"))
    compiler.client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(side_effect=fake_create)))
    )
    return compiler


def test_placeholder_language_does_not_become_a_starfield():
    source = KIT_PATH.read_text(encoding="utf-8")
    assert "function backdrop(g, env, t = 0, lang = 'editorial', opts = {})" in source
    assert "} else if (lang === 'cosmos') {" in source
    unknown = source.split("Unknown or placeholder language", 1)[1].split("g.restore();", 1)[0]
    assert "for (let i = 0; i < 140; i++)" not in unknown
    assert "nebulae" not in unknown
    assert "quiet palette field" in unknown


def test_missing_or_invented_language_is_not_forced_to_cosmos():
    assert normalize_visual_language(None) != "cosmos"
    assert normalize_visual_language("not_a_real_language") != "cosmos"
    assert normalize_visual_language("architecture drawing") != "tech_glass"
    assert infer_visual_language_from_topic("How a cat naps in a sunny window") == "cartoon_world"
    assert infer_visual_language_from_topic("A paper boat carries a letter") in {"paper_cutout", "storybook_myth"}
    assert infer_visual_language_from_topic("Black holes bend starlight") == "cosmos"


def test_labeled_automation_brief_exposes_the_real_topic():
    brief = (
        "TOPIC: Why sourdough rises\n"
        "ANGLE: Show the bubbles in the dough\n"
        "HOOK: The loaf climbs the jar overnight\n"
        "STORY CONCEPT: Follow one boule from mix to oven spring"
    )
    topic = film_topic(brief)
    assert topic.startswith("Why sourdough rises")
    assert "bubbles in the dough" in topic
    assert "TOPIC:" not in topic


def test_out_of_order_scenes_are_rematched_to_spoken_beats():
    beats = [
        {"text": "The cat sits on the sill.", "visual_proof": "A cat on a windowsill"},
        {"text": "Rain hits the glass.", "visual_proof": "Rain streaks the window"},
        {"text": "The cat bats a drop.", "visual_proof": "A paw taps the glass"},
    ]
    raw = [
        {"index": 0, "narration_beat": "The cat bats a drop.", "visual_proof": "A paw taps the glass", "characters": ["cat"]},
        {"index": 1, "narration_beat": "The cat sits on the sill.", "visual_proof": "A cat on a windowsill", "characters": ["cat"]},
        {"index": 2, "narration_beat": "Rain hits the glass.", "visual_proof": "Rain streaks the window", "characters": []},
    ]
    aligned = _align_scenes_to_beats(raw, beats)
    assert [scene["narration_beat"] for scene in aligned] == [beat["text"] for beat in beats]
    assert aligned[0]["visual_proof"] == "A cat on a windowsill"


def test_fillrect_shot_still_draws_the_planned_subject():
    body = ensure_shot_draws_subjects(
        "g.fillRect(0, 0, 10, 10);",
        {
            "environment": "kitchen",
            "characters": ["mira"],
            "props": ["mug"],
            "entry_anchors": {"mira": {"x": 0.42, "y": 0.7, "scale": 1.0}},
        },
        [
            ("env", "kitchen", "drawEnv_kitchen"),
            ("char", "mira", "drawChar_mira"),
            ("prop", "mug", "drawProp_mug"),
        ],
        900,
        1600,
    )
    assert "drawEnv_kitchen(g, absoluteTime, env" in body
    assert "drawChar_mira(g," in body
    assert "drawProp_mug(g," in body
    assert body.index("drawEnv_kitchen") < body.index("g.fillRect")
    assert body.index("g.fillRect") < body.index("drawChar_mira")


def test_compiler_prompt_and_shot_body_keep_the_subject_visible():
    prompts: list[tuple[str, str]] = []

    async def fake_create(**kwargs):
        system = kwargs["messages"][0]["content"]
        user = kwargs["messages"][1]["content"]
        prompts.append((system, user))
        if len(prompts) == 1:
            content = "const PALETTE = { bg: '#fdf3e1' };"
        elif user.startswith("Write `function draw"):
            name = user.split("function ")[1].split("(")[0]
            content = f"function {name}(g, t, env, opts = {{}}) {{ g.fillRect(0, 0, env.W, env.H); }}"
        else:
            content = "g.fillRect(0, 0, 10, 10);"
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")],
            usage=None,
        )

    compiler = _compiler_with_fake(fake_create)
    shared, compiled = asyncio.run(compiler._compile_two_stage(
        scenes=[{
            "index": 0, "start_frame": 0, "end_frame": 150, "purpose": "Nap",
            "narration_beat": "The cat curls up on the sill.", "trigger_word": "cat", "trigger_t": 1.1,
            "environment": "window", "props": [], "characters": ["mochi"],
            "layout_type": "story_scene",
            "visual_proof": "A cat curled on a sunny windowsill",
            "visual_description": "The cat is the clear subject",
        }],
        visual_bible={
            "style_id": "comic", "content_mode": "story", "visual_language": "cartoon_world",
            "characters": [{"id": "mochi", "name": "Mochi", "kind": "pet", "design": "a grey kitten"}],
            "props": [],
            "environments": [{"id": "window", "name": "Window", "design": "Sunny kitchen window"}],
        },
        art_direction_instructions="", duration=5, logical=[900, 1600], aspect="9:16",
        style_id="comic", visual_direction={"palette": {"bg": "#fdf3e1"}},
        topic="A cat naps in a sunny window",
        room_theme="sunny_park",
    ))
    env_system, env_user = next((system, user) for system, user in prompts if "drawEnv_window" in user)
    shot_system, shot_user = next((system, user) for system, user in prompts if user.startswith("Write `drawShot_"))
    assert "<lang>" not in env_system
    assert "StudioKit.roomBackdrop(g, env, t, 'sunny_park')" in env_system
    assert "TOPIC: A cat naps in a sunny window" in env_user
    assert "TOPIC: A cat naps in a sunny window" in shot_user
    assert "REQUIRED DRAWINGS" in shot_user
    assert "drawChar_mochi" in shot_user
    assert "failed shot" in shot_system
    assert "function drawEnv_window" in shared
    assert "function drawChar_mochi" in shared
    assert "drawEnv_window(" in compiled[0]["draw_body"]
    assert "drawChar_mochi(" in compiled[0]["draw_body"]


def test_failed_environment_compile_does_not_drop_the_place():
    calls = {"n": 0}

    async def fake_create(**kwargs):
        calls["n"] += 1
        user = kwargs["messages"][1]["content"]
        if calls["n"] == 1:
            content = "const PALETTE = { bg: '#f7f2e7' };"
        elif user.startswith("Write `function drawEnv"):
            content = "g.fillRect(0, 0, 10, 10);"
        else:
            content = "g.fillRect(0, 0, 10, 10);"
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")],
            usage=None,
        )

    compiler = _compiler_with_fake(fake_create)
    with pytest.raises(ValueError, match="Could not compile reusable env"):
        asyncio.run(compiler._compile_two_stage(
            scenes=[{
                "index": 0, "start_frame": 0, "end_frame": 120, "purpose": "Open",
                "narration_beat": "The ledger opens.", "environment": "ledger",
                "characters": [], "props": [],
            }],
            visual_bible={
                "style_id": "risograph", "content_mode": "data", "visual_language": "editorial",
                "characters": [], "props": [],
                "environments": [{"id": "ledger", "name": "Ledger", "design": "Paper grid"}],
            },
            art_direction_instructions="", duration=4, logical=[900, 1600], aspect="9:16",
            style_id="risograph", visual_direction={"palette": {"bg": "#f7f2e7"}},
            topic="How a budget splits",
        ))
