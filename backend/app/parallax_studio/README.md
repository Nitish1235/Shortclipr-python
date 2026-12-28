# Parallax Studio

A data-driven 2.5D animation engine. Projects with `clip_type` set to `Parallax Studio` use this engine and its own prompts. The existing prompt system and renderer are not involved.

## Flow

1. **Concept**: three ideas are proposed and one is chosen.
2. **Director**: writes the cast, sets, props, palette and a beat-by-beat script.
3. **Editor**: grades and rewrites the narration.
4. **Voice and props**: narration is recorded with the shared Deepgram voices while custom props are designed as named parts. AI Auto casts a narrator and a distinct voice for each speaking character; a chosen voice reads every line.
5. **Choreographer**: plans blocking, camera coverage and actions anchored to spoken words.
6. **Compiler**: resolves timing, layout, world state, camera, captions and sound cues, then runs rule checks.
7. **Renderer**: draws the film with a depth camera in headless Chromium and encodes it with FFmpeg.

Each model stage is validated. Problems are sent back once for repair, and the repair is kept only when it has fewer problems.

## Files

- `vocabulary.json`: every allowed value, shared by prompts, validation, compiler and runtime.
- `prompts.py`: the prompt stages.
- `schema.py`: validation and normalization.
- `compiler.py`: the film compiler and rule checks.
- `voices.py`: voice casting and the narration request.
- `pipeline.py`, `jobs.py`: orchestration and the job pipeline adapter.
- `renderer.py`, `audio.py`, `runtime/`: rendering and sound.
- `runtime/rig.js`: the character rig adapted from the 2D rig, with joint-angle poses, fingered hands and parametric faces. Each film gets a fresh seed, so every clip has new faces.

## Options

The frontend stores options in `visual_style`:
`Parallax Studio|format:story|look:storybook|captions:on|sound:on`.

## Rendering a film locally

```
CHROME_PATH=/path/to/chrome node runtime/render.mjs film.json --modules ../../drawn_by_code/node_modules --out film.mp4
```

Use `--stills 1,2.5 --out frames/` to render single frames.
