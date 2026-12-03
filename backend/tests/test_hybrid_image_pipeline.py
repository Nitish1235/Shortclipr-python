"""Tests for the Smart Hybrid Runware Image + DeepSeek Vision + Canvas 2D pipeline."""
from __future__ import annotations

import asyncio
import json
import shutil
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.core.config import Settings
from app.services.animation_contracts import validate_scene_plan
from app.services.deepseek_animation import DeepSeekAnimationCompiler
from app.services.deepseek_planner import _parse_json_object
from app.services.image_analyzer import (
    ShotImageAnalyzer,
    default_visual_analysis,
    validate_visual_analysis,
)
from app.services.runware_images import GeneratedShotImage, RunwareImageGenerator


class RunwareImageGeneratorTests(unittest.IsolatedAsyncioTestCase):
    def test_dimensions_and_prompt_builder(self):
        self.assertEqual(RunwareImageGenerator.dimensions_for_aspect("9:16"), (768, 1344))
        self.assertEqual(RunwareImageGenerator.dimensions_for_aspect("1:1"), (1024, 1024))
        self.assertEqual(RunwareImageGenerator.dimensions_for_aspect("16:9"), (1344, 768))

        plan = {
            "title": "Coffee Journey",
            "core_premise": "How caffeine wakes up the brain",
            "image_style_prefix": "Warm editorial gouache illustration, crisp silhouettes",
        }
        scene = {
            "index": 0,
            "visual_mode": "image",
            "image_prompt": "A sleepy scientist holding a steaming ceramic mug in a sunlit lab",
        }
        prompt = RunwareImageGenerator.build_shot_prompt(scene, plan, "9:16")
        self.assertIn("Warm editorial gouache illustration", prompt)
        self.assertIn("sleepy scientist", prompt)
        self.assertIn("clean unbranded surfaces", prompt.lower())
        self.assertNotIn("no text", prompt.lower())

    async def test_generate_shot_images_filters_only_image_shots_and_falls_back_on_error(self):
        settings = Settings(RUNWARE_API_KEY="rw-test-key", RUNWARE_ENABLE_IMAGE_GEN=True)
        gen = RunwareImageGenerator(settings)

        fake_jpg = b"\xff\xd8\xff\xe0" + (b"\x00" * 1024)

        async def fake_generate_image(*, shot_index, prompt, aspect_ratio, seed=None, client=None):
            if shot_index == 2:
                raise RuntimeError("transient runware error")
            return GeneratedShotImage(
                shot_index=shot_index,
                image_bytes=fake_jpg,
                mime_type="image/jpeg",
                extension=".jpg",
                width=768,
                height=1344,
                prompt=prompt,
                model=gen.model,
                seed=seed,
            )

        gen.generate_image = fake_generate_image  # type: ignore[method-assign]
        plan = {
            "title": "Hybrid Film",
            "core_premise": "Test hybrid routing",
            "scenes": [
                {"index": 0, "visual_mode": "image", "image_prompt": "Hero opening"},
                {"index": 1, "visual_mode": "coded", "image_prompt": ""},
                {"index": 2, "visual_mode": "image", "image_prompt": "Fails gracefully"},
                {"index": 3, "visual_mode": "image", "image_prompt": "Payoff scene"},
            ],
        }
        results = await gen.generate_shot_images(plan, "9:16")
        self.assertEqual(sorted(results.keys()), [0, 3])
        self.assertEqual(results[0].mime_type, "image/jpeg")
        self.assertNotIn(1, results)
        self.assertNotIn(2, results)


