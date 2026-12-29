# Parallax Studio

A data-driven 2.5D animation engine. Projects with `clip_type` set to `Parallax Studio` use this engine and its own prompts. The existing prompt system and renderer are not involved.

## Flow

1. **Concept**: three ideas are proposed and one is chosen, nudged by a seeded tone and angle.
2. **Writer**: writes the story freely in a few scenes. Montage films skip this stage.
3. **Director**: maps that story onto the cast, sets, props, palette, scene composition and beats. The film is a narrator's story, characters talking to each other, or a silent montage.
4. **Critic and editor**: a separate critic scores the script. A dull or arc-less story is redrafted once. The editor then rewrites the lines against that critique and keeps each line tied to what the beat shows.
5. **Voice and props**: a montage film skips voice recording and is timed to the music beat. Otherwise spoken lines are recorded with the shared Deepgram voices. Narration is voiced in continuous runs, dialogue one line at a time, and both pause before the turn and the payoff, while custom props are designed as named parts. A narrative film uses one narrator. A dialogue film gives each speaking character a distinct voice when AI Auto is on; a chosen voice reads every line.
6. **Choreographer**: plans blocking, camera coverage and actions anchored to words, and times the composition blocks.
7. **Compiler**: resolves timing, layout, world state, camera, captions and sound cues. It acts out each beat's `change`, varies repeated framing, and then runs rule checks, including a check for repeated pictures.
8. **Renderer**: draws the film with a depth camera in headless Chromium and encodes it with FFmpeg.

Each model stage is validated. Problems are sent back once for repair, and the repair is kept only when its problems weigh less.

## Files

- `vocabulary.json`: every allowed value, shared by prompts, validation, compiler and runtime.
- `prompts.py`: the prompt stages.
- `schema.py`: validation and normalization.
- `aliases.py`: common alternate names for sets, shots, poses and actions.
- `picture.py`: reads actions from a line and spots repeated pictures.
- `compiler.py`: the film compiler and rule checks.
- `palette.py`: the colour systems. Each palette has a background base, a light of the opposite temperature, a hero colour that stands out against the set, one focus accent and a keyword colour. Palettes are picked by topic with seeded variety, checked for contrast and repaired when a custom colour clashes with the set.
- `composition.py`: validation of the scene composition and of each beat's `stage`.
- `staging.py`: the compiler used for composed films. It lays out lanes and chambers, moves the cast through scrolling worlds, frames the camera around captions and overlays, and schedules block sound effects.
- `rules.py`: the visual rule book. `vocabulary.json` holds `rules`: a camera choice for each beat role plus short camera, motion, colour and graphics rules. The prompts show them, and the compiler enforces the cheap ones (no repeated moves, rare snap zooms and dutch angles, following moving subjects, staggered actions, bystander reactions, distinct character colours).
- `previews.py`: the preview scenes drawn on the studio page.
- `voices.py`: voice casting and the narration request.
- `pipeline.py`, `jobs.py`: orchestration and the job pipeline adapter.
- `renderer.py`, `audio.py`, `runtime/`: rendering and sound.
- `runtime/compose.js`: draws composed films: palette lighting, split panes, lanes, cross-sections, cutaways, focus highlights, name tags, signs, the tracker card and the caption styles.
- `runtime/rig.js`: the character rig adapted from the 2D rig, with joint-angle poses, fingered hands and parametric faces. Each film gets a fresh seed, so every clip has new faces.

## Options

The frontend stores options in `visual_style`:
`Parallax Studio|format:story|look:storybook|palette:dusk_ember|story:auto|captions:on|sound:on`. `palette` is optional; without it a palette is chosen from the topic.

`story` is `auto`, `narrative`, `dialogue` or `montage`. Auto keeps a narrator unless the story needs characters to talk to each other, and may pick montage only for formats that allow it. A film never mixes modes. In dialogue mode every line is the character's own words. Tags such as "he is talking", "she said", reported speech, stage directions, and narrator framing are rejected and sent back for repair.

### Montage

`montage` has no voice. Each beat is a short caption of at most 8 words, paced on the music beat. Captions are always on, narrator framing and spoken lines are rejected, and the soundtrack is music and effects only. Auto uses montage only for formats marked `"montage": true`.

### Looks

The `vivid_ink` look uses thick outlines with the palette lighting. The `stickman` look draws stick figures in outlined sets, glides the camera between shots in the same set and uses shorter, larger captions. Each film picks one of six stick figure styles (`stick_styles`), and every figure gets its own proportions, face, hair and clothing details.

## Visual foundation

Every format shares one set of reusable blocks. New films describe them in `composition` and in each beat's `stage`. The director enables only the blocks a topic needs. Classic formats without blocks keep the original rendering path.

- **Layout**: `single`, `split` (two panes with tags, tints and their own captions, poses and framing; stacked on 9:16 and 1:1, side by side on 16:9) or `lanes` (two stacked paths where a character can cross over).
- **World**: `open` or `section`. A section world slices the ground open in one of six materials and reveals rooms, tunnels, caves or vaults as the story reaches them.
- **Travel**: `scroll` moves the cast and camera through an extended world.
- **Lighting**: `soft`, `contrast` or `glow`, with light pools, rim light and a palette grade.
- **Cutaways**: a close-up diagram of the inside of a subject (`layers`, `cells`, `gears`, `flow`, `fibers`, `circuit`, `core`) with an optional picture-in-picture character inset.
- **Focus**: `glow`, `xray` or `outline` on a character's body region or a prop.
- **Progression and tracker**: a character or prop changes over the film (`build`, `slim`, `grow`, `shrink`, `charge`, `fill`, `wear`), optionally with a counter card.
- **Labels**: floating tags on characters and props, and signs placed in a set.
- **Conditions**: per-beat time of day and weather changes.
- **Captions**: `standard`, `punch`, `lead_in` and `keyword`. Styled captions move away from faces and stay inside the safe area.

The short-form formats (`transformation`, `what_if`, `comparison`, `how_it_works`, `parallel`) are entries in `vocabulary.json` that set their structure, default blocks, pacing and music.

## Sound

`audio.py` has 17 music moods, including the fast `energetic` mood, each with its own instruments, rhythm and harmony. The film seed varies key, tempo, chords and melody, and `music_shift` changes mood at the turn or payoff. Sound effects follow the prop's material and the action, footsteps follow the set, and each set has a quiet ambience. Counters, highlights, reveals, cutaways and montage cuts get their own effects.

## Rendering a film locally

```
CHROME_PATH=/path/to/chrome node runtime/render.mjs film.json --modules ../../drawn_by_code/node_modules --out film.mp4
```

Use `--stills 1,2.5 --out frames/` to render single frames.
