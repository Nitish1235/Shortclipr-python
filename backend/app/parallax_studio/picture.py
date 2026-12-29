"""Picture variety: ground actions in the script and spot repeated frames."""
from __future__ import annotations

import re

# (pattern, character action or pose, prop action) read from a beat's intent and narration.
VERBS = [
    (r"br(eak|oke|oken)|smash|shatter|crash|collaps|destroy|explo|crumbl", "pose:strike", "break"),
    (r"disappear|vanish|fad(e|es|ed|ing) away", "pose:surprised", "disappear"),
    (r"appear|arriv|emerg|grew|grow(s|n|ing)?\b|sprout|born", "pose:surprised", "grow"),
    (r"glow|shin|gleam|spark|light up|lit\b|blaz", "pose:surprised", "glow"),
    (r"fill|charg|pour|waters|watered|watering|feeds|feeding|increas|build(s|ing)? up", "use", "fill"),
    (r"open(s|ed|ing)?\b|unlock|turn(s|ed)? on|switch(es|ed)? on|press(es|ed)|activat|ignit|powers? (on|up)", "use", "activate"),
    (r"closes|closed|closing|shut|locks|locked|switch(es|ed)? off|turn(s|ed)? off", "use", "deactivate"),
    (r"shrink|shr(u|a)nk|dwindl|weaken|wither|fad", "pose:sad", "shrink"),
    (r"fall(s|en|ing)?\b|fell\b|drop|sink|sank|tumble", "pose:surprised", "fall"),
    (r"float|fl(y|ies|ew)|rise|rose|hover|soar", "pose:point", "float"),
    (r"spin(s|ning)?\b|spun|rotat|whirl|swirl|roll(s|ed|ing)", "use", "spin"),
    (r"shak|shook|tremb|rattl|storm|quake", "pose:scared", "shake"),
    (r"bounc|hop(s|ped|ping)?\b|jump|leap|pop(s|ped|ping)?\b", "pose:jump", "bounce"),
    (r"wobbl|teeter|sway", "pose:surprised", "wobble"),
    (r"pick|grab|took|tak(e|es|en|ing)\b|hold(s|ing)?\b|held|clutch|collect|found|find", "pick_up", "pulse"),
    (r"g(i|a)ve|hand(s|ed)? (it|the|over)|offer|shar(e|es|ed|ing)|pass(es|ed) ", "give", "pulse"),
    (r"thr(o|e)w|toss|hurl|fling|launch", "throw", "move"),
    (r"put(s|ting)?\b|plac(e|es|ed|ing) |set down|plant(s|ed|ing)", "put_down", "pulse"),
    (r"rid(e|es|ing)\b|rode\b|driv|drove|sail|pedal", "ride", "move"),
    (r"push|shov|drag|haul", "push", "move"),
    (r"inspect|examin|stud(y|ies|ied|ying)\b|read(s|ing)?\b|check|search|look(s|ed)? (at|clos|for)|notic|watch", "inspect", "pulse"),
    (r"run(s|ning)?\b|ran\b|rac(e|es|ing)|rush|chas|dash|sprint", "run", "move"),
    (r"walk|travel|cross(es|ed|ing)|went|head(s|ed|ing) |moves|moved|moving|comes|came|wander|carry|carri", "move", "move"),
    (r"s(i|a)t(s|ting)?\b|rest(s|ed|ing)", "sit_on", "pulse"),
    (r"cheer|celebrat|w(i|o)n\b|triumph|succe|hooray", "pose:cheer", "glow"),
    (r"cry|cried|grie|mourn|sad|sorrow|regret|miss(es|ed|ing)\b", "pose:sad", "shrink"),
    (r"ang(ry|er)|furi|rage|argu|yell|shout", "pose:angry", "shake"),
    (r"scar(ed|y)|fear|afraid|terrif|terro|panic|dread", "pose:scared", "shake"),
    (r"laugh|giggl|jok", "pose:laugh", "bounce"),
    (r"think|thought|wonder|plan(s|ned|ning)?\b|puzzle|decid|realiz|remember", "pose:think", "pulse"),
    (r"eat|ate\b|drink|drank|sip|bite|tasted|swallow", "pose:eat", "shrink"),
    (r"lift|rais|hoist|haul", "pose:lift", "float"),
    (r"work(s|ed|ing)? out|train(s|ed|ing)\b|exercis|stretch|squat|lift weights", "pose:workout", "bounce"),
    (r"work|build|built|mak(e|es|ing)\b|made\b|fix|repair|cook|writ|wrote|type|dig(s|ging)?\b|dug\b|hammer|craft|paint", "pose:work", "fill"),
    (r"clim", "pose:climb", "move"),
    (r"sw(i|a)m|div(e|es|ed|ing)\b", "pose:swim", "float"),
    (r"hug|embrac", "pose:hug", "glow"),
    (r"danc|sing(s|ing)?\b|sang\b", "pose:dance", "bounce"),
    (r"wave|greet", "pose:wave", "wobble"),
    (r"point|show|reveal|explain", "pose:point", "activate"),
    (r"hunt|strik|hit(s|ting)?\b|fight|fought|attack|punch", "pose:strike", "shake"),
    (r"kneel|knelt|bow(s|ed|ing)?\b", "pose:kneel", "pulse"),
    (r"listen|hear(s|d|ing)?\b", "pose:listen", "pulse"),
    (r"text(s|ed|ing)|dial", "pose:phone", "activate"),
]
_VERBS = [(re.compile(rf"(?i)\b(?:{p})"), c, o) for p, c, o in VERBS]