class ShotImageAnalyzerTests(unittest.IsolatedAsyncioTestCase):
    def test_validate_visual_analysis_clamps_and_sanitizes(self):
        cleaned = validate_visual_analysis(
            {
                "visual_summary": "A glowing lighthouse on a stormy cliff.",
                "focal_point": {"x": 1.8, "y": -0.2},
                "secondary_focus": {"x": 0.3, "y": 0.6},
                "horizon_y": 0.55,
                "light_source": {"x": 0.5, "y": 0.2, "color": "#ffd166", "intensity": "strong"},
                "dominant_palette": ["#0d1b2a", "invalid", "#ffd166"],
                "safe_overlay_zone": "upper_left",
                "recommended_camera": "push_in",
                "recommended_fx": ["sunbeams", "rain", "unknown_fx"],
            },
            {"purpose": "hook"},
        )
        self.assertEqual(cleaned["status"], "analyzed")
        self.assertEqual(cleaned["focal_point"], {"x": 0.95, "y": 0.05})
        self.assertEqual(cleaned["light_source"]["color"], "#ffd166")
        self.assertEqual(cleaned["dominant_palette"], ["#0d1b2a", "#ffd166"])
        self.assertEqual(cleaned["recommended_fx"], ["sunbeams", "rain"])

    async def test_analyzer_parses_mocked_vision_response(self):
        settings = Settings(OPENAI_API_KEY="sk-test-key", DEEPSEEK_ENABLE_IMAGE_ANALYSIS=True)
        analyzer = ShotImageAnalyzer(settings)
        self.assertEqual(analyzer.model, "gpt-6-luna")
        payload = {
            "visual_summary": "Astronaut floating above Earth.",
            "focal_point": {"x": 0.48, "y": 0.38},
            "secondary_focus": {"x": 0.52, "y": 0.70},
            "horizon_y": 0.68,
            "light_source": {"x": 0.15, "y": 0.20, "color": "#fff2cc", "intensity": "medium"},
            "dominant_palette": ["#071226", "#38bdf8", "#fff2cc"],
            "safe_overlay_zone": "top",
            "recommended_camera": "drift_focus",
            "recommended_fx": ["sparkles", "lens_glow"],
            "subject_boxes": [
                {
                    "id": "astronaut",
                    "label": "Hero astronaut",
                    "category": "character",
                    "bbox": {"x": 0.25, "y": 0.18, "w": 0.46, "h": 0.56},
                    "depth_layer": "foreground",
                    "z_order": 0.9,
                    "movable": True,
                    "motion_hint": "gentle zero-g float",
                },
            ],
            "background_regions": [
                {"name": "deep_space", "region_type": "sky", "y_min": 0.0, "y_max": 0.68, "depth_layer": "background", "parallax_factor": 0.2},
                {"name": "earth_limb", "region_type": "horizon", "y_min": 0.68, "y_max": 1.0, "depth_layer": "midground", "parallax_factor": 0.55},
            ],
            "characters": [
                {
                    "id": "astronaut",
                    "name": "Astronaut",
                    "position": {"x": 0.48, "y": 0.46},
                    "bbox": {"x": 0.25, "y": 0.18, "w": 0.46, "h": 0.56},
                    "scale": 0.56,
                    "facing": "three_quarter_right",
                    "pose": "floating",
                    "anchor": {"x": 0.48, "y": 0.46},
                },
            ],
            "objects": [
                {
                    "id": "satellite",
                    "label": "Orbital satellite",
                    "kind": "machinery",
                    "position": {"x": 0.78, "y": 0.30},
                    "bbox": {"x": 0.70, "y": 0.24, "w": 0.16, "h": 0.12},
                    "depth_layer": "midground",
                    "motion_type": "orbit",
                    "motion_vector": {"dx": -0.05, "dy": 0.02},
                    "pivot": {"x": 0.78, "y": 0.30},
                },
            ],
            "depth_estimates": {
                "layers": [
                    {"name": "stars", "depth_z": 0.1, "parallax_speed": 0.25, "blur_px": 0.0},
                    {"name": "earth", "depth_z": 0.5, "parallax_speed": 0.65, "blur_px": 1.0},
                    {"name": "astronaut", "depth_z": 0.92, "parallax_speed": 1.35, "blur_px": 0.0},
                ],
                "focal_depth": 0.9,
                "camera_dof": "shallow",
            },
            "occlusion_relationships": [
                {"front_id": "astronaut", "back_id": "earth_limb", "relation": "in_front_of"},
            ],
            "animation_anchors": [
                {"id": "a_float", "target_id": "astronaut", "anchor_type": "breathing_center", "x": 0.48, "y": 0.46, "motion_axis": "vertical"},
            ],
        }
        analyzer.client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=AsyncMock(return_value=SimpleNamespace(
                        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
                    ))
                )
            )
        )
        img = GeneratedShotImage(
            shot_index=0,
            image_bytes=b"\xff\xd8\xff\xe0" + b"\x00" * 600,
            mime_type="image/jpeg",
            extension=".jpg",
            width=768,
            height=1344,
            prompt="Astronaut above Earth",
            model="runware:400@6",
        )
        result = await analyzer.analyze_image(img, {"index": 0, "purpose": "hook"})
        self.assertEqual(result["status"], "analyzed")
        self.assertEqual(result["focal_point"], {"x": 0.48, "y": 0.38})
        self.assertEqual(result["recommended_camera"], "drift_focus")
        self.assertEqual(len(result["subject_boxes"]), 1)
        self.assertEqual(len(result["background_regions"]), 2)
        self.assertEqual(result["characters"][0]["scale"], 0.56)
        self.assertEqual(result["objects"][0]["motion_type"], "orbit")
        self.assertEqual(result["depth_estimates"]["camera_dof"], "shallow")
        self.assertEqual(result["occlusion_relationships"][0]["front_id"], "astronaut")
        self.assertEqual(result["animation_anchors"][0]["anchor_type"], "breathing_center")

    async def test_analyzer_returns_fallback_when_disabled(self):
        settings = Settings(OPENAI_API_KEY="", DEEPSEEK_ENABLE_IMAGE_ANALYSIS=False)
        analyzer = ShotImageAnalyzer(settings)
        img = GeneratedShotImage(
            shot_index=0, image_bytes=b"123", mime_type="image/jpeg",
            extension=".jpg", width=768, height=1344, prompt="x", model="m",
        )
        result = await analyzer.analyze_image(img, {"purpose": "hook"})
        self.assertEqual(result["status"], "fallback")
        self.assertEqual(result["focal_point"], default_visual_analysis()["focal_point"])


