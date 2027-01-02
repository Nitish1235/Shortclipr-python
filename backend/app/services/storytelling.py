"""Storyline and spoken-script writing for the 2D animation pipeline.

The script is written and checked on its own before any visual direction, so
the story is not squeezed into the same prompt as palettes and staging.
"""
from __future__ import annotations

import json
import re
from typing import Any

from .visual_languages import CONTENT_MODES, normalize_content_mode
from .voices import DEEPGRAM_VOICES, VOICE_BY_ID, normalize_text_for_tts, resolve_deepgram_voice_id

ARCS = {
    "story": ("hook", "want", "obstacle", "escalation", "turn", "payoff", "ending"),
    "human_behavior": ("hook", "situation", "hidden_cause", "inside", "consequence", "insight", "ending"),
    "explainer": ("hook", "question", "concept", "mechanism", "evidence", "takeaway", "ending"),
    "history": ("hook", "context", "decision", "event", "consequence", "significance", "ending"),
    "data": ("hook", "measure", "evidence", "comparison", "implication", "takeaway", "ending"),
    "motivation": ("hook", "struggle", "action", "setback", "change", "takeaway", "ending"),
    "promo": ("hook", "problem", "solution", "proof", "cta", "ending"),
}
MODE_GUIDE = {
    "story": "Tell a journey. If the topic already names the subjects and the place, keep them and invent the missing events: what is wanted, what blocks it, the turn, and where it arrives. If the topic is thin, vague, or badly worded, invent the plot, the subjects, and the place yourself, then tell that story clearly. A person appears when the topic names one, or when a thin topic needs someone to carry the journey.",
    "human_behavior": "Open inside a moment the viewer has lived, reveal the hidden reason, show what it does, then give one concrete thing to try. Use a person only when the idea is clearer as someone living it. A list, habit loop, or diagram can carry the film with no character.",
    "explainer": "Open on one surprising question, answer it step by step with real cause and effect you can picture, and close with the one idea worth remembering. The subject itself is the star; add people only when the topic is about people.",
    "history": "Open on the most dramatic true moment, then follow the events, places, and decisions that led there, and close on why it still matters. People appear only when they act in the story.",
    "data": "Open on one striking number, show the real things it measures growing, shrinking, or moving, and close on what it means for the viewer. Numbers become visible objects, not people.",
    "motivation": "Show a concrete struggle and a visible change. Use a person only when the topic needs one; otherwise let the situation, objects, or a clear visual structure carry it. Use actions over slogans.",
    "promo": "Show the problem, then the product solving it, and end with a short call to action. Use only claims from the topic. People appear only when the product is used by someone.",
}
ENERGIES = ("curious", "punchy", "dramatic", "warm", "tense")
ROLES = sorted({r for arc in ARCS.values() for r in arc})
_LANGS = {"english": "en", "spanish": "es", "french": "fr", "german": "de", "italian": "it", "dutch": "nl", "japanese": "ja"}


def lang_of(language: str | None) -> str:
    low = str(language or "en").strip().lower()
    for name, code in _LANGS.items():
        if name in low:
            return code
    return low[:2] or "en"


def lang_name(language: str) -> str:
    code = lang_of(language)
    return next((n.title() for n, c in _LANGS.items() if c == code), str(language or "English"))


def count_words(text: str) -> int:
    cjk = len(re.findall(r"[\u3040-\u30ff\u4e00-\u9fff]", text))
    if cjk:
        return max(1, round(cjk / 2.2))
    return len(re.findall(r"\S+", text))


def arc_for(mode: str, n: int) -> list[str]:
    """Spread a mode's story arc across n beats."""
    arc = ARCS.get(mode, ARCS["explainer"])
    if n <= 1:
        return [arc[0]] * max(0, n)
    if n <= len(arc):
        return [arc[round(i * (len(arc) - 1) / (n - 1))] for i in range(n)]
    # Stretch the build-up; the hook, turn, payoff and ending stay single beats.
    fixed = {"hook", "turn", "payoff", "ending"}
    build = [r for r in arc if r not in fixed]
    counts = {r: 1 for r in arc}
    for k in range(n - len(arc)):
        counts[build[1 + k % (len(build) - 1)] if len(build) > 1 else build[0]] += 1
    return [r for r in arc for _ in range(counts[r])]


