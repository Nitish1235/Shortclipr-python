"""Autonomous animation director: parallel path, rig contract, and plan quality."""
from __future__ import annotations

import asyncio
import hashlib
import inspect
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.animation_director import CLIP_TYPE, ENGINE, is_director
from app.animation_director.compiler import compile_generated_program
from app.animation_director.directed_sample import compile_directed_sample, sample_code_payload
from app.animation_director.director import AnimationDirector, DirectorError, assert_prompts_are_preset_free
from app.animation_director.jobs import plan_job
from app.animation_director.plan import normalize_production_plan, plan_issues, visual_goes_beyond_narration
from app.animation_director.prompts import CODE_SYSTEM, DIRECTOR_SYSTEM, production_user_prompt
from app.animation_director.rig import enforce_rig_usage, normalize_director_character, rig_wrapper_js
from app.models.schemas import CreateProjectRequest
from app.parallax_studio import is_parallax
from app.services.automation.constants import AUTOMATION_CLIP_TYPE
from app.services.credits import estimate_credits
from app.services.deepseek_animation import DeepSeekAnimationCompiler
from app.services.deepseek_planner import DeepSeekStoryPlanner
from app.services import storytelling
from app.services.visual_languages import build_router_menu

ROOT = Path(__file__).resolve().parents[1]
LEGACY_FILES = {
    "app/services/storytelling.py": ROOT / "app/services/storytelling.py",
    "app/services/deepseek_planner.py": ROOT / "app/services/deepseek_planner.py",
    "app/services/deepseek_animation.py": ROOT / "app/services/deepseek_animation.py",
    "app/services/visual_languages.py": ROOT / "app/services/visual_languages.py",
    "app/services/automation/engine.py": ROOT / "app/services/automation/engine.py",
    "app/services/drawn_by_code_renderer.py": ROOT / "app/services/drawn_by_code_renderer.py",
    "app/services/character_rig.py": ROOT / "app/services/character_rig.py",
    "drawn_by_code/styles/comic-rig.js": ROOT / "drawn_by_code/styles/comic-rig.js",
}


def _project(**overrides):
    data = {
        "id": "proj-director",
        "brief": "How a harbor town keeps time with the tide",
        "duration_seconds": 15,
        "aspect_ratio": "9:16",
        "language": "en",
        "clip_type": CLIP_TYPE,
        "visual_style": CLIP_TYPE,
        "voice_id": "ai_auto",
    }
    data.update(overrides)
    return data


