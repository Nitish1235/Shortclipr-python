"""2D films get the same procedural music and effects bed as 2.5D."""
from __future__ import annotations

import asyncio
import shutil
import wave
from pathlib import Path

from app.services.film_sound import (
    _place,
    mix_under_narration,
    normalize_mood,
    sound_for_action,
    soundtrack_for_plan,
    soundtrack_from_program,
)


def _plan():
    return {
        "title": "Paper boat",
        "content_mode": "story",
        "music": "mysterious",
        "music_shift": "warm",
        "visual_bible": {
            "environments": [{
                "id": "storm_sea",
                "name": "Stormy sea",
                "design": "open ocean under rain",
                "atmosphere": "night storm",
            }],
        },
        "scenes": [
            {
                "start_frame": 0, "end_frame": 90, "environment": "storm_sea",
                "story_role": "hook", "trigger_t": 1.1, "visual_change": "A wave lifts the paper boat",
                "transition_out": "match_glide", "is_peak_accent": False,
            },
            {
                "start_frame": 90, "end_frame": 180, "environment": "storm_sea",
                "story_role": "turn", "trigger_t": 0.8, "visual_change": "The boat crashes through the wave",
                "transition_out": "whip_pan", "is_peak_accent": True,
            },
            {
                "start_frame": 180, "end_frame": 270, "environment": "storm_sea",
                "story_role": "ending", "trigger_t": 0.6, "visual_change": "The letter arrives dry",
                "transition_out": "cut",
            },
        ],
    }


def test_mood_falls_back_to_the_content_mode():
    assert normalize_mood("jazz", "history") == "cinematic"
    assert normalize_mood("warm", "explainer") == "warm"


def test_action_sounds_follow_the_visible_change():
    assert sound_for_action("A wave lifts the paper boat") == "splash"
    assert sound_for_action("The boat crashes through the wave", peak=True) == "splash"
    assert sound_for_action("something happens", peak=True) == "crash"
    assert sound_for_action("The lens is searching the cards") == "pop"
    assert sound_for_action("A keyboard sits on the desk") == "pop"
    assert sound_for_action("The door explodes") == "crash"
    assert sound_for_action("The curtain is closing") == "fall"
    assert sound_for_action("The color is fading") == "fall"
    assert sound_for_action("The figure dropped") == "thud"
    assert sound_for_action("The gate slammed shut") == "thud"
    assert sound_for_action("The figure is gliding") == "whoosh"


def test_soundtrack_cues_land_on_the_trigger_and_the_transition():
    film = soundtrack_for_plan(_plan(), 9, "project-1")
    assert film["sound"]["music"] == "mysterious"
    assert film["sound"]["shift"] == "warm"
    assert film["sets"][0]["kind"] == "beach"
    assert film["sets"][0]["weather"] == "rain"
    assert _place("underwater ocean floor")[0] == "underwater"
    cues = {(cue["sfx"], cue["t"]) for cue in film["sound"]["cues"]}
    assert ("splash", 1.1) in cues
    assert any(name == "whoosh" for name, _ in cues)
    assert film["sound"]["sections"][1]["role"] == "turn"
    assert not any(cue["sfx"] == "whoosh" and cue["t"] >= 8.5 for cue in film["sound"]["cues"])
    late = _plan()
    late["scenes"][0]["trigger_t"] = 2.85
    late["scenes"][0]["transition_out"] = "whip_pan"
    late_film = soundtrack_for_plan(late, 9, "late-whoosh")
    assert any(cue["sfx"] == "whoosh" and cue["t"] < 3.1 for cue in late_film["sound"]["cues"])


def test_music_shift_lands_when_the_arc_skips_turn_and_payoff():
    plan = _plan()
    plan["scenes"][1]["story_role"] = "escalation"
    plan["scenes"][2]["transition_out"] = "match_glide"
    film = soundtrack_for_plan(plan, 9, "short-arc")
    assert any(section["role"] == "turn" for section in film["sound"]["sections"])
    assert film["sound"]["sections"][-1]["role"] == "ending"


def test_old_programs_rebuild_a_soundtrack_from_the_repair_bundle():
    plan = _plan()
    program = {"repair_bundle": {"scenes": plan["scenes"], "visual_bible": plan["visual_bible"]}, "content_mode": "story"}
    film = soundtrack_from_program(program, 9, "old")
    assert film and film["sound"]["cues"]
    assert film["sound"]["music"] == "warm"


def test_soundtrack_mixes_under_a_silent_narration(tmp_path: Path):
    if not shutil.which("ffmpeg"):
        return
    film = soundtrack_for_plan(_plan(), 2, "mix")
    film["duration"] = 2
    voice = tmp_path / "voice.wav"
    with wave.open(str(voice), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(22050)
        handle.writeframes(b"\x00\x00" * 22050 * 2)
    mixed = asyncio.run(mix_under_narration(film, voice, tmp_path / "mix.wav"))
    assert mixed.is_file() and mixed.stat().st_size > 1000
