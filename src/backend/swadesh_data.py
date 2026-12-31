"""Core vocabulary checklists (Swadesh 100 & Leipzig-Jakarta 100) and lexicon coverage checker."""

import re

SWADESH_100 = [
    ("Pronouns & Grammar", "I", ["i", "me"]),
    ("Pronouns & Grammar", "you", ["you", "thou"]),
    ("Pronouns & Grammar", "we", ["we", "us"]),
    ("Pronouns & Grammar", "this", ["this"]),
    ("Pronouns & Grammar", "that", ["that"]),
    ("Pronouns & Grammar", "who", ["who"]),
    ("Pronouns & Grammar", "what", ["what"]),
    ("Pronouns & Grammar", "not", ["not", "no"]),
    ("Pronouns & Grammar", "all", ["all", "every"]),
    ("Quantities", "many", ["many", "much"]),
    ("Quantities", "one", ["one", "1"]),
    ("Quantities", "two", ["two", "2"]),
    ("Descriptors", "big", ["big", "large"]),
    ("Descriptors", "long", ["long"]),
    ("Descriptors", "small", ["small", "little"]),
    ("People & Life", "woman", ["woman", "female"]),
    ("People & Life", "man", ["man", "male"]),
    ("People & Life", "person", ["person", "human"]),
    ("Animals & Plants", "fish", ["fish"]),
    ("Animals & Plants", "bird", ["bird"]),
    ("Animals & Plants", "dog", ["dog"]),
    ("Animals & Plants", "louse", ["louse", "flea"]),
    ("Animals & Plants", "tree", ["tree"]),
    ("Animals & Plants", "seed", ["seed"]),
    ("Animals & Plants", "leaf", ["leaf"]),
    ("Animals & Plants", "root", ["root"]),
    ("Animals & Plants", "bark", ["bark"]),
    ("Body", "skin", ["skin", "hide"]),
    ("Body", "flesh", ["flesh", "meat"]),
    ("Body", "blood", ["blood"]),
    ("Body", "bone", ["bone"]),
    ("Body", "grease", ["grease", "fat"]),
    ("Animals & Plants", "egg", ["egg"]),
    ("Body", "horn", ["horn"]),
    ("Body", "tail", ["tail"]),
    ("Body", "feather", ["feather"]),
    ("Body", "hair", ["hair", "fur"]),
    ("Body", "head", ["head"]),
    ("Body", "ear", ["ear"]),
    ("Body", "eye", ["eye"]),
    ("Body", "nose", ["nose"]),
    ("Body", "mouth", ["mouth"]),
    ("Body", "tooth", ["tooth", "teeth"]),
    ("Body", "tongue", ["tongue"]),
    ("Body", "claw", ["claw", "fingernail", "nail"]),
    ("Body", "foot", ["foot", "feet"]),
    ("Body", "knee", ["knee"]),
    ("Body", "hand", ["hand"]),
    ("Body", "belly", ["belly", "stomach"]),
    ("Body", "neck", ["neck"]),
    ("Body", "breasts", ["breast", "breasts", "chest"]),
    ("Body", "heart", ["heart"]),
    ("Body", "liver", ["liver"]),
    ("Actions", "drink", ["drink"]),
    ("Actions", "eat", ["eat"]),
    ("Actions", "bite", ["bite"]),
    ("Actions", "see", ["see", "look"]),
    ("Actions", "hear", ["hear", "listen"]),
    ("Actions", "know", ["know"]),
    ("Actions", "sleep", ["sleep"]),
    ("Actions", "die", ["die", "dead"]),
    ("Actions", "kill", ["kill"]),
    ("Actions", "swim", ["swim"]),
    ("Actions", "fly", ["fly"]),
    ("Actions", "walk", ["walk", "go"]),
    ("Actions", "come", ["come"]),
    ("Actions", "lie", ["lie", "recline"]),
    ("Actions", "sit", ["sit"]),
    ("Actions", "stand", ["stand"]),
    ("Actions", "give", ["give"]),
    ("Actions", "say", ["say", "speak", "talk"]),
    ("Nature", "sun", ["sun"]),
    ("Nature", "moon", ["moon"]),
    ("Nature", "star", ["star"]),
    ("Nature", "water", ["water"]),
    ("Nature", "rain", ["rain"]),
    ("Nature", "stone", ["stone", "rock"]),
    ("Nature", "sand", ["sand"]),
    ("Nature", "earth", ["earth", "soil", "ground"]),
    ("Nature", "cloud", ["cloud"]),
    ("Nature", "smoke", ["smoke"]),
    ("Nature", "fire", ["fire", "flame"]),
    ("Nature", "ash", ["ash", "ashes"]),
    ("Actions", "burn", ["burn"]),
    ("Nature", "path", ["path", "road", "way"]),
    ("Nature", "mountain", ["mountain", "hill"]),
    ("Colors", "red", ["red"]),
    ("Colors", "green", ["green"]),
    ("Colors", "yellow", ["yellow"]),
    ("Colors", "white", ["white"]),
    ("Colors", "black", ["black"]),
    ("Time", "night", ["night"]),
    ("Descriptors", "hot", ["hot", "warm"]),
    ("Descriptors", "cold", ["cold"]),
    ("Descriptors", "full", ["full"]),
    ("Descriptors", "new", ["new"]),
    ("Descriptors", "good", ["good"]),
    ("Descriptors", "round", ["round"]),
    ("Descriptors", "dry", ["dry"]),
    ("Abstract", "name", ["name"]),
]

