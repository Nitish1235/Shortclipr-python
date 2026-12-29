import asyncio
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.parallax_studio import CLIP_TYPE, ROOT, VOCAB, is_parallax, parse_options, prompts
from app.parallax_studio.compiler import align_words, compile_film
from app.parallax_studio.pipeline import plan_film
from app.parallax_studio.schema import apply_edit, find_word, validate_choreography, validate_concept, validate_parts, validate_story

OPTS = {"format": "auto", "look": "auto", "story": "auto", "captions": True, "sound": True}
CONCEPT = {"concepts": [
    {"title": "The Last Seed", "format": "story", "look": "storybook", "logline": "A girl saves the last seed.",
     "hook": "A seed glows in the dark.", "stakes": "the last seed, and the valley with it", "turn": "the last water is poured",
     "payoff": "A tree fills the sky.", "motif": "the seed"},
    {"title": "Other", "format": "story", "look": "noir", "logline": "x", "hook": "x", "payoff": "x", "motif": "x"}],
    "chosen": 0, "why": "clear"}


def story_raw():
    lines = [
        ("hook", "One tiny seed was all that remained.", "home", ["maya"], ["seed", "table"]),
        ("setup", "Maya picked it up and held it close.", "home", ["maya"], ["seed", "table"]),
        ("rising", "She ran outside into the grey field.", "field", ["maya", "bolt"], ["seed"]),
        ("turn", "Bolt the robot poured the last water.", "field", ["maya", "bolt"], ["seed", "can"]),
        ("payoff", "A giant tree burst into the sky.", "field", ["maya", "bolt"], ["tree"]),
        ("ending", "The seed is gone, and the valley is green.", "field", ["maya", "bolt"], ["tree", "seed"]),
    ]
    return {
        "title": "The Last Seed", "palette": {"primary": "#3d6fd8", "accent": "#f2a93b", "secondary": "#4fb39a"}, "music": "warm",
        "motif": {"prop": "seed", "meaning": "hope"},
        "cast": [
            {"id": "maya", "name": "Maya", "kind": "human", "age": "child", "build": "slim", "skin": "#c98d64", "hair": "#2a1c16",
             "hair_style": "braids", "outfit": "overalls", "shirt": "#e05a4a", "pants": "#3a5a8a", "accent": "#f2c14e",
             "accessory": "none", "face_shape": "round", "eyes": "round", "personality": "brave"},
            {"id": "bolt", "name": "Bolt", "kind": "robot", "shirt": "#8aa0b8", "accent": "#5ae0c0", "personality": "loyal"},
        ],
        "sets": [{"id": "home", "kind": "home", "time": "night", "weather": "clear", "tint": "#3d6fd8"},
                 {"id": "field", "kind": "meadow", "time": "dawn", "weather": "fireflies", "tint": "#4fb39a"}],
        "props": [{"id": "seed", "name": "Seed", "kind": "seed", "color": "#8a5a3a", "accent": "#f2c14e"},
                  {"id": "table", "name": "Table", "kind": "table", "color": "#a0703a", "accent": "#f2c14e"},
                  {"id": "can", "name": "Watering can", "kind": "custom", "size": "handheld", "color": "#5aa0e0", "accent": "#ffffff", "description": "a watering can"},
                  {"id": "tree", "name": "Tree", "kind": "tree", "color": "#4f9a55", "accent": "#f2c14e"}],
        "beats": [{"role": r, "narration": n, "set": s, "cast": c, "props": p, "speaker": None, "intent": "change"} for r, n, s, c, p in lines],
    }


def dialogue_raw():
    lines = [
        ("hook", "Maya, the last seed is fading.", "maya", "home", ["maya", "bolt"], ["seed", "table"]),
        ("setup", "I can water it, but the can is low.", "bolt", "home", ["maya", "bolt"], ["seed", "can"]),
        ("rising", "Then run, Bolt. The field is still wet.", "maya", "field", ["maya", "bolt"], ["seed"]),
        ("turn", "Maya, this is the last water.", "bolt", "field", ["maya", "bolt"], ["seed", "can"]),
        ("payoff", "Bolt, look. The seed became a tree.", "maya", "field", ["maya", "bolt"], ["tree"]),
        ("ending", "The seed is gone, Maya, and the valley is green.", "bolt", "field", ["maya", "bolt"], ["tree", "seed"]),
    ]
    raw = story_raw()
    raw["story_mode"] = "dialogue"
    raw["beats"] = [{"role": r, "narration": n, "set": s, "cast": c, "props": p, "speaker": sp, "intent": "change"}
                    for r, n, sp, s, c, p in lines]
    return raw


def choreo_raw():
    return {"beats": [
        {"blocking": [{"id": "maya", "mark": "left"}, {"id": "table", "mark": "right"}, {"id": "seed", "mark": "right", "on": "table"}],
         "shots": [{"size": "wide", "focus": "maya", "move": "push_in"}],
         "events": [{"at": "One", "actor": "seed", "do": "glow"}, {"at": "seed", "actor": "maya", "do": "feel", "value": "surprised"}]},
        {"shots": [{"size": "medium", "focus": "maya", "move": "drift"}],
         "events": [{"at": "picked", "actor": "maya", "do": "pick_up", "target": "seed"}, {"at": "close", "actor": "maya", "do": "feel", "value": "happy"}],
         "expect": [{"id": "seed", "state": "held_by:maya"}]},
        {"shots": [{"size": "full", "focus": "all", "move": "pan_right", "transition": "whip"}],
         "events": [{"at": "ran", "actor": "maya", "do": "run", "to": "center"}, {"at": "field", "actor": "bolt", "do": "pose", "value": "wave"}]},
        {"shots": [{"size": "medium", "focus": "bolt", "move": "orbit"}],
         "events": [{"at": "Bolt", "actor": "maya", "do": "put_down"}, {"at": "poured", "actor": "bolt", "do": "use", "target": "can"},
                    {"at": "water", "do": "effect", "value": "flow", "actor": "can", "target": "seed"}]},
        {"blocking": [{"id": "tree", "mark": "center", "depth": "back", "hidden": True}],
         "shots": [{"size": "wide", "focus": "tree", "move": "rise"}],
         "events": [{"at": "tree", "actor": "tree", "do": "appear"}, {"at": "burst", "do": "effect", "value": "burst", "target": "tree"},
                    {"at": "sky", "actor": "maya", "do": "pose", "value": "cheer"}]},
        {"shots": [{"size": "close", "focus": "maya", "move": "pull_out"}],
         "events": [{"at": "valley", "do": "effect", "value": "confetti", "target": "maya"}, {"at": "green", "do": "label", "value": "Hope", "target": "tree"}]},
    ]}


PARTS = {"parts": [{"name": "body", "shape": "rect", "x": 20, "y": 40, "w": 50, "h": 60, "color": "#5aa0e0"},
                   {"name": "spout", "shape": "line", "x": 70, "y": 70, "w": 25, "h": 1, "color": "#5aa0e0", "thickness": 8},
                   {"name": "handle", "shape": "ellipse", "x": 30, "y": 20, "w": 30, "h": 25, "color": "#3a70b0"}]}


def timestamps(story):
    out, t = [], 0.1
    for b in story["beats"]:
        for w in b["narration"].split():
            out.append({"word": w.strip(".,"), "start": t, "end": t + 0.3})
            t += 0.36
        t += 0.3
    return out


def built(aspect="9:16"):
    concept, _ = validate_concept(CONCEPT, OPTS)
    story, issues = validate_story(story_raw(), concept, 20)
    assert issues == []
    story["props"][2]["parts"], _ = validate_parts(PARTS, story["props"][2])
    choreo, issues = validate_choreography(choreo_raw(), story)
    assert issues == []
    return story, compile_film(story, choreo, timestamps(story), 20, aspect, 42, OPTS)


def test_options_and_detection():
    assert is_parallax({"clip_type": CLIP_TYPE})
    assert not is_parallax({"clip_type": "Story"})
    o = parse_options("Parallax Studio|format:explainer|look:noir|captions:off|sound:on")
    assert o == {"format": "explainer", "look": "noir", "story": "auto", "captions": False, "sound": True}
    assert parse_options("Parallax Studio|palette:neon_grid") == parse_options("Parallax Studio")
    assert parse_options("Parallax Studio|format:bogus")["format"] == "auto"
    assert parse_options("Parallax Studio|story:dialogue")["story"] == "dialogue"
    assert parse_options("Parallax Studio|story:mixed")["story"] == "auto"


def test_prompts_only_offer_engine_vocabulary():
    concept, _ = validate_concept(CONCEPT, OPTS)
    system, _ = prompts.director_prompt("brief", 20, "9:16", "English", concept)
    for k in VOCAB["sets"]:
        assert k in system
    story, _ = built()
    system, _ = prompts.choreographer_prompt(story, "9:16", [3.0] * 6)
    for group in ("actions", "poses", "prop_actions", "effects", "camera_moves"):
        for k in VOCAB[group]:
            assert k in system


