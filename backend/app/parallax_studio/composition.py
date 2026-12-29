"""The scene-composition layer: reusable visual blocks a film can combine.

The director chooses which blocks fit the topic. Each format in vocabulary.json
names the blocks it prefers, and missing preferences are filled with safe
defaults so a format still looks like itself.
"""
from __future__ import annotations

import re
from typing import Any

from . import VOCAB, aliases as names
from . import palette as colors
from .schema import _MODAL_NAMES, _STOP, _content_words, _dict, _hex, _id, _list, _num, _s, tokenize

C = VOCAB["composition"]
MATERIAL_FOR = {
    "sea": "water", "underwater": "water", "beach": "water", "factory": "machine", "lab": "machine", "space": "rock",
    "mountains": "rock", "cave": "rock", "snow": "rock", "city": "structure", "castle": "structure", "jungle": "organic",
    "harbor": "water", "farm": "earth",
}
CUTAWAY_FOR = {"earth": "layers", "rock": "layers", "water": "flow", "organic": "cells", "machine": "gears", "structure": "core"}
CUTAWAY_TOPIC = (
    (r"heart|blood|arter|vein|pipe|water|river|money|cash|traffic|current", "flow"),
    (r"muscle|tendon|fiber|fibre|fabric|cable|rope|cloth", "fibers"),
    (r"brain|nerve|computer|chip|phone|internet|data|network|electric|software|laptop|robot|satellite", "circuit"),
    (r"cell|bacteria|virus|dna|gene|plant|seed|leaf|tree|flower|skin|food|bug", "cells"),
    (r"engine|gear|machine|factory|clock|car|train|rocket|bike|watch|turbine", "gears"),
    (r"planet|earth|sun|moon|volcano|battery|star|atom", "core"),
)
NEXT_CUTAWAY = {"layers": "cells", "cells": "fibers", "gears": "core", "flow": "cells", "fibers": "flow", "circuit": "flow", "core": "layers"}
PANE_POSES = {"strong": ("lift", "workout", "cheer"), "active": ("work", "push", "pull"), "calm": ("think", "idle", "listen"),
              "weak": ("sad", "crouch", "hands_on_head"), "broken": ("sit_floor", "facepalm", "surprised")}


def cutaway_kind(target: str | None, story: dict, fallback: str) -> str:
    item = next((x for x in story["cast"] + story["props"] if x["id"] == target), {})
    text = " ".join(str(item.get(k) or "") for k in ("id", "name", "kind", "description")).replace("_", " ").lower()
    return next((kind for rx, kind in CUTAWAY_TOPIC if re.search(rf"\b(?:{rx})", text)), fallback)


def _text(v: Any, limit: int = 20) -> str:
    return " ".join(_s(v, 80).replace("*", "").replace("#", "").split())[:limit].strip()


def _flag(v: Any, default: bool = False) -> bool:
    return v if isinstance(v, bool) else default


def _maybe(v: Any, lo: float, hi: float) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else max(lo, min(hi, f))


def defaults_for(fmt: str) -> dict:
    return VOCAB["formats"].get(fmt, {}).get("composition") or {}


def wanted(raw: dict, concept: dict, mode: str) -> bool:
    fmt, look = concept.get("format", ""), concept.get("look", "")
    comp = _dict(raw.get("composition"))
    if comp and not defaults_for(fmt) and _is_bare(comp, raw):
        comp = {}
    return bool(
        comp
        or defaults_for(fmt)
        or VOCAB["looks"].get(look, {}).get("lit")
        or concept.get("palette")
        or mode == "montage"
        or _dict(raw.get("palette")).get("preset")
    )


def _is_bare(comp: dict, raw: dict) -> bool:
    """A composition with no blocks keeps the classic look on classic formats."""
    if any(comp.get(k) for k in ("progression", "tracker", "tags", "signs", "panes", "colors")):
        return False
    world = comp.get("world")
    world = world.get("kind") if isinstance(world, dict) else world
    if any(v not in (None, "", d) for v, d in ((comp.get("layout"), "single"), (world, "open"), (comp.get("travel"), "still"),
                                              (comp.get("captions"), "standard"), (comp.get("lighting"), "soft"))):
        return False
    if comp.get("loop"):
        return False
    for b in _list(raw.get("beats")):
        st = _dict(_dict(b).get("stage"))
        if any(v for k, v in st.items() if k != "keyword"):
            return False
    return True


