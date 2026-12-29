"""Compiles the composition layer into layouts, highlights, trackers and captions."""
from __future__ import annotations

import re
from typing import Any

from . import VOCAB
from .audio import MOODS
from .compiler import FLOATING, SEATED, Compiler, check_film
from .composition import infer_keyword
from .schema import norm_word, tokenize

BLOCK_SFX = {"count": "tick", "focus": "shimmer", "cut": "swish", "reveal": "rise", "cutaway": "whoosh", "progress": "slide_up"}
SURFACE = -110.0  # A cross-section's ground line, just under the horizon.
ROLE_WEIGHT = {"hook": 0.9, "setup": 1.1, "turn": 0.9, "payoff": 1.2, "ending": 1.15}
# How strongly an action ties a character to the prop it targets.
HANDLES = {"pick_up": 3.0, "use": 3.0, "sit_on": 3.0, "ride": 3.0, "push": 3.0, "inspect": 2.0, "put_down": 2.0, "move": 1.5, "run": 1.5}
TOUCHES = ("reach", "push", "pull", "work", "point", "present")


def lerp_(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def montage_words(story: dict, duration: float) -> list[list[dict]]:
    """Time caption-only beats on the music grid, with no voice audio."""
    beats = story["beats"]
    bpm = MOODS.get(story.get("music"), (110,))[0]
    grid = 60 / bpm
    weights = [ROLE_WEIGHT.get(b["role"], 1.0) * (0.8 + 0.06 * min(8, len(tokenize(b["narration"])))) for b in beats]
    total = sum(weights) or 1
    edges, acc = [0.0], 0.0
    # Too many beats for the usual minimum: share the film out by weight.
    crowded = 0.6 * len(beats) > duration
    least = duration / len(beats) * 0.75 if crowded else 0.6
    for i, wgt in enumerate(weights[:-1]):
        acc += wgt
        remaining = len(beats) - i - 1
        if crowded:
            edge = max(edges[-1] + least, min(duration * acc / total, duration - least * remaining))
        else:
            edge = round(duration * acc / total / grid) * grid
            edge = max(edges[-1] + 0.6, min(edge, duration - 0.6 * remaining))
            edge = min(edge, duration)
        edges.append(edge)
    edges.append(duration)
    out = []
    last = min(duration, round(duration, 3))
    for i, b in enumerate(beats):
        toks = tokenize(b["narration"])
        s0 = edges[i] + (0.05 if i == 0 else 0.1)
        s1 = max(s0 + 0.1, edges[i + 1] - 0.1)
        step = (s1 - s0) / max(1, len(toks))
        if s1 <= edges[i + 1] and step > 0.01:
            out.append([{"w": tok, "s": round(s0 + k * step, 3), "e": round(s0 + (k + 1) * step - 0.01, 3)} for k, tok in enumerate(toks)])
            continue
        # A short beat scales its padding so its words stay inside it.
        span = edges[i + 1] - edges[i]
        s0 = edges[i] + min(0.05 if i == 0 else 0.1, span * (0.075 if i == 0 else 0.15))
        s1 = edges[i + 1] - min(0.1, span * 0.15)
        step = (s1 - s0) / max(1, len(toks))
        gap = min(0.01, step * 0.1)
        ws = []
        for k, tok in enumerate(toks):
            s = min(last, round(s0 + k * step, 3))
            e = min(last, max(s, round(s0 + (k + 1) * step - gap, 3)))
            ws.append({"w": tok, "s": s, "e": e})
        out.append(ws)
    return out


class ComposedCompiler(Compiler):
    def __init__(self, story: dict, choreo: list[dict], words, duration: float, aspect: str, seed: int, options: dict):
        super().__init__(story, choreo, words, duration, aspect, seed, options)
        self.comp = story["composition"]
        self.layout = self.comp["layout"]
        self.section = self.comp["world"] == "section"
        self.scroll = self.comp["travel"] == "scroll"
        fmt = VOCAB["formats"].get(story["format"], {})
        self.pacing = (fmt.get("pacing") or {}).get("cut", "")
        self.mont = story.get("story_mode") == "montage"
        self.lanes = dict(self.comp.get("lanes") or {})
        if self.layout == "lanes":
            self._seat_props()
        self.start_lanes = dict(self.lanes)
        self.chambers: dict[str, dict] = {}
        self.bridges: list[dict] = []
        self.place_id = "surface"
        self.view = {"focus": [], "cutaways": [], "progress": [], "counts": []}
        n = max(1, len(story["beats"]))
        half = self.world["halfWidth"]
        self.step = min(half * 0.95, 2600 / n) if self.scroll else 0.0
        if self.scroll and self.section:
            # A cross-section travels mostly downward, so its sideways drift stays short.
            self.step = min(half * 0.18, 400 / n)
        self.travel = self.step * (n - 1)

        # Layered worlds draw smaller figures so the structure reads.
        if self.layout == "lanes":
            self.figure = {"9:16": 0.78, "1:1": 0.62, "16:9": 0.55}[aspect]
            self.gap = {"9:16": 560, "1:1": 460, "16:9": 420}[aspect]
        elif self.section:
            self.figure = {"9:16": 0.72, "1:1": 0.6, "16:9": 0.55}[aspect]
            self.gap = self.figure * 560
        else:
            self.figure = 1.0
            self.gap = 0
        if self.figure != 1.0:
            for c in self.cast:
                c["scale"] = round(c["scale"] * self.figure, 3)
            for p in self.props:
                # Large props would overflow a lane or a chamber.
                cap = 360 * self.figure if p["cls"] == "large" else 300 * self.figure
                p["size"] = round(min(cap, p["size"] * max(self.figure, 0.8)), 1)
        self._conditions()
        self._layout_chambers()
        self.world = {**self.world}
        if self.scroll:
            self.world["panRange"] = round(self.world["panRange"] + self.travel)
        if self.section or self.layout == "lanes":
            self.world["freeY"] = True

    def _seat_props(self) -> None:
        """Move props the director left unplaced to the lane where they are handled."""
        loose = [pid for pid in self.comp.get("auto_lanes") or [] if pid in self.P and pid in self.lanes]
        if not loose:
            return
        votes = {pid: {"top": 0.0, "bottom": 0.0} for pid in loose}
        here = {cid: self.lanes.get(cid, "top") for cid in self.C}

        def vote(pid: str | None, cid: str | None, weight: float) -> None:
            if pid in votes and cid in here:
                votes[pid][here[cid]] += weight

        for beat, ch in zip(self.story["beats"], self.choreo):
            crossing = (beat.get("stage") or {}).get("cross")
            if crossing in here:
                here[crossing] = "bottom" if here[crossing] == "top" else "top"
            for e in ch.get("events") or []:
                a, do, tg = e.get("actor"), e.get("do"), e.get("target")
                if not tg or a == tg:
                    continue
                if a in self.C and tg in self.P:
                    if do in HANDLES:
                        vote(tg, a, HANDLES[do])
                    elif do == "pose" and e.get("value") in TOUCHES:
                        vote(tg, a, 0.75)
                elif a in self.P and tg in self.C and do == "move":
                    vote(a, tg, 1.5)
                if do == "effect" and e.get("value") in ("flow", "connect"):
                    vote(tg, a, 0.5)
                    vote(a, tg, 0.5)
            for x in ch.get("expect") or []:
                if x["state"].startswith("held_by:"):
                    vote(x["id"], x["state"].split(":", 1)[1].strip(), 1.0)
        for pid, v in votes.items():
            now = self.lanes[pid]
            other = "bottom" if now == "top" else "top"
            if v[other] > v[now]:
                self.lanes[pid] = other

    def _conditions(self) -> None:
        """Per-beat day, night and weather changes become variants of the same set."""
        self.variant: dict[int, str] = {}
        self.extra_sets: list[dict] = []
        sets = {s["id"]: s for s in self.story["sets"]}
        for i, b in enumerate(self.story["beats"]):
            cond = (b.get("stage") or {}).get("conditions")
            if not cond:
                continue
            base = sets[b["set"]]
            tm, wt = cond.get("time") or base["time"], cond.get("weather") or base["weather"]
            if (tm, wt) == (base["time"], base["weather"]):
                continue
            vid = f"{base['id']}__{tm}_{wt}"
            if not any(s["id"] == vid for s in self.extra_sets):
                self.extra_sets.append({"id": vid, "kind": base["kind"], "time": tm, "weather": wt, "tint": base["tint"], "base": base["id"]})
            self.variant[i] = vid

    def _origin(self, bi: int) -> float:
        if not self.scroll:
            return 0.0
        return round(self.step * bi - self.travel / 2, 1)

    def _layout_chambers(self) -> None:
        if not self.section:
            return
        beats = self.story["beats"]
        half = self.world["halfWidth"]
        tall = self.aspect == "9:16"
        width = min(470, half * 1.4) if tall else 560 * max(1.0, self.figure * 1.6)
        height = 520 * self.figure
        pitch = height + 90 * self.figure
        specs = []
        for i, ch in enumerate(self.comp["chambers"]):
            first = next((k for k, b in enumerate(beats) if b["stage"].get("place") == ch["id"] or ch["id"] in b["stage"].get("reveal", [])),
                         min(len(beats) - 1, i + 1))
            specs.append((first, i, ch))
        specs.sort(key=lambda q: (q[0], q[1]))
        level = 0
        for n, (first, _, ch) in enumerate(specs):
            side = -1 if n % 2 == 0 else 1
            if tall:
                level += 1
                if ch["depth"] == "deep" and n == 0:
                    level += 1
                x = self._origin(first) + side * half * 0.1
            else:
                level = 1 + n // 2
                x = self._origin(first) + side * (width * 0.56)
            self.chambers[ch["id"]] = {**ch, "x": round(x, 1), "floor": round(SURFACE + level * pitch, 1), "w": round(width, 1),
                                       "h": round(height, 1), "t": None, "first": first}

    def stage_at(self, bi: int) -> None:
        st = self.story["beats"][bi].get("stage") or {}
        self.place_id = st.get("place") or "surface"
        ch = self.chambers.get(self.place_id)
        self.stage_x = ch["x"] if ch else self._origin(bi)
        self.spread = min(1.0, (ch["w"] * 0.42) / (self.world["halfWidth"] * 0.78)) if ch else 1.0

    def level(self, eid: str) -> float:
        if self.layout == "lanes":
            return -float(self.gap) if self.lanes.get(eid, "top") == "top" else 0.0
        if self.section:
            ch = self.chambers.get(self.place_id)
            return ch["floor"] if ch else SURFACE
        return 0.0

    def rests_on(self, eid: str, on: str) -> bool:
        # A prop cannot sit on a surface standing on the other lane.
        return self.layout != "lanes" or self.lanes.get(eid, "top") == self.lanes.get(on, "top")

    def flat(self, eid: str | None = None) -> bool:
        return self.layout == "lanes" or self.section

    def spot_for(self, eid: str, mark: str, depth: str) -> tuple[float, float, float]:
        x, y, s = self.spot(mark, depth)
        if self.flat():
            return x, self.level(eid), 1.0
        return x, y, s

    def begin_beat(self, bi: int, beat: dict, ch: dict, t0: float, t1: float) -> None:
        self.stage_at(bi)
        st = beat.get("stage") or {}
        staging = ch.get("staging") or {}
        words = self.words[bi]
        at = lambda key, d: max(t0, min(t1 - 0.6, words[min(staging[key], len(words) - 1)]["s"])) if key in staging else t0 + (t1 - t0) * d
        set_id = beat["set"]

        if self.section:
            for cid in [self.place_id, *st.get("reveal", [])]:
                ch_ = self.chambers.get(cid)
                if ch_ and ch_["t"] is None:
                    ch_["t"] = round(t0 if cid == self.place_id else at("reveal_at", 0.25), 3)
                    self.cue(ch_["t"] + 0.02, BLOCK_SFX["reveal"], 0.6)

        crossing = st.get("cross") if self.layout == "lanes" else None
        ids = beat["cast"] + beat["props"]
        blocking = dict(ch["blocking"])
        if self.scroll or self.section or self.layout == "lanes":
            taken: list = []
            ch_here = self.chambers.get(self.place_id)
            lim = (ch_here["w"] * 0.36) if ch_here else self.world["halfWidth"] * (0.55 if self.section and self.aspect == "9:16" else 0.7)
            # Entities that stay put claim their spots before anyone is moved.
            movers = []
            for eid in ids:
                state = self.state.get(eid)
                if not state or state["set"] != set_id or state.get("holder"):
                    continue
                want_y = self.level(eid) if self.flat() else state["y"]
                far = abs(state["x"] - self.stage_x) > self.world["halfWidth"] * 0.7 * self.spread
                moved_level = self.flat() and abs(state["y"] - want_y) > 30
                if eid == crossing or (eid in self.C and self.flat() and not moved_level and not far and not self.scroll):
                    blocking.pop(eid, None)
                    continue
                if not (far or moved_level or self.scroll):
                    if self.flat():
                        blocking.pop(eid, None)
                    continue
                blocking.pop(eid, None)
                mark = ch["blocking"].get(eid, {}).get("mark")
                given = self.place_id in self.chambers and eid == self.comp["hero"] and not mark
                mark = "left" if given else mark
                nx, ny, ns = self.spot_for(eid, mark or "center", "middle" if self.flat() else ("back" if eid in self.P and self.P[eid]["cls"] == "large" else "middle"))
                rel = self._offsets.get(eid, state["x"] - self._prev_x) if not mark else nx - self.stage_x
                movers.append((max(-lim, min(lim, rel)), eid in self.P, eid, ny, ns))
            moving = {m[2] for m in movers}
            taken = [(self.state[e]["x"], self.state[e]["y"], self.width_of(e)) for e in ids
                     if e not in moving and e != crossing and e in self.state and self.state[e]["set"] == set_id and not self.state[e].get("holder")]
            movers.sort()
            placed = []
            for rel, is_prop, eid, ny, ns in movers:
                state = self.state[eid]
                nx = self.stage_x + rel
                resting = is_prop and state["lift"] > 0 and self.P[eid]["cls"] in ("handheld", "small") and self.P[eid]["kind"] not in FLOATING
                if not resting:
                    for ox, oy, ow in sorted(taken):
                        gap = (ow + self.width_of(eid)) * 0.52
                        if abs(oy - ny) <= 60 and abs(nx - ox) < gap - 0.5:
                            nx = ox + gap
                    taken.append((nx, ny, self.width_of(eid)))
                placed.append((eid, nx, ny, ns))
            if placed:
                # Shift an overflowing row back inside the staging area.
                spill = max(nx for _, nx, _, _ in placed) - (self.stage_x + lim)
                if spill > 0:
                    slack = min(nx for _, nx, _, _ in placed) - (self.stage_x - lim)
                    shift = max(0.0, min(spill, slack))
                    placed = [(e, nx - shift, ny, ns) for e, nx, ny, ns in placed]
            for eid, nx, ny, ns in placed:
                state = self.state[eid]
                nx = round(max(self.stage_x - lim, min(self.stage_x + lim, nx)), 1)
                if eid in self.C:
                    d = max(0.4, min(1.3, (t1 - t0) * 0.55))
                    if state["pose"] in SEATED:
                        self.pose(eid, t0, "idle")
                    self.ev(eid, t0, "move", x=nx, y=ny, s=ns, d=d, run=abs(nx - state["x"]) > 700)
                    state.update(x=nx, y=ny, s=ns, facing=1 if nx >= state["x"] else -1)
                else:
                    lift = state["lift"] if state["lift"] > 0 else 0
                    self.place(eid, t0, nx, ny, ns, set_id, False, lift)
                    self.ev(eid, t0, "appear", d=0.3)
        super().stage(bi, beat, {**ch, "blocking": blocking}, t0)
        self._prev_x = self.stage_x
        for eid in ids:
            state = self.state.get(eid)
            if state and state["set"] == set_id and not state.get("holder"):
                self._offsets[eid] = state["x"] - self.stage_x
        if set_id not in self._sign_sets:
            self._sign_sets.add(set_id)
            if not self.flat() and not self.scroll and any(sg["set"] == set_id for sg in self.comp["signs"]):
                self._make_room(beat, t0)
            for sg in self.comp["signs"]:
                if sg["set"] == set_id:
                    x = self._sign_x(bi, [s["x"] for s in self.signs if s["set"] == set_id])
                    y = -250 * self.figure if self.flat() else -300
                    self.signs.append({**sg, "x": round(x, 1), "y": round(y, 1)})

        if crossing and crossing in self.state:
            self.cross(crossing, beat, t0, t1)
            self._offsets[crossing] = self.state[crossing]["x"] - self.stage_x

        # Composition blocks.
        focus = staging.get("focus") or st.get("focus")
        if focus and focus["target"] in self.state:
            ft = at("focus_at", 0.15)
            fd = max(0.8, min(t1 - ft, 2.6))
            self.view["focus"].append({"t": round(ft, 3), "d": round(fd, 3), "set": set_id, **focus})
            self.cue(ft, BLOCK_SFX["focus"], 0.6)
        prog = self.comp.get("progression")
        if prog:
            value = st.get("progress", 0.0)
            prev = self.view["progress"][-1]["v"] if self.view["progress"] else None
            pt = round(t0 + (0 if prev is None else min(0.3, (t1 - t0) * 0.2)), 3)
            self.view["progress"].append({"t": pt, "v": value})
            if prog["target"] in self.P and prog["target"] in self.state and prog["kind"] in ("grow", "shrink"):
                self.state[prog["target"]]["scale"] = 1.0
            if prev is not None and abs(value - prev) > 0.05 and not self.comp.get("tracker"):
                self.cue(pt, BLOCK_SFX["progress"], 0.5)
        if self.comp.get("tracker"):
            prev = self.view["counts"][-1] if self.view["counts"] else None
            ct = round(0.0 if prev is None else at("count_at", 0.12), 3)
            entry = {"t": ct, "v": st.get("count", self.comp["tracker"]["start"])}
            if "count2" in st:
                entry["v2"] = st["count2"]
            self.view["counts"].append(entry)
            if prev and (prev["v"] != entry["v"] or prev.get("v2") != entry.get("v2")):
                self.cue(ct, BLOCK_SFX["count"], 0.7)

    def cross(self, cid: str, beat: dict, t0: float, t1: float) -> None:
        state = self.state[cid]
        frm = self.lanes.get(cid, "top")
        to = "bottom" if frm == "top" else "top"
        self.lanes[cid] = to
        ty = self.level(cid)
        half = self.world["halfWidth"]
        lim = half * 0.75
        dx = max(260, self.gap * 0.75)
        x0 = state["x"]
        direction = 1 if x0 + dx <= self.stage_x + lim else -1
        x1 = max(self.stage_x - lim, min(self.stage_x + lim, x0 + direction * dx))
        self.bridges.append({"x0": round(x0, 1), "y0": state["y"], "x1": round(x1, 1), "y1": ty, "t": round(t0, 3), "set": beat["set"]})
        if state["pose"] in SEATED:
            self.pose(cid, t0, "idle")
        d = max(0.5, min(1.4, (t1 - t0) * 0.5))
        self.ev(cid, t0 + 0.15, "move", x=x1, y=ty, s=1.0, d=d, run=False, ease="linear")
        state.update(x=x1, y=ty, s=1.0, facing=1 if x1 >= x0 else -1)
        self.cue(t0 + 0.15, BLOCK_SFX["progress"], 0.5)

    def act(self, e: dict, t: float, end: float, set_id: str, bi: int) -> None:
        a, do = e["actor"], e["do"]
        if self.flat() and a in self.state:
            tg = e.get("target")
            other = (self.state[tg].get("holder") or tg) if tg in self.state else None
            if other and other != a and abs(self.state[other]["y"] - self.state[a]["y"]) > 60 and do in (
                    "pick_up", "put_down", "give", "sit_on", "use", "move", "run", "throw", "ride", "push", "inspect"):
                # Actions stay on their own layer; a far target is pointed at.
                if a in self.C:
                    self.face(a, t, tg)
                    self.pose(a, t, "point")
                    if tg in self.P:
                        self.ev(tg, t, "pulse", d=0.5)
                    self.cue(t, "blip", 0.5)
                else:
                    self.prop_act(a, {**e, "do": "pulse"}, t, end)
                return
            if a in self.C and do == "enter" and e.get("to"):
                x, _, _ = self.spot_for(a, e["to"], "middle")
                st = self.state[a]
                if not st["visible"]:
                    self.ev(a, t, "show", on=True, d=0.2)
                    st.update(visible=True)
                self.walk(a, t, x, end=end)
                return
            if a in self.C and do == "exit" and self.section and self.place_id in self.chambers:
                self.ev(a, t, "show", on=False, d=0.3)
                self.state[a]["visible"] = False
                return
        if (self.scroll or self.flat()) and a in self.C and self.actors[a]["events"]:
            last = self.actors[a]["events"][-1]
            if last["k"] == "move" and last["t"] + last["d"] > t and do not in ("feel", "face", "effect", "label", "pose"):
                t = min(end - 0.3, last["t"] + last["d"])
        super().act(e, t, end, set_id, bi)

    def walk(self, cid: str, t: float, x: float, y=None, s=None, run: bool = False, end: float = 1e9) -> float:
        if self.flat():
            y, s = self.state[cid]["y"], 1.0
            ch = self.chambers.get(self.place_id)
            lim = (ch["w"] * 0.42) if ch else self.world["halfWidth"] * 0.85
            if abs(x - self.stage_x) > self.world["halfWidth"] and ch is not None:
                x = max(self.stage_x - lim, min(self.stage_x + lim, x))
        return super().walk(cid, t, x, y, s, run, end)

    def approach(self, cid, target, t, end, gap=95, run=False):
        return super().approach(cid, target, t, end, gap * self.figure, run)

    def shot_cuts(self, bi: int, beat: dict, cuts: list, t1: float) -> list:
        st = beat.get("stage") or {}
        cut = st.get("cutaway")
        t0 = cuts[0][0]
        if cut:
            staging = self.choreo[bi].get("staging") or {}
            words = self.words[bi]
            prev_cut = bi > 0 and (self.story["beats"][bi - 1].get("stage") or {}).get("cutaway")
            if "cutaway_at" in staging:
                ct = words[min(staging["cutaway_at"], len(words) - 1)]["s"]
            else:
                # A cutaway after another reopens on the scene first when there is room.
                ct = t0 if t1 - t0 < 2.6 else t0 + min(1.3, (t1 - t0) * (0.4 if prev_cut else 0.35))
            if ct - t0 < 0.8 or t1 - ct < 1.0:
                ct = t0
            self.view["cutaways"].append({"t": round(ct, 3), "end": round(t1, 3), "beat": bi, **cut})
            self.cue(ct, BLOCK_SFX["cutaway"], 0.7)
            if ct > t0:
                cuts = [cuts[0], (ct, {**cuts[0][1], "size": "insert", "transition": "cut"})]
            else:
                cuts = [(t0, {**cuts[0][1], "transition": "cut"})]
            return cuts
        if self.scroll or self.layout == "lanes":
            cuts = cuts[:1]
        elif self.pacing == "flow" and len(cuts) > 1:
            cuts = [cuts[0], *[(ct, {**s, "transition": "glide"}) for ct, s in cuts[1:2]]]
        elif self.pacing == "fast" and len(cuts) == 1 and t1 - t0 > 3.0:
            words = self.words[bi]
            mid = next((w["s"] for w in words if t0 + 1.2 <= w["s"] <= t1 - 1.2), None)
            if mid:
                first = cuts[0][1]["size"]
                size = "full" if first in ("close", "insert") or bi % 3 == 2 else ("close" if bi % 2 else "medium")
                if size == first:
                    size = "wide"
                cuts = [cuts[0], (mid, {**cuts[0][1], "size": size, "move": "push_in" if size != "full" else "pull_out",
                                        "transition": "cut", "split": True})]
        return super().shot_cuts(bi, beat, cuts, t1)

    def subject_of(self, events: list, beat: dict, ids: list[str]) -> str | None:
        """Shots without their own action stay on what this beat highlights."""
        st = beat.get("stage") or {}
        prog = self.comp.get("progression") or {}
        acting = any(self.visible(e) for _, e in events)
        order = [(st.get("focus") or {}).get("target")]
        if not acting or self.comp["layout"] == "split":
            motif = (self.story.get("motif") or {}).get("prop")
            lead = motif if self.story["format"] in ("how_it_works", "comparison", "explainer", "promo") and motif in ids else self.comp.get("hero")
            order += [prog.get("target"), lead, self.comp.get("hero")]
        for sid in order:
            if sid in ids and sid in self.state and self.state[sid]["visible"]:
                return sid
        return super().subject_of(events, beat, ids)

    def clamp_cam(self, c: dict) -> dict:
        if self.flat() or self.scroll:
            pr = self.world["panRange"]
            lo, hi = (-self.gap - 300, 600) if self.layout == "lanes" else (-500, 1800) if self.section else (-420, 210)
            return {"x": round(max(-pr, min(pr, c["x"])), 1), "y": round(max(lo, min(hi, c["y"])), 1),
                    "zoom": round(max(1.0, min(2.4, c["zoom"])), 3)}
        return super().clamp_cam(c)

    def _cam_y(self, world_y: float, screen_frac: float, zoom: float) -> float:
        return world_y - (self.H * screen_frac - self.world["anchorY"]) / (self.world["base"] * zoom)

    def can_reblock(self) -> bool:
        return not (self.flat() or self.scroll or self.layout == "split")

    def own_focus(self, s: dict, beat: dict) -> bool:
        return super().own_focus(s, beat) and not (beat.get("stage") or {}).get("focus") and self.layout != "split"

    def group_shot(self, s: dict, recent: list[dict], beat: dict) -> bool:
        if self.flat() or self.scroll or self.layout == "split" or (beat.get("stage") or {}).get("focus"):
            return False
        return super().group_shot(s, recent, beat)

    def settled(self, bi: int, s: dict, cs: float) -> bool:
        return self.layout == "split" or any(c["beat"] == bi and abs(c["t"] - cs) < 0.01 for c in self.view["cutaways"])

    def _tight(self, bi: int, s: dict, base: float, last: float | None, spread: tuple[float, float]) -> float:
        """A zoom on a travelling camera that changes from beat to beat."""
        ask = {"wide": 0.0, "full": 0.25, "medium": 0.55, "close": 0.85, "insert": 1.0}[s["size"]]
        lo, hi = base * spread[0], base * spread[1]
        z = lo + (hi - lo) * ask
        if bi == 0:
            return lo
        if bi == len(self.story["beats"]) - 1:
            # Close on a wide view unless the beat before was already wide.
            return lo if last is None or last > lo + (hi - lo) * 0.3 else (lo + hi) / 2
        if last is not None and abs(z - last) < (hi - lo) * 0.3:
            z = hi if last < (lo + hi) / 2 else lo
        return z

    def shot_camera(self, bi, beat, s, cam, tr, cs, ce):
        st = beat.get("stage") or {}
        prev = self.shots[-1] if self.shots else None
        same = prev is not None and prev.get("set") == beat["set"]
        cut = next((c for c in self.view["cutaways"] if c["beat"] == bi and abs(c["t"] - cs) < 0.01), None)
        if cut or (prev and prev["beat"] == bi - 1 and self.view["cutaways"] and self.view["cutaways"][-1]["beat"] == bi - 1 and cs == self.spans[bi][0]):
            tr = "cut"
        zoom0 = 1.0
        if self.layout == "lanes":
            # Keep both lanes in frame; the camera only travels sideways.
            top = -self.gap - 420 * self.figure - 130 * self.figure
            bottom = 50
            share = 0.7 if self.aspect == "9:16" else 0.72
            fit = self.H * share / (bottom - top)
            zoom = max(0.5, min(1.6, fit / self.world["base"]))
            mid = 0.42 if self.aspect == "9:16" else 0.4
            y = self._cam_y((top + bottom) / 2, mid, zoom)
            x = None
            if self.multi and bi:
                last = prev["camera"]["to"]["zoom"] if prev else None
                z = self._tight(bi, s, zoom, last, (1.0, 1.3 if self.aspect == "9:16" else 1.2))
                f = s["focus"]
                target = (st.get("focus") or {}).get("target") or f
                if z > zoom * 1.08 and target in self.state and not st.get("cross"):
                    _, fy = self.focus_point(target, "medium")
                    centre = lerp_((top + bottom) / 2, fy, min(0.35, (z / zoom - 1) * 1.1))
                    y = self._cam_y(centre, mid, z)
                    x = lerp_(self.stage_x, self.focus_point(target, "medium")[0], 0.3)
                    zoom = z
            cam = self._follow_cam(bi, cam, y, zoom, cs, ce, x)
        elif self.section:
            ch = self.chambers.get(self.place_id)
            zoom0 = 1.0
            share = 0.72 if self.aspect == "9:16" else 0.74
            mid = 0.42 if self.aspect == "9:16" else 0.4
            if ch:
                lo, hi = ch["floor"] - ch["h"] - 60, ch["floor"] + 60
            else:
                lo, hi = SURFACE - 480 * self.figure - 80, SURFACE + 420 * self.figure
            left = self.stage_x - (ch["w"] / 2 if ch else 0)
            right = self.stage_x + (ch["w"] / 2 if ch else 0)
            cx = self.stage_x
            if not ch:
                shown = [c for c in self.chambers.values() if c["t"] is not None]
                group = [self.state[e]["x"] for e in beat["cast"] + beat["props"] if e in self.state and self.state[e]["visible"]]
                if shown:
                    # Back on the surface, stay near the chambers that were built.
                    first = min(shown, key=lambda c: c["floor"])
                    cx = (cx + first["x"]) / 2
                    if self.aspect == "9:16":
                        # Bring the cast above and the first chamber into one view.
                        lo, hi = SURFACE - 480 * self.figure - 80, first["floor"] + 60
                        gl, gr = min(group or [cx]) - 110 * self.figure, max(group or [cx]) + 110 * self.figure
                        left, right = min(gl, first["x"] - first["w"] / 2), max(gr, first["x"] + first["w"] / 2)
                        cx = (left + right) / 2
            for i in st.get("reveal", []):
                other = self.chambers.get(i)
                if other and abs(other["x"] - self.stage_x) < self.world["halfWidth"] * 1.4:
                    # Keep a newly revealed chamber in the same view when it fits.
                    lo2, hi2 = min(lo, other["floor"] - other["h"] - 40), max(hi, other["floor"] + 60)
                    l2, r2 = min(left, other["x"] - other["w"] / 2), max(right, other["x"] + other["w"] / 2)
                    if min(self.H * share / ((hi2 - lo2) * self.world["base"]), self.W * 0.92 / ((r2 - l2) * self.world["base"])) >= 0.62:
                        lo, hi, left, right = lo2, hi2, l2, r2
                        cx = (left + right) / 2
            top_zoom = 1.0 if self.aspect == "9:16" else 1.25
            zoom0 = max(0.62, min(top_zoom, self.H * share / ((hi - lo) * self.world["base"]),
                                  self.W * 0.92 / (max(1.0, right - left) * self.world["base"])))
            y = self._cam_y((lo + hi) / 2, mid, zoom0)
            target = (st.get("focus") or {}).get("target") or s["focus"]
            if self.multi and bi and not st.get("reveal") and target in self.state:
                last = prev["camera"]["to"]["zoom"] if prev else None
                z = self._tight(bi, s, zoom0, last, (1.0, 1.45))
                if z > zoom0 * 1.08:
                    fx, fy = self.focus_point(target, "medium")
                    k = min(0.6, (z / zoom0 - 1) * 1.3)
                    zoom0 = z
                    y = self._cam_y(lerp_((lo + hi) / 2, fy, k), mid, zoom0)
                    cx = lerp_(cx, fx, k)
            cam = self._follow_cam(bi, cam, y, zoom0, cs, ce, cx)
        elif self.scroll:
            zoom0 = min(1.25, cam["from"]["zoom"]) if s["size"] in ("wide", "full", "medium") else 1.35
            y = self._cam_y(-200, 0.5 if self.aspect == "9:16" else 0.52, zoom0)
            x = None
            if self.multi:
                last = prev["camera"]["to"]["zoom"] if prev else None
                zoom0 = self._tight(bi, s, 1.0, last, (1.0, 1.65))
                frac = 0.5 if self.aspect == "9:16" else 0.52
                target = (st.get("focus") or {}).get("target") or s["focus"]
                if target in self.state and zoom0 > 1.15:
                    fx, fy = self.focus_point(target, "medium")
                    y = self._cam_y(lerp_(-200, fy, 0.6), frac, zoom0)
                    x = lerp_(self.stage_x, fx, 0.5)
                else:
                    y = self._cam_y(-200, frac, zoom0)
            cam = self._follow_cam(bi, cam, y, zoom0, cs, ce, x)
        elif self.layout == "split":
            for k in ("from", "to"):
                cam[k]["zoom"] = min(cam[k]["zoom"], 1.4)
            cam["angle"] = "eye"
        else:
            ids = beat["cast"] + beat["props"]
            focus = st.get("focus") if cs == self.spans[bi][0] or not self.multi else None
            vary = s.get("vary")
            refocus = False
            if focus and focus["target"] in ids and focus["target"] in self.state and self.state[focus["target"]]["visible"]:
                if s["focus"] != focus["target"]:
                    s["focus"] = focus["target"]
                    refocus = True
                if s["size"] == "close" and focus["target"] in self.C:
                    s["size"] = "medium"
                    refocus = True
            prog = (self.comp.get("progression") or {}).get("target")
            if prog in self.C and prog in ids and s["focus"] in self.P and prog == self.comp.get("hero") and not focus \
                    and self.state[prog]["visible"] and self.P[s["focus"]]["cls"] in ("handheld", "small") \
                    and not vary and not (prev and prev["focus"] == prog):
                # A growing hero stays the subject over small hand props.
                s["focus"] = prog
                refocus = True
            if self.multi and self.pacing == "fast" and not vary and not focus and bi % 4 == 2 and s["focus"] in self.C \
                    and s["size"] in ("full", "medium") and not any(sh["size"] == "close" for sh in self.shots[-3:]):
                # A fast cut now and then lands on the face.
                s["size"] = "close"
                refocus = True
            if refocus:
                cam = self.camera(s, ids)
            if s["focus"] in self.P and ids and not cam.get("follow") and s["size"] in ("full", "medium") and not vary:
                # Pull a half-cropped character fully into the frame.
                for cid in beat["cast"]:
                    cst = self.state.get(cid)
                    if not cst or not cst["visible"]:
                        continue
                    if any(abs(abs(cst["x"] - cam[k]["x"]) - self.W / 2 / (self.world["base"] * cam[k]["zoom"])) < 140 for k in ("from", "to")):
                        s["size"] = "close" if prev and prev["size"] == "wide" else "wide"
                        cam = self.camera(s, [s["focus"], cid])
                        break
            closed = any(sh["size"] == "close" for sh in self.shots[-3:])
            if prog and s["focus"] == prog and s["size"] == "close" and prog in self.C and not vary \
                    and (not self.multi or closed or bi == 0 or beat["role"] in ("payoff", "ending")) \
                    and not (prev and prev["size"] == "medium" and prev["focus"] == prog):
                # Whole-body framing keeps the visible change readable.
                s["size"] = "medium"
                cam = self.camera(s, ids)
            if self.comp["captions"] == "punch":
                # Leave headroom for the large top captions.
                for k in ("from", "to"):
                    c = dict(cam[k])
                    c["y"] -= (self.H * 0.06) / (self.world["base"] * c["zoom"])
                    cam[k] = self.clamp_cam(c)
                    target = self.state.get(s["focus"])
                    if target and s["focus"] in self.C and s["size"] in ("full", "medium") and not cam.get("follow"):
                        # Whole figure between the top caption and the tracker card.
                        foot = 0.79 if self.comp.get("tracker") else 0.88
                        grow = 1.1 if prog == s["focus"] else 1.0
                        h = self.height_of(s["focus"]) * grow
                        fit = self.H * (foot - 0.22) / (h * self.world["base"])
                        z = round(max(1.0, min(cam[k]["zoom"], fit)), 3)
                        cam[k] = {"x": cam[k]["x"], "y": round(self._cam_y(target["y"], foot, z), 1), "zoom": z}
                        cam["framed"] = True
                if cam.get("framed"):
                    cam["angle"] = "eye"
            sg = next((x for x in self.signs if x["set"] == beat["set"]), None)
            who = self.state.get(s["focus"])
            show_sign = not self.multi or (bi % 3 == 0 or bi == len(self.story["beats"]) - 1 or not same) and cs == self.spans[bi][0]
            if sg and who and show_sign and not vary and not cam.get("follow") and s["size"] != "insert" and s["focus"] in self.C:
                off = sg["x"] - who["x"]
                if abs(off) < self.world["halfWidth"] * 1.4:
                    # Frame the sign, the subject and any small prop beside them together.
                    half_body = self.width_of(s["focus"]) * (0.7 if prog == s["focus"] else 0.55)
                    left = min(sg["x"] - 95, who["x"] - half_body)
                    right = max(sg["x"] + 95, who["x"] + half_body)
                    for pid in beat["props"]:
                        ps = self.state.get(pid)
                        if ps and ps["visible"] and not ps.get("holder") and self.P[pid]["cls"] in ("handheld", "small") \
                                and abs(ps["x"] - who["x"]) < self.world["halfWidth"] * 0.7:
                            pw = self.width_of(pid) * 0.6
                            left, right = min(left, ps["x"] - pw), max(right, ps["x"] + pw)
                    for k in ("from", "to"):
                        c = dict(cam[k])
                        fit = self.W * 0.94 / ((right - left) * self.world["base"])
                        z = round(max(1.0, min(c["zoom"], fit)), 3)
                        cam[k] = {"x": round((left + right) / 2, 1), "y": c["y"] if not cam.get("framed") else round(self._cam_y(who["y"], foot, z), 1), "zoom": z}
                    cam["ease"] = "smooth"
        if bi in self.variant or (bi - 1 in self.variant and same):
            tr = "fade" if prev and cs == self.spans[bi][0] else tr
        if self.pacing == "fast" and tr == "fade":
            tr = "cut"
        if self.mont and prev and tr != "glide" and not cam.get("continuous") and not s.get("vary"):
            self.cue(cs, BLOCK_SFX["cut"], 0.45)
        return cam, tr

    def _follow_cam(self, bi, cam, y, zoom, cs, ce, x=None):
        prev = self.shots[-1]["camera"]["to"] if self.shots and self.shots[-1]["set"] == self.story["beats"][bi]["set"] else None
        b0, b1 = self.spans[bi]
        x = self.stage_x if x is None else x
        lead = self.step * 0.35 if self.scroll and not self.section else 18
        drift = lead * ((ce - b0) / max(0.1, b1 - b0))
        to = {"x": round(x + drift, 1), "y": round(y, 1), "zoom": round(zoom, 3)}
        frm = dict(prev) if prev else {**to, "x": round(x - self.step * 0.3 - 20, 1)}
        glide = abs(frm["y"] - to["y"]) > 40 or self.section or abs(frm.get("zoom", zoom) - zoom) > 0.05
        return {"from": frm, "to": to, "ease": "settle" if glide else "linear",
                "move": "follow", "angle": "eye", "continuous": True}

    def compile(self) -> dict:
        self._prev_x = self._origin(0)
        self._offsets: dict[str, float] = {}
        self.signs: list[dict] = []
        self._sign_sets: set[str] = set()
        film = super().compile()
        comp, view = self.comp, self.view
        for sh in film["shots"]:
            st = self.story["beats"][sh["beat"]].get("stage") or {}
            if sh["beat"] in self.variant:
                sh["look_set"] = self.variant[sh["beat"]]
            if sh["camera"].get("continuous") and sh["transition"] == "glide":
                sh["transition"] = "cut"
            if self.layout == "split":
                sh["panes"] = st.get("panes") or [{"caption": "", "state": "active"}, {"caption": "", "state": "weak"}]
        sets = list(film["sets"]) + self.extra_sets
        film["sets"] = sets
        if self.mont:
            for sh in film["shots"]:
                sh["speaker"] = None
            film["sound"]["montage"] = True
        chambers = []
        for ch in self.chambers.values():
            if ch["t"] is None:
                continue
            chambers.append({k: v for k, v in ch.items() if k != "first"})
        chambers.sort(key=lambda c: c["t"])
        signs = self.signs
        tags = []
        for t in comp["tags"]:
            spec = self.C.get(t["id"]) or self.P.get(t["id"])
            if spec and t["id"] in self.state:
                tags.append({**t, "color": spec.get("shirt") or spec.get("color")})
        compose: dict[str, Any] = {
            "palette": comp["palette"], "layout": self.layout, "lighting": comp["lighting"], "hero": comp["hero"],
            "world": comp["world"], "material": comp.get("material"), "travel": comp["travel"],
            "extent": [round(self._origin(0)), round(self._origin(len(self.story["beats"]) - 1))],
            "figure": self.figure, "gap": self.gap, "surface": SURFACE if self.section else 0,
            "chambers": chambers, "bridges": self.bridges,
            "panes": comp["panes"], "focus": view["focus"], "cutaways": view["cutaways"],
            "progression": {**comp["progression"], "keys": view["progress"]} if comp.get("progression") else None,
            "tracker": {**comp["tracker"], "keys": view["counts"]} if comp.get("tracker") else None,
            "tags": tags, "signs": signs, "captions": comp["captions"], "loop": bool(comp.get("loop")),
        }
        if self.layout == "split":
            compose["split"] = "rows" if self.aspect != "16:9" else "cols"
        if self.layout == "lanes":
            compose["lanes"] = dict(self.start_lanes)
        film["compose"] = compose
        if comp["captions"] != "standard":
            film["captionY"] = self._caption_y()
        elif comp.get("tracker"):
            film["captionY"] = min(film["captionY"], 0.74 if self.aspect == "9:16" else 0.78)
        film["checks"] = check_film(film, self.problems, self.fixes)
        return film

    def _make_room(self, beat: dict, t0: float) -> None:
        """Shift a lone cast toward one side so a wall sign has clear space."""
        live = [e for e in beat["cast"] + beat["props"] if e in self.state and self.state[e]["visible"] and not self.state[e].get("holder")]
        if len(beat["cast"]) != 1 or any(self.P[p]["cls"] not in ("handheld", "small") for p in beat["props"]):
            return
        half = self.world["halfWidth"]
        if self.aspect != "9:16":
            return
        hero = self.state[beat["cast"][0]] if beat["cast"][0] in self.state else None
        if not hero or abs(hero["x"]) > half * 0.35:
            return
        props = [p for p in beat["props"] if p in live]
        side = -1 if props and sum(self.state[p]["x"] for p in props) / len(props) < hero["x"] else 1
        nx = side * half * 0.12
        self._nudge(beat["cast"][0], t0, nx)
        if props:
            pid = props[0]
            self._nudge(pid, t0, nx + side * (self.width_of(beat["cast"][0]) * 0.6 + self.width_of(pid) * 0.5))

    def _nudge(self, eid: str, t0: float, x: float) -> None:
        track = self.actors[eid] if eid in self.C else self.objects[eid]
        place = next((e for e in reversed(track["events"]) if e["k"] == "place" and e["t"] >= t0 - 0.001), None)
        if place is not None:
            place["x"] = round(x, 1)
        elif not any(e["k"] in ("move", "place") for e in track["events"]):
            track["x"] = round(x, 1)
        else:
            return
        self.state[eid]["x"] = round(x, 1)

    def _sign_x(self, bi: int, others: list[float]) -> float:
        """The in-frame spot farthest from the beat's cast and props."""
        beat = self.story["beats"][bi]
        t0, t1 = self.spans[bi]
        busy = list(others)
        for eid in beat["cast"] + beat["props"]:
            tr = self.actors.get(eid) or self.objects.get(eid)
            if not tr:
                continue
            x = tr["x"]
            for e in tr["events"]:
                if e["t"] > t0 + (t1 - t0) * 0.6:
                    break
                if e["k"] in ("move", "place") and "x" in e:
                    x = e["x"]
            busy.append(x)
        half = self.world["halfWidth"]
        o = self._origin(bi)
        reach = max(60.0, half - 110) if self.aspect == "9:16" else half * 0.72
        cands = [o + reach * f / 8 for f in range(-8, 9)]
        return max(cands, key=lambda c: (min((abs(c - b) for b in busy), default=1e3), -abs(c - o)))

    def _caption_y(self) -> float:
        style = self.comp["captions"]
        tall = self.aspect == "9:16"
        if style == "punch":
            return 0.13 if tall else 0.12
        base = 0.8 if tall else 0.88
        if self.layout == "lanes" or self.section:
            base = 0.87 if tall else 0.9
        if self.comp.get("tracker"):
            base -= 0.08 if tall else 0.12
        return base

    def captions(self) -> list[dict]:
        style = self.comp["captions"]
        if style == "standard" and not self.mont:
            return super().captions()
        out = []
        for bi, beat in enumerate(self.story["beats"]):
            b0, b1 = self.spans[bi]
            ws = self.words[bi]
            key = (beat.get("stage") or {}).get("keyword") or infer_keyword(beat["narration"])
            keys = {norm_word(k) for k in tokenize(key)}
            marked = [{**w, "k": norm_word(w["w"]) in keys} for w in ws]
            if self.mont:
                out.append(self._cap(marked, b0, b1, style))
                continue
            if style == "lead_in":
                groups = self._phrases(marked, 7)
            elif style == "punch":
                groups = self._phrases(marked, 3 if self.aspect == "9:16" else 4)
            else:
                groups = self._phrases(marked, 5 if self.aspect == "9:16" else 7)
            for gi, g in enumerate(groups):
                end = groups[gi + 1][0]["s"] if gi + 1 < len(groups) else min(b1, g[-1]["e"] + 0.45)
                out.append(self._cap(g, max(b0, g[0]["s"]), max(end, g[-1]["e"]), style))
        for a, b in zip(out, out[1:]):
            a["e"] = min(a["e"], b["s"])
        return [c for c in out if c["e"] > c["s"]]

    @staticmethod
    def _phrases(ws: list[dict], limit: int) -> list[list[dict]]:
        groups, cur = [], []
        for w in ws:
            cur.append(w)
            if len(cur) >= limit or re.search(r"[.!?;:।。！？]$", w["w"]):
                groups.append(cur)
                cur = []
        if cur:
            if groups and len(cur) == 1 and len(groups[-1]) < limit + 1:
                groups[-1] += cur
            else:
                groups.append(cur)
        return groups

    @staticmethod
    def _cap(ws: list[dict], s: float, e: float, style: str) -> dict:
        ws = [dict(w) for w in ws]
        if not any(w.get("k") for w in ws):
            k = norm_word(infer_keyword(" ".join(w["w"] for w in ws)))
            for w in reversed(ws):
                if norm_word(w["w"]) == k:
                    w["k"] = True
                    break
        cap: dict[str, Any] = {"s": round(s, 3), "e": round(e, 3), "words": ws}
        if style == "lead_in":
            # Split so the keyword and what follows it form the large line.
            idx = next((i for i, w in enumerate(ws) if w.get("k")), len(ws) - 1)
            if len(ws) - idx > 3:
                idx = max(idx, len(ws) - 2)
            cap["split"] = idx if idx > 0 else 0
        return cap
