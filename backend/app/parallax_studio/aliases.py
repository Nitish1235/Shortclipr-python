"""Common alternate names for engine values, so near misses still land."""

SETS = {
    "field": "meadow", "grass": "meadow", "park": "meadow", "garden": "farm", "orchard": "farm", "barn": "farm", "farmhouse": "farm", "town": "village",
    "countryside": "village", "street": "city", "downtown": "city", "road": "city", "woods": "forest", "wood": "forest",
    "rainforest": "jungle", "ocean": "sea", "lake": "sea", "river": "sea", "water": "sea", "shore": "beach",
    "harbour": "harbor", "coast": "beach", "port": "harbor", "pier": "harbor", "dock": "harbor", "docks": "harbor", "island": "beach",
    "mountain": "mountains", "hill": "mountains", "hills": "mountains", "arctic": "snow", "winter": "snow",
    "outer_space": "space", "galaxy": "space", "moon": "space", "undersea": "underwater", "reef": "underwater",
    "house": "home", "living_room": "home", "apartment": "home", "room": "home", "bakery": "kitchen",
    "restaurant": "cafe", "bar": "cafe", "diner": "cafe", "store": "shop", "market": "shop", "mall": "shop",
    "school": "classroom", "university": "classroom", "museum": "library", "study": "library", "workplace": "office",
    "laboratory": "lab", "clinic": "hospital", "palace": "castle", "warehouse": "factory", "workshop": "factory",
    "theater": "stage", "theatre": "stage", "concert": "stage", "mine": "cave", "cavern": "cave",
    "dungeon": "cave", "temple": "ruins", "fitness": "gym", "stadium": "gym", "plain": "studio",
}
TIMES = {"morning": "dawn", "sunrise": "dawn", "noon": "day", "afternoon": "day", "midday": "day",
         "evening": "sunset", "dusk": "sunset", "midnight": "night", "nighttime": "night"}
SHOTS = {"closeup": "close", "close_up": "close", "extreme_close_up": "insert", "detail": "insert", "macro": "insert",
         "establishing": "wide", "long": "wide", "wide_shot": "wide", "medium_shot": "medium", "mid": "medium",
         "full_shot": "full", "two_shot": "full", "close_shot": "close", "medium_close": "close"}
MOVES = {"zoom_in": "push_in", "zoom": "push_in", "dolly_in": "push_in", "zoom_out": "pull_out", "dolly_out": "pull_out",
         "pan": "pan_right", "tilt_up": "rise", "tilt_down": "descend", "crane_up": "rise", "crane_down": "descend",
         "static": "hold", "still": "hold", "none": "hold", "track": "follow", "tracking": "follow", "rotate": "orbit"}
POSES = {
    "stand": "idle", "standing": "idle", "rest": "idle", "relaxed": "idle", "holding": "hold", "panic": "hands_on_head",
    "celebrate": "cheer", "victory": "cheer", "excited": "cheer", "surrender": "hands_up", "arms_up": "hands_up",
    "confident": "hands_on_hips", "startled": "surprised", "flinch": "surprised", "confused": "shrug",
    "greet": "wave", "speak": "talk", "explain": "talk", "thinking": "think", "ponder": "think", "sitting": "sit",
    "kneeling": "kneel", "crouching": "crouch", "squat": "crouch", "bend": "crouch", "hop": "jump", "leap": "jump",
    "applaud": "clap", "search": "look_around", "look": "look_around", "type": "work", "typing": "work",
    "write": "work", "cook": "work", "build": "work", "dig": "work", "working": "work", "punch": "strike",
    "hit": "strike", "fight": "strike", "attack": "strike", "swing": "strike", "drink": "eat", "sip": "eat",
    "bite": "eat", "munch": "eat", "lifting": "lift", "raise": "lift", "hoist": "lift", "exercise": "workout",
    "train": "workout", "training": "workout", "stretch": "workout", "read": "inspect", "reading": "inspect",
    "examine": "inspect", "study": "inspect", "embrace": "hug", "cuddle": "hug", "sleep": "sit_floor",
    "collapse": "sit_floor", "rest_floor": "sit_floor", "swimming": "swim", "climbing": "climb", "carry_box": "carry",
    "texting": "phone", "worried": "sad", "cry": "sad", "smiling": "idle", "smile": "idle",
}
EMOTIONS = {"joy": "happy", "joyful": "happy", "content": "happy", "relieved": "happy", "afraid": "scared",
            "fear": "scared", "fearful": "scared", "terrified": "scared", "anxious": "worried", "nervous": "worried",
            "concerned": "worried", "mad": "angry", "furious": "angry", "frustrated": "angry", "shocked": "surprised",
            "amazed": "surprised", "curious": "confused", "puzzled": "confused", "exhausted": "tired", "sleepy": "tired",
            "focused": "determined", "brave": "determined", "confident": "proud", "hopeful": "happy", "calm": "neutral"}
CHARACTER = {
    "walk": "move", "go": "move", "walk_to": "move", "approach": "move", "move_to": "move", "run_to": "run",
    "sprint": "run", "dash": "run", "grab": "pick_up", "take": "pick_up", "pickup": "pick_up", "get": "pick_up",
    "collect": "pick_up", "drop": "put_down", "place": "put_down", "set_down": "put_down", "putdown": "put_down",
    "hand": "give", "hand_over": "give", "offer": "give", "toss": "throw", "open": "use", "activate": "use",
    "press": "use", "touch": "use", "turn_on": "use", "operate": "use", "interact": "use", "click": "use",
    "sit": "sit_on", "look_at": "face", "turn_to": "face", "leave": "exit", "arrive": "enter", "walk_in": "enter",
    "drive": "ride", "sail": "ride", "fly": "ride", "emote": "feel", "emotion": "feel", "gesture": "pose",
}
PROP = {
    "show": "appear", "pop": "appear", "spawn": "appear", "hide": "disappear", "vanish": "disappear",
    "open": "activate", "turn_on": "activate", "on": "activate", "start": "activate", "light_up": "glow",
    "close": "deactivate", "turn_off": "deactivate", "off": "deactivate", "stop": "deactivate",
    "rotate": "spin", "drop": "fall", "rise": "float", "shatter": "break", "smash": "break", "explode": "break",
    "slide": "move", "fly": "move", "travel": "move", "roll": "move", "enlarge": "grow", "expand": "grow",
    "flash": "pulse", "shine": "glow", "vibrate": "shake", "fill_up": "fill",
}


def alias(table: dict, value, allowed) -> str | None:
    key = str(value or "").strip().lower().replace(" ", "_").replace("-", "_")
    if key in allowed:
        return key
    mapped = table.get(key)
    return mapped if mapped in allowed else None