def test_validation_reports_and_coerces():
    concept, _ = validate_concept(CONCEPT, OPTS)
    raw = story_raw()
    raw["sets"][0]["kind"] = "moonbase"
    raw["beats"][0]["cast"] = ["ghost"]
    story, issues = validate_story(raw, concept, 20)
    assert any("moonbase" in i for i in issues) and any("ghost" in i for i in issues)
    assert story["sets"][0]["kind"] == "studio"
    choreo, issues = validate_choreography({"beats": []}, story)
    assert len(choreo) == len(story["beats"]) and issues
    film = compile_film(story, choreo, [], 20, "9:16", 1, OPTS)
    assert film["shots"][-1]["end"] == 20


def test_word_anchor_and_alignment():
    assert find_word(["Maya", "picked", "it", "up."], "up") == 3
    assert find_word(["a", "b"], "zzz") is None
    beats = [{"narration": "Hello there world"}]
    words, tempo = align_words(beats, [{"word": "hello", "start": 0, "end": 0.5}, {"word": "world", "start": 1, "end": 1.5}], 10)
    assert words[0][1]["s"] == 0.5 and tempo == 1.0
    _, tempo = align_words(beats, [{"word": w, "start": i * 4, "end": i * 4 + 3} for i, w in enumerate("hello there world".split())], 10)
    assert tempo > 1.0


@pytest.mark.parametrize("aspect", ["9:16", "1:1", "16:9"])
def test_compiled_film(aspect):
    story, film = built(aspect)
    assert film["checks"]["issues"] == [], film["checks"]
    assert film["shots"][0]["start"] == 0 and film["shots"][-1]["end"] == 20
    for cap in film["captions"]:
        assert any(s["start"] - 0.01 <= cap["s"] and cap["e"] <= s["end"] + 0.01 for s in film["shots"])
    assert film["sound"]["cues"]
    held = [e for e in film["actors"]["maya"]["events"] if e["k"] == "hold"]
    assert held and held[0]["prop"] == "seed"
    json.dumps(film)


def test_a_long_film_advances_instead_of_holding_one_picture():
    concept, _ = validate_concept(CONCEPT, OPTS)
    raw = story_raw()
    for beat in raw["beats"]:
        beat["set"] = "home"
        beat["cast"] = ["maya"]
        beat["props"] = ["seed", "table"]
    story, _ = validate_story(raw, concept, 45)
    choreo, issues = validate_choreography({"beats": [
        {"shots": [{"size": "wide", "focus": "all", "move": "push_in"}],
         "events": [{"at": story["beats"][i]["narration"].split()[0], "actor": "maya", "do": "feel", "value": "happy"}]}
        for i in range(len(story["beats"]))
    ]}, story)
    assert any("visible change" in issue for issue in issues)
    film = compile_film(story, choreo, [], 45, "9:16", 3, OPTS)
    assert film["shots"][-1]["end"] == 45
    assert all(shot["end"] - shot["start"] <= 5 for shot in film["shots"])
    groups = [i for i, shot in enumerate(film["shots"]) if shot["focus"] == "all"]
    assert groups and groups[0] == 0 and len(groups) <= len(film["shots"]) // 3
    assert all(b - a > 3 for a, b in zip(groups, groups[1:]))
    moved = [event for track in list(film["actors"].values()) + list(film["objects"].values()) for event in track["events"]
             if event["k"] in ("hold", "move", "pose", "appear")]
    assert len(moved) >= len(story["beats"])
    pictures = {(tuple(shot["cast"]), tuple(shot["props"]), shot["focus"], shot["size"]) for shot in film["shots"]}
    assert len(pictures) > 1
    director, _ = prompts.director_prompt("brief", 45, "9:16", "English", concept)
    assert "next moment of the story" in director
    choreographer, _ = prompts.choreographer_prompt(story, "9:16", [4.0] * len(story["beats"]))
    assert "Camera motion does not advance the story" in choreographer


def test_faces_differ_per_video():
    story, film = built()
    choreo, _ = validate_choreography(choreo_raw(), story)
    other = compile_film(story, choreo, timestamps(story), 20, "9:16", 7, OPTS)
    assert film["cast"][0]["face"] != other["cast"][0]["face"]
    assert film["cast"][0]["dna"] != other["cast"][0]["dna"]


def test_editor_rejects_wrong_length():
    story, _ = built()
    same, issues = apply_edit(story, {"narration": ["x"]}, 20)
    assert same is story and issues


def test_pipeline_end_to_end():
    calls = []

    async def llm(stage, system, user, max_tokens):
        calls.append(stage)
        if stage == "concept":
            return CONCEPT
        if stage == "writer":
            lines = [b["narration"] for b in story_raw()["beats"]]
            return {"scenes": [{"place": "home", "text": " ".join(lines[:3]), "change": "x"},
                               {"place": "field", "text": " ".join(lines[3:]), "change": "y"}]}
        if stage == "critic":
            return {"scores": {"hook": 8, "clarity": 8, "pacing": 8, "causality": 8, "specificity": 8, "payoff": 8}, "problems": []}
        if stage == "director":
            assert "Story:" in user
            bad = story_raw()
            bad["music"] = "jazz"
            return bad
        if stage == "director.repair":
            return story_raw()
        if stage == "editor":
            return {"scores": {"hook": 8, "clarity": 8, "pacing": 8, "causality": 8, "specificity": 8, "payoff": 8, "accuracy": 8},
                    "narration": [b["narration"] for b in story_raw()["beats"]]}
        if stage.startswith("prop."):
            return PARTS
        if stage.startswith("choreographer"):
            return choreo_raw()
        raise AssertionError(stage)

    async def synth(text):
        return timestamps(story_raw())

    project = {"id": "p1", "brief": "A girl saves the last seed", "duration_seconds": 20, "aspect_ratio": "9:16",
               "language": "English", "clip_type": CLIP_TYPE, "visual_style": "Parallax Studio|format:auto"}
    doc, film = asyncio.run(plan_film(project, synth, llm=llm))
    assert "director.repair" in calls and doc["music"] == "warm"
    assert film["props"][2]["kind"] == "custom" and film["props"][2]["parts"]
    assert film["engine"] == "parallax-studio"


@pytest.mark.skipif(not shutil.which("node"), reason="node missing")
def test_runtime_covers_vocabulary():
    rt = ROOT / "runtime"
    js = "".join(f"require({json.dumps(str(rt / f))});" for f in ("core.js", "sets.js", "props.js", "rig.js", "characters.js", "film.js", "compose.js"))
    js += "const v=require(%s);const P=Parallax;" % json.dumps(str(ROOT / "vocabulary.json"))
    js += "const miss=Object.keys(v.props).filter(k=>k!=='custom'&&!P.props.kinds.includes(k));"
    js += "const poses=Object.keys(v.poses).filter(k=>k!=='idle'&&P.rig.poseOf(k)==='idle');"
    js += "const emo=v.emotions.filter(k=>k!=='neutral'&&(P.emotion(k)===P.emotion('neutral')||P.rig.exprOf(k)==='neutral'));"
    js += "console.log(JSON.stringify([miss,poses,emo]));"
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [[], [], []]


def test_job_adapter_and_render_validation(monkeypatch, tmp_path):
    from app.models.schemas import CreateProjectRequest
    from app.parallax_studio import jobs
    from app.parallax_studio.audio import render_soundtrack
    from app.parallax_studio.renderer import validate_film
    from app.services.credits import estimate_credits
    from app.services.drawn_by_code_renderer import NonRetryableRenderError

    req = CreateProjectRequest(brief="A girl saves the last seed", clip_type=CLIP_TYPE, visual_style="Parallax Studio|format:story")
    assert estimate_credits(req.clip_type, 30, req.visual_style) == 30
    story, film = built()

    async def fake_plan(project, synth, progress):
        stamps, _ = await synth("hello")
        assert stamps
        await progress(50)
        return {**story, "narration": "hello"}, film

    monkeypatch.setattr(jobs, "plan_film", fake_plan)
    saved, seen = {}, []

    async def synth(text):
        return "a.mp3", "t.json", json.dumps(timestamps(story)).encode()

    async def save(**kw):
        saved.update(kw)

    async def progress(p):
        seen.append(p)

    project = {"id": "p", "duration_seconds": 20, "clip_type": CLIP_TYPE}
    plan, program, scenes, a, t = asyncio.run(jobs.plan_job(project, {}, None, synth, save, progress, None))
    assert plan["scenes"] and scenes[0]["complexity"] == "medium" and (a, t) == ("a.mp3", "t.json")
    assert all(10 <= p < 48 for p in seen)
    validate_film(scenes[0]["film"], "9:16", 20)
    with pytest.raises(NonRetryableRenderError):
        validate_film(scenes[0]["film"], "16:9", 20)
    again = asyncio.run(jobs.plan_job(project, {**saved, "audio_object": "a.mp3", "timestamps_object": "t.json"}, None, None, None, None, None))
    assert again[1]["film"]["seed"] == film["seed"]
    assert render_soundtrack({**film, "duration": 2}, tmp_path / "s.wav").stat().st_size > 1000


