"""Static IPA chart tables and interactive picker symbol categories."""

PC_TABLE_DATA = [
    # Row 1
    [
        None,
        "Bilabial",
        "Labiodental",
        "Dental",
        "Alveolar",
        "Postalveolar",
        "Retroflex",
        "Palatal",
        "Velar",
        "Uvular",
        "Pharyngeal",
        "Glottal",
    ],
    # Row 2 Plosive
    ["Plosive", "p/b", "/", "/", "t/d", "/", "ʈ/ɖ", "c/ɟ", "k/g", "q/ɢ", "/", "ʔ/ "],
    # Row 3 Nasal
    ["Nasal", " /m", " /ɱ", "/", " /n", "/", " /ɳ", " /ɲ", " /ŋ", " /ɴ", "/", "/"],
    # Row 4 Trill
    ["Trill", " /ʙ", "/", "/", " /r", "/", "/", "/", "/", " /ʀ", "/", "/"],
    # Row 5 Tap/flap
    ["Tap/flap", "/", " /ⱱ", "/", " /ɾ", "/", " /ɽ", "/", "/", "/", "/", "/"],
    # Row 6 Fricative
    ["Fricative", "ɸ/β", "f/v", "θ/ð", "s/z", "ʃ/ʒ", "ʂ/ʐ", "ç/ʝ", "x/ɣ", "χ/ʁ", "ħ/ʕ", "h/ɦ"],
    # Row 7 Lateral Fricative
    ["Lateral\nFricative", "/", "/", "/", "ɬ/ɮ", "/", "/", "/", "/", "/", "/", "/"],
    # Row 8 Approximant
    ["Approximant", "/", " /ʋ", "/", " /ɹ", "/", " /ɻ", " /j", " /ɰ", "/", "/", "/"],
    # Row 9 Lateral Approximant
    ["Lateral\nApproximant", "/", "/", "/", " /l", "/", " /ɭ", " /ʎ", " /ʟ", "/", "/", "/"],
]

NPC_TABLE_DATA = [
    ["Clicks", "Voiced Implosives", "Ejectives"],
    ["ʘ", "ɓ", "p'"],
    ["ǀ", "ɗ", "t'"],
    ["!", "ʄ", "k'"],
    ["ǂ", "ɠ", "s'"],
    ["ǁ", "ʛ", "etc"],
]

V_TABLE_DATA = [
    [None, "Front", "Near-Front", "Central", "Near-Back", "Back"],
    ["Close", "i/y", "/", "ɨ/ʉ", "/", "ɯ/u"],
    ["Near-Close", "/", "ɪ/ʏ", "/", " /ʊ", "/"],
    ["Close-Mid", "e/ø", "/", "ɘ/ɵ", "/", "ɤ/o"],
    ["Mid", "/", "/", "ə/ ", "/", "/"],
    ["Open-Mid", "ɛ/œ", "/", "ɜ/ɞ", "/", "ʌ/ɔ"],
    ["Near-Open", "æ/ ", "/", "ɐ/ ", "/", "/"],
    ["Open", "a/ɶ", "/", "/", "/", "ɑ/ɒ"],
]

OA_TABLE_DATA = [
    ["Others", "Affricates"],
    ["ʍ", "t͡s"],
    ["w", "t͡ʃ"],
    ["ɥ", "t͡ɕ"],
    ["ʜ", "ʈ͡ʂ"],
    ["ʢ", "d͡z"],
    ["ʡ", "d͡ʒ"],
    ["ɕ", "d͡ʑ"],
    ["ʑ", "ɖ͡ʐ"],
    ["ɺ", ""],
    ["ɧ", ""],
]

IPA_PICKER_CATEGORIES = {
    "Consonants (Pulmonic)": [
        ["p", "b", "t", "d", "ʈ", "ɖ", "c", "ɟ"],
        ["k", "g", "q", "ɢ", "ʔ", "m", "ɱ", "n"],
        ["ɳ", "ɲ", "ŋ", "ɴ", "ʙ", "r", "ʀ", "ⱱ"],
        ["ɾ", "ɽ", "ɸ", "β", "f", "v", "θ", "ð"],
        ["s", "z", "ʃ", "ʒ", "ʂ", "ʐ", "ç", "ʝ"],
        ["x", "ɣ", "χ", "ʁ", "ħ", "ʕ", "h", "ɦ"],
        ["ɬ", "ɮ", "ʋ", "ɹ", "ɻ", "j", "ɰ", "l"],
        ["ɭ", "ʎ", "ʟ"],
    ],
    "Consonants (Non-Pulmonic & Other)": [
        ["ʘ", "ɓ", "ǀ", "ǃ", "ʄ", "ǂ", "ɠ", "ǁ"],
        ["ʛ", "ʍ", "w", "ɥ", "ʜ", "ʢ", "ʡ", "ɕ"],
        ["ʑ", "ɺ", "ɧ"],
    ],
    "Vowels": [
        ["i", "y", "ɨ", "ʉ", "ɯ", "u", "ɪ", "ʏ"],
        ["ʊ", "e", "ø", "ɘ", "ɵ", "ɤ", "o", "ə"],
        ["ɛ", "œ", "ɜ", "ɞ", "ʌ", "ɔ", "æ", "ɐ"],
        ["a", "ɶ", "ɑ", "ɒ"],
    ],
    "Diacritics": [
        ["◌̥", "◌̬", "◌̩", "◌̯", "◌̆", "◌ʰ", "◌ʷ", "◌ʲ"],
        ["◌ˠ", "◌ˤ", "◌̃", "◌͡◌", "ː", "ˑ", "ʼ"],
    ],
}


def strip_ipa_placeholder(symbol: str) -> str:
    """Removes the dotted-circle placeholder from diacritic display symbols."""
    return symbol.replace("◌", "")
