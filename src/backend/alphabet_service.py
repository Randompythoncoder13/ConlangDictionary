"""UI-agnostic custom alphabet management and letter-to-IPA translation."""

import json
from pathlib import Path

DEFAULT_ALPHABET = [
    "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m",
    "n", "o", "p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z",
]


class AlphabetService:
    """Manages a project's custom alphabet ordering and letter <-> IPA mappings."""

    def __init__(self, project_dir=None):
        self.project_dir: Path | None = Path(project_dir) if project_dir else None
        self.entries: list[dict[str, str]] = []
        self.letter_to_ipa: dict[str, str] = {}
        self.ipa_to_letter: dict[str, str] = {}
        if self.project_dir:
            self.load(self.project_dir)

    @property
    def alphabet_file(self) -> Path | None:
        return (self.project_dir / "alphabet.json") if self.project_dir else None

    def load(self, project_dir=None) -> list[dict[str, str]]:
        if project_dir is not None:
            self.project_dir = Path(project_dir)

        self.entries = []
        if self.alphabet_file and self.alphabet_file.exists():
            try:
                with open(self.alphabet_file, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                if isinstance(raw, list):
                    for item in raw:
                        if isinstance(item, dict) and "letter" in item:
                            self.entries.append(
                                {
                                    "letter": str(item["letter"]).strip().lower(),
                                    "ipa": str(item.get("ipa", "")).strip(),
                                }
                            )
            except (OSError, json.JSONDecodeError):
                self.entries = []

        self._rebuild_maps()
        return self.get_entries()

    def save(self):
        if not self.alphabet_file:
            return
        self.alphabet_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.alphabet_file, "w", encoding="utf-8") as f:
            json.dump(self.entries, f, indent=4)

    def _rebuild_maps(self):
        self.letter_to_ipa = {}
        self.ipa_to_letter = {}
        for entry in self.entries:
            self.letter_to_ipa[entry["letter"]] = entry["ipa"]
            if entry["ipa"]:
                self.ipa_to_letter[entry["ipa"]] = entry["letter"]

    def get_entries(self) -> list[dict[str, str]]:
        return [dict(e) for e in self.entries]

    def get_sort_alphabet(self) -> list[str]:
        if self.entries:
            return [e["letter"] for e in self.entries]
        return list(DEFAULT_ALPHABET)

    def add_letter(self, letter: str, ipa: str = "") -> dict[str, str]:
        clean_letter = letter.strip().lower()
        clean_ipa = ipa.strip()

        if not clean_letter or len(clean_letter) > 6:
            raise ValueError("Please enter a letter or digraph (1 to 6 characters).")
        if any(e["letter"] == clean_letter for e in self.entries):
            raise ValueError("You can't have two blocks with the same letter.")

        entry = {"letter": clean_letter, "ipa": clean_ipa}
        self.entries.append(entry)
        self._rebuild_maps()
        self.save()
        return dict(entry)

    def edit_letter(self, index: int, new_letter: str, new_ipa: str) -> dict[str, str]:
        if not (0 <= index < len(self.entries)):
            raise IndexError("Alphabet index out of range.")

        clean_letter = new_letter.strip().lower()
        clean_ipa = new_ipa.strip()

        if not clean_letter or len(clean_letter) > 6:
            raise ValueError("Please enter a letter or digraph (1 to 6 characters).")
        if any(i != index and e["letter"] == clean_letter for i, e in enumerate(self.entries)):
            raise ValueError("You can't have two blocks with the same letter.")

        self.entries[index] = {"letter": clean_letter, "ipa": clean_ipa}
        self._rebuild_maps()
        self.save()
        return dict(self.entries[index])

    def remove_letter(self, index: int) -> dict[str, str]:
        if not (0 <= index < len(self.entries)):
            raise IndexError("Alphabet index out of range.")
        removed = self.entries.pop(index)
        self._rebuild_maps()
        self.save()
        return removed

    def move_letter(self, index: int, direction: int) -> int:
        new_index = index + direction
        if not (0 <= index < len(self.entries)) or not (0 <= new_index < len(self.entries)):
            return index
        self.entries[index], self.entries[new_index] = self.entries[new_index], self.entries[index]
        self._rebuild_maps()
        self.save()
        return new_index

    def load_default_latin(self, replace: bool = False) -> int:
        """Populates the alphabet with standard a-z entries (skipping existing ones unless replace=True)."""
        if replace:
            self.entries = []
        existing = {e["letter"] for e in self.entries}
        added = 0
        for ch in DEFAULT_ALPHABET:
            if ch not in existing:
                self.entries.append({"letter": ch, "ipa": ch})
                added += 1
        self._rebuild_maps()
        self.save()
        return added

    def tokenize_word(self, word: str) -> list[str]:
        """Splits a word into alphabet graphemes using greedy longest-match-first."""
        lower = (word or "").lower()
        if not self.entries:
            return list(lower)

        graphemes = sorted((e["letter"] for e in self.entries if e["letter"]), key=len, reverse=True)
        tokens: list[str] = []
        i = 0
        n = len(lower)
        while i < n:
            matched = None
            for g in graphemes:
                if lower.startswith(g, i):
                    matched = g
                    break
            if matched is not None:
                tokens.append(matched)
                i += len(matched)
            else:
                tokens.append(lower[i])
                i += 1
        return tokens

    def word_to_ipa(self, word: str) -> str:
        tokens = self.tokenize_word(word)
        return "".join(self.letter_to_ipa.get(tok, tok) for tok in tokens)

    def get_active_ipa_symbols(self) -> set[str]:
        """Returns all non-empty IPA strings defined in the alphabet."""
        return {e["ipa"] for e in self.entries if e.get("ipa")}

    def populate_empty_ipa(self, dictionary_service, progress_callback=None, overwrite: bool = False) -> int:
        """Populates IPA fields in the dictionary using this alphabet.

        Args:
            dictionary_service: DictionaryService instance.
            progress_callback: Optional callable(current_index, total_count) -> bool|None.
                If it returns False, processing stops early.
            overwrite: If True, regenerates IPA for all words; otherwise only empty IPA fields.

        Returns:
            Number of words updated.
        """
        entries = dictionary_service.entries
        total = len(entries)
        updated = 0

        for idx, entry in enumerate(entries, start=1):
            if overwrite or not entry.get("ipa"):
                new_ipa = self.word_to_ipa(entry.get("conlang", ""))
                if new_ipa != entry.get("ipa", ""):
                    entry["ipa"] = new_ipa
                    updated += 1
                elif not entry.get("ipa"):
                    entry["ipa"] = new_ipa
                    updated += 1
            if progress_callback is not None:
                should_continue = progress_callback(idx, total)
                if should_continue is False:
                    break

        dictionary_service.save_dictionary()
        return updated
