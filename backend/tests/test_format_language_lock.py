"""Format-to-language mapping and planner language lock."""
from __future__ import annotations

import unittest
from unittest.mock import AsyncMock

from app.services.deepseek_planner import DeepSeekStoryPlanner, apply_format_language_lock
from app.services.style_registry import resolve_visual_style
from app.services.video_formats import (
    FORMAT_LANGUAGE_BY_ID,
    locked_visual_language_for_format,
    resolve_video_format,
)


PASSING_FORMAT_LANGUAGES = {
    "Grotesque / Gross-out Cartoon": "cartoon_world",
    "Paper Cutout Animation": "paper_cutout",
    "Storybook Illustration": "storybook_myth",
    "Pixel Art Animation": "retro_pixel_arcade",
    "Technical Blueprint & Systems": "blueprint_schematic",
    "Space & Cosmic Scale": "cosmos",
    "Cyberpunk & Neon Sci-Fi": "tech_glass",
    "Creeping Horror & Dread": "noir_documentary",
    "Inside-Look Cutaway": "anatomical_bio",
    "Editorial 2D Cinema": "editorial",
    "Graphic Novel Cinema": "cartoon_world",
    "Tactile Layered Paper Diorama": "paper_cutout",
    "Isometric Miniature Cinema": "isometric",
    "Cinematic Pixel Art": "retro_pixel_arcade",
    "Neon Noir Motion Cinema": "noir_documentary",
}


class FormatLanguageMappingTests(unittest.TestCase):
    def test_passing_formats_map_to_passed_languages(self) -> None:
        for name, language in PASSING_FORMAT_LANGUAGES.items():
            self.assertEqual(locked_visual_language_for_format(clip_type=name), language, name)
            self.assertEqual(
                locked_visual_language_for_format(visual_style=f"{name}|captions:hormozi_gold"),
                language,
                name,
            )

    def test_format_ids_and_specialist_names_are_covered(self) -> None:
        self.assertEqual(locked_visual_language_for_format(clip_type="grotesque_cartoon"), "cartoon_world")
        self.assertEqual(locked_visual_language_for_format(clip_type="Kinetic Editorial Motion"), "editorial")
        self.assertEqual(
            locked_visual_language_for_format(clip_type="Cinematic Blueprint / Technical Drafting"),
            "blueprint_schematic",
        )
        self.assertEqual(locked_visual_language_for_format(clip_type="Atmospheric 2.5D Illustration"), "storybook_myth")
        self.assertEqual(locked_visual_language_for_format(clip_type="Generative Art Cinema"), "editorial")
        self.assertEqual(locked_visual_language_for_format(clip_type="Retro Risograph / Print Studio"), "editorial")
        self.assertEqual(locked_visual_language_for_format(clip_type="Retro-Futurist Illustration"), "editorial")

    def test_ai_auto_has_no_language_lock(self) -> None:
        self.assertIsNone(locked_visual_language_for_format(clip_type="AI Auto"))
        self.assertIsNone(locked_visual_language_for_format(clip_type="AI Auto", visual_style="AI Auto|captions:hormozi_gold"))
        self.assertNotIn("ai_auto", FORMAT_LANGUAGE_BY_ID)

    def test_failed_formats_are_not_required_to_map(self) -> None:
        self.assertIsNone(locked_visual_language_for_format(clip_type="Rubber Hose Animation"))
        self.assertIsNone(locked_visual_language_for_format(clip_type="Mixed-Media Collage"))

    def test_selectable_format_names_resolve_without_crashing(self) -> None:
        self.assertIsNone(resolve_visual_style("AI Auto|captions:hormozi_gold"))
        self.assertEqual(resolve_visual_style("Grotesque / Gross-out Cartoon|captions:hormozi_gold"), "comic")
        self.assertEqual(resolve_visual_style("Editorial 2D Cinema|captions:off"), "cinematic-editorial")
        self.assertEqual(resolve_video_format(clip_type="Paper Cutout Animation")["id"], "paper_cutout")