def voice_menu(language: str) -> list[dict[str, str]]:
    code = lang_of(language)
    voices = [v for v in DEEPGRAM_VOICES if v["id"] != "ai_auto" and v.get("lang_code") == code]
    if not voices:
        voices = [v for v in DEEPGRAM_VOICES if v.get("lang_code") == "en" and v["id"] != "ai_auto"]
    return voices


_BRIEF_FIELD_KEYS = (
    "TOPIC", "ANGLE", "HOOK", "STORY CONCEPT", "NARRATIVE DIRECTION", "TOPIC VISUAL DIRECTION",
)


def film_topic(brief: str) -> str:
    """Return the subject a viewer should recognize, including labeled automation briefs."""
    text = str(brief or "").strip()
    if not text:
        return ""
    fields: dict[str, str] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        label = key.strip().upper()
        if label in _BRIEF_FIELD_KEYS and value.strip():
            fields[label] = value.strip()
    if "TOPIC" not in fields:
        return text
    parts = [fields["TOPIC"]]
    for label in ("ANGLE", "HOOK", "STORY CONCEPT", "NARRATIVE DIRECTION", "TOPIC VISUAL DIRECTION"):
        if fields.get(label) and fields[label] not in parts:
            parts.append(fields[label])
    return " — ".join(parts)


