# Parallax Studio

A data-driven 2.5D animation engine. Projects with `clip_type` set to `Parallax Studio` use this engine and its own prompts. The existing prompt system and renderer are not involved.

## Flow

1. **Concept**: three ideas are proposed and one is chosen.
2. **Director**: writes the cast, sets, props, palette and a beat-by-beat script. The film is either a narrator's story or characters talking to each other.
3. **Editor**: rewrites the spoken lines and scores them. A weak hook, a missing turn, an ending that does not answer the opening, or a mix of narration and dialogue is sent back.
4. **Voice and props**: spoken lines are recorded one beat at a time with the shared Deepgram voices, with a pause before the turn and the payoff, while custom props are designed as named parts. A narrative film uses one narrator. A dialogue film gives each speaking character a distinct voice when AI Auto is on; a chosen voice reads every line.
5. **Choreographer**: plans blocking, camera coverage and actions anchored to spoken words.
6. **Compiler**: resolves timing, layout, world state, camera, captions and sound cues, then runs rule checks.
7. **Renderer**: draws the film with a depth camera in headless Chromium and encodes it with FFmpeg.

Each model stage is validated. Problems are sent back once for repair, and the repair is kept only when it has fewer problems.

## Files

- `vocabulary.json`: every allowed value, shared by prompts, validation, compiler and runtime.
- `prompts.py`: the prompt stages.
- `schema.py`: validation and normalization.
- `compiler.py`: the film compiler and rule checks.
- `rules.py`: the visual rule book. `vocabulary.json` holds `rules`: a camera choice for each beat role plus short camera, motion, colour and graphics rules. The prompts show them, and the compiler enforces the cheap ones (no repeated moves, rare snap zooms and dutch angles, following moving subjects, staggered actions, bystander reactions, distinct character colours).
- `voices.py`: voice casting and the narration request.
- `pipeline.py`, `jobs.py`: orchestration and the job pipeline adapter.
- `renderer.py`, `audio.py`, `runtime/`: rendering and sound.
- `runtime/rig.js`: the character rig adapted from the 2D rig, with joint-angle poses, fingered hands and parametric faces. Each film gets a fresh seed, so every clip has new faces.

## Options

The frontend stores options in `visual_style`:
`Parallax Studio|format:story|look:storybook|story:auto|captions:on|sound:on`.

`story` is `auto`, `narrative` or `dialogue`. Auto keeps a narrator unless the story needs characters to talk to each other. A film never mixes the two modes. In dialogue mode every line is the character's own words. Tags such as "he is talking", "she said", reported speech, stage directions, and narrator framing are rejected and sent back for repair.

The `stickman` look draws stick figures in outlined sets, glides the camera between shots in the same set and uses shorter, larger captions. Each film picks one of six stick figure styles (`stick_styles`), and every figure gets its own proportions, face, hair and clothing details.

## Sound

`audio.py` has 15 music moods, each with its own instruments, rhythm and harmony. The film seed varies key, tempo, chords and melody, and `music_shift` changes mood at the turn or payoff. Sound effects follow the prop's material and the action, footsteps follow the set, and each set has a quiet ambience.

## Rendering a film locally

```
CHROME_PATH=/path/to/chrome node runtime/render.mjs film.json --modules ../../drawn_by_code/node_modules --out film.mp4
```

Use `--stills 1,2.5 --out frames/` to render single frames.