def test_voice_casting():
    from app.parallax_studio.voices import cast_voices, catalog, narration_payload
    from app.services.voices import catalog_for_prompt, language_code

    story, _ = built()
    story["narrator_voice"] = "flux-jack-en"
    casting = cast_voices(story, "ai_auto", "English (US)", 1)
    assert casting["narrator"] == "flux-jack-en" and casting["mode"] == "single_narrator"
    assert casting["characters"] == {}
    payload = narration_payload(story, casting)
    segs = payload["dialogue_segments"]
    assert {s["speaker"] for s in segs} == {"narrator"} and len(segs) < len(story["beats"])
    assert [b["index"] for s in segs for b in s["beats"]] == list(range(len(story["beats"])))
    assert " ".join(s["text"] for s in segs) == payload["narration"]
    before_turn = next(s for s in segs if s["beats"][-1]["index"] == 2)
    assert before_turn["pause_after_ms"] >= 280

    concept, _ = validate_concept(CONCEPT, {**OPTS, "story": "dialogue"})
    spoken_story, issues = validate_story(dialogue_raw(), concept, 20)
    assert issues == []
    spoken_story["cast"][0]["voice"] = "flux-hannah-en"
    spoken_story["cast"][1]["voice"] = "flux-jack-en"
    dialogue = cast_voices(spoken_story, "ai_auto", "English (US)", 1)
    assert dialogue["mode"] == "multi_voice"
    assert dialogue["characters"]["maya"] != dialogue["characters"]["bolt"]
    spoken = narration_payload(spoken_story, dialogue)
    assert [s["speaker"] for s in spoken["dialogue_segments"]] == ["maya", "bolt", "maya", "bolt", "maya", "bolt"]
    assert "narrator" not in {s["speaker"] for s in spoken["dialogue_segments"]}
    assert len({s["voice_id"] for s in spoken["dialogue_segments"]}) == 2

    fixed = cast_voices(spoken_story, "flux-kit-en", "English (US)", 1)
    one = narration_payload(spoken_story, fixed)
    assert one["voice_id"] == "flux-kit-en"
    assert len(one["dialogue_segments"]) == len(spoken_story["beats"])
    assert one["dialogue_segments"][2]["pause_after_ms"] >= 280
    assert one["dialogue_segments"][-1]["pause_after_ms"] == 0
    assert one["dialogue_segments"][3]["speed"] < 1
    assert {v["id"] for v in catalog("Spanish")} == {"aura-2-celeste-es", "aura-2-diana-es", "aura-2-javier-es"}
    assert language_code("German") == "de" and language_code("Dutch") == "nl"
    assert any(v["id"].endswith("-es") for v in catalog_for_prompt("Spanish"))


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg missing")
def test_mp3_join_without_ffmpeg(tmp_path):
    from app.services.voices import join_mp3, mp3_frames

    clip = tmp_path / "c.mp3"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=1",
                    "-ar", "24000", "-ac", "1", "-b:a", "48k", str(clip)], check=True)
    data = clip.read_bytes()
    one = sum(d for _, d in mp3_frames(data))
    joined, starts = join_mp3([(data, 140), (data, 0)])
    assert starts[0] == 0 and abs(starts[1] - (one + 0.14)) < 0.03
    assert abs(sum(d for _, d in mp3_frames(joined)) - (starts[1] + one)) < 1e-6


def test_visual_rules():
    from app.parallax_studio.rules import RuleBook, separate_colors, stagger
    book = RuleBook()
    a = {"move": "snap_zoom", "size": "close", "angle": "dutch"}
    book.camera(a, "turn", False, None, False)
    b = {"move": "snap_zoom", "size": "close", "angle": "dutch"}
    book.camera(b, "turn", False, None, False)
    assert a["move"] == "snap_zoom" and a["angle"] == "dutch"
    assert b["move"] != "snap_zoom" and b["angle"] == "eye"
    c = {"move": "drift", "size": "full", "angle": None}
    book.camera(c, "rising", True, "sad", False)
    assert c["move"] == "follow" and c["angle"] == "high"
    evs = stagger([(1.0, {"actor": "a", "do": "pose"}), (1.0, {"actor": "b", "do": "pose"})], 4.0)
    assert evs[1][0] > evs[0][0]
    cast = [{"shirt": "#e05a4a"}, {"shirt": "#e05a4a"}]
    separate_colors(cast)
    assert cast[0]["shirt"] != cast[1]["shirt"]

    story, film = built()
    assert any(e["k"] == "emotion" and e["emotion"] == "surprised" for e in film["actors"]["bolt"]["events"])
    story["look"] = "stickman"
    choreo, _ = validate_choreography(choreo_raw(), story)
    stick = compile_film(story, choreo, timestamps(story), 20, "9:16", 42, OPTS)
    assert stick["shots"][1]["transition"] == "glide"
    assert all(len(c["words"]) <= 2 for c in stick["captions"])
    assert "WHEN TO USE WHAT" in prompts.choreographer_prompt(story, "9:16", [3.0] * 6)[0]


def test_stickman_and_music_vary_per_film(tmp_path):
    import random
    from app.parallax_studio import audio
    from app.parallax_studio.compiler import SFX, build_cast, build_sticks
    story, film = built()
    a, b = build_cast(story, random.Random(1)), build_cast(story, random.Random(2))
    build_sticks(story, a, random.Random(1))
    build_sticks(story, b, random.Random(2))
    assert a[0]["stick"] != b[0]["stick"]
    assert a[0]["stick"]["style"] == a[1]["stick"]["style"]
    assert set(audio.MOODS) == set(VOCAB["music_moods"]) - {"none"}
    bank = audio.sfx_bank(1)
    assert set(SFX.values()) | set(audio.MATERIAL.values()) <= set(bank)
    short = {**film, "duration": 3.0, "shots": [{**film["shots"][0], "end": 3.0}]}
    one = audio.render_soundtrack(short, tmp_path / "a.wav").read_bytes()
    two = audio.render_soundtrack({**short, "seed": 99}, tmp_path / "b.wav").read_bytes()
    assert one != two


def test_storytelling_checks():
    from app.parallax_studio.schema import clean_narration

    assert clean_narration("Maya: Run now", ("maya",)) == "Run now."
    assert clean_narration("Remember: seeds need water") == "Remember, seeds need water."
    concept, _ = validate_concept({**CONCEPT, "concepts": [{**CONCEPT["concepts"][0], "stakes": "the valley", "turn": "water"}, CONCEPT["concepts"][1]]}, OPTS)
    raw = story_raw()
    raw["cast"][0]["name"] = "Maya Lee"
    raw["beats"][0]["narration"] = "Welcome to the story of a seed."
    raw["beats"][-1]["role"] = "payoff"
    story, issues = validate_story(raw, concept, 20)
    assert all(beat["speaker"] is None for beat in story["beats"])
    assert story["story_mode"] == "narrative"
    assert story["beats"][-1]["role"] == "ending"
    assert any("generic introduction" in i for i in issues)
    _, user = prompts.editor_prompt("brief", 20, "English", story)
    assert "the valley" in user and "brave" in user
    director, _ = prompts.director_prompt("brief", 45, "9:16", "English", concept)
    assert "Do not answer the hook until the payoff" in director
    assert "more escalation" in director

    weak = story_raw()
    weak["beats"][1]["narration"] = "Maya picked it up and then held it close."
    weak["beats"][2]["narration"] = "She ran outside into the grey field and then stopped."
    weak["beats"][3]["role"] = "rising"
    weak["beats"][4]["role"] = "rising"
    weak["beats"][-1]["narration"] = "Everything felt calm and quiet at last."
    _, weak_issues = validate_story(weak, concept, 20)
    assert any("and then" in i for i in weak_issues)
    assert any("no turn" in i for i in weak_issues)
    assert any("no payoff" in i for i in weak_issues)
    assert any("motif" in i for i in weak_issues)

    story, _ = built()
    same, low = apply_edit(story, {"scores": {"hook": 4, "payoff": 8}, "narration": [b["narration"] for b in story["beats"]]}, 20)
    assert any("hook is still weak" in i for i in low)
    assert same["beats"][0]["narration"] == story["beats"][0]["narration"]

    only_ending = story_raw()
    only_ending["beats"][3]["role"] = "rising"
    only_ending["beats"][-1]["role"] = "turn"
    stored, ending_issues = validate_story(only_ending, concept, 20)
    assert stored["beats"][-1]["role"] == "ending"
    assert any("no turn" in i for i in ending_issues)

    explainer = {**concept, "format": "explainer"}
    explained = story_raw()
    explained["beats"][2]["role"] = "mechanism"
    explained["beats"][3]["role"] = "mechanism"
    _, explainer_issues = validate_story(explained, explainer, 20)
    assert not any("no turn" in i for i in explainer_issues)
    assert not any("no payoff" in i for i in explainer_issues)
    director, _ = prompts.director_prompt("brief", 30, "9:16", "English", explainer)
    assert "Keep one payoff." in director and "Keep one turn." not in director

    roleless = {**story, "beats": [{**beat, "role": "rising"} for beat in story["beats"]]}
    _, edit_issues = apply_edit(roleless, {"narration": [beat["narration"] for beat in roleless["beats"]]}, 20)
    assert not any("no turn" in i or "no payoff" in i for i in edit_issues)


