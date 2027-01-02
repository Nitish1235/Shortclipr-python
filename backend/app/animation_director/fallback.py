"""Plan-driven Canvas fallback used when model-written scene code is unavailable.

The look still comes from the production plan: palette, environments, props,
supporting elements, camera, and ComicRig acting. This is a recovery renderer,
not a style preset pack.
"""
from __future__ import annotations

import json
import re
from typing import Any

from .rig import character_fn_name


def _js(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True)


def _slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]+", "_", value).strip("_") or "item"


def fallback_shared_js(plan: dict[str, Any]) -> str:
    palette = (plan.get("art_direction") or {}).get("palette") or {}
    chunks = [
        f"const DIRECTOR_PALETTE = {_js(palette)};",
        "function directorHash(text) {",
        "  let h = 2166136261;",
        "  const s = String(text || '');",
        "  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }",
        "  return h >>> 0;",
        "}",
        "function directorNoise(seed, x) {",
        "  return Motion.noise1(seed, x);",
        "}",
        "function directorCamera(g, W, H, t, cameraText) {",
        "  const text = String(cameraText || '').toLowerCase();",
        "  let zoom = 1 + 0.035 * Math.sin(t * 0.55);",
        "  let x = Math.sin(t * 0.22) * 10;",
        "  let y = Math.cos(t * 0.18) * 8;",
        "  if (text.includes('push') || text.includes('in')) zoom = 1.04 + 0.08 * Math.min(1, t / 4);",
        "  if (text.includes('pull') || text.includes('out')) zoom = 1.12 - 0.08 * Math.min(1, t / 4);",
        "  if (text.includes('left')) x -= 18 * Math.min(1, t / 3);",
        "  if (text.includes('right')) x += 18 * Math.min(1, t / 3);",
        "  if (text.includes('rise') || text.includes('up')) y -= 16 * Math.min(1, t / 3);",
        "  g.translate(W * 0.5 + x, H * 0.5 + y);",
        "  g.scale(zoom, zoom);",
        "  g.translate(-W * 0.5, -H * 0.5);",
        "}",
        "function directorLivingField(g, W, H, t, env) {",
        "  const p = DIRECTOR_PALETTE;",
        "  const sky = g.createLinearGradient(0, 0, 0, H);",
        "  sky.addColorStop(0, p.bg2 || '#314155');",
        "  sky.addColorStop(1, p.bg || '#1b2430');",
        "  g.fillStyle = sky;",
        "  g.fillRect(0, 0, W, H);",
        "  const seed = directorHash((env && env.id) || 'world');",
        "  for (let i = 0; i < 18; i++) {",
        "    const u = ((i * 47 + seed) % 100) / 100;",
        "    const drift = (t * (8 + (i % 5)) + i * 30) % (W + 80) - 40;",
        "    const y = H * (0.08 + u * 0.38) + Math.sin(t * 0.7 + i) * 10;",
        "    g.fillStyle = i % 2 ? (p.secondary || '#81b29a') : (p.accent || '#f2cc8f');",
        "    g.globalAlpha = 0.10 + (i % 4) * 0.03;",
        "    g.beginPath();",
        "    g.ellipse(drift, y, 46 + (i % 5) * 10, 16 + (i % 3) * 5, 0, 0, Math.PI * 2);",
        "    g.fill();",
        "  }",
        "  g.globalAlpha = 1;",
        "  g.fillStyle = p.bg || '#1b2430';",
        "  g.beginPath();",
        "  g.moveTo(0, H * 0.72);",
        "  for (let x = 0; x <= W; x += 24) {",
        "    g.lineTo(x, H * 0.72 + directorNoise(seed, x * 0.01 + t * 0.15) * 18);",
        "  }",
        "  g.lineTo(W, H); g.lineTo(0, H); g.closePath(); g.fill();",
        "  g.fillStyle = p.primary || '#e07a5f';",
        "  g.globalAlpha = 0.18;",
        "  g.fillRect(0, H * 0.78, W, H * 0.22);",
        "  g.globalAlpha = 1;",
        "}",
        "function directorProp(g, x, y, t, prop) {",
        "  const p = DIRECTOR_PALETTE;",
        "  const name = String((prop && (prop.name || prop.id)) || 'prop').toLowerCase();",
        "  const bob = Math.sin(t * 2.1 + x * 0.01) * 6;",
        "  g.save();",
        "  g.translate(x, y + bob);",
        "  if (name.includes('clock') || name.includes('watch') || name.includes('time')) {",
        "    g.fillStyle = p.ink || '#f4efe6';",
        "    g.beginPath(); g.arc(0, 0, 54, 0, Math.PI * 2); g.fill();",
        "    g.strokeStyle = p.primary || '#e07a5f'; g.lineWidth = 6; g.stroke();",
        "    g.strokeStyle = p.bg || '#1b2430'; g.lineWidth = 4; g.lineCap = 'round';",
        "    g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.cos(t * 1.7) * 22, Math.sin(t * 1.7) * 22); g.stroke();",
        "    g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.cos(t * 0.4 - 1.2) * 32, Math.sin(t * 0.4 - 1.2) * 32); g.stroke();",
        "  } else if (name.includes('calendar') || name.includes('page') || name.includes('day')) {",
        "    g.rotate(Math.sin(t * 1.4) * 0.08);",
        "    g.fillStyle = p.ink || '#f4efe6'; g.fillRect(-40, -50, 80, 100);",
        "    g.fillStyle = p.primary || '#e07a5f'; g.fillRect(-40, -50, 80, 22);",
        "    g.fillStyle = p.bg || '#1b2430';",
        "    for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) g.fillRect(-28 + c * 20, -16 + r * 20, 12, 12);",
        "  } else {",
        "    g.fillStyle = p.accent || '#f2cc8f';",
        "    g.beginPath(); g.ellipse(0, 0, 28 + Math.sin(t * 1.6) * 4, 18, t * 0.2, 0, Math.PI * 2); g.fill();",
        "    g.fillStyle = p.primary || '#e07a5f';",
        "    g.beginPath(); g.arc(10, -6, 7, 0, Math.PI * 2); g.fill();",
        "  }",
        "  g.restore();",
        "}",
        "function directorSupport(g, W, H, t, labels) {",
        "  const items = Array.isArray(labels) ? labels : [];",
        "  items.slice(0, 4).forEach((label, i) => {",
        "    const x = W * (0.16 + (i % 2) * 0.68);",
        "    const y = H * (0.18 + Math.floor(i / 2) * 0.12) + Math.sin(t * 1.3 + i) * 8;",
        "    directorProp(g, x, y, t + i, { name: String(label || ''), id: String(label || '') });",
        "  });",
        "}",
    ]
    for env in plan.get("environments") or []:
        eid = _slug(str(env.get("id")))
        chunks.append(
            f"function drawEnv_{eid}(g, W, H, t) {{\n"
            f"  directorLivingField(g, W, H, t, {_js({'id': eid, 'design': env.get('design'), 'life': env.get('life')})});\n"
            f"}}"
        )
    for prop in plan.get("props") or []:
        pid = _slug(str(prop.get("id")))
        chunks.append(
            f"function drawProp_{pid}(g, x, y, t) {{\n"
            f"  directorProp(g, x, y, t, {_js({'id': pid, 'name': prop.get('name'), 'design': prop.get('design')})});\n"
            f"}}"
        )
    for character in plan.get("characters") or []:
        if character.get("draw") == "canvas" or character.get("kind") == "custom":
            cid = _slug(str(character.get("id")))
            chunks.append(
                f"function drawCustom_{cid}(g, x, y, t) {{\n"
                f"  const p = DIRECTOR_PALETTE;\n"
                f"  g.save(); g.translate(x, y + Math.sin(t * 2) * 5);\n"
                f"  g.fillStyle = p.secondary || '#81b29a';\n"
                f"  g.beginPath(); g.ellipse(0, -40, 34, 46, 0, 0, Math.PI * 2); g.fill();\n"
                f"  g.restore();\n"
                f"}}"
            )
    return "\n".join(chunks)


