"""DeepSeek 5-stage unconstrained high-craft planner: Story, Narration, Art Direction, Visual Bible & Shot List."""
from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, Awaitable, Callable

from openai import AsyncOpenAI

from ..core.config import Settings
from .animation_contracts import STYLE_IDS, validate_scene_plan, validate_visual_bible, validate_visual_direction
from .art_direction import build_art_direction
from .style_registry import apply_visual_direction, extract_caption_style, resolve_visual_style
from .video_formats import apply_format_prompt_override, resolve_video_format
from .voices import catalog_for_prompt, normalize_text_for_tts, resolve_deepgram_voice_id

logger = logging.getLogger(__name__)


def _compact_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _close_truncated_json(text: str) -> str:
    """Close unclosed quotes/brackets/braces when a model stops 1–2 delimiters short at EOF."""
    s = text.strip()
    in_string = False
    escape = False
    stack: list[str] = []
    for ch in s:
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            stack.append("}")
        elif ch == "[":
            stack.append("]")
        elif ch in ("}", "]") and stack and stack[-1] == ch:
            stack.pop()
    if in_string:
        s += '"'
    s = re.sub(r",\s*$", "", s)
    if stack:
        s += "".join(reversed(stack))
    return s


def _parse_json_object(raw: str) -> dict[str, Any]:
    """Parse a JSON object robustly, recovering from markdown fences, trailing commas, or missing EOF braces."""
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*\n([\s\S]*?)\n```", text, re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()
    elif text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text).strip()

    candidates = [text]
    first_brace = text.find("{")
    if first_brace > 0:
        candidates.append(text[first_brace:])

    last_err: Exception | None = None
    for candidate in candidates:
        for attempt_text in (
            candidate,
            re.sub(r",(\s*[}\]])", r"\1", candidate),
            _close_truncated_json(re.sub(r",(\s*[}\]])", r"\1", candidate)),
        ):
            try:
                parsed = json.loads(attempt_text)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError as exc:
                last_err = exc
    if last_err is not None:
        raise last_err
    raise ValueError("DeepSeek stage must return a JSON object")


async def _gather_cancel_siblings(*coroutines):
    """Cancel sibling planner stages immediately if one fails so no stray TTS starts."""
    tasks = [asyncio.create_task(coro) for coro in coroutines]
    try:
        return await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise


class DeepSeekStoryPlanner:
    """Runs 5 focused, unconstrained LLM stages to build a cohesive 30 FPS film plan.

    Stages:
      1. Story Blueprint (pure narrative arc, fidelity to user's topic, zero filler)
      2. Storyteller Narration (one continuous natural spoken script)  ┐ parallel
      3. Art Direction (unconstrained topic-native style & palette)    ┘ (+ early TTS overlap)
      4. Visual Bible (rich worlds, unmistakable characters/faces, real internal structure)
      5. Shot List (free cinematic framing, natural motion, full visual richness)
    """

    def __init__(self, settings: Settings):
        self.model = settings.OPENAI_LUNA_MODEL or "gpt-6-luna"
        self.enable_thinking = False
        self.reasoning_effort = "none"
        self.max_output_tokens = settings.DEEPSEEK_PLAN_MAX_OUTPUT_TOKENS
        self.client = (
            AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY,
                timeout=240.0,
                max_retries=0,
            )
            if settings.OPENAI_API_KEY else None
        )

    async def _json_completion(
        self,
        *,
        stage: str,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
    ) -> dict[str, Any]:
        if self.client is None:
            raise RuntimeError("OPENAI_API_KEY is not configured")

        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
            "max_completion_tokens": min(self.max_output_tokens, max_tokens),
            "reasoning_effort": self.reasoning_effort,
        }

        last_error: Exception | None = None
        for attempt in range(2):
            try:
                response = await self.client.chat.completions.create(**kwargs)
            except Exception as api_err:
                if "reasoning_effort" in str(api_err) and "reasoning_effort" in kwargs:
                    kwargs.pop("reasoning_effort", None)
                    response = await self.client.chat.completions.create(**kwargs)
                else:
                    raise
            choice = response.choices[0] if response.choices else None
            message = choice.message if choice else None
            raw = (message.content or "").strip() if message else ""
            usage = response.usage
            usage_info = {
                "prompt_tokens": getattr(usage, "prompt_tokens", None),
                "completion_tokens": getattr(usage, "completion_tokens", None),
                "reasoning_tokens": getattr(getattr(usage, "completion_tokens_details", None), "reasoning_tokens", None),
            }
            logger.info(
                "deepseek.story.stage_response",
                extra={
                    "stage": stage,
                    "attempt": attempt + 1,
                    "model": self.model,
                    "thinking_enabled": self.enable_thinking,
                    "reasoning_effort": self.reasoning_effort if self.enable_thinking else "none",
                    "finish_reason": getattr(choice, "finish_reason", None),
                    **usage_info,
                },
            )
            if not raw:
                finish_reason = getattr(choice, "finish_reason", None)
                last_error = RuntimeError(
                    f"DeepSeek returned empty JSON for stage '{stage}' "
                    f"(finish_reason={finish_reason}, usage={usage_info}, response_id={getattr(response, 'id', None)})"
                )
                if attempt == 0:
                    logger.warning("deepseek.story.stage_retry", extra={"stage": stage, "reason": "empty_json"})
                    continue
                raise last_error
            try:
                return _parse_json_object(raw)
            except (json.JSONDecodeError, ValueError) as exc:
                last_error = RuntimeError(
                    f"DeepSeek returned invalid JSON for stage '{stage}' "
                    f"(finish_reason={getattr(choice, 'finish_reason', None)}, content_chars={len(raw)}, usage={usage_info})"
                )
                if attempt == 0:
                    logger.warning(
                        "deepseek.story.stage_retry",
                        extra={"stage": stage, "reason": f"invalid_json: {exc}"[:240], "content_chars": len(raw)},
                    )
                    continue
                raise last_error from exc
        assert last_error is not None
        raise last_error

    # ------------------------------------------------------------------
    # Stage 1A: Genre-Native Story Architect & Multi-Voice Casting (NO prose yet!)
    # ------------------------------------------------------------------
    @staticmethod
    def _genre_story_arc(format_profile: dict[str, Any], brief: str) -> str:
        cat = str(format_profile.get("category") or "").lower()
        name = str(format_profile.get("name") or "").lower()
        low = f"{cat} {name} {brief.lower()}"
        if any(k in low for k in ("horror", "mystery", "crime", "dread", "creeping", "noir", "ghost")):
            return (
                "GENRE ARC (MYSTERY / HORROR): Start with one eerie, ultra-specific detail (time, place, object) -> "
                "plant an unsettling open loop -> escalate one creepy anomaly at a time (But / Therefore) -> "
                "deliver a chilling twist reveal. NEVER add a tidy happy moral lesson!"
            )
        if cat == "educational" or any(k in low for k in ("explainer", "blueprint", "infographic", "science", "how ", "why ", "quiz")):
            return (
                "GENRE ARC (EXPLAINER / INSIGHT): Open with a counter-intuitive shock claim -> "
                "plant a 'Wait, how is that possible?' open loop -> reveal the mechanism via one vivid concrete analogy -> "
                "close with a sharp mind-blowing takeaway."
            )
        if cat == "documentary" or any(k in low for k in ("history", "archival", "documentary", "news", "recap")):
            return (
                "GENRE ARC (DOCUMENTARY / HISTORY): Drop straight in medias res at a high-stakes turning point -> "
                "expose the hidden obstacle nobody expected -> build tension through concrete human decisions -> "
                "close with the unforgettable real-world consequence."
            )
        return (
            "GENRE ARC (COMIC / CHARACTER STORY): Confident, relatable character goal -> "
            "plant an immediate comedic open loop -> Rule-of-Three absurd escalation ('But... Therefore... Until...') -> "
            "wild climax disaster -> deadpan twist punchline. NEVER write a flat book-report summary or neat moral essay!"
        )

    async def _plan_story_architecture(
        self,
        *,
        brief: str,
        duration: int,
        language: str,
        target_shots: int,
        format_profile: dict[str, Any],
        requested_voice_id: str,
    ) -> dict[str, Any]:
        """Pass 1A: Lock the dramatic plot skeleton, stakes, open loop, twist, and AI voice cast."""
        voice_catalog = catalog_for_prompt(language)
        genre_arc = self._genre_story_arc(format_profile, brief)
        user_chose_auto = str(requested_voice_id or "").strip().lower() in {"", "ai_auto", "auto"}
        narrator_rule = (
            "User selected `ai_auto`: YOU choose the ideal Deepgram narrator voice from VOICE_CATALOG matching the story's tone/genre."
            if user_chose_auto else
            f"User explicitly selected narrator voice `{resolve_deepgram_voice_id(requested_voice_id, language)}`: keep `narrator` on that voice, and cast DISTINCT contrasting voices from VOICE_CATALOG for speaking characters."
        )
        system_prompt = (
            "You are a Master Viral Short-Form Story Architect & Voice Casting Director (Pixar + Kurzgesagt + top Shorts creators). "
            "Design ONLY the dramatic plot blueprint, stakes, open loop, twist, and multi-character Deepgram voice cast — NO prose script yet. "
            "Fight generic AI storytelling: create genuine conflict, sharp comedic/dramatic escalation ('But / Therefore'), and a surprising payoff. "
            "Return strict JSON only."
        )
        user_prompt = f"""
USER BRIEF: {brief}
SPECS: {_compact_json({"language": language, "duration_seconds": duration, "beat_count": target_shots, "style": format_profile.get("name", "AI Auto")})}
{genre_arc}

AVAILABLE DEEPGRAM FLUX / AURA-2 VOICES (gender, age_group, language, traits):
{_compact_json(voice_catalog)}

CASTING & NARRATION MODE RULES:
1. Choose `narration_mode`:
   - Use `"multi_voice"` whenever the story has characters/comedy/dialogue/conflict where hearing the characters' own voices (alongside a crisp narrator, or pure character dialogue) makes the story 10x more alive!
   - Use `"single_narrator"` for pure explainers, data breakdowns, solo monologues, or documentaries with no character dialogue.
2. {narrator_rule}
3. For every speaking character (max 3 distinct characters, clean IDs `char_<name>`), invent a natural human name (NEVER name a character `"Comic"`, `"Cartoon"`, `"Anime"`, `"Story"`, `"Video"`), assign their `gender`, `age_group`, `personality`, and pick a DISTINCT matching `voice_id` from VOICE_CATALOG (never give two speaking characters the exact same voice if alternatives exist!).
4. Plan exactly {target_shots} tightly escalating `beat_outline` entries using "Because / But / Therefore" momentum (never "and then...").

RETURN STRICT JSON:
{{"title":"short compelling title (<=60 chars)","core_premise":"one sharp sentence with real stakes","narration_mode":"multi_voice|single_narrator","hook_angle":"the 0-3s pattern interrupt","open_loop":"unanswered question planted by second 4","twist_payoff":"surprising punchline or reveal (NO moral-lesson essay ending)","voice_cast":[{{"speaker":"narrator","name":"Narrator","gender":"Male|Female","age_group":"Young|Young Adult|Adult|Mature","voice_id":"exact id from VOICE_CATALOG","delivery_style":"e.g. witty brisk storyteller"}}],"beat_outline":[{{"index":0,"narrative_role":"hook|setup|escalation|turn|climax|payoff","conflict_turn":"what concretely happens/changes in this beat","speakers":["narrator"],"energy":"conversational|tense|fast_escalating|deadpan|explosive"}}]}}
Return exactly {target_shots} beat_outline items indexed 0..{target_shots - 1}.
""".strip()

        data = await self._json_completion(
            stage="story_architecture",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=4096,
        )
        # Validate and normalize voice_cast IDs against official Deepgram catalog
        raw_cast = data.get("voice_cast") if isinstance(data.get("voice_cast"), list) else []
        cast_by_speaker: dict[str, dict[str, Any]] = {}
        for item in raw_cast:
            if not isinstance(item, dict):
                continue
            sp = str(item.get("speaker") or "").strip()
            if not sp:
                continue
            vid = resolve_deepgram_voice_id(item.get("voice_id"), language=language)
            if sp == "narrator" and not user_chose_auto:
                vid = resolve_deepgram_voice_id(requested_voice_id, language=language)
            cast_by_speaker[sp] = {
                "speaker": sp,
                "name": str(item.get("name") or sp),
                "gender": str(item.get("gender") or ""),
                "age_group": str(item.get("age_group") or ""),
                "voice_id": vid,
                "delivery_style": str(item.get("delivery_style") or ""),
            }
        if "narrator" not in cast_by_speaker:
            cast_by_speaker["narrator"] = {
                "speaker": "narrator",
                "name": "Narrator",
                "voice_id": resolve_deepgram_voice_id(requested_voice_id, language=language),
                "delivery_style": "engaging storyteller",
            }
        data["voice_cast"] = list(cast_by_speaker.values())
        data["narration_mode"] = (
            "multi_voice"
            if str(data.get("narration_mode") or "").lower() == "multi_voice" and len(cast_by_speaker) >= 2
            else "single_narrator"
        )
        return data

    # ------------------------------------------------------------------
    # Stage 1B: Spoken Voiceover & Multi-Character Dialogue Writer (Deepgram Flux Prosody)
    # ------------------------------------------------------------------
    async def _plan_script(
        self,
        *,
        brief: str,
        duration: int,
        language: str,
        target_shots: int,
        min_words: int,
        max_words: int,
        custom_story_block: str,
        architecture: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Pass 1B: Write expressive spoken voiceover / multi-character dialogue engineered for Deepgram Flux TTS."""
        arch = architecture or {}
        narration_mode = str(arch.get("narration_mode") or "single_narrator")
        voice_cast = arch.get("voice_cast") or [{"speaker": "narrator", "voice_id": resolve_deepgram_voice_id("ai_auto", language)}]
        cast_map = {c["speaker"]: c["voice_id"] for c in voice_cast if isinstance(c, dict) and c.get("speaker")}

        multi_voice_rules = (
            "MULTI-VOICE CASTING ACTIVE: Let the characters CARRY the story in their own voices (`char_...` from VOICE_CAST — 70–100% of lines)! "
            "Each beat has `lines`: an ordered array of 1–2 short spoken turns (`speaker`, `text`, `speed` 0.9–1.15, `pause_after_ms` 120–260). "
            "Characters speak DIRECTLY in first person (ZERO 'he said / she yelled' tags — we HEAR their actual voice!). "
            "Use `narrator` ONLY for a witty ironic aside, hook, or deadpan twist — NEVER to describe what a character is physically doing on screen!"
            if narration_mode == "multi_voice" else
            "SINGLE-NARRATOR MODE: All `lines` use `speaker: 'narrator'`. Deliver sharp commentary, inner thoughts, stakes, humor, or surprising insights — NEVER describe the on-screen animation play-by-play!"
        )

        system_prompt = (
            "You are a World-Class Short-Form Screenwriter & Dialogue Director writing spoken audio for Deepgram Flux TTS. "
            "CRITICAL GOLDEN RULE — SHOW, DON'T TELL: The animation ALREADY shows the physical action on screen. "
            "Your spoken script must NEVER narrate or describe what is visually happening in the clip (NEVER write 'he runs', 'she looks shocked', 'the cat slips on the rug', 'we see them walk in'). "
            "Instead write REAL in-character dialogue, witty subtext, inner thoughts, jokes, stakes, and twists that COMPLEMENT the visuals! "
            "NEVER include stage directions (`[laughs]`, `(whispers)`, `*gasps*`) or speaker prefixes (`Narrator:`, `Max:`) inside `text`. Return strict JSON only."
        )
        user_prompt = f"""
TOPIC / USER BRIEF: {brief}
LOCKED STORY ARCHITECTURE: {_compact_json({k: arch.get(k) for k in ("title", "core_premise", "hook_angle", "open_loop", "twist_payoff", "beat_outline") if arch.get(k)})}
VOICE CAST (USE EXACT `speaker` IDs): {_compact_json(voice_cast)}
SPECS: {_compact_json({"language": language, "duration_seconds": duration, "word_budget": f"{min_words}-{max_words}", "beat_count": target_shots, "narration_mode": narration_mode})}
{custom_story_block}

SPOKEN SCRIPT & DEEPGRAM FLUX TTS PROSODY RULES:
1. {multi_voice_rules}
2. ABSOLUTE BAN ON VISUAL PLAY-BY-PLAY NARRATION (CRITICAL!):
   - The viewer has EYES — never tell them what they are already watching!
   - FORBIDDEN (literal visual description): "He opens the door and freezes." / "The cat slips on the rug and drops the pan." / "She looks angry as the rocket lights up." / "Here we see the hero walking into the room."
   - GREAT (real dialogue, subtext, inner thoughts & punchlines): "Wait... who greased the floor?!" / "Touch that cheese and we're done." / "Confidence is dangerous when your plan has zero math." / "Okay—maybe the free rocket was a trap."
3. Scroll-Stopping 0–3s Hook (<= 11 words):
   - Drop straight into tension, contradiction, or an in-character outburst — NEVER use clichés ("Did you know...", "Imagine if...", "In today's world...", "Welcome to...", "Meet...").
4. DEEPGRAM TTS PUNCTUATION MIXING BOARD (MAKES THE VOICE SOUND 100% HUMAN!):
   - Periods (`.`) = hard breath & deadpan punchline reset ("Bad idea.").
   - Ellipses (`...`) = 0.6s suspense/comedic pause ("Wait... did you just hear that?").
   - Em-dashes (`—`) = sharp interruption or aside ("I had a plan—okay, half a plan.").
   - Question marks (`?`) & Exclamation marks (`!`) = genuine pitch lift & vocal energy!
   - Mix ultra-short 2–5 word impact lines with tight 8–12 word momentum lines. NEVER write breathless 20-word run-on sentences!
   - Spell out numbers/years/abbreviations naturally ("nineteen ninety-nine", "Doctor", "four hundred dollars") and NEVER include `[laughs]`, `(whispers)`, `*sighs*`, speaker prefixes (`Max:`), or markdown inside `text`.
5. ZERO AI-ISMS & TIGHT WORD BUDGET:
   - Ban AI filler prose ("tapestry", "symphony", "silent dance", "beacon", "testament", "unfolds", "basically", "actually", "little did they know").
   - NEVER name a character after a style/genre word ("Comic", "Cartoon", "Anime", "Story", "Video").
   - Respect `word_budget` ({min_words}–{max_words} total words across all lines) and end on a crisp, hilarious or unforgettable closing punchline so TTS finishes cleanly before video end.

RETURN STRICT JSON:
{{"title":"short compelling title (<=60 chars)","core_premise":"one sharp sentence","beats":[{{"index":0,"narrative_role":"hook|setup|escalation|turn|climax|payoff","story_point":"core story turn in this beat","energy":"conversational|tense|fast_escalating|deadpan|explosive","lines":[{{"speaker":"narrator","text":"exact spoken line","speed":1.0,"pause_after_ms":160}}]}}]}}
Return exactly {target_shots} beats indexed 0..{target_shots - 1}.
""".strip()

        data = await self._json_completion(
            stage="script",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=4096,
        )
        title = str(data.get("title") or arch.get("title") or "").strip()
        raw_beats = data.get("beats")
        if not title:
            raise RuntimeError("Script stage is missing a valid title")
        if not isinstance(raw_beats, list) or len(raw_beats) < 3:
            raise RuntimeError("Script stage must return at least 3 beats")

        beats: list[dict[str, Any]] = []
        dialogue_segments: list[dict[str, Any]] = []
        beat_texts: list[str] = []
        default_narrator_voice = cast_map.get("narrator") or resolve_deepgram_voice_id("ai_auto", language)

        for idx, raw_b in enumerate(raw_beats[:12]):
            if not isinstance(raw_b, dict):
                continue
            raw_lines = raw_b.get("lines")
            beat_lines: list[dict[str, Any]] = []
            if isinstance(raw_lines, list) and raw_lines:
                for ln in raw_lines[:4]:
                    if not isinstance(ln, dict):
                        continue
                    txt = normalize_text_for_tts(str(ln.get("text") or ""))
                    if not txt:
                        continue
                    sp = str(ln.get("speaker") or "narrator").strip() or "narrator"
                    vid = cast_map.get(sp) or default_narrator_voice
                    seg = {
                        "speaker": sp,
                        "voice_id": vid,
                        "text": txt,
                        "speed": max(0.8, min(1.25, float(ln.get("speed") or 1.0))),
                        "pause_after_ms": max(80, min(400, int(ln.get("pause_after_ms") if ln.get("pause_after_ms") is not None else 160))),
                        "beat_index": idx,
                    }
                    beat_lines.append(seg)
                    dialogue_segments.append(seg)
            # Fallback if a beat returned legacy narration_beat without lines
            if not beat_lines:
                fallback_txt = normalize_text_for_tts(str(raw_b.get("narration_beat") or ""))
                if fallback_txt:
                    seg = {
                        "speaker": "narrator",
                        "voice_id": default_narrator_voice,
                        "text": fallback_txt,
                        "speed": 1.0,
                        "pause_after_ms": 160,
                        "beat_index": idx,
                    }
                    beat_lines.append(seg)
                    dialogue_segments.append(seg)

            joined_beat = " ".join(s["text"] for s in beat_lines).strip()
            beat_texts.append(joined_beat)
            speaking_chars = [s["speaker"] for s in beat_lines if s["speaker"] != "narrator"]
            beat_obj = {
                **raw_b,
                "index": idx,
                "narration_beat": joined_beat,
                "lines": beat_lines,
                "speaking_character": speaking_chars[0] if speaking_chars else "",
            }
            beats.append(beat_obj)

        full_narration = " ".join(t for t in beat_texts if t).strip()
        if len(full_narration) < 12:
            raise RuntimeError("Script stage did not produce usable spoken narration")

        return {
            "title": title[:76],
            "core_premise": str(data.get("core_premise") or arch.get("core_premise") or "").strip(),
            "visual_thread": "",
            "narration": full_narration,
            "narration_mode": narration_mode,
            "voice_cast": voice_cast,
            "dialogue_segments": dialogue_segments,
            "narration_beats": beat_texts,
            "beats": beats,
        }

    # ------------------------------------------------------------------
    # Stage 3: Unconstrained Art Direction
    # ------------------------------------------------------------------
    async def _plan_art_direction(
        self,
        *,
        brief: str,
        story: dict[str, Any],
        format_profile: dict[str, Any],
        explicit_style: str | None,
    ) -> dict[str, Any]:
        is_auto = explicit_style is None and bool(format_profile.get("ai_auto"))
        style_guidance = (
            f"FREE CREATIVE DIRECTION (AI AUTO): You are NOT locked to any fixed preset style. "
            f"Invent the single best 2D visual art style, color world, lighting mood, and surface craft for THIS exact topic. "
            f"Set `style_id` to the closest runtime rendering engine preset from {sorted(STYLE_IDS)} (default `cinematic-editorial`)."
            if is_auto else
            f"USER-SELECTED STYLE: Honor `{format_profile['name']}` (`style_id`: `{explicit_style or format_profile['style_id']}`). "
            f"Craft seed: {format_profile['aesthetic_direction']}"
        )
        system_prompt = (
            "You are a Master Art Director and Lead 2D Animation Designer for a pure prompt-to-code Canvas 2D film studio. "
            "Every character, face, expression, prop, environment, lighting shaft, and motion beat is drawn and animated "
            "directly in 30 FPS Canvas 2D JavaScript from your art direction — ZERO external stock images. "
            "Choose rich, studio-grade 2D illustration craft (expressive comic/cartoon ink & cel-shading, anime cel cinema, "
            "graphic-novel chiaroscuro, painterly gouache, tactile cut-paper, or sleek editorial motion) that makes THIS exact film unforgettable. "
            "Return strict JSON only."
        )
        user_prompt = f"""
CONTEXT: {_compact_json({"brief": brief, "title": story["title"], "core_premise": story["core_premise"], "spoken_script": story.get("narration", "")})}
{style_guidance}

DESIGN AN UNFORGETTABLE, COHESIVE ILLUSTRATED 2D VISUAL WORLD:
1. Topic-Native Art Medium, Color World & Linework Hierarchy:
   - Derive 100% of medium, color temperature, and lighting mood naturally from the topic and selected style.
   - Specify exact ink outline craft: thick outer silhouette strokes (e.g. 4–5.5px dark tinted ink) vs crisp thin inner detail strokes (1.5–2.5px for facial creases, hair strands, clothing folds, knuckles) OR intentional lineless/cut-paper edges if the selected style calls for it.
2. Sculpted Illustration Craft (NO Geometric Stick/Circle Characters):
   - Characters must look like real 2D studio animation / comic substyle art: sculpted bezier jawlines & cheeks, layered hair bangs/locks, large expressive multi-layered eyes (sclera, colored iris, dynamic pupil, catchlights, lids, thick brows), dynamic mouths with teeth/tongue, 2-tone cel shading + rim highlights, and tailored outfits with collars/cuffs/folds.
3. Strong Figure-Ground Contrast & Multiplane Depth:
   - Separate background, midground, hero characters, and foreground occlusion cleanly through value contrast, atmospheric perspective, and motivated directional lighting.
4. Concise Animation Craft Blueprint (`style_craft_blueprint`) for the Canvas 2D Animator (`edge_and_line`, `surface_and_texture`, `lighting_strategy`, `color_strategy`, `motion_cadence`).

RETURN STRICT JSON:
{{"style_id":"{explicit_style or 'cinematic-editorial'}","style_notes":"vivid studio 2D illustration art direction invented for this film (line weights, cel shading, facial expression style, lighting, textures)","image_style_prefix":"","visual_direction":{{"visual_genre":"...","palette":{{"bg":"#hex","bg2":"#hex","ink":"#hex","primary":"#hex","accent":"#hex","secondary":"#hex","highlight":"#hex","shadow":"#hex"}},"lighting_mood":"...","camera_style":"...","motion_feel":"...","style_craft_blueprint":{{"edge_and_line":"exact outer vs inner stroke thickness, ink color & taper","surface_and_texture":"cel-shading planes, rim light, grain/halftone/brush finish","lighting_strategy":"key light direction, cast shadows, atmospheric glow","color_strategy":"palette contrast & focal accents","motion_cadence":"anticipation, squash-and-stretch, snappy acting holds & camera feel"}}}}}}
""".strip()

        data = await self._json_completion(
            stage="art_direction",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=4096,
        )
        raw_style_id = data.get("style_id")
        if explicit_style is not None and explicit_style in STYLE_IDS:
            resolved_style_id = explicit_style
        elif isinstance(raw_style_id, str) and raw_style_id in STYLE_IDS:
            resolved_style_id = raw_style_id
        elif format_profile.get("style_id") in STYLE_IDS:
            resolved_style_id = format_profile["style_id"]
        else:
            resolved_style_id = "cinematic-editorial"
        vd = validate_visual_direction(data.get("visual_direction"), resolved_style_id)
        style_notes = str(data.get("style_notes") or "").strip()[:1000]
        image_style_prefix = str(data.get("image_style_prefix") or "").strip()[:400] or style_notes[:300]
        return {
            "style_id": resolved_style_id,
            "style_notes": style_notes,
            "image_style_prefix": image_style_prefix,
            "visual_direction": vd,
        }

    # ------------------------------------------------------------------
    # Stage 4: Unconstrained Visual Bible (Rich Characters, Worlds & Objects)
    # ------------------------------------------------------------------
    async def _plan_visual_bible(
        self,
        *,
        brief: str,
        story: dict[str, Any],
        narration_beats: list[str],
        art_dir: dict[str, Any],
    ) -> dict[str, Any]:
        system_prompt = (
            "You are a Master Character Designer and Production Designer for a pure-code 2D Animation Studio. "
            "Create an illustration-sheet-level Visual Bible (sculpted character anatomy, detailed facial features, "
            "exact ink outline weights, cel-shading colors, tailored outfits, signature props, and multiplane environments) "
            "so the Canvas 2D Animator draws studio-grade comic/anime characters and worlds with 100% continuity across every shot. "
            "Return strict JSON only."
        )
        user_prompt = f"""
USER BRIEF: {brief}
STORY: {_compact_json(story)}
NARRATION BEATS: {_compact_json(narration_beats)}
ART DIRECTION: {_compact_json(art_dir)}

PRODUCTION DESIGN & CHARACTER SHEET STANDARDS (USED DIRECTLY BY CANVAS 2D CHARACTER & SCENE CODEGEN):
1. Studio-Grade Illustrated Characters (NEVER Generic Circles/Sticks):
   - Whenever the story involves characters or creatures, lock down rich, concrete visual anatomy so the Canvas 2D artist draws REAL illustrated comic/anime figures:
     • `head_and_face`: sculpted head/jaw/cheek shape, distinct nose & ears, layered hair silhouette (bangs, tufts, parting, bun/spikes, highlight ribbon), large expressive eyes (sclera, exact iris `#hex`, dynamic pupils, thick upper lids/lashes, expressive brows), and expressive mouth (teeth, tongue, chin creases).
     • `outline_and_shading`: outer ink weight (e.g. `4.5px`), inner detail weight (`1.8px`), ink `#hex`, cel-shadow `#hex`, rim-light `#hex`.
     • `clothing_and_body`: tailored garments with collar, sleeve cuffs, folds/creases, pockets/belts/accessories, detailed shoes with soles, and real articulated hands with thumbs & fingers.
   - If the story has no characters/creatures, leave `characters` as `[]`.
