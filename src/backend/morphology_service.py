import json
import re
import uuid
from pathlib import Path

AFFIX_TYPES = ("prefix", "suffix", "infix", "circumfix", "replace")
EXECUTION_MODES = ("series", "parallel")
INFIX_ANCHORS = ("after_first_vowel", "before_first_vowel", "after_first_char", "before_last_vowel",)
VOWELS_RE = re.compile(r"[aeiouyäëïöüáéíóúàèìòùâêîôûāēīōūæøœəɛɔɪʊʌɑɒ]", re.IGNORECASE)

STARTER_MORPHOLOGY_TEMPLATES = {
    "Noun Number & Case": {
        "rules": [
            {
                "name": "Plural (consonant stem)",
                "gloss_tag": "PL",
                "pos": ["Noun"],
                "affix_type": "suffix",
                "affix": "en",
                "condition": "ends_with_not:a,e,i,o,u",
                "priority": 10,
                "notes": "Adds -en after consonant-final nouns.",
            },
            {
                "name": "Plural (vowel stem)",
                "gloss_tag": "PL",
                "pos": ["Noun"],
                "affix_type": "suffix",
                "affix": "n",
                "condition": "ends_with:a,e,i,o,u",
                "priority": 10,
                "notes": "Adds -n after vowel-final nouns.",
            },
            {
                "name": "Accusative",
                "gloss_tag": "ACC",
                "pos": ["Noun"],
                "affix_type": "suffix",
                "affix": "im",
                "condition": "",
                "priority": 5,
                "notes": "Direct object marker.",
            },
            {
                "name": "Genitive",
                "gloss_tag": "GEN",
                "pos": ["Noun"],
                "affix_type": "suffix",
                "affix": "as",
                "condition": "",
                "priority": 5,
                "notes": "Possessive marker.",
            },
        ],
        "paradigm": {
            "name": "Noun Declension",
            "pos": "Noun",
            "row_labels": ["NOM", "ACC", "GEN"],
            "col_labels": ["SG", "PL"],
            "sample_word": "",
        },
    },
    "Verb Tense & Person": {
        "rules": [
            {
                "name": "Past Tense",
                "gloss_tag": "PST",
                "pos": ["Verb"],
                "affix_type": "prefix",
                "affix": "ta",
                "condition": "",
                "priority": 10,
                "notes": "Past tense prefix.",
            },
            {
                "name": "Future Tense",
                "gloss_tag": "FUT",
                "pos": ["Verb"],
                "affix_type": "prefix",
                "affix": "sa",
                "condition": "",
                "priority": 10,
                "notes": "Future tense prefix.",
            },
            {
                "name": "1SG Subject",
                "gloss_tag": "1SG",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "o",
                "condition": "",
                "priority": 5,
                "notes": "First person singular.",
            },
            {
                "name": "2SG Subject",
                "gloss_tag": "2SG",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "i",
                "condition": "",
                "priority": 5,
                "notes": "Second person singular.",
            },
            {
                "name": "3SG Subject",
                "gloss_tag": "3SG",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "a",
                "condition": "",
                "priority": 5,
                "notes": "Third person singular.",
            },
            {
                "name": "1PL Subject",
                "gloss_tag": "1PL",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "om",
                "condition": "",
                "priority": 5,
                "notes": "First person plural.",
            },
        ],
        "paradigm": {
            "name": "Verb Conjugation",
            "pos": "Verb",
            "row_labels": ["1SG", "2SG", "3SG", "1PL"],
            "col_labels": ["PRS", "PST", "FUT"],
            "sample_word": "",
        },
    },
    "Verb Conjugation Classes (-are / -ere / -ire)": {
        "rules": [
            {
                "name": "1SG (-are verbs)",
                "gloss_tag": "1SG",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "o",
                "stem_strip": "are",
                "condition": "ends_with:are",
                "priority": 10,
                "notes": "First person singular for -are class verbs (e.g., amare → amo).",
            },
            {
                "name": "2SG (-are verbs)",
                "gloss_tag": "2SG",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "as",
                "stem_strip": "are",
                "condition": "ends_with:are",
                "priority": 10,
                "notes": "Second person singular for -are class verbs (e.g., amare → amas).",
            },
            {
                "name": "3SG (-are verbs)",
                "gloss_tag": "3SG",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "a",
                "stem_strip": "are",
                "condition": "ends_with:are",
                "priority": 10,
                "notes": "Third person singular for -are class verbs (e.g., amare → ama).",
            },
            {
                "name": "1SG (-ere verbs)",
                "gloss_tag": "1SG",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "o",
                "stem_strip": "ere",
                "condition": "ends_with:ere",
                "priority": 10,
                "notes": "First person singular for -ere class verbs (e.g., videre → vido).",
            },
            {
                "name": "2SG (-ere verbs)",
                "gloss_tag": "2SG",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "es",
                "stem_strip": "ere",
                "condition": "ends_with:ere",
                "priority": 10,
                "notes": "Second person singular for -ere class verbs (e.g., videre → vides).",
            },
            {
                "name": "3SG (-ere verbs)",
                "gloss_tag": "3SG",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "e",
                "stem_strip": "ere",
                "condition": "ends_with:ere",
                "priority": 10,
                "notes": "Third person singular for -ere class verbs (e.g., videre → vide).",
            },
            {
                "name": "1SG (-ire verbs)",
                "gloss_tag": "1SG",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "o",
                "stem_strip": "ire",
                "condition": "ends_with:ire",
                "priority": 10,
                "notes": "First person singular for -ire class verbs (e.g., dormire → dormo).",
            },
            {
                "name": "2SG (-ire verbs)",
                "gloss_tag": "2SG",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "is",
                "stem_strip": "ire",
                "condition": "ends_with:ire",
                "priority": 10,
                "notes": "Second person singular for -ire class verbs (e.g., dormire → dormis).",
            },
            {
                "name": "3SG (-ire verbs)",
                "gloss_tag": "3SG",
                "pos": ["Verb"],
                "affix_type": "suffix",
                "affix": "i",
                "stem_strip": "ire",
                "condition": "ends_with:ire",
                "priority": 10,
                "notes": "Third person singular for -ire class verbs (e.g., dormire → dormi).",
            },
        ],
        "paradigm": {
            "name": "Verb Conjugation (-are / -ere / -ire)",
            "pos": "Verb",
            "row_labels": ["1SG", "2SG", "3SG"],
            "col_labels": ["-are", "-ere", "-ire"],
            "sample_word": "",
        },
    },
}

