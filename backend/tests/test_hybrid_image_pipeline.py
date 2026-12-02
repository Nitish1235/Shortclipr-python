"""Tests for the Smart Hybrid Runware Image + DeepSeek Vision + Canvas 2D pipeline."""
from __future__ import annotations

import asyncio
import base64
import json
import shutil
import struct
import unittest
import zlib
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
from app.services.runware_images import (
    GeneratedShotImage,
    RunwareImageGenerator,
    extract_png_alpha_mask_info,
)


def _make_test_rgba_png(width: int, height: int, opaque_box: tuple[int, int, int, int]) -> bytes:
    """Create a valid 8-bit RGBA PNG with opaque pixels inside opaque_box=(x0, y0, x1, y1)."""
    x0, y0, x1, y1 = opaque_box
    rows = bytearray()
    for y in range(height):
        rows.append(0)  # filter type 0 (None)
        for x in range(width):
            if x0 <= x < x1 and y0 <= y < y1:
                rows.extend((255, 180, 90, 255))
            else:
                rows.extend((0, 0, 0, 0))

    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(rows))
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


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

    async def test_extract_png_alpha_mask_and_segment_shot_images(self):
        # 20x20 RGBA PNG with foreground subject in x=[4, 16), y=[4, 20) (touches bottom edge)
        fg_png = _make_test_rgba_png(20, 20, (4, 4, 16, 20))
        mask_info = extract_png_alpha_mask_info(fg_png, method="runware:test")
        self.assertTrue(mask_info["has_mask"])
        self.assertTrue(mask_info["usable"])
        self.assertAlmostEqual(mask_info["bbox"]["x"], 0.2, places=2)
        self.assertAlmostEqual(mask_info["bbox"]["y"], 0.2, places=2)
        self.assertAlmostEqual(mask_info["bbox"]["w"], 0.6, places=2)
        self.assertAlmostEqual(mask_info["bbox"]["h"], 0.8, places=2)
        self.assertTrue(mask_info["edge_touch"]["bottom"])
        self.assertFalse(mask_info["edge_touch"]["top"])
        self.assertAlmostEqual(mask_info["coverage"], 0.48, places=2)

        settings = Settings(RUNWARE_API_KEY="rw-test-key", RUNWARE_ENABLE_BG_REMOVAL=True)
        gen = RunwareImageGenerator(settings)
        gen._post_inference = AsyncMock(return_value={
            "imageBase64Data": base64.b64encode(fg_png).decode("ascii"),
        })
        shot = GeneratedShotImage(
            shot_index=0,
            image_bytes=b"\xff\xd8\xff\xe0" + b"\x00" * 600,
            mime_type="image/jpeg",
            extension=".jpg",
            width=768,
            height=1344,
            prompt="Hero",
            model="runware:400@6",
            image_uuid="uuid-shot-0",
        )
        segmented = await gen.segment_shot_images({0: shot})
        self.assertIsNotNone(segmented[0].foreground_bytes)
        self.assertTrue(segmented[0].foreground_mask_info["usable"])
        self.assertEqual(segmented[0].foreground_mask_info["bbox"]["x"], mask_info["bbox"]["x"])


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
        real_fg_mask = extract_png_alpha_mask_info(_make_test_rgba_png(20, 20, (5, 4, 15, 16)))
        img = GeneratedShotImage(
            shot_index=0,
            image_bytes=b"\xff\xd8\xff\xe0" + b"\x00" * 600,
            mime_type="image/jpeg",
            extension=".jpg",
            width=768,
            height=1344,
            prompt="Astronaut above Earth",
            model="runware:400@6",
            foreground_mask_info=real_fg_mask,
        )
        result = await analyzer.analyze_image(img, {"index": 0, "purpose": "hook"})
        self.assertEqual(result["status"], "analyzed")
        self.assertEqual(result["focal_point"], {"x": 0.48, "y": 0.38})
        self.assertEqual(result["recommended_camera"], "drift_focus")
        self.assertEqual(len(result["subject_boxes"]), 1)
        self.assertTrue(result["foreground_mask"]["usable"])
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
                    "ShortcliprStyles.drawParallaxShot(g, 0, env, t, { duration: 5, visualAnalysis: { focal_point: { x: 0.48, y: 0.38 }, recommended_camera: 'push_in', depth_estimates: { camera_dof: 'shallow', layers: [{ depth_z: 0.2, parallax_speed: 0.35 }, { depth_z: 0.9, parallax_speed: 1.3 }] }, foreground_mask: { edge_touch: { bottom: true } }, animation_anchors: [{ anchor_type: 'ground_contact', x: 0.5, y: 0.95 }] }, betweenLayers: (ctx) => { ShortcliprStyles.glow(ctx, 450, 500, 180, '#ffe8a3', 0.25); } });\n"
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
                "const env = { W: 900, H: 1600, k: 1, fps: 30, duration: 15, total: 450, px: [900, 1600], state: { shotImages: { 0: img, '0': img, 2: img, '2': img }, shotForegrounds: { 0: img, '0': img } } };\n"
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


if __name__ == "__main__":
    unittest.main()
