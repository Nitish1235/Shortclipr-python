"""Tests for the 2D storyline stage and narration delivery."""
from __future__ import annotations

import json
import unittest
from unittest.mock import AsyncMock, patch

from app.core.config import Settings
from app.services import storytelling as st
from app.services.deepseek_planner import DeepSeekStoryPlanner
from app.services.voices import DeepgramTTS


def _raw(**over):
    data = {
        "title": "The Last Lantern",
        "content_mode": "story",
        "storyline": {"logline": "A girl relights her village lantern."},
        "narrator_voice": "flux-jack-en",
        "characters": [{"id": "Mira", "name": "Mira", "who": "a girl", "voice_id": "flux-jack-en"}],
        "beats": [
            {"role": "hook", "speaker": "narrator", "text": "Mira's lantern went dark on the longest night", "trigger_word": "lantern"},
            {"role": "want", "speaker": "Mira", "text": "Mira: I will light it again.", "trigger_word": "nope"},
            {"role": "turn", "speaker": "narrator", "text": "But the storm swallowed the path.", "trigger_word": "storm"},
            {"role": "ending", "speaker": "ghost", "text": "So she lit it with her own spark.", "trigger_word": "spark"},
        ],
    }
    data.update(over)
    return data


class StorytellingTests(unittest.IsolatedAsyncioTestCase):
    def test_arcs_fit_every_length(self):
        for mode in st.ARCS:
            for n in range(3, 13):
                arc = st.arc_for(mode, n)
                self.assertEqual(len(arc), n)
                self.assertEqual((arc[0], arc[-1]), ("hook", "ending"))

    def test_speakable_keeps_meaning(self):
        self.assertEqual(st.speakable("Remember: 50% of it is water"), "Remember, 50 percent of it is water.")
        self.assertEqual(st.speakable("Narrator: **Now** look — closely"), "Now look, closely.")
        self.assertEqual(st.speakable("Mira: Go!", names=("Mira",)), "Go!")

    def test_story_casting_and_triggers(self):
        story = st.validate_story(_raw(), 4, 3, "en", "ai_auto")
        mira = story["characters"][0]
        self.assertEqual(mira["id"], "mira")
        self.assertNotEqual(mira["voice_id"], story["narrator_voice"])
        self.assertEqual(story["beats"][1]["text"], "I will light it again.")
        self.assertEqual(story["beats"][1]["trigger_word"], "light")
        self.assertEqual(story["beats"][3]["speaker"], "narrator")
        fixed = st.validate_story(_raw(), 4, 3, "en", "flux-cole-en")
        self.assertEqual({b["voice_id"] for b in fixed["beats"]}, {"flux-cole-en"})
        spanish = st.validate_story(_raw(), 4, 3, "Spanish", "ai_auto")
        self.assertTrue(all(b["voice_id"].endswith("-es") for b in spanish["beats"]))
        self.assertIsNone(st.validate_story(_raw(beats=[]), 4, 3, "en", "ai_auto"))

    def test_editor_only_keeps_improvements(self):
        story = st.validate_story(_raw(), 4, 3, "en", "ai_auto")
        self.assertTrue(st.script_issues(story, 4, 40, 44))
        longer = {"beats": [{"text": b["text"][:-1] + " and then some more words here."} for b in story["beats"]]}
        self.assertIsNot(st.apply_edit(story, longer, "en", 4, 40, 44), story)
        self.assertIs(st.apply_edit(story, {"beats": []}, "en", 4, 40, 44), story)

    async def test_planner_locks_script_and_voices_narration(self):
        planner = DeepSeekStoryPlanner.__new__(DeepSeekStoryPlanner)
        story = st.validate_story(_raw(), 4, 3, "en", "ai_auto")
        planner._json_completion = AsyncMock(return_value={"beats": [{"text": "Rewritten.", "visual_proof": "A lantern"}] * 3})
        creative = await planner._plan_creative_direction(
            brief="A girl and a lantern", duration=15, language="en", aspect_ratio="9:16", target_shots=4,
            min_words=32, max_words=36, requested_voice_id="ai_auto", explicit_style=None, optional_hint="", story=story,
        )
        self.assertEqual(creative["narration_beats"], [b["text"] for b in story["beats"]])
        self.assertEqual(creative["content_mode"], "story")
        self.assertEqual(creative["dialogue_segments"][0]["voice_id"], "flux-jack-en")
        self.assertEqual(creative["narration_mode"], "multi_voice")

    async def test_failed_storyline_falls_back(self):
        planner = DeepSeekStoryPlanner.__new__(DeepSeekStoryPlanner)
        planner._json_completion = AsyncMock(side_effect=RuntimeError("down"))
        story = await planner._write_story(
            brief="x", duration=15, language="en", target_shots=4, minimum_scenes=3,
            min_words=32, max_words=36, requested_voice_id="ai_auto", optional_hint="",
        )
        self.assertIsNone(story)

    async def test_grouped_narration_keeps_beat_timestamps(self):
        roles = ["hook", "setup", "rising", "turn", "ending"]
        beats = [{"index": i, "speaker": "narrator", "voice_id": "flux-jack-en", "story_role": r,
                  "text": "One two three four."} for i, r in enumerate(roles)]
        segs = st.delivery(beats, 10)
        self.assertEqual([[b["index"] for b in s["beats"]] for s in segs], [[0], [1, 2], [3, 4]])
        self.assertGreaterEqual(segs[1]["pause_after_ms"], 280)
        tts = DeepgramTTS(Settings(DEEPGRAM_API_KEY="k", DEEPGRAM_ENABLE_STT_TIMESTAMPS=False))
        with patch.object(DeepgramTTS, "_speak_once", new=AsyncMock(return_value=b"ID3")), \
                patch.object(DeepgramTTS, "_probe_audio_duration", new=AsyncMock(return_value=2.0)), \
                patch.object(DeepgramTTS, "_concat_mp3_segments", new=AsyncMock(return_value=(b"ID3", [0.0, 2.2, 4.5]))):
            _, ts = await tts.synthesize_dialogue(segs, "ai_auto")
            self.assertEqual(sorted({w["beat_index"] for w in json.loads(ts)}), [0, 1, 2, 3, 4])
            heard = [{"word": w["word"], "start": w["start"], "end": w["end"]} for w in json.loads(ts)]
            with patch.object(DeepgramTTS, "_extract_stt_word_timestamps", new=AsyncMock(return_value=heard)):
                _, ts = await tts.synthesize_dialogue(segs, "ai_auto")
        words = json.loads(ts)
        self.assertEqual([w["beat_index"] for w in words[::4]], [0, 1, 2, 3, 4])
        self.assertNotIn("_seg", words[0])

    def test_story_prompt_keeps_the_users_scene(self):
        system, _ = st.story_prompt("A paper boat carries a letter across a stormy sea", 45, "en", 10, 96, 108, "ai_auto")
        self.assertIn("A girl, a lighthouse keeper, and a puddle replace the scene", system)
        self.assertIn("WHEN THE TOPIC IS THIN, VAGUE, OR IMPROPER", system)
        self.assertIn("Invent a clear plot, concrete subjects", system)
        self.assertIn("In a story, do not address the viewer", system)

    def test_script_that_drops_the_topic_is_flagged(self):
        story = st.validate_story(_raw(), 4, 3, "en", "ai_auto")
        issues = st.script_issues(story, 4, 1, 200, "A paper boat carries a letter across a stormy sea")
        self.assertTrue(any("left the user's topic" in issue for issue in issues))
        kept = st.validate_story(_raw(beats=[
            {"text": "The paper boat carries the letter into the stormy sea."},
            {"text": "A wave lifts the boat, but the letter stays dry."},
            {"text": "The stormy sea finally lets the boat pass."},
            {"text": "The letter reaches the far shore."},
        ]), 4, 3, "en", "ai_auto")
        self.assertFalse(any("left the user's topic" in issue for issue in st.script_issues(kept, 4, 1, 200, "A paper boat carries a letter across a stormy sea")))

    def test_story_prompt_makes_characters_optional(self):
        system, _ = st.story_prompt("How Wi-Fi reaches your phone", 30, "en", 7, 64, 72, "ai_auto")
        self.assertIn("CHARACTERS ARE OPTIONAL", system)
        self.assertIn("Never add a generic presenter", system)
        self.assertIn("each beat is bigger, closer, or more surprising", system)

    async def test_planner_stages_a_full_frame(self):
        planner = DeepSeekStoryPlanner.__new__(DeepSeekStoryPlanner)
        planner._json_completion = AsyncMock(return_value={
            "title": "Wi-Fi",
            "content_mode": "explainer",
            "beats": [{"text": "A signal leaves the router.", "trigger_word": "signal", "visual_proof": "A router"}] * 4,
        })
        await planner._plan_creative_direction(
            brief="How Wi-Fi reaches your phone", duration=15, language="en", aspect_ratio="9:16", target_shots=4,
            min_words=32, max_words=36, requested_voice_id="ai_auto", explicit_style=None, optional_hint="",
        )
        system = planner._json_completion.await_args.kwargs["system_prompt"]
        self.assertIn("STAGE A FULL FRAME", system)
        self.assertIn("lone subject on a blank color field", system)

        planner._json_completion = AsyncMock(return_value={"visual_bible": {"environments": []}, "scenes": []})
        try:
            await planner._plan_animation_blueprint(
                brief="How Wi-Fi reaches your phone",
                creative={
                    "title": "Wi-Fi", "content_mode": "explainer", "style_id": "cinematic-editorial",
                    "visual_language": "cosmos", "style_notes": "", "core_premise": "A signal travels",
                    "visual_metaphor": "radio waves", "motion_personality": {}, "visual_direction": {},
                    "beats": [{"index": 0, "text": "A signal leaves the router.", "trigger_word": "signal"}],
                },
                aspect_ratio="9:16", duration=15, total_frames=450,
            )
        except Exception:
            pass
        blueprint = planner._json_completion.await_args.kwargs.get("system_prompt", "")
        self.assertIn("FULL FRAME", blueprint)
        self.assertIn("A gradient with no shapes is not a place", blueprint)
        self.assertIn("Keep `start_state` to who is where", blueprint)
        self.assertIn("fills the frame with the subject", blueprint)
        self.assertIn("`macro` fills the frame with the subject", blueprint)

    def test_shot_rules_keep_diagrams_and_closeups_clear(self):
        from app.services.deepseek_animation import DeepSeekAnimationCompiler
        source = __import__("inspect").getsource(DeepSeekAnimationCompiler._compile_two_stage)
        self.assertIn("keep labels, chart edges, and panel borders fully clear", source)
        self.assertIn("A close-up, extreme close-up, or macro fills the frame with the subject", source)

    def test_2d_craft_keeps_the_hero_in_a_place(self):
        from app.services.deepseek_animation import _CRAFT_REFERENCE_SNIPPET
        self.assertIn("A full frame is a place", _CRAFT_REFERENCE_SNIPPET)
        self.assertIn("highest contrast on the hero", _CRAFT_REFERENCE_SNIPPET)
        self.assertIn("A close-up, extreme close-up, or macro fills the frame with the subject", _CRAFT_REFERENCE_SNIPPET)
        self.assertIn("table, list, chart, map, diagram, or shape shot fills the frame", _CRAFT_REFERENCE_SNIPPET)

    async def test_data_format_can_plan_with_no_characters(self):
        from app.services.video_formats import VIDEO_FORMAT_PROFILES, apply_format_prompt_override
        from app.services.visual_languages import build_language_prompt_pack

        system, _ = st.story_prompt("How a 100 dollar bill splits into rent, food, transport, and savings", 30, "en", 7, 64, 72, "ai_auto")
        self.assertIn('Use `"characters": []` when there are none', system)
        self.assertNotIn("Characters carry the film", system)
        self.assertNotIn("Follow one person through a concrete struggle", system)

        planner = DeepSeekStoryPlanner.__new__(DeepSeekStoryPlanner)
        planner._json_completion = AsyncMock(return_value={
            "title": "Budget",
            "content_mode": "data",
            "beats": [{"text": "A hundred dollars splits four ways.", "trigger_word": "splits", "visual_proof": "A table of four shares"}] * 4,
        })
        await planner._plan_creative_direction(
            brief="How a 100 dollar bill splits into rent, food, transport, and savings",
            duration=15, language="en", aspect_ratio="9:16", target_shots=4,
            min_words=32, max_words=36, requested_voice_id="ai_auto", explicit_style=None,
            optional_hint=apply_format_prompt_override(VIDEO_FORMAT_PROFILES["data_money_infographics"], None).get("story_prompt_addon", ""),
        )
        creative_prompt = planner._json_completion.await_args.kwargs["system_prompt"]
        self.assertIn("CHARACTERS ARE OPTIONAL", creative_prompt)
        self.assertIn("tables, lists, and shape films", creative_prompt)
        self.assertNotIn("Use characters only for `story` and `human_behavior`", creative_prompt)
        self.assertNotIn("normally need at least one", creative_prompt)

        planner._json_completion = AsyncMock(return_value={
            "visual_bible": {
                "environments": [{"id": "ledger", "name": "Ledger", "design": "Paper grid for a monthly budget"}],
                "props": [{"id": "bill", "name": "Hundred", "design": "A 100 dollar bill", "state_start": "whole", "state_end": "split"}],
                "characters": [],
                "mechanisms": [],
            },
            "scenes": [
                {
                    "index": i, "purpose": f"Share {i}", "environment": "ledger", "props": ["bill"], "characters": [],
                    "layout_type": "scale_comparison", "visual_description": "A four-row table of rent, food, transport, and savings",
                    "scene_objects": ["budget table with four labeled rows"], "visual_change": "The matching row fills",
                }
                for i in range(3)
            ],
        })
        bible, scenes = await planner._plan_animation_blueprint(
            brief="How a 100 dollar bill splits into rent, food, transport, and savings",
            creative={
                "title": "Budget", "content_mode": "data", "style_id": "risograph",
                "visual_language": "editorial", "style_notes": "", "core_premise": "A bill splits",
                "visual_metaphor": "four shares", "motion_personality": {}, "visual_direction": {},
                "beats": [
                    {"index": i, "text": "A hundred dollars splits four ways.", "trigger_word": "splits", "visual_proof": "A table"}
                    for i in range(3)
                ],
            },
            aspect_ratio="9:16", duration=15, total_frames=450,
        )
        blueprint = planner._json_completion.await_args.kwargs["system_prompt"]
        self.assertEqual(bible["characters"], [])
        self.assertTrue(all(scene["characters"] == [] for scene in scenes))
        self.assertEqual(scenes[0]["scene_objects"], ["budget table with four labeled rows"])
        self.assertIn('Use `"characters": []`', blueprint)
        self.assertIn("Zero is correct for explainers, maps, data, diagrams, tables, lists, and shape films", blueprint)
        self.assertNotIn("normally need at least one", blueprint)
        self.assertIn("otherwise keep `characters`: []", blueprint)

        pack = build_language_prompt_pack("whiteboard")
        self.assertNotIn("a person in a recognizable situation", pack)
        cartoon = build_language_prompt_pack("cartoon_world")
        self.assertIn("Draw a character only when that shot lists one", cartoon)
        comic = build_language_prompt_pack("comic_pop")
        self.assertIn("only when the shot lists a character", comic)

    def test_compiler_carries_tables_without_a_character(self):
        import asyncio
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        from app.core.config import Settings
        from app.services.deepseek_animation import DeepSeekAnimationCompiler

        compiler = DeepSeekAnimationCompiler(Settings(OPENAI_API_KEY="sk-test"))
        prompts: list[tuple[str, str]] = []

        async def fake_create(**kwargs):
            system = kwargs["messages"][0]["content"]
            user = kwargs["messages"][1]["content"]
            prompts.append((system, user))
            if len(prompts) == 1:
                content = "const PALETTE = { bg: '#f7f2e7' };"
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
            scenes=[{
                "index": 0, "start_frame": 0, "end_frame": 150, "purpose": "Split",
                "narration_beat": "Rent takes half.", "trigger_word": "half", "trigger_t": 1.2,
                "environment": "ledger", "props": [], "characters": [],
                "layout_type": "scale_comparison",
                "visual_proof": "A budget table",
                "scene_objects": ["budget table with rent, food, transport, and savings"],
                "visual_description": "Four labeled rows fill the frame",
                "start_state": "Empty table", "end_state": "Rent row filled",
            }],
            visual_bible={
                "style_id": "risograph", "content_mode": "data", "visual_language": "editorial",
                "characters": [], "props": [],
                "environments": [{"id": "ledger", "name": "Ledger", "design": "Paper grid"}],
            },
            art_direction_instructions="", duration=5, logical=[900, 1600], aspect="9:16",
            style_id="risograph", visual_direction={"palette": {"bg": "#f7f2e7"}},
        ))
        shot_system, shot_user = next((system, user) for system, user in prompts if user.startswith("Write `drawShot_"))
        self.assertIn("UNIVERSAL VISUAL COMPOSITION", shot_system)
        self.assertIn("StudioKit.studioCard", shot_system)
        self.assertIn("Do not add a person, presenter, or mascot", shot_system)
        self.assertIn("Do not add people, presenters, or mascots that the shot plan does not list", shot_system)
        self.assertIn("SCENE_OBJECTS", shot_user)
        self.assertIn("budget table with rent, food, transport, and savings", shot_user)
        self.assertNotIn("CHARACTERS TO REUSE", shot_user)
        self.assertNotIn("drawChar_", shared)
        self.assertEqual(len(compiled), 1)
