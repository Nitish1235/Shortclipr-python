"""Renders a compiled Parallax Studio film and mixes its soundtrack."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import signal
import tempfile
from collections import deque
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.services.drawn_by_code_renderer import NonRetryableRenderError

from . import ENGINE, ROOT
from .audio import render_soundtrack
from .compiler import SIZES

logger = logging.getLogger("shortclipr.parallax")


def validate_film(film: Any, aspect: str, duration: int) -> None:
    if not isinstance(film, dict) or film.get("engine") != ENGINE:
        raise NonRetryableRenderError("Persisted program is not a Parallax Studio film")
    w, h = SIZES.get(aspect, (0, 0))
    if (film.get("width"), film.get("height")) != (w, h) or film.get("duration") != duration:
        raise NonRetryableRenderError("Parallax Studio film does not match the project's size or duration")
    for key in ("sets", "cast", "shots", "actors", "objects", "world", "palette"):
        if key not in film:
            raise NonRetryableRenderError(f"Parallax Studio film is missing {key}")
    if not film["shots"]:
        raise NonRetryableRenderError("Parallax Studio film has no shots")


class ParallaxRenderer:
    def __init__(self) -> None:
        root = Path(os.getenv("DRAWN_BY_CODE_ROOT", "/app/drawn_by_code"))
        self.modules = root / "node_modules"
        self.node = os.getenv("NODE_BINARY", shutil.which("node") or "node")
        self.ffmpeg = os.getenv("FFMPEG_PATH", shutil.which("ffmpeg") or "ffmpeg")
        self.chrome = os.getenv("CHROME_PATH", shutil.which("chromium") or "chromium")
        self.timeout = max(60, int(os.getenv("DRAWN_BY_CODE_RENDER_TIMEOUT", "1100")))

    @staticmethod
    async def _kill(proc: asyncio.subprocess.Process) -> None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            try:
                proc.kill()
            except ProcessLookupError:
                pass
        await proc.wait()

    async def render(self, plan: dict, output_path: Path, progress_callback: Callable[[int], Awaitable[None]] | None = None,
                     build_contact_sheet: bool = False) -> tuple[Path, None]:
        film = plan["parallax_film"]
        work = Path(tempfile.mkdtemp(prefix="parallax-"))
        try:
            src = work / "film.json"
            src.write_text(json.dumps(film), encoding="utf-8")
            env = {**os.environ, "CHROME_PATH": self.chrome, "FFMPEG_PATH": self.ffmpeg}
            output_path.parent.mkdir(parents=True, exist_ok=True)
            proc = await asyncio.create_subprocess_exec(
                self.node, str(ROOT / "runtime" / "render.mjs"), str(src), "--out", str(output_path), "--modules", str(self.modules),
                env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, start_new_session=True,
            )
            tail: deque[str] = deque(maxlen=30)
            loop = asyncio.get_running_loop()
            deadline = loop.time() + self.timeout
            try:
                assert proc.stdout
                while True:
                    line = await asyncio.wait_for(proc.stdout.readline(), timeout=max(0.1, deadline - loop.time()))
                    if not line:
                        break
                    msg = line.decode(errors="replace").strip()
                    tail.append(msg[-500:])
                    if msg.startswith("{") and progress_callback:
                        try:
                            ev = json.loads(msg)
                        except ValueError:
                            continue
                        if ev.get("event") == "parallax.progress":
                            try:
                                await progress_callback(int(ev["progress"]))
                            except Exception:
                                logger.exception("parallax.progress_failed")
                code = await asyncio.wait_for(proc.wait(), timeout=max(0.1, deadline - loop.time()))
            except (asyncio.TimeoutError, asyncio.CancelledError):
                await self._kill(proc)
                raise
            if code != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
                raise RuntimeError("Parallax Studio render failed: " + "\n".join(tail)[-2000:])
            return output_path, None
        finally:
            shutil.rmtree(work, ignore_errors=True)

    async def mix_audio(self, film: dict, narration: Path, out: Path) -> Path:
        """Fit the narration to the timeline and lay music and effects under it."""
        sound = film.get("sound") or {}
        tempo = float(sound.get("tempo") or 1.0)
        duration = float(film["duration"])
        bed = await asyncio.to_thread(render_soundtrack, film, out.with_suffix(".bed.wav"))
        if sound.get("montage"):
            if bed:
                cmd = [self.ffmpeg, "-y", "-v", "error", "-i", str(bed), "-af",
                       f"aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-15:TP=-1.5:LRA=11,aresample=44100,apad,atrim=0:{duration}"]
            else:
                cmd = [self.ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
            return await self._mix([*cmd, "-t", str(duration), "-c:a", "pcm_s16le", str(out)], out)
        voice = f"[0:a]aresample=44100,aformat=channel_layouts=stereo,atempo={tempo:.4f},apad,atrim=0:{duration}[v]"
        cmd = [self.ffmpeg, "-y", "-v", "error", "-i", str(narration)]
        if bed:
            cmd += ["-i", str(bed)]
            graph = (voice + ";[v]asplit=2[vo][sc];[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.55[b];"
                     "[b][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[duck];"
                     "[vo][duck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=11,aresample=44100[a]")
        else:
            graph = voice + ";[v]loudnorm=I=-15:TP=-1.5:LRA=11,aresample=44100[a]"
        cmd += ["-filter_complex", graph, "-map", "[a]", "-t", str(duration), "-c:a", "pcm_s16le", str(out)]
        return await self._mix(cmd, out)

    async def _mix(self, cmd: list[str], out: Path) -> Path:
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE, start_new_session=True)
        try:
            _, err = await asyncio.wait_for(proc.communicate(), timeout=180)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            await self._kill(proc)
            raise
        if proc.returncode != 0 or not out.is_file():
            raise RuntimeError("Parallax Studio audio mix failed: " + err.decode(errors="replace")[-800:])
        return out
