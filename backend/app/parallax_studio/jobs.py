"""Adapters between Parallax Studio and the shared job pipeline."""
from __future__ import annotations

import asyncio
import io
import json
import logging
import shutil
import tempfile
import wave
from pathlib import Path
from typing import Any

from app.core.config import LUNA_MODEL

from . import ENGINE
from .pipeline import plan_film

logger = logging.getLogger("shortclipr.parallax")


def _load(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else v


def parse_timestamps(raw: bytes) -> list[dict]:
    try:
        data = json.loads(raw or b"[]")
    except ValueError:
        return []
    if isinstance(data, dict):
        data = data.get("words") or data.get("timestamps") or []
    return [d for d in data if isinstance(d, dict)] if isinstance(data, list) else []


def silent_wav(seconds: float = 1.0, rate: int = 8000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(2 * int(seconds * rate)))
    return buf.getvalue()


async def plan_job(project: dict, artifacts: dict, storage, synthesize_and_upload, save, progress, speech) -> tuple[dict, dict, list[dict], str, str]:
    cached_plan, cached_film = _load(artifacts.get("story_plan")), _load(artifacts.get("animation_program"))
    if (isinstance(cached_plan, dict) and isinstance(cached_film, dict) and cached_film.get("engine") == ENGINE
            and artifacts.get("audio_object") and artifacts.get("timestamps_object")):
        plan, program = cached_plan, cached_film
        audio_object, ts_object = artifacts["audio_object"], artifacts["timestamps_object"]
    else:
        audio: dict[str, str] = {}

        async def synthesize(payload: dict):
            audio["a"], audio["t"], raw = await synthesize_and_upload(payload)
            stamps = parse_timestamps(raw)
            seconds = None
            if not stamps:
                tmp = Path(tempfile.mkdtemp(prefix="parallax-audio-"))
                try:
                    await storage.download_private(audio["a"], tmp / "a.mp3")
                    seconds = await speech._probe_audio_duration((tmp / "a.mp3").read_bytes())
                except Exception:
                    logger.warning("parallax.audio_probe_failed", exc_info=True)
                finally:
                    shutil.rmtree(tmp, ignore_errors=True)
            return stamps, seconds

        async def tick(p: int) -> None:
            await progress(10 + round(p * 0.42))

        story, film = await plan_film(project, synthesize, tick)
        plan = {**story, "scenes": [{"index": i, "narration": b["narration"], "set": b["set"], "speaker": b.get("speaker")} for i, b in enumerate(story["beats"])]}
        program = {"engine": ENGINE, "film": film, "style": film["look"], "shot_count": len(film["shots"]),
                   "quality_review": {"score": film["checks"]["score"], "issues": film["checks"]["issues"][:10]}}
        extra: dict[str, str] = {}
        if not audio and (film.get("sound") or {}).get("montage"):
            # The shared render pipeline expects an audio object. Montage films keep a silent
            # placeholder there; their music and effects are generated at render time.
            prefix = f"projects/{project.get('user_id', 'unknown')}/{project['id']}/audio"
            audio_object, ts_object = await asyncio.gather(
                storage.upload_bytes_private(silent_wav(), "audio/wav", prefix, ".wav"),
                storage.upload_bytes_private(b"[]", "application/json", prefix, ".json"),
            )
            extra = {"audio_object": audio_object, "timestamps_object": ts_object}
        else:
            audio_object, ts_object = audio["a"], audio["t"]
        try:
            await save(story_plan=json.dumps(plan), animation_program=json.dumps(program), **extra)
        except BaseException:
            if extra:
                await asyncio.gather(*(storage.delete(o) for o in extra.values()), return_exceptions=True)
            raise
        for key in ("audio_object", "timestamps_object"):
            stale = artifacts.get(key)
            if stale and stale not in (audio_object, ts_object):
                try:
                    await storage.delete(stale)
                except Exception:
                    logger.warning("parallax.stale_audio_cleanup_failed")
    scenes = [{
        "index": 0, "start_frame": 0, "end_frame": int(project["duration_seconds"]) * 30,
        "complexity": "medium", "assigned_model": LUNA_MODEL, **program,
    }]
    return plan, program, scenes, audio_object, ts_object
