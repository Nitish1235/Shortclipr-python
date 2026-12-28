import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.core.config import Settings
from app.services import character_rig as rig
from app.services.deepseek_animation import DeepSeekAnimationCompiler
from app.services.deepseek_planner import _align_scenes_to_beats
from app.services.sequence_continuity import link_scene_sequence, sequence_prompt

BIBLE = {
    "style_id": "cinematic-editorial", "content_mode": "story", "visual_language": "storybook_myth",
    "environments": [{"id": "attic", "name": "Attic"}, {"id": "garden", "name": "Garden"}],
    "characters": [{"id": "mira", "name": "Mira", "kind": "human", "rig": {"outfit": "dress"}}],
    "props": [{"id": "music_box", "name": "Music box", "design": "Red wooden box", "state_start": "closed", "state_end": "open"}],
}


def _scenes():
    return [
        {"index": 0, "start_frame": 0, "end_frame": 120, "purpose": "Find", "narration_beat": "Mira finds a music box.",
         "environment": "attic", "characters": ["mira"], "props": ["music_box"], "shot_scale": "medium",
         "character_acting": {"mira": {"start": {"pose": "walk", "expr": "curious"}, "end": {"pose": "reach", "expr": "shock"}, "facing": "left"}},
         "prop_states": {"music_box": {"start": 0, "end": 0.4}},
         "end_state": "Mira reaches for the half-open box", "transition_out": "whip_pan",
         "exit_anchors": {"music_box": {"x": 0.7, "y": 0.6, "scale": 1.0, "rot": 0.0}}},
        {"index": 1, "start_frame": 120, "end_frame": 240, "purpose": "Open", "narration_beat": "She opens it.",
         "environment": "attic", "characters": ["mira"], "props": ["music_box"], "shot_scale": "medium",
         "character_acting": {"mira": {"start": {"pose": "idle", "expr": "neutral"}, "end": {"pose": "cheer", "expr": "happy"}}},
         "prop_states": {"music_box": {"start": 0, "end": 1}},
         "entry_anchors": {"music_box": {"x": 0.2, "y": 0.3, "scale": 1.0, "rot": 0.0}},
         "start_state": "Mira stands around", "end_state": "Mira cheers beside the open box"},
        {"index": 2, "start_frame": 240, "end_frame": 360, "purpose": "Garden", "narration_beat": "Outside, it still plays.",
         "environment": "garden", "characters": ["mira"], "props": [], "shot_scale": "wide",
         "character_acting": {"mira": {"start": {"pose": "walk"}, "end": {"pose": "idle"}, "holds": "music_box"}}},
    ]


def test_continuous_shots_inherit_previous_state():
    scenes = link_scene_sequence(_scenes(), BIBLE)
    first, second, third = scenes
    assert [s["sequence_link"] for s in scenes] == ["open", "continue", "new_place"]
    assert second["start_state"] == first["end_state"]
    assert second["character_acting"]["mira"]["start"] == {"pose": "reach", "expr": "shock"}
    assert second["character_acting"]["mira"]["facing"] == "left"
    assert second["prop_states"]["music_box"] == {"start": 0.4, "end": 1.0}
    assert second["entry_anchors"]["music_box"] == first["exit_anchors"]["music_box"]
    assert first["transition_out"] == "match_glide"
    assert third["props"] == ["music_box"]
    assert third["prop_states"]["music_box"]["start"] == 1.0
    prompt = sequence_prompt(scenes, 1)
    assert "Mira reaches for the half-open box" in prompt and "Outside, it still plays." in prompt


def test_missing_blueprint_shot_is_filled_from_its_beat():
    beats = [{"text": f"line {i}", "visual_proof": f"proof {i}"} for i in range(4)]
    raw = [{"index": i, "narration_beat": f"line {i}", "environment": "attic"} for i in (0, 1, 3)]
    aligned = _align_scenes_to_beats(raw, beats)
    assert len(aligned) == 4
    assert aligned[2]["visual_proof"] == "proof 2" and aligned[2]["environment"] == "attic"
    assert aligned[3] is raw[2]


def test_custom_creatures_are_not_forced_into_the_rig():
    assert rig.character_kind({"kind": "dragon", "rig": {"skin": "#00ff00"}}) == "custom"
    assert rig.character_kind({"kind": "animal", "name": "Owl"}) == "custom"
    assert rig.character_kind({"kind": "pet", "rig": {"species": "rabbit"}}) == "custom"
    assert rig.character_kind({"kind": "animal", "design": "a grey kitten"}) == "pet"
    assert rig.normalize_rig({"kind": "pet", "design": "a grey kitten"})["species"] == "cat"


def test_compiler_reuses_props_and_passes_sequence_context():
    compiler = DeepSeekAnimationCompiler(Settings(OPENAI_API_KEY="sk-test"))
    prompts: list[str] = []

    async def fake_create(**kwargs):
        user = kwargs["messages"][1]["content"]
        prompts.append(user)
        if len(prompts) == 1:
            content = "const PALETTE = { bg: '#0d1526' };"
        elif user.startswith("Write `function draw"):
            name = user.split("function ")[1].split("(")[0]
            content = f"function {name}(g, x, y, state = {{}}) {{}}"
        else:
            content = "g.fillRect(0, 0, 10, 10);"
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")], usage=None,
        )

    compiler.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(side_effect=fake_create))))
    shared, compiled = asyncio.run(compiler._compile_two_stage(
        scenes=_scenes(), visual_bible=BIBLE, art_direction_instructions="", duration=12, logical=[900, 1600],
        aspect="9:16", style_id="cinematic-editorial", visual_direction={"palette": {"bg": "#0d1526"}},
    ))
    assert shared.count("function drawProp_music_box") == 1
    shots = {int(p.split("drawShot_")[1].split("`")[0]): p for p in prompts if p.startswith("Write `drawShot_")}
    assert "SEQUENCE CONTINUITY (shot 2 of 3, link = continue)" in shots[1]
    assert "drawProp_music_box(g, pp0.x, pp0.y" in shots[1]
    assert "Ease.lerp(0.4, 1.0" in shots[1]
    assert "drawEnv_attic(g, absoluteTime" in shots[1]
    assert "a0.drawHandProp = (hg) => drawProp_music_box(hg" in shots[2]
    assert len(compiled) == 3
