"""Keep director characters on the existing ComicRig / character_rig contract."""
from __future__ import annotations

import json
import re
from typing import Any

from app.services.character_rig import (
    DNA_RANGES,
    EXPRS,
    FACE_STYLES,
    HAIR_STYLES,
    HATS,
    OUTFITS,
    PET_SPECIES,
    POSES,
    build_rig_function,
    character_kind,
    normalize_acting,
    normalize_expr,
    normalize_pose,
    normalize_rig,
)

# ComicRig render styles already supported by comic-rig.js. The director may
# choose one; this is the drawing contract, not a film-wide art preset.
RENDER_STYLES = (
    "cel_ink", "anime_crisp", "editorial_flat", "painterly_soft", "noir",
    "paper", "sketch", "blueprint", "silhouette", "glow",
)

_ID = re.compile(r"[^a-zA-Z0-9_]+")


def character_fn_name(character_id: str) -> str:
    slug = _ID.sub("_", str(character_id or "character")).strip("_") or "character"
    if slug[0].isdigit():
        slug = "c_" + slug
    return f"drawChar_{slug}"


def director_rig_guide() -> str:
    """Structural ComicRig contract without visual-language defaults or extra look rules."""
    return (
        "CHARACTER RIG CONTRACT. People and listed pets are drawn only by ComicRig. "
        "Keep joints, proportions, and alignment on that engine. Choose appearance and acting yourself.\n"
        f"- kind: human | pet | custom. Pets: {'|'.join(PET_SPECIES)}.\n"
        f"- human faceStyle: {'|'.join(FACE_STYLES)}\n"
        f"- hairStyle: {'|'.join(HAIR_STYLES)}\n"
        f"- outfit: {'|'.join(OUTFITS)}\n"
        f"- hat: {'|'.join(HATS)}\n"
        f"- dna ranges: {', '.join(f'{k} {lo}..{hi}' for k, (lo, hi) in DNA_RANGES.items())}\n"
        f"- optional dna.renderStyle: {'|'.join(RENDER_STYLES)}\n"
        f"- pose: {'|'.join(POSES)}\n"
        f"- expr: {'|'.join(EXPRS)}\n"
        "- (x, y) is the soles of the feet. Pass acting { t, scale, facing, pose, expr, speaking }.\n"
        "- Custom creatures the rig cannot draw may be Canvas code.\n"
        "- Do not redraw a human or listed pet as a separate stick figure or blob body."
    )


def _apply_chosen_render_style(character: dict[str, Any], spec: dict[str, Any]) -> dict[str, Any]:
    rig = character.get("rig") if isinstance(character.get("rig"), dict) else {}
    dna_in = rig.get("dna") if isinstance(rig.get("dna"), dict) else {}
    chosen = str(dna_in.get("renderStyle") or rig.get("renderStyle") or "").strip().lower().replace("-", "_")
    if chosen in RENDER_STYLES:
        spec = dict(spec)
        dna = dict(spec.get("dna") or {})
        dna["renderStyle"] = chosen
        spec["dna"] = dna
    return spec


def normalize_director_character(character: dict[str, Any]) -> dict[str, Any]:
    """Return a character with a sanitized rig when ComicRig can draw it."""
    out = dict(character)
    cid = str(out.get("id") or out.get("name") or "character").strip() or "character"
    out["id"] = cid
    out["name"] = str(out.get("name") or cid)
    kind = character_kind(out)
    out["kind"] = kind
    # Empty visual_language avoids the old 14-language face/render defaults.
    spec = normalize_rig(out, "")
    if spec is None:
        out["rig"] = out.get("rig") if isinstance(out.get("rig"), dict) else {}
        out["draw"] = "canvas"
        return out
    spec = _apply_chosen_render_style(out, spec)
    height_src = out.get("rig") if isinstance(out.get("rig"), dict) else {}
    rig = dict(spec)
    if height_src.get("height") is not None:
        rig["height"] = height_src.get("height")
    out["rig"] = rig
    out["draw"] = "comic_rig"
    return out


def rig_wrapper_js(character: dict[str, Any]) -> str | None:
    """Build the drawChar_<id> wrapper. Uses character_rig for the ComicRig call."""
    prepared = normalize_director_character(character)
    if prepared.get("draw") != "comic_rig":
        return None
    fn_name = character_fn_name(prepared["id"])
    # Reuse the shared wrapper builder, then overlay the director-chosen render style.
    built = build_rig_function(fn_name, prepared, "")
    if not built:
        return None
    spec = prepared["rig"]
    spec_json = json.dumps(
        {k: v for k, v in spec.items() if k != "height"},
        ensure_ascii=True,
        separators=(",", ":"),
    )
    lines = []
    replaced = False
    for line in built.splitlines():
        if line.strip().startswith("const spec = "):
            lines.append(f"  const spec = {spec_json};")
            replaced = True
        else:
            lines.append(line)
    return "\n".join(lines) if replaced else built


def enforce_rig_usage(source: str, characters: list[dict[str, Any]], scene_character_ids: list[str] | None = None) -> None:
    """Reject films that skip ComicRig for a human or listed pet."""
    wanted = []
    ids = set(scene_character_ids) if scene_character_ids is not None else None
    for character in characters:
        prepared = normalize_director_character(character)
        if prepared.get("draw") != "comic_rig":
            continue
        if ids is not None and prepared["id"] not in ids:
            continue
        wanted.append(prepared)
    if not wanted:
        return
    if "ComicRig.drawCharacter" not in source and "ComicRig.drawPet" not in source:
        raise ValueError("Rig-compatible characters must be drawn through ComicRig")
    for character in wanted:
        fn_name = character_fn_name(character["id"])
        if fn_name not in source:
            raise ValueError(f"Missing ComicRig wrapper {fn_name}")
        kind = character_kind(character)
        call = "drawPet" if kind == "pet" else "drawCharacter"
        if f"ComicRig.{call}" not in source:
            raise ValueError(f"{character['id']} must call ComicRig.{call}")


def sanitize_scene_acting(scene: dict[str, Any], character_ids: list[str]) -> dict[str, dict[str, Any]]:
    return normalize_acting(scene.get("character_acting") or scene.get("acting"), character_ids)


__all__ = [
    "RENDER_STYLES",
    "character_fn_name",
    "director_rig_guide",
    "enforce_rig_usage",
    "normalize_director_character",
    "normalize_expr",
    "normalize_pose",
    "rig_wrapper_js",
    "sanitize_scene_acting",
]
