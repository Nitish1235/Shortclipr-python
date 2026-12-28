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


def test_lip_sync_follows_spoken_words():
    out = _node(
        "const R=require(process.argv[1]);"
        "const tr=[[0.5,1.0,'aa'],[1.5,2.0,'mm']];"
        "console.log(JSON.stringify([0.2,0.75,1.2,1.75,2.5].map(t=>R.speechAt(tr,t).open)))"
    )
    assert out[0] == 0 and out[2] == 0 and out[4] == 0
    assert out[1] > 0.8 and out[3] == 0


def test_action_pose_reports_its_own_clock():
    out = _node(
        "const R=require(process.argv[1]);"
        "console.log(JSON.stringify(R.act(2,4,{setup:{pose:'idle'},action:{u:0.5,pose:'pickup'}})))"
    )
    assert out["pose"] == "pick_up"
    assert 1.0 < out["_poseT"] < 2.0


def test_speech_track_prefers_real_timestamps():
    scene = {"start_frame": 0, "end_frame": 90, "narration_beat": "Hello there, friend."}
    fallback = rig.speech_track(scene)
    assert [w[2] for w in fallback] == ["Hello", "there,", "friend."]
    assert fallback[-1][1] <= 3
    scene["speech_words"] = [[0.1, 0.4, "hello"]]
    assert rig.speech_track(scene) == [[0.1, 0.4, "hello"]]


def test_faces_vary_between_films():
    base = {"id": "nora", "kind": "human", "rig": {"outfit": "dress"}}
    one = rig.normalize_rig({**base, "face_seed": "a"})
    two = rig.normalize_rig({**base, "face_seed": "b"})
    assert one["dna"] != two["dna"]
    assert rig.normalize_rig({**base, "face_seed": "a"}) == one