class HybridCompilerAndEngineTests(unittest.IsolatedAsyncioTestCase):
    def test_validate_scene_plan_preserves_hybrid_fields(self):
        scenes = [
            {"index": 0, "start_frame": 0, "end_frame": 150, "visual_mode": "image", "image_prompt": "A golden forest"},
            {"index": 1, "start_frame": 150, "end_frame": 300, "visual_mode": "coded", "image_prompt": ""},
            {"index": 2, "start_frame": 300, "end_frame": 450, "visual_mode": "invalid_mode"},
        ]
        validated = validate_scene_plan(scenes, 450)
        self.assertEqual(validated[0]["visual_mode"], "image")
        self.assertEqual(validated[0]["image_prompt"], "A golden forest")
        self.assertEqual(validated[1]["visual_mode"], "coded")
        self.assertEqual(validated[2]["visual_mode"], "coded")

    async def test_assembled_hybrid_film_passes_node_ast_linker_and_vm_preflight(self):
        settings = Settings(OPENAI_API_KEY="sk-test-key")
        compiler = DeepSeekAnimationCompiler(settings)
        self.assertEqual(compiler.model, "gpt-6-luna")
        shared_js = "const PALETTE = { bg: '#0d1526', primary: '#38bdf8', accent: '#facc15' };"
        shots = [
            {
                "index": 0,
                "start_frame": 0,
                "end_frame": 150,
                "name": "Image Hook",
                "draw_body": (
                    "ShortcliprStyles.drawShotImage(g, 0, env, { zoom: 1.08, focalX: 0.48, focalY: 0.38 });\n"
                    "ShortcliprStyles.drawImageAtmosphere(g, env, t, { light_source: { x: 0.2, y: 0.15, color: '#ffe8a3', intensity: 'medium' }, horizon_y: 0.62, recommended_fx: ['sunbeams', 'dust_motes', 'vignette'] });"
                ),
                "transition_out": "fade",
            },
            {
                "index": 1,
                "start_frame": 150,
                "end_frame": 300,
                "name": "Coded Chart",
                "draw_body": (
                    "g.fillStyle = PALETTE.bg; g.fillRect(0, 0, env.W, env.H);\n"
                    "g.fillStyle = PALETTE.primary; g.fillRect(180, 600, 540 * Ease.out(Ease.clamp(t / 2, 0, 1)), 48);"
                ),
                "transition_out": "cut",
            },
            {
                "index": 2,
                "start_frame": 300,
                "end_frame": 450,
                "name": "Image Payoff",
                "draw_body": (
                    "drawShotImage(g, 2, env, { t, duration: 5, fx: 0.5, fy: 0.42, fx2: 0.55, fy2: 0.36, zoomFrom: 1.12, zoomTo: 1.03 });\n"
                    "drawImageAtmosphere(g, env, t, { lightX: 0.7, lightY: 0.2, fx: ['rain', 'sparkles'] });"
                ),
                "transition_out": "cut",
            },
        ]
        source = compiler._assemble_film(
            shared_js, shots, duration=15, logical=[900, 1600], style_id="cinematic-editorial",
        )
        compiler.validate_source(source, 15, [900, 1600])
        self.assertIn("drawShotImage", source)
        self.assertIn("drawImageAtmosphere", source)

        if compiler.node and shutil.which(compiler.node):
            # 1) Syntax check via `node --check`
            proc = await asyncio.create_subprocess_exec(
                compiler.node, "-e",
                "const vm = require('vm'), fs = require('fs');\n"
                "const src = fs.readFileSync(0, 'utf8');\n"
                "const noop = () => {};\n"
                "const mockGrad = { addColorStop: noop };\n"
                "const mockCtx = {\n"
                "  save: noop, restore: noop, translate: noop, rotate: noop, scale: noop,\n"
                "  beginPath: noop, closePath: noop, moveTo: noop, lineTo: noop,\n"
                "  bezierCurveTo: noop, quadraticCurveTo: noop, arc: noop, rect: noop, roundRect: noop,\n"
                "  fill: noop, stroke: noop, clip: noop, fillRect: noop, strokeRect: noop,\n"
                "  drawImage: noop, fillText: noop, strokeText: noop, setTransform: noop, setLineDash: noop,\n"
                "  measureText: (s) => ({ width: String(s||'').length * 10 }),\n"
                "  createLinearGradient: () => mockGrad, createRadialGradient: () => mockGrad,\n"
                "};\n"
                "const canvas = { width: 900, height: 1600, getContext: () => mockCtx };\n"
                "const sandbox = { document: { createElement: () => canvas }, console };\n"
                "sandbox.window = sandbox; sandbox.self = sandbox;\n"
                "const ctx = vm.createContext(sandbox);\n"
                "vm.runInContext(fs.readFileSync('drawn_by_code/engine/core.js', 'utf8'), ctx);\n"
                "vm.runInContext(fs.readFileSync('drawn_by_code/styles/shortclipr.js', 'utf8'), ctx);\n"
                "vm.runInContext(src, ctx);\n"
                "const def = vm.runInContext('Motion.def', ctx);\n"
                "const img = { naturalWidth: 768, naturalHeight: 1344, width: 768, height: 1344 };\n"
                "const env = { W: 900, H: 1600, k: 1, fps: 30, duration: 15, total: 450, px: [900, 1600], state: { shotImages: { 0: img, '0': img, 2: img, '2': img } } };\n"
                "for (const t of [0.1, 2.5, 4.9, 6.0, 9.5, 11.0, 14.5]) { def.draw(mockCtx, t, env); }\n",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await proc.communicate(source.encode("utf-8"))
            self.assertEqual(proc.returncode, 0, f"Hybrid scene failed Node VM execution: {stderr.decode(errors='replace')}")

    async def test_multimodal_vision_code_completion_sends_image_url_and_handles_thinking_fallback(self):
        settings = Settings(OPENAI_API_KEY="sk-test-key")
        compiler = DeepSeekAnimationCompiler(settings)
        self.assertEqual(compiler.model, "gpt-6-luna")
        calls = []

        async def fake_create(**kwargs):
            calls.append(kwargs)
            if len(calls) == 1 and "reasoning_effort" in kwargs:
                raise RuntimeError("Error code: 400 - unsupported parameter reasoning_effort")
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="g.fillStyle = PALETTE.bg; g.fillRect(0, 0, env.W, env.H);"), finish_reason="stop")],
                usage=None,
            )

        compiler.client = SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(side_effect=fake_create)))
        )
        code = await compiler._code_completion(
            "System",
            "Convert attached image into animated Canvas 2D",
            4096,
            label="Shot 1 (image-to-code)",
            enable_thinking=False,
            images=[(b"\xff\xd8\xff\xe0" + b"\x00" * 100, "image/jpeg")],
        )
        self.assertIn("g.fillRect", code)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0]["model"], "gpt-6-luna")
        self.assertEqual(calls[0]["max_completion_tokens"], 4096)
        user_msg = calls[0]["messages"][1]["content"]
        self.assertIsInstance(user_msg, list)
        self.assertEqual(user_msg[1]["type"], "image_url")
        self.assertTrue(user_msg[1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        self.assertNotIn("reasoning_effort", calls[1])

    def test_planner_json_recovery_handles_missing_eof_brace_and_trailing_comma(self):
        # Exact failure mode from production logs: valid JSON missing final '}' at EOF.
        truncated = '{"style_id":"cinematic-editorial","style_notes":"bold 2D","visual_direction":{"palette":{"bg":"#0d1526",}}'
        parsed = _parse_json_object(truncated)
        self.assertEqual(parsed["style_id"], "cinematic-editorial")
        self.assertEqual(parsed["visual_direction"]["palette"]["bg"], "#0d1526")

    async def test_code_completion_strips_stray_markdown_fences_and_syntax_finder_pinpoints_unclosed_backtick(self):
        settings = Settings(OPENAI_API_KEY="sk-test-key")
        compiler = DeepSeekAnimationCompiler(settings)
        compiler.client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=AsyncMock(return_value=SimpleNamespace(
                        choices=[SimpleNamespace(
                            message=SimpleNamespace(content="```javascript\nconst c = `rgb(1,2,3)`;\n```\n```"),
                            finish_reason="stop",
                        )],
                        usage=None,
                    ))
                )
            )
        )
        cleaned = await compiler._code_completion("sys", "usr", 1000, label="fence-test", enable_thinking=False)
        self.assertEqual(cleaned, "const c = `rgb(1,2,3)`;")

        if compiler.node and shutil.which(compiler.node):
            # Shot 0 has an unclosed backtick; Shot 1 has a valid `rgb(...)` template literal.
            # Isolated syntax check MUST pinpoint Shot 0 (index 0), not Shot 1.
            shots = [
                {"index": 0, "draw_body": "const bad = `unclosed;"},
                {"index": 1, "draw_body": "const ok = `rgb(10,20,30)`;"},
            ]
            self.assertEqual(await compiler._find_syntax_broken_shot(shots), 0)

    async def test_three_pass_screenshot_to_code_then_analyze_then_animate_saves_tokens(self):
        settings = Settings(OPENAI_API_KEY="sk-test-key", DEEPSEEK_ENABLE_IMAGE_ANALYSIS=True)
        compiler = DeepSeekAnimationCompiler(settings)
        analyzer = ShotImageAnalyzer(settings)

        compiler_calls: list[dict] = []
        analyzer_calls: list[dict] = []

        async def fake_compiler_create(**kwargs):
            compiler_calls.append(kwargs)
            idx = len(compiler_calls)
            if idx == 1:
                content = "const PALETTE = { bg: '#0d1526', accent: '#38bdf8' }; const STAGE = { W: 900, H: 1600 };"
            elif idx == 2:
                content = "function drawBg() { g.fillStyle = PALETTE.bg; g.fillRect(0,0,env.W,env.H); } function drawHero() {} drawBg(); drawHero();"
            else:
                content = "function drawBg() { g.fillStyle = PALETTE.bg; g.fillRect(0,0,env.W,env.H); } function drawHero() { g.translate(0, Math.sin(t)*4); } drawBg(); drawHero();"
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")],
                usage=None,
            )

        async def fake_analyzer_create(**kwargs):
            analyzer_calls.append(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({
                    "visual_summary": "Hero standing on stage",
                    "visual_fixes": ["Adjust rim light warmth"],
                    "focal_point": {"x": 0.5, "y": 0.4},
                    "recommended_camera": "push_in",
                    "recommended_fx": ["dust_motes"],
                    "characters": [{"id": "hero", "name": "Hero", "code_ref": "drawHero", "position": {"x": 0.5, "y": 0.5}, "scale": 0.5, "anchor": {"x": 0.5, "y": 0.8}}],
                })))]
            )

        compiler.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(side_effect=fake_compiler_create))))
        analyzer.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(side_effect=fake_analyzer_create))))

        shot_assets = {"0": {"object_name": "shot_0.jpg", "visual_analysis": {}}}
        shared_js, compiled = await compiler._compile_two_stage(
            scenes=[{"index": 0, "start_frame": 0, "end_frame": 120, "purpose": "hook", "narration_beat": "Look up."}],
            visual_bible={"style_id": "cinematic-editorial", "style_notes": "bold", "characters": []},
            art_direction_instructions="Bold editorial.",
            duration=4,
            logical=[900, 1600],
            aspect="9:16",
            style_id="cinematic-editorial",
            visual_direction={"palette": {"bg": "#0d1526"}},
            shot_assets=shot_assets,
            shot_image_bytes={0: (b"\xff\xd8\xff\xe0" + b"\x00" * 120, "image/jpeg")},
            image_analyzer=analyzer,
        )

        self.assertIn("PALETTE", shared_js)
        self.assertEqual(len(compiled), 1)
        self.assertEqual(len(compiler_calls), 3)  # shared kit + Pass 1 replicate + Pass 3 animate
        self.assertEqual(len(analyzer_calls), 1)  # Pass 2 joint Image+Code

        # Pass 1 sends image at detail='high'
        p1_user = compiler_calls[1]["messages"][1]["content"]
        self.assertIsInstance(p1_user, list)
        self.assertEqual(p1_user[1]["image_url"]["detail"], "high")

        # Pass 2 sends image at detail='low' AND includes Pass 1 code
        p2_user = analyzer_calls[0]["messages"][1]["content"]
        self.assertEqual(p2_user[1]["image_url"]["detail"], "low")
        self.assertIn("function drawHero()", p2_user[0]["text"])

        # Pass 3 is TEXT-ONLY (0 image tokens!) and includes both Pass 1 code & Pass 2 blueprint
        p3_user = compiler_calls[2]["messages"][1]["content"]
        self.assertIsInstance(p3_user, str)
        self.assertIn("Adjust rim light warmth", p3_user)
        self.assertIn("function drawHero()", p3_user)
        self.assertEqual(shot_assets["0"]["visual_analysis"]["status"], "analyzed")

    async def test_recurring_character_compiled_once_and_new_characters_signaled_without_rejection(self):
        settings = Settings(OPENAI_API_KEY="sk-test-key", DEEPSEEK_ENABLE_IMAGE_ANALYSIS=False)
        compiler = DeepSeekAnimationCompiler(settings)
        calls: list[dict] = []

        async def fake_create(**kwargs):
            calls.append(kwargs)
            idx = len(calls)
            if idx == 1:
                content = "const PALETTE = { bg: '#0d1526', accent: '#38bdf8' };"
            elif idx == 2:
                content = "// Reusable master character\nfunction drawChar_hero(g, x, y, acting = {}) { g.save(); g.translate(x, y); g.restore(); }"
            else:
                content = "drawChar_hero(g, 450, 900, { expr: 'shock' });"
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")],
                usage=None,
            )

        compiler.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(side_effect=fake_create))))
        fake_img = (b"\xff\xd8\xff\xe0" + b"\x00" * 120, "image/jpeg")
        shared_js, compiled = await compiler._compile_two_stage(
            scenes=[
                {"index": 0, "start_frame": 0, "end_frame": 90, "purpose": "hook", "characters": ["hero"]},
                {"index": 1, "start_frame": 90, "end_frame": 180, "purpose": "turn", "characters": ["hero", "villain"]},
            ],
            visual_bible={
                "style_id": "comic",
                "style_notes": "bold comic",
                "characters": [{"id": "hero", "name": "Hero"}, {"id": "villain", "name": "Villain"}],
            },
            art_direction_instructions="Bold comic.",
            duration=6,
            logical=[900, 1600],
            aspect="9:16",
            style_id="comic",
            visual_direction={"palette": {"bg": "#0d1526"}},
            shot_assets={"0": {"object_name": "s0.jpg"}, "1": {"object_name": "s1.jpg"}},
            shot_image_bytes={0: fake_img, 1: fake_img},
            image_analyzer=None,
        )

        # Master drawChar_hero compiled ONCE into shared_js
        self.assertIn("function drawChar_hero(", shared_js)
        self.assertEqual(len(compiled), 2)
        # Verify Shot 1 prompt signals BOTH reusing drawChar_hero AND drawing new character 'villain'
        shot1_prompts = [
            (c["messages"][1]["content"][0]["text"] if isinstance(c["messages"][1]["content"], list) else c["messages"][1]["content"])
            for c in calls[2:]
        ]
        self.assertTrue(any("REUSE_EXISTING_CHARACTERS: drawChar_hero" in p and "NEW_CHARACTERS_TO_DRAW: villain" in p for p in shot1_prompts))

    def test_pass3_auto_restores_missing_pass1_helper_definitions(self):
        static_body = (
            "function drawBgSky() { g.fillStyle = '#112233'; g.fillRect(0, 0, env.W, env.H); }\n"
            "function drawBruno() { g.fillStyle = '#ffaa00'; g.fillRect(100, 200, 80, 120); }\n"
            "drawBgSky();\ndrawBruno();"
        )
        # Simulate Pass 3 returning only animated calls without repeating Pass 1 function definitions
        lazy_pass3 = "g.save(); g.translate(t * 10, 0); drawBgSky(); g.restore();\ndrawBruno();"
        fixed = DeepSeekAnimationCompiler._ensure_pass1_helpers_preserved(static_body, lazy_pass3)
        self.assertIn("function drawBgSky()", fixed)
        self.assertIn("function drawBruno()", fixed)
        self.assertTrue(fixed.endswith(lazy_pass3))

    async def test_stage_geo_framing_runtime_passes_ast_and_vm_preflight(self):
        compiler = DeepSeekAnimationCompiler(Settings())
        shared_js = "function drawChar_nora(g, x, y, acting = {}) { g.save(); g.translate(x, y); g.scale(acting.scale || 1, acting.scale || 1); g.fillRect(-20, -400, 40, 400); g.restore(); }"
        shots = [
            {
                "index": 0,
                "start_frame": 0,
                "end_frame": 90,
                "name": "Hook",
                "draw_body": "const f = STAGE_GEO.frameChar('extreme_closeup'); drawChar_nora(g, STAGE_GEO.W * 0.5, f.y, { scale: f.scale, showShadow: f.showShadow, pose: 'hands_on_head', expr: 'panic' });",
                "mechanism_actions": [],
                "mechanisms": [],
                "transition_out": "cut",
            }
        ]
        source = compiler._assemble_film(shared_js, shots, 3, [900, 1600], "comic", {"palette": {"bg": "#1a1426"}})
        self.assertIn("const STAGE_GEO =", source)
        compiler.validate_source(source, 3, [900, 1600])
        if compiler.node and shutil.which(compiler.node):
            proc = await asyncio.create_subprocess_exec(
                compiler.node, "-e",
                "const vm = require('vm'), fs = require('fs');\n"
                "const src = fs.readFileSync(0, 'utf8');\n"
                "const noop = () => {};\n"
                "const mockGrad = { addColorStop: noop };\n"
                "const mockCtx = { save: noop, restore: noop, translate: noop, rotate: noop, scale: noop, fillRect: noop, createLinearGradient: () => mockGrad, createRadialGradient: () => mockGrad };\n"
                "let sceneSpec = null;\n"
                "const sandbox = {\n"
                "  Math, Number, String, Array, Object, Boolean, JSON, isFinite, isNaN,\n"
                "  Ease: { clamp: (v,a,b)=>Math.max(a,Math.min(b,v)), seg: ()=>0, lerp: (a,b,u)=>a+(b-a)*u, lerpPt: ()=>[0,0], inOut: x=>x, back: x=>x, elastic: x=>x, bump: x=>x, pop: x=>x },\n"
                "  Motion: { rng: ()=>()=>0.5, noise1: ()=>0, keys: ()=>0, shake: ()=>[0,0], scene: (s)=>{ sceneSpec = s; } },\n"
                "  ShortcliprStyles: { palette: ()=>({ bg:'#111', bg2:'#222', primary:'#fff' }), postProcess: noop },\n"
                "};\n"
                "vm.runInNewContext(src + '; globalThis.__out = { ecu: STAGE_GEO.frameChar(\"extreme_closeup\"), cu: STAGE_GEO.frameChar(\"close_up\"), med: STAGE_GEO.frameChar(\"medium\"), wide: STAGE_GEO.frameChar(\"wide\") };', sandbox);\n"
                "sceneSpec.draw(mockCtx, 0.5, { W: 900, H: 1600, state: {} });\n"
                "const out = sandbox.__out;\n"
                "if (!(out.ecu.scale >= 2.4 && out.ecu.y >= 1350 && !out.ecu.showShadow)) throw new Error('bad ecu: ' + JSON.stringify(out.ecu));\n"
                "if (!(out.wide.scale >= 1.1 && out.wide.y >= 1150 && out.wide.showShadow)) throw new Error('bad wide: ' + JSON.stringify(out.wide));\n",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await proc.communicate(source.encode("utf-8"))
            self.assertEqual(proc.returncode, 0, msg=f"STAGE_GEO VM check failed: {stderr.decode()} {stdout.decode()}")

    def test_compile_time_auditors_catch_clip_floating_and_missing_expressions(self):
        bad_char = "function drawChar_nora(g, x, y) { g.save(); g.clip(); g.arc(x, y, 40, 0, 6.28); g.restore(); }"
        char_issues = DeepSeekAnimationCompiler._audit_master_char(bad_char, "drawChar_nora")
        self.assertTrue(any("g.clip()" in i for i in char_issues))
        self.assertTrue(any("emotion branches" in i for i in char_issues))
        self.assertTrue(any("drawHandProp" in i for i in char_issues))

        good_char = (
            "function drawChar_nora(g, x, y, acting = {}) {\n"
            "  const POSES = { idle: {}, hold_prop: {}, hands_on_head: {}, hands_up: {} };\n"
            "  const EXPRS = { neutral: {}, happy: {}, shock: {}, panic: {}, rage: {}, sad: {} };\n"
            "  const mouthOpen = acting.mouthOpen || 0; const jawDrop = acting.jawDrop || 0;\n"
            "  if (typeof acting.drawHandProp === 'function') acting.drawHandProp(g);\n"
            "}"
        )
        self.assertEqual(DeepSeekAnimationCompiler._audit_master_char(good_char, "drawChar_nora"), [])

        floating_shot = "drawChar_nora(g, 350, 650, { scale: 1.0 });"
        shot_issues = DeepSeekAnimationCompiler._audit_shot_code(
            floating_shot, {"shot_scale": "close_up"}, [900, 1600], ["drawChar_nora"],
        )
        self.assertTrue(any("floating in air" in i for i in shot_issues))
        self.assertTrue(any("shot_scale='close_up'" in i for i in shot_issues))
        self.assertTrue(any("expr" in i for i in shot_issues))
        self.assertTrue(any("pose" in i for i in shot_issues))

        clean_shot = "const f = STAGE_GEO.frameChar('close_up'); drawChar_nora(g, 450, f.y, { scale: f.scale, pose: 'hands_on_head', expr: 'panic' });"
        self.assertEqual(
            DeepSeekAnimationCompiler._audit_shot_code(clean_shot, {"shot_scale": "close_up"}, [900, 1600], ["drawChar_nora"]),
            [],
        )

    def test_planner_enforces_shot_scale_variety_over_all_wide_plan(self):
        from app.services.deepseek_planner import DeepSeekStoryPlanner
        scenes = [
            {"index": i, "purpose": ["hook", "setup", "detail", "turn", "detail", "payoff"][i], "shot_scale": "wide", "characters": ["char_nora"]}
            for i in range(6)
        ]
        DeepSeekStoryPlanner._enforce_shot_scale_variety(scenes)
        scales = [s["shot_scale"] for s in scenes]
        self.assertGreaterEqual(sum(1 for s in scales if s in {"close_up", "extreme_closeup"}), 2)
        self.assertLessEqual(sum(1 for s in scales if s == "wide"), 2)
        # Never consecutive wide shots
        for a, b in zip(scales, scales[1:]):
            self.assertFalse(a == "wide" and b == "wide")

    async def test_comic_rig_engine_renders_all_poses_and_expressions_in_node_vm(self):
        compiler = DeepSeekAnimationCompiler(Settings())
        comic_rig_path = Path(__file__).resolve().parents[1] / "drawn_by_code" / "styles" / "comic-rig.js"
        self.assertTrue(comic_rig_path.is_file())
        if compiler.node and shutil.which(compiler.node):
            proc = await asyncio.create_subprocess_exec(
                compiler.node, "-e",
                "const vm = require('vm'), fs = require('fs');\n"
                "const src = fs.readFileSync(process.argv[1], 'utf8');\n"
                "const noop = () => {};\n"
                "const mockGrad = { addColorStop: noop };\n"
                "const g = {\n"
                "  save: noop, restore: noop, translate: noop, rotate: noop, scale: noop,\n"
                "  beginPath: noop, closePath: noop, moveTo: noop, lineTo: noop,\n"
                "  bezierCurveTo: noop, quadraticCurveTo: noop, arc: noop, ellipse: noop, roundRect: noop,\n"
                "  fill: noop, stroke: noop, fillRect: noop, strokeRect: noop,\n"
                "  createLinearGradient: () => mockGrad, createRadialGradient: () => mockGrad,\n"
                "};\n"
                "const sandbox = { Math, Number, String, Array, Object, Boolean, isFinite };\n"
                "sandbox.globalThis = sandbox; sandbox.window = sandbox;\n"
                "vm.runInNewContext(src, sandbox);\n"
                "const CR = sandbox.ComicRig;\n"
                "if (!CR || CR.EXPRS.length < 10 || CR.POSES.length < 9 || typeof CR.act !== 'function') throw new Error('missing ComicRig API');\n"
                "CR.radialBurst(g, 450, 800, 900, { t: 0.5 });\n"
                "CR.speedLines(g, 450, 800, 900, 0.5);\n"
                "for (const tVal of [0, 0.5, 1.5, 2.5, 3.8]) {\n"
                "  const a = CR.act(tVal, 4, {\n"
                "    setup: { pose: 'hold_prop', expr: 'happy', lean: -0.05, speaking: true },\n"
                "    antic: { u: 0.3, crouch: 14, squash: 0.12 },\n"
                "    action: { u: 0.5, pose: 'hands_on_head', expr: 'panic', jumpY: 16, jawDrop: 0.6 },\n"
                "    settle: { u: 0.8, pose: 'hands_on_head', expr: 'shock', jumpY: 0 },\n"
                "  });\n"
                "  CR.drawCharacter(g, 450, 1240, { headStyle: 'expressive', hairStyle: 'bun_bangs', outfit: 'apron', glasses: true }, a);\n"
                "}\n"
                "for (const pose of CR.POSES) {\n"
                "  for (const expr of CR.EXPRS) {\n"
                "    CR.drawCharacter(g, 450, 1240, { headStyle: 'expressive', hairStyle: 'bun_bangs', outfit: 'apron', glasses: true }, { t: 1.2, speaking: true, pose, expr, drawHandProp: (ctx) => ctx.fillRect(0,0,10,10) });\n"
                "  }\n"
                "}\n"
                "CR.drawPet(g, 700, 1240, {}, { expr: 'sneeze', t: 0.5 });\n",
                str(comic_rig_path),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await proc.communicate()
            self.assertEqual(proc.returncode, 0, msg=f"ComicRig VM check failed: {stderr.decode()} {stdout.decode()}")

    async def test_deepgram_flux_tts_and_multi_character_dialogue_sync(self):
        from unittest.mock import patch
        from app.services.voices import DEEPGRAM_VOICES, DeepgramTTS, resolve_deepgram_voice_id

        # Catalog is structured by gender, age_group, and language, with AI Auto at top
        self.assertEqual(DEEPGRAM_VOICES[0]["id"], "ai_auto")
        for v in DEEPGRAM_VOICES[1:]:
            self.assertIn(v["gender"], {"Female", "Male"})
            self.assertIn(v["age_group"], {"Young", "Young Adult", "Adult", "Mature"})
            self.assertTrue(v["language"])

        self.assertEqual(resolve_deepgram_voice_id("flux-hannah-en"), "flux-hannah-en")
        self.assertEqual(resolve_deepgram_voice_id("af_bella"), "flux-hannah-en")
        self.assertEqual(resolve_deepgram_voice_id("ai_auto", "es"), "aura-2-celeste-es")

        tts = DeepgramTTS(Settings(DEEPGRAM_API_KEY="dg-test-key", DEEPGRAM_ENABLE_STT_TIMESTAMPS=False))
        called_urls: list[tuple[str, dict]] = []

        async def fake_post(url, params=None, headers=None, json=None, **kwargs):
            called_urls.append((url, dict(params or {})))
            self.assertEqual(headers.get("Authorization"), "Token dg-test-key")
            return SimpleNamespace(status_code=200, content=b"ID3" + b"\x00" * 6000, raise_for_status=lambda: None)

        with patch("httpx.AsyncClient.post", side_effect=fake_post), patch.object(
            DeepgramTTS, "_probe_audio_duration", new=AsyncMock(return_value=1.2)
        ):
            audio, ts_bytes = await tts.synthesize_dialogue(
                [
                    {"speaker": "narrator", "voice_id": "flux-kit-en", "text": "Nora flipped the pan.", "speed": 1.0, "pause_after_ms": 150, "beat_index": 0},
                    {"speaker": "char_nora", "voice_id": "flux-brooke-en", "text": "Oh no, catch it!", "speed": 1.05, "pause_after_ms": 150, "beat_index": 1},
                    {"speaker": "char_dad", "voice_id": "flux-cliff-en", "text": "Not the ceiling again.", "speed": 0.95, "pause_after_ms": 150, "beat_index": 2},
                ],
                default_voice_id="ai_auto",
            )
        self.assertTrue(len(audio) > 0)
        self.assertEqual(len(called_urls), 3)
        self.assertTrue(all(url.endswith("/v2/speak") for url, _ in called_urls))
        self.assertEqual([p["model"] for _, p in called_urls], ["flux-kit-en", "flux-brooke-en", "flux-cliff-en"])
        ts = json.loads(ts_bytes.decode("utf-8"))
        speakers = {w["speaker"] for w in ts}
        self.assertEqual(speakers, {"narrator", "char_nora", "char_dad"})
        beat_indices = sorted({w["beat_index"] for w in ts})
        self.assertEqual(beat_indices, [0, 1, 2])


if __name__ == "__main__":
    unittest.main()