ROLE_POSES = {
    "hook": ("surprised", "point", "look_around"), "setup": ("work", "think", "inspect"),
    "rising": ("reach", "push", "work", "lift"), "mechanism": ("point", "present", "work"),
    "turn": ("surprised", "scared", "hands_on_head"), "payoff": ("cheer", "jump", "lift"),
    "ending": ("wave", "bow", "hands_on_hips"),
}
ROLE_PROPS = {
    "hook": ("glow", "bounce", "appear"), "setup": ("activate", "move", "wobble"), "rising": ("grow", "spin", "fill"),
    "mechanism": ("activate", "fill", "spin"), "turn": ("shake", "break", "fall"), "payoff": ("grow", "glow", "activate"),
    "ending": ("float", "glow", "pulse"),
}


def verbs_in(text: str) -> tuple[str | None, str | None]:
    """The earliest action verb in a line, as a character action and a prop action."""
    best = None
    for rx, char, prop in _VERBS:
        m = rx.search(text or "")
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), char, prop)
    return (best[1], best[2]) if best else (None, None)


def named(text: str, items: list[dict]) -> list[str]:
    """Ids mentioned in a line, in order of mention."""
    low = (text or "").lower()
    hits = []
    for item in items:
        names = {item["id"].replace("_", " ").lower(), (item.get("name") or "").lower()}
        if item.get("kind") and item["kind"] not in ("human", "custom", "robot", "creature", "animal"):
            names.add(item["kind"].replace("_", " "))
        for n in names:
            if len(n) < 3:
                continue
            m = re.search(rf"\b{re.escape(n)}\b", low)
            if m:
                hits.append((m.start(), item["id"]))
                break
    return [i for _, i in sorted(hits)]


_AFTER = {"pick_up": "hold", **{p: "idle" for p in ("put_down", "jump", "reach", "throw", "bow", "give", "strike", "eat")}}


def state_at(track: dict, t: float) -> dict:
    st = {"x": track["x"], "y": track["y"], "vis": track.get("visible", True), "pose": track.get("pose", "idle"),
          "held": None, "on": 0, "scale": 0, "fill": 0, "broken": 0, "lift": track.get("lift", 0), "glow": 0,
          "facing": track.get("facing", 1), "emotion": track.get("emotion", "neutral")}
    for e in track["events"]:
        if e["t"] >= t:
            break
        k = e["k"]
        if k in ("move", "place"):
            st["x"] = e.get("x", st["x"])
            st["y"] = e.get("y", st["y"])
            st["lift"] = e.get("lift", st["lift"])
        elif k == "pose":
            pose = e["pose"]
            st["pose"] = _AFTER.get(pose, pose)
        elif k == "show":
            st["vis"] = e.get("on", True)
        elif k == "appear":
            st["vis"] = True
        elif k == "disappear":
            st["vis"] = False
        elif k == "hold":
            st["held"] = e.get("prop")
        elif k == "release":
            st["held"] = None
        elif k == "held":
            st["held"] = e.get("on")
            if "x" in e:
                st["x"], st["y"], st["lift"] = e["x"], e["y"], e.get("lift", 0)
        elif k in ("activate", "deactivate"):
            st["on"] = int(k == "activate")
        elif k == "grow":
            st["scale"] += 1
        elif k == "shrink":
            st["scale"] -= 1
        elif k == "fill":
            st["fill"] += 1
        elif k == "break":
            st["broken"] = 1
        elif k == "float":
            st["lift"] = e.get("lift", 180)
        elif k == "fall":
            st["lift"] = 0
        elif k == "glow":
            st["glow"] = 1
        elif k == "face":
            st["facing"] = e.get("facing", 1)
        elif k == "emotion":
            st["emotion"] = e.get("emotion")
    return st


