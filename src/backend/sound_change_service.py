"""UI-agnostic Sound Change Applier (SCA) engine and project preset storage."""

import json
import re
from pathlib import Path

EMPTY_SYMBOLS = {"0", "∅", "Ø"}

STARTER_SCA_EXAMPLES = {
    "Intervocalic Lenition": {
        "classes": "V = a e i o u\nP = p t k\nB = b d g",
        "rules": "# Voiceless stops become voiced between vowels\nP > B / V _ V",
    },
    "Palatalization Before Front Vowels": {
        "classes": "F = i e\nK = k g t d",
        "rules": "# Velars & alveolars palatalize before front vowels\nk > tʃ / _ F\ng > dʒ / _ F\nt > ts / _ F",
    },
    "Final Vowel Apocope & Cluster Simplification": {
        "classes": "V = a e i o u\nC = p t k b d g m n s l r",
        "rules": "# Drop word-final unstressed vowels\nV > ∅ / C _ #\n# Simplify double stops\npt > t / _ #",
    },
}


def parse_sound_classes(raw_classes: str) -> dict[str, list[str]]:
    """Parses sound class definitions like 'V = a e i o u' or 'P = p, t, k' or 'V = aeiou'."""
    classes: dict[str, list[str]] = {}
    for line_no, raw_line in enumerate((raw_classes or "").splitlines(), start=1):
        line = raw_line.split("//", 1)[0].strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"Class line {line_no}: expected 'NAME = members' (got '{line}').")
        name, rhs = line.split("=", 1)
        clean_name = name.strip()
        if not clean_name or not re.fullmatch(r"[A-Z][A-Z0-9_]*", clean_name):
            raise ValueError(
                f"Class line {line_no}: class name '{clean_name}' must be uppercase letters (e.g., V, C, STOP)."
            )
        rhs = rhs.strip()
        if not rhs:
            raise ValueError(f"Class line {line_no}: class '{clean_name}' has no members.")
        if "," in rhs or " " in rhs or "\t" in rhs:
            members = [tok.strip() for tok in re.split(r"[\s,]+", rhs) if tok.strip()]
        else:
            members = list(rhs)
        classes[clean_name] = members
    return classes


def _env_to_regex(env: str, classes: dict[str, list[str]], side: str) -> str:
    """Converts a left or right environment string into a regex pattern.

    Supports:
    - '#' word boundary (start of word on left side, end of word on right side)
    - Uppercase class names (longest-first match)
    - Optional groups '(...)'
    - Choice groups '[a/e]' or '{a,e}'
    """
    env = (env or "").strip()
    if not env:
        return ""

    class_names = sorted(classes.keys(), key=len, reverse=True)
    out: list[str] = []
    i = 0
    n = len(env)

    while i < n:
        ch = env[i]
        if ch.isspace():
            i += 1
            continue
        if ch == "#":
            out.append("^" if side == "left" else "$")
            i += 1
            continue
        if ch == "(":
            depth = 1
            j = i + 1
            while j < n and depth > 0:
                if env[j] == "(":
                    depth += 1
                elif env[j] == ")":
                    depth -= 1
                j += 1
            inner = env[i + 1 : j - 1] if depth == 0 else env[i + 1 :]
            inner_rx = _env_to_regex(inner, classes, side)
            out.append(f"(?:{inner_rx})?")
            i = j
            continue
        if ch in "[{":
            close = "]" if ch == "[" else "}"
            j = env.find(close, i + 1)
            if j != -1:
                inner = env[i + 1 : j]
                alts = [p.strip() for p in re.split(r"[/,|]", inner) if p.strip()]
                alt_rxs = [_env_to_regex(a, classes, side) for a in alts]
                out.append(f"(?:{'|'.join(alt_rxs)})")
                i = j + 1
                continue

        matched_class = None
        for cname in class_names:
            if env.startswith(cname, i):
                end_pos = i + len(cname)
                # Ensure we don't match a prefix of a longer uppercase identifier
                if end_pos == n or not (env[end_pos].isupper() or env[end_pos].isdigit() or env[end_pos] == "_"):
                    matched_class = cname
                    break
        if matched_class is not None:
            members = sorted(classes[matched_class], key=len, reverse=True)
            out.append(f"(?:{'|'.join(re.escape(m) for m in members)})")
            i += len(matched_class)
            continue

        out.append(re.escape(ch))
        i += 1

    return "".join(out)