def _raw_plan():
    return {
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
                "dna": {"renderStyle": "painterly_soft", "hat": "beanie"},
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
                "composition": "Wide quay, Mara small against the climbing water",
                "characters": ["mara"],
                "objects": ["tide_clock"],
                "environment": "quay",
                "supporting_elements": ["gulls cutting the mast line", "a brass tide clock racing the water"],
                "visual_direction": "The clock hands sprint while the tide stair disappears under foam.",
                "movement": "Mara runs; ropes sway; clock hands race",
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
                "composition": "Calendar pages cross her path in the foreground",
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
                "composition": "Mara plants the clock above the waterline",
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


class FakeLLM:
    def __init__(self, plan=None, code=None):
        self.plan = plan or _raw_plan()
        self.code = code
        self.calls = []

    async def __call__(self, stage, system, user, max_tokens):
        self.calls.append({"stage": stage, "system": system, "user": user, "max_tokens": max_tokens})
        if stage.startswith("plan"):
            return self.plan
        if self.code is not None:
            if callable(self.code):
                return self.code(stage, user)
            return self.code
        payload = sample_code_payload()
        if stage.startswith("code.shared"):
            return {"shared_js": payload["shared_js"]}
        if stage.startswith("code.scene."):
            index = int(stage.split(".")[2])
            scene = next(item for item in payload["scenes"] if item["index"] == index)
            return {"index": index, "draw_js": scene["draw_js"]}
        raise RuntimeError("no code")


def test_legacy_pipeline_entry_points_remain():
    assert hasattr(DeepSeekStoryPlanner, "plan")
    assert hasattr(DeepSeekAnimationCompiler, "compile")
    assert hasattr(storytelling, "film_topic")
    assert hasattr(storytelling, "story_prompt")
    assert "cartoon_world" in build_router_menu() or "comic_pop" in str(build_router_menu())
    internal = (ROOT / "app/routers/internal.py").read_text(encoding="utf-8")
    assert "planner.plan(" in internal
    assert "compiler.compile(" in internal
    assert "is_parallax" in internal
    assert "is_director" in internal
    assert AUTOMATION_CLIP_TYPE == "AI Auto"
    assert not is_director({"clip_type": "AI Auto"})
    assert not is_parallax({"clip_type": CLIP_TYPE})
    assert is_director({"clip_type": CLIP_TYPE})
    for rel, path in LEGACY_FILES.items():
        assert path.is_file(), rel
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert len(digest) == 64


def test_director_clip_type_is_accepted_by_api_schema():
    req = CreateProjectRequest(brief="How a harbor town keeps time", clip_type=CLIP_TYPE, visual_style=CLIP_TYPE)
    assert req.clip_type == CLIP_TYPE
    assert estimate_credits(req.clip_type, 30, req.visual_style) == 30
    auto = CreateProjectRequest(brief="How a harbor town keeps time", clip_type="AI Auto")
    assert auto.clip_type == "AI Auto"


def test_director_prompts_do_not_inject_style_presets():
    assert_prompts_are_preset_free()
    prompt = production_user_prompt(_project(), [])
    blob = "\n".join([DIRECTOR_SYSTEM, CODE_SYSTEM, prompt])
    for marker in ("cartoon_world", "comic_pop", "visual_languages", "StudioKit.backdrop", "blueprint_schematic"):
        assert marker not in blob
    assert "Art direction" in DIRECTOR_SYSTEM or "art direction" in DIRECTOR_SYSTEM.lower()


def test_production_plan_from_topic_without_style_presets():
    director = AnimationDirector(llm=FakeLLM())
    plan = asyncio.run(director.build_production_plan(_project()))
    assert plan["engine"] == ENGINE
    assert plan["topic"].startswith("How a harbor")
    assert "visual_language" not in plan or plan.get("visual_language") in (None, "")
    assert plan["art_direction"]["visual_language"]
    assert "cartoon_world" not in json.dumps(plan)
    assert plan["narration"]
    assert plan["concept"] and plan["hook"] and plan["storyline"]
    assert len(plan["scenes"]) >= 3
    for scene in plan["scenes"]:
        assert scene["narration"]
        assert scene["objective"]
        assert scene["camera"]
        assert scene["movement"]
        assert visual_goes_beyond_narration(scene)
    assert plan_issues(plan) == []


def test_scene_plan_requires_picture_beyond_literal_narration():
    scene = {
        "narration": "Mara runs the quay",
        "visual_direction": "Mara runs the quay",
        "composition": "Mara runs the quay",
        "environment": "quay",
        "movement": "Mara runs",
        "supporting_elements": [],
    }
    assert visual_goes_beyond_narration(scene) is False
    scene["supporting_elements"] = ["calendar pages tearing free in the wind"]
    scene["visual_direction"] = "Days peel off a wind calendar while she weaves through them."
    assert visual_goes_beyond_narration(scene) is True


def test_rig_compatibility_is_enforced():
    messy = {
        "id": "mara",
        "name": "Mara",
        "kind": "human",
        "rig": {"hairStyle": "mohawk", "shirt": "red", "dna": {"headWidth": 9, "hat": "beanie", "renderStyle": "painterly_soft"}},
    }
    clean = normalize_director_character(messy)
    assert clean["draw"] == "comic_rig"
    assert clean["rig"]["hairStyle"] in {"short_messy", "spiky", "pompadour", "swept", "bob", "long_wavy", "curly", "bun", "bun_bangs", "ponytail", "bald"}
    assert 0.8 <= clean["rig"]["dna"]["headWidth"] <= 1.2
    wrapper = rig_wrapper_js(clean)
    assert wrapper and "ComicRig.drawCharacter" in wrapper
    assert "painterly_soft" in wrapper
    with pytest.raises(ValueError, match="ComicRig"):
        enforce_rig_usage("function drawScene_0(){ g.fillRect(0,0,10,10); }", [clean])
    enforce_rig_usage(wrapper + "\ndrawChar_mara(g,0,0,{}); ComicRig.drawCharacter;", [clean])


def test_directed_sample_stages_world_and_is_renderable():
    plan, program = compile_directed_sample()
    source = program["scene_js"]
    assert program["engine"] == ENGINE
    assert program["compiler"] == "directed-sample"
    assert "ComicRig.drawCharacter" in source
    assert "drawChar_mara" in source
    assert "drawEnv_quay" in source
    assert "drawProp_tide_clock" in source
    assert "drawProp_wind_calendar" in source
    assert "maraX" in source
    assert source.count("harborCamera") >= 3
    DeepSeekAnimationCompiler.validate_compiled_program(program)
    node = shutil.which("node")
    if node:
        proc = subprocess.run([node, "--check"], input=source, text=True, capture_output=True)
        assert proc.returncode == 0, proc.stderr
    compositions = [scene["composition"] for scene in plan["scenes"]]
    assert len(set(compositions)) == len(compositions)


def test_jobs_do_not_import_template_fallback():
    jobs = (ROOT / "app/animation_director/jobs.py").read_text(encoding="utf-8")
    director = (ROOT / "app/animation_director/director.py").read_text(encoding="utf-8")
    assert "compile_fallback_program" not in jobs
    assert "compile_fallback_program" not in director
    assert not (ROOT / "app/animation_director/fallback.py").exists()


def test_generated_code_must_use_rig_wrappers():
    plan = normalize_production_plan(_raw_plan(), _project())
    bad = {
        "shared_js": "function drawEnv_quay(g,W,H,t){ g.fillRect(0,0,W,H); }",
        "scenes": [
            {"index": 0, "draw_js": "g.fillStyle='#123456'; g.fillRect(0,0,env.W,env.H);"},
            {"index": 1, "draw_js": "g.fillStyle='#123456'; g.fillRect(0,0,env.W,env.H);"},
            {"index": 2, "draw_js": "g.fillStyle='#123456'; g.fillRect(0,0,env.W,env.H);"},
        ],
    }
    with pytest.raises(ValueError, match="ComicRig|drawEnv_|drawProp_"):
        compile_generated_program(plan, bad)


def test_code_generation_asks_per_scene_and_repairs():
    asyncio.run(_per_scene_code_case())


async def _per_scene_code_case():
    attempts = {"scene0": 0}

    def fake_code(stage, user):
        payload = sample_code_payload()
        if stage.startswith("code.shared"):
            return {"shared_js": payload["shared_js"]}
        index = int(stage.split(".")[2])
        if index == 0:
            attempts["scene0"] += 1
            if attempts["scene0"] == 1:
                return {"index": 0, "draw_js": "g.fillRect(0,0,env.W,env.H);"}
        scene = next(item for item in payload["scenes"] if item["index"] == index)
        return {"index": index, "draw_js": scene["draw_js"]}

    director = AnimationDirector(llm=FakeLLM(code=fake_code))
    plan = normalize_production_plan(_raw_plan(), _project())
    program = await director.write_animation_code(plan)
    assert program["compiler"] == "director-canvas"
    assert attempts["scene0"] >= 2
    stages = [call["stage"] for call in director.llm.calls]
    assert "code.shared" in stages
    assert "code.scene.0" in stages
    assert "code.scene.1" in stages
    assert "code.scene.2" in stages
    assert any(stage.startswith("code.scene.0.repair") for stage in stages)


def test_failed_code_does_not_ship_a_template():
    asyncio.run(_failed_code_case())


async def _failed_code_case():
    director = AnimationDirector(llm=FakeLLM(code={"shared_js": "function drawEnv_quay(g){ g.fillRect(0,0,10,10); }"}))
    plan = normalize_production_plan(_raw_plan(), _project())
    with pytest.raises(DirectorError):
        await director.write_animation_code(plan)


def test_job_adapter_reuses_persisted_plan_and_returns_scene_js():
    asyncio.run(_job_adapter_case())


async def _job_adapter_case():
    saved = {}

    async def synth(payload):
        assert "harbor" in payload["narration"].lower() or "Mara" in payload["narration"]
        return "audio-obj", "ts-obj", b"[]"

    async def save(**values):
        saved.update(values)

    async def progress(_pct):
        return None

    director = AnimationDirector(llm=FakeLLM())
    plan, program, scenes, audio, ts = await plan_job(
        _project(), {}, None, synth, save, progress, director=director,
    )
    assert audio == "audio-obj" and ts == "ts-obj"
    assert plan["engine"] == ENGINE
    assert "scene_js" in program
    assert scenes[0]["scene_js"] == program["scene_js"]
    assert "story_plan" in saved and "animation_program" in saved

    reused_director = AnimationDirector(llm=FakeLLM(plan={"bad": True}))
    plan2, program2, *_ = await plan_job(
        _project(),
        {
            "story_plan": saved["story_plan"],
            "animation_program": saved["animation_program"],
            "audio_object": audio,
            "timestamps_object": ts,
        },
        None, synth, save, progress, director=reused_director,
    )
    assert plan2["title"] == plan["title"]
    assert program2["scene_js"] == program["scene_js"]
    assert reused_director.llm.calls == []


def test_legacy_planner_signature_unchanged():
    params = inspect.signature(DeepSeekStoryPlanner.plan).parameters
    assert "project" in params
    assert "format_overrides" in params