def fallback_scene_js(plan: dict[str, Any], scene: dict[str, Any]) -> str:
    env_id = _slug(str(scene.get("environment") or (plan.get("environments") or [{"id": "main_world"}])[0]["id"]))
    camera = _js(scene.get("camera") or "")
    support = _js(scene.get("supporting_elements") or [])
    acting = scene.get("character_acting") if isinstance(scene.get("character_acting"), dict) else {}
    lines = [
        "const W = env.W, H = env.H;",
        "g.save();",
        f"directorCamera(g, W, H, localT, {camera});",
        f"if (typeof drawEnv_{env_id} === 'function') drawEnv_{env_id}(g, W, H, t);",
        f"directorSupport(g, W, H, t, {support});",
    ]
    objects = list(scene.get("objects") or [])
    for i, oid in enumerate(objects):
        pid = _slug(str(oid))
        x = 0.28 + (i % 3) * 0.22
        y = 0.58
        lines.append(
            f"if (typeof drawProp_{pid} === 'function') drawProp_{pid}(g, W * {x:.2f}, H * {y:.2f}, t);"
        )
    chars = list(scene.get("characters") or [])
    count = max(1, len(chars))
    by_id = {c["id"]: c for c in plan.get("characters") or []}
    for i, cid in enumerate(chars):
        character = by_id.get(cid) or {"id": cid, "kind": "human", "draw": "comic_rig"}
        x = 0.50 if count == 1 else 0.30 + i * (0.40 / max(1, count - 1))
        act = acting.get(cid) if isinstance(acting.get(cid), dict) else {}
        start = (act.get("start") or {}) if isinstance(act.get("start"), dict) else {}
        end = (act.get("end") or start) if isinstance(act.get("end"), dict) else start
        facing = -1 if str(act.get("facing") or "right") == "left" else 1
        pose_a = start.get("pose") or "idle"
        pose_b = end.get("pose") or pose_a
        expr_a = start.get("expr") or "neutral"
        expr_b = end.get("expr") or expr_a
        if character.get("draw") == "comic_rig" or character.get("kind") in {"human", "pet"}:
            fn_name = character_fn_name(cid)
            lines.append(
                "{ "
                f"const acting = ComicRig.act(localT, duration, {{ setup: {{ pose: {_js(pose_a)}, expr: {_js(expr_a)}, facing: {facing}, speaking: true }}, "
                f"action: {{ u: 0.55, pose: {_js(pose_b)}, expr: {_js(expr_b)} }} }}); "
                "acting.scale = W < H ? 1.18 : 0.92; acting.showShadow = true; "
                f"{fn_name}(g, W * {x:.2f}, H * 0.86, acting); "
                "}"
            )
        else:
            slug = _slug(str(cid))
            lines.append(f"if (typeof drawCustom_{slug} === 'function') drawCustom_{slug}(g, W * {x:.2f}, H * 0.78, t);")
    transition = str(scene.get("transition_out") or "").lower()
    if "fade" in transition or "dissolve" in transition:
        lines.append("if (localT > duration - 0.35) { g.fillStyle = DIRECTOR_PALETTE.bg; g.globalAlpha = (localT - (duration - 0.35)) / 0.35; g.fillRect(0, 0, W, H); g.globalAlpha = 1; }")
    lines.append("g.restore();")
    return "\n".join(lines)
