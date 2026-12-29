"""Sample scenes for the Parallax Studio format and look pickers.

Each scene is compiled by the same engine that builds real films. The browser
draws it with the engine's own runtime, so every picker image is a real frame.
"""
from __future__ import annotations

import random
from functools import lru_cache

from . import VOCAB, palette
from .compiler import build_sticks, compile_film, seed_for
from .schema import validate_choreography, validate_story

DURATION = 4
AT = 1.5
LINE = "Here is how this scene looks."
SCALE = 0.25


def _preset_colors(name: str) -> dict[str, str]:
    preset = palette.system(name)
    return {k: preset[k] for k in palette.KEYS}


def _person(cid, **kw):
    return {"id": cid, "name": cid.title(), "kind": "human", "age": "adult", "build": "average", "hair_style": "short",
            "outfit": "tshirt", "accessory": "none", **kw}


def _prop(pid, kind, color, accent):
    return {"id": pid, "name": kind, "kind": kind, "color": color, "accent": accent}


FORMATS = {
    "story": {
        "look": "storybook",
        "palette": ("#3d6fd8", "#f2a93b", "#4fb39a"),
        "set": ("forest", "sunset", "fireflies"),
        "cast": [_person("maya", age="child", hair_style="braids", outfit="overalls", shirt="#e05a4a", skin="#c98d64", hair="#2a1c16"),
                 {"id": "fox", "name": "Fox", "kind": "animal", "species": "fox", "shirt": "#e07a3a"}],
        "props": [_prop("chest", "chest", "#8a5a3a", "#f2c14e")],
        "blocking": [("maya", "left"), ("chest", "center"), ("fox", "right")],
        "events": [("maya", "pose", "surprised"), ("maya", "feel", "surprised"), ("fox", "feel", "happy"), ("chest", "glow", "")],
        "effect": ("sparkle", "chest"),
    },
    "explainer": {
        "look": "flat_modern",
        "palette": ("#4361ee", "#4cc9f0", "#f72585"),
        "set": ("lab", "day", "clear"),
        "cast": [_person("ada", hair_style="bun", outfit="labcoat", accessory="glasses", shirt="#4361ee", skin="#eab48f", hair="#4a2e1e")],
        "props": [_prop("atom", "atom", "#4cc9f0", "#f72585"), _prop("desk", "desk", "#c9a27a", "#4361ee"),
                  _prop("scope", "microscope", "#5a6a8a", "#4cc9f0")],
        "blocking": [("ada", "left"), ("atom", "center"), ("desk", "right"), ("scope", "right", "desk")],
        "events": [("ada", "pose", "point"), ("ada", "feel", "excited"), ("atom", "glow", "")],
        "effect": ("idea", "ada"),
    },
    "history": {
        "look": "paper_cut",
        "palette": ("#9c4a3c", "#d9a441", "#5b7a6a"),
        "set": ("castle", "dawn", "dust"),
        "cast": [_person("queen", hair_style="long", outfit="robe", accessory="crown", shirt="#7a2e4a", skin="#a86e4a", hair="#1c1c24"),
                 _person("knight", outfit="armor", accessory="helmet", build="broad", shirt="#5b7a6a", skin="#f6d2b8")],
        "props": [_prop("flag", "flag", "#9c4a3c", "#d9a441")],
        "blocking": [("queen", "left"), ("flag", "center"), ("knight", "right")],
        "events": [("queen", "pose", "present"), ("queen", "feel", "determined"), ("knight", "feel", "proud")],
        "effect": None,
    },
    "motivation": {
        "look": "bold_comic",
        "palette": ("#ee4266", "#ffd23f", "#3bceac"),
        "set": ("mountains", "dawn", "wind"),
        "cast": [_person("leo", age="teen", hair_style="curly", outfit="hoodie", accessory="headband", shirt="#ee4266", skin="#7d4e33", hair="#1c1c24")],
        "props": [_prop("ladder", "ladder", "#c98a4a", "#ffd23f"), _prop("star", "star", "#ffd23f", "#ee4266")],
        "blocking": [("leo", "left"), ("star", "center"), ("ladder", "right")],
        "events": [("leo", "pose", "cheer"), ("leo", "feel", "proud"), ("star", "glow", "")],
        "effect": ("burst", "star"),
    },
    "promo": {
        "look": "flat_modern",
        "palette": ("#7c6cf0", "#ff9f1c", "#2ec4b6"),
        "set": ("shop", "day", "sparkles"),
        "cast": [_person("zoe", hair_style="bob", outfit="jacket", shirt="#2ec4b6", skin="#eab48f", hair="#b8482e")],
        "props": [_prop("counter", "counter", "#7c6cf0", "#ff9f1c"), _prop("gift", "gift", "#ff9f1c", "#7c6cf0")],
        "blocking": [("zoe", "left"), ("counter", "right"), ("gift", "right", "counter")],
        "events": [("zoe", "pose", "present"), ("zoe", "feel", "happy"), ("gift", "glow", "")],
        "effect": ("confetti", "gift"),
    },
}