def story_prompt(brief: str, duration: int, language: str, n: int, lo: int, hi: int, voice_id: str, hint: str = "") -> tuple[str, str]:
    auto = (voice_id or "").strip().lower() in {"", "ai_auto", "auto"}
    language = lang_name(language)
    modes = "\n".join(f"- `{m}`: {MODE_GUIDE[m]} Arc: {' → '.join(arc_for(m, n))}." for m in CONTENT_MODES)
    if auto:
        menu = "\n".join(f"- {v['id']}: {v['name']}, {v['gender']}, {v['age_group']}, {v.get('accent', '')}. {v['description']}" for v in voice_menu(language))
        casting = (
            "VOICE CASTING\nChoose one narrator voice that fits the tone. When characters speak, give each speaking character a different voice "
            "that fits their age, gender and personality.\n" + menu
        )
    else:
        casting = f"VOICE CASTING\nThe user chose `{voice_id}`. Use it for every line."
    system = f"""You are the head writer of a short-form animation studio. Write the storyline and the exact spoken script for a {duration}-second animated film. A visual director will stage it afterwards, so focus only on the story and how it sounds.

PICK THE MODE that matches what the user asked for:
{modes}

STORYLINE
- First sketch three different angles on the topic, then develop the strongest one. For a fact/explainer topic, pick the angle that builds real understanding with the clearest visual evidence. For a story topic that already describes a scene, stay inside that scene. For a thin or messy topic, invent the scene first.
- One clear throughline matched to `content_mode` (do NOT force every topic into a fictional mini-drama):
  - `story`: goal → obstacle → escalation → turn → payoff. Link beats with "but" and "so", raise the stakes so each beat is bigger, closer, or more surprising, and plant one concrete detail early to pay off near the end.
  - `explainer`: intriguing observation → question → mechanism → evidence → clear takeaway. Address any common viewer misconception when useful; do NOT invent a fictional obstacle or dramatic twist.
  - `history`: important moment → context → decisions → consequences → significance. Keep chronology and facts accurate.
  - `data`: surprising number → what it measures → evidence → comparison → implication.
  - `human_behavior`: relatable experience → hidden cause → internal process → consequence → useful insight.
  - `motivation`: concrete struggle → action → setback → visible change → takeaway.
  - `promo`: problem → solution → proof → short call to action.
- WHEN THE TOPIC ALREADY GIVES A SCENE: Keep the subjects, the place, and the journey the user named. You still invent the missing events, because one sentence is not a whole film: what the subject is trying to do, what goes wrong, the turn, and how it arrives. Do not swap that scene for a different plot, a moral, or a new destination. "A paper boat carries a letter across a stormy sea" stays the boat, the letter, and the sea. A wave, a near loss, and the arrival can be invented. A girl, a lighthouse keeper, and a puddle replace the scene.
- WHEN THE TOPIC IS THIN, VAGUE, OR IMPROPER: A fragment, a single word, a typo, or a messy brief is not enough for a film. Invent a clear plot, concrete subjects, a place, a want, an obstacle, and an ending that still belongs to what the user meant. Do not lecture about the word, and do not leave the film empty.
- Tell the piece in order, the way you would say it aloud. Each line is one clear moment. Do not stack two images in one line.
- One narrator voice tells a story, unless the topic is a conversation. Do not drop a character's spoken line into the narrator's mouth.
- The last line completes what the opening promised (resolution for `story`, key takeaway for `explainer`/`data`/`motivation`, significance for `history`, insight for `human_behavior`, CTA for `promo`). Do not invent a new setting for the ending.
- The first line drops the viewer into the most striking moment, observation, or claim of the topic. It must make someone want the next line.
- Every beat must advance understanding or the story — a beat that only restates the last one is wasted.
- Use concrete pictures instead of abstractions: name the real object, place, creature, or action, and give one vivid detail per beat.
- CHARACTERS ARE OPTIONAL. Add characters when the topic names a person or creature, is about people, or a thin topic needs someone to carry the story. A story that already names its subject, such as a boat, a place, or a creature, does not need an extra invented person standing beside it. Explainers, data, and how-things-work topics usually need no characters at all: follow the subject itself. Never add a generic presenter, host, or mascot. Use `"characters": []` when there are none.
- Stay faithful to the user's topic. If the user supplied a script or specific events, keep them.
- For facts, use only well-established information. Never invent statistics, prices or quotes.

SPOKEN SCRIPT
- Write exactly {n} beats and {lo} to {hi} words in total, in {language}. Each beat is about {round((lo + hi) / 2 / n)} words.
- The first line starts in the middle of something concrete. No greetings, no "in this video", no "did you know".
- Write for the ear: short sentences, active verbs, everyday words, contractions where natural.
- Vary the rhythm. Mix a very short punchy line with a longer one, and end key beats on the word that carries the meaning.
- In an explainer or data film, speak to the viewer directly when it helps ("Your phone does this every second"), without filler. In a story, do not address the viewer.
- Sound like someone telling the story: everyday words, one picture per sentence. Avoid packed literary lines such as "its wax seal guards the folded letter within".
- Each beat is one or two complete sentences ending with punctuation. Use commas and full stops to shape the rhythm.
- Spell out symbols, abbreviations and units the way they are spoken.
- No stage directions, brackets, emoji, speaker names or quotation marks around a line.
- In `human_behavior` or `story`, let characters say some lines themselves only when the film actually has speaking characters, or when a story is a conversation. A character's line is only their own words. Otherwise the narrator tells the whole story.
- The last line lands the payoff and echoes the opening. Never end with "like and subscribe".
- `trigger_word` is the single most visual word copied exactly from that beat's text.
- `shows` describes what changes on screen during the line: what the subject does, what transforms, or what is revealed. The picture must move the story forward.

{casting}
{('HINT: ' + hint) if hint else ''}

Return STRICT JSON only:
{{"title":"short title","content_mode":"{'|'.join(CONTENT_MODES)}",
"angles":["angle 1","angle 2","angle 3"],
"storyline":{{"logline":"one sentence","hook":"the opening question or image","stakes":"what could be lost or what is unknown","turn":"the moment things change","payoff":"how the opening is answered","tone":"the narrator's attitude"}},
"characters":[{{"id":"snake_case","name":"Name","who":"who they are and what they want","voice_id":"voice id"}}],
"narrator_voice":"voice id",
"beats":[{{"role":"{'|'.join(ROLES)}","speaker":"narrator or a character id","energy":"{'|'.join(ENERGIES)}","text":"spoken line","trigger_word":"word","shows":"what the viewer sees during this line"}}]}}"""
    topic = film_topic(brief)
    user = f"TOPIC: {topic}\nDURATION: {duration} seconds\nLANGUAGE: {language}\nBEATS: {n}\nWORDS: {lo}-{hi}"
    if topic != str(brief or "").strip():
        user += f"\nFULL BRIEF:\n{brief}"
    return system, user


