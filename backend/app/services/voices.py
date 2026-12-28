"""Deepgram Flux TTS (/v2/speak) & Aura-2 Multilingual (/v1/speak) Voice Engine.

Supports:
- Official Deepgram Flux TTS voices divided by gender, age_group, accent, and language
- AI Auto (Smart Cast) mode + multi-character parallel dialogue synthesis
- Exact audio concatenation with natural beat pauses + synchronized word timestamps
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

import httpx

from ..core.config import Settings

logger = logging.getLogger("shortclipr.voices")


# Official Deepgram Flux TTS (/v2/speak) + Aura-2 multilingual (/v1/speak) voice catalog.
# Structured by gender, age_group, language, accent, and storytelling traits.
DEEPGRAM_VOICES: list[dict[str, Any]] = [
    {
        "id": "ai_auto",
        "name": "✦ AI Auto (Smart Multi-Voice Cast)",
        "language": "All",
        "lang_code": "auto",
        "gender": "Auto",
        "age_group": "Auto",
        "accent": "Auto",
        "provider_model": "flux",
        "description": "AI automatically casts the best narrator + distinct character voices matching your story.",
    },
    # ── Deepgram Flux TTS English Voices (/v2/speak) ──
    {
        "id": "flux-hannah-en",
        "name": "Hannah",
        "language": "English (US)",
        "lang_code": "en",
        "gender": "Female",
        "age_group": "Young",
        "accent": "American",
        "provider_model": "flux",
        "description": "Clear, confident, thoughtful, pleasant — ideal for storytelling & casual narration",
    },
    {
        "id": "flux-brooke-en",
        "name": "Brooke",
        "language": "English (US)",
        "lang_code": "en",
        "gender": "Female",
        "age_group": "Young",
        "accent": "American",
        "provider_model": "flux",
        "description": "Energetic, intelligent, fast-paced, upbeat — great for comedy & lively characters",
    },
    {
        "id": "flux-sienna-en",
        "name": "Sienna",
        "language": "English (US)",
        "lang_code": "en",
        "gender": "Female",
        "age_group": "Young Adult",
        "accent": "American",
        "provider_model": "flux",
        "description": "Warm, caring, clear & modern — versatile narrator and protagonist",
    },
    {
        "id": "flux-haley-en",
        "name": "Haley",
        "language": "English (US)",
        "lang_code": "en",
        "gender": "Female",
        "age_group": "Young Adult",
        "accent": "American",
        "provider_model": "flux",
        "description": "Warm, expressive & precise — engaging narrative and expressive dialogue",
    },
    {
        "id": "flux-alexis-en",
        "name": "Alexis",
        "language": "English (US)",
        "lang_code": "en",
        "gender": "Female",
        "age_group": "Adult",
        "accent": "American",
        "provider_model": "flux",
        "description": "Calm, clear, authoritative & empathetic — strong adult character or explainer",
    },
    {
        "id": "flux-cole-en",
        "name": "Cole",
        "language": "English (US)",
        "lang_code": "en",
        "gender": "Male",
        "age_group": "Young",
        "accent": "American",
        "provider_model": "flux",
        "description": "Friendly, clear, energetic & engaging — great for young heroes & comedy",
    },
    {
        "id": "flux-drew-en",
        "name": "Drew",
        "language": "English (US)",
        "lang_code": "en",
        "gender": "Male",
        "age_group": "Young",
        "accent": "American",
        "provider_model": "flux",
        "description": "Confident, relaxed, smooth & calm — cool young lead or modern narrator",
    },
    {
        "id": "flux-kit-en",
        "name": "Kit",
        "language": "English (UK)",
        "lang_code": "en",
        "gender": "Male",
        "age_group": "Young Adult",
        "accent": "British",
        "provider_model": "flux",
        "description": "Friendly, energetic, thoughtful British voice — witty narrator & storytelling",
    },
    {
        "id": "flux-jack-en",
        "name": "Jack",
        "language": "English (UK)",
        "lang_code": "en",
        "gender": "Male",
        "age_group": "Adult",
        "accent": "British",
        "provider_model": "flux",
        "description": "Confident, thoughtful, clear British voice — cinematic documentary & authority",
    },
    {
        "id": "flux-cliff-en",
        "name": "Cliff",
        "language": "English (US)",
        "lang_code": "en",
        "gender": "Male",
        "age_group": "Mature",
        "accent": "American",
        "provider_model": "flux",
        "description": "Deep, confident, calm & raspy — dramatic mature narrator, mentor or parent",
    },
    # ── Deepgram Aura-2 Multilingual Voices (/v1/speak) ──
    {
        "id": "aura-2-celeste-es",
        "name": "Celeste",
        "language": "Spanish",
        "lang_code": "es",
        "gender": "Female",
        "age_group": "Young Adult",
        "accent": "Colombian",
        "provider_model": "aura-2",
        "description": "Expressive, natural Spanish female — lively storytelling & chat",
    },
    {
        "id": "aura-2-diana-es",
        "name": "Diana",
        "language": "Spanish",
        "lang_code": "es",
        "gender": "Female",
        "age_group": "Adult",
        "accent": "Latin American",
        "provider_model": "aura-2",
        "description": "Clear bilingual Spanish/English female — warm narration",
    },
    {
        "id": "aura-2-javier-es",
        "name": "Javier",
        "language": "Spanish",
        "lang_code": "es",
        "gender": "Male",
        "age_group": "Adult",
        "accent": "Latin American",
        "provider_model": "aura-2",
        "description": "Confident bilingual Spanish/English male — dynamic storytelling",
    },
    {
        "id": "aura-2-agathe-fr",
        "name": "Agathe",
        "language": "French",
        "lang_code": "fr",
        "gender": "Female",
        "age_group": "Adult",
        "accent": "French",
        "provider_model": "aura-2",
        "description": "Clear, expressive French female narrator",
    },
    {
        "id": "aura-2-julius-de",
        "name": "Julius",
        "language": "German",
        "lang_code": "de",
        "gender": "Male",
        "age_group": "Adult",
        "accent": "German",
        "provider_model": "aura-2",
        "description": "Confident, articulate German male narrator",
    },
    {
        "id": "aura-2-melia-it",
        "name": "Melia",
        "language": "Italian",
        "lang_code": "it",
        "gender": "Female",
        "age_group": "Young Adult",
        "accent": "Italian",
        "provider_model": "aura-2",
        "description": "Warm, expressive Italian female narrator",
    },
    {
        "id": "aura-2-beatrix-nl",
        "name": "Beatrix",
        "language": "Dutch",
        "lang_code": "nl",
        "gender": "Female",
        "age_group": "Adult",
        "accent": "Dutch",
        "provider_model": "aura-2",
        "description": "Clear, composed Dutch female narrator",
    },
    {
        "id": "aura-2-uzume-ja",
        "name": "Uzume",
        "language": "Japanese",
        "lang_code": "ja",
        "gender": "Female",
        "age_group": "Young Adult",
        "accent": "Japanese",
        "provider_model": "aura-2",
        "description": "Expressive Japanese female voice — anime & storytelling",
    },
]

FALLBACK_VOICES = DEEPGRAM_VOICES
VOICE_BY_ID: dict[str, dict[str, Any]] = {v["id"]: v for v in DEEPGRAM_VOICES}
VALID_SPEAK_VOICE_IDS: frozenset[str] = frozenset(v["id"] for v in DEEPGRAM_VOICES if v["id"] != "ai_auto")

# Map legacy UnrealSpeech/Kokoro IDs smoothly to their closest Deepgram Flux voice
LEGACY_VOICE_MAP: dict[str, str] = {
    "af_bella": "flux-hannah-en",
    "af_nicole": "flux-sienna-en",
    "af_sarah": "flux-alexis-en",
    "af_sky": "flux-brooke-en",
    "am_adam": "flux-drew-en",
    "am_michael": "flux-cliff-en",
    "bf_emma": "flux-haley-en",
    "bf_isabella": "flux-sienna-en",
    "bm_george": "flux-jack-en",
    "bm_lewis": "flux-kit-en",
    "ff_siwis": "aura-2-agathe-fr",
    "ef_dora": "aura-2-celeste-es",
    "em_alex": "aura-2-javier-es",
    "if_sara": "aura-2-melia-it",
    "jf_alpha": "aura-2-uzume-ja",
    "scarlett": "flux-hannah-en",
    "dan": "flux-cliff-en",
    "liv": "flux-brooke-en",
    "will": "flux-cole-en",
    "amy": "flux-sienna-en",
}


def resolve_deepgram_voice_id(voice_id: str | None, language: str = "en") -> str:
    """Resolve any requested/legacy voice ID into a valid Deepgram Flux or Aura-2 model ID."""
    raw = str(voice_id or "").strip()
    low = raw.lower()
    if raw in VALID_SPEAK_VOICE_IDS:
        return raw
    if low in LEGACY_VOICE_MAP:
        return LEGACY_VOICE_MAP[low]
    if low.startswith(("flux-", "aura-2-", "aura-")):
        return low
    # Language-aware default when ai_auto or empty
    lang_low = str(language or "en").strip().lower()
    lang_defaults = {
        "es": "aura-2-celeste-es",
        "spanish": "aura-2-celeste-es",
        "fr": "aura-2-agathe-fr",
        "french": "aura-2-agathe-fr",
        "de": "aura-2-julius-de",
        "german": "aura-2-julius-de",
        "it": "aura-2-melia-it",
        "italian": "aura-2-melia-it",
        "nl": "aura-2-beatrix-nl",
        "dutch": "aura-2-beatrix-nl",
        "ja": "aura-2-uzume-ja",
        "japanese": "aura-2-uzume-ja",
    }
    for key, vid in lang_defaults.items():
        if key in lang_low:
            return vid
    return "flux-hannah-en"


def normalize_text_for_tts(text: str) -> str:
    """Clean markdown, bracketed/parenthetical/asterisk stage directions, and speaker prefixes before Deepgram synthesis."""
    cleaned = str(text or "")
    # Strip bracketed, parenthetical, and asterisked stage directions: [laughs], (whispers), *gasps*
    cleaned = re.sub(r"\[[^\]]*\]", " ", cleaned)
    cleaned = re.sub(r"\([^)]*\)", " ", cleaned)
    cleaned = re.sub(r"\*[^*]{1,60}\*", " ", cleaned)
    # Strip leading scene/shot/visual/speaker labels like "Narrator:", "Scene 1:", "Max:", "SFX:"
    cleaned = re.sub(
        r"^(?:(?:scene|shot|beat|visual|action|sfx|voiceover|narrator|audio)\s*\d*\s*[:\-]\s*)+",
        "",
        cleaned.strip(),
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"^[A-Z][a-z]{1,18}\s*:\s+", "", cleaned)
    cleaned = re.sub(r"[*_`#<>]", "", cleaned)
    # Strip surrounding quotes if the whole line was wrapped in dialogue quotes
    cleaned = cleaned.strip()
    if len(cleaned) >= 2 and cleaned[0] in {'"', "'", "“"} and cleaned[-1] in {'"', "'", "”"}:
        cleaned = cleaned[1:-1].strip()
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


LANGUAGE_CODES = {"english": "en", "spanish": "es", "french": "fr", "german": "de", "italian": "it", "dutch": "nl", "japanese": "ja"}


def language_code(language: str | None) -> str:
    """Two-letter code for a language name or code, such as 'Spanish' or 'es-MX'."""
    low = str(language or "en").strip().lower()
    for name, code in LANGUAGE_CODES.items():
        if name in low:
            return code
    return low[:2] or "en"


_BITRATES = {
    1: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0],
    2: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0],
}
_RATES = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}


def mp3_frames(data: bytes) -> list[tuple[bytes, float]]:
    """Split an MP3 into its audio frames and their durations, dropping tags and header frames."""
    i = 0
    if data[:3] == b"ID3" and len(data) >= 10:
        size = (data[6] & 0x7F) << 21 | (data[7] & 0x7F) << 14 | (data[8] & 0x7F) << 7 | (data[9] & 0x7F)
        i = 10 + size
    frames: list[tuple[bytes, float]] = []
    n = len(data)
    while i + 4 <= n:
        h = data[i:i + 4]
        if h[0] != 0xFF or (h[1] & 0xE0) != 0xE0:
            i += 1
            continue
        ver, layer = (h[1] >> 3) & 3, (h[1] >> 1) & 3
        br_i, sr_i, pad = h[2] >> 4, (h[2] >> 2) & 3, (h[2] >> 1) & 1
        if ver == 1 or layer != 1 or br_i in (0, 15) or sr_i == 3:
            i += 1
            continue
        rate = _RATES[ver][sr_i]
        br = _BITRATES[1 if ver == 3 else 2][br_i] * 1000
        samples = 1152 if ver == 3 else 576
        length = (144 if ver == 3 else 72) * br // rate + pad
        if length < 4 or i + length > n:
            break
        frame = data[i:i + length]
        if not (not frames and (b"Xing" in frame[:48] or b"Info" in frame[:48] or b"VBRI" in frame[:48])):
            frames.append((frame, samples / rate))
        i += length
    return frames


def join_mp3(segments: list[tuple[bytes, int]]) -> tuple[bytes, list[float]] | None:
    """Join MP3 clips frame by frame with silent gaps; None when the clips cannot be joined directly."""
    parsed = [mp3_frames(a) for a, _ in segments]
    if any(not f for f in parsed):
        return None
    fmt = {(f[0][0][1] & 0xFE, f[0][0][2] & 0x0C, f[0][0][3] >> 6 == 3) for f in parsed}
    if len(fmt) != 1:
        return None
    out = bytearray()
    starts: list[float] = []
    cursor = 0.0
    for idx, (frames, (_, pause_ms)) in enumerate(zip(parsed, segments, strict=True)):
        starts.append(cursor)
        for frame, dur in frames:
            out += frame
            cursor += dur
        gap = max(0.0, min(0.8, (pause_ms or 0) / 1000.0)) if idx < len(segments) - 1 else 0.0
        if gap:
            head, dur = frames[0][0][:4], frames[0][1]
            head = bytes([head[0], head[1] | 1, head[2], head[3]])
            silent = head + bytes(len(frames[0][0]) - 4)
            for _ in range(round(gap / dur)):
                out += silent
                cursor += dur
    return bytes(out), starts


def catalog_for_prompt(language: str = "en") -> list[dict[str, str]]:
    """Compact Deepgram voice catalog passed to the AI Story Architect for smart casting."""
    lang_low = str(language or "en").strip().lower()
    is_english = lang_low.startswith("en") or "english" in lang_low or lang_low in {"", "auto", "all"}
    items = []
    for v in DEEPGRAM_VOICES:
        if v["id"] == "ai_auto":
            continue
        if is_english and v["lang_code"] != "en":
            continue
        if not is_english and v["lang_code"] not in {language_code(lang_low), "en"}:
            continue
        items.append({
            "id": v["id"],
            "name": v["name"],
            "gender": v["gender"],
            "age_group": v["age_group"],
            "language": v["language"],
            "accent": v["accent"],
            "traits": v["description"],
        })
    return items or [
        {
            "id": v["id"], "name": v["name"], "gender": v["gender"],
            "age_group": v["age_group"], "language": v["language"],
            "accent": v["accent"], "traits": v["description"],
        }
        for v in DEEPGRAM_VOICES if v["id"] != "ai_auto"
    ]


class VoiceCatalogue:
    """Provides the structured Deepgram Flux & Aura-2 voice catalog."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._voices: list[dict[str, Any]] = DEEPGRAM_VOICES

    async def list(self) -> list[dict[str, Any]]:
        return list(self._voices)


