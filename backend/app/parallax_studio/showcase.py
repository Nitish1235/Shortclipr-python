"""Render the public 2.5D showcase media with the Parallax Studio engine.

Run from backend/:
    python -m app.parallax_studio.showcase ../public/parallax-showcase
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from .compiler import compile_film, seed_for
from .previews import FORMATS, LOOK_PALETTES, _person, _prop
from .schema import validate_choreography, validate_story

HERE = Path(__file__).resolve().parent
RENDER = HERE / "runtime" / "render.mjs"
MODULES = HERE.parent.parent / "drawn_by_code" / "node_modules"
LINE = "Here is how this scene looks when the camera moves."

LOOK_SCENES = {
    "storybook": {
        "set": ("meadow", "sunset", "leaves"),
        "cast": [_person("ivy", age="child", hair_style="ponytail", outfit="dress", shirt="#e07a5f", skin="#eab48f", hair="#7a3e22"),
                 {"id": "bun", "name": "Bun", "kind": "animal", "species": "rabbit", "shirt": "#f3e6d8"}],
        "props": [_prop("tree", "tree", "#5f9a62", "#f2cc8f"), _prop("basket", "basket", "#b9854e", "#e07a5f")],
        "blocking": [("ivy", "left"), ("basket", "center"), ("bun", "right"), ("tree", "far_right")],
        "events": [("ivy", "pose", "wave"), ("ivy", "feel", "happy"), ("bun", "feel", "excited")],
        "effect": ("hearts", "bun"),
    },
    "bold_comic": {
        "set": ("city", "day", "clear"),
        "cast": [_person("max", hair_style="spiky", outfit="jacket", shirt="#ee4266", skin="#c98d64", hair="#1c1c24"),
                 {"id": "bot", "name": "Bot", "kind": "robot", "shirt": "#2a6fdb"}],
        "props": [_prop("bolt", "lightning", "#ffd23f", "#ee4266")],
        "blocking": [("max", "left"), ("bolt", "center"), ("bot", "right")],
        "events": [("max", "pose", "point"), ("max", "feel", "determined"), ("bot", "pose", "surprised"), ("bot", "feel", "surprised")],
        "effect": ("impact", "bolt"),
    },
    "flat_modern": {
        "set": ("office", "day", "clear"),
        "cast": [_person("noor", hair_style="afro", outfit="sweater", shirt="#4361ee", skin="#7d4e33", hair="#1c1c24")],
        "props": [_prop("chart", "chart", "#4cc9f0", "#f72585"), _prop("plant", "plant", "#4f9a55", "#f72585")],
        "blocking": [("noor", "left"), ("chart", "center"), ("plant", "right")],
        "events": [("noor", "pose", "present"), ("noor", "feel", "proud")],
        "effect": ("sparkle", "chart"),
    },
    "paper_cut": {
        "set": ("beach", "dawn", "wind"),
        "cast": [_person("kai", outfit="overalls", accessory="hat", shirt="#7a9e7e", skin="#a86e4a", hair="#2a1c16")],
        "props": [_prop("boat", "boat", "#c97b63", "#e9c46a"), _prop("anchor", "anchor", "#5b6b7a", "#e9c46a")],
        "blocking": [("anchor", "left"), ("kai", "center"), ("boat", "right")],
        "events": [("kai", "pose", "point"), ("kai", "feel", "excited")],
        "effect": None,
    },
    "noir": {
        "set": ("city", "night", "rain"),
        "cast": [_person("rex", outfit="jacket", accessory="hat", shirt="#3a3d4d", skin="#c98d64", hair="#1c1c24")],
        "props": [_prop("lamp", "lamp", "#6b7085", "#c9a227"), _prop("letter", "letter", "#e8dcc0", "#c9a227")],
        "blocking": [("rex", "left"), ("letter", "center"), ("lamp", "right")],
        "events": [("rex", "pose", "look_around"), ("rex", "feel", "worried"), ("lamp", "glow", "")],
        "effect": ("question", "rex"),
    },
    "stickman": {
        "set": ("classroom", "day", "clear"),
        "cast": [_person("pip", hair_style="curly", shirt="#e85d4a"), _person("dot", hair_style="bun", shirt="#2a6fdb")],
        "props": [_prop("bulb", "lightbulb", "#ffd23f", "#e85d4a")],
        "blocking": [("pip", "left"), ("bulb", "center"), ("dot", "right")],
        "events": [("pip", "pose", "think"), ("pip", "feel", "confused"), ("dot", "pose", "cheer"), ("dot", "feel", "happy"), ("bulb", "glow", "")],
        "effect": ("idea", "pip"),
    },
}


def build(name: str, fmt: str, sc: dict, *, duration: float = 4, move: str = "hold", size: str = "full",
          aspect: str = "16:9", scale: float = 0.5, extra: list | None = None) -> dict:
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
    story, _ = validate_story(raw, concept, duration)
    story["beats"][0]["role"] = "setup"
    events = [{"at": "Here", "actor": a, "do": d, "value": v} for a, d, v in sc["events"]]
    if sc["effect"]:
        events.append({"at": "how", "do": "effect", "value": sc["effect"][0], "target": sc["effect"][1]})
    events += extra or []
    choreo, issues = validate_choreography({"beats": [{
        "blocking": [{"id": b[0], "mark": b[1], **({"on": b[2]} if len(b) > 2 else {})} for b in sc["blocking"]],
        "shots": [{"size": size, "focus": "all", "move": move, "angle": "eye"}],
        "events": events,
    }]}, story)
    if issues:
        raise ValueError(f"{name}: {issues}")
    words = LINE.split()
    step = (duration - 0.4) / len(words)
    stamps = [{"word": w.strip("."), "start": 0.1 + i * step, "end": 0.1 + (i + 0.9) * step} for i, w in enumerate(words)]
    film = compile_film(story, choreo, stamps, duration, aspect, seed_for(f"showcase:{name}"), {"captions": False, "sound": False})
    # Frame showcase scenes a little tighter than the default wide shot.
    for shot in film["shots"]:
        if shot["focus"] == "all":
            for key in ("from", "to"):
                cam = shot["camera"][key]
                cam["zoom"] = round(cam["zoom"] * 1.12, 3)
                cam["y"] -= 70
    film["width"] = int(film["width"] * scale) // 2 * 2
    film["height"] = int(film["height"] * scale) // 2 * 2
    film["world"] = {**film["world"], "base": film["world"]["base"] * scale, "anchorY": film["world"]["anchorY"] * scale}
    return film


def render(film: dict, out: Path, still: float | None = None) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "film.json"
        path.write_text(json.dumps(film))
        cmd = ["node", str(RENDER), str(path), "--modules", str(MODULES)]
        if still is None:
            raw = Path(tmp) / "raw.mp4"
            subprocess.run([*cmd, "--out", str(raw)], check=True, stdout=subprocess.DEVNULL)
            # Crossfade the tail into the opening so the clip loops without a jump.
            fade, length = 1.0, film["duration"]
            graph = (f"[0:v]fps=30,split[a][b];[a]trim=start={fade},setpts=PTS-STARTPTS[body];"
                     f"[b]trim=end={fade},setpts=PTS-STARTPTS[head];"
                     f"[body][head]xfade=transition=fade:duration={fade}:offset={length - 2 * fade}[v]")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-filter_complex", graph, "-map", "[v]",
                            "-c:v", "libx264", "-preset", "slow", "-crf", "29",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(out)], check=True)
        else:
            subprocess.run([*cmd, "--stills", str(still), "--out", tmp], check=True)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(Path(tmp) / "s_000.png"), "-q:v", "3", str(out)], check=True)


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for fmt, sc in FORMATS.items():
        render(build(fmt, fmt, sc), out / f"format-{fmt}.jpg", 1.2)
    for look, sc in LOOK_SCENES.items():
        scene = {**sc, "look": look, "palette": LOOK_PALETTES[look]}
        render(build(f"look-{look}", "story", scene), out / f"look-{look.replace('_', '-')}.jpg", 1.2)

    hero = FORMATS["story"]
    film = build("hero", "story", hero, duration=7, scale=2 / 3,
                 move="orbit", size="wide",
                 extra=[{"at": "when", "actor": "maya", "do": "pose", "value": "cheer"},
                        {"at": "when", "actor": "maya", "do": "feel", "value": "excited"},
                        {"at": "camera", "do": "effect", "value": "sparkle", "target": "chest"}])
    cam = film["shots"][0]["camera"]
    cam["from"]["x"], cam["to"]["x"] = -220.0, 220.0
    render(film, out / "hero.mp4")
    render(film, out / "hero.jpg", 1.0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