LEIPZIG_JAKARTA_CORE = [
    ("Nature", "fire", ["fire", "flame"]),
    ("Body", "nose", ["nose"]),
    ("Actions", "go", ["go", "walk"]),
    ("Nature", "water", ["water"]),
    ("Body", "mouth", ["mouth"]),
    ("Body", "tongue", ["tongue"]),
    ("Body", "blood", ["blood"]),
    ("Body", "bone", ["bone"]),
    ("Pronouns & Grammar", "2SG (you)", ["you", "thou"]),
    ("Animals & Plants", "root", ["root"]),
    ("Actions", "come", ["come"]),
    ("Body", "breast", ["breast", "breasts"]),
    ("Nature", "rain", ["rain"]),
    ("Pronouns & Grammar", "1SG (I)", ["i", "me"]),
    ("Abstract", "name", ["name"]),
    ("Animals & Plants", "louse", ["louse"]),
    ("Body", "wing", ["wing"]),
    ("Body", "flesh/meat", ["flesh", "meat"]),
    ("Body", "arm/hand", ["arm", "hand"]),
    ("Animals & Plants", "fly (insect)", ["fly"]),
    ("Time", "night", ["night"]),
    ("Body", "ear", ["ear"]),
    ("Body", "neck", ["neck"]),
    ("Descriptors", "far", ["far", "distant"]),
    ("Actions", "do/make", ["do", "make"]),
    ("Culture", "house", ["house", "home"]),
    ("Nature", "stone/rock", ["stone", "rock"]),
    ("Descriptors", "bitter", ["bitter"]),
    ("Actions", "say", ["say", "speak"]),
    ("Body", "tooth", ["tooth", "teeth"]),
    ("Body", "hair", ["hair"]),
    ("Descriptors", "big", ["big", "large"]),
    ("Quantities", "one", ["one"]),
    ("Pronouns & Grammar", "who", ["who"]),
    ("Pronouns & Grammar", "3SG (he/she/it)", ["he", "she", "it", "they"]),
    ("Actions", "hit/beat", ["hit", "beat", "strike"]),
    ("Body", "leg/foot", ["leg", "foot"]),
    ("Body", "horn", ["horn"]),
    ("Pronouns & Grammar", "this", ["this"]),
    ("Animals & Plants", "fish", ["fish"]),
    ("Time", "yesterday", ["yesterday"]),
    ("Actions", "drink", ["drink"]),
    ("Colors", "black", ["black"]),
    ("Body", "navel", ["navel"]),
    ("Actions", "stand", ["stand"]),
    ("Actions", "bite", ["bite"]),
    ("Descriptors", "back", ["back"]),
    ("Nature", "wind", ["wind"]),
    ("Nature", "smoke", ["smoke"]),
    ("Pronouns & Grammar", "what", ["what"]),
    ("People & Life", "child", ["child", "kid"]),
    ("Animals & Plants", "egg", ["egg"]),
    ("Actions", "give", ["give"]),
    ("Descriptors", "new", ["new"]),
    ("Actions", "burn", ["burn"]),
    ("Pronouns & Grammar", "not", ["not", "no"]),
    ("Descriptors", "good", ["good"]),
    ("Actions", "know", ["know"]),
    ("Body", "knee", ["knee"]),
    ("Nature", "sand", ["sand"]),
    ("Actions", "laugh", ["laugh"]),
    ("Actions", "hear", ["hear"]),
    ("Nature", "soil", ["soil", "earth", "dirt"]),
    ("Animals & Plants", "leaf", ["leaf"]),
    ("Colors", "red", ["red"]),
    ("Body", "liver", ["liver"]),
    ("Actions", "hide", ["hide"]),
    ("Body", "skin/hide", ["skin", "hide"]),
    ("Actions", "suck", ["suck"]),
    ("Actions", "carry", ["carry"]),
    ("Animals & Plants", "ant", ["ant"]),
    ("Descriptors", "heavy", ["heavy"]),
    ("Actions", "take", ["take"]),
    ("Descriptors", "old", ["old"]),
    ("Actions", "eat", ["eat"]),
    ("Body", "thigh", ["thigh"]),
    ("Descriptors", "thick", ["thick"]),
    ("Descriptors", "long", ["long"]),
    ("Actions", "blow", ["blow"]),
    ("Animals & Plants", "wood", ["wood", "tree"]),
    ("Actions", "run", ["run"]),
    ("Actions", "fall", ["fall"]),
    ("Body", "eye", ["eye"]),
    ("Nature", "ash", ["ash", "ashes"]),
    ("Body", "tail", ["tail"]),
    ("Animals & Plants", "dog", ["dog"]),
    ("Actions", "cry/weep", ["cry", "weep"]),
    ("Actions", "tie", ["tie", "bind"]),
    ("Descriptors", "sweet", ["sweet"]),
    ("Culture", "rope", ["rope", "cord"]),
    ("Nature", "shade/shadow", ["shade", "shadow"]),
    ("Animals & Plants", "bird", ["bird"]),
    ("Nature", "salt", ["salt"]),
    ("Descriptors", "small", ["small", "little"]),
    ("Descriptors", "wide", ["wide", "broad"]),
    ("Nature", "star", ["star"]),
    ("Spatial", "in", ["in", "inside"]),
    ("Descriptors", "hard", ["hard"]),
    ("Actions", "crush/grind", ["crush", "grind"]),
    ("Actions", "see", ["see"]),
]

