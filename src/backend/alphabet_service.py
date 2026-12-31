import json
from pathlib import Path

DEFAULT_ALPHABET = [
    "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m",
    "n", "o", "p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z",
]


class AlphabetService:
    def __init__(self, project_dir=None):
        self.project_dir: Path | None = Path(project_dir) if project_dir else None
        self.stacks: list[list[dict[str, str]]] = []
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

        self.stacks = []
        if self.alphabet_file and self.alphabet_file.exists():
            try:
                with open(self.alphabet_file, "r", encoding="utf-8") as f:
                    raw = json.load(f)

                if isinstance(raw, list):
                    for item in raw:
                        if isinstance(item, dict) and "stack" in item and isinstance(item["stack"], list):
                            stack_entries = []

                            for sub in item["stack"]:
                                if isinstance(sub, dict) and "letter" in sub:
                                    ltr = str(sub["letter"]).strip().lower()

                                    if ltr:
                                        stack_entries.append({"letter": ltr, "ipa": str(sub.get("ipa", "")).strip()})

                            if stack_entries:
                                self.stacks.append(stack_entries)

                        elif isinstance(item, dict) and "letter" in item:
                            ltr = str(item["letter"]).strip().lower()
                            if ltr:
                                self.stacks.append([{"letter": ltr, "ipa": str(item.get("ipa", "")).strip()}])

            except (OSError, json.JSONDecodeError):
                self.stacks = []

        self._rebuild_maps()

        return self.get_entries()

    def serialize(self) -> list[dict]:
        out = []
        for stack in self.stacks:
            if not stack:
                continue

            if len(stack) == 1:
                out.append({"letter": stack[0]["letter"], "ipa": stack[0]["ipa"]})
            else:
                out.append(
                    {"stack": [{"letter": e["letter"], "ipa": e["ipa"]} for e in stack]}
                )

        return out

    def save(self):
        if not self.alphabet_file:
            return

        self.alphabet_file.parent.mkdir(parents=True, exist_ok=True)

        with open(self.alphabet_file, "w", encoding="utf-8") as f:
            json.dump(self.serialize(), f, indent=4)

    def _rebuild_maps(self):
        self.stacks = [s for s in self.stacks if s]
        self.entries = []
        self.letter_to_ipa = {}
        self.ipa_to_letter = {}

        for stack in self.stacks:
            for entry in stack:
                self.entries.append(entry)
                self.letter_to_ipa[entry["letter"]] = entry["ipa"]

                if entry["ipa"]:
                    self.ipa_to_letter[entry["ipa"]] = entry["letter"]

    def get_entries(self) -> list[dict[str, str]]:
        return [dict(e) for e in self.entries]

    def get_stacks(self) -> list[list[dict[str, str]]]:
        return [[dict(e) for e in stack] for stack in self.stacks]

    def set_stacks(self, stacks: list[list[dict[str, str]]], persist: bool = True):
        clean_stacks: list[list[dict[str, str]]] = []
        seen: set[str] = set()

        for stack in stacks or []:
            clean_stack = []

            for item in stack:
                ltr = str(item.get("letter", "")).strip().lower()
                ipa = str(item.get("ipa", "")).strip()

                if ltr and ltr not in seen:
                    seen.add(ltr)
                    clean_stack.append({"letter": ltr, "ipa": ipa})

            if clean_stack:
                clean_stacks.append(clean_stack)

        self.stacks = clean_stacks
        self._rebuild_maps()

        if persist:
            self.save()

    def get_sort_alphabet(self) -> list[str]:
        if self.entries:
            return [e["letter"] for e in self.entries]

        return list(DEFAULT_ALPHABET)

    def get_sort_groups(self) -> list[list[str]]:
        if self.stacks:
            return [[e["letter"] for e in stack] for stack in self.stacks]

        return [[ch] for ch in DEFAULT_ALPHABET]

    def _flat_index_to_stack_pos(self, flat_index: int) -> tuple[int, int]:
        if flat_index < 0:
            raise IndexError("Alphabet index out of range.")

        cursor = 0
        for s_idx, stack in enumerate(self.stacks):
            if flat_index < cursor + len(stack):
                return s_idx, flat_index - cursor

            cursor += len(stack)

        raise IndexError("Alphabet index out of range.")

    def _all_letters(self) -> set[str]:
        return {e["letter"] for stack in self.stacks for e in stack}

    def add_letter(self, letter: str, ipa: str = "") -> dict[str, str]:
        clean_letter = letter.strip().lower()
        clean_ipa = ipa.strip()

        if not clean_letter or len(clean_letter) > 6:
            raise ValueError("Please enter a letter or digraph (1 to 6 characters).")

        if clean_letter in self._all_letters():
            raise ValueError("You can't have two blocks with the same letter.")

        entry = {"letter": clean_letter, "ipa": clean_ipa}
        self.stacks.append([entry])
        self._rebuild_maps()
        self.save()

        return dict(entry)

    def edit_letter_in_stack(self, stack_idx: int, pos_in_stack: int, new_letter: str, new_ipa: str) -> dict[str, str]:
        if not (0 <= stack_idx < len(self.stacks)) or not (0 <= pos_in_stack < len(self.stacks[stack_idx])):
            raise IndexError("Alphabet stack position out of range.")

        clean_letter = new_letter.strip().lower()
        clean_ipa = new_ipa.strip()

        if not clean_letter or len(clean_letter) > 6:
            raise ValueError("Please enter a letter or digraph (1 to 6 characters).")

        current_letter = self.stacks[stack_idx][pos_in_stack]["letter"]
        if clean_letter != current_letter and clean_letter in self._all_letters():
            raise ValueError("You can't have two blocks with the same letter.")

        self.stacks[stack_idx][pos_in_stack] = {"letter": clean_letter, "ipa": clean_ipa}
        self._rebuild_maps()
        self.save()

        return dict(self.stacks[stack_idx][pos_in_stack])

    def edit_letter(self, index: int, new_letter: str, new_ipa: str) -> dict[str, str]:
        s_idx, p_idx = self._flat_index_to_stack_pos(index)
        return self.edit_letter_in_stack(s_idx, p_idx, new_letter, new_ipa)

    def remove_letter_in_stack(self, stack_idx: int, pos_in_stack: int) -> dict[str, str]:
        if not (0 <= stack_idx < len(self.stacks)) or not (0 <= pos_in_stack < len(self.stacks[stack_idx])):
            raise IndexError("Alphabet stack position out of range.")

        removed = self.stacks[stack_idx].pop(pos_in_stack)

        if not self.stacks[stack_idx]:
            self.stacks.pop(stack_idx)

        self._rebuild_maps()
        self.save()

        return removed

    def remove_letter(self, index: int) -> dict[str, str]:
        s_idx, p_idx = self._flat_index_to_stack_pos(index)
        return self.remove_letter_in_stack(s_idx, p_idx)

    def move_stack(self, stack_idx: int, direction: int) -> int:
        new_idx = stack_idx + direction

        if not (0 <= stack_idx < len(self.stacks)) or not (0 <= new_idx < len(self.stacks)):
            return stack_idx

        self.stacks[stack_idx], self.stacks[new_idx] = self.stacks[new_idx], self.stacks[stack_idx]
        self._rebuild_maps()
        self.save()

        return new_idx

    def move_letter(self, index: int, direction: int) -> int:
        s_idx, _ = self._flat_index_to_stack_pos(index)
        new_s_idx = self.move_stack(s_idx, direction)

        return sum(len(self.stacks[i]) for i in range(new_s_idx))

    def reorder_stack(self, from_stack_idx: int, to_stack_idx: int) -> int:
        n = len(self.stacks)

        if not (0 <= from_stack_idx < n):
            raise IndexError("Source stack index out of range.")

        target = max(0, min(to_stack_idx, n - 1))

        if from_stack_idx == target:
            return target

        stack = self.stacks.pop(from_stack_idx)
        self.stacks.insert(target, stack)
        self._rebuild_maps()
        self.save()

        return target

    def stack_letter_onto(
            self, src_stack_idx: int, src_pos: int | None, dst_stack_idx: int, insert_pos: int | None = None
    ) -> int:
        n = len(self.stacks)
        if not (0 <= src_stack_idx < n) or not (0 <= dst_stack_idx < n):
            raise IndexError("Stack index out of range.")

        if src_stack_idx == dst_stack_idx:
            return dst_stack_idx

        if src_pos is None:
            moving_items = self.stacks.pop(src_stack_idx)
            if src_stack_idx < dst_stack_idx:
                dst_stack_idx -= 1

        else:
            if not (0 <= src_pos < len(self.stacks[src_stack_idx])):
                raise IndexError("Source letter position out of range.")

            moving_items = [self.stacks[src_stack_idx].pop(src_pos)]

            if not self.stacks[src_stack_idx]:
                self.stacks.pop(src_stack_idx)
                if src_stack_idx < dst_stack_idx:
                    dst_stack_idx -= 1

        dst_stack = self.stacks[dst_stack_idx]
        if insert_pos is None:
            dst_stack.extend(moving_items)
        else:
            clamped = max(0, min(insert_pos, len(dst_stack)))
            dst_stack[clamped:clamped] = moving_items

        self._rebuild_maps()
        self.save()

        return dst_stack_idx

    def unstack_letter(self, stack_idx: int, pos_in_stack: int, target_stack_idx: int | None = None) -> int:
        if not (0 <= stack_idx < len(self.stacks)):
            raise IndexError("Stack index out of range.")

        stack = self.stacks[stack_idx]

        if not (0 <= pos_in_stack < len(stack)):
            raise IndexError("Letter position out of range.")

        if len(stack) <= 1:
            if target_stack_idx is not None:
                return self.reorder_stack(stack_idx, target_stack_idx)

            return stack_idx

        item = stack.pop(pos_in_stack)

        if target_stack_idx is None:
            insert_at = stack_idx + 1
        else:
            insert_at = max(0, min(target_stack_idx, len(self.stacks)))

        self.stacks.insert(insert_at, [item])
        self._rebuild_maps()
        self.save()

        return insert_at

    def reorder_within_stack(self, stack_idx: int, from_pos: int, to_pos: int) -> int:
        if not (0 <= stack_idx < len(self.stacks)):
            raise IndexError("Stack index out of range.")

        stack = self.stacks[stack_idx]
        if not (0 <= from_pos < len(stack)):
            raise IndexError("Letter position out of range.")

        target = max(0, min(to_pos, len(stack) - 1))
        if from_pos == target:
            return target

        item = stack.pop(from_pos)
        stack.insert(target, item)

        self._rebuild_maps()
        self.save()

        return target

    def load_default_latin(self, replace: bool = False) -> int:
        if replace:
            self.stacks = []

        existing = self._all_letters()
        added = 0

        for ch in DEFAULT_ALPHABET:
            if ch not in existing:
                self.stacks.append([{"letter": ch, "ipa": ch}])
                added += 1

        self._rebuild_maps()
        self.save()

        return added

    def tokenize_word(self, word: str) -> list[str]:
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
        return {e["ipa"] for e in self.entries if e.get("ipa")}

    def populate_empty_ipa(self, dictionary_service, progress_callback=None, overwrite: bool = False) -> int:
        entries = dictionary_service.entries
        total = len(entries)
        modified: list[dict] = []

        for idx, entry in enumerate(entries, start=1):
            if overwrite or not entry.get("ipa"):
                new_ipa = self.word_to_ipa(entry.get("conlang", ""))
                if new_ipa != entry.get("ipa", ""):
                    entry["ipa"] = new_ipa
                    modified.append(entry)
                elif not entry.get("ipa"):
                    entry["ipa"] = new_ipa
                    modified.append(entry)

            if progress_callback is not None:
                should_continue = progress_callback(idx, total)
                if should_continue is False:
                    break

        if modified:
            dictionary_service.persist_words(modified)

        return len(modified)