def edit_prompt(brief: str, story: dict, issues: list[str], language: str, lo: int, hi: int) -> tuple[str, str]:
    language = lang_name(language)
    system = f"""You are a script editor for short animated films. Improve this spoken script and return exactly {len(story['beats'])} lines in the same order.

- Fix every listed problem.
- Keep each line's meaning, speaker and what it shows, so the visuals still match.
- Make the opening sharper, the links between lines causal, the middle build, and the ending land.
- If the topic already named a scene, keep those subjects, that place, and that journey. If the topic was thin, keep the plot you invented and make it clearer. Do not drift into a new setting.
- Write for the ear in {language}, {lo} to {hi} words in total.
- Keep lines that are already strong.

Return STRICT JSON only: {{"beats":[{{"text":"spoken line","trigger_word":"word from that line"}}]}}"""
    lines = [{"role": b["role"], "speaker": b["speaker"], "text": b["text"], "shows": b["shows"]} for b in story["beats"]]
    user = (f"TOPIC: {brief}\nSTORYLINE: {json.dumps(story['storyline'], ensure_ascii=False)}\n"
            f"PROBLEMS: {json.dumps(issues, ensure_ascii=False)}\nSCRIPT: {json.dumps(lines, ensure_ascii=False)}")
    return system, user


def _s(v: Any, limit: int = 300) -> str:
    return str(v).strip()[:limit] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""


def _id(v: Any) -> str:
    return re.sub(r"[^a-z0-9_]+", "_", _s(v, 40).lower()).strip("_")


def speakable(text: str, language: str = "en", names: tuple[str, ...] = ()) -> str:
    """Prepare one line for TTS: expand symbols and make sure it ends a sentence."""
    t = str(text or "").strip()
    for name in names:
        if name:
            t = re.sub(rf"^{re.escape(name)}\s*:\s+", "", t, flags=re.IGNORECASE)
    # Keep a meaningful lead-in such as "Remember: ..." that TTS cleaning would drop.
    m = re.match(r"^([A-Z][a-z]{1,18})\s*:\s+", t)
    if m and m.group(1).lower() not in {"narrator", "voiceover", "scene", "shot", "beat", "visual", "action", "audio", "sfx"}:
        t = f"{m.group(1)}, {t[m.end():]}"
    t = re.sub(r"\*\*([^*]+)\*\*", r"\1", t)
    t = normalize_text_for_tts(t)
    t = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]", "", t).strip()
    if not t:
        return ""
    if lang_of(language) == "en":
        t = re.sub(r"(\d)\s*%", r"\1 percent", t)
        t = t.replace(" & ", " and ")
        t = re.sub(r"\be\.g\.", "for example", t)
        t = re.sub(r"\bi\.e\.", "that is", t)
        t = re.sub(r"\bvs\.?\s", "versus ", t)
    t = re.sub(r"(\d)\s*[–—-]\s*(\d)", r"\1 to \2", t) if lang_of(language) == "en" else t
    t = re.sub(r"\s*[—–]\s*", ", ", t)
    t = re.sub(r"\.{4,}", "...", t)
    t = re.sub(r"\s+([,.!?;:])", r"\1", t)
    t = re.sub(r",\s*,", ",", t).strip(" ,")
    if t and t.rstrip('"”’\'')[-1:] not in tuple(".!?…。！？।"):
        t = t.rstrip(",;:") + ("。" if lang_of(language) == "ja" else ".")
    return t


def pick_trigger(text: str, wanted: str) -> str:
    words = re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", text)
    if not words:
        return ""
    w = re.sub(r"[^\w'’-]", "", wanted or "").lower()
    for word in words:
        if word.lower() == w:
            return word
    stop = {"the", "and", "that", "this", "with", "from", "into", "their", "there", "they", "what", "when", "your", "about", "because"}
    cands = [x for x in words if x.lower() not in stop] or words
    return max(cands, key=len)


