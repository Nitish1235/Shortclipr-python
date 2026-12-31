"""Shared contract between the planner, the animation compiler, and ComicRig.

The vocabulary here mirrors `drawn_by_code/styles/comic-rig.js`.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from typing import Any

POSES = (
    "idle", "hold_prop", "hands_on_head", "point", "hands_up", "hands_on_hips", "walk", "recoil",
    "shrug", "wave", "talk", "think", "reach", "cheer", "run", "sit",
    "sit_floor", "kneel", "crouch", "pick_up", "put_down", "carry", "give", "push",
    "pull", "jump", "clap", "arms_crossed", "use_phone", "look_around", "bow", "dance",
    "throw", "facepalm", "listen", "work",
)
EXPRS = (
    "neutral", "happy", "laugh", "shock", "panic", "rage", "smug", "sad", "deadpan", "determined",
    "curious", "worried", "angry",
)
HAIR_STYLES = (
    "short_messy", "spiky", "pompadour", "swept", "bob", "long_wavy", "curly", "bun", "bun_bangs",
    "ponytail", "bald",
)
OUTFITS = (
    "tshirt", "apron", "jacket", "suit", "hoodie", "dress", "robe", "cloak", "coat", "lab_coat",
    "uniform", "armor",
)
HATS = ("none", "toque", "beanie", "fedora", "cap", "crown", "hood", "helmet", "wizard")
EYE_SHAPES = ("round", "almond", "narrow", "minimal_dot", "wide_oval")
NOSE_SHAPES = ("button", "sharp_anime", "straight_bridge", "minimal_shadow", "wide_round", "hooked")
MUSTACHES = ("none", "handlebar", "walrus", "thin")
BEARDS = ("none", "stubble", "goatee", "full")
GLASSES = ("none", "round", "square")
FACE_STYLES = ("round_cartoon", "anime", "editorial", "angular", "storybook")
PET_SPECIES = ("dog", "cat", "fox", "wolf")
RIG_KINDS = ("human", "pet", "custom")

DNA_RANGES: dict[str, tuple[float, float]] = {
    "headWidth": (0.8, 1.2),
    "headHeight": (0.86, 1.2),
    "jawWidth": (0.35, 1.05),
    "cheekFullness": (0.7, 1.25),
    "chinRoundness": (0.1, 1.0),
    "eyeScaleX": (0.7, 1.2),
    "eyeScaleY": (0.7, 1.2),
    "eyeSpacing": (0.85, 1.15),
    "browWeight": (0.6, 1.7),
    "wrinkles": (0.0, 1.0),
}

# (faceStyle, renderStyle) so one rig fits every visual language.
LANGUAGE_RIG_STYLE: dict[str, tuple[str, str]] = {
    "cartoon_world": ("round_cartoon", "cel_ink"),
    "comic_pop": ("angular", "anime_crisp"),
    "storybook_myth": ("storybook", "painterly_soft"),
    "paper_cutout": ("storybook", "paper"),
    "noir_documentary": ("angular", "noir"),
    "whiteboard": ("storybook", "sketch"),
    "editorial": ("editorial", "editorial_flat"),
    "minimal_kinetic_type": ("editorial", "editorial_flat"),
    "blueprint_schematic": ("editorial", "blueprint"),
    "tech_glass": ("editorial", "glow"),
    "cosmos": ("editorial", "glow"),
    "anatomical_bio": ("storybook", "glow"),
    "isometric": ("editorial", "editorial_flat"),
}

_POSE_ALIASES = {
    "stand": "idle", "standing": "idle", "rest": "idle", "neutral": "idle", "relaxed": "idle",
    "hold": "hold_prop", "holding": "hold_prop", "holding_prop": "hold_prop", "panic": "hands_on_head", "despair": "hands_on_head",
    "hands_on_face": "hands_on_head", "pointing": "point", "present": "reach", "presenting": "reach", "show": "reach",
    "celebrate": "cheer", "cheering": "cheer", "victory": "cheer", "excited": "cheer", "surrender": "hands_up",
    "arms_up": "hands_up", "hands_up_high": "hands_up", "akimbo": "hands_on_hips", "confident": "hands_on_hips", "walking": "walk",
    "stroll": "walk", "running": "run", "sprint": "run", "startled": "recoil", "surprised": "recoil",
    "flinch": "recoil", "shrugging": "shrug", "confused": "shrug", "waving": "wave", "greet": "wave",
    "hello": "wave", "talking": "talk", "speak": "talk", "speaking": "talk", "explain": "talk",
    "explaining": "talk", "gesture": "talk", "thinking": "think", "ponder": "think", "pondering": "think",
    "reaching": "reach", "sitting": "sit", "seated": "sit", "sit_down": "sit", "sitting_down": "sit",
    "sitting_floor": "sit_floor", "cross_legged": "sit_floor", "sit_on_floor": "sit_floor", "kneeling": "kneel", "crouching": "crouch",
    "squat": "crouch", "squatting": "crouch", "bend": "crouch", "bend_down": "crouch", "pickup": "pick_up",
    "picking_up": "pick_up", "grab": "pick_up", "take": "pick_up", "lift": "pick_up", "putdown": "put_down",
    "putting_down": "put_down", "place": "put_down", "drop": "put_down", "set_down": "put_down", "carrying": "carry",
    "giving": "give", "offer": "give", "offering": "give", "hand_over": "give", "pushing": "push",
    "pulling": "pull", "jumping": "jump", "hop": "jump", "leap": "jump", "clapping": "clap",
    "applaud": "clap", "crossed_arms": "arms_crossed", "fold_arms": "arms_crossed", "phone": "use_phone", "texting": "use_phone",
    "look_at_phone": "use_phone", "read": "use_phone", "reading": "use_phone", "looking_around": "look_around", "search": "look_around",
    "searching": "look_around", "look": "look_around", "bowing": "bow", "dancing": "dance", "throwing": "throw",
    "toss": "throw", "listening": "listen", "working": "work", "type": "work", "typing": "work",
    "write": "work", "writing": "work", "cook": "work", "cooking": "work",
}
_EXPR_ALIASES = {
    "calm": "neutral", "normal": "neutral", "idle": "neutral", "serious": "deadpan",
    "smile": "happy", "smiling": "happy", "joy": "happy", "joyful": "happy", "excited": "happy",
    "cheerful": "happy", "proud": "smug", "confident": "smug", "smirk": "smug", "sly": "smug",
    "laughing": "laugh", "amused": "laugh", "surprised": "shock", "surprise": "shock",
    "shocked": "shock", "amazed": "shock", "astonished": "shock", "scared": "panic",
    "terrified": "panic", "afraid": "panic", "fear": "panic", "frightened": "panic",
    "panicked": "panic", "horrified": "panic", "furious": "rage", "mad": "angry", "annoyed": "angry",
    "frustrated": "angry", "irritated": "angry", "crying": "sad", "upset": "sad",
    "disappointed": "sad", "sorrow": "sad", "grief": "sad", "lonely": "sad", "bored": "deadpan",
    "tired": "deadpan", "sleepy": "deadpan", "unimpressed": "deadpan", "blank": "deadpan",
    "focused": "determined", "brave": "determined", "resolute": "determined", "intense": "determined",
    "thinking": "curious", "thoughtful": "curious", "confused": "curious", "puzzled": "curious",
    "intrigued": "curious", "skeptical": "curious", "nervous": "worried", "anxious": "worried",
    "concerned": "worried", "uneasy": "worried",
}

_SKINS = ("#f6d2b8", "#f1c27d", "#e0ac69", "#c68642", "#8d5524", "#f4c29f")
_HAIRS = ("#2b1d14", "#4a2c1a", "#1f1a24", "#a0522d", "#d4a24c", "#6b4f3a")
_SHIRTS = ("#3b82f6", "#e07a5f", "#2a9d8f", "#8b5cf6", "#f59e0b", "#ef4444")
_IRISES = ("#4a6fa5", "#5b3a29", "#3f6b4a", "#6b7280", "#2f2a26", "#8a6a3b")
_PANTS = ("#2d3748", "#3f3a36", "#1e3a5f", "#4b5563")


def _key(value: Any) -> str:
    return re.sub(r"[\s-]+", "_", str(value or "").strip().lower())


def _choice(value: Any, allowed: tuple[str, ...], default: str) -> str:
    k = _key(value)
    return k if k in allowed else default


def _hex(value: Any, default: str) -> str:
    s = str(value or "").strip()
    return s if re.fullmatch(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", s) else default


def _num(value: Any, lo: float, hi: float, default: float) -> float:
    if isinstance(value, bool):
        return default
    try:
        n = float(value)
    except (TypeError, ValueError):
        return default
    if n != n:
        return default
    return round(max(lo, min(hi, n)), 3)


def normalize_pose(value: Any, default: str = "idle") -> str:
    k = _key(value)
    return k if k in POSES else _POSE_ALIASES.get(k, default)


def normalize_expr(value: Any, default: str = "neutral") -> str:
    k = _key(value)
    return k if k in EXPRS else _EXPR_ALIASES.get(k, default)


def _seed(text: str) -> int:
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16)


_HUMAN_KINDS = {
    "humanoid", "person", "man", "woman", "child", "elf", "wizard", "boy", "girl", "kid", "adult",
    "teen", "teenager", "witch", "king", "queen", "knight", "princess", "prince", "fairy", "dwarf",
    "superhero", "hero", "villain", "narrator", "presenter", "host", "character", "protagonist",
}
_PET_WORDS = {"dog": "dog", "puppy": "dog", "pup": "dog", "cat": "cat", "kitten": "cat", "fox": "fox", "wolf": "wolf"}


def _pet_species(character: dict[str, Any], rig: dict[str, Any]) -> str:
    species = _key(rig.get("species"))
    if species:
        return _PET_WORDS.get(species, "")
    kind = _key(character.get("kind") or rig.get("kind"))
    if kind in _PET_WORDS:
        return _PET_WORDS[kind]
    text = f"{character.get('name', '')} {character.get('design', '')}".lower()
    found = re.search(r"\b(" + "|".join(_PET_WORDS) + r")\b", text)
    return _PET_WORDS[found.group(1)] if found else ""


def character_kind(character: dict[str, Any]) -> str:
    """Return human, pet, or custom. Characters without a rig stay custom unless clearly humanoid."""
    rig = character.get("rig") if isinstance(character.get("rig"), dict) else {}
    kind = _key(character.get("kind") or rig.get("kind"))
    if kind in {"human", "custom"}:
        return kind
    if kind in _HUMAN_KINDS:
        return "human"
    if kind in _PET_WORDS or kind in {"pet", "animal", "creature", "beast"}:
        return "pet" if _pet_species(character, rig) else "custom"
    if kind:
        return "custom"
    if rig:
        if rig.get("species") or rig.get("fur"):
            return "pet" if _pet_species(character, rig) else "custom"
        return "human"
    text = f"{character.get('name', '')} {character.get('design', '')}".lower()
    if _pet_species(character, rig):
        return "pet"
    if re.search(r"\b(man|woman|girl|boy|person|human|child|kid|king|queen|wizard|knight|student|teacher|doctor|worker|chef|baker|farmer|grandfather|grandmother|mother|father|scientist|engineer|detective|warrior|prince|princess)\b", text):
        return "human"
    return "custom"


def normalize_rig(character: dict[str, Any], visual_language: str = "cartoon_world") -> dict[str, Any] | None:
    """Build a valid ComicRig spec for a human or pet character, or None for custom characters."""
    kind = character_kind(character)
    if kind == "custom":
        return None
    rig = character.get("rig") if isinstance(character.get("rig"), dict) else {}
    seed = _seed(f"{character.get('face_seed') or ''}:{character.get('id') or character.get('name') or 'character'}")
    vary = random.Random(seed)

    if kind == "pet":
        species = _pet_species(character, rig)
        return {
            "species": species,
            "fur": _hex(rig.get("fur"), "#c98a4b"),
            "belly": _hex(rig.get("belly"), "#f5dfb8"),
            "collar": _hex(rig.get("collar"), "#e11d48"),
        }

    face_default, render_style = LANGUAGE_RIG_STYLE.get(visual_language, ("round_cartoon", "cel_ink"))
    raw_dna = rig.get("dna") if isinstance(rig.get("dna"), dict) else {}
    dna: dict[str, Any] = {}
    for name, (lo, hi) in DNA_RANGES.items():
        if name in raw_dna and raw_dna[name] is not None:
            dna[name] = _num(raw_dna[name], lo, hi, (lo + hi) / 2)
        elif name != "wrinkles" and character.get("face_seed"):
            mid, span = (lo + hi) / 2, (hi - lo) * 0.3
            dna[name] = round(vary.uniform(mid - span, mid + span), 3)
    for name, allowed in (
        ("eyeShape", EYE_SHAPES), ("noseShape", NOSE_SHAPES), ("mustache", MUSTACHES),
        ("beard", BEARDS), ("glasses", GLASSES), ("hat", HATS),
    ):
        value = raw_dna.get(name, rig.get(name))
        if name == "glasses" and value is True:
            value = "round"
        if _key(value) in allowed:
            dna[name] = _key(value)
        elif name in {"eyeShape", "noseShape"} and character.get("face_seed"):
            dna[name] = vary.choice(allowed)
    hat_color = raw_dna.get("hatColor", rig.get("hatColor"))
    if hat_color:
        dna["hatColor"] = _hex(hat_color, "#facc15" if dna.get("hat") == "crown" else "#ffffff")
    if raw_dna.get("freckles") is True:
        dna["freckles"] = True
    dna["renderStyle"] = render_style

    spec: dict[str, Any] = {
        "faceStyle": _choice(rig.get("faceStyle"), FACE_STYLES, face_default),
        "skin": _hex(rig.get("skin"), _SKINS[seed % len(_SKINS)]),
        "hair": _hex(rig.get("hair"), _HAIRS[(seed >> 3) % len(_HAIRS)]),
        "hairStyle": _choice(rig.get("hairStyle"), HAIR_STYLES, HAIR_STYLES[(seed >> 6) % (len(HAIR_STYLES) - 1)]),
        "iris": _hex(rig.get("iris"), vary.choice(_IRISES)),
        "outfit": _choice(rig.get("outfit"), OUTFITS, "tshirt"),
        "shirt": _hex(rig.get("shirt"), _SHIRTS[(seed >> 9) % len(_SHIRTS)]),
        "accent": _hex(rig.get("accent"), "#facc15"),
        "pants": _hex(rig.get("pants"), _PANTS[(seed >> 12) % len(_PANTS)]),
        "shoe": _hex(rig.get("shoe"), "#3a2e2a"),
        "build": _num(rig.get("build"), 0.8, 1.25, 1.0),
        "dna": dna,
    }
    if rig.get("cape"):
        cape = _hex(rig.get("cape"), "")
        if cape:
            spec["cape"] = cape
    return spec


def build_rig_function(fn_name: str, character: dict[str, Any], visual_language: str) -> str | None:
    """Deterministic drawChar_<id> wrapper around ComicRig."""
    spec = normalize_rig(character, visual_language)
    if spec is None:
        return None
    kind = character_kind(character)
    rig = character.get("rig") if isinstance(character.get("rig"), dict) else {}
    height = _num(rig.get("height"), 0.6, 1.3, 1.0)
    call = "drawPet" if kind == "pet" else "drawCharacter"
    spec_json = json.dumps(spec, ensure_ascii=True, separators=(",", ":"))
    name = re.sub(r"[^\w .'-]", "", str(character.get("name") or character.get("id") or ""))[:60]
    return (
        f"// {name}: ComicRig {kind} rig. (x, y) is the feet; pass acting {{ t, scale, facing, pose, expr, speaking }}.\n"
        f"function {fn_name}(g, x, y, acting = {{}}) {{\n"
        f"  const spec = {spec_json};\n"
        f"  const a = Object.assign({{}}, acting || {{}});\n"
        f"  a.scale = (Number.isFinite(a.scale) ? a.scale : 1) * {height};\n"
        f"  ComicRig.{call}(g, x, y, spec, a);\n"
        f"}}"
    )


def normalize_acting(raw: Any, character_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Normalize per-scene character acting keyed by character id."""
    if isinstance(raw, list):
        raw = {str(item.get("id") or item.get("character") or ""): item for item in raw if isinstance(item, dict)}
    if not isinstance(raw, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for cid in character_ids:
        item = raw.get(cid)
        if not isinstance(item, dict):
            continue
        start = item.get("start") if isinstance(item.get("start"), dict) else item
        end = item.get("end") if isinstance(item.get("end"), dict) else {}
        start_pose = normalize_pose(start.get("pose"))
        start_expr = normalize_expr(start.get("expr"))
        entry: dict[str, Any] = {
            "start": {"pose": start_pose, "expr": start_expr},
            "end": {
                "pose": normalize_pose(end.get("pose"), start_pose),
                "expr": normalize_expr(end.get("expr"), start_expr),
            },
        }
        facing = _key(item.get("facing"))
        if facing in {"left", "right"}:
            entry["facing"] = facing
        elif item.get("facing") in (-1, 1) and not isinstance(item.get("facing"), bool):
            entry["facing"] = "left" if item["facing"] == -1 else "right"
        prop = str(item.get("holds") or "").strip()
        if prop and prop.lower() not in {"none", "null"}:
            entry["holds"] = prop[:80]
        out[cid] = entry
    return out


def planner_rig_guide(visual_language: str) -> str:
    face_default, render_style = LANGUAGE_RIG_STYLE.get(visual_language, ("round_cartoon", "cel_ink"))
    return (
        "CHARACTER RIG CONTRACT (use only when this film needs a person or creature; otherwise keep `characters`: [] and skip this contract. Characters are rendered by the built-in ComicRig engine):\n"
        "   - Set each character's `kind`: `human` for any person or humanoid (adults, kids, kings, wizards, elves), "
        "`pet` for a dog, cat, fox, or wolf, and `custom` ONLY for creatures or objects the rig cannot draw (dragons, birds, fish, robots, talking objects).\n"
        "   - For `human`, fill `rig` with exact values from these lists and real `#rrggbb` colors:\n"
        f"     faceStyle: {'|'.join(FACE_STYLES)} (default for this film: {face_default}; line style {render_style} is applied automatically)\n"
        f"     hairStyle: {'|'.join(HAIR_STYLES)}\n"
        f"     outfit: {'|'.join(OUTFITS)}\n"
        f"     dna.eyeShape: {'|'.join(EYE_SHAPES)}; dna.noseShape: {'|'.join(NOSE_SHAPES)}\n"
        f"     dna.mustache: {'|'.join(MUSTACHES)}; dna.beard: {'|'.join(BEARDS)}; dna.glasses: {'|'.join(GLASSES)}\n"
        f"     dna.hat: {'|'.join(HATS)} (with dna.hatColor)\n"
        "     dna ranges: " + ", ".join(f"{k} {lo}..{hi}" for k, (lo, hi) in DNA_RANGES.items()) + "\n"
        "     build 0.8..1.25 (body width), height 0.6..1.3 (use ~0.75 for a child), optional cape color.\n"
        f"   - For `pet`, fill `rig` with species ({'|'.join(PET_SPECIES)}), fur, belly, collar.\n"
        "   - Invent a fresh face for every character from who they are in this story: age, background, role, and personality. "
        "Choose your own dna values, eye and nose shapes, skin, and hair each time. "
        "Give every character a clearly different silhouette, hair, outfit, and color set.\n"
        "   - For every scene with characters, fill `character_acting` for each one with `start` and `end` pose/expr "
        "(end is reached on the trigger word), `facing` (left|right; characters usually face each other or the action), "
        "and optional `holds` naming a physical object in the hand (use a prop `id` when it is one of the declared props).\n"
        "   - When the same character continues into the next shot, start that shot from the previous shot's `end` pose and expr.\n"
        f"     pose: {'|'.join(POSES)}\n"
        "     Actions: `pick_up` bends down and lifts the object in `holds`; `put_down` sets it on the ground; "
        "`carry` holds it with both hands; `give` offers it; `throw` throws it; `use_phone` looks at it in hand; "
        "`sit` sits on a stool; `sit_floor`, `kneel`, and `crouch` lower the body; `work` is typing, writing, or cooking. "
        "Use `pick_up`, `put_down`, `jump`, and `throw` as the `end` pose.\n"
        f"     expr: {'|'.join(EXPRS)}\n"
    )


def rig_runtime_reference() -> str:
    return (
        "6. ComicRig (shared character engine — auto-blink, gaze, lip-sync, grounded feet):\n"
        "   - ComicRig.drawCharacter(g, x, y, spec, acting) — origin `(x, y)` is the soles of the feet; ~460px tall at scale 1.\n"
        "   - acting: `{ t, scale, facing: 1|-1, pose, expr, speaking, lookX, lookY, lean, headTilt, crouch, jumpY, squash, showShadow, drawHandProp }`.\n"
        "     `t` is seconds and drives breathing, blinking, and walking. `speaking: true` moves the mouth in sync with the spoken words. `facing: 1` faces right, `-1` faces left.\n"
        "     `lean` and `headTilt` are radians (-0.3..0.3); `lookX`/`lookY` are -1..1; `crouch` 0..48; `jumpY` in px.\n"
        "     `drawHandProp(g)` draws an upright object held in the hand with (0, 0) at the palm. With `pick_up` and `put_down` the rig moves that object between the ground and the hand.\n"
        "     `sit` draws a stool; pass `seat: '#hex'` to recolor it or `seat: false` when the shot draws its own chair.\n"
        f"   - pose: {'|'.join(POSES)}\n"
        f"   - expr: {'|'.join(EXPRS)}\n"
        "   - ComicRig.act(t, dur, { setup: {...}, antic: { u, ... }, action: { u, ... }, settle: { u, ... } }) -> blended acting state; "
        "`u` is 0..1 shot progress. Add `scale` and `showShadow` to the result before drawing.\n"
        "   - ComicRig.drawPet(g, x, y, { species: 'dog'|'cat'|'fox'|'wolf', fur, belly, collar }, acting)\n"
        "   - ComicRig.speedLines(g, cx, cy, R, t) | ComicRig.radialBurst(g, cx, cy, R, opts) — comic impact backdrops only."
    )


def speech_track(scene: dict[str, Any]) -> list[list[Any]]:
    """Return shot-local [start, end, word] timings for lip sync."""
    duration = max(0.2, (int(scene.get("end_frame", 0)) - int(scene.get("start_frame", 0))) / 30)
    raw = scene.get("speech_words")
    if isinstance(raw, list) and raw:
        track = []
        for item in raw[:80]:
            if isinstance(item, (list, tuple)) and len(item) == 3 and all(isinstance(v, (int, float)) for v in item[:2]):
                track.append([round(float(item[0]), 2), round(float(item[1]), 2), str(item[2])[:24]])
        if track:
            return track
    words = str(scene.get("narration_beat") or "").split()[:80]
    if not words:
        return []
    weights = [max(2, len(w)) + (3 if w[-1] in ",.;:!?" else 0) for w in words]
    total = sum(weights)
    cursor, track = 0.0, []
    for word, weight in zip(words, weights):
        span = duration * 0.94 * weight / total
        spoken = span * (max(2, len(word)) / weight)
        track.append([round(cursor, 2), round(cursor + spoken * 0.92, 2), word[:24]])
        cursor += span
    return track