DEFAULT_CAPITALIZATION_RULES = {
    "case_mode": "normal",
    "capitalize_sentence_start": True,
    "capitalize_pos": [],
    "capitalize_tags": [],
    "capitalize_custom_fields": {},
    "capitalize_first_person": False,
    "preserve_source_proper_caps": True,
    "capitalize_whole_digraph": False
}


def normalize_capitalization_rules(raw: dict | None) -> dict:
    cfg = dict(DEFAULT_CAPITALIZATION_RULES)
    if not isinstance(raw, dict):
        return cfg

    mode = str(raw.get("case_mode", "normal")).strip().lower()
    cfg["case_mode"] = mode if mode in ("normal", "all_lower", "all_upper", "title_case") else "normal"
    cfg["capitalize_sentence_start"] = bool(raw.get("capitalize_sentence_start", True))
    cfg["capitalize_first_person"] = bool(raw.get("capitalize_first_person", False))
    cfg["preserve_source_proper_caps"] = bool(raw.get("preserve_source_proper_caps", True))
    cfg["capitalize_whole_digraph"] = bool(raw.get("capitalize_whole_digraph", False))

    pos_raw = raw.get("capitalize_pos", [])
    if isinstance(pos_raw, str):
        cfg["capitalize_pos"] = [p.strip() for p in pos_raw.split(",") if p.strip()]
    elif isinstance(pos_raw, list):
        cfg["capitalize_pos"] = [str(p).strip() for p in pos_raw if str(p).strip()]

    tags_raw = raw.get("capitalize_tags", [])
    if isinstance(tags_raw, str):
        cfg["capitalize_tags"] = [t.strip() for t in tags_raw.split(",") if t.strip()]
    elif isinstance(tags_raw, list):
        cfg["capitalize_tags"] = [str(t).strip() for t in tags_raw if str(t).strip()]

    cf_raw = raw.get("capitalize_custom_fields", {})
    if isinstance(cf_raw, dict):
        cfg["capitalize_custom_fields"] = {
            str(k).strip(): str(v).strip() for k, v in cf_raw.items() if str(k).strip() and str(v).strip()
        }

    return cfg


DEFAULT_PASS_THROUGH_SETTINGS = {
    "auto_proper_names": True,
    "words": []
}


def normalize_pass_through_settings(raw: dict | None) -> dict:
    cfg = {"auto_proper_names": True, "words": []}
    if not isinstance(raw, dict):
        return cfg

    cfg["auto_proper_names"] = bool(raw.get("auto_proper_names", True))
    words_raw = raw.get("words", [])

    if isinstance(words_raw, str):
        words_raw = [w.strip() for w in words_raw.split(",") if w.strip()]

    if isinstance(words_raw, list):
        seen: set[str] = set()
        clean: list[str] = []
        for w in words_raw:
            s = str(w).strip()
            if s and s.lower() not in seen:
                seen.add(s.lower())
                clean.append(s)

        cfg["words"] = clean

    return cfg


def normalize_gloss_tag(tag: str) -> str:
    return (tag or "").strip().upper()


GLOSS_TAG_ALIASES: dict[str, tuple[str, ...]] = {
    "GEN": ("POSS", "POS", "GENITIVE", "POSSESSIVE"),
    "POSS": ("GEN", "POS", "POSSESSIVE", "GENITIVE"),
    "PST": ("PAST",),
    "PAST": ("PST",),
    "PRS": ("PRES", "PRESENT"),
    "PRES": ("PRS", "PRESENT"),
    "FUT": ("FUTURE",),
    "FUTURE": ("FUT",),
    "PL": ("PLURAL",),
    "PLURAL": ("PL",),
    "SG": ("SING", "SINGULAR"),
    "SING": ("SG", "SINGULAR"),
    "PROG": ("CONT", "IMPF", "PROGRESSIVE", "PTCP", "PART", "PRS.PTCP"),
    "CONT": ("PROG", "IMPF"),
    "PERF": ("PRF", "PERFECT"),
    "PRF": ("PERF",),
    "PASS": ("PASSIVE", "PSV"),
    "PASSIVE": ("PASS", "PSV"),
    "NEG": ("NEGATIVE",),
    "NOM": ("NOMINATIVE",),
    "ACC": ("ACCUSATIVE",),
    "DAT": ("DATIVE",),
    "COMP": ("COMPARATIVE",),
    "SUP": ("SUPERLATIVE",),
    "1SG": ("1", "1P", "1ST"),
    "2SG": ("2", "2P", "2ND"),
    "3SG": ("3", "3P", "3RD"),
    "1PL": ("1", "1P", "1ST"),
    "2PL": ("2", "2P", "2ND"),
    "3PL": ("3", "3P", "3RD"),
}


def gloss_tag_variants(tag: str) -> list[str]:
    norm = normalize_gloss_tag(tag)
    if not norm:
        return []

    out = [norm]
    for alias in GLOSS_TAG_ALIASES.get(norm, ()):
        if alias not in out:
            out.append(alias)

    return out


def _parse_circumfix(affix: str) -> tuple[str, str]:
    raw = (affix or "").strip()

    if "..." in raw:
        pre, suf = raw.split("...", 1)

    elif "/" in raw:
        pre, suf = raw.split("/", 1)

    elif "-" in raw:
        parts = [p for p in raw.split("-") if p]
        pre = parts[0] if parts else ""
        suf = parts[-1] if len(parts) > 1 else ""

    else:
        pre, suf = raw, ""

    return pre.strip("- "), suf.strip("- ")


def _clean_affix_text(affix: str) -> str:
    return (affix or "").strip().strip("-")