2. Concrete Objects, Furniture & Props:
   - Specify exact materials, `#hex` colors, outline weight, key components, relative human scale, and moving parts.
3. Rich, Full-Bleed Multiplane Environments:
   - Define each environment's exact `background` (sky/walls/windows/horizon), `midground` (floor plane, furniture, architecture, trees, street props), `foreground` (framing edges/tables/armrests for occlusion), `atmosphere` (light shafts, dust, weather), and `spatial_layout` (where characters stand/sit at realistic human scale).
4. Use clean snake_case IDs (`env_...`, `prop_...`, `char_...`).

RETURN STRICT JSON:
{{"environments":[{{"id":"env_...","name":"...","design":"...","background":"...","midground":"...","foreground":"...","atmosphere":"...","spatial_layout":"..."}}],"props":[{{"id":"prop_...","name":"...","design":"...","material":"...","relative_scale":"...","components":["..."],"anchors":["..."],"moving_parts":["..."]}}],"characters":[{{"id":"char_...","name":"...","design":{{"comic_rig_spec":{{"kind":"human|pet|custom","headStyle":"expressive|angular|hero|grotesque|anime","hairStyle":"bun_bangs|spiky|bob|curly|pompadour|long_wavy|short_messy","outfit":"tshirt|apron|hoodie|jacket|suit|dress","glasses":false,"skin":"#hex","hair":"#hex","iris":"#hex","shirt":"#hex","accent":"#hex","pants":"#hex","shoe":"#hex"}},"head_and_face":"sculpted jaw/cheeks, nose, ears, layered hair bangs/locks, large expressive eyes (iris #hex, brows, lids), expressive mouth with teeth/tongue","skin_or_surface_color":"exact base #hex + cel-shadow #hex + rim-light #hex","outline_and_shading":"exact outer/inner ink px & ink #hex + 2-tone cel shading","distinctive_features":"signature visual traits & accessories","clothing_and_body":"tailored outfit with collar, cuffs, folds, belt/shoes, articulated hands & exact #hex colors","palette":["#hex1","#hex2","#hex3","#hex4"],"proportions":"expressive 2D animation proportions (440px canonical height)"}},"poses":["..."],"expressions":["..."],"scale_reference":"..."}}],"mechanisms":[]}}
""".strip()

        data = await self._json_completion(
            stage="visual_bible",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=8192,
        )
        raw_bible = {
            "style_id": art_dir["style_id"],
            "style_notes": art_dir["style_notes"],
            "visual_direction": art_dir["visual_direction"],
            "environments": data.get("environments") if isinstance(data.get("environments"), list) else [],
            "props": data.get("props") if isinstance(data.get("props"), list) else [],
            "characters": data.get("characters") if isinstance(data.get("characters"), list) else [],
            "mechanisms": data.get("mechanisms") if isinstance(data.get("mechanisms"), list) else [],
        }
        return validate_visual_bible(raw_bible)

    # ------------------------------------------------------------------
    # Stage 5: Free, High-Craft Cinematic Shot List
    # ------------------------------------------------------------------
    async def _plan_shot_list(
        self,
        *,
        brief: str,
        story: dict[str, Any],
        narration_beats: list[str],
        art_dir: dict[str, Any],
        visual_bible: dict[str, Any],
        aspect_ratio: str,
        duration: int,
        total_frames: int,
        format_profile: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        beat_count = len(story["beats"])
        beats_with_narration = [
            {
                **beat,
                "narration_beat": narration_beats[idx] if idx < len(narration_beats) else "",
            }
            for idx, beat in enumerate(story["beats"])
        ]
        entity_catalog = {
            "environments": [
                {
                    "id": e["id"],
                    "name": e.get("name", e["id"]),
                    "atmosphere": e.get("atmosphere", ""),
                }
                for e in visual_bible.get("environments", [])
            ],
            "props": [
                {
                    "id": p["id"],
                    "name": p.get("name", p["id"]),
                    "components": p.get("components", []),
                    "moving_parts": p.get("moving_parts", []),
                }
                for p in visual_bible.get("props", [])
            ],
            "characters": [
                {
                    "id": c["id"],
                    "name": c.get("name", c["id"]),
                    "poses": c.get("poses", []),
                    "expressions": c.get("expressions", []),
                }
                for c in visual_bible.get("characters", [])
            ],
        }

        system_prompt = (
            "You are a Master 2D Animation Director and Storyboard Artist staging a 100% pure-code Canvas 2D animated short film. "
            "For every shot, design the complete illustrated frame (camera angle, scale, layered background/midground/foreground, "
            "exact character floor grounding & blocking, vivid facial expressions, lighting, colors, and full 30 FPS physical acting) "
            "so the Canvas 2D Animator brings every character, prop, and environment to life. Return strict JSON only."
        )
        fmt_block = ""
        if isinstance(format_profile, dict) and not format_profile.get("ai_auto"):
            fmt_parts = [
                str(format_profile.get("aesthetic_direction") or "").strip(),
                str(format_profile.get("story_prompt_addon") or "").strip(),
            ]
            joined = "\n".join(part for part in fmt_parts if part)
            if joined:
                fmt_block = f"\nSELECTED VISUAL STYLE DIRECTIVE ({format_profile.get('name', '')}):\n{joined}\n"

        user_prompt = f"""
