"""Runs the Parallax Studio prompt stages and compiles the film."""
from __future__ import annotations

import asyncio
import json
import logging
import random
import secrets
from typing import Any, Awaitable, Callable

from app.core.config import LUNA_MODEL, get_settings

from . import ENGINE, VOCAB, parse_options, prompts
from .compiler import beat_spans, compile_film, seed_for, story_words
from .voices import cast_voices, catalog, is_auto, narration_payload
from .schema import (Checker, REVIEW_KEYS, apply_edit, count_words, mode_issues, script_issues, severity, word_budget,
                     validate_choreography, validate_concept, validate_critique, validate_parts, validate_script, validate_story)

logger = logging.getLogger("shortclipr.parallax")

LLM = Callable[[str, str, str, int], Awaitable[dict]]


class ParallaxPlanError(RuntimeError):
    pass


class LunaClient:
    def __init__(self, settings=None):
        from openai import AsyncOpenAI
        settings = settings or get_settings()
        if not settings.OPENAI_API_KEY:
            raise ParallaxPlanError("OPENAI_API_KEY is not configured")
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY, timeout=240.0, max_retries=1)
        self.reasoning = True

    async def __call__(self, stage: str, system: str, user: str, max_tokens: int) -> dict:
        kwargs: dict[str, Any] = {
            "model": LUNA_MODEL,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {"type": "json_object"},
            "max_completion_tokens": max_tokens,
        }
        last: Exception | None = None
        for _ in range(3):
            if self.reasoning:
                story_stage = stage.split(".")[0] in {"concept", "writer", "director", "critic", "editor"}
                kwargs["reasoning_effort"] = "medium" if story_stage else "low"
            else:
                kwargs.pop("reasoning_effort", None)
            try:
                resp = await self.client.chat.completions.create(**kwargs)
            except Exception as err:
                if self.reasoning and "reasoning_effort" in str(err):
                    self.reasoning = False
                    continue
                last = err
                await asyncio.sleep(1.5)
                continue
            choice = resp.choices[0] if resp.choices else None
            text = (choice.message.content or "") if choice else ""
            if choice and getattr(choice, "finish_reason", None) == "length" and kwargs["max_completion_tokens"] < 32000:
                # Cut off by the token cap: ask again with more room.
                kwargs["max_completion_tokens"] = min(32000, kwargs["max_completion_tokens"] * 2)
                last = RuntimeError("output was truncated")
                continue
            try:
                data = json.loads(text)
                if isinstance(data, dict):
                    return data
            except json.JSONDecodeError as err:
                last = err
        raise ParallaxPlanError(f"{stage} stage failed: {last}")


async def run_stage(llm: LLM, stage: str, prompt: tuple[str, str], validate: Callable[[dict], tuple[Any, list[str]]],
                    max_tokens: int, report: dict) -> Any:
    """Ask once, then repair once with the validator's findings. Keep the better answer."""
    system, user = prompt
    raw = await llm(stage, system, user, max_tokens)
    best, issues = validate(raw)
    first = len(issues)
    if issues:
        try:
            fixed_raw = await llm(stage + ".repair", *prompts.repair_prompt(system, user, raw, issues), max_tokens)
            fixed, fixed_issues = validate(fixed_raw)
            if (severity(fixed_issues), len(fixed_issues)) < (severity(issues), len(issues)):
                best, issues = fixed, fixed_issues
        except Exception:
            logger.warning("parallax.%s.repair_failed", stage, exc_info=True)
    report[stage] = {"initial_issues": first, "remaining": issues[:10]}
    return best


def _length_gap(story: dict, duration: int) -> float:
    lo, hi = word_budget(duration, story["format"], story.get("story_mode") or "narrative")
    words = sum(count_words(b["narration"]) for b in story["beats"])
    return max(0, lo - words, words - hi)


def _script_faults(story: dict) -> list[str]:
    c = Checker()
    mode = story.get("story_mode") or "narrative"
    mode_issues(mode, story["beats"], story.get("cast") or [], c)
    script_issues([b["narration"] for b in story["beats"]], c, motif=str((story.get("motif") or {}).get("prop") or ""), mode=mode)
    return c.issues