def check_phonological_condition(stem: str, condition: str) -> bool:
    """
    Supported formats:
      - ends_with:a,e,i,o,u
      - ends_with_not:a,e,i,o,u
      - starts_with:p,t,k
      - starts_with_not:p,t,k
      - contains:sh,ch
      - regex:<pattern>
    """

    cond = (condition or "").strip()
    if not cond:
        return True

    lower_stem = (stem or "").lower()
    clauses = [c.strip() for c in cond.split(";") if c.strip()]

    for clause in clauses:
        if ":" not in clause:
            try:
                if not re.search(clause, lower_stem, re.IGNORECASE):
                    return False
            except re.error:
                return False
            continue

        op, arg = clause.split(":", 1)
        op = op.strip().lower()
        arg = arg.strip()
        items = [x.strip().lower() for x in arg.split(",") if x.strip()]

        if op == "ends_with":
            if not any(lower_stem.endswith(x) for x in items):
                return False

        elif op in ("ends_with_not", "not_ends_with"):
            if any(lower_stem.endswith(x) for x in items):
                return False

        elif op == "starts_with":
            if not any(lower_stem.startswith(x) for x in items):
                return False

        elif op in ("starts_with_not", "not_starts_with"):
            if any(lower_stem.startswith(x) for x in items):
                return False

        elif op == "contains":
            if not any(x in lower_stem for x in items):
                return False

        elif op in ("contains_not", "not_contains"):
            if any(x in lower_stem for x in items):
                return False

        elif op == "regex":
            try:
                if not re.search(arg, stem, re.IGNORECASE):
                    return False
            except re.error:
                return False

    return True


def _apply_stem_strip(stem: str, stem_strip: str, affix_type: str) -> str:
    strip_spec = (stem_strip or "").strip()
    if not strip_spec:
        return stem

    if strip_spec.isdigit():
        n = int(strip_spec)
        if n <= 0 or n >= len(stem):
            return stem

        return stem[n:] if affix_type == "prefix" else stem[:-n]

    clean_lit = strip_spec.strip("-")
    if not clean_lit:
        return stem

    if affix_type == "prefix" and stem.lower().startswith(clean_lit.lower()):
        return stem[len(clean_lit) :]

    if stem.lower().endswith(clean_lit.lower()):
        return stem[: -len(clean_lit)]

    return stem


def _find_infix_index(stem: str, anchor: str) -> int:
    matches = list(VOWELS_RE.finditer(stem))

    if anchor == "before_first_vowel" and matches:
        return matches[0].start()

    if anchor == "after_first_vowel" and matches:
        return matches[0].end()

    if anchor == "before_last_vowel" and matches:
        return matches[-1].start()

    if anchor == "after_first_char" and len(stem) >= 1:
        return 1

    return 1 if len(stem) >= 1 else 0


def apply_morphology_rule(stem: str, rule: dict, morpheme_stem: str | None = None) -> tuple[str, str]:
    base = stem or ""
    morph_base = morpheme_stem if morpheme_stem is not None else base
    affix_type = (rule.get("affix_type") or "suffix").lower()
    raw_affix = rule.get("affix") or ""
    stem_strip = rule.get("stem_strip") or ""

    stripped_base = _apply_stem_strip(base, stem_strip, affix_type)
    if stripped_base != base and morph_base == base:
        morph_base = stripped_base

    if affix_type == "prefix":
        aff = _clean_affix_text(raw_affix)
        if not aff:
            return stripped_base, morph_base

        return f"{aff}{stripped_base}", f"{aff}-{morph_base}"

    if affix_type == "suffix":
        aff = _clean_affix_text(raw_affix)
        if not aff:
            return stripped_base, morph_base

        return f"{stripped_base}{aff}", f"{morph_base}-{aff}"

    if affix_type == "circumfix":
        pre, suf = _parse_circumfix(raw_affix)
        surface = f"{pre}{stripped_base}{suf}"
        parts = []

        if pre:
            parts.append(pre)
        parts.append(morph_base)

        if suf:
            parts.append(suf)

        return surface, "-".join(parts)

    if affix_type == "infix":
        aff = _clean_affix_text(raw_affix).strip("<>")

        if not aff:
            return stripped_base, morph_base

        anchor = rule.get("infix_anchor") or "after_first_vowel"
        idx = _find_infix_index(stripped_base, anchor)
        surface = stripped_base[:idx] + aff + stripped_base[idx:]
        morph = f"{stripped_base[:idx]}<{aff}>{stripped_base[idx:]}"

        return surface, morph

    if affix_type == "replace":
        arrow = "→" if "→" in raw_affix else ("->" if "->" in raw_affix else ">")

        if arrow in raw_affix:
            src, dst = raw_affix.split(arrow, 1)
            src = src.strip()
            dst = dst.strip()
            if src:
                try:
                    surface = re.sub(src, dst, stripped_base)
                    return surface, surface
                except re.error:
                    surface = stripped_base.replace(src, dst)
                    return surface, surface

        return stripped_base, morph_base

    return stripped_base, morph_base


def format_abstract_rule(rule: dict) -> str:
    affix_type = (rule.get("affix_type") or "suffix").lower()
    raw_affix = rule.get("affix") or ""
    stem_strip = (rule.get("stem_strip") or "").strip().strip("-")

    if affix_type == "prefix":
        aff = _clean_affix_text(raw_affix)
        out = f"{aff}-" if aff else "∅"
        return f"{stem_strip}- → {out}" if (stem_strip and not stem_strip.isdigit()) else out

    if affix_type == "suffix":
        aff = _clean_affix_text(raw_affix)
        out = f"-{aff}" if aff else "∅"
        return f"-{stem_strip} → {out}" if (stem_strip and not stem_strip.isdigit()) else out

    if affix_type == "circumfix":
        pre, suf = _parse_circumfix(raw_affix)
        return f"{pre}-…-{suf}" if (pre or suf) else "∅"

    if affix_type == "infix":
        aff = _clean_affix_text(raw_affix).strip("<>")
        return f"<{aff}>" if aff else "∅"

    if affix_type == "replace":
        return raw_affix.strip() or "∅"

    return raw_affix.strip() or "∅"