def test_option_previews_cover_every_format_and_look():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.routers import catalog

    app = FastAPI()
    app.include_router(catalog.router)
    body = TestClient(app).get("/v1/catalog/parallax-previews").json()
    assert list(body["formats"]) == list(VOCAB["formats"])
    assert list(body["looks"]) == list(VOCAB["looks"])
    assert len({f["sets"][0]["kind"] for f in body["formats"].values()}) == len(VOCAB["formats"])
    for look, film in body["looks"].items():
        assert film["look"] == look
    for film in [*body["formats"].values(), *body["looks"].values()]:
        assert film["shots"][0]["start"] <= body["at"] < film["shots"][-1]["end"]
        assert film["captions"] == [] and all("stick" in c for c in film["cast"])


def test_showcase_scenes_build_and_are_published():
    from pathlib import Path
    from app.parallax_studio import showcase

    media = Path(__file__).resolve().parents[2] / "public" / "parallax-showcase"
    for fmt, scene in showcase.FORMATS.items():
        assert showcase.build(fmt, fmt, scene)["shots"]
        assert (media / f"format-{fmt}.jpg").is_file()
    assert set(showcase.LOOK_SCENES) == set(showcase.LOOK_PALETTES)
    for look, scene in showcase.LOOK_SCENES.items():
        film = showcase.build(look, "story", {**scene, "look": look, "palette": showcase.LOOK_PALETTES[look]})
        assert (film["width"], film["height"]) == (960, 540)
        assert (media / f"look-{look.replace('_', '-')}.jpg").is_file()
    assert (media / "hero.mp4").is_file() and (media / "hero.jpg").is_file()


def test_named_scene_can_run_without_characters():
    concept, _ = validate_concept(CONCEPT, OPTS)
    system, _ = prompts.concept_prompt("A paper boat carries a letter across a stormy sea", 45, "9:16", "English", OPTS)
    assert "If the brief already names a scene" in system
    assert "thin, vague, or badly worded" in system
    director, _ = prompts.director_prompt("A paper boat carries a letter across a stormy sea", 45, "9:16", "English", concept)
    assert "Cast: 0 to 4 characters" in director
    assert "Open water is \"sea\"" in director
    assert "at least one spoken line" not in director
    raw = {
        "title": "The Letter", "palette": {"primary": "#1d6f96", "accent": "#f2c14e", "secondary": "#d7f3ff"}, "music": "warm",
        "motif": {"prop": "boat", "meaning": "the crossing"},
        "cast": [],
        "sets": [{"id": "sea", "kind": "sea", "time": "night", "weather": "rain", "tint": "#1d6f96"}],
        "props": [
            {"id": "boat", "name": "Paper boat", "kind": "boat", "color": "#f4f0e4", "accent": "#d8c8a0"},
            {"id": "letter", "name": "Letter", "kind": "letter", "color": "#fff8ea", "accent": "#c45a4a"},
        ],
        "beats": [
            {"role": "hook", "narration": "The paper boat drops into the stormy sea.", "set": "sea", "cast": [], "props": ["boat", "letter"], "speaker": None, "intent": "the boat hits the water"},
            {"role": "rising", "narration": "A wave lifts the boat, but the letter stays dry.", "set": "sea", "cast": [], "props": ["boat", "letter"], "speaker": None, "intent": "the wave lifts the boat"},
            {"role": "ending", "narration": "The boat carries the letter across the sea.", "set": "sea", "cast": [], "props": ["boat", "letter"], "speaker": None, "intent": "the boat crosses with the letter"},
        ],
    }
    story, issues = validate_story(raw, concept, 12)
    assert story["cast"] == []
    assert not any("character is required" in i for i in issues)
    assert story["sets"][0]["kind"] == "sea"
    choreo, _ = validate_choreography({"beats": [
        {"shots": [{"size": "wide", "focus": "boat", "move": "push_in"}], "events": [{"at": "boat", "actor": "boat", "do": "pulse"}]},
        {"shots": [{"size": "medium", "focus": "boat", "move": "drift"}], "events": [{"at": "wave", "actor": "boat", "do": "pulse"}]},
        {"shots": [{"size": "full", "focus": "letter", "move": "pull_out"}], "events": [{"at": "letter", "actor": "letter", "do": "pulse"}]},
    ]}, story)
    film = compile_film(story, choreo, [], 12, "9:16", 7, OPTS)
    assert film["cast"] == []
    assert film["shots"][-1]["end"] == 12


def test_narrative_and_dialogue_stay_separate():
    concept, issues = validate_concept(CONCEPT, OPTS)
    assert concept["story_mode"] == "narrative"
    auto, _ = prompts.concept_prompt("brief", 20, "9:16", "English", OPTS)
    assert "unless the plot needs characters to speak to each other" in auto
    assert "do not mix a narrator with character lines" in auto

    story, issues = validate_story(story_raw(), concept, 20)
    assert issues == []
    assert story["story_mode"] == "narrative"
    assert all(beat["speaker"] is None for beat in story["beats"])
    director, _ = prompts.director_prompt("brief", 20, "9:16", "English", concept)
    editor, user = prompts.editor_prompt("brief", 20, "English", story)
    assert "STORYTELLING MODE: narrative" in director and "Do not mix narration and dialogue." in director
    assert "Set every \"speaker\" to null" in director
    assert "STORYTELLING MODE: narrative" in editor
    assert "story_mode" in user

    chosen, _ = validate_concept({**CONCEPT, "concepts": [{**CONCEPT["concepts"][0], "story_mode": "dialogue"}, CONCEPT["concepts"][1]]}, OPTS)
    assert chosen["story_mode"] == "dialogue"
    locked, _ = validate_concept(CONCEPT, {**OPTS, "story": "dialogue"})
    assert locked["story_mode"] == "dialogue"
    told, told_issues = validate_story(dialogue_raw(), locked, 20)
    assert told_issues == []
    assert told["story_mode"] == "dialogue"
    assert {beat["speaker"] for beat in told["beats"]} == {"maya", "bolt"}
    director, _ = prompts.director_prompt("Maya and Bolt argue over the last seed", 20, "9:16", "English", locked)
    editor, _ = prompts.editor_prompt("brief", 20, "English", told)
    assert "STORYTELLING MODE: dialogue" in director
    assert "There is no narrator" in director
    assert "at least two characters" in director
    assert "STORYTELLING MODE: dialogue" in editor
    assert "Do not mix the two" in editor

    mixed = story_raw()
    mixed["beats"][1]["speaker"] = "Maya Lee"
    mixed["beats"][2]["speaker"] = "narrator"
    mixed["cast"][0]["name"] = "Maya Lee"
    cleaned, mixed_issues = validate_story(mixed, concept, 20)
    assert any("mix narrator lines and character dialogue" in i for i in mixed_issues)
    assert any("narrative film" in i for i in mixed_issues)
    assert all(beat["speaker"] is None for beat in cleaned["beats"])

    voiced = dialogue_raw()
    voiced["beats"][2]["speaker"] = None
    spoken, voice_issues = validate_story(voiced, locked, 20)
    assert any("mix narrator lines and character dialogue" in i for i in voice_issues)
    assert any("dialogue film has no narrator" in i for i in voice_issues)
    assert all(beat["speaker"] for beat in spoken["beats"])

    switched = dialogue_raw()
    _, switch_issues = validate_story(switched, concept, 20)
    assert any("narrative film" in i for i in switch_issues)

    named = dialogue_raw()
    named["cast"][0]["name"] = "Maya Lee"
    named["beats"][0]["speaker"] = "Maya Lee"
    resolved, named_issues = validate_story(named, locked, 20)
    assert named_issues == []
    assert resolved["beats"][0]["speaker"] == "maya"


def _one_speaker_raw():
    raw = dialogue_raw()
    raw["cast"] = [raw["cast"][0]]
    for beat in raw["beats"]:
        beat["cast"] = ["maya"]
        beat["speaker"] = "maya"
    return raw