def same_camera(a: dict, b: dict, width: float, base: float) -> bool:
    """Whether two framings land on nearly the same view."""
    if a.get("follow") or b.get("follow"):
        if a.get("follow") != b.get("follow"):
            return False
    ca, cb = a["to"], b["to"]
    if abs(ca["zoom"] - cb["zoom"]) / max(ca["zoom"], cb["zoom"]) > 0.15:
        return False
    view = width / (base * min(ca["zoom"], cb["zoom"]))
    if abs(ca["x"] - cb["x"]) > view * 0.16 or abs(ca["y"] - cb["y"]) > view * 0.16:
        return False
    # Low and high angles only nudge the frame; a dutch tilt is the visibly different one.
    return (a.get("angle") == "dutch") == (b.get("angle") == "dutch")


def repeated_pictures(film: dict) -> list[str]:
    """Report shots that show the same cast, props and framing as a recent shot."""
    shots = film["shots"]
    if len({s["beat"] for s in shots}) < 3:
        return []
    comp = film.get("compose") or {}
    world = film["world"]
    width = film["width"]
    out, recent = [], []
    for sh in shots:
        cut = next((c for c in comp.get("cutaways") or [] if c["t"] <= sh["start"] + 0.01 < c["end"]), None)
        if cut:
            key = ("cut", cut.get("kind"), cut.get("target"), cut.get("state"), cut.get("step", 0), tuple(cut.get("parts") or []))
            if any(r[0][0] == "cut" and r[0][1:3] == key[1:3] and r[0][4] == key[4] for r in recent[-2:]):
                out.append(f"beat {sh['beat']}: the cutaway repeats the previous picture")
            recent.append((key, sh, {}))
            continue
        ids = []
        states = {}
        for i in [*sh["cast"], *sh["props"]]:
            track = film["actors"].get(i) or film["objects"].get(i)
            if not track:
                continue
            st = state_at(track, sh["end"])
            if i in film["objects"] and st["held"]:
                continue
            if st["vis"]:
                ids.append(i)
                states[i] = st
        active = any(
            sh["start"] <= e["t"] < sh["end"] and e["k"] in ("shake", "spin", "bounce", "pulse", "wobble", "fill", "break")
            for i in sh["props"] for e in (film["objects"].get(i) or {}).get("events", []))
        focus = [(f["target"], f.get("region"), f.get("style")) for f in comp.get("focus") or []
                 if f["t"] < sh["end"] and f["t"] + f["d"] > sh["start"]]
        key = (sh.get("look_set") or sh["set"], frozenset(ids), tuple(focus), repr(sh.get("panes") or ""))
        prog = comp.get("progression") or {}
        pv = next((k["v"] for k in reversed(prog.get("keys") or []) if k["t"] < sh["end"]), None)
        sh_key = (key, pv)
        for rkey, other, ostates in recent[-3:]:
            if rkey[0] != key or active:
                continue
            if pv is not None and rkey[1] is not None and abs(pv - rkey[1]) > 0.2:
                continue
            if not same_camera(sh["camera"], other["camera"], width, world["base"]):
                continue
            moved = any(abs(states[i]["x"] - ostates[i]["x"]) > 70 or abs(states[i]["y"] - ostates[i]["y"]) > 50
                        or any(states[i][f] != ostates[i][f] for f in ("pose", "held", "on", "scale", "fill", "broken", "lift"))
                        for i in ids)
            if not moved:
                out.append(f"beat {sh['beat']}: the picture repeats beat {other['beat']}; change the framing, blocking or an action")
                break
        recent.append((sh_key, sh, states))
    return out