def infer_keyword(line: str) -> str:
    """The most specific trailing content word of a line."""
    toks = [t.strip(".,!?;:…\"'“”‘’()") for t in tokenize(line)]
    toks = [t for t in toks if t]
    if not toks:
        return ""
    content = _content_words(line)
    for t in reversed(toks):
        if _content_words(t) & content and len(t) > 2:
            return t
    return toks[-1]


def validate(raw: dict, story: dict, concept: dict, c) -> None:
    """Attach a normalized composition to the story and to every beat."""
    fmt = story["format"]
    pref = defaults_for(fmt)
    prefer = set(pref.get("prefer") or [])
    r = _dict(raw.get("composition"))
    cast = [m["id"] for m in story["cast"]]
    props = [p["id"] for p in story["props"]]
    sets = [s["id"] for s in story["sets"]]
    everyone = cast + props
    w = "composition"

    def enum(key: str, group: str, fallback: str, src: dict = r, where: str = w) -> str:
        default = pref.get(key, fallback) if src is r else fallback
        return c.enum(src.get(key), C[group], default, f"{where}.{key}", required=False)

    locked = concept.get("palette")
    pal_raw = _dict(raw.get("palette"))
    topic = " ".join([concept.get("brief", ""), story.get("title", ""), story.get("logline", ""), concept.get("title", "")])
    seed = concept.get("seed")
    name = locked or c.enum(r.get("palette") or pal_raw.get("preset"), colors.PALETTES, colors.choose(topic, fmt, seed), f"{w}.palette", required=False)
    over = _dict(r.get("colors")) if not locked else {}
    system = colors.system(name, over)

    hero = _id(r.get("hero"), "")
    if hero not in everyone:
        hero = cast[0] if cast else ((story.get("motif") or {}).get("prop") or (props[0] if props else None))

    layout = enum("layout", "layouts", "single")
    world_raw = r.get("world")
    world_spec = world_raw if isinstance(world_raw, dict) else {"kind": world_raw}
    world = enum("kind", "worlds", pref.get("world", "open"), world_spec, f"{w}.world")
    if layout in ("lanes", "split"):
        world = "open"
    travel = enum("travel", "travel", "still")
    if layout == "split":
        travel = "still"
    mode = story.get("story_mode")
    cap_default = pref.get("captions") or ("keyword" if mode == "montage" else "standard")
    captions = c.enum(r.get("captions"), C["caption_styles"], cap_default, f"{w}.captions", required=False)
    if mode == "montage" and captions == "standard":
        captions = "keyword"
    comp: dict[str, Any] = {
        "palette": system, "hero": hero, "layout": layout, "world": world, "travel": travel,
        "lighting": enum("lighting", "lighting", "contrast" if VOCAB["looks"].get(story["look"], {}).get("lit") else "soft"),
        "captions": captions, "loop": _flag(r.get("loop"), bool(pref.get("loop"))),
        "panes": [], "chambers": [], "material": None, "progression": None, "tracker": None, "tags": [], "signs": [],
    }
    raw_beats = [b.pop("_raw", {}) for b in story["beats"]]

    if layout == "split":
        comp["panes"] = _panes(r.get("panes"), story, system, c, prefer)

    if world == "section":
        kind = story["sets"][0]["kind"]
        auto = MATERIAL_FOR.get(kind, "structure" if VOCAB["sets"][kind] == "indoor" else "earth")
        comp["material"] = enum("material", "materials", auto, world_spec, f"{w}.world")
        for i, ch in enumerate(_list(world_spec.get("chambers"))[:6]):
            ch = _dict(ch)
            cid = _id(ch.get("id") or ch.get("label"), f"chamber{i + 1}")
            if cid == "surface" or any(x["id"] == cid for x in comp["chambers"]):
                continue
            comp["chambers"].append({"id": cid, "label": _text(ch.get("label"), 16),
                                     "kind": enum("kind", "chambers", "room", ch, f"{w}.world.chambers[{i}]"),
                                     "depth": c.enum(ch.get("depth"), ("shallow", "deep"), "shallow", f"{w}.world.chambers[{i}].depth", required=False)})
        if not comp["chambers"]:
            n = min(6, max(1, (len(story["beats"]) - 1) // 2))
            kinds = ("room", "tunnel", "cave", "vault")
            comp["chambers"] = [{"id": f"chamber{i + 1}", "label": "", "kind": kinds[i % 4], "depth": "deep" if i >= 3 else "shallow"} for i in range(n)]

    pr = _dict(r.get("progression"))
    if pr or "progression" in prefer and fmt == "transformation":
        target = _id(pr.get("target"), "")
        if target not in everyone:
            if target:
                c.issue(f"{w}.progression.target: '{target}' is not a character or prop")
            target = hero
        if target:
            kind = enum("kind", "progression", "build" if target in cast else "grow", pr, f"{w}.progression")
            if target in props and kind in ("build", "slim"):
                kind = "grow" if kind == "build" else "shrink"
            if target in cast and kind == "fill":
                kind = "charge"
            comp["progression"] = {"target": target, "kind": kind}
    elif "progression" in prefer and layout == "split":
        target = (story.get("motif") or {}).get("prop") or hero
        if target:
            comp["progression"] = {"target": target, "kind": "charge"}

    tr = _dict(r.get("tracker"))
    if tr:
        label = _text(tr.get("label"), 14) or "Step"
        start = _num(tr.get("start"), -1e6, 1e6, 1)
        mx = _num(tr.get("max"), -1e6, 1e6, max(start + 1, len(story["beats"]) * 10))
        if mx <= start:
            c.issue(f"{w}.tracker.max: must be greater than start")
            mx = start + 10
        sec = _dict(tr.get("secondary"))
        secondary = None
        if sec:
            s_start = _num(sec.get("start"), -1e6, 1e6, 0)
            s_max = _num(sec.get("max"), -1e6, 1e6, s_start + 100)
            secondary = {"label": _text(sec.get("label"), 14), "start": s_start, "max": s_max if s_max > s_start else s_start + 100}
        comp["tracker"] = {"label": label, "start": start, "max": mx, "secondary": secondary}

    for t in _list(r.get("tags"))[:6]:
        t = {"id": t} if isinstance(t, str) else _dict(t)
        tid = _id(t.get("id"), "")
        if tid not in everyone:
            c.issue(f"{w}.tags: unknown id '{tid}'")
            continue
        named = next((m.get("name") for m in story["cast"] + story["props"] if m["id"] == tid), tid)
        if all(x["id"] != tid for x in comp["tags"]):
            comp["tags"].append({"id": tid, "text": _text(t.get("text"), 14) or _text(named, 14)})
    if "tags" in prefer and not comp["tags"] and layout == "lanes":
        comp["tags"] = [{"id": m["id"], "text": _text(m["name"], 14)} for m in story["cast"][:4]]

    for s in _list(r.get("signs"))[:3]:
        s = _dict(s)
        text = _text(s.get("text"), 18)
        sid = _id(s.get("set"), "") or sets[0]
        if text and sid in sets:
            comp["signs"].append({"text": text, "set": sid,
                                  "style": c.enum(s.get("style"), ("board", "plaque", "grid"), "board", f"{w}.signs.style", required=False)})

    n = len(story["beats"])
    chambers = [ch["id"] for ch in comp["chambers"]]
    given_place = any(_s(_dict(b.get("stage")).get("place"), 40) for b in raw_beats)
    lane_move = any(_dict(_dict(b.get("stage")).get("cross")) or _s(_dict(b.get("stage")).get("cross"), 40) for b in raw_beats)
    cutaways = 0
    seen_cuts: dict[tuple, int] = {}
    places = ["surface"]
    if chambers:
        inner = max(0, n - 2) if n > 2 else max(0, n - 1)
        route = [chambers[min(len(chambers) - 1, k * len(chambers) // max(1, inner))] for k in range(inner)]
        if len(route) > len(chambers) * 2:
            # Too many beats to tour once: come back up and down again.
            loop = ["surface", *chambers]
            route = [loop[(1 + k // 2) % len(loop)] for k in range(inner)]
        places += route + (["surface"] if n > 2 else [])
    for i, (beat, rb) in enumerate(zip(story["beats"], raw_beats)):
        st = _dict(rb.get("stage"))
        bw = f"beats[{i}].stage"
        ids = beat["cast"] + beat["props"]
        out: dict[str, Any] = {}
        u = i / max(1, n - 1)
        if comp["progression"]:
            val = _maybe(st.get("progress"), 0, 1)
            out["progress"] = round(u if val is None else val, 3)
        if comp["tracker"]:
            t = comp["tracker"]
            val = _maybe(st.get("count"), t["start"], t["max"])
            out["count"] = round(t["start"] + (t["max"] - t["start"]) * u if val is None else val, 1)
            if t["secondary"]:
                s2 = t["secondary"]
                v2 = _maybe(st.get("count2"), s2["start"], s2["max"])
                out["count2"] = round(s2["start"] + (s2["max"] - s2["start"]) * u if v2 is None else v2, 1)
        focus = focus_of(st.get("focus"), ids, cast, c, bw)
        if focus:
            out["focus"] = focus
        cut = cutaway_of(st.get("cutaway"), ids, cast, everyone, c, bw, layout)
        if cut and i == 0:
            cut = None  # The opening always shows the whole subject first.
        if cut and cutaways >= max(2, n // 2 + 1):
            cut = None
        if cut:
            prev_cut = (story["beats"][i - 1].get("stage") or {}).get("cutaway") if i else None
            if prev_cut and prev_cut["kind"] == cut["kind"]:
                c.issue(f"{bw}.cutaway: repeats the '{cut['kind']}' cutaway of the beat before; show another view or return to the scene")
                cut = {**cut, "kind": NEXT_CUTAWAY[cut["kind"]]}
            key = (cut["kind"], cut["target"])
            if key in seen_cuts and not cut["parts"]:
                cut = {**cut, "kind": NEXT_CUTAWAY[cut["kind"]]}
                key = (cut["kind"], cut["target"])
            cutaways += 1
            out["cutaway"] = {**cut, "step": seen_cuts.get(key, 0)}
            seen_cuts[key] = seen_cuts.get(key, 0) + 1
        if world == "section":
            place = _id(st.get("place"), "")
            if place and place != "surface" and place not in chambers:
                c.issue(f"{bw}.place: unknown chamber '{place}'")
                place = ""
            if not given_place:
                place = places[i] if chambers else "surface"
            out["place"] = place or (story["beats"][i - 1]["stage"].get("place") if i else "surface")
            if given_place and i >= 2 and chambers and len(chambers) > 1 and n > 5:
                before = [story["beats"][j]["stage"].get("place") for j in (i - 2, i - 1)]
                if before[0] == before[1] == out["place"]:
                    c.issue(f"{bw}.place: three beats in a row at '{out['place']}'; move to another chamber")
                    if not place:
                        nxt_places = [x for x in [*chambers, "surface"] if x != out["place"]]
                        out["place"] = nxt_places[i % len(nxt_places)]
            reveal = [_id(x, "") for x in _list(st.get("reveal"))]
            out["reveal"] = [x for x in dict.fromkeys(reveal) if x in chambers]
        if layout == "lanes":
            cr = st.get("cross")
            cid = _id(cr if isinstance(cr, str) else _dict(cr).get("id"), "")
            if cid in beat["cast"]:
                out["cross"] = cid
            elif cr not in (None, "", False, {}):
                c.issue(f"{bw}.cross: '{cid}' is not a character in this beat")
            elif not lane_move and beat["role"] == "turn" and len(beat["cast"]) >= 2:
                out["cross"] = beat["cast"][-1]
        if layout == "split":
            ps = _list(st.get("panes"))
            out["panes"] = []
            for k in range(2):
                p = _dict(ps[k]) if k < len(ps) else {}
                if i == 0:
                    auto_state = "calm"
                elif k == 0:
                    auto_state = "strong" if u > 0.6 else "active"
                else:
                    auto_state = "broken" if u > 0.75 and beat["role"] in ("turn", "payoff") else "weak"
                state = c.enum(p.get("state"), C["pane_states"], auto_state, f"{bw}.panes[{k}].state", required=False)
                entry = {"caption": _text(p.get("caption"), 28), "state": state}
                pose = _id(p.get("pose") or p.get("action"), "")
                if pose:
                    pose = names.alias(names.POSES, pose, VOCAB["poses"]) or ""
                    if not pose:
                        c.issue(f"{bw}.panes[{k}].pose: not an allowed pose")
                if pose:
                    entry["pose"] = pose
                elif n > 1:
                    choices = PANE_POSES[state]
                    entry["pose"] = choices[i % len(choices)]
                    entry["auto"] = True
                frame = _s(p.get("frame"), 10).lower()
                if frame in ("wide", "medium", "close"):
                    entry["frame"] = frame
                elif n > 1:
                    entry["frame"] = ("wide", "medium", "close", "medium")[i % 4]
                focus_id = _id(p.get("focus"), "")
                if focus_id in ids and focus_id in comp["panes"][k]["members"]:
                    entry["focus"] = focus_id
                out["panes"].append(entry)
        cond = _dict(st.get("conditions"))
        tm = c.enum(cond.get("time"), VOCAB["times"], "", f"{bw}.conditions.time", required=False)
        wt = c.enum(cond.get("weather"), VOCAB["weather"], "", f"{bw}.conditions.weather", required=False)
        if tm or wt:
            out["conditions"] = {"time": tm or None, "weather": wt or None}
        kw = _text(st.get("keyword"), 24)
        line = beat["narration"].lower()
        out["keyword"] = kw if kw and kw.lower() in line else infer_keyword(beat["narration"])
        beat["stage"] = out

    # Give format preferences a minimal presence when the director left them out.
    beats = story["beats"]
    if "cutaway" in prefer and fmt in ("how_it_works", "comparison") and not cutaways and n >= 3 and everyone:
        mid = next((b for b in beats[1:-1] if b["role"] in ("mechanism", "rising")), beats[n // 2])
        target = (story.get("motif") or {}).get("prop") or hero
        material = comp["material"] or MATERIAL_FOR.get(story["sets"][0]["kind"], "structure")
        mid["stage"]["cutaway"] = {"target": target, "kind": cutaway_kind(target, story, CUTAWAY_FOR.get(material, "layers")), "title": "", "step": 0,
                                   "parts": [], "state": "active", "states": ["active", "strained"],
                                   "inset": mid["cast"][0] if mid["cast"] and layout != "split" else None}
    if "focus" in prefer and fmt in ("transformation", "how_it_works") and not any("focus" in b["stage"] for b in beats) and everyone:
        target = (comp["progression"] or {}).get("target") or (story.get("motif") or {}).get("prop") or hero
        for b in beats[1::2]:
            if target in b["cast"] + b["props"] and "cutaway" not in b["stage"]:
                b["stage"]["focus"] = {"target": target, "region": "chest" if target in cast else "body",
                                       "style": "xray" if target in cast else "glow"}
                break

    # Lane assignment.
    if layout == "lanes":
        lanes = {}
        given = _dict(r.get("lanes"))
        order = list(dict.fromkeys([*cast, *props]))
        for i, cid in enumerate(cast):
            lane = _s(given.get(cid), 10).lower()
            lanes[cid] = lane if lane in ("top", "bottom") else ("top" if i % 2 == 0 else "bottom")
        if len(cast) >= 2 and len(set(lanes.values())) == 1:
            lanes[cast[-1]] = "bottom" if lanes[cast[0]] == "top" else "top"
        aliases = _aliases(story["cast"])
        guessed = []
        for i, prop in enumerate(story["props"]):
            pid = prop["id"]
            lane = _s(given.get(pid), 10).lower()
            if lane in ("top", "bottom"):
                lanes[pid] = lane
                continue
            guessed.append(pid)
            owner = _prop_owner(prop, story, comp, aliases)
            lanes[pid] = lanes[owner] if owner else ("top" if i % 2 == 0 else "bottom")
        comp["lanes"] = {k: lanes[k] for k in order}
        if guessed:
            # The compiler may move these props beside whoever acts on them.
            comp["auto_lanes"] = guessed

    story["composition"] = comp
    colors.apply_to_story(story, system, keep=bool(seed) and not locked)
    if layout == "split":
        for k, pane in enumerate(comp["panes"]):
            for m in story["cast"]:
                if m["id"] in pane["members"] and m["id"] not in comp["panes"][1 - k]["members"]:
                    m["shirt"] = pane["color"]


def _aliases(cast: list[dict]) -> dict[str, list[tuple[str, re.Pattern]]]:
    """Patterns that find each character named in text."""
    names: dict[str, set[str]] = {}
    for m in cast:
        full = (m.get("name") or "").strip()
        found = {full, m["id"].replace("_", " ")}
        found.update(part for part in full.split() if part[:1].isupper())
        names[m["id"]] = {n.lower(): n for n in sorted(found) if len(n) > 1 and n.lower() not in _STOP}
    shared = {n for a in names.values() for n in a if sum(n in b for b in names.values()) > 1}
    out = {}
    for cid, found in names.items():
        out[cid] = []
        for key, name in sorted(found.items()):
            if key in shared:
                continue
            # Names such as "Will" count only when capitalized.
            modal = key in _MODAL_NAMES
            word = name[:1].upper() + name[1:] if modal else name
            out[cid].append((key, re.compile(rf"(?<!\w){re.escape(word)}(?!\w)", 0 if modal else re.I)))
    return out


def _mentions(aliases: list[tuple[str, re.Pattern]], text: str, own: set[str]) -> bool:
    return bool(text) and any(key not in own and pat.search(text) for key, pat in aliases)


def _prop_owner(prop: dict, story: dict, comp: dict, aliases: dict) -> str | None:
    """The character most tied to a prop across its beats and descriptions."""
    pid = prop["id"]
    cast = [m["id"] for m in story["cast"]]
    if not cast:
        return None
    kind = prop.get("kind", "").replace("_", " ").lower()
    prop_name = (prop.get("name") or "").lower()
    own = {kind}
    label = " / ".join([pid.replace("_", " "), prop.get("name") or "", prop.get("description") or "",
                        *[t["text"] for t in comp.get("tags") or [] if t["id"] == pid]])
    motif = story.get("motif") or {}
    score = {cid: 0.0 for cid in cast}
    for cid in cast:
        # A prop that is itself named after a character is not owned by naming it.
        mine = {k for k, _ in aliases[cid] if k == prop_name}
        if _mentions(aliases[cid], label, own | mine):
            score[cid] += 4.0
        elif motif.get("prop") == pid and _mentions(aliases[cid], motif.get("meaning") or "", own):
            score[cid] += 1.5

    present_any = set()
    for beat in story["beats"]:
        if pid not in beat["props"] or not beat["cast"]:
            continue
        present = [cid for cid in beat["cast"] if cid in score]
        if not present:
            continue
        present_any.update(present)
        st = beat.get("stage") or {}
        focus = (st.get("focus") or {}).get("target")
        cut = st.get("cutaway") or {}
        speaker = beat.get("speaker")
        for cid in present:
            score[cid] += 2.0 if len(present) == 1 else 1.0 / len(present)
            if _mentions(aliases[cid], beat.get("intent") or "", own):
                score[cid] += 1.5
            if not speaker and _mentions(aliases[cid], beat.get("narration") or "", own):
                score[cid] += 1.5
            if cid == speaker:
                # In dialogue a named character is usually the one being spoken to.
                score[cid] += 0.5
            if cid == focus:
                score[cid] += 0.75
            if cut.get("target") == pid and cut.get("inset") == cid:
                score[cid] += 1.0

    for m in story["cast"]:
        cid = m["id"]
        if score[cid] <= 0 and cid not in present_any:
            continue
        about = m.get("personality") or ""
        for word in {prop_name, kind} - {"", "custom"}:
            if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", about, re.I):
                score[cid] += 1.0
                break
        if (comp.get("progression") or {}).get("target") == cid:
            score[cid] += 0.4
    best = max(score.values())
    if best <= 0:
        return None
    tied = [cid for cid in cast if score[cid] == best]
    hero = comp.get("hero")
    return hero if hero in tied else tied[0]


def _panes(raw, story: dict, system: dict, c, prefer) -> list[dict]:
    raw = [_dict(x) for x in _list(raw)[:2]]
    if len(raw) < 2:
        c.issue("composition.panes: a split layout needs two panes with tags")
    everyone = [m["id"] for m in story["cast"]] + [p["id"] for p in story["props"]]
    fallback = ["#ff5a4a", "#3d8bff"] if colors.hue_gap(system["focus"], system["hero"]) < 0.2 else [system["focus"], system["hero"]]
    panes = []
    for k in range(2):
        p = raw[k] if k < len(raw) else {}
        members = [m for m in dict.fromkeys(_id(x, "") for x in _list(p.get("members"))) if m in everyone]
        panes.append({"tag": _text(p.get("tag"), 14) or ("A" if k == 0 else "B"),
                      "color": _hex(p.get("color"), fallback[k]), "members": members,
                      "weather": c.enum(p.get("weather"), VOCAB["weather"], "clear", f"composition.panes[{k}].weather", required=False)})
    if colors.hue_gap(*[x["color"] for x in panes]) < 0.15:
        panes[1]["color"] = colors.from_hsv((colors.hsv(panes[0]["color"])[0] + 0.5) % 1, 0.75, 0.95)
    for pane in panes:
        h, s, v = colors.hsv(pane["color"])
        pane["color"] = colors.from_hsv(h, max(0.55, s), max(0.75, v))
    # Members named by neither pane are shared by both.
    a, b = set(panes[0]["members"]), set(panes[1]["members"])
    shared = [e for e in everyone if e not in a and e not in b]
    for pane in panes:
        pane["members"] = pane["members"] + shared
    for pane in panes:
        if not pane["members"]:
            pane["members"] = list(everyone)
    return panes


def focus_of(raw, ids: list[str], cast: list[str], c, where: str) -> dict | None:
    f = _dict(raw)
    if not f:
        return None
    target = _id(f.get("target"), "")
    if target not in ids:
        c.issue(f"{where}.focus.target: '{target}' is not in this beat")
        return None
    default = "chest" if target in cast else "body"
    region = c.enum(f.get("region"), C["regions"], default, f"{where}.focus.region", required=False)
    if target not in cast:
        region = "body"
    return {"target": target, "region": region,
            "style": c.enum(f.get("style"), C["focus_styles"], "glow", f"{where}.focus.style", required=False)}


def cutaway_of(raw, ids: list[str], cast: list[str], everyone: list[str], c, where: str, layout: str) -> dict | None:
    q = _dict(raw)
    if not q:
        return None
    target = _id(q.get("target"), "")
    if target not in everyone:
        c.issue(f"{where}.cutaway.target: '{target}' is not a character or prop")
        target = ids[0] if ids else None
    if not target:
        return None
    state = c.enum(q.get("state"), C["cutaway_states"], "active", f"{where}.cutaway.state", required=False)
    given = _list(q.get("states"))
    states = [c.enum(given[k] if k < len(given) else None, C["cutaway_states"], d, f"{where}.cutaway.states", required=False)
              for k, d in enumerate(("active", "strained"))]
    inset = _id(q.get("inset"), "")
    parts = [p for p in (_text(x, 16) for x in _list(q.get("parts"))[:3]) if p]
    return {"target": target, "kind": c.enum(q.get("kind"), C["cutaways"], "layers", f"{where}.cutaway.kind", required=False),
            "title": _text(q.get("title"), 20), "parts": parts, "state": state, "states": states,
            "inset": inset if inset in cast and layout != "split" else None}


def refresh_keywords(story: dict) -> None:
    for b in story.get("beats", []):
        st = b.get("stage")
        if st and st.get("keyword", "").lower() not in b["narration"].lower():
            b["stage"] = {**st, "keyword": infer_keyword(b["narration"])}