def test_auto_accepts_dialogue_aliases_and_locked_dialogue_stays_dialogue():
    from app.parallax_studio.pipeline import ParallaxPlanError, plan_film

    for alias in ("characters", "talking", "character dialogue", "character_dialogue"):
        chosen, issues = validate_concept({**CONCEPT, "concepts": [{**CONCEPT["concepts"][0], "story_mode": alias}, CONCEPT["concepts"][1]]}, OPTS)
        assert chosen["story_mode"] == "dialogue"
        assert not any("story_mode" in issue for issue in issues)

    locked, _ = validate_concept(CONCEPT, {**OPTS, "story": "dialogue"})
    director, _ = prompts.director_prompt("Maya and Bolt argue over the last seed", 20, "9:16", "English", locked)
    assert "Cast: 2 to 4 characters" in director
    assert "Use no characters" not in director
    assert "A beat may have no characters" not in director
    assert "Every beat has the speaking characters on screen" in director
    narrative, _ = prompts.director_prompt("A paper boat carries a letter", 20, "9:16", "English", validate_concept(CONCEPT, OPTS)[0])
    assert "Use no characters" in narrative
    assert "A beat may have no characters" in narrative

    kept, kept_issues = validate_story(_one_speaker_raw(), locked, 20)
    assert kept["story_mode"] == "dialogue"
    assert all(beat["speaker"] == "maya" for beat in kept["beats"])
    assert any("at least two characters" in issue for issue in kept_issues)

    auto, _ = validate_concept({**CONCEPT, "concepts": [{**CONCEPT["concepts"][0], "story_mode": "dialogue"}, CONCEPT["concepts"][1]]}, OPTS)
    fallen, fallen_issues = validate_story(_one_speaker_raw(), auto, 20)
    assert auto["story"] == "auto"
    assert fallen["story_mode"] == "narrative"
    assert all(beat["speaker"] is None for beat in fallen["beats"])
    assert any("at least two characters" in issue for issue in fallen_issues)

    async def llm(stage, system, user, max_tokens):
        if stage == "concept":
            return CONCEPT
        if stage.startswith("writer"):
            return {"scenes": []}
        if stage in ("director", "director.repair"):
            return _one_speaker_raw()
        raise AssertionError(stage)

    async def synth(payload):
        return []

    project = {"id": "locked", "brief": "Maya and Bolt argue over the last seed", "duration_seconds": 20, "aspect_ratio": "9:16",
               "language": "English", "clip_type": CLIP_TYPE, "visual_style": "Parallax Studio|story:dialogue"}
    try:
        asyncio.run(plan_film(project, synth, llm=llm))
        raise AssertionError("locked dialogue should fail instead of becoming narration")
    except ParallaxPlanError as err:
        assert "Locked dialogue" in str(err)


def test_dialogue_rejects_narrative_tags():
    locked, _ = validate_concept(CONCEPT, {**OPTS, "story": "dialogue"})
    clean, clean_issues = validate_story(dialogue_raw(), locked, 20)
    assert clean_issues == []
    assert clean["story_mode"] == "dialogue"
    spoken = dialogue_raw()
    spoken["beats"][1]["narration"] = "You said the can is low."
    kept, kept_issues = validate_story(spoken, locked, 20)
    assert kept_issues == []
    assert kept["beats"][1]["narration"] == "You said the can is low."

    bad_lines = [
        "He is talking to Bolt about the seed.",
        "She is talking, and the can is low.",
        "They are talking, and the can is low.",
        "He's talking to Bolt about the seed.",
        "They're talking, and the can is low.",
        "Maya is talking to Bolt about the seed.",
        "He said that the field is still wet.",
        "She said the last water is gone.",
        "Maya said the seed became a tree.",
        "Bolt, he says the valley is green.",
        "She replies that the seed is gone.",
        "Maya walks to the table and picks up the seed.",
        "Maya: walks to the table.",
        "(whispering) The can is almost empty.",
        "Meanwhile the narrator watches the seed fade.",
    ]
    for line in bad_lines:
        raw = dialogue_raw()
        raw["beats"][1]["narration"] = line
        _, issues = validate_story(raw, locked, 20)
        assert any("dialogue cannot" in issue for issue in issues), (line, issues)

    edited, edit_issues = apply_edit(clean, {"narration": [
        beat["narration"] if i else "He said that the seed is fading."
        for i, beat in enumerate(clean["beats"])
    ]}, 20)
    assert any("dialogue cannot report what someone said" in issue for issue in edit_issues)
    assert edited["story_mode"] == "dialogue"

    narrative, _ = validate_concept(CONCEPT, OPTS)
    told = story_raw()
    told["beats"][1]["narration"] = "Maya said the last seed was fading."
    story, issues = validate_story(told, narrative, 20)
    assert story["story_mode"] == "narrative"
    assert not any("dialogue cannot" in issue for issue in issues)

    director, _ = prompts.director_prompt("Maya and Bolt argue over the last seed", 20, "9:16", "English", locked)
    editor, _ = prompts.editor_prompt("brief", 20, "English", clean)
    assert "he is talking" in director and "she said" in director
    assert "he is talking" in editor


def test_dialogue_keeps_ordinary_spoken_lines():
    locked, _ = validate_concept(CONCEPT, {**OPTS, "story": "dialogue"})
    spoken_lines = [
        "The seed is fading, and nothing is left.",
        "Maya look at the wet field.",
        "Maya and Bolt, the can is low.",
        "Did she say the can is low?",
        "Did Maya say the can is low?",
        "Can we see the river from here?",
        "Hold the camera, Bolt, and wait.",
        "Bolt: I can water it, but the can is low.",
    ]
    for line in spoken_lines:
        raw = dialogue_raw()
        raw["beats"][1]["narration"] = line
        story, issues = validate_story(raw, locked, 20)
        assert issues == [], (line, issues)
        assert story["story_mode"] == "dialogue"

    named = dialogue_raw()
    named["cast"][0]["name"] = "Will"
    named["cast"][1]["name"] = "May"
    for line in ("I will say the truth to May.", "You may say no to Will now."):
        raw = {**named, "cast": [dict(named["cast"][0]), dict(named["cast"][1])], "beats": [dict(b) for b in named["beats"]]}
        raw["beats"][1]["narration"] = line
        _, issues = validate_story(raw, locked, 20)
        assert issues == [], (line, issues)
    reported = {**named, "cast": [dict(named["cast"][0]), dict(named["cast"][1])], "beats": [dict(b) for b in named["beats"]]}
    reported["beats"][1]["narration"] = "Will said the last seed is gone."
    _, report_issues = validate_story(reported, locked, 20)
    assert any("dialogue cannot report what someone said" in issue for issue in report_issues)

    auto, _ = validate_concept({**CONCEPT, "concepts": [{**CONCEPT["concepts"][0], "story_mode": "dialogue"}, CONCEPT["concepts"][1]]}, OPTS)
    solo = _one_speaker_raw()
    solo["beats"][1]["narration"] = "Maya said the last seed was fading."
    fallen, fallen_issues = validate_story(solo, auto, 20)
    assert fallen["story_mode"] == "narrative"
    assert not any("dialogue cannot" in issue for issue in fallen_issues)


COMPOSED = ("transformation", "what_if", "comparison", "how_it_works", "parallel")


def composed_raw(fmt, montage=False):
    raw = story_raw()
    structure = VOCAB["formats"][fmt]["structure"]
    roles = ["hook", "setup" if "setup" in structure else "rising", "mechanism" if "mechanism" in structure else "rising",
             "turn" if "turn" in structure else "mechanism", "payoff", "ending"]
    short = ["One seed left", "Maya holds on", "Into the field", "The last water", "A tree rises", "The valley breathes"]
    for i, beat in enumerate(raw["beats"]):
        beat["role"] = roles[i]
        beat["set"] = "field"
        if montage:
            beat["narration"] = short[i]
    return raw


def composed(fmt, story_mode="narrative", comp=None, stages=None, aspect="9:16", extra=None):
    opts = {**OPTS, "format": fmt, "story": story_mode, **(extra or {})}
    concept, _ = validate_concept(CONCEPT, opts)
    raw = composed_raw(fmt, story_mode == "montage")
    if comp is not None:
        raw["composition"] = comp
    for i, stage in (stages or {}).items():
        raw["beats"][i]["stage"] = stage
    story, issues = validate_story(raw, concept, 18)
    choreo, _ = validate_choreography({"beats": []}, story)
    stamps = [] if story_mode == "montage" else timestamps(story)
    film = compile_film(story, choreo, stamps, 18, aspect, 5, opts)
    return story, issues, film


def test_model_colors_drive_compose_palette():
    from app.parallax_studio import palette
    model = {"base": "#1f2a4d", "light": "#ffb347", "hero": "#38a3ff", "focus": "#ff6b4a", "secondary": "#2ec4b6"}
    built = palette.from_colors(model)
    assert built["focus"] == "#ff6b4a"
    assert built["hero"] == "#38a3ff"
    story, _, film = composed(
        "transformation",
        comp={"colors": model, "layout": "single", "hero": "maya"},
    )
    assert story["composition"]["palette"]["focus"] == "#ff6b4a"
    assert film["compose"]["palette"]["hero"] == "#38a3ff"
    derived = palette.from_colors({"hero": "#336699", "focus": "#ffaa00"}, {"primary": "#112233", "accent": "#445566", "secondary": "#778899"})
    assert derived["hero"] == "#336699"
    assert derived["focus"] == "#ffaa00"
    _, bad_issues, _ = composed("transformation", comp={"colors": {"hero": "blue", "base": "#1f2a4d"}, "layout": "single", "hero": "maya"})
    assert any("composition.colors" in i and "hero" in i for i in bad_issues)
    from app.parallax_studio import previews
    for fmt, preset_name in (("transformation", "dusk_ember"), ("what_if", "earth_cobalt"),
                             ("comparison", "citrus_ink"), ("how_it_works", "neon_grid"), ("parallel", "midnight_gold")):
        got = previews.build_preview(fmt, fmt, previews.COMPOSED_FORMATS[fmt])["compose"]["palette"]
        want = palette.system(preset_name)
        assert {k: got[k] for k in palette.KEYS} == {k: want[k] for k in palette.KEYS}, fmt


