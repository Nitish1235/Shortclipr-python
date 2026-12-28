"""Tests for the unified 2-stage planner, word-synced trigger_t, Asset-First compiler, and MotionFX runtime."""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.routers.internal import align_plan_scenes_to_timestamps
from app.services.deepseek_animation import DeepSeekAnimationCompiler
from app.services.deepseek_planner import DeepSeekStoryPlanner


def _fake_chat_response(content: str) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")],
        usage=SimpleNamespace(prompt_tokens=100, completion_tokens=200, completion_tokens_details=None),
        id="resp_test",
    )


class UnifiedPipelineTests(unittest.IsolatedAsyncioTestCase):
    async def test_two_stage_planner_enforces_accent_budget_and_anchor_inheritance(self):
        stage1_json = json.dumps({
            "title": "How Black Holes Bend Time",
            "core_premise": "Gravity stretches time like a weighted rubber sheet.",
            "visual_metaphor": "A luminous golden pocket-watch orbiting a dark gravitational lens.",
            "style_id": "cinematic-editorial",
            "style_notes": "Deep obsidian space, warm gold rim light, crisp vector silhouettes.",
            "motion_personality": {
                "tempo": "measured",
                "easing_character": "weighted_cinema",
                "camera_feel": "slow atmospheric drift",
                "accent_budget": "beats 0 and 2 only",
            },
            "visual_direction": {
                "visual_genre": "cosmic_explainer",
                "lighting_mood": "warm gold rim over obsidian space",
                "camera_style": "gliding lens",
                "motion_feel": "weighted cinema",
                "palette": {
                    "bg": "#080c18", "bg2": "#131c33", "ink": "#f8fafc",
                    "primary": "#38bdf8", "accent": "#fbbf24", "secondary": "#818cf8",
                },
            },
            "narration_mode": "single_narrator",
            "voice_cast": [{"speaker": "narrator", "voice_id": "flux-jack-en", "role": "narrator"}],
            "beats": [
                {"index": 0, "speaker": "narrator", "voice_id": "flux-jack-en", "energy": "curious", "trigger_word": "slows", "text": "Near a black hole, time itself physically slows down."},
                {"index": 1, "speaker": "narrator", "voice_id": "flux-jack-en", "energy": "calm", "trigger_word": "bends", "text": "Its immense gravity bends the fabric of spacetime inward."},
                {"index": 2, "speaker": "narrator", "voice_id": "flux-jack-en", "energy": "dramatic", "trigger_word": "freezes", "text": "Cross the horizon, and to an outsider your clock freezes."},
            ],
        })
        stage2_json = json.dumps({
            "visual_bible": {
                "environments": [
                    {"id": "deep_cosmos", "name": "Deep Cosmos", "design": "Starfield with warped light grid"},
                ],
                "props": [
                    {"id": "pocket_watch", "name": "Golden Pocket Watch", "design": "Brass watch with glowing hands", "animation_params": ["handSpeed", "glow"]},
                    {"id": "event_horizon", "name": "Event Horizon", "design": "Dark sphere with golden accretion halo", "animation_params": ["pulse", "warp"]},
                ],
                "characters": [],
                "mechanisms": [],
            },
            "scenes": [
                {
                    "index": 0, "purpose": "Watch Appears", "shot_scale": "medium",
                    "environment": "deep_cosmos", "props": ["pocket_watch"], "characters": [],
                    "opening_mystery": "A faint golden shimmer in dark space",
                    "visual_description": "Golden pocket watch pops in center stage.",
                    "visual_change": "Watch pops in and ticks slower on trigger word.",
                    "motion_fx": ["popIn"], "is_peak_accent": True,
                    "entry_anchors": {"pocket_watch": {"x": 0.5, "y": 0.42, "scale": 1.2}},
                    "exit_anchors": {"pocket_watch": {"x": 0.5, "y": 0.42, "scale": 1.2}},
                    "transition_out": "match_glide",
                },
                {
                    "index": 1, "purpose": "Watch Glides Aside", "shot_scale": "wide",
                    "environment": "deep_cosmos", "props": ["pocket_watch", "event_horizon"], "characters": [],
                    "opening_mystery": "Watch starts at center before gliding left",
                    "visual_description": "Watch glides left as the black hole curves space on the right.",
                    "visual_change": "Magic move glide to left while gravity well opens.",
                    "motion_fx": ["glide", "focusDim"], "is_peak_accent": True,
                    # Intentionally omit entry_anchors to test automatic inheritance from shot 0 exit_anchors!
                    "exit_anchors": {"pocket_watch": {"x": 0.28, "y": 0.34, "scale": 0.7}},
                    "transition_out": "zoom_through",
                },
                {
                    "index": 2, "purpose": "Horizon Freeze", "shot_scale": "close_up",
                    "environment": "deep_cosmos", "props": ["pocket_watch", "event_horizon"], "characters": [],
                    "opening_mystery": "Close view of the watch face near the glowing rim",
                    "visual_description": "Watch hands freeze on the horizon rim.",
                    "visual_change": "Hands halt abruptly on trigger word.",
                    "motion_fx": ["slamIn"], "is_peak_accent": True,
                    "transition_out": "crossfade",
                },
            ],
        })

        planner = DeepSeekStoryPlanner.__new__(DeepSeekStoryPlanner)
        planner.model = "gpt-6-luna"
        planner.reasoning_effort = "medium"
        planner.enable_thinking = True
        planner.max_output_tokens = 32768
        planner.client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=AsyncMock(side_effect=[
                        _fake_chat_response(json.dumps({"content_mode": "explainer", "narrator_voice": "flux-jack-en", "beats": [
                            {"text": "Near a black hole, time itself physically slows down for you.", "trigger_word": "slows"},
                            {"text": "Its immense gravity bends the fabric of spacetime inward, like a funnel.", "trigger_word": "bends"},
                            {"text": "Cross the horizon, and to an outsider your clock freezes forever.", "trigger_word": "freezes"},
                        ]})),
                        _fake_chat_response(stage1_json), _fake_chat_response(stage2_json)])
                )
            )
        )

        tts_payloads = []
        plan = await planner.plan(
            {
                "brief": "Explain how black holes bend time",
                "duration_seconds": 15,
                "language": "en",
                "aspect_ratio": "9:16",
                "clip_type": "AI Auto",
                "visual_style": "AI Auto",
                "voice_id": "ai_auto",
            },
            on_narration_ready=lambda story: tts_payloads.append(story),
        )

        # Storyline, creative direction and blueprint; TTS starts after creative direction.
        self.assertEqual(planner.client.chat.completions.create.await_count, 3)
        self.assertEqual(len(tts_payloads), 1)
        self.assertEqual(plan["planner_version"], "unified-visual-language-director-v3")
        self.assertIn("pocket-watch", plan["visual_metaphor"])

        # Accent budget capped at max 2 peak accents (shot 2 demoted)
        peaks = [s["is_peak_accent"] for s in plan["scenes"]]
        self.assertEqual(peaks, [True, True, False])

        # Magic Move inheritance: shot 1 inherited shot 0's exit_anchors for pocket_watch
        self.assertEqual(
            plan["scenes"][1]["entry_anchors"]["pocket_watch"],
            {"x": 0.5, "y": 0.42, "scale": 1.2, "rot": 0.0},
        )

    def test_align_plan_scenes_resolves_word_synced_trigger_t(self):
        plan = {
            "scenes": [
                {"index": 0, "narration_beat": "Time slows down fast.", "trigger_word": "slows"},
                {"index": 1, "narration_beat": "Gravity bends space inward.", "trigger_word": "bends"},
                {"index": 2, "narration_beat": "Your clock freezes forever.", "trigger_word": "freezes"},
            ]
        }
        words = [
            {"word": "Time", "start": 0.0, "end": 0.4, "beat_index": 0},
            {"word": "slows", "start": 1.2, "end": 1.7, "beat_index": 0},
            {"word": "down", "start": 1.8, "end": 2.2, "beat_index": 0},
            {"word": "fast.", "start": 2.3, "end": 2.8, "beat_index": 0},
            {"word": "Gravity", "start": 3.0, "end": 3.6, "beat_index": 1},
            {"word": "bends", "start": 4.1, "end": 4.6, "beat_index": 1},
            {"word": "space", "start": 4.7, "end": 5.2, "beat_index": 1},
            {"word": "inward.", "start": 5.3, "end": 6.0, "beat_index": 1},
            {"word": "Your", "start": 6.2, "end": 6.6, "beat_index": 2},
            {"word": "clock", "start": 6.7, "end": 7.2, "beat_index": 2},
            {"word": "freezes", "start": 7.5, "end": 8.2, "beat_index": 2},
            {"word": "forever.", "start": 8.3, "end": 9.0, "beat_index": 2},
        ]
        ok = align_plan_scenes_to_timestamps(plan, json.dumps(words), duration_seconds=10)
        self.assertTrue(ok)
        # Shot 0 starts at 0.0s, "slows" is at 1.2s -> trigger_t == 1.2
        self.assertAlmostEqual(plan["scenes"][0]["trigger_t"], 1.2, places=2)
        # Shot 1 starts around 2.9s, "bends" is at 4.1s -> local trigger_t ~ 1.2s
        s1_start = plan["scenes"][1]["start_frame"] / 30.0
        self.assertAlmostEqual(plan["scenes"][1]["trigger_t"], 4.1 - s1_start, places=2)

    async def test_asset_first_compiler_assembles_valid_motionfx_film(self):
        compiler = DeepSeekAnimationCompiler.__new__(DeepSeekAnimationCompiler)
        compiler.model = "gpt-6-luna"
        compiler.max_output_tokens = 32768
        compiler.max_parallel_shots = 4
        compiler.enable_thinking = False
        compiler.shared_reasoning_effort = "none"
        compiler.node = shutil.which("node") or ""
        compiler.validator_script = None  # Run explicit Node VM check below

        responses = [
            # 1. Shared foundation
            "const PALETTE = { bg: '#080c18', bg2: '#131c33', ink: '#f8fafc', primary: '#38bdf8', accent: '#fbbf24' };\nconst STAGE = { W: 900, H: 1600, safeCaptionY: 1152 };",
            # 2. Reusable env
            "// Deep cosmos backdrop\nfunction drawEnv_deep_cosmos(g, t, env, opts = {}) { g.save(); g.fillStyle = PALETTE.bg; g.fillRect(0, 0, env.W, env.H); g.restore(); }",
            # 3. Reusable prop
            "// Golden pocket watch\nfunction drawProp_pocket_watch(g, x, y, state = {}) { g.save(); g.translate(x, y); g.scale(state.scale || 1, state.scale || 1); g.fillStyle = PALETTE.accent; g.beginPath(); g.arc(0, 0, 70, 0, Math.PI * 2); g.fill(); g.restore(); }",
            # 4. Shot 0
            "drawEnv_deep_cosmos(g, t, env, { panX: t * 10 }); MotionFX.popIn(g, t, 0.2, (ctx) => drawProp_pocket_watch(ctx, 0, 0, { t }), { x: 450, y: 672, ringColor: PALETTE.accent }); MotionFX.cinemaFrame(g, env, t, { lightColor: PALETTE.accent });",
            # 5. Shot 1
            "drawEnv_deep_cosmos(g, t, env, { panX: t * 14 }); MotionFX.glideTransform(g, t, [[0, 450, 672, 1.2, 0], [1.2, 252, 544, 0.7, 0]], (ctx, pose) => drawProp_pocket_watch(ctx, 0, 0, { t }), { trail: true }); MotionFX.focusDim(g, env, 252, 544, 180, 0.45); MotionFX.cinemaFrame(g, env, t, {});",
            # 6. Shot 2
            "drawEnv_deep_cosmos(g, t, env, {}); MotionFX.slamIn(g, t, 0.3, (ctx) => drawProp_pocket_watch(ctx, 0, 0, { t }), { x: 450, y: 640 }); MotionFX.cinemaFrame(g, env, t, {});",
        ]
        compiler.client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=AsyncMock(side_effect=[_fake_chat_response(r) for r in responses])
                )
            )
        )

        plan = {
            "visual_bible": {
                "style_id": "cinematic-editorial",
                "style_notes": "Deep cosmos with golden watch",
                "visual_metaphor": "Golden watch orbiting black hole",
                "motion_personality": {"tempo": "measured"},
                "visual_direction": {
                    "palette": {"bg": "#080c18", "bg2": "#131c33", "ink": "#f8fafc", "primary": "#38bdf8", "accent": "#fbbf24", "secondary": "#818cf8"},
                },
                "environments": [{"id": "deep_cosmos", "name": "Deep Cosmos", "design": "Starfield"}],
                "props": [{"id": "pocket_watch", "name": "Pocket Watch", "design": "Golden watch"}],
                "characters": [],
                "mechanisms": [],
            },
            "scenes": [
                {"index": 0, "start_frame": 0, "end_frame": 150, "purpose": "Intro", "environment": "deep_cosmos", "props": ["pocket_watch"], "characters": [], "transition_out": "match_glide", "trigger_t": 1.1, "is_peak_accent": True},
                {"index": 1, "start_frame": 150, "end_frame": 300, "purpose": "Glide", "environment": "deep_cosmos", "props": ["pocket_watch"], "characters": [], "transition_out": "zoom_through", "trigger_t": 1.2, "entry_anchors": {"pocket_watch": {"x": 0.5, "y": 0.42, "scale": 1.2}}, "exit_anchors": {"pocket_watch": {"x": 0.28, "y": 0.34, "scale": 0.7}}},
                {"index": 2, "start_frame": 300, "end_frame": 450, "purpose": "Payoff", "environment": "deep_cosmos", "props": ["pocket_watch"], "characters": [], "transition_out": "crossfade", "trigger_t": 1.3},
            ],
        }
        result = await compiler.compile(
            {"duration_seconds": 15, "aspect_ratio": "9:16", "clip_type": "AI Auto", "visual_style": "AI Auto", "brief": "Black holes"},
            plan,
        )
        scene_js = result["scene_js"]
        self.assertEqual(result["compiler_version"], "unified-motionfx-studio-v6")
        self.assertIn("styles/motion-fx.js", scene_js)
        self.assertIn("function drawEnv_deep_cosmos", scene_js)
        self.assertIn("function drawProp_pocket_watch", scene_js)
        self.assertIn("ShortcliprStyles.transition(g,env,next,p,'fade')", scene_js)
        self.assertIn("ShortcliprStyles.transition(g,env,next,p,'zoom')", scene_js)

        # Syntax check assembled scene_js with node --check
        if compiler.node:
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tmp:
                tmp.write(scene_js)
                tmp_path = Path(tmp.name)
            try:
                proc = subprocess.run([compiler.node, "--check", str(tmp_path)], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            finally:
                tmp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