def keep_edit(story: dict, edited: dict, issues: list[str], duration: int) -> bool:
    """An edit stands unless it breaks something the original had right."""
    if edited is story:
        return False
    if any("is not on screen" in i for i in issues):
        return False
    if _length_gap(edited, duration) > max(_length_gap(story, duration), 3):
        return False
    return severity(_script_faults(edited)) <= severity(_script_faults(story))


def weak_arc(edited: dict) -> str | None:
    critique = edited.get("critique") or {}
    if "topic_fidelity" in critique and critique["topic_fidelity"] < 6:
        return edited.get("rewrite_story") or "drifted from the user's requested topic"
    low = [k for k in (*REVIEW_KEYS, "engagement") if k in critique and critique[k] < 5]
    if edited.get("rewrite_story"):
        return edited["rewrite_story"]
    if len(low) >= 2:
        return "weak " + ", ".join(low)
    return None


async def plan_film(project: dict, synthesize: Callable[[dict], Awaitable[list[dict]]],
                    progress: Callable[[int], Awaitable[None]] | None = None, llm: LLM | None = None) -> tuple[dict, dict]:
    """Produce the story document and the compiled film for a project.

    `synthesize` voices the narration request and returns its word timestamps.
    """
    llm = llm or LunaClient()
    options = parse_options(project.get("visual_style"))
    brief = str(project.get("brief") or "").strip()
    duration = int(project.get("duration_seconds") or 30)
    aspect = str(project.get("aspect_ratio") or "9:16")
    language = str(project.get("language") or "en")
    language = {"en": "English", "es": "Spanish", "fr": "French", "de": "German", "it": "Italian", "nl": "Dutch", "ja": "Japanese"}.get(language.lower(), language)
    report: dict[str, Any] = {"prompt_version": prompts.PROMPT_VERSION}
    # A fresh seed per film keeps faces and casting from repeating across clips.
    seed = seed_for(f"{project.get('id', '')}:{brief}:{secrets.token_hex(8)}")
    rng = random.Random(seed)
    variety = ", ".join([
        f"{rng.choice(VOCAB['face_shapes'])} faces", f"{rng.choice(VOCAB['eye_styles'])} eyes",
        f"{rng.choice(VOCAB['hair_styles'])} hair", f"{rng.choice(VOCAB['builds'])} builds",
    ])
    voice_id = project.get("voice_id")
    voices = catalog(language) if is_auto(voice_id) else None

    async def tick(p: int) -> None:
        if progress:
            await progress(p)

    spice = random.Random(seed ^ 0x70E)
    flavour = f"{spice.choice(prompts.TONES)} tone; {spice.choice(prompts.ANGLES)}"

    async def draft(note: str = "") -> tuple[dict, dict]:
        system, user = prompts.concept_prompt(brief, duration, aspect, language, options, flavour)
        if note:
            user += f"\nAn earlier attempt was rejected: {note}. Choose a clearly different, stronger idea."
        idea = await run_stage(llm, "concept", (system, user), lambda d: validate_concept(d, options), 4000, report)
        idea["brief"] = brief[:400]
        idea["seed"] = seed
        montage = idea.get("story_mode") == "montage"
        if not montage:
            try:
                script = await run_stage(llm, "writer", prompts.writer_prompt(brief, duration, language, idea),
                                         lambda d: validate_script(d, duration, idea), 5000, report)
                if len(script) >= 2:
                    idea["script"] = script
            except Exception:
                logger.warning("parallax.writer_failed", exc_info=True)
        if not note:
            await tick(15)
        made = await run_stage(llm, "director", prompts.director_prompt(brief, duration, aspect, language, idea, None if montage else voices, variety),
                               lambda d: validate_story(d, idea, duration), 14000, report)
        if len(made["beats"]) < 2:
            raise ParallaxPlanError("The director stage returned no usable script")
        if options.get("story") == "dialogue":
            speakers = {b.get("speaker") for b in made["beats"] if b.get("speaker")}
            if made.get("story_mode") != "dialogue" or len(speakers) < 2 or any(not b.get("speaker") for b in made["beats"]):
                raise ParallaxPlanError("Locked dialogue needs characters talking to each other")
        return idea, made

    async def critique_of(story: dict) -> dict:
        try:
            return await run_stage(llm, "critic", prompts.critic_prompt(brief, duration, language, story),
                                   validate_critique, 4000, report)
        except Exception:
            logger.warning("parallax.critic_failed", exc_info=True)
            return {}

    def judged(critique: dict) -> str | None:
        if not critique.get("scores"):
            return None
        verdict = {"critique": critique["scores"]}
        if critique["rewrite_story"]:
            verdict["rewrite_story"] = critique.get("problem") or "the story arc is weak"
        return weak_arc(verdict)

    async def edit(story: dict, critique: dict) -> dict | None:

        def merged(d: dict) -> tuple[dict, list[str]]:
            if critique.get("scores"):
                d = {**d, "scores": critique["scores"], "after": d.get("after") or d.get("scores"), "rewrite_story": False}
            return apply_edit(story, d, duration)
        try:
            out = await run_stage(llm, "editor", prompts.editor_prompt(brief, duration, language, story, critique),
                                  merged, 6000, report)
        except Exception:
            logger.warning("parallax.editor_failed", exc_info=True)
            out = None
        if (out is None or out is story) and critique.get("scores"):
            story["critique"] = critique["scores"]
        return out

    concept, story = await draft()
    await tick(25)
    critique = await critique_of(story)
    fault = judged(critique)
    if fault:
        report["rewrite"] = fault
        saved = dict(report)
        kept = False
        try:
            idea2, story2 = await draft(fault)
            critique2 = await critique_of(story2)
            if critique2.get("scores") and (not judged(critique2) or sum(critique2["scores"].values()) > sum(critique["scores"].values())):
                concept, story, critique = idea2, story2, critique2
                kept = True
        except Exception:
            logger.warning("parallax.rewrite_failed", exc_info=True)
        if not kept:
            report.clear()
            report.update(saved)
    edited = await edit(story, critique)
    if edited is not None and keep_edit(story, edited, report["editor"]["remaining"], duration):
        edited.pop("rewrite_story", None)
        story = edited
    elif edited is not None and edited.get("critique"):
        story["critique"] = edited["critique"]
    await tick(35)

    async def design(prop: dict) -> None:
        try:
            parts = await run_stage(llm, f"prop.{prop['id']}", prompts.prop_prompt(prop, story["palette"], story["look"]),
                                    lambda d: validate_parts(d, prop), 6000, report)
            prop["parts"] = parts
        except Exception:
            logger.warning("parallax.prop_failed", exc_info=True)

    narration = " ".join(b["narration"] for b in story["beats"])
    casting = cast_voices(story, voice_id, language, seed)
    story["voice_cast"] = casting
    customs = [p for p in story["props"] if p["kind"] == "custom"]
    voicing = asyncio.sleep(0, result=([], None)) if story.get("story_mode") == "montage" else synthesize(narration_payload(story, casting))
    tasks = [asyncio.ensure_future(voicing), *(asyncio.ensure_future(design(p)) for p in customs)]
    try:
        voiced, *_ = await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise
    timestamps, audio_seconds = voiced if isinstance(voiced, tuple) else (voiced, None)
    await tick(55)

    words, _ = story_words(story, timestamps, duration, audio_seconds)
    timings = [e - s for s, e in beat_spans(words, duration)]
    choreo_prompt = prompts.choreographer_prompt(story, aspect, timings)
    raw = await llm("choreographer", *choreo_prompt, 16000)
    choreo, issues = validate_choreography(raw, story)
    film = compile_film(story, choreo, timestamps, duration, aspect, seed, options, audio_seconds)
    problems = issues + film["checks"]["issues"]
    report["choreographer"] = {"initial_issues": len(problems)}
    if problems:
        try:
            raw2 = await llm("choreographer.repair", *prompts.repair_prompt(*choreo_prompt, raw, problems), 16000)
            choreo2, issues2 = validate_choreography(raw2, story)
            film2 = compile_film(story, choreo2, timestamps, duration, aspect, seed, options, audio_seconds)
            fixed = issues2 + film2["checks"]["issues"]
            if (severity(fixed), len(fixed)) < (severity(problems), len(problems)):
                choreo, film = choreo2, film2
                problems = issues2 + film2["checks"]["issues"]
        except Exception:
            logger.warning("parallax.choreographer.repair_failed", exc_info=True)
    report["choreographer"]["remaining"] = problems[:10]
    await tick(80)

    concept = {k: v for k, v in concept.items() if k != "seed"}
    story_doc = {"engine": ENGINE, "concept": concept, **story, "narration": narration, "choreography": choreo, "report": report}
    return story_doc, film
