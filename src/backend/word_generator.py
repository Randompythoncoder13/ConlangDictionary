"""
Kozuka-inspired word generation engine and preset persistence service.

Logic mimicked from https://kozuka.kmwc.org/ (https://kozuka.kmwc.org/help.html).
Original open-source project: https://github.com/auctumnus/kotobazukashii.
"""

import random


def find_matching_bracket(s: str, start_index: int) -> int:
    """Finds the index of the matching closing bracket for start_index, handling nesting."""
    open_char = s[start_index]
    close_char = {"(": ")", "[": "]", "{": "}"}.get(open_char)
    if close_char is None:
        return -1

    depth = 1
    for i in range(start_index + 1, len(s)):
        if s[i] == open_char:
            depth += 1
        elif s[i] == close_char:
            depth -= 1

        if depth == 0:
            return i

    return -1


def split_by_top_level_slash(s: str) -> list[str]:
    """Splits a string by '/' while ignoring '/' inside nested brackets."""
    parts = []
    depth = 0
    current_part_start = 0

    for i, char in enumerate(s):
        if char in "([":
            depth += 1
        elif char in ")]":
            if depth > 0:
                depth -= 1
        elif char == "/" and depth == 0:
            parts.append(s[current_part_start:i])
            current_part_start = i + 1

    parts.append(s[current_part_start:])
    return parts


def parse_weight(option_string: str) -> tuple[str, int]:
    """Parses a pattern string like 'a*b*2' into ('a*b', 2); defaults weight to 1."""
    last_asterisk = option_string.rfind("*")
    if last_asterisk != -1:
        try:
            weight_str = option_string[last_asterisk + 1 :]
            if not weight_str:
                return option_string, 1
            weight = int(weight_str)
            if weight < 0:
                return option_string, 1
            base_pattern = option_string[:last_asterisk]
            return base_pattern, weight
        except ValueError:
            pass
    return option_string, 1


def process_sequence(pattern: str, definitions: dict[str, str]) -> str:
    """Processes a pattern as a sequence of literals, {}, [], and ()."""
    result = ""
    i = 0
    while i < len(pattern):
        char = pattern[i]

        if char == "{":
            j = find_matching_bracket(pattern, i)
            if j == -1:
                result += char
                i += 1
                continue

            ref_name = pattern[i + 1 : j]
            if ref_name in definitions:
                result += evaluate_pattern(definitions[ref_name], definitions)
            i = j + 1

        elif char == "[":
            j = find_matching_bracket(pattern, i)
            if j == -1:
                result += char
                i += 1
                continue

            sub_pattern = pattern[i + 1 : j]
            result += evaluate_pattern(sub_pattern, definitions)
            i = j + 1

        elif char == "(":
            j = find_matching_bracket(pattern, i)
            if j == -1:
                result += char
                i += 1
                continue

            if random.random() < 0.5:
                sub_pattern = pattern[i + 1 : j]
                result += evaluate_pattern(sub_pattern, definitions)
            i = j + 1

        else:
            result += char
            i += 1

    return result


def evaluate_pattern(pattern: str, definitions: dict[str, str]) -> str:
    """Evaluates choices (a/b/c) and weights (a*2), then processes the chosen sequence."""
    options = split_by_top_level_slash(pattern)
    if not options:
        return ""

    weighted_list = []
    for option in options:
        base_pattern, weight = parse_weight(option)
        weighted_list.extend([base_pattern] * weight)

    if not weighted_list:
        return ""

    chosen_pattern = random.choice(weighted_list)
    return process_sequence(chosen_pattern, definitions)


def generate_words(main_pattern: str, definitions_list: list[dict[str, str]], count: int = 1) -> list[str]:
    """Generates unique words matching main_pattern and pattern definitions."""
    definitions: dict[str, str] = {}
    for d in definitions_list:
        if isinstance(d, dict):
            definitions.update(d)

    if "^" in main_pattern:
        parts = main_pattern.split("^")
        base_pattern = parts[0]
        filters = [f for f in parts[1:] if f]
    else:
        base_pattern = main_pattern
        filters = []

    generated_words: list[str] = []
    seen: set[str] = set()
    attempts = 0
    max_attempts = max(count * 10 + 100, 100)

    while len(generated_words) < count and attempts < max_attempts:
        attempts += 1
        word = evaluate_pattern(base_pattern, definitions)

        if filters and any(f in word for f in filters):
            continue

        if word not in seen:
            seen.add(word)
            generated_words.append(word)

    return generated_words


class WordGeneratorService:
    """Manages word generation presets and invokes the Kozuka generator."""

    def __init__(self, db=None):
        self.db = db
        self.presets: list[dict] = []

    def bind_db(self, db):
        self.db = db
        self.load()

    def load(self) -> list[dict]:
        self.presets = self.db.get_presets() if self.db else []
        return self.presets

    def save(self):
        if self.db:
            self.db.save_presets(self.presets)

    def list_presets(self) -> list[dict]:
        return list(self.presets)

    def list_preset_names(self) -> list[str]:
        return [p["name"] for p in self.presets]

    def get_preset(self, name: str) -> dict | None:
        return next((p for p in self.presets if p["name"] == name), None)

    def preset_exists(self, name: str) -> bool:
        return self.get_preset(name) is not None

    def save_preset(
        self,
        name: str,
        main_pattern: str,
        patterns: list[dict[str, str]],
        overwrite: bool = True,
    ) -> dict:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Preset name cannot be empty.")

        existing = self.get_preset(clean_name)
        if existing is not None:
            if not overwrite:
                raise FileExistsError(f"Preset '{clean_name}' already exists.")
            existing["mainPattern"] = main_pattern
            existing["patterns"] = patterns
            self.save()
            return existing

        preset = {"name": clean_name, "mainPattern": main_pattern, "patterns": patterns}
        self.presets.append(preset)
        self.save()
        return preset

    def delete_preset(self, name: str) -> bool:
        existing = self.get_preset(name)
        if existing is None:
            return False
        self.presets.remove(existing)
        self.save()
        return True

    def generate(self, main_pattern: str, patterns: list[dict[str, str]], count: int = 100) -> list[str]:
        if count <= 0:
            raise ValueError("Number of words must be a positive integer.")
        return generate_words(main_pattern, patterns, count=count)