def test_classic_films_stay_uncomposed():
    story, film = built()
    assert "composition" not in story and "compose" not in film
    assert all("_raw" not in b and "stage" not in b for b in story["beats"])
    concept, _ = validate_concept(CONCEPT, OPTS)
    raw = story_raw()
    raw["composition"] = {"layout": "single", "captions": "standard"}
    bare, _ = validate_story(raw, concept, 20)
    assert "composition" not in bare


@pytest.mark.parametrize("fmt", COMPOSED)
@pytest.mark.parametrize("aspect", ["9:16", "16:9"])
def test_composed_formats_compile(fmt, aspect):
    story, issues, film = composed(fmt, aspect=aspect)
    assert not [i for i in issues if "beats[" in i and "role" in i], issues
    comp = film["compose"]
    pref = VOCAB["formats"][fmt]["composition"]
    assert comp["layout"] == pref.get("layout", "single")
    assert comp["captions"] == pref.get("captions", "standard")
    assert film["shots"][-1]["end"] == 18
    assert all(c["words"] and any(w["k"] for w in c["words"]) for c in film["captions"])
    json.dumps(film)


def test_composition_blocks_validate_and_compile():
    comp = {"layout": "single", "progression": {"target": "maya", "kind": "grow"},
            "tracker": {"label": "Day", "start": 1, "max": 30, "secondary": {"label": "Seeds", "start": 0, "max": 10}},
            "tags": [{"id": "maya", "text": "Keeper"}, {"id": "ghost"}], "signs": [{"text": "Plan", "set": "field", "style": "grid"}]}
    stages = {0: {"cutaway": {"target": "seed", "kind": "cells"}},
              1: {"focus": {"target": "maya", "region": "knee", "style": "xray"}, "count": 5, "progress": 0.2},
              2: {"cutaway": {"target": "seed", "kind": "cells", "parts": ["Core"], "inset": "maya"}},
              3: {"focus": {"target": "tree", "style": "glow"}, "conditions": {"time": "night", "weather": "rain"}}}
    story, issues, film = composed("story", comp=comp, stages=stages)
    c = story["composition"]
    assert [t["id"] for t in c["tags"]] == ["maya"] and any("ghost" in i for i in issues)
    assert "cutaway" not in story["beats"][0]["stage"]
    assert "focus" not in story["beats"][3]["stage"] and any("tree" in i for i in issues)
    out = film["compose"]
    assert out["progression"]["keys"][1]["v"] == 0.2 and out["progression"]["keys"][-1]["v"] == 1.0
    assert out["tracker"]["keys"][1]["v"] == 5 and out["tracker"]["keys"][-1]["v2"] == 10
    assert out["focus"][0]["region"] == "knee" and out["cutaways"][0]["inset"] == "maya"
    assert out["signs"][0]["style"] == "grid"
    night = [s for s in film["shots"] if s["beat"] == 3]
    assert all(s.get("look_set") == "field__night_rain" for s in night)
    sounds = {cue["sfx"] for cue in film["sound"]["cues"]}
    assert {"tick", "shimmer"} <= sounds


def test_split_section_and_lanes():
    _, _, film = composed("comparison", comp={"panes": [{"tag": "Hot", "color": "#ff4a3a", "members": ["maya"]},
                                                        {"tag": "Cold", "color": "#3a8bff", "members": ["bolt"]}]},
                          stages={1: {"panes": [{"caption": "Dries", "state": "weak"}, {"caption": "Keeps", "state": "strong"}]}})
    out = film["compose"]
    assert out["split"] == "rows" and "bolt" not in out["panes"][0]["members"] and "seed" in out["panes"][1]["members"]
    assert next(s for s in film["shots"] if s["beat"] == 1)["panes"][1]["caption"] == "Keeps"
    assert out["cutaways"]
    _, _, wide = composed("comparison", aspect="16:9")
    assert wide["compose"]["split"] == "cols"

    story, issues, film = composed("what_if", comp={"world": {"kind": "section", "chambers": [{"id": "den", "label": "Den"}]}},
                                   stages={0: {"place": "surface"}, 2: {"place": "den"}, 3: {"place": "attic"}})
    assert any("attic" in i for i in issues)
    den = film["compose"]["chambers"][0]
    assert den["id"] == "den" and den["floor"] > 0
    assert any(e.get("y") == den["floor"] for e in film["actors"]["maya"]["events"])
    assert all(s["camera"].get("continuous") for s in film["shots"])

    story, _, film = composed("parallel")
    out = film["compose"]
    assert out["lanes"] == {"maya": "top", "bolt": "bottom", **{p["id"]: out["lanes"][p["id"]] for p in story["props"]}}
    assert out["bridges"] and len(out["tags"]) == 2
    cams = [s["camera"] for s in film["shots"]]
    assert all(a["to"] == b["from"] for a, b in zip(cams, cams[1:]))
    assert cams[-1]["to"]["x"] > cams[0]["from"]["x"]


def test_turn_and_payoff_follow_the_structure():
    bare = {**CONCEPT["concepts"][0], "turn": ""}
    _, issues = validate_concept({"concepts": [bare, CONCEPT["concepts"][1]]}, {**OPTS, "format": "comparison"})
    assert "concept.turn: missing" not in issues
    _, issues = validate_concept({"concepts": [bare, CONCEPT["concepts"][1]]}, {**OPTS, "format": "transformation"})
    assert "concept.turn: missing" in issues


def test_montage_mode_is_separate():
    story, issues, film = composed("transformation", "montage", extra={"captions": False})
    assert story["story_mode"] == "montage" and not [i for i in issues if i.startswith("narration")], issues
    assert all(b["speaker"] is None for b in story["beats"]) and not story["narrator_voice"]
    assert film["sound"]["montage"] and len(film["captions"]) == len(story["beats"])
    assert all(s["speaker"] is None for s in film["shots"])
    starts = [s["start"] for i, s in enumerate(film["shots"]) if i == 0 or s["beat"] != film["shots"][i - 1]["beat"]]
    assert len(starts) == len(story["beats"]) and starts == sorted(starts)

    opts = {**OPTS, "format": "transformation", "story": "montage"}
    concept, _ = validate_concept(CONCEPT, opts)
    raw = composed_raw("transformation", True)
    raw["beats"][1]["speaker"] = "maya"
    raw["beats"][2]["narration"] = "This caption goes on for far too many words to read in time."
    mixed, issues = validate_story(raw, concept, 18)
    assert any("montage" in i for i in issues) and any("at most" in i for i in issues)
    assert all(b["speaker"] is None for b in mixed["beats"])

    # Auto only drops the voice for formats built for it.
    ask = {**CONCEPT, "concepts": [{**CONCEPT["concepts"][0], "story_mode": "montage"}, CONCEPT["concepts"][1]]}
    assert validate_concept(ask, OPTS)[0]["story_mode"] == "narrative"
    assert validate_concept(ask, {**OPTS, "format": "comparison"})[0]["story_mode"] == "montage"
    assert validate_concept(ask, {**OPTS, "format": "comparison", "story": "dialogue"})[0]["story_mode"] == "dialogue"

    narrated, _, _ = composed("transformation")
    assert narrated["story_mode"] == "narrative"