class DeepgramTTS:
    """Synthesizes single-narrator and multi-character dialogue via Deepgram Flux (/v2/speak) & Aura-2 (/v1/speak)."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.api_key = (settings.DEEPGRAM_API_KEY or "").strip()
        self.base_url = (settings.DEEPGRAM_API_BASE or "https://api.deepgram.com").rstrip("/")
        self.enable_stt_timestamps = bool(getattr(settings, "DEEPGRAM_ENABLE_STT_TIMESTAMPS", True))

    @staticmethod
    def _estimate_word_timestamps(
        text: str,
        duration_seconds: float,
        *,
        offset_s: float = 0.0,
        speaker: str = "narrator",
        beat_index: int | None = None,
    ) -> list[dict[str, Any]]:
        words = re.findall(r"[A-Za-z0-9'\u2019\-]+|[.,!?;:\u2014]+", text)
        spoken = [w for w in words if re.search(r"[A-Za-z0-9]", w)]
        if not spoken:
            return []
        weights = [max(2.0, len(re.sub(r"[^A-Za-z0-9]", "", w)) + 1.5) for w in spoken]
        total_weight = sum(weights) or 1.0
        total_dur = max(0.35, float(duration_seconds) if duration_seconds > 0 else len(spoken) * 0.36)
        cursor = float(offset_s)
        entries: list[dict[str, Any]] = []
        for word, weight in zip(spoken, weights, strict=True):
            span = total_dur * (weight / total_weight)
            entry: dict[str, Any] = {
                "word": word,
                "start": round(cursor, 3),
                "end": round(cursor + span, 3),
                "speaker": speaker,
            }
            if beat_index is not None:
                entry["beat_index"] = beat_index
            entries.append(entry)
            cursor += span
        return entries

    @staticmethod
    async def _probe_audio_duration(audio_bytes: bytes) -> float:
        """Probe exact MP3 duration via ffprobe when available, else estimate from bitrate."""
        ffprobe = os.getenv("FFPROBE_PATH", shutil.which("ffprobe") or "")
        if ffprobe and audio_bytes:
            tmp_dir = Path(tempfile.mkdtemp(prefix="shortclipr-dg-probe-"))
            try:
                mp3_path = tmp_dir / "clip.mp3"
                mp3_path.write_bytes(audio_bytes)
                proc = await asyncio.create_subprocess_exec(
                    ffprobe, "-v", "error", "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1", str(mp3_path),
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                )
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=15)
                if proc.returncode == 0:
                    val = float((stdout.decode(errors="ignore") or "0").strip() or 0)
                    if val > 0:
                        return val
            except Exception:
                pass
            finally:
                shutil.rmtree(tmp_dir, ignore_errors=True)
        frames = mp3_frames(audio_bytes) if audio_bytes else []
        if frames:
            return sum(d for _, d in frames)
        # Fallback estimate: Deepgram MP3 default ~48-64 kbps (~6000-8000 bytes/sec)
        return max(0.4, len(audio_bytes) / 6000.0) if audio_bytes else 0.0

    async def _extract_stt_word_timestamps(
        self,
        client: httpx.AsyncClient,
        audio_bytes: bytes,
        language: str = "en",
    ) -> list[dict[str, Any]] | None:
        """Optionally align synthesized MP3 via Deepgram Nova-3 STT for exact millisecond word timestamps."""
        if not self.enable_stt_timestamps or not self.api_key or not audio_bytes:
            return None
        lang_code = language_code(language)
        try:
            resp = await client.post(
                f"{self.base_url}/v1/listen",
                params={"model": "nova-3", "language": lang_code, "punctuate": "true"},
                headers={
                    "Authorization": f"Token {self.api_key}",
                    "Content-Type": "audio/mpeg",
                },
                content=audio_bytes,
                timeout=30.0,
            )
            if resp.status_code != 200:
                return None
            payload = resp.json()
            channels = (payload.get("results") or {}).get("channels") or []
            if not channels:
                return None
            alts = channels[0].get("alternatives") or []
            if not alts:
                return None
            raw_words = alts[0].get("words") or []
            out: list[dict[str, Any]] = []
            for item in raw_words:
                word = str(item.get("punctuated_word") or item.get("word") or "").strip()
                if not word:
                    continue
                out.append({
                    "word": word,
                    "start": round(float(item.get("start") or 0.0), 3),
                    "end": round(float(item.get("end") or 0.0), 3),
                })
            return out or None
        except Exception:
            logger.debug("deepgram.stt_timestamp_fallback", exc_info=True)
            return None

    async def _speak_once(
        self,
        client: httpx.AsyncClient,
        text: str,
        voice_id: str,
        *,
        speed: float = 1.0,
    ) -> bytes:
        """Call Deepgram /v2/speak (Flux TTS) or /v1/speak (Aura-2) and return MP3 bytes."""
        if not self.api_key:
            raise RuntimeError("DEEPGRAM_API_KEY is not configured")
        model = resolve_deepgram_voice_id(voice_id)
        is_flux = model.startswith("flux-")
        endpoint = f"{self.base_url}/v2/speak" if is_flux else f"{self.base_url}/v1/speak"
        clamped_speed = round(max(0.7, min(1.5, float(speed or 1.0))) * 20) / 20.0
        params: dict[str, Any] = {
            "model": model,
            "encoding": "mp3",
        }
        if abs(clamped_speed - 1.0) >= 0.04:
            params["speed"] = clamped_speed

        headers = {
            "Authorization": f"Token {self.api_key}",
            "Content-Type": "application/json",
        }
        clean_text = normalize_text_for_tts(text)
        if not clean_text:
            raise RuntimeError("Cannot synthesize empty narration text")

        last_err: Exception | None = None
        for attempt in range(3):
            try:
                resp = await client.post(endpoint, params=params, headers=headers, json={"text": clean_text})
                if resp.status_code in {429, 500, 502, 503, 504} and attempt < 2:
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
                resp.raise_for_status()
                if not resp.content:
                    raise RuntimeError(f"Deepgram returned empty audio for model={model}")
                return resp.content
            except Exception as err:
                last_err = err
                if attempt < 2 and isinstance(err, (httpx.TimeoutException, httpx.ConnectError)):
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
                raise
        assert last_err is not None
        raise last_err

    async def synthesize(
        self,
        text: str,
        voice_id: str,
        *,
        language: str = "en",
        speed: float = 1.0,
    ) -> tuple[bytes, bytes]:
        """Synthesize single-voice narration and return (mp3_bytes, timestamps_json_bytes)."""
        resolved_voice = resolve_deepgram_voice_id(voice_id, language=language)
        async with httpx.AsyncClient(timeout=90.0) as client:
            audio_bytes = await self._speak_once(client, text, resolved_voice, speed=speed)
            stt_words = await self._extract_stt_word_timestamps(client, audio_bytes, language=language)
        if stt_words:
            timestamps = stt_words
        else:
            dur = await self._probe_audio_duration(audio_bytes)
            timestamps = self._estimate_word_timestamps(normalize_text_for_tts(text), dur)
        return audio_bytes, json.dumps(timestamps).encode("utf-8")

    @staticmethod
    async def _concat_mp3_segments(
        segment_audios: list[tuple[bytes, int]],
    ) -> tuple[bytes, list[float]]:
        """Concatenate MP3 clips with silence gaps via FFmpeg, returning (merged_mp3, start_offsets_s)."""
        if not segment_audios:
            raise RuntimeError("No audio segments to concatenate")
        if len(segment_audios) == 1:
            return segment_audios[0][0], [0.0]

        ffmpeg = os.getenv("FFMPEG_PATH", shutil.which("ffmpeg") or "")
        durations: list[float] = []
        for audio_bytes, _ in segment_audios:
            durations.append(await DeepgramTTS._probe_audio_duration(audio_bytes))

        starts: list[float] = []
        cursor = 0.0
        for idx, ((_, pause_ms), dur) in enumerate(zip(segment_audios, durations, strict=True)):
            starts.append(cursor)
            gap_s = max(0.0, min(0.8, (pause_ms or 0) / 1000.0)) if idx < len(segment_audios) - 1 else 0.0
            cursor += dur + gap_s

        if not ffmpeg:
            # Without ffmpeg, stitch the MP3 frames directly so offsets match the audio.
            return join_mp3(segment_audios) or (b"".join(a for a, _ in segment_audios), starts)

        tmp_dir = Path(tempfile.mkdtemp(prefix="shortclipr-dg-mix-"))
        try:
            args = [ffmpeg, "-y", "-v", "error"]
            filter_parts: list[str] = []
            concat_inputs: list[str] = []
            for idx, (audio_bytes, pause_ms) in enumerate(segment_audios):
                seg_path = tmp_dir / f"seg_{idx}.mp3"
                seg_path.write_bytes(audio_bytes)
                args.extend(["-i", str(seg_path)])
                gap_ms = max(0, min(800, int(pause_ms or 0))) if idx < len(segment_audios) - 1 else 0
                if gap_ms > 0:
                    filter_parts.append(
                        f"[{idx}:a]aresample=24000,aformat=channel_layouts=mono,apad=pad_dur={gap_ms/1000.0:.3f}[a{idx}]"
                    )
                else:
                    filter_parts.append(f"[{idx}:a]aresample=24000,aformat=channel_layouts=mono[a{idx}]")
                concat_inputs.append(f"[a{idx}]")
            filter_parts.append(f"{''.join(concat_inputs)}concat=n={len(segment_audios)}:v=0:a=1[out]")
            out_path = tmp_dir / "merged.mp3"
            args.extend([
                "-filter_complex", ";".join(filter_parts),
                "-map", "[out]",
                "-c:a", "libmp3lame",
                "-b:a", "128k",
                str(out_path),
            ])
            proc = await asyncio.create_subprocess_exec(
                *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
            if proc.returncode != 0 or not out_path.is_file():
                logger.warning(
                    "deepgram.ffmpeg_concat_fallback",
                    extra={"stderr": stderr.decode(errors="ignore")[:300]},
                )
                return join_mp3(segment_audios) or (b"".join(a for a, _ in segment_audios), starts)
            return out_path.read_bytes(), starts
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    @staticmethod
    def _tag_grouped_beats(words: list[dict[str, Any]], beats: list[dict[str, Any]]) -> None:
        """Split the words of one spoken group across the beats it contains."""
        if len(beats) < 2 or not words:
            return
        counts = [max(1, int(b.get("words") or 1)) for b in beats]
        total = sum(counts)
        start = 0
        cum = 0
        for b, c in zip(beats, counts, strict=True):
            cum += c
            end = round(cum / total * len(words))
            for w in words[start:end]:
                w["beat_index"] = b["index"]
            start = end

    async def synthesize_dialogue(
        self,
        segments: list[dict[str, Any]],
        default_voice_id: str,
        *,
        language: str = "en",
    ) -> tuple[bytes, bytes]:
        """Synthesize multi-character / narrator dialogue segments in parallel and stitch in sync."""
        cleaned_segments = []
        for seg in segments:
            if not isinstance(seg, dict):
                continue
            txt = normalize_text_for_tts(str(seg.get("text") or ""))
            if not txt:
                continue
            cleaned_segments.append({
                "speaker": str(seg.get("speaker") or "narrator").strip() or "narrator",
                "voice_id": resolve_deepgram_voice_id(seg.get("voice_id") or default_voice_id, language=language),
                "text": txt,
                "speed": float(seg.get("speed") or 1.0),
                "pause_after_ms": int(seg.get("pause_after_ms") if seg.get("pause_after_ms") is not None else 160),
                "beat_index": seg.get("beat_index"),
                "beats": [b for b in seg.get("beats") or [] if isinstance(b, dict) and b.get("index") is not None]
                if isinstance(seg.get("beats"), list) else [],
            })
        if not cleaned_segments:
            raise RuntimeError("No valid dialogue segments to synthesize")

        guard = asyncio.Semaphore(4)
        async with httpx.AsyncClient(timeout=90.0) as client:
            async def _synth_one(seg: dict[str, Any]) -> tuple[bytes, float]:
                async with guard:
                    audio = await self._speak_once(client, seg["text"], seg["voice_id"], speed=seg["speed"])
                    dur = await self._probe_audio_duration(audio)
                    return audio, dur

            synthesized = await asyncio.gather(*(_synth_one(s) for s in cleaned_segments))
            merged_audio, start_offsets = await self._concat_mp3_segments([
                (audio, seg["pause_after_ms"])
                for (audio, _), seg in zip(synthesized, cleaned_segments, strict=True)
            ])
            # Build exact per-segment cumulative timestamps (preserving speaker & beat_index metadata!)
            all_timestamps: list[dict[str, Any]] = []
            for seg, (_, dur), offset_s in zip(cleaned_segments, synthesized, start_offsets, strict=True):
                words = self._estimate_word_timestamps(
                    seg["text"],
                    dur,
                    offset_s=offset_s,
                    speaker=seg["speaker"],
                    beat_index=seg["beat_index"],
                )
                self._tag_grouped_beats(words, seg["beats"])
                all_timestamps.extend(words)
            # Optionally refine word timings via Deepgram STT while preserving speaker/beat mapping
            stt_words = await self._extract_stt_word_timestamps(client, merged_audio, language=language)
            if stt_words and len(stt_words) >= max(3, int(len(all_timestamps) * 0.7)):
                # Tag each STT word with the speaker/beat active at its midpoint
                for w in stt_words:
                    mid = (w["start"] + w["end"]) * 0.5
                    matched_seg = cleaned_segments[-1]
                    for idx_s, seg in enumerate(cleaned_segments):
                        seg_start = start_offsets[idx_s]
                        seg_end = start_offsets[idx_s + 1] if idx_s + 1 < len(start_offsets) else 1e9
                        if seg_start <= mid < seg_end:
                            matched_seg = seg
                            break
                    w["speaker"] = matched_seg["speaker"]
                    if matched_seg.get("beat_index") is not None:
                        w["beat_index"] = matched_seg["beat_index"]
                    w["_seg"] = id(matched_seg)
                for seg in cleaned_segments:
                    self._tag_grouped_beats([w for w in stt_words if w["_seg"] == id(seg)], seg["beats"])
                for w in stt_words:
                    del w["_seg"]
                all_timestamps = stt_words

        return merged_audio, json.dumps(all_timestamps).encode("utf-8")


# Backward-compatible alias during transition
UnrealSpeech = DeepgramTTS