# Formats built from composition blocks, apart from FORMATS which the public showcase ships.
COMPOSED_FORMATS = {
    "transformation": {
        "look": "vivid_ink", "palette": ("#6fa8dc", "#ff5a36", "#3a5794"), "set": ("bedroom", "sunset", "clear"),
        "cast": [_person("kai", age="teen", hair_style="spiky", outfit="tshirt", skin="#f6d2b8", hair="#1c1c24")],
        "props": [_prop("dumbbell", "dumbbell", "#6a7280", "#ff5a36"), _prop("clock", "clock", "#6fa8dc", "#ffae5c")],
        "blocking": [("kai", "center"), ("dumbbell", "right"), ("clock", "left")],
        "events": [("kai", "pose", "hands_on_hips"), ("kai", "feel", "determined")], "effect": None,
        "composition": {"colors": _preset_colors("dusk_ember"), "progression": {"target": "kai", "kind": "build"},
                        "tracker": {"label": "Day", "start": 1, "max": 100}},
        "stage": {"progress": 0.7, "count": 62, "focus": {"target": "kai", "region": "arm", "style": "xray"}},
    },
    "what_if": {
        "look": "bold_comic", "palette": ("#3d7bff", "#ffcf33", "#8a5a34"), "set": ("meadow", "day", "clear"),
        "cast": [_person("ren", outfit="overalls", skin="#c98d64")],
        "props": [_prop("hammer", "hammer", "#8a5a3a", "#ffcf33"), _prop("crate", "crate", "#b07a4a", "#ffcf33")],
        "blocking": [("ren", "left"), ("crate", "right"), ("hammer", "center")],
        "events": [("ren", "pose", "work"), ("ren", "feel", "determined")], "effect": None,
        "composition": {"colors": _preset_colors("earth_cobalt"), "world": {"kind": "section", "material": "earth", "chambers": [{"id": "bunker", "kind": "room"}]}},
        "stage": {"place": "bunker"},
    },
    "comparison": {
        "look": "flat_modern", "palette": ("#ff5a4a", "#ffd23f", "#3d8bff"), "set": ("city", "day", "clear"),
        "cast": [_person("ana", hair_style="bob", outfit="jacket")],
        "props": [_prop("plant", "plant", "#4f9a55", "#ffd23f")],
        "blocking": [("ana", "left"), ("plant", "right")],
        "events": [("ana", "pose", "point"), ("ana", "feel", "happy")], "effect": None,
        "composition": {"colors": _preset_colors("citrus_ink"), "layout": "split",
                        "panes": [{"tag": "Sun", "color": "#ff6a3d"}, {"tag": "Rain", "color": "#3d8bff", "weather": "rain"}]},
        "stage": {"panes": [{"state": "strong", "caption": "Grows"}, {"state": "weak", "caption": "Wilts"}]},
    },
    "how_it_works": {
        "look": "flat_modern", "palette": ("#ffb020", "#ff3d8b", "#2a2350"), "set": ("factory", "day", "clear"),
        "cast": [_person("ivi", outfit="jacket", accessory="cap", skin="#c98d64")],
        "props": [_prop("turbine", "robot_arm", "#ffb020", "#ff3d8b")],
        "blocking": [("ivi", "left"), ("turbine", "right")],
        "events": [("ivi", "pose", "present"), ("turbine", "activate", "")], "effect": None,
        "composition": {"colors": _preset_colors("neon_grid"), "lighting": "soft", "tags": [{"id": "turbine", "text": "Arm"}]},
        "stage": {"focus": {"target": "turbine", "style": "outline"}},
    },
    "parallel": {
        "look": "stickman", "palette": ("#38a3ff", "#ff6b4a", "#1f2a4d"), "set": ("village", "night", "fireflies"),
        "cast": [_person("mo", outfit="dress", accessory="scarf"), _person("ji", outfit="jacket", accessory="cap")],
        "props": [_prop("lamp", "lamp", "#ffb347", "#ff6b4a")],
        "blocking": [("mo", "left"), ("ji", "left"), ("lamp", "right")],
        "events": [("mo", "pose", "wave"), ("ji", "pose", "point")], "effect": None, "stick": "bean",
        "composition": {"colors": _preset_colors("midnight_gold"), "layout": "lanes", "lanes": {"mo": "top", "ji": "bottom", "lamp": "top"}},
        "stage": {},
    },
}
PREVIEW_FORMATS = {**FORMATS, **COMPOSED_FORMATS}

