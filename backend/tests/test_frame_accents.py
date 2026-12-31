"""Small in-frame 2D accents: planner tags, shot prompt carry-through, and StudioKit drawings."""
from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.core.config import Settings
from app.services.deepseek_animation import DeepSeekAnimationCompiler, frame_accent_prompt
from app.services.deepseek_planner import DeepSeekStoryPlanner
from app.services.sequence_continuity import normalize_scene_objects

KIT_PATH = Path(__file__).resolve().parents[1] / "drawn_by_code" / "styles" / "studio-kit.js"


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
        self.assertIn("Small in-frame accents", blueprint)
        self.assertIn("at most 1-2 tagged `scene_objects`", blueprint)
        self.assertIn("`popup: New message from Sam`", blueprint)
        self.assertIn("Empty is the normal case", blueprint)
        self.assertLess(blueprint.count("popup:"), 4)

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
                "narration_beat": "Sam sends a message.", "trigger_word": "message", "trigger_t": 1.1,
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
        self.assertIn("StudioKit.messagePopup", shot_system)
        self.assertIn("StudioKit.chatBubble", shot_system)
        self.assertIn("large enough to read", shot_system)
        self.assertIn("caption area", shot_system)
        self.assertIn("popup: New message from Sam", shot_user)
        self.assertIn("chat: You free tonight?", shot_user)
        self.assertIn("a ceramic mug", shot_user)
        self.assertIn("StudioKit.messagePopup", shot_user)
        self.assertIn("StudioKit.chatBubble", shot_user)

    def test_unknown_objects_stay_untagged(self):
        self.assertEqual(frame_accent_prompt(["a ceramic mug"]), "")
        hint = frame_accent_prompt(["popup: New message from Sam", "a ceramic mug"])
        self.assertIn("StudioKit.messagePopup", hint)
        self.assertNotIn("ceramic mug", hint)
