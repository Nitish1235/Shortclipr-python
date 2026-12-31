"""Small in-frame 2D accents: planner tags, narration filter, shot prompt carry-through, and StudioKit drawings."""
from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.core.config import Settings
from app.services.deepseek_animation import DeepSeekAnimationCompiler, frame_accent_prompt
from app.services.deepseek_planner import DeepSeekStoryPlanner
from app.services.sequence_continuity import drop_unsupported_accents, normalize_scene_objects

KIT_PATH = Path(__file__).resolve().parents[1] / "drawn_by_code" / "styles" / "studio-kit.js"


def _blueprint_scenes(narration: str, objects: list[str]) -> dict:
    return {
        "visual_bible": {
            "environments": [{"id": "room", "name": "Room", "design": "Ordinary room"}],
            "props": [],
            "characters": [],
            "mechanisms": [],
        },
        "scenes": [
            {
                "index": i, "purpose": f"Beat {i}", "environment": "room", "props": [], "characters": [],
                "layout_type": "illustrated_scene", "visual_description": "A quiet room",
                "scene_objects": list(objects), "visual_change": "The room stays still",
                "narration_beat": narration,
            }
            for i in range(3)
        ],
    }


class FrameAccentTests(unittest.IsolatedAsyncioTestCase):
    async def test_planner_prompt_mentions_small_accent_objects(self):
        planner = DeepSeekStoryPlanner.__new__(DeepSeekStoryPlanner)
        planner._json_completion = AsyncMock(return_value={"visual_bible": {"environments": []}, "scenes": []})
        try:
            await planner._plan_animation_blueprint(
                brief="A text arrives during dinner",
                creative={
                    "title": "Ping", "content_mode": "story", "style_id": "cinematic-editorial",
                    "visual_language": "storybook_myth", "style_notes": "", "core_premise": "A message lands",
                    "visual_metaphor": "a phone", "motion_personality": {}, "visual_direction": {},
                    "beats": [{"index": 0, "text": "Sam sends a message.", "trigger_word": "message"}],
                },
                aspect_ratio="9:16", duration=15, total_frames=450,
            )
        except Exception:
            pass
        blueprint = planner._json_completion.await_args.kwargs.get("system_prompt", "")
        self.assertIn("optional and usually absent", blueprint)
        self.assertIn("at most 1-2 tagged `scene_objects`", blueprint)
        self.assertNotIn("You free tonight?", blueprint)
        self.assertNotIn("New message from Sam", blueprint)

    def test_tagged_scene_objects_survive_normalize(self):
        objects = normalize_scene_objects([
            "popup: New message from Sam",
            "chat: You free tonight?",
            "notify: 2 unread",
            "a wooden chair",
        ])
        self.assertEqual(objects[:2], ["popup: New message from Sam", "chat: You free tonight?"])
        self.assertNotIn("notify: 2 unread", objects)
        self.assertIn("a wooden chair", objects)

    def test_ordinary_line_drops_unsupported_chat_and_popup(self):
        kept = drop_unsupported_accents(
            ["chat: You free tonight?", "popup: New message from Sam", "a dumbbell"],
            "Why muscles grow after a workout",
        )
        self.assertEqual(kept, ["a dumbbell"])

    def test_text_message_line_may_keep_chat(self):
        kept = drop_unsupported_accents(
            ["chat: You free tonight?", "a phone"],
            "Sam sent a text: you free tonight?",
        )
        self.assertEqual(kept, ["chat: You free tonight?", "a phone"])

    async def test_planner_strips_copied_chat_from_ordinary_line(self):
        planner = DeepSeekStoryPlanner.__new__(DeepSeekStoryPlanner)
        planner._json_completion = AsyncMock(return_value=_blueprint_scenes(
            "Why muscles grow after a workout",
            ["chat: You free tonight?", "popup: New message from Sam", "a dumbbell"],
        ))
        _bible, scenes = await planner._plan_animation_blueprint(
            brief="Why muscles grow after a workout",
            creative={
                "title": "Muscle", "content_mode": "explainer", "style_id": "cinematic-editorial",
                "visual_language": "anatomical_bio", "style_notes": "", "core_premise": "Muscles repair",
                "visual_metaphor": "muscle fibers", "motion_personality": {}, "visual_direction": {},
                "beats": [
                    {"index": i, "text": "Why muscles grow after a workout", "trigger_word": "grow"}
                    for i in range(3)
                ],
            },
            aspect_ratio="9:16", duration=15, total_frames=450,
        )
        for scene in scenes:
            joined = " ".join(scene["scene_objects"]).lower()
            self.assertNotIn("chat:", joined)
            self.assertNotIn("popup:", joined)
            self.assertIn("a dumbbell", scene["scene_objects"])

    async def test_planner_keeps_chat_when_line_is_a_text(self):
        planner = DeepSeekStoryPlanner.__new__(DeepSeekStoryPlanner)
        planner._json_completion = AsyncMock(return_value=_blueprint_scenes(
            "Sam sent a text: you free tonight?",
            ["chat: You free tonight?", "a phone"],
        ))
        _bible, scenes = await planner._plan_animation_blueprint(
            brief="A late night text",
            creative={
                "title": "Text", "content_mode": "story", "style_id": "cinematic-editorial",
                "visual_language": "storybook_myth", "style_notes": "", "core_premise": "A text arrives",
                "visual_metaphor": "a phone", "motion_personality": {}, "visual_direction": {},
                "beats": [
                    {"index": i, "text": "Sam sent a text: you free tonight?", "trigger_word": "text"}
                    for i in range(3)
                ],
            },
            aspect_ratio="9:16", duration=15, total_frames=450,
        )
        self.assertEqual(scenes[0]["scene_objects"], ["chat: You free tonight?", "a phone"])

    def test_kit_functions_exist(self):
        source = KIT_PATH.read_text(encoding="utf-8")
        for name in ("messagePopup", "chatBubble", "notifyChip", "colorCallout"):
            self.assertIn(f"function {name}(", source)
            self.assertIn(name, source.split("const StudioKit = Object.freeze({", 1)[1])

    def test_compiler_carries_tagged_scene_objects_into_shot_prompt(self):
        compiler = DeepSeekAnimationCompiler(Settings(OPENAI_API_KEY="sk-test"))
        prompts: list[tuple[str, str]] = []

        async def fake_create(**kwargs):
            system = kwargs["messages"][0]["content"]
            user = kwargs["messages"][1]["content"]
            prompts.append((system, user))
            if len(prompts) == 1:
                content = "const PALETTE = { bg: '#101820' };"
            elif user.startswith("Write `function draw"):
                name = user.split("function ")[1].split("(")[0]
                content = f"function {name}(g, x, y, state = {{}}) {{}}"
            else:
                content = "g.fillRect(0, 0, 10, 10);"
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")], usage=None,
            )

        compiler.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(side_effect=fake_create))))
        asyncio.run(compiler._compile_two_stage(
            scenes=[{
                "index": 0, "start_frame": 0, "end_frame": 150, "purpose": "Ping",
                "narration_beat": "Sam sends a text message.", "trigger_word": "message", "trigger_t": 1.1,
                "environment": "kitchen", "props": [], "characters": [],
                "layout_type": "illustrated_scene",
                "visual_proof": "A quiet kitchen as a message arrives",
                "scene_objects": ["popup: New message from Sam", "chat: You free tonight?", "a ceramic mug"],
                "visual_description": "Kitchen table with a mug",
                "start_state": "Quiet table", "end_state": "Message visible",
            }],
            visual_bible={
                "style_id": "cinematic-editorial", "content_mode": "story", "visual_language": "storybook_myth",
                "characters": [], "props": [],
                "environments": [{"id": "kitchen", "name": "Kitchen", "design": "Warm kitchen"}],
            },
            art_direction_instructions="", duration=5, logical=[900, 1600], aspect="9:16",
            style_id="cinematic-editorial", visual_direction={"palette": {"bg": "#101820"}},
        ))
        shot_system, shot_user = next((system, user) for system, user in prompts if user.startswith("Write `drawShot_"))
        self.assertIn("only when that tagged SCENE_OBJECT is present", shot_system)
        self.assertIn("just because the kit function exists", shot_system)
        self.assertIn("large enough to read", shot_system)
        self.assertIn("caption area", shot_system)
        self.assertIn("popup: New message from Sam", shot_user)
        self.assertIn("chat: You free tonight?", shot_user)
        self.assertIn("a ceramic mug", shot_user)
        self.assertIn("StudioKit.messagePopup", shot_user)
        self.assertIn("StudioKit.chatBubble", shot_user)

    def test_compiler_does_not_invite_chat_on_ordinary_line(self):
        compiler = DeepSeekAnimationCompiler(Settings(OPENAI_API_KEY="sk-test"))
        prompts: list[tuple[str, str]] = []

        async def fake_create(**kwargs):
            user = kwargs["messages"][1]["content"]
            prompts.append((kwargs["messages"][0]["content"], user))
            if len(prompts) == 1:
                content = "const PALETTE = { bg: '#101820' };"
            elif user.startswith("Write `function draw"):
                name = user.split("function ")[1].split("(")[0]
                content = f"function {name}(g, x, y, state = {{}}) {{}}"
            else:
                content = "g.fillRect(0, 0, 10, 10);"
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")], usage=None,
            )

        compiler.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(side_effect=fake_create))))
        asyncio.run(compiler._compile_two_stage(
            scenes=[{
                "index": 0, "start_frame": 0, "end_frame": 150, "purpose": "Muscle",
                "narration_beat": "Why muscles grow after a workout", "trigger_word": "grow", "trigger_t": 1.1,
                "environment": "gym", "props": [], "characters": [],
                "layout_type": "illustrated_scene",
                "visual_proof": "A muscle fiber repairing",
                "scene_objects": ["chat: You free tonight?", "a dumbbell"],
                "visual_description": "A gym with a dumbbell",
            }],
            visual_bible={
                "style_id": "cinematic-editorial", "content_mode": "explainer", "visual_language": "anatomical_bio",
                "characters": [], "props": [],
                "environments": [{"id": "gym", "name": "Gym", "design": "Quiet gym"}],
            },
            art_direction_instructions="", duration=5, logical=[900, 1600], aspect="9:16",
            style_id="cinematic-editorial", visual_direction={"palette": {"bg": "#101820"}},
        ))
        _shot_system, shot_user = next((system, user) for system, user in prompts if user.startswith("Write `drawShot_"))
        self.assertNotIn("chat: You free tonight?", shot_user)
        self.assertNotIn("StudioKit.chatBubble", shot_user)
        self.assertIn("a dumbbell", shot_user)
        self.assertNotIn("FRAME ACCENTS", shot_user)

    def test_unknown_objects_stay_untagged(self):
        self.assertEqual(frame_accent_prompt(["a ceramic mug"]), "")
        hint = frame_accent_prompt(["popup: New message from Sam", "a ceramic mug"])
        self.assertIn("StudioKit.messagePopup", hint)
        self.assertNotIn("ceramic mug", hint)