LOOK_PALETTES = {
    "storybook": ("#e07a5f", "#f2cc8f", "#81b29a"),
    "bold_comic": ("#ee4266", "#ffd23f", "#2a6fdb"),
    "flat_modern": ("#4361ee", "#4cc9f0", "#f72585"),
    "paper_cut": ("#c97b63", "#e9c46a", "#7a9e7e"),
    "noir": ("#3a3d4d", "#c9a227", "#6b7085"),
    "stickman": ("#e85d4a", "#ffd23f", "#2a1f2d"),
}


COMPOSED_LOOKS = {"vivid_ink": ("#3d8bff", "#ff5a36", "#3a5794")}


def _look_scene(look: str) -> dict:
    colors = LOOK_PALETTES.get(look) or COMPOSED_LOOKS[look]
    primary, accent, secondary = colors
    return {
        "look": look,
        "palette": colors,
        "set": ("village", "day", "clear"),
        "cast": [_person("sam", hair_style="wavy", outfit="jacket", shirt=primary, accent=accent, skin="#c98d64", hair="#2a1c16")],
        "props": [_prop("sign", "sign", secondary, accent), _prop("plant", "plant", "#4f9a55", accent)],
        "blocking": [("sam", "left"), ("plant", "center"), ("sign", "right")],
        "events": [("sam", "pose", "wave"), ("sam", "feel", "happy")],
        "effect": None,
    }


def build_preview(name: str, fmt: str, sc: dict) -> dict:
    primary, accent, secondary = sc["palette"]
    kind, time, weather = sc["set"]
    concept = {"format": fmt, "look": sc["look"], "title": name, "logline": "", "motif": ""}
    raw = {
        "title": name, "palette": {"primary": primary, "accent": accent, "secondary": secondary}, "music": "warm",
        "motif": {"prop": sc["props"][0]["id"], "meaning": ""},
        "cast": sc["cast"], "props": sc["props"],
        "sets": [{"id": "stage", "kind": kind, "time": time, "weather": weather, "tint": primary}],
        "beats": [{"role": "setup", "narration": LINE, "set": "stage", "cast": [c["id"] for c in sc["cast"]],
                   "props": [p["id"] for p in sc["props"]], "speaker": None, "intent": ""}],
    }
    if sc.get("composition"):
        raw["composition"] = sc["composition"]
        raw["beats"][0]["stage"] = sc.get("stage") or {}
    if sc.get("stick"):
        raw["stick_style"] = sc["stick"]
    story, _ = validate_story(raw, concept, DURATION)
    story["beats"][0]["role"] = "setup"
    events = [{"at": "Here", "actor": a, "do": d, "value": v} for a, d, v in sc["events"]]
    if sc["effect"]:
        events.append({"at": "how", "do": "effect", "value": sc["effect"][0], "target": sc["effect"][1]})
    choreo, issues = validate_choreography({"beats": [{
        "blocking": [{"id": b[0], "mark": b[1], **({"on": b[2]} if len(b) > 2 else {})} for b in sc["blocking"]],
        "shots": [{"size": "full", "focus": "all", "move": "hold", "angle": "eye"}],
        "events": events,
    }]}, story)
    if issues:
        raise ValueError(f"{name} preview: {issues}")
    stamps = [{"word": w.strip("."), "start": 0.1 + i * 0.6, "end": 0.6 + i * 0.6} for i, w in enumerate(LINE.split())]
    seed = seed_for(f"preview:{name}")
    film = compile_film(story, choreo, stamps, DURATION, "16:9", seed, {"captions": False, "sound": False})
    # Format scenes can be redrawn in any look, including stickman.
    if sc["look"] != "stickman":
        build_sticks(story, film["cast"], random.Random(seed ^ 0x5EED))
    film.pop("sound")
    film.pop("checks")
    film["width"] = int(film["width"] * SCALE)
    film["height"] = int(film["height"] * SCALE)
    film["world"] = {**film["world"], "base": film["world"]["base"] * SCALE, "anchorY": film["world"]["anchorY"] * SCALE}
    return film


@lru_cache(maxsize=1)
def preview_payload() -> dict:
    return {
        "at": AT,
        "vocabulary": {"looks": VOCAB["looks"], "sets": VOCAB["sets"]},
        "formats": {fmt: build_preview(fmt, fmt, PREVIEW_FORMATS[fmt]) for fmt in VOCAB["formats"]},
        "looks": {look: build_preview("look", "story", _look_scene(look)) for look in VOCAB["looks"]},
    }