def _creative(**overrides):
    data = {
        "title": "Locked look",
        "core_premise": "A topic",
        "content_mode": "explainer",
        "music": "curious",
        "music_shift": None,
        "visual_metaphor": "A lens",
        "visual_language": "comic_pop",
        "secondary_visual_language": "whiteboard",
        "room_theme": None,
        "style_id": "comic",
        "style_notes": "",
        "motion_personality": {},
        "visual_direction": {},
        "narration": "One two three four five six.",
        "narration_mode": "single_narrator",
        "voice_cast": [],
        "dialogue_segments": [],
        "beats": [
            {"index": 0, "text": "First beat lands.", "trigger_word": "First"},
            {"index": 1, "text": "Second beat follows.", "trigger_word": "Second"},
            {"index": 2, "text": "Third beat closes.", "trigger_word": "Third"},
        ],
    }
    data.update(overrides)
    return data


def _blueprint_result(creative):
    bible = {
        "style_id": creative["style_id"],
        "style_notes": "",
        "visual_direction": {},
        "visual_language": creative["visual_language"],
        "characters": [],
        "props": [],
        "environments": [{"id": "stage", "name": "Stage", "design": "A clear place"}],
        "mechanisms": [],
    }
    scenes = [
        {"index": 0, "start_frame": 0, "end_frame": 150, "environment": "stage", "narration_beat": "First beat lands."},
        {"index": 1, "start_frame": 150, "end_frame": 300, "environment": "stage", "narration_beat": "Second beat follows."},
        {"index": 2, "start_frame": 300, "end_frame": 450, "environment": "stage", "narration_beat": "Third beat closes."},
    ]
    return bible, scenes


class PlannerLanguageLockTests(unittest.IsolatedAsyncioTestCase):
    async def _plan_with_stubbed_creative(self, project):
        planner = DeepSeekStoryPlanner.__new__(DeepSeekStoryPlanner)
        planner.client = object()
        planner._write_story = AsyncMock(return_value=None)
        planner._plan_creative_direction = AsyncMock(return_value=_creative())
        captured = {}

        async def fake_blueprint(*, brief, creative, aspect_ratio, duration, total_frames):
            captured["creative"] = dict(creative)
            return _blueprint_result(creative)

        planner._plan_animation_blueprint = fake_blueprint
        plan = await planner.plan(project)
        return plan, captured["creative"]

    async def test_non_auto_format_forces_mapped_language_before_blueprint(self) -> None:
        plan, creative = await self._plan_with_stubbed_creative({
            "brief": "Explain how a cartoon chase works",
            "duration_seconds": 15,
            "language": "en",
            "aspect_ratio": "9:16",
            "clip_type": "Grotesque / Gross-out Cartoon",
            "visual_style": "Grotesque / Gross-out Cartoon|captions:hormozi_gold",
            "voice_id": "ai_auto",
        })
        self.assertEqual(creative["visual_language"], "cartoon_world")
        self.assertIsNone(creative.get("secondary_visual_language"))
        self.assertEqual(creative["style_id"], "comic")
        self.assertEqual(plan["visual_language"], "cartoon_world")
        self.assertEqual(plan["visual_bible"]["visual_language"], "cartoon_world")

    async def test_ai_auto_keeps_the_model_language(self) -> None:
        plan, creative = await self._plan_with_stubbed_creative({
            "brief": "Explain how a cartoon chase works",
            "duration_seconds": 15,
            "language": "en",
            "aspect_ratio": "9:16",
            "clip_type": "AI Auto",
            "visual_style": "AI Auto|captions:hormozi_gold",
            "voice_id": "ai_auto",
        })
        self.assertEqual(creative["visual_language"], "comic_pop")
        self.assertEqual(plan["visual_language"], "comic_pop")

    def test_lock_helper_clears_conflicting_secondary_language(self) -> None:
        creative = apply_format_language_lock(
            _creative(),
            format_profile=resolve_video_format(clip_type="Space & Cosmic Scale"),
            visual_style="Space & Cosmic Scale|captions:hormozi_gold",
        )
        self.assertEqual(creative["visual_language"], "cosmos")
        self.assertIsNone(creative["secondary_visual_language"])
        self.assertEqual(creative["style_id"], "cinematic-editorial")