class MorphologyService:
    def __init__(self, project_dir=None):
        self.project_dir: Path | None = Path(project_dir) if project_dir else None
        self.rules: list[dict] = []
        self.paradigms: list[dict] = []
        self.capitalization: dict = normalize_capitalization_rules(None)
        self.pass_through: dict = normalize_pass_through_settings(None)

        if self.project_dir:
            self.load(self.project_dir)

    @property
    def storage_file(self) -> Path | None:
        return (self.project_dir / "morphology.json") if self.project_dir else None

    def load(self, project_dir=None) -> dict:
        if project_dir is not None:
            self.project_dir = Path(project_dir)

        self.rules = []
        self.paradigms = []
        self.capitalization = normalize_capitalization_rules(None)
        self.pass_through = normalize_pass_through_settings(None)

        if self.storage_file and self.storage_file.exists():
            try:
                raw = json.loads(self.storage_file.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self.rules = [self._normalize_rule(r) for r in raw.get("rules", []) if isinstance(r, dict)]
                    self.paradigms = [
                        self._normalize_paradigm(p) for p in raw.get("paradigms", []) if isinstance(p, dict)
                    ]
                    self.capitalization = normalize_capitalization_rules(raw.get("capitalization"))
                    self.pass_through = normalize_pass_through_settings(raw.get("pass_through"))
            except (OSError, json.JSONDecodeError):
                self.rules = []
                self.paradigms = []
                self.capitalization = normalize_capitalization_rules(None)
                self.pass_through = normalize_pass_through_settings(None)

        return self.serialize()

    def serialize(self) -> dict:
        return {
            "rules": [self._normalize_rule(r) for r in self.rules],
            "paradigms": [self._normalize_paradigm(p) for p in self.paradigms],
            "capitalization": normalize_capitalization_rules(self.capitalization),
            "pass_through": normalize_pass_through_settings(self.pass_through),
        }

    def set_data(self, data: dict, persist: bool = True):
        data = data if isinstance(data, dict) else {}

        self.rules = [self._normalize_rule(r) for r in data.get("rules", []) if isinstance(r, dict)]
        self.paradigms = [self._normalize_paradigm(p) for p in data.get("paradigms", []) if isinstance(p, dict)]
        self.capitalization = normalize_capitalization_rules(data.get("capitalization"))
        self.pass_through = normalize_pass_through_settings(data.get("pass_through"))

        if persist:
            self.save()

    def get_capitalization_rules(self) -> dict:
        return normalize_capitalization_rules(self.capitalization)

    def set_capitalization_rules(self, rules: dict, persist: bool = True) -> dict:
        self.capitalization = normalize_capitalization_rules(rules)

        if persist:
            self.save()

        return self.get_capitalization_rules()

    def get_pass_through_settings(self) -> dict:
        return normalize_pass_through_settings(self.pass_through)

    def set_pass_through_settings(
            self, words: list[str] | None = None, auto_proper_names: bool | None = None, persist: bool = True
    ) -> dict:
        current = self.get_pass_through_settings()

        if words is not None:
            current["words"] = words

        if auto_proper_names is not None:
            current["auto_proper_names"] = bool(auto_proper_names)

        self.pass_through = normalize_pass_through_settings(current)

        if persist:
            self.save()

        return self.get_pass_through_settings()

    def add_pass_through_word(self, word: str, persist: bool = True) -> bool:
        clean = (word or "").strip()
        if not clean:
            return False

        cfg = self.get_pass_through_settings()
        if any(w.lower() == clean.lower() for w in cfg["words"]):
            return False

        cfg["words"].append(clean)

        self.pass_through = normalize_pass_through_settings(cfg)

        if persist:
            self.save()

        return True

    def remove_pass_through_word(self, word: str, persist: bool = True) -> bool:
        clean = (word or "").strip().lower()
        cfg = self.get_pass_through_settings()
        new_words = [w for w in cfg["words"] if w.lower() != clean]

        if len(new_words) == len(cfg["words"]):
            return False

        cfg["words"] = new_words
        self.pass_through = normalize_pass_through_settings(cfg)

        if persist:
            self.save()

        return True

    def save(self):
        if not self.storage_file:
            return

        self.storage_file.parent.mkdir(parents=True, exist_ok=True)
        self.storage_file.write_text(json.dumps(self.serialize(), indent=4), encoding="utf-8")

    @staticmethod
    def _normalize_rule(raw: dict) -> dict:
        pos_raw = raw.get("pos", [])
        if isinstance(pos_raw, str):
            pos_list = [p.strip() for p in pos_raw.split(",") if p.strip()]
        elif isinstance(pos_raw, list):
            pos_list = [str(p).strip() for p in pos_raw if str(p).strip()]
        else:
            pos_list = []

        cf_filter = raw.get("custom_field_filter", {})
        if not isinstance(cf_filter, dict):
            cf_filter = {}

        clean_cf = {str(k).strip(): str(v).strip() for k, v in cf_filter.items() if str(k).strip() and str(v).strip()}

        affix_type = str(raw.get("affix_type", "suffix")).strip().lower()
        if affix_type not in AFFIX_TYPES:
            affix_type = "suffix"

        exec_mode = str(raw.get("execution_mode", "series")).strip().lower()
        if exec_mode not in EXECUTION_MODES:
            exec_mode = "series"

        return {
            "id": str(raw.get("id") or uuid.uuid4()),
            "name": str(raw.get("name", "")).strip() or "Untitled Rule",
            "gloss_tag": normalize_gloss_tag(raw.get("gloss_tag", "")),
            "pos": pos_list,
            "custom_field_filter": clean_cf,
            "affix_type": affix_type,
            "affix": str(raw.get("affix", "")).strip(),
            "infix_anchor": str(raw.get("infix_anchor", "after_first_vowel")).strip() or "after_first_vowel",
            "stem_strip": str(raw.get("stem_strip", "")).strip(),
            "condition": str(raw.get("condition", "")).strip(),
            "execution_mode": exec_mode,
            "priority": int(raw.get("priority", 0) or 0),
            "notes": str(raw.get("notes", "")).strip(),
        }

    @staticmethod
    def _normalize_paradigm(raw: dict) -> dict:
        row_labels = [str(x).strip() for x in raw.get("row_labels", []) if str(x).strip()] or ["SG", "PL"]
        col_labels = [str(x).strip() for x in raw.get("col_labels", []) if str(x).strip()] or ["Form"]
        raw_grid = raw.get("cell_rule_ids", [])
        grid: list[list[list[str]]] = []

        for r in range(len(row_labels)):
            row_cells = []
            for c in range(len(col_labels)):
                cell = []
                if isinstance(raw_grid, list) and r < len(raw_grid) and isinstance(raw_grid[r], list) and c < len(raw_grid[r]):
                    val = raw_grid[r][c]
                    if isinstance(val, list):
                        cell = [str(rid) for rid in val if rid]
                    elif isinstance(val, str) and val:
                        cell = [val]
                row_cells.append(cell)
            grid.append(row_cells)

        return {
            "id": str(raw.get("id") or uuid.uuid4()),
            "name": str(raw.get("name", "")).strip() or "Untitled Paradigm",
            "pos": str(raw.get("pos", "")).strip(),
            "row_labels": row_labels,
            "col_labels": col_labels,
            "cell_rule_ids": grid,
            "sample_word": str(raw.get("sample_word", "")).strip(),
        }

    # --- Rules CRUD ---

    def get_rules(self) -> list[dict]:
        return [self._normalize_rule(r) for r in self.rules]

    def get_rule_by_id(self, rule_id: str) -> dict | None:
        return next((r for r in self.rules if r["id"] == rule_id), None)

    def add_rule(
            self, name: str, gloss_tag: str, affix_type: str = "suffix", affix: str = "", pos: list[str] | None = None,
            custom_field_filter: dict[str, str] | None = None, infix_anchor: str = "after_first_vowel",
            stem_strip: str = "", condition: str = "", execution_mode: str = "series", priority: int = 0,
            notes: str = ""
    ) -> dict:
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValueError("Rule name cannot be empty.")

        rule = self._normalize_rule(
            {
                "id": str(uuid.uuid4()),
                "name": clean_name,
                "gloss_tag": gloss_tag,
                "pos": pos or [],
                "custom_field_filter": custom_field_filter or {},
                "affix_type": affix_type,
                "affix": affix,
                "infix_anchor": infix_anchor,
                "stem_strip": stem_strip,
                "condition": condition,
                "execution_mode": execution_mode,
                "priority": priority,
                "notes": notes,
            }
        )

        self.rules.append(rule)
        self.save()

        return dict(rule)

    def update_rule(self, rule_id: str, **updates) -> dict:
        existing = self.get_rule_by_id(rule_id)
        if existing is None:
            raise KeyError(f"Rule '{rule_id}' not found.")

        merged = dict(existing)
        merged.update(updates)
        merged["id"] = rule_id

        if not str(merged.get("name", "")).strip():
            raise ValueError("Rule name cannot be empty.")

        normalized = self._normalize_rule(merged)
        idx = self.rules.index(existing)

        self.rules[idx] = normalized
        self.save()

        return dict(normalized)

    def delete_rule(self, rule_id: str) -> bool:
        existing = self.get_rule_by_id(rule_id)
        if existing is None:
            return False

        self.rules.remove(existing)

        for p in self.paradigms:
            for row in p.get("cell_rule_ids", []):
                for cell in row:
                    while rule_id in cell:
                        cell.remove(rule_id)

        self.save()

        return True

    def move_rule(self, rule_id: str, direction: int) -> int:
        idx = next((i for i, r in enumerate(self.rules) if r["id"] == rule_id), -1)
        if idx < 0:
            raise KeyError(f"Rule '{rule_id}' not found.")

        new_idx = idx + direction
        if not (0 <= new_idx < len(self.rules)):
            return idx

        self.rules[idx], self.rules[new_idx] = self.rules[new_idx], self.rules[idx]
        self.save()

        return new_idx

    def reorder_rule(self, from_index: int, to_index: int) -> int:
        n = len(self.rules)
        if not (0 <= from_index < n):
            raise IndexError("Rule index out of range.")

        target = max(0, min(to_index, n - 1))
        if from_index == target:
            return target

        rule = self.rules.pop(from_index)

        self.rules.insert(target, rule)
        self.save()

        return target

    def reorder_rules_by_ids(self, ordered_ids: list[str]):
        by_id = {r["id"]: r for r in self.rules}
        reordered: list[dict] = []
        seen: set[str] = set()

        for rid in ordered_ids:
            if rid in by_id and rid not in seen:
                reordered.append(by_id[rid])
                seen.add(rid)

        for r in self.rules:
            if r["id"] not in seen:
                reordered.append(r)

        self.rules = reordered
        self.save()

    # --- Paradigms CRUD ---

    def get_paradigms(self) -> list[dict]:
        return [self._normalize_paradigm(p) for p in self.paradigms]

    def get_paradigm_by_id(self, paradigm_id: str) -> dict | None:
        return next((p for p in self.paradigms if p["id"] == paradigm_id), None)

    def add_paradigm(
        self, name: str, pos: str = "", row_labels: list[str] | None = None, col_labels: list[str] | None = None,
        cell_rule_ids: list[list[list[str]]] | None = None, sample_word: str = ""
    ) -> dict:
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValueError("Paradigm name cannot be empty.")

        paradigm = self._normalize_paradigm(
            {
                "id": str(uuid.uuid4()),
                "name": clean_name,
                "pos": pos,
                "row_labels": row_labels or ["SG", "PL"],
                "col_labels": col_labels or ["NOM", "ACC"],
                "cell_rule_ids": cell_rule_ids or [],
                "sample_word": sample_word,
            }
        )

        self.paradigms.append(paradigm)
        self.save()

        return dict(paradigm)

    def update_paradigm(self, paradigm_id: str, **updates) -> dict:
        existing = self.get_paradigm_by_id(paradigm_id)
        if existing is None:
            raise KeyError(f"Paradigm '{paradigm_id}' not found.")

        merged = dict(existing)
        merged.update(updates)
        merged["id"] = paradigm_id

        if not str(merged.get("name", "")).strip():
            raise ValueError("Paradigm name cannot be empty.")

        normalized = self._normalize_paradigm(merged)
        idx = self.paradigms.index(existing)

        self.paradigms[idx] = normalized
        self.save()

        return dict(normalized)

    def delete_paradigm(self, paradigm_id: str) -> bool:
        existing = self.get_paradigm_by_id(paradigm_id)
        if existing is None:
            return False

        self.paradigms.remove(existing)
        self.save()

        return True

    def load_starter_template(self, template_name: str) -> dict:
        tpl = STARTER_MORPHOLOGY_TEMPLATES.get(template_name)
        if not tpl:
            raise KeyError(f"Unknown morphology template: {template_name}")

        created_rules = []
        for r in tpl["rules"]:
            created_rules.append(self.add_rule(**r))

        p_def = tpl["paradigm"]
        row_labels = list(p_def["row_labels"])
        col_labels = list(p_def["col_labels"])
        grid: list[list[list[str]]] = []

        for r_lbl in row_labels:
            row_cells = []
            for c_lbl in col_labels:
                c_strip = c_lbl.strip().lstrip("-").lower()
                r_norm = normalize_gloss_tag(r_lbl)
                class_match = next(
                    (
                        cr["id"]
                        for cr in created_rules
                        if cr["gloss_tag"] == r_norm
                        and (
                            cr.get("stem_strip", "").strip("-").lower() == c_strip
                            or f"ends_with:{c_strip}" in cr.get("condition", "").lower()
                        )
                    ),
                    None,
                )

                if class_match is not None:
                    row_cells.append([class_match])
                    continue

                cell_ids = []
                for tag in (c_lbl, r_lbl):
                    t_norm = normalize_gloss_tag(tag)
                    match = next((cr["id"] for cr in created_rules if cr["gloss_tag"] == t_norm), None)
                    if match and match not in cell_ids:
                        cell_ids.append(match)

                row_cells.append(cell_ids)

            grid.append(row_cells)

        paradigm = self.add_paradigm(
            name=p_def["name"], pos=p_def["pos"], row_labels=row_labels, col_labels=col_labels, cell_rule_ids=grid,
            sample_word=p_def.get("sample_word", "")
        )

        return {"rules": created_rules, "paradigm": paradigm}

    # --- Matching & Inflection ---

    def rule_matches_word(
            self, rule: dict, stem: str, pos: list[str] | str | None = None, word_entry: dict | None = None
    ) -> bool:
        rule_pos = [p.lower() for p in rule.get("pos", []) if p]
        if rule_pos:
            word_pos_list: list[str] = []
            if isinstance(pos, str) and pos.strip():
                word_pos_list = [pos.strip().lower()]
            elif isinstance(pos, list):
                word_pos_list = [str(p).strip().lower() for p in pos if str(p).strip()]
            elif word_entry:
                word_pos_list = [str(p).strip().lower() for p in word_entry.get("pos", []) if str(p).strip()]
            if word_pos_list and not any(wp in rule_pos for wp in word_pos_list):
                return False

        cf_filter = rule.get("custom_field_filter") or {}
        if cf_filter:
            word_cf = (word_entry or {}).get("custom_fields") or {}
            word_cf_lower = {str(k).strip().lower(): str(v).strip().lower() for k, v in word_cf.items()}
            for req_k, req_v in cf_filter.items():
                if word_cf_lower.get(req_k.lower(), "") != req_v.lower():
                    return False

        if not check_phonological_condition(stem, rule.get("condition", "")):
            return False

        return True

    def find_matching_rule_for_tag(
            self, tag: str, stem: str, pos: list[str] | str | None = None, word_entry: dict | None = None
    ) -> dict | None:
        variants = gloss_tag_variants(tag)
        if not variants:
            return None

        for variant in variants:
            candidates = [
                r for r in self.rules if r.get("gloss_tag") == variant and self.rule_matches_word(
                    r, stem, pos=pos, word_entry=word_entry
                )
            ]
            if candidates:
                candidates.sort(
                    key=lambda r: (
                        bool(r.get("custom_field_filter")), bool(r.get("condition")), bool(r.get("pos")),
                        int(r.get("priority", 0))
                    ),
                    reverse=True
                )
                return candidates[0]

        return None

    def _flush_parallel_queue(
            self, surface: str, morphemes: str, parallel_queue: list[dict], applied_rules: list[dict],
            applied_tags: list[str]
    ) -> tuple[str, str]:
        for queued_rule in parallel_queue:
            surface, morphemes = apply_morphology_rule(surface, queued_rule, morpheme_stem=morphemes)
            applied_rules.append(queued_rule)
            if queued_rule.get("gloss_tag"):
                applied_tags.append(queued_rule["gloss_tag"])

        parallel_queue.clear()

        return surface, morphemes

    def apply_rule_pipeline(
            self, stem: str, ordered_rules: list[dict], pos: list[str] | str | None = None,
            word_entry: dict | None = None, check_conditions: bool = True
    ) -> dict:
        surface = stem
        morphemes = stem
        applied_rules: list[dict] = []
        applied_tags: list[str] = []
        parallel_queue: list[dict] = []

        for rule in ordered_rules:
            mode = (rule.get("execution_mode") or "series").lower()
            if mode == "parallel":
                if not check_conditions or self.rule_matches_word(rule, surface, pos=pos, word_entry=word_entry):
                    parallel_queue.append(rule)
            else:
                if parallel_queue:
                    surface, morphemes = self._flush_parallel_queue(
                        surface, morphemes, parallel_queue, applied_rules, applied_tags
                    )
                if not check_conditions or self.rule_matches_word(rule, surface, pos=pos, word_entry=word_entry):
                    surface, morphemes = apply_morphology_rule(surface, rule, morpheme_stem=morphemes)
                    applied_rules.append(rule)
                    if rule.get("gloss_tag"):
                        applied_tags.append(rule["gloss_tag"])

        if parallel_queue:
            surface, morphemes = self._flush_parallel_queue(
                surface, morphemes, parallel_queue, applied_rules, applied_tags
            )

        return {
            "stem": stem,
            "surface": surface,
            "morphemes": morphemes,
            "applied_tags": applied_tags,
            "applied_rules": applied_rules,
        }

    def inflect_word(
        self, stem: str, feature_tags: list[str], pos: list[str] | str | None = None, word_entry: dict | None = None
    ) -> dict:
        clean_tags = [normalize_gloss_tag(t) for t in feature_tags if normalize_gloss_tag(t)]
        if not clean_tags:
            return {
                "stem": stem,
                "surface": stem,
                "morphemes": stem,
                "applied_tags": [],
                "unmatched_tags": [],
                "applied_rules": [],
            }

        pending_tags: list[str] = list(clean_tags)
        pending_set: set[str] = set(pending_tags)

        alias_to_req: dict[str, str] = {}
        for t in pending_tags:
            alias_to_req[t] = t
            for al in GLOSS_TAG_ALIASES.get(t, ()):
                alias_to_req.setdefault(al, t)

        combo_tags: dict[str, set[str]] = {}
        if len(pending_tags) > 1:
            combo_tags[".".join(pending_tags)] = set(pending_tags)
            combo_tags[".".join(reversed(pending_tags))] = set(pending_tags)

        surface = stem
        morphemes = stem
        applied_rules: list[dict] = []
        applied_tags: list[str] = []
        parallel_queue: list[dict] = []

        for idx, rule in enumerate(self.rules):
            if not pending_set:
                break

            r_tag = rule.get("gloss_tag", "")
            if not r_tag:
                continue

            if r_tag in combo_tags and combo_tags[r_tag].issubset(pending_set):
                tags_covered = combo_tags[r_tag]
            elif r_tag in pending_set:
                tags_covered = {r_tag}
            elif r_tag in alias_to_req and alias_to_req[r_tag] in pending_set:
                req_tag = alias_to_req[r_tag]
                has_exact = any(
                    other.get("gloss_tag") == req_tag and self.rule_matches_word(
                        other, surface, pos=pos, word_entry=word_entry
                    ) for other in self.rules
                )
                if has_exact:
                    continue

                tags_covered = {req_tag}
            else:
                continue

            mode = (rule.get("execution_mode") or "series").lower()

            if mode == "series" and parallel_queue:
                surface, morphemes = self._flush_parallel_queue(
                    surface, morphemes, parallel_queue, applied_rules, applied_tags
                )

            if not self.rule_matches_word(rule, surface, pos=pos, word_entry=word_entry):
                continue

            curr_prio = int(rule.get("priority", 0))
            has_higher_prio_later = any(
                later.get("gloss_tag") == r_tag and int(
                    later.get("priority", 0)
                ) > curr_prio and self.rule_matches_word(
                    later, surface, pos=pos, word_entry=word_entry
                ) for later in self.rules[idx + 1 :]
            )

            if has_higher_prio_later:
                continue

            pending_set -= tags_covered
            if mode == "parallel":
                parallel_queue.append(rule)
            else:
                surface, morphemes = apply_morphology_rule(surface, rule, morpheme_stem=morphemes)
                applied_rules.append(rule)
                applied_tags.append(r_tag)

        if parallel_queue:
            surface, morphemes = self._flush_parallel_queue(
                surface, morphemes, parallel_queue, applied_rules, applied_tags
            )

        unmatched_tags = [t for t in clean_tags if t in pending_set]

        return {
            "stem": stem,
            "surface": surface,
            "morphemes": morphemes,
            "applied_tags": applied_tags,
            "unmatched_tags": unmatched_tags,
            "applied_rules": applied_rules,
        }

    # --- Reverse Morphological Analysis (for Conlang -> English) ---

    def _reverse_rule_candidates(self, surface: str, rule: dict) -> list[str]:
        affix_type = (rule.get("affix_type") or "suffix").lower()
        raw_affix = rule.get("affix") or ""
        stem_strip = (rule.get("stem_strip") or "").strip()
        restore_lit = "" if stem_strip.isdigit() else stem_strip.strip("-")

        candidates: list[str] = []
        lower = surface.lower()

        if affix_type == "prefix":
            aff = _clean_affix_text(raw_affix).lower()
            if aff and lower.startswith(aff) and len(surface) > len(aff):
                base = surface[len(aff) :]
                candidates.append(base)
                if restore_lit:
                    candidates.append(restore_lit + base)

        elif affix_type == "suffix":
            aff = _clean_affix_text(raw_affix).lower()
            if aff and lower.endswith(aff) and len(surface) > len(aff):
                base = surface[: -len(aff)]
                candidates.append(base)
                if restore_lit:
                    candidates.append(base + restore_lit)

            elif not aff and restore_lit:
                candidates.append(surface + restore_lit)

        elif affix_type == "circumfix":
            pre, suf = _parse_circumfix(raw_affix)
            pre_l, suf_l = pre.lower(), suf.lower()

            if (
                    (not pre_l or lower.startswith(pre_l)) and (
                    not suf_l or lower.endswith(suf_l)
            ) and len(surface) > len(pre_l) + len(suf_l)
            ):
                start = len(pre_l)
                end = len(surface) - len(suf_l) if suf_l else len(surface)
                base = surface[start:end]
                if base:
                    candidates.append(base)
                    if restore_lit:
                        candidates.append(base + restore_lit)

        elif affix_type == "infix":
            aff = _clean_affix_text(raw_affix).strip("<>").lower()
            if aff:
                pos = lower.find(aff)
                while pos != -1:
                    base = surface[:pos] + surface[pos + len(aff) :]
                    if base:
                        candidates.append(base)

                    pos = lower.find(aff, pos + 1)

        return candidates

    def analyze_conlang_word(self, surface: str, dictionary_entries: list[dict], max_depth: int = 2) -> list[dict]:
        clean = (surface or "").strip()
        if not clean:
            return []

        by_lower: dict[str, list[dict]] = {}
        for entry in dictionary_entries:
            key = str(entry.get("conlang", "")).strip().lower()
            if key:
                by_lower.setdefault(key, []).append(entry)

        results: list[dict] = []
        seen_keys: set[tuple[str, tuple[str, ...]]] = set()

        for entry in by_lower.get(clean.lower(), []):
            k = (entry["id"], ())
            if k not in seen_keys:
                seen_keys.add(k)
                results.append(
                    {
                        "entry": entry,
                        "tags": [],
                        "morphemes": entry["conlang"],
                        "applied_rules": [],
                    }
                )

        if results:
            return results

        frontier: list[tuple[str, list[dict]]] = [(clean, [])]
        visited_forms: set[tuple[str, int]] = {(clean.lower(), 0)}

        for depth in range(1, max_depth + 1):
            next_frontier: list[tuple[str, list[dict]]] = []

            for curr_form, rev_rules in frontier:
                for rule in self.rules:
                    if rule in rev_rules:
                        continue

                    for cand_stem in self._reverse_rule_candidates(curr_form, rule):
                        forward_rules = [rule] + rev_rules

                        for entry in by_lower.get(cand_stem.lower(), []):
                            rule_order_map = {r["id"]: i for i, r in enumerate(self.rules)}
                            ordered_forward = sorted(forward_rules, key=lambda r: rule_order_map.get(r["id"], 0))
                            pipe_res = self.apply_rule_pipeline(
                                entry["conlang"], ordered_forward, word_entry=entry, check_conditions=True
                            )

                            if (
                                    len(
                                        pipe_res["applied_rules"]
                                    ) == len(ordered_forward) and pipe_res["surface"].lower() == clean.lower()
                            ):
                                tags = [r["gloss_tag"] for r in ordered_forward if r.get("gloss_tag")]
                                sig = (entry["id"], tuple(tags))

                                if sig not in seen_keys:
                                    seen_keys.add(sig)
                                    results.append(
                                        {
                                            "entry": entry,
                                            "tags": tags,
                                            "morphemes": pipe_res["morphemes"],
                                            "applied_rules": ordered_forward,
                                        }
                                    )

                        state = (cand_stem.lower(), depth)
                        if depth < max_depth and state not in visited_forms:
                            visited_forms.add(state)
                            next_frontier.append((cand_stem, forward_rules))

            frontier = next_frontier

            if results:
                break

        return results

    # --- Paradigm Table Generation (for Notes) ---

    @staticmethod
    def _rule_matches_class_label(rule: dict, label: str) -> bool:
        raw = (label or "").strip()
        if not raw:
            return False

        stripped = raw.lstrip("-").strip().lower()
        if not stripped:
            return False

        stem_strip = (rule.get("stem_strip") or "").strip().lstrip("-").lower()
        if stem_strip and stem_strip == stripped:
            return True

        cond = (rule.get("condition") or "").lower()
        for clause in cond.split(";"):
            clause = clause.strip()
            if clause.startswith("ends_with:"):
                vals = [v.strip() for v in clause.split(":", 1)[1].split(",") if v.strip()]
                if stripped in vals:
                    return True

        cf = rule.get("custom_field_filter") or {}

        if any(str(v).strip().lower() == raw.lower() for v in cf.values()):
            return True

        if raw.lower() in (rule.get("name") or "").lower() and raw.startswith("-"):
            return True

        return False

    def _auto_match_abstract_cell_rules(self, r_label: str, c_label: str, pos_filter: list[str] | None) -> str:
        pos_low = {p.lower() for p in (pos_filter or []) if p}

        def _pos_ok(rule: dict) -> bool:
            rpos = [p.lower() for p in rule.get("pos", []) if p]
            return not pos_low or not rpos or any(p in pos_low for p in rpos)

        eligible = [r for r in self.rules if _pos_ok(r)]

        r_norm = normalize_gloss_tag(r_label)
        c_norm = normalize_gloss_tag(c_label)
        for combo in (f"{r_norm}.{c_norm}", f"{c_norm}.{r_norm}"):
            combo_matches = [r for r in eligible if r.get("gloss_tag") == combo]
            if combo_matches:
                return " / ".join(format_abstract_rule(r) for r in combo_matches)

        def _rules_for_tag(tag_label: str) -> list[dict]:
            for var in gloss_tag_variants(tag_label):
                hits = [r for r in eligible if r.get("gloss_tag") == var]
                if hits:
                    return hits

            return []

        r_tag_rules = _rules_for_tag(r_label)
        c_tag_rules = _rules_for_tag(c_label)

        if r_tag_rules and not c_tag_rules:
            class_hits = [r for r in r_tag_rules if self._rule_matches_class_label(r, c_label)]
            if class_hits:
                return " / ".join(format_abstract_rule(r) for r in class_hits)

            if c_label.strip().startswith("-"):
                return "—"

            return " / ".join(format_abstract_rule(r) for r in r_tag_rules)

        if c_tag_rules and not r_tag_rules:
            class_hits = [r for r in c_tag_rules if self._rule_matches_class_label(r, r_label)]
            if class_hits:
                return " / ".join(format_abstract_rule(r) for r in class_hits)

            if r_label.strip().startswith("-"):
                return "—"

            return " / ".join(format_abstract_rule(r) for r in c_tag_rules)

        if r_tag_rules and c_tag_rules:
            r_first_idx = min(self.rules.index(r) for r in r_tag_rules)
            c_first_idx = min(self.rules.index(r) for r in c_tag_rules)
            groups = [r_tag_rules, c_tag_rules] if r_first_idx <= c_first_idx else [c_tag_rules, r_tag_rules]
            parts = []

            for grp in groups:
                formatted = " / ".join(dict.fromkeys(format_abstract_rule(r) for r in grp))
                if formatted:
                    parts.append(formatted)

            return " + ".join(parts) if parts else "—"

        return "—"

    def generate_paradigm_table(
            self, paradigm_id: str, sample_stem: str | None = None, include_ipa: bool = False, alphabet_service=None,
            word_entry: dict | None = None,
    ) -> dict:
        paradigm = self.get_paradigm_by_id(paradigm_id)
        if paradigm is None:
            raise KeyError(f"Paradigm '{paradigm_id}' not found.")

        raw_stem = (sample_stem if sample_stem is not None else paradigm.get("sample_word", "")).strip()
        row_labels = list(paradigm["row_labels"])
        col_labels = list(paradigm["col_labels"])
        cell_rule_ids = paradigm["cell_rule_ids"]
        pos_filter = [paradigm["pos"]] if paradigm.get("pos") else None

        col_stems: list[str] = []
        if raw_stem:
            split_stems = [s.strip() for s in raw_stem.split(",") if s.strip()]
            if len(split_stems) == len(col_labels):
                col_stems = split_stems
            else:
                col_stems = [raw_stem] * len(col_labels)

        rule_order_map = {r["id"]: i for i, r in enumerate(self.rules)}

        data: list[list[str]] = []
        for r_idx, r_label in enumerate(row_labels):
            row_vals: list[str] = []
            for c_idx, c_label in enumerate(col_labels):
                rids = cell_rule_ids[r_idx][c_idx]
                explicit_rules = [self.get_rule_by_id(rid) for rid in rids]
                explicit_rules = [r for r in explicit_rules if r is not None]
                ordered_explicit = sorted(explicit_rules, key=lambda r: rule_order_map.get(r["id"], 0))

                stem = col_stems[c_idx].lower() if col_stems else ""

                if stem:
                    if ordered_explicit:
                        pipe_res = self.apply_rule_pipeline(
                            stem, ordered_explicit, pos=pos_filter, word_entry=word_entry, check_conditions=False
                        )

                        surface = pipe_res["surface"]
                    else:
                        res = self.inflect_word(
                            stem, [r_label, c_label], pos=pos_filter, word_entry=word_entry
                        )

                        surface = res["surface"]

                    cell_txt = surface

                    if include_ipa and alphabet_service is not None:
                        ipa = alphabet_service.word_to_ipa(surface)
                        if ipa:
                            cell_txt = f"{surface} /{ipa}/"

                    row_vals.append(cell_txt)

                else:
                    if ordered_explicit:
                        cell_txt = " + ".join(format_abstract_rule(r) for r in ordered_explicit)
                    else:
                        cell_txt = self._auto_match_abstract_cell_rules(r_label, c_label, pos_filter)

                    row_vals.append(cell_txt)

            data.append(row_vals)

        return {
            "name": paradigm["name"],
            "data": data,
            "row_headers": row_labels,
            "col_headers": col_labels,
        }
