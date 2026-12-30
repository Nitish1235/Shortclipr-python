"""A small rule book for camera, motion and colour.

The rules live in vocabulary.json. The choreographer prompt shows them to the
model, and the compiler applies the few that are cheap to enforce.
"""
from __future__ import annotations

import colorsys

from . import VOCAB

RULES = VOCAB["rules"]
ROLES = RULES["roles"]
TECHNIQUES = VOCAB.get("visual_techniques", {})
RARE = {"snap_zoom": 2, "dutch": 1}


def technique_info(key: str | None) -> dict:
    """Return the construction spec for a visual technique key."""
    return TECHNIQUES.get(key or "") or TECHNIQUES.get("cinematic_illustrated") or {}


def default_technique(fmt: str, look: str) -> str:
    """Choose a compatible visual technique from format and look when none is given."""
    candidates = []
    if fmt == "how_it_works":
        candidates.append("exploded_view")
    elif fmt == "what_if":
        candidates.append("cross_section")
    elif fmt == "comparison":
        candidates.append("comic_panel" if look in ("bold_comic", "vivid_ink", "stickman") else "motion_poster")
    elif fmt == "parallel":
        candidates.append("multiplane_depth")
    if look == "paper_cut":
        candidates.append("layered_paper_cutout")
    elif look == "noir":
        candidates.append("silhouette_theatre")
    elif look in ("bold_comic", "stickman"):
        candidates.append("comic_panel")
    elif look == "flat_modern":
        candidates.append("isometric")
    candidates.append("cinematic_illustrated")
    for key in candidates:
        spec = TECHNIQUES.get(key) or {}
        compat = spec.get("compatible_looks") or []
        if not compat or look in compat:
            return key
    for key, spec in TECHNIQUES.items():
        if look in (spec.get("compatible_looks") or []):
            return key
    return "cinematic_illustrated"


def technique_prompt_text() -> str:
    rows = [
        f"- {k}: {v['label']} — {v['construction']} (layers: {v['layer_count']}, depth: {v['camera_depth']}, motion: {v['motion_style']})"
        for k, v in TECHNIQUES.items()
    ]
    return "\n".join(rows)


def role_rule(role: str) -> dict:
    return ROLES.get(role) or ROLES["rising"]


def prompt_text() -> str:
    rows = [f"- {r}: usually {v['size']}, or a neighbouring size; {' or '.join(v['moves'])}, {v['angle']} angle. {v['why'].capitalize()}." for r, v in ROLES.items()]
    out = ["WHEN TO USE WHAT", *rows]
    for name in ("camera", "motion", "graphics"):
        out += [f"{name.capitalize()}:", *(f"- {x}" for x in RULES[name])]
    return "\n".join(out)


class RuleBook:
    """Per-film state for the enforced rules."""

    def __init__(self, fmt: str = "") -> None:
        self.used: dict[str, int] = {}
        self.last_move: str | None = None
        pacing = VOCAB["formats"].get(fmt, {}).get("pacing") or {}
        self.rare = {**RARE, "snap_zoom": pacing.get("snap_zooms", RARE["snap_zoom"])}

    def _allow(self, key: str) -> bool:
        n = self.used.get(key, 0)
        if n >= self.rare[key]:
            return False
        self.used[key] = n + 1
        return True

    def camera(self, shot: dict, role: str, moving: bool, emotion: str | None, labelled: bool) -> list[str]:
        """Adjust a shot's move and angle in place; return what changed."""
        notes: list[str] = []
        rule = role_rule(role)
        move = shot["move"]
        if moving and move in ("drift", "hold", "pan_left", "pan_right"):
            move = "follow"
        elif labelled and move in ("snap_zoom", "orbit", "pan_left", "pan_right"):
            move = "hold"
        if move == "snap_zoom" and self.used.get(move, 0) >= self.rare[move]:
            move = "push_in"
        if move == "hold" and self.last_move == "hold" and not labelled:
            move = "drift"
        if move == self.last_move and move not in ("follow", "hold"):
            options = [m for m in rule["moves"] if m != move and m != "follow" and (m not in RARE or self.used.get(m, 0) < self.rare[m])]
            move = options[0] if options else ("drift" if move != "drift" else "push_in")
        if move in RARE:
            self._allow(move)
        if move != shot["move"]:
            notes.append(f"camera {shot['move']} -> {move}")
            shot["move"] = move
        self.last_move = move

        angle = shot.get("angle")
        if not angle:
            angle = RULES["angles_by_emotion"].get(emotion or "", "eye")
            if angle == "eye" and shot["size"] in ("wide", "full", "medium") and role == "payoff":
                angle = rule["angle"]
        if shot["size"] == "insert":
            angle = "eye"
        if angle == "dutch" and not self._allow("dutch"):
            angle = "eye"
        shot["angle"] = angle
        return notes


def stagger(pending: list[tuple[float, dict]], end: float, gap: float = 0.12) -> list[tuple[float, dict]]:
    """Offset actions that would otherwise start on the same instant."""
    out: list[tuple[float, dict]] = []
    for t, e in pending:
        if out and e["do"] not in ("effect", "label", "feel", "face") and t - out[-1][0] < gap and out[-1][1]["actor"] != e["actor"]:
            t = min(end - 0.4, out[-1][0] + gap)
        out.append((max(t, out[-1][0]) if out else t, e))
    return out


def _rgb(h: str) -> tuple[float, float, float]:
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))  # type: ignore[return-value]


def _hex(r: float, g: float, b: float) -> str:
    return "#" + "".join(f"{round(max(0, min(1, c)) * 255):02x}" for c in (r, g, b))


def separate_colors(cast: list[dict]) -> None:
    """Give characters that share a main colour their own hue."""
    taken: list[float] = []
    greys: list[float] = []
    for c in cast:
        h, s, v = colorsys.rgb_to_hsv(*_rgb(c["shirt"]))
        if s < 0.2:
            if any(abs(v - o) < 0.15 for o in greys):
                ah, as_, av = colorsys.rgb_to_hsv(*_rgb(c.get("accent") or "#3d6fd8"))
                h, s, v = ah, max(as_, 0.5), max(av, 0.55)
                c["shirt"] = _hex(*colorsys.hsv_to_rgb(h, s, v))
            else:
                greys.append(v)
                continue
        if any(min(abs(h - o), 1 - abs(h - o)) < 0.06 for o in taken):
            for k in range(1, 8):
                cand = (h + 0.21 * k) % 1
                if all(min(abs(cand - o), 1 - abs(cand - o)) >= 0.06 for o in taken):
                    h = cand
                    break
            c["shirt"] = _hex(*colorsys.hsv_to_rgb(h, s, v))
        taken.append(h)


def reaction_to(e: dict) -> str | None:
    key = e.get("value") if e["do"] in ("effect", "pose") else e["do"]
    return RULES["reactions"].get(key or "")