def _split_condition(cond_str: str) -> tuple[str, str]:
    cond = (cond_str or "").strip()
    if not cond:
        return "", ""
    if "_" not in cond:
        raise ValueError(f"Environment '{cond}' must contain '_' indicating the target position.")
    left, right = cond.split("_", 1)
    return left.strip(), right.strip()


def parse_sound_rules(raw_rules: str) -> list[dict]:
    """Parses ordered sound change rules of the form 'A > B / L _ R ! EL _ ER'."""
    rules: list[dict] = []
    for line_no, raw_line in enumerate((raw_rules or "").splitlines(), start=1):
        # Allow '//' comments anywhere, and '#' comments at start of line
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("//"):
            continue
        stripped = stripped.split("//", 1)[0].strip()
        if not stripped:
            continue

        # Normalize arrow syntax
        arrow_match = re.search(r"->|>|→", stripped)
        if not arrow_match:
            raise ValueError(f"Rule line {line_no}: expected '>' or '->' in '{stripped}'.")

        target = stripped[: arrow_match.start()].strip()
        rest = stripped[arrow_match.end() :].strip()

        exception_env = ""
        if "!" in rest:
            rest, exception_env = rest.split("!", 1)
            rest = rest.strip()
            exception_env = exception_env.strip()

        env_str = ""
        if "/" in rest:
            replacement, env_str = rest.split("/", 1)
            replacement = replacement.strip()
            env_str = env_str.strip()
        else:
            replacement = rest.strip()

        if not target:
            raise ValueError(f"Rule line {line_no}: missing target before arrow.")

        left_env, right_env = _split_condition(env_str) if env_str else ("", "")
        exc_left, exc_right = _split_condition(exception_env) if exception_env else ("", "")

        rules.append(
            {
                "raw": stripped,
                "line": line_no,
                "target": "" if target in EMPTY_SYMBOLS else target,
                "replacement": "" if replacement in EMPTY_SYMBOLS else replacement,
                "left": left_env,
                "right": right_env,
                "exc_left": exc_left,
                "exc_right": exc_right,
                "has_exception": bool(exception_env),
            }
        )
    return rules


def _expand_target_replacement_pairs(
    target: str, replacement: str, classes: dict[str, list[str]]
) -> list[tuple[str, str]]:
    """Expands class-to-class or class-to-literal sound change pairs."""
    if target in classes:
        src_members = classes[target]
        if replacement in classes:
            dst_members = classes[replacement]
            pairs = []
            for idx, src in enumerate(src_members):
                dst = dst_members[idx] if idx < len(dst_members) else dst_members[-1]
                pairs.append((src, dst))
            return pairs
        return [(src, replacement) for src in src_members]

    # Slash-separated inline alternatives like 'p/t/k > b/d/g'
    if "/" in target:
        src_members = [s.strip() for s in target.split("/") if s.strip()]
        dst_members = [s.strip() for s in replacement.split("/")] if "/" in replacement else [replacement]
        pairs = []
        for idx, src in enumerate(src_members):
            dst = dst_members[idx] if idx < len(dst_members) else dst_members[-1]
            dst = "" if dst in EMPTY_SYMBOLS else dst
            pairs.append((src, dst))
        return pairs

    return [(target, replacement)]


def _matches_environment(
    word: str,
    start: int,
    end: int,
    left_rx: str,
    right_rx: str,
) -> bool:
    before = word[:start]
    after = word[end:]
    if left_rx and not re.search(f"(?:{left_rx})$", before):
        return False
    if right_rx and not re.match(f"(?:{right_rx})", after):
        return False
    return True


def apply_single_rule(word: str, rule: dict, classes: dict[str, list[str]]) -> str:
    """Applies a single parsed sound change rule across a word (left-to-right, non-overlapping)."""
    left_rx = _env_to_regex(rule["left"], classes, side="left")
    right_rx = _env_to_regex(rule["right"], classes, side="right")
    exc_left_rx = _env_to_regex(rule["exc_left"], classes, side="left") if rule["has_exception"] else ""
    exc_right_rx = _env_to_regex(rule["exc_right"], classes, side="right") if rule["has_exception"] else ""

    pairs = _expand_target_replacement_pairs(rule["target"], rule["replacement"], classes)

    # Insertion (epenthesis): target == ""
    if rule["target"] == "":
        rep = rule["replacement"]
        if not rep:
            return word
        out_parts: list[str] = []
        for idx in range(len(word) + 1):
            if _matches_environment(word, idx, idx, left_rx, right_rx):
                if not (rule["has_exception"] and _matches_environment(word, idx, idx, exc_left_rx, exc_right_rx)):
                    out_parts.append(rep)
            if idx < len(word):
                out_parts.append(word[idx])
        return "".join(out_parts)

    # Sort pairs by target length descending for longest-match-first
    ordered_pairs = sorted(pairs, key=lambda p: len(p[0]), reverse=True)
    out: list[str] = []
    i = 0
    n = len(word)

    while i < n:
        applied = False
        for src, dst in ordered_pairs:
            if not src:
                continue
            if word.startswith(src, i):
                end = i + len(src)
                if _matches_environment(word, i, end, left_rx, right_rx):
                    if rule["has_exception"] and _matches_environment(word, i, end, exc_left_rx, exc_right_rx):
                        continue
                    out.append(dst)
                    i = end
                    applied = True
                    break
        if not applied:
            out.append(word[i])
            i += 1

    return "".join(out)