CORE_VOCAB_LISTS = {
    "Swadesh 100": SWADESH_100,
    "Leipzig-Jakarta 100": LEIPZIG_JAKARTA_CORE,
}


def _tokenize_english_gloss(gloss: str) -> set[str]:
    clean = (gloss or "").lower().strip()
    # Remove leading 'to ' for English verbs like 'to eat'
    if clean.startswith("to "):
        clean = clean[3:].strip()
    tokens = set(re.findall(r"[a-z0-9]+", clean))
    tokens.add(clean)
    return tokens


def check_core_vocab_coverage(dictionary_entries: list[dict], list_name: str = "Swadesh 100") -> dict:
    """Checks which concepts in a core vocabulary list are covered by the dictionary."""
    items = CORE_VOCAB_LISTS.get(list_name, SWADESH_100)

    # Pre-index dictionary entries by normalized English gloss tokens
    indexed: list[tuple[dict, set[str]]] = []
    for entry in dictionary_entries:
        tokens: set[str] = set()
        for eng in entry.get("english", []):
            tokens |= _tokenize_english_gloss(eng)
        indexed.append((entry, tokens))

    rows = []
    covered_count = 0
    for category, concept, keywords in items:
        kw_set = {k.lower() for k in keywords}
        matches = [entry for entry, toks in indexed if toks & kw_set]
        is_covered = bool(matches)
        if is_covered:
            covered_count += 1
        rows.append(
            {
                "category": category,
                "concept": concept,
                "covered": is_covered,
                "matches": matches,
            }
        )

    total = len(items)
    pct = round((covered_count / total) * 100, 1) if total else 0.0
    return {
        "list_name": list_name,
        "total": total,
        "covered": covered_count,
        "missing": total - covered_count,
        "coverage_pct": pct,
        "items": rows,
    }