USER BRIEF: {brief}
BEATS & NARRATION: {_compact_json(beats_with_narration)}
ART DIRECTION: {_compact_json({"style_id": art_dir.get("style_id"), "style_notes": art_dir.get("style_notes", ""), "lighting_mood": (art_dir.get("visual_direction") or {}).get("lighting_mood", ""), "palette": (art_dir.get("visual_direction") or {}).get("palette", {}), "craft": (art_dir.get("visual_direction") or {}).get("style_craft_blueprint", {})})}{fmt_block}
ENTITIES (USE EXACT IDs): {_compact_json(entity_catalog)}
FRAME: {_compact_json({"aspect_ratio": aspect_ratio, "duration_s": duration, "total_frames": total_frames, "shots": beat_count, "caption_safe_note": "plant standing feet naturally on the floor (y~68%-78%) so character faces and hero expressions stay cleanly above y=72%"})}

PURE-CODE 2D CINEMATOGRAPHY & ACTING PRINCIPLES:
1. Visual Mode:
   - Set `"visual_mode": "coded"` and `"image_prompt": ""` for EVERY shot (100% pure prompt-to-code Canvas 2D).
2. MANDATORY CINEMATIC CAMERA & FRAMING VARIETY (CRITICAL — NEVER REPEAT THE SAME WIDE ROOM ELEVATION!):
   - NEVER use the same `shot_scale` twice in a row, and NEVER show the same flat front-on room layout across multiple shots!
   - Across a 5–8 shot short, you MUST vary camera distance dramatically like a real TV cartoon / comic book:
     • **AT LEAST 2 `close_up` or `extreme_closeup` shots**: face + hands filling 75%–90% of frame (e.g. comic panic/shock wild-take over a spinning orange/gold radial speed-burst backdrop, or a tight close-up on a side character/pet's face or an action prop!). NO floor or full room walls in close-ups!
     • **AT LEAST 2 `medium` (waist-up / chest-up) shots**: hero fills 60%–75% of the frame standing behind a foreground counter/table/prop edge so their hands interact directly with props IN THEIR HANDS!
     • **AT MOST 1–2 `wide` establishing shots**: only for opening context or big physical payoff — with characters standing firmly ON the open floor at realistic human scale (NEVER standing on top of stoves, counters, tables, or floating on walls!).
   - Specify rich `internal_details` for every shot: soft painterly/gradient background depth (NO flat wireframe rectangles), foreground occlusion props, motivated golden/cool light shafts, held props physically gripped in the character's hand, and vivid facial expression details (eye wideness, pinpoint pupils, stress veins, brow slam, open teeth/tongue mouth, sweat drops, motion streaks).
3. Full Physical Acting & Living Motion (NO Static Blinking Statues, NO Crossed-Arm Pretzels!):
   - Every shot MUST specify concrete Setup -> Anticipation -> Action/Reaction movement (`subject_pose`, `subject_micro_motion`, `environment_motion`, `visual_change`):
     • Characters: real body mechanics & clear semantic poses — gripping/flipping a prop IN THEIR HAND, throwing hands onto head in panic, pointing boldly, leaning/recoiling, walking stride, talking mouth + bold comic/anime facial transitions (brow slams, wide shock eyes with pinpoint pupils, jaw drops, smirks), plus hair/clothing follow-through.
     • Objects & Props: flying/spinning/bouncing/glowing/splashing with comic smear streaks & impact pops.
     • Environment: multiplane parallax, moving sunbeams, drifting dust/steam, or spinning comic radial bursts / speed lines on intense reaction shots.

RETURN STRICT JSON:
{{"scenes":[{{"index":0,"purpose":"hook|setup|detail|process|turn|payoff","visual_mode":"coded","image_prompt":"","visual_description":"vivid, concrete description of the complete illustrated frame, character placement/scale, props, colors, and lighting","composition":"rule-of-thirds framing, character floor blocking, foreground occlusion & focal placement","shot_scale":"extreme_wide|wide|medium|close_up|detail|overhead|isometric","camera_angle":"eye_level|low_angle|high_angle|overhead|macro_closeup|isometric","depth_layers":["fg","mid","bg"],"focal_entity":"exact entity id","internal_details":["specific facial expression details, ink/shading cues, props, lighting rays, and environmental textures"],"environment_motion":"living background/atmosphere/parallax motion","camera_motion":"subtle motivated 2D camera move (push-in, pan, impact punch, subtle shake)","subject_pose":"expressive acting pose & detailed facial expression","subject_micro_motion":"concrete character/limb/face/prop Setup -> Anticipation -> Action movement across this shot","visual_change":"how character acting, props, and lighting visibly evolve from start to end of shot","visual_bridge":"clean visual/motion bridge into next shot","continuity_note":"character/palette/prop consistency with adjacent shots","characters":[],"props":[],"environment":"env_id","transition_out":"cut|fade|wipe|iris|paper|zoom"}}]}}
Return exactly {beat_count} scenes indexed 0..{beat_count - 1}.
""".strip()

        data = await self._json_completion(
            stage="shot_list",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=12288,
        )
        raw_scenes = data.get("scenes")
        if not isinstance(raw_scenes, list) or len(raw_scenes) < 3:
            raise RuntimeError("Shot list stage must return at least 3 shots")
        scenes = [s for s in raw_scenes[:12] if isinstance(s, dict)]
        if len(scenes) < 3:
            raise RuntimeError("Shot list stage returned malformed shots")
        for idx, scene in enumerate(scenes):
            if idx < len(narration_beats) and narration_beats[idx]:
                scene["narration_beat"] = narration_beats[idx]
            scene["visual_mode"] = "coded"
            scene["image_prompt"] = ""
        self._enforce_shot_scale_variety(scenes)
        return scenes

    @staticmethod
    def _enforce_shot_scale_variety(scenes: list[dict[str, Any]]) -> None:
        """Guarantee dynamic comic/cinema shot scale variety (never 7 identical wide room shots)."""
        if len(scenes) < 4:
            return
        # Normalize scales and prevent consecutive duplicate wide shots
        wide_scales = {"wide", "extreme_wide", "establishing"}
        close_scales = {"close_up", "extreme_closeup", "macro_closeup"}
        for idx, scene in enumerate(scenes):
            scale = str(scene.get("shot_scale") or "medium").strip().lower()
            if idx > 0 and scale in wide_scales:
                prev_scale = str(scenes[idx - 1].get("shot_scale") or "").strip().lower()
                if prev_scale in wide_scales:
                    scene["shot_scale"] = "medium"
        # Ensure at least 2 close-up / extreme close-up reaction shots on 5+ shot films (1 on 4-shot)
        target_closeups = 2 if len(scenes) >= 5 else 1
        current_closeups = [
            i for i, s in enumerate(scenes)
            if str(s.get("shot_scale") or "").strip().lower() in close_scales
        ]
        if len(current_closeups) < target_closeups:
            # Prefer turn / climax / detail / payoff beats that have characters
            preferred = sorted(
                range(1, len(scenes)),
                key=lambda i: (
                    0 if str(scenes[i].get("purpose") or "").lower() in {"turn", "detail"} else 1,
                    0 if scenes[i].get("characters") else 1,
                    abs(i - len(scenes) // 2),
                ),
            )
            for idx in preferred:
                if len(current_closeups) >= target_closeups:
                    break
                if idx in current_closeups:
                    continue
                new_scale = "extreme_closeup" if not current_closeups else "close_up"
                scenes[idx]["shot_scale"] = new_scale
                current_closeups.append(idx)
        # Ensure at most 2 wide shots total on 5+ shot films
        wide_indices = [
            i for i, s in enumerate(scenes)
            if str(s.get("shot_scale") or "").strip().lower() in wide_scales
        ]
        for extra_idx in wide_indices[2:]:
            scenes[extra_idx]["shot_scale"] = "medium"

    # ------------------------------------------------------------------
    # Orchestrator: runs all 5 stages and assembles the validated film plan
    # ------------------------------------------------------------------
    async def plan(
        self,
        project: dict[str, Any],
        format_overrides: dict[str, dict[str, Any]] | None = None,
        on_narration_ready: Callable[[str], None] | None = None,
        on_stage_progress: Callable[[int], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        if self.client is None:
            raise RuntimeError("OPENAI_API_KEY is not configured")

        async def _report(pct: int) -> None:
            if on_stage_progress is not None:
                try:
                    await on_stage_progress(pct)
                except Exception:
                    logger.warning("deepseek.story.on_stage_progress_failed", exc_info=True)

        duration = int(project["duration_seconds"])
        total_frames = duration * 30
        # 15s -> 4 shots (3-4), 30s -> 7 shots (6-8), 45s -> 10-11, 60s -> 12
        target_shots = max(3, min(12, round(duration / 4.2)))
        minimum_scenes = max(3, min(target_shots, duration // 4 if duration >= 12 else 3))
        min_words = max(18, int(duration * 2.15))
        max_words = max(24, int(duration * 2.40))
        brief = str(project.get("brief") or "").strip()
        language = str(project.get("language") or "en").strip()
        aspect_ratio = str(project.get("aspect_ratio") or "9:16").strip()

        caption_style = extract_caption_style(project.get("visual_style", "AI Auto"))
        format_profile = resolve_video_format(
            clip_type=project.get("clip_type"),
            brief=brief,
            visual_style=project.get("visual_style"),
        )
        format_profile = apply_format_prompt_override(
            format_profile,
            format_overrides,
            project=project,
            caption_style=caption_style,
        )
        explicit_style = resolve_visual_style(project.get("visual_style", "AI Auto"))
        raw_story_addon = str(format_profile.get("story_prompt_addon") or "").strip()
        # Keep Stage 1 (spoken TTS voiceover) 100% free of FLUX.2 image-prompt jargon.
        tts_story_addon = raw_story_addon.split("Every FLUX.2 image_prompt", 1)[0].strip()
        custom_story_block = (
            f"\nGENRE STORYTELLING TONE ({format_profile.get('name', '')} — apply ONLY to spoken story tone/pacing, never mention visuals or cameras):\n{tts_story_addon}\n"
            if tts_story_addon else ""
        )

        # Stage 1A: Genre-Native Story Architect & Multi-Voice Deepgram Casting (zero prose yet!)
        architecture = await self._plan_story_architecture(
            brief=brief,
            duration=duration,
            language=language,
            target_shots=target_shots,
            format_profile=format_profile,
            requested_voice_id=str(project.get("voice_id") or "ai_auto"),
        )
        await _report(14)

        # Stage 1B: Spoken Voiceover & Multi-Character Dialogue Writer (Deepgram Flux Prosody)
        story = await self._plan_script(
            brief=brief,
            duration=duration,
            language=language,
            target_shots=target_shots,
            min_words=min_words,
            max_words=max_words,
            custom_story_block=custom_story_block,
            architecture=architecture,
        )
        await _report(18)

        # Kick off Deepgram TTS IMMEDIATELY after Stage 1B so voice synthesis overlaps Art Direction, Visual Bible & Shot List.
        if on_narration_ready is not None and story.get("narration"):
            try:
                on_narration_ready(story)
            except Exception:
                logger.warning("deepseek.story.on_narration_ready_failed", exc_info=True)

        # Stage 2: Art Direction & FLUX.2 Visual-Graphy Style Anchor
        art_dir_raw = await self._plan_art_direction(
            brief=brief,
            story=story,
            format_profile=format_profile,
            explicit_style=explicit_style,
        )
        await _report(22)

        # Stage 3: Deep Visual Bible
        bible = await self._plan_visual_bible(
            brief=brief,
            story=story,
            narration_beats=story["narration_beats"],
            art_dir=art_dir_raw,
        )
        await _report(26)
        bible = apply_visual_direction(bible, explicit_style)
        bible["visual_direction"] = validate_visual_direction(bible.get("visual_direction"), bible["style_id"])
        bible["video_format"] = format_profile["id"]
        bible["video_format_name"] = format_profile["name"]
        bible["caption_style"] = caption_style

        art_direction = build_art_direction(
            bible["style_id"],
            requested_style=explicit_style,
            style_notes=bible.get("style_notes", ""),
            craft_blueprint=bible["visual_direction"].get("style_craft_blueprint"),
        )

        # Stage 4: Visual-Counterpoint Cinematic Shot List
        scenes = await self._plan_shot_list(
            brief=brief,
            story=story,
            narration_beats=story["narration_beats"],
            art_dir=art_dir_raw,
            visual_bible=bible,
            aspect_ratio=aspect_ratio,
            duration=duration,
            total_frames=total_frames,
            format_profile=format_profile,
        )
        await _report(30)
        if len(scenes) < minimum_scenes:
            raise RuntimeError(f"DeepSeek must return at least {minimum_scenes} shots")

        # Allocate contiguous 30 FPS frame ranges weighted by narration beat length.
        beats = [str(scene.get("narration_beat") or "").strip() for scene in scenes]
        use_beat_weights = all(bool(b) for b in beats)
        weights: list[int] = [
            max(3, len(beat.split())) if use_beat_weights else 1
            for beat in beats
        ]
        total_weight = sum(weights)
        min_shot_frames = min(24, max(1, total_frames // len(scenes)))
        cumulative = 0
        cursor = 0
        for index, (scene, weight) in enumerate(zip(scenes, weights, strict=True)):
            cumulative += weight
            remaining = len(scenes) - index - 1
            if remaining == 0:
                end = total_frames
            else:
                raw_end = round(total_frames * cumulative / total_weight)
                end = max(cursor + min_shot_frames, min(total_frames - remaining * min_shot_frames, raw_end))
            scene.update({"index": index, "start_frame": cursor, "end_frame": end})
            scene.setdefault("purpose", f"Shot {index + 1}")
            scene.setdefault("visual_description", scene["purpose"])
            scene.setdefault("visual_objective", scene["visual_description"])
            scene.setdefault("complexity", "medium")
            scene.setdefault("characters", [])
            scene.setdefault("props", [])
            scene.setdefault("environment", "")
            scene.setdefault("action", scene.get("environment_motion") or scene.get("visual_change") or scene["visual_description"])
            scene.setdefault("camera", scene.get("camera_motion") or "smooth 2D framing")
            scene.setdefault("transition_out", "cut")
            cursor = end

        scenes = validate_scene_plan(scenes, total_frames)
        character_ids = {x["id"] for x in bible["characters"]}
        prop_ids = {x["id"] for x in bible["props"]}
        environment_ids = {x["id"] for x in bible["environments"]}
        mechanism_ids = {x["id"] for x in bible.get("mechanisms", [])}
        patterns_by_mechanism = {
            m["id"]: {p["id"] for p in m.get("action_patterns", [])}
            for m in bible.get("mechanisms", [])
        }
        for scene in scenes:
            scene["characters"] = [cid for cid in scene["characters"] if cid in character_ids]
            scene["props"] = [pid for pid in scene["props"] if pid in prop_ids]
            if scene["environment"] and scene["environment"] not in environment_ids:
                scene["environment"] = next(iter(environment_ids), "")
            scene["mechanism_actions"] = [
                action for action in scene.get("mechanism_actions", [])
                if action.get("mechanism_id") in mechanism_ids
                and action.get("pattern_id") in patterns_by_mechanism.get(action["mechanism_id"], set())
            ]

        for idx, scene in enumerate(scenes):
            if idx < len(story["beats"]):
                b = story["beats"][idx]
                if b.get("speaking_character"):
                    scene["speaking_character"] = b["speaking_character"]
                if b.get("energy"):
                    scene["energy"] = b["energy"]

        return {
            "planner_version": "5-stage-2pass-story-deepgram-v5",
            "title": story["title"],
            "core_premise": story["core_premise"],
            "visual_thread": art_dir_raw.get("style_notes", ""),
            "image_style_prefix": art_dir_raw.get("image_style_prefix", ""),
            "narration": story["narration"],
            "narration_mode": story.get("narration_mode", "single_narrator"),
            "voice_cast": story.get("voice_cast", []),
            "dialogue_segments": story.get("dialogue_segments", []),
            "visual_bible": bible,
            "art_direction": art_direction,
            "scenes": scenes,
        }