def validate_story(data: dict, n: int, minimum: int, language: str, voice_id: str) -> dict | None:
    raw = data.get("beats") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return None
    mode = normalize_content_mode(data.get("content_mode"))
    sl = data.get("storyline") if isinstance(data.get("storyline"), dict) else {}
    storyline = {k: _s(sl.get(k)) for k in ("logline", "hook", "stakes", "turn", "payoff", "tone")}
    auto = (voice_id or "").strip().lower() in {"", "ai_auto", "auto"}
    menu = [v["id"] for v in voice_menu(language)]
    default = resolve_deepgram_voice_id(voice_id, language)
    narrator = _s(data.get("narrator_voice"), 60) if auto else default
    if auto and narrator not in menu:
        narrator = default if default in menu else menu[0]

    chars: dict[str, dict] = {}
    used = {narrator}
    for c in (data.get("characters") if isinstance(data.get("characters"), list) else [])[:3]:
        if not isinstance(c, dict):
            continue
        cid = _id(c.get("id") or c.get("name"))
        if not cid or cid == "narrator" or cid in chars:
            continue
        vid = _s(c.get("voice_id"), 60)
        if not auto:
            vid = default
        elif vid not in menu or vid in used:
            free = [m for m in menu if m not in used]
            want = VOICE_BY_ID.get(vid, {}).get("gender")
            vid = next((m for m in free if want and VOICE_BY_ID[m]["gender"] == want), free[0] if free else narrator)
        used.add(vid)
        chars[cid] = {"id": cid, "name": _s(c.get("name"), 40) or cid, "who": _s(c.get("who")), "voice_id": vid}

    names = tuple(x for c in chars.values() for x in (c["id"], c["name"]))
    beats = []
    for b in raw[:12]:
        if not isinstance(b, dict):
            continue
        text = speakable(_s(b.get("text"), 600), language, names)
        if not text:
            continue
        sp = _id(b.get("speaker")) or "narrator"
        if sp not in chars:
            sp = next((c["id"] for c in chars.values() if _id(c["name"]) == sp), "narrator")
        energy = _s(b.get("energy"), 20).lower()
        beats.append({
            "role": _s(b.get("role"), 20).lower(),
            "speaker": sp,
            "voice_id": chars[sp]["voice_id"] if sp in chars else narrator,
            "energy": energy if energy in ENERGIES else "curious",
            "text": text,
            "trigger_word": pick_trigger(text, _s(b.get("trigger_word"), 40)),
            "shows": _s(b.get("shows")),
        })
    if len(beats) < minimum:
        return None
    arc = arc_for(mode, len(beats))
    allowed_roles = set(ARCS.get(mode, ARCS["explainer"]))
    for i, b in enumerate(beats):
        if b["role"] not in allowed_roles or i == 0 or i == len(beats) - 1:
            b["role"] = arc[i]
    return {
        "title": _s(data.get("title"), 76),
        "content_mode": mode,
        "storyline": storyline,
        "characters": list(chars.values()),
        "narrator_voice": narrator,
        "beats": beats,
    }


def _topic_words(brief: str) -> list[str]:
    stop = {"a", "an", "the", "and", "or", "of", "to", "in", "on", "across", "through", "with", "from", "into", "over", "for", "is", "are", "was", "were", "be", "carries", "carry", "about"}
    words = []
    for raw in re.findall(r"[a-z]+", brief.lower()):
        stem = raw[:-1] if raw.endswith("s") and len(raw) > 4 else raw
        if stem not in stop and len(stem) > 2 and stem not in words:
            words.append(stem)
    return words


def script_issues(story: dict, n: int, lo: int, hi: int, brief: str = "") -> list[str]:
    issues = []
    beats = story["beats"]
    total = sum(count_words(b["text"]) for b in beats)
    if total > hi * 1.08:
        issues.append(f"The script has {total} words; shorten it to {lo}-{hi}.")
    elif total < lo * 0.85:
        issues.append(f"The script has {total} words; expand it to {lo}-{hi}.")
    per = hi / max(1, len(beats))
    for i, b in enumerate(beats):
        w = count_words(b["text"])
        if w > per * 1.8:
            issues.append(f"Line {i + 1} is too long ({w} words).")
        if i and b["text"].lower() == beats[i - 1]["text"].lower():
            issues.append(f"Line {i + 1} repeats the previous line.")
    if re.match(r"(?i)(welcome|hello|hi |hey guys|in this video|today we|did you know)", beats[0]["text"]):
        issues.append("The opening line is a generic introduction; start in the action.")
    if re.search(r"(?i)like and subscribe|smash that|hit the bell", beats[-1]["text"]):
        issues.append("The ending is a generic call to subscribe.")
    topic = _topic_words(film_topic(brief) or brief)
    if len(topic) >= 3:
        spoken = " ".join(b["text"] for b in beats).lower()
        missing = [w for w in topic if w not in spoken and w + "s" not in spoken]
        if len(missing) > len(topic) // 2:
            issues.append("The script left the user's topic. Keep these subjects and say them: " + ", ".join(topic) + ".")
    return issues