def test_montage_pipeline_needs_no_voice(monkeypatch, tmp_path):
    from app.parallax_studio import jobs
    from app.parallax_studio.audio import render_soundtrack
    raw = composed_raw("transformation", True)
    raw["props"] = [p for p in raw["props"] if p["kind"] != "custom"]
    for b in raw["beats"]:
        b["props"] = [p for p in b["props"] if p != "can"]

    async def llm(stage, system, user, max_tokens):
        if stage == "concept":
            return CONCEPT
        if stage.startswith("director"):
            return raw
        if stage.startswith(("editor", "critic")):
            return {"scores": {"hook": 8, "clarity": 8, "pacing": 8, "causality": 8, "specificity": 8, "payoff": 8, "accuracy": 8},
                    "narration": [b["narration"] for b in raw["beats"]]}
        if stage.startswith("choreographer"):
            return {"beats": [{"shots": [{"size": "medium", "focus": b["cast"][0], "move": "push_in"}],
                               "events": [{"at": b["narration"].split()[0], "actor": b["cast"][0], "do": "pose", "value": "wave"}]} for b in raw["beats"]]}
        raise AssertionError(stage)

    async def synth(text):
        raise AssertionError("montage must not synthesize speech")

    project = {"id": "m1", "user_id": "u", "brief": "30 day challenge", "duration_seconds": 18, "aspect_ratio": "9:16",
               "language": "English", "clip_type": CLIP_TYPE, "visual_style": "Parallax Studio|format:transformation|story:montage"}
    doc, film = asyncio.run(plan_film(project, synth, llm=llm))
    assert doc["story_mode"] == "montage" and film["sound"]["montage"]
    assert render_soundtrack(film, tmp_path / "m.wav").stat().st_size > 1000

    async def fake_plan(project, synth, progress):
        return doc, film

    class Storage:
        def __init__(self):
            self.objects = {}

        async def upload_bytes_private(self, data, kind, prefix, ext):
            key = f"{prefix}/x{ext}"
            self.objects[key] = data
            return key

        async def delete(self, key):
            self.objects.pop(key, None)

    saved = {}

    async def save(**kw):
        saved.update(kw)

    async def progress(p):
        pass

    monkeypatch.setattr(jobs, "plan_film", fake_plan)
    storage = Storage()
    _, _, _, a, t = asyncio.run(jobs.plan_job(project, {}, storage, synth, save, progress, None))
    assert saved["audio_object"] == a and saved["timestamps_object"] == t and storage.objects[t] == b"[]"


def test_choreographer_times_composition_blocks():
    story, _, _ = composed("transformation", stages={1: {"focus": {"target": "maya", "region": "arm"}}})
    beats = [{"shots": [{"size": "medium", "focus": "maya", "move": "push_in"}],
              "events": [{"at": b["narration"].split()[0], "actor": "maya", "do": "pose", "value": "wave"}]} for b in story["beats"]]
    beats[1]["staging"] = {"focus_at": "close", "focus": {"target": "maya", "region": "arm", "style": "xray"}}
    choreo, _ = validate_choreography({"beats": beats}, story)
    assert choreo[1]["staging"]["focus_at"] == len(story["beats"][1]["narration"].split()) - 1
    film = compile_film(story, choreo, timestamps(story), 18, "9:16", 2, OPTS)
    f = film["compose"]["focus"][0]
    assert f["style"] == "xray" and f["t"] > film["captions"][1]["s"]
    system, user = prompts.choreographer_prompt(story, "9:16", [3.0] * len(story["beats"]))
    assert "staging" in system + user


def test_prompts_describe_the_composition_layer():
    for mode in ("narrative", "montage"):
        opts = {**OPTS, "format": "what_if", "story": mode}
        concept, _ = validate_concept(CONCEPT, opts)
        concept["brief"] = "secret-brief"
        system, user = prompts.director_prompt("brief", 20, "9:16", "English", concept)
        assert "composition" in system and "secret-brief" not in user
        for k in VOCAB["composition"]["cutaways"]:
            assert k in system
    system, _ = prompts.concept_prompt("brief", 20, "9:16", "English", OPTS)
    for fmt in COMPOSED:
        assert fmt in system


def test_studio_page_offers_every_option():
    page = (ROOT.parents[2] / "src" / "ParallaxStudioPage.tsx")
    if not page.exists():
        pytest.skip("frontend missing")
    text = page.read_text()
    for group in ("formats", "looks"):
        for key in VOCAB[group]:
            assert f"id: '{key}'" in text, key
    assert "id: 'montage'" in text
    assert "parallax-palette" not in text
    assert "|palette:" not in text


def test_crowded_montage_stays_inside_the_film():
    from app.parallax_studio.compiler import beat_spans, story_words
    from app.parallax_studio.staging import montage_words

    # Ordinary films keep their timing.
    story, _, _ = composed("transformation", "montage")
    words = montage_words(story, 18)
    assert [(ws[0]["s"], ws[-1]["e"]) for ws in words] == [
        (0.05, 2.681), (2.891, 5.471), (5.681, 8.262), (8.472, 11.053), (11.263, 14.541), (14.751, 17.89)]
    assert [s for s, _ in beat_spans(words, 18)] == [0.0, 2.786, 5.576, 8.367, 11.158, 14.646]
    narrated, _, _ = composed("transformation")
    assert [s for s, _ in beat_spans(story_words(narrated, [], 18)[0], 18)] == [0.0, 2.729, 5.529, 8.287, 11.112, 13.671]

    opts = {**OPTS, "format": "transformation", "story": "montage"}
    concept, _ = validate_concept(CONCEPT, opts)
    raw = composed_raw("transformation", True)
    base = raw["beats"]
    raw["beats"] = [{**base[i % len(base)], "narration": f"Step {i + 1} of the long climb begins" if i % 2 else f"Climb {i + 1}"}
                    for i in range(34)]
    crowded, issues = validate_story(raw, concept, 15)
    assert len(crowded["beats"]) == 30 and any(i.startswith("beats: 30") for i in issues)

    for duration in (15, 10, 6, 2.5):
        words = montage_words(crowded, duration)
        prev = 0.0
        for ws in words:
            assert ws
            for w in ws:
                assert 0 <= prev <= w["s"] <= w["e"] <= duration, (duration, w)
                prev = w["e"]
        spans = beat_spans(words, duration)
        assert len(spans) == 30 and spans[0][0] == 0 and spans[-1][1] == duration
        for i, (a, b) in enumerate(spans):
            assert 0 <= a < b <= duration, (duration, i, a, b)
            assert a <= words[i][0]["s"] < b, (duration, i)
            if i:
                assert a == spans[i - 1][1]

    choreo, _ = validate_choreography({"beats": []}, crowded)
    film = compile_film(crowded, choreo, [], 15, "9:16", 3, opts)
    assert all(0 <= s["start"] < s["end"] <= 15 for s in film["shots"])
    assert len(film["captions"]) == 30


def test_unplaced_props_share_their_owner_lane():
    opts = {**OPTS, "format": "parallel", "story": "narrative"}
    concept, _ = validate_concept(CONCEPT, opts)

    def lanes_for(edit=None, lanes=None):
        raw = composed_raw("parallel")
        raw["composition"] = {"layout": "lanes", **({"lanes": lanes} if lanes else {})}
        if edit:
            edit(raw)
        story, _ = validate_story(raw, concept, 18)
        return story, story["composition"]["lanes"]

    # The table only ever appears with Maya, and the can with Bolt's line.
    _, lanes = lanes_for()
    assert lanes == {"maya": "top", "bolt": "bottom", "seed": "top", "table": "top", "can": "bottom", "tree": "top"}

    def together(raw):
        lines = ["A quiet morning.", "Winds rise slowly.", "Clouds gather overhead.", "Rain falls hard.", "Light returns.", "Night settles in."]
        for b, line in zip(raw["beats"], lines):
            b.update(cast=["maya", "bolt"], props=["seed", "can", "tree"], narration=line, intent="change")

    def owned(raw):
        together(raw)
        raw["props"][2]["description"] = "Bolt's battered watering can"
        raw["beats"][1].update(cast=["bolt"], props=["seed"])
        raw["beats"][0].update(cast=["maya"], props=["seed", "tree"])
        raw["beats"][2].update(cast=["bolt"])
        raw["props"][3]["name"] = "Maya's oak"

    _, lanes = lanes_for(owned)
    assert lanes["can"] == "bottom" and lanes["seed"] == "bottom" and lanes["tree"] == "top"

    def focused(raw):
        together(raw)
        raw["beats"][0]["stage"] = {"focus": {"target": "bolt", "region": "arm"}}

    _, lanes = lanes_for(focused)
    assert lanes["tree"] == "bottom"

    def intent(raw):
        together(raw)
        raw["beats"][2].update(props=["tree"], intent="Bolt plants the tree")

    _, lanes = lanes_for(intent)
    assert lanes["tree"] == "bottom" and lanes["seed"] == "top"

    def compile_with(lanes=None):
        story, before = lanes_for(together, lanes)
        beats = [{"shots": [{"size": "medium", "focus": "all", "move": "drift"}],
                  "events": [{"at": 0, "actor": "maya", "do": "pose", "value": "wave"}]} for _ in story["beats"]]
        beats[0]["events"].append({"at": 1, "actor": "bolt", "do": "use", "target": "can"})
        beats[1]["events"].append({"at": 1, "actor": "bolt", "do": "pick_up", "target": "seed"})
        choreo, _ = validate_choreography({"beats": beats}, story)
        return before, compile_film(story, choreo, timestamps(story), 18, "9:16", 5, opts)

    before, film = compile_with({"seed": "top"})
    assert before["can"] == before["seed"] == "top"
    out = film["compose"]["lanes"]
    assert out["can"] == "bottom" and out["seed"] == "top" and out["tree"] == before["tree"]
    assert out["maya"] == "top" and out["bolt"] == "bottom"
    assert abs(film["objects"]["can"]["y"] - film["actors"]["bolt"]["y"]) < 30
    assert abs(film["objects"]["seed"]["y"] - film["actors"]["maya"]["y"]) < 30


