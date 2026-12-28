import asyncio
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import Settings
from app.services import character_rig as rig
from app.services.deepseek_animation import DeepSeekAnimationCompiler
from app.services.visual_languages import normalize_layout_type

RIG_JS = Path(__file__).resolve().parents[1] / "drawn_by_code" / "styles" / "comic-rig.js"


def _node(script: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    loader = "const ctx={};require('vm').runInNewContext(require('fs').readFileSync(process.argv[1],'utf8'),ctx);"
    proc = subprocess.run(
        [node, "-e", loader + script.replace("require(process.argv[1])", "ctx.ComicRig"), str(RIG_JS)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(proc.stdout)


def test_python_vocabulary_matches_comic_rig():
    api = _node(
        "const R=require(process.argv[1]);"
        "console.log(JSON.stringify({p:R.POSES,e:R.EXPRS,h:R.HAIR_STYLES,o:R.OUTFITS,hat:R.HATS,r:R.RENDER_STYLES}))"
    )
    assert tuple(api["p"]) == rig.POSES
    assert tuple(api["e"]) == rig.EXPRS
    assert tuple(api["h"]) == rig.HAIR_STYLES
    assert tuple(api["o"]) == rig.OUTFITS
    assert ("none", *api["hat"]) == rig.HATS
    assert {style for _, style in rig.LANGUAGE_RIG_STYLE.values()} <= set(api["r"])


def test_act_keeps_state_and_accepts_arrays():
    out = _node(
        "const R=require(process.argv[1]);"
        "const a=R.act(1,4,{setup:{pose:'point',expr:'happy',scale:1.5},action:{u:0.5,eyeScale:1.2}});"
        "const b=R.act(4,4,[{pose:'wave',expr:'surprised'},{pose:'cheer'}]);"
        "console.log(JSON.stringify({a,b}))"
    )
    assert out["a"]["pose"] == "point" and out["a"]["expr"] == "happy"
    assert out["a"]["scale"] == 1.5
    assert out["a"]["eyeScale"] >= 1
    assert out["b"]["pose"] == "cheer" and out["b"]["expr"] == "shock"


def test_rig_spec_is_sanitized_and_styled_per_language():
    spec = rig.normalize_rig(
        {"id": "nora", "kind": "human", "rig": {"hairStyle": "mohawk", "shirt": "red", "dna": {"headWidth": 9, "hat": "crown"}}},
        "storybook_myth",
    )
    assert spec["hairStyle"] in rig.HAIR_STYLES
    assert spec["shirt"].startswith("#")
    assert spec["dna"]["headWidth"] == 1.2
    assert spec["dna"]["renderStyle"] == "painterly_soft"
    assert rig.normalize_rig({"id": "dragon", "kind": "custom"}) is None


def test_layouts_keep_diagrams_out_of_story_and_character_shots():
    assert normalize_layout_type(None) == "illustrated_scene"
    assert normalize_layout_type("labeled_cutaway", "story") == "story_scene"
    assert normalize_layout_type("zoom_reveal", "explainer", has_characters=True) == "character_explainer"
    assert normalize_layout_type("labeled_cutaway", "explainer") == "labeled_cutaway"


def test_compiler_wires_rig_and_acting_into_shots():
    compiler = DeepSeekAnimationCompiler(Settings(OPENAI_API_KEY="sk-test"))
    prompts: list[str] = []

    async def fake_create(**kwargs):
        user = kwargs["messages"][1]["content"]
        prompts.append(user)
        content = "const PALETTE = { bg: '#0d1526' };" if len(prompts) == 1 else "g.fillRect(0, 0, 10, 10);"
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")], usage=None,
        )

    compiler.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(side_effect=fake_create))))
    shared, _ = asyncio.run(compiler._compile_two_stage(
        scenes=[{
            "index": 0, "start_frame": 0, "end_frame": 120, "purpose": "hook", "characters": ["nora"],
            "layout_type": "labeled_cutaway", "speaking_character": "nora",
            "character_acting": {"nora": {"start": {"pose": "walk", "expr": "worried"}, "end": {"pose": "cheer", "expr": "happy"}}},
        }],
        visual_bible={
            "style_id": "cinematic-editorial", "content_mode": "story", "visual_language": "storybook_myth",
            "characters": [{"id": "nora", "name": "Nora", "kind": "human", "rig": {"outfit": "dress"}}],
        },
        art_direction_instructions="", duration=4, logical=[900, 1600], aspect="9:16",
        style_id="cinematic-editorial", visual_direction={"palette": {"bg": "#0d1526"}},
    ))
    assert "ComicRig.drawCharacter(g, x, y, spec, a)" in shared
    assert '"outfit":"dress"' in shared
    shot = prompts[-1]
    assert "LAYOUT_TYPE = 'story_scene'" in shot
    assert "pose: 'cheer'" in shot and "speaking: true" in shot