def apply_sound_changes(
    word: str,
    raw_classes: str,
    raw_rules: str,
) -> tuple[str, list[dict]]:
    """Applies sound change rules to a word and returns (evolved_word, derivation_steps)."""
    classes = parse_sound_classes(raw_classes)
    rules = parse_sound_rules(raw_rules)

    current = word
    steps: list[dict] = []
    for rule in rules:
        after = apply_single_rule(current, rule, classes)
        if after != current:
            steps.append({"rule": rule["raw"], "before": current, "after": after})
            current = after
    return current, steps


def preview_dictionary_sound_changes(
    entries: list[dict],
    raw_classes: str,
    raw_rules: str,
) -> list[dict]:
    """Runs sound change rules across dictionary entries and returns before/after preview rows."""
    classes = parse_sound_classes(raw_classes)
    rules = parse_sound_rules(raw_rules)

    results: list[dict] = []
    for entry in entries:
        original = entry.get("conlang", "")
        current = original
        applied_rules: list[str] = []
        for rule in rules:
            after = apply_single_rule(current, rule, classes)
            if after != current:
                applied_rules.append(rule["raw"])
                current = after
        results.append(
            {
                "id": entry.get("id"),
                "original": original,
                "evolved": current,
                "changed": current != original,
                "english": list(entry.get("english", [])),
                "pos": list(entry.get("pos", [])),
                "rules_applied": applied_rules,
            }
        )
    return results


class SoundChangeService:
    """Manages saved Sound Change Applier presets per project (stored in sound_changes.json)."""

    def __init__(self, project_dir=None):
        self.project_dir: Path | None = Path(project_dir) if project_dir else None
        self.presets: list[dict] = []
        if self.project_dir:
            self.load(self.project_dir)

    @property
    def storage_file(self) -> Path | None:
        return (self.project_dir / "sound_changes.json") if self.project_dir else None

    def load(self, project_dir=None) -> list[dict]:
        if project_dir is not None:
            self.project_dir = Path(project_dir)
        self.presets = []
        if self.storage_file and self.storage_file.exists():
            try:
                raw = json.loads(self.storage_file.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    for item in raw:
                        if isinstance(item, dict) and item.get("name"):
                            self.presets.append(
                                {
                                    "name": str(item["name"]),
                                    "classes": str(item.get("classes", "")),
                                    "rules": str(item.get("rules", "")),
                                }
                            )
            except (OSError, json.JSONDecodeError):
                self.presets = []
        return list(self.presets)

    def save(self):
        if not self.storage_file:
            return
        self.storage_file.parent.mkdir(parents=True, exist_ok=True)
        self.storage_file.write_text(json.dumps(self.presets, indent=4), encoding="utf-8")

    def list_preset_names(self) -> list[str]:
        return [p["name"] for p in self.presets]

    def get_preset(self, name: str) -> dict | None:
        return next((dict(p) for p in self.presets if p["name"] == name), None)

    def save_preset(self, name: str, classes: str, rules: str) -> dict:
        clean = (name or "").strip()
        if not clean:
            raise ValueError("Preset name cannot be empty.")
        for preset in self.presets:
            if preset["name"] == clean:
                preset["classes"] = classes
                preset["rules"] = rules
                self.save()
                return dict(preset)
        new_preset = {"name": clean, "classes": classes, "rules": rules}
        self.presets.append(new_preset)
        self.save()
        return dict(new_preset)

    def delete_preset(self, name: str) -> bool:
        for idx, preset in enumerate(self.presets):
            if preset["name"] == name:
                del self.presets[idx]
                self.save()
                return True
        return False