def test_aliases_land_on_engine_values():
    from app.parallax_studio import aliases
    groups = {"SETS": "sets", "TIMES": "times", "SHOTS": "shot_sizes", "MOVES": "camera_moves", "POSES": "poses",
              "EMOTIONS": "emotions", "CHARACTER": "actions", "PROP": "prop_actions"}
    for table, group in groups.items():
        values = getattr(aliases, table).values()
        assert all(v in VOCAB[group] for v in values), table
    concept, _ = validate_concept(CONCEPT, OPTS)
    raw = story_raw()
    raw["sets"][1].update(kind="field", time="morning")
    story, issues = validate_story(raw, concept, 20)
    assert issues == [] and story["sets"][1]["kind"] == "meadow" and story["sets"][1]["time"] == "dawn"
    choreo_in = choreo_raw()
    choreo_in["beats"][1]["events"][0]["do"] = "Pick up"
    choreo_in["beats"][2]["events"][1] = {"at": "field", "actor": "bolt", "do": "wave"}
    choreo_in["beats"][0]["shots"][0]["size"] = "establishing"
    choreo, issues = validate_choreography(choreo_in, story)
    assert issues == []
    assert choreo[1]["events"][0]["do"] == "pick_up" and choreo[0]["shots"][0]["size"] == "wide"
    assert any(e["do"] == "pose" and e["value"] == "wave" for e in choreo[2]["events"])


def test_change_is_acted_out_and_staging_must_vary():
    concept, _ = validate_concept(CONCEPT, OPTS)
    raw = story_raw()
    raw["beats"][4]["change"] = {"subject": "bolt", "action": "lift", "target": "tree"}
    raw["beats"][5]["change"] = {"subject": "tree", "action": "jump"}
    story, issues = validate_story(raw, concept, 20)
    assert story["beats"][4]["change"] == {"subject": "bolt", "action": "pose", "target": "tree", "value": "lift"}
    assert any("change.action" in i for i in issues) and "change" not in story["beats"][5]
    choreo, issues = validate_choreography(choreo_raw(), story)
    assert any("beat's change" in i for i in issues)
    film = compile_film(story, choreo, timestamps(story), 20, "9:16", 4, OPTS)
    assert any(e.get("pose") == "lift" for e in film["actors"]["bolt"]["events"])

    flat = story_raw()
    for b in flat["beats"]:
        b.update(set="home", cast=["maya"], props=["seed"])
    flat["beats"][0]["narration"] = "One tiny seed was all that remained,"
    story, issues = validate_story(flat, concept, 20)
    assert any("same staging" in i for i in issues)
    assert story["beats"][0]["narration"].endswith(",")


def test_repeated_pictures_are_reported():
    from app.parallax_studio.picture import repeated_pictures
    _, film = built()
    assert repeated_pictures(film) == []
    still = json.loads(json.dumps(film))
    first = still["shots"][0]
    for sh in still["shots"][1:]:
        sh.update(set=first["set"], cast=first["cast"], props=first["props"], camera=first["camera"])
    for track in [*still["actors"].values(), *still["objects"].values()]:
        track["events"] = []
        track["visible"] = True
    assert any("picture repeats" in i for i in repeated_pictures(still))


def test_new_physical_actions_compile():
    concept, _ = validate_concept(CONCEPT, OPTS)
    raw = story_raw()
    raw["props"].append({"id": "bike", "name": "Bike", "kind": "bike", "color": "#d05a40", "accent": "#ffffff"})
    raw["sets"][1]["kind"] = "harbor"
    for b in raw["beats"]:
        b["props"] = ["seed", "table", "bike"] if "tree" not in b["props"] else ["bike", "tree"]
    story, _ = validate_story(raw, concept, 20)
    acts = [("ride", "bike"), ("push", "table"), ("inspect", "seed"), ("swim", None), ("climb", None), ("workout", None)]
    choreo, issues = validate_choreography({"beats": [
        {"shots": [{"size": ("wide", "medium", "close")[i % 3], "focus": tg or "maya", "move": "drift"}],
         "events": [{"at": 0, "actor": "maya", "do": do, "target": tg, "to": "right" if tg else None}]}
        for i, (do, tg) in enumerate(acts)]}, story)
    assert issues == []
    film = compile_film(story, choreo, timestamps(story), 20, "9:16", 8, OPTS)
    assert any(e["k"] == "move" for e in film["objects"]["bike"]["events"])
    assert any(e["k"] == "move" for e in film["objects"]["table"]["events"])
    poses = {e.get("pose") for e in film["actors"]["maya"]["events"]}
    assert {"inspect", "swim", "climb", "workout"} <= poses
    assert film["checks"]["issues"] == []


def test_composed_variety():
    story, _, film = composed("comparison", stages={1: {"panes": [{"state": "strong", "pose": "cheer", "frame": "close"},
                                                                   {"state": "weak", "pose": "sad"}]}})
    panes = next(s for s in film["shots"] if s["beat"] == 1)["panes"]
    assert panes[0]["pose"] == "cheer" and panes[0]["frame"] == "close" and panes[1]["pose"] == "sad"
    assert len({s["panes"][0]["frame"] for s in film["shots"]}) > 1
    story, _, film = composed("what_if")
    places = [b["stage"]["place"] for b in story["beats"]]
    assert all(not (a == b == c) for a, b, c in zip(places, places[1:], places[2:]))
    _, _, lanes = composed("parallel")
    assert len({s["camera"]["to"]["zoom"] for s in lanes["shots"]}) > 1
    cut = {"cutaway": {"target": "seed", "kind": "gears", "parts": ["Core"]}}
    story, issues, _ = composed("how_it_works", stages={2: dict(cut), 3: dict(cut)})
    assert any("repeats the 'gears' cutaway" in i for i in issues)
    assert story["beats"][3]["stage"]["cutaway"]["kind"] != "gears"


def test_edits_and_repairs_are_judged_fairly():
    from app.parallax_studio.pipeline import keep_edit
    from app.parallax_studio.schema import beat_budget, severity
    story, _ = built()
    lines = [b["narration"] for b in story["beats"]]
    edited, issues = apply_edit(story, {"narration": lines, "scores": {"hook": 4}}, 20)
    assert any("still weak" in i for i in issues) and keep_edit(story, edited, issues, 20)
    off = list(lines)
    off[0] = "One tiny tree was all that remained."
    edited, issues = apply_edit(story, {"narration": off}, 20)
    assert any("not on screen" in i for i in issues) and not keep_edit(story, edited, issues, 20)
    assert severity(["narration: the story has no turn"]) > severity(["a: 'x' is not an allowed value"] * 2)
    lo, hi = beat_budget(15, "story")
    assert lo >= 4 and hi >= 6


def test_weak_story_is_redrafted_once():
    calls = []

    async def llm(stage, system, user, max_tokens):
        calls.append(stage)
        if stage == "concept":
            if calls.count("concept") == 2:
                assert "no arc" in user
            return CONCEPT
        if stage.startswith("writer"):
            return {"scenes": []}
        if stage == "critic":
            weak = calls.count("critic") == 1
            score = 3 if weak else 8
            return {"scores": {k: score for k in ("hook", "clarity", "pacing", "causality", "specificity", "payoff")},
                    "problems": ["line 1 is flat"], "rewrite_story": weak, "problem": "no arc" if weak else ""}
        if stage.startswith("director"):
            return story_raw()
        if stage == "editor":
            assert "line 1 is flat" in user
            return {"after": {"hook": 8}, "narration": [b["narration"] for b in story_raw()["beats"]]}
        if stage.startswith("prop."):
            return PARTS
        if stage.startswith("choreographer"):
            return choreo_raw()
        raise AssertionError(stage)

    async def synth(_):
        return timestamps(story_raw())

    doc, film = asyncio.run(plan_film({"id": "p2", "brief": "seed", "duration_seconds": 20}, synth, llm=llm))
    assert calls.count("concept") == 2 and calls.count("editor") == 1
    assert doc["report"]["rewrite"] == "no arc" and doc["critique"]["hook"] == 8
    assert "seed" not in doc["concept"] and film["shots"]


def test_alignment_uses_beat_tags_and_palettes_vary():
    from app.parallax_studio import palette
    beats = [{"narration": "alpha beta"}, {"narration": "gamma delta"}]
    stamps = [{"word": "x", "start": 0.0, "end": 1.0, "beat_index": 0}, {"word": "y", "start": 1.0, "end": 2.0, "beat_index": 0},
              {"word": "z", "start": 6.0, "end": 7.0, "beat_index": 1}]
    words, _ = align_words(beats, stamps, 10)
    assert words[1][0]["s"] == 6.0
    a = palette.from_colors({"hero": "#112233", "focus": "#aabbcc"})
    b = palette.from_colors({"hero": "#445566", "focus": "#ddeeff"})
    assert a["hero"] != b["hero"] and a["focus"] != b["focus"]