def apply_edit(story: dict, data: dict, language: str, n: int, lo: int, hi: int, brief: str = "") -> dict:
    lines = data.get("beats") if isinstance(data, dict) else None
    if not isinstance(lines, list) or len(lines) != len(story["beats"]):
        return story
    new = []
    for b, ln in zip(story["beats"], lines):
        ln = ln if isinstance(ln, dict) else {"text": ln}
        text = speakable(_s(ln.get("text"), 600), language)
        if not text:
            return story
        new.append({**b, "text": text, "trigger_word": pick_trigger(text, _s(ln.get("trigger_word"), 40) or b["trigger_word"])})
    edited = {**story, "beats": new}
    before, after = script_issues(story, n, lo, hi, brief), script_issues(edited, n, lo, hi, brief)
    if len(after) != len(before):
        return edited if len(after) < len(before) else story
    mid = (lo + hi) / 2
    gap = lambda st: abs(sum(count_words(b["text"]) for b in st["beats"]) - mid)
    return edited if gap(edited) <= gap(story) else story


def lock_script(data: dict, story: dict) -> dict:
    """Put the approved script into the creative director's output."""
    raw = data.get("beats") if isinstance(data.get("beats"), list) else []
    out = []
    for i, sb in enumerate(story["beats"]):
        cb = dict(raw[i]) if i < len(raw) and isinstance(raw[i], dict) else {}
        cb.update({
            "index": i, "speaker": sb["speaker"], "voice_id": sb["voice_id"], "energy": sb["energy"],
            "text": sb["text"], "trigger_word": sb["trigger_word"], "story_role": sb["role"],
        })
        if not cb.get("visual_proof"):
            cb["visual_proof"] = sb["shows"]
        out.append(cb)
    data = dict(data)
    data["beats"] = out
    data["content_mode"] = story["content_mode"]
    data["title"] = story["title"] or data.get("title")
    data["core_premise"] = story["storyline"].get("logline") or data.get("core_premise")
    data["voice_cast"] = [{"speaker": "narrator", "voice_id": story["narrator_voice"], "role": "narrator"}] + [
        {"speaker": c["id"], "voice_id": c["voice_id"], "role": "character"} for c in story["characters"]]
    return data


PAUSE_MS = {"hook": 220, "turn": 260, "payoff": 240, "escalation": 120}


def delivery(beats: list[dict], duration: int) -> list[dict]:
    """Group consecutive lines by the same speaker so the voice keeps its flow."""
    total = sum(count_words(b["text"]) for b in beats) or 1
    # Speed up slightly when the script would run past the end of the film.
    speed = max(1.0, min(1.15, (total / 2.5) / max(1.0, duration - 0.6)))
    groups: list[dict] = []
    for i, b in enumerate(beats):
        role = b.get("story_role") or ""
        pause = PAUSE_MS.get(role, 160)
        if i + 1 < len(beats) and beats[i + 1].get("story_role") in ("turn", "payoff"):
            pause = max(pause, 280)
        last = groups[-1] if groups else None
        if (last and last["speaker"] == b["speaker"] and last["voice_id"] == b["voice_id"]
                and role not in ("turn", "payoff") and beats[i - 1].get("story_role") != "hook"
                and len(last["text"]) + len(b["text"]) < 1800):
            last["text"] += " " + b["text"]
            last["beats"].append({"index": b["index"], "words": count_words(b["text"])})
            last["pause_after_ms"] = pause
            continue
        groups.append({
            "beat_index": b["index"], "speaker": b["speaker"], "voice_id": b["voice_id"], "text": b["text"],
            "speed": round(speed, 2), "pause_after_ms": pause,
            "beats": [{"index": b["index"], "words": count_words(b["text"])}],
        })
    if groups:
        groups[-1]["pause_after_ms"] = 0
    return groups
