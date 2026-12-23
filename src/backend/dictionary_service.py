"""UI-agnostic dictionary service: CRUD, filtering, sorting, relations, tags, POS, CSV export."""

import csv
import html
import re
import uuid
from collections import Counter
from pathlib import Path


def get_conlang_sort_key(word: str, alphabet: list[str] | None = None):
    """Returns a sort key for a conlang word according to a custom alphabet (supporting digraphs)."""
    lower_word = (word or "").lower()
    if not alphabet:
        return lower_word
    order_map = {grapheme: i for i, grapheme in enumerate(alphabet)}
    has_multigraph = any(len(g) > 1 for g in alphabet)
    if not has_multigraph:
        return [order_map.get(char, float("inf")) for char in lower_word]

    graphemes = sorted((g for g in alphabet if g), key=len, reverse=True)
    key = []
    i = 0
    n = len(lower_word)
    while i < n:
        matched = None
        for g in graphemes:
            if lower_word.startswith(g, i):
                matched = g
                break
        if matched is not None:
            key.append(order_map[matched])
            i += len(matched)
        else:
            key.append(float("inf"))
            i += 1
    return key


def get_words(dictionary: list[dict], flag: str = "C") -> list:
    """Extracts either conlang words ('C') or English translation lists ('E')."""
    if flag == "C":
        return [word["conlang"] for word in dictionary]
    if flag == "E":
        return [word["english"] for word in dictionary]
    return []


class DictionaryService:
    """Manages dictionary entries, tags, parts of speech, lexical relations, and CSV export."""

    def __init__(self, db=None):
        self.db = db
        self.entries: list[dict] = []
        self.tags: list[str] = []
        self.word_classes: list[str] = []

    def bind_db(self, db):
        self.db = db
        self.load()

    def load(self):
        if self.db is None:
            self.entries = []
            self.tags = []
            self.word_classes = []
            return
        self.entries = self.db.get_dictionary()
        self.tags, self.word_classes = self.db.get_tags_and_pos()

    def save_dictionary(self):
        if self.db:
            self.db.save_dictionary(self.entries)

    def save_tags_and_pos(self):
        self.tags.sort()
        if self.db:
            self.db.save_tags_and_pos(self.tags, self.word_classes)

    # --- Queries ---

    def get_all_words(self) -> list[dict]:
        return list(self.entries)

    def get_word_by_id(self, word_id: str) -> dict | None:
        return next((item for item in self.entries if item.get("id") == word_id), None)

    def find_words_by_conlang(self, conlang_word: str) -> list[dict]:
        target = conlang_word.strip().lower()
        return [item for item in self.entries if item.get("conlang", "").lower() == target]

    def sort_words(self, entries: list[dict], alphabet: list[str] | None = None) -> list[dict]:
        if alphabet:
            return sorted(entries, key=lambda e: get_conlang_sort_key(e.get("conlang", ""), alphabet))
        return sorted(entries, key=lambda e: e.get("conlang", "").lower())

    def get_homonym_words(self) -> set[str]:
        """Returns lowercase conlang spellings that appear more than once in the dictionary."""
        counts = Counter(e.get("conlang", "").strip().lower() for e in self.entries if e.get("conlang", "").strip())
        return {word for word, count in counts.items() if count > 1}

    def filter_words(
        self,
        search_term: str = "",
        search_in: str = "conlang",
        pos_filter: set[str] | list[str] | None = None,
        tag_filters: set[str] | list[str] | None = None,
        alphabet: list[str] | None = None,
        use_regex: bool = False,
        missing_field: str | None = None,
        only_homonyms: bool = False,
    ) -> list[dict]:
        filtered = list(self.entries)

        if pos_filter:
            selected_pos = set(pos_filter)
            filtered = [
                entry for entry in filtered if any(pos in selected_pos for pos in entry.get("pos", []))
            ]

        if tag_filters:
            selected_tags = set(tag_filters)
            filtered = [
                entry for entry in filtered if selected_tags.issubset(set(entry.get("tags", [])))
            ]

        if missing_field in ("ipa", "syllable", "description"):
            filtered = [entry for entry in filtered if not str(entry.get(missing_field, "")).strip()]

        if only_homonyms:
            homonyms = self.get_homonym_words()
            filtered = [
                entry for entry in filtered if entry.get("conlang", "").strip().lower() in homonyms
            ]

        raw_query = (search_term or "").strip()
        if raw_query:
            compiled = None
            if use_regex:
                try:
                    compiled = re.compile(raw_query, re.IGNORECASE)
                except re.error:
                    return []
            query = raw_query.lower()

            def _match_text(text: str) -> bool:
                if compiled is not None:
                    return bool(compiled.search(text or ""))
                return query in (text or "").lower()

            def _entry_matches(entry: dict) -> bool:
                if search_in == "english":
                    return any(_match_text(w) for w in entry.get("english", []))
                if search_in == "ipa":
                    return _match_text(entry.get("ipa", ""))
                if search_in == "description":
                    return _match_text(entry.get("description", ""))
                if search_in == "all":
                    return (
                        _match_text(entry.get("conlang", ""))
                        or any(_match_text(w) for w in entry.get("english", []))
                        or _match_text(entry.get("ipa", ""))
                        or _match_text(entry.get("syllable", ""))
                        or _match_text(entry.get("description", ""))
                        or any(_match_text(t) for t in entry.get("tags", []))
                    )
                return _match_text(entry.get("conlang", ""))

            filtered = [entry for entry in filtered if _entry_matches(entry)]

        return self.sort_words(filtered, alphabet=alphabet)

    # --- Validation & Word CRUD ---

    @staticmethod
    def normalize_list_field(value) -> list[str]:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        if isinstance(value, (list, tuple, set)):
            return [str(item).strip() for item in value if str(item).strip()]
        return []

    @classmethod
    def validate_word_data(cls, conlang: str, english, pos) -> dict:
        clean_conlang = (conlang or "").strip()
        clean_english = cls.normalize_list_field(english)
        clean_pos = cls.normalize_list_field(pos)

        if not clean_conlang:
            raise ValueError("Conlang field is required.")
        if not clean_english:
            raise ValueError("English translation is required.")
        if not clean_pos:
            raise ValueError("At least one Part of Speech is required.")

        return {
            "conlang": clean_conlang,
            "english": clean_english,
            "pos": clean_pos,
        }

    def add_word(
        self,
        conlang: str,
        english,
        pos,
        description: str = "",
        tags=None,
        ipa: str = "",
        syllable: str = "",
    ) -> tuple[dict, bool]:
        """Adds a new dictionary entry. Returns (entry, tags_updated)."""
        validated = self.validate_word_data(conlang, english, pos)
        clean_tags = self.normalize_list_field(tags or [])

        tags_updated = self.ensure_tags(clean_tags)

        new_entry = {
            "id": str(uuid.uuid4()),
            "conlang": validated["conlang"],
            "english": validated["english"],
            "pos": validated["pos"],
            "description": (description or "").strip(),
            "tags": clean_tags,
            "roots": [],
            "derived": [],
            "ipa": (ipa or "").strip(),
            "syllable": (syllable or "").strip(),
            "synonyms": [],
            "antonyms": [],
        }
        self.entries.append(new_entry)
        self.save_dictionary()
        return new_entry, tags_updated

    def update_word(
        self,
        word_id: str,
        conlang: str,
        english,
        pos,
        description: str = "",
        tags=None,
        ipa: str = "",
        syllable: str = "",
    ) -> tuple[dict, bool]:
        """Updates an existing entry by ID. Returns (entry, tags_updated)."""
        entry = self.get_word_by_id(word_id)
        if entry is None:
            raise KeyError(f"Word with id '{word_id}' not found.")

        validated = self.validate_word_data(conlang, english, pos)
        clean_tags = self.normalize_list_field(tags or [])
        tags_updated = self.ensure_tags(clean_tags)

        entry.update(
            {
                "conlang": validated["conlang"],
                "english": validated["english"],
                "pos": validated["pos"],
                "description": (description or "").strip(),
                "tags": clean_tags,
                "ipa": (ipa or "").strip(),
                "syllable": (syllable or "").strip(),
            }
        )
        self.save_dictionary()
        return entry, tags_updated

    def delete_word(self, word_id: str) -> dict | None:
        """Deletes a word and cleans up all bidirectional links referencing it."""
        entry = self.get_word_by_id(word_id)
        if entry is None:
            return None

        for root_id in list(entry.get("roots", [])):
            root_entry = self.get_word_by_id(root_id)
            if root_entry and word_id in root_entry.get("derived", []):
                root_entry["derived"].remove(word_id)

        for derived_id in list(entry.get("derived", [])):
            derived_entry = self.get_word_by_id(derived_id)
            if derived_entry and word_id in derived_entry.get("roots", []):
                derived_entry["roots"].remove(word_id)

        for syn_id in list(entry.get("synonyms", [])):
            syn_entry = self.get_word_by_id(syn_id)
            if syn_entry and word_id in syn_entry.get("synonyms", []):
                syn_entry["synonyms"].remove(word_id)

        for ant_id in list(entry.get("antonyms", [])):
            ant_entry = self.get_word_by_id(ant_id)
            if ant_entry and word_id in ant_entry.get("antonyms", []):
                ant_entry["antonyms"].remove(word_id)

        self.entries.remove(entry)
        self.save_dictionary()
        return entry

    def duplicate_word(self, word_id: str) -> dict | None:
        """Creates a copy of an existing word (without copying relation IDs) and persists it."""
        source = self.get_word_by_id(word_id)
        if source is None:
            return None
        new_entry, _ = self.add_word(
            conlang=source["conlang"],
            english=list(source.get("english", [])),
            pos=list(source.get("pos", [])),
            description=source.get("description", ""),
            tags=list(source.get("tags", [])),
            ipa=source.get("ipa", ""),
            syllable=source.get("syllable", ""),
        )
        return new_entry

    def bulk_add_tag(self, word_ids: list[str], tag: str) -> int:
        clean = (tag or "").strip()
        if not clean:
            return 0
        self.ensure_tags([clean])
        updated = 0
        for wid in word_ids:
            entry = self.get_word_by_id(wid)
            if entry and clean not in entry.get("tags", []):
                entry.setdefault("tags", []).append(clean)
                updated += 1
        if updated:
            self.save_dictionary()
        return updated

    def bulk_remove_tag(self, word_ids: list[str], tag: str) -> int:
        clean = (tag or "").strip()
        if not clean:
            return 0
        updated = 0
        for wid in word_ids:
            entry = self.get_word_by_id(wid)
            if entry and clean in entry.get("tags", []):
                entry["tags"].remove(clean)
                updated += 1
        if updated:
            self.save_dictionary()
        return updated

    def bulk_add_pos(self, word_ids: list[str], pos: str) -> int:
        clean = (pos or "").strip()
        if not clean:
            return 0
        if clean not in self.word_classes:
            self.add_part_of_speech(clean)
        updated = 0
        for wid in word_ids:
            entry = self.get_word_by_id(wid)
            if entry and clean not in entry.get("pos", []):
                entry.setdefault("pos", []).append(clean)
                updated += 1
        if updated:
            self.save_dictionary()
        return updated

    def bulk_delete_words(self, word_ids: list[str]) -> int:
        deleted = 0
        for wid in list(word_ids):
            if self.delete_word(wid) is not None:
                deleted += 1
        return deleted

    # --- Etymology & Lexical Relations ---

    def get_etymology_tree(self, word_id: str, max_depth: int = 5) -> dict:
        """Builds recursive ancestor (roots) and descendant (derived) trees with cycle protection."""
        entry = self.get_word_by_id(word_id)
        if not entry:
            return {"entry": None, "ancestors": [], "descendants": []}

        def _walk(curr_id: str, direction: str, visited: set[str], depth: int) -> list[dict]:
            if depth >= max_depth:
                return []
            curr = self.get_word_by_id(curr_id)
            if not curr:
                return []
            rel_ids = curr.get("roots" if direction == "roots" else "derived", [])
            nodes = []
            for rid in rel_ids:
                if rid in visited:
                    continue
                target = self.get_word_by_id(rid)
                if not target:
                    continue
                next_visited = visited | {rid}
                nodes.append(
                    {
                        "entry": target,
                        "children": _walk(rid, direction, next_visited, depth + 1),
                    }
                )
            return nodes

        return {
            "entry": entry,
            "ancestors": _walk(word_id, "roots", {word_id}, 0),
            "descendants": _walk(word_id, "derived", {word_id}, 0),
        }

    def get_related_words(self, word_id: str) -> dict[str, list[dict]]:
        entry = self.get_word_by_id(word_id)
        if not entry:
            return {"roots": [], "derived": [], "synonyms": [], "antonyms": []}

        def _resolve(ids):
            resolved = []
            for rel_id in ids:
                target = self.get_word_by_id(rel_id)
                if target:
                    resolved.append(target)
            return resolved

        return {
            "roots": _resolve(entry.get("roots", [])),
            "derived": _resolve(entry.get("derived", [])),
            "synonyms": _resolve(entry.get("synonyms", [])),
            "antonyms": _resolve(entry.get("antonyms", [])),
        }

    def add_etymology_link(self, word_a_id: str, word_b_id: str, link_type: str):
        if link_type not in ("root", "derived"):
            raise ValueError(f"Invalid etymology link type: {link_type}")
        if word_a_id == word_b_id:
            raise ValueError("A word cannot be its own root or derivative.")

        entry_a = self.get_word_by_id(word_a_id)
        entry_b = self.get_word_by_id(word_b_id)
        if not entry_a or not entry_b:
            raise KeyError("Referenced word not found.")

        if link_type == "root":
            if word_b_id not in entry_a["roots"]:
                entry_a["roots"].append(word_b_id)
            if word_a_id not in entry_b["derived"]:
                entry_b["derived"].append(word_a_id)
        else:
            if word_b_id not in entry_a["derived"]:
                entry_a["derived"].append(word_b_id)
            if word_a_id not in entry_b["roots"]:
                entry_b["roots"].append(word_a_id)

        self.save_dictionary()

    def remove_etymology_link(self, word_a_id: str, word_b_id: str, link_type: str):
        if link_type not in ("root", "derived"):
            raise ValueError(f"Invalid etymology link type: {link_type}")

        entry_a = self.get_word_by_id(word_a_id)
        entry_b = self.get_word_by_id(word_b_id)
        if not entry_a:
            return

        if link_type == "root":
            if word_b_id in entry_a["roots"]:
                entry_a["roots"].remove(word_b_id)
            if entry_b and word_a_id in entry_b["derived"]:
                entry_b["derived"].remove(word_a_id)
        else:
            if word_b_id in entry_a["derived"]:
                entry_a["derived"].remove(word_b_id)
            if entry_b and word_a_id in entry_b["roots"]:
                entry_b["roots"].remove(word_a_id)

        self.save_dictionary()

    def add_lexical_relation(self, word_a_id: str, word_b_id: str, link_type: str):
        if link_type not in ("synonym", "antonym"):
            raise ValueError(f"Invalid lexical relation type: {link_type}")
        if word_a_id == word_b_id:
            raise ValueError(f"A word cannot be its own {link_type}.")

        entry_a = self.get_word_by_id(word_a_id)
        entry_b = self.get_word_by_id(word_b_id)
        if not entry_a or not entry_b:
            raise KeyError("Referenced word not found.")

        field = "synonyms" if link_type == "synonym" else "antonyms"
        if word_b_id not in entry_a[field]:
            entry_a[field].append(word_b_id)
        if word_a_id not in entry_b[field]:
            entry_b[field].append(word_a_id)

        self.save_dictionary()

    def remove_lexical_relation(self, word_a_id: str, word_b_id: str, link_type: str):
        if link_type not in ("synonym", "antonym"):
            raise ValueError(f"Invalid lexical relation type: {link_type}")

        entry_a = self.get_word_by_id(word_a_id)
        entry_b = self.get_word_by_id(word_b_id)
        if not entry_a:
            return

        field = "synonyms" if link_type == "synonym" else "antonyms"
        if word_b_id in entry_a[field]:
            entry_a[field].remove(word_b_id)
        if entry_b and word_a_id in entry_b[field]:
            entry_b[field].remove(word_a_id)

        self.save_dictionary()

    # --- Tags & Parts of Speech ---

    def get_tags(self) -> list[str]:
        return sorted(self.tags)

    def ensure_tags(self, tags_list: list[str]) -> bool:
        added = False
        for tag in tags_list:
            clean = tag.strip()
            if clean and clean not in self.tags:
                self.tags.append(clean)
                added = True
        if added:
            self.save_tags_and_pos()
        return added

    def add_tag(self, tag: str) -> bool:
        clean = tag.strip()
        if not clean or clean in self.tags:
            return False
        self.tags.append(clean)
        self.save_tags_and_pos()
        return True

    def remove_tag(self, tag: str) -> bool:
        if tag not in self.tags:
            return False
        self.tags.remove(tag)
        self.save_tags_and_pos()
        return True

    def get_parts_of_speech(self) -> list[str]:
        return sorted(self.word_classes)

    def add_part_of_speech(self, pos: str) -> bool:
        clean = pos.strip()
        if not clean or clean in self.word_classes:
            return False
        self.word_classes.append(clean)
        self.word_classes.sort()
        self.save_tags_and_pos()
        return True

    def remove_part_of_speech(self, pos: str) -> bool:
        if pos not in self.word_classes:
            return False
        self.word_classes.remove(pos)
        self.save_tags_and_pos()
        return True

    # --- Formatting & Export ---

    @staticmethod
    def format_word_detail_html(entry: dict | None, custom_font_family: str | None = None) -> str:
        """Builds formatted HTML detail snippet usable in both Qt rich text and mobile web views."""
        if not entry:
            return ""

        english_words = html.escape(", ".join(entry.get("english", [])))
        parts_of_speech = html.escape(", ".join(entry.get("pos", [])))
        conlang = html.escape(entry.get("conlang", ""))
        syllable = html.escape(entry.get("syllable", ""))
        ipa = html.escape(entry.get("ipa", ""))
        description = html.escape(entry.get("description", "")).replace("\n", "<br>")

        if custom_font_family:
            safe_family = html.escape(custom_font_family, quote=True)
            title_style = f'font-family: "{safe_family}"; font-size: 24pt; color: #2a82da;'
        else:
            title_style = "font-size: 24pt; color: #2a82da;"

        lines = [
            "<p style='font-size: 14pt'>",
            f"<span style='{title_style}'>{conlang}<br></span>",
            f"({english_words})<br>",
        ]
        if syllable:
            lines.append(f"{syllable}<br>")
        if ipa:
            lines.append(f"/{ipa}/<br>")
        lines.append(f"{parts_of_speech}<br>")
        lines.append(f"{description}</p>")
        return "".join(lines)

    def export_csv(self, file_path: str | Path) -> Path:
        """Exports the entire dictionary to a UTF-8 CSV file."""
        out_path = Path(file_path)
        headers = [
            "conlang",
            "english",
            "syllabication",
            "ipa",
            "pos",
            "description",
            "tags",
            "roots",
            "derived",
            "synonyms",
            "antonyms",
        ]

        def _join_relation(rel_ids):
            names = []
            for rel_id in rel_ids:
                rel_entry = self.get_word_by_id(rel_id)
                if rel_entry:
                    names.append(rel_entry["conlang"])
            return "|".join(names)

        def _format_scalar_or_list(val):
            if isinstance(val, list):
                return "|".join(str(v) for v in val)
            return str(val or "")

        with open(out_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            for entry in self.entries:
                writer.writerow(
                    {
                        "conlang": entry.get("conlang", ""),
                        "english": "|".join(entry.get("english", [])),
                        "syllabication": _format_scalar_or_list(entry.get("syllable", "")),
                        "ipa": _format_scalar_or_list(entry.get("ipa", "")),
                        "pos": "|".join(entry.get("pos", [])),
                        "description": entry.get("description", ""),
                        "tags": "|".join(entry.get("tags", [])),
                        "roots": _join_relation(entry.get("roots", [])),
                        "derived": _join_relation(entry.get("derived", [])),
                        "synonyms": _join_relation(entry.get("synonyms", [])),
                        "antonyms": _join_relation(entry.get("antonyms", [])),
                    }
                )
        return out_path

    def import_csv(self, file_path: str | Path, duplicate_mode: str = "skip") -> dict:
        """Imports dictionary entries from a UTF-8 CSV file.

        Args:
            file_path: Path to CSV file. Expects at least 'conlang' and 'english' columns.
            duplicate_mode: 'skip' (ignore matching conlang words), 'overwrite' (update first match),
                or 'allow' (create homonym entries).

        Returns:
            Summary dict: {'added': int, 'updated': int, 'skipped': int, 'errors': list[str]}
        """
        if duplicate_mode not in ("skip", "overwrite", "allow"):
            raise ValueError(f"Invalid duplicate_mode: {duplicate_mode}")

        def _split_multi(raw: str) -> list[str]:
            if not raw:
                return []
            sep = "|" if "|" in raw else ","
            return [part.strip() for part in raw.split(sep) if part.strip()]

        with open(file_path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                raise ValueError("CSV file has no header row.")
            rows = list(reader)

        added = 0
        updated = 0
        skipped = 0
        errors: list[str] = []
        pending_relations: list[tuple[str, dict]] = []

        for row_idx, raw_row in enumerate(rows, start=2):
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw_row.items()}
            conlang = row.get("conlang") or row.get("word") or ""
            english_raw = row.get("english") or row.get("translation") or row.get("definition") or ""
            pos_raw = row.get("pos") or row.get("part of speech") or row.get("part_of_speech") or ""
            syllable = row.get("syllabication") or row.get("syllable") or ""
            ipa = row.get("ipa") or ""
            description = row.get("description") or row.get("notes") or ""
            tags = _split_multi(row.get("tags", ""))

            english = _split_multi(english_raw)
            pos = _split_multi(pos_raw) or ["Other"]

            if not conlang or not english:
                errors.append(f"Row {row_idx}: missing required conlang or english value.")
                skipped += 1
                continue

            for p in pos:
                if p not in self.word_classes:
                    self.word_classes.append(p)
            self.word_classes.sort()
            self.ensure_tags(tags)

            existing = self.find_words_by_conlang(conlang)
            target_id = None

            if existing and duplicate_mode == "skip":
                skipped += 1
                continue
            elif existing and duplicate_mode == "overwrite":
                entry = existing[0]
                entry.update(
                    {
                        "conlang": conlang,
                        "english": english,
                        "pos": pos,
                        "description": description,
                        "tags": tags,
                        "ipa": ipa,
                        "syllable": syllable,
                    }
                )
                target_id = entry["id"]
                updated += 1
            else:
                new_entry = {
                    "id": str(uuid.uuid4()),
                    "conlang": conlang,
                    "english": english,
                    "pos": pos,
                    "description": description,
                    "tags": tags,
                    "roots": [],
                    "derived": [],
                    "ipa": ipa,
                    "syllable": syllable,
                    "synonyms": [],
                    "antonyms": [],
                }
                self.entries.append(new_entry)
                target_id = new_entry["id"]
                added += 1

            pending_relations.append(
                (
                    target_id,
                    {
                        "roots": _split_multi(row.get("roots", "")),
                        "derived": _split_multi(row.get("derived", "")),
                        "synonyms": _split_multi(row.get("synonyms", "")),
                        "antonyms": _split_multi(row.get("antonyms", "")),
                    },
                )
            )

        # Second pass: link relations by conlang spelling
        for word_id, rels in pending_relations:
            for r_name in rels["roots"]:
                matches = self.find_words_by_conlang(r_name)
                if matches and matches[0]["id"] != word_id:
                    self._link_etymology_no_save(word_id, matches[0]["id"], "root")
            for d_name in rels["derived"]:
                matches = self.find_words_by_conlang(d_name)
                if matches and matches[0]["id"] != word_id:
                    self._link_etymology_no_save(word_id, matches[0]["id"], "derived")
            for s_name in rels["synonyms"]:
                matches = self.find_words_by_conlang(s_name)
                if matches and matches[0]["id"] != word_id:
                    self._link_lex_no_save(word_id, matches[0]["id"], "synonym")
            for a_name in rels["antonyms"]:
                matches = self.find_words_by_conlang(a_name)
                if matches and matches[0]["id"] != word_id:
                    self._link_lex_no_save(word_id, matches[0]["id"], "antonym")

        self.save_tags_and_pos()
        self.save_dictionary()
        return {"added": added, "updated": updated, "skipped": skipped, "errors": errors}

    def _link_etymology_no_save(self, word_a_id: str, word_b_id: str, link_type: str):
        entry_a = self.get_word_by_id(word_a_id)
        entry_b = self.get_word_by_id(word_b_id)
        if not entry_a or not entry_b or word_a_id == word_b_id:
            return
        if link_type == "root":
            if word_b_id not in entry_a["roots"]:
                entry_a["roots"].append(word_b_id)
            if word_a_id not in entry_b["derived"]:
                entry_b["derived"].append(word_a_id)
        else:
            if word_b_id not in entry_a["derived"]:
                entry_a["derived"].append(word_b_id)
            if word_a_id not in entry_b["roots"]:
                entry_b["roots"].append(word_a_id)

    def _link_lex_no_save(self, word_a_id: str, word_b_id: str, link_type: str):
        entry_a = self.get_word_by_id(word_a_id)
        entry_b = self.get_word_by_id(word_b_id)
        if not entry_a or not entry_b or word_a_id == word_b_id:
            return
        field = "synonyms" if link_type == "synonym" else "antonyms"
        if word_b_id not in entry_a[field]:
            entry_a[field].append(word_b_id)
        if word_a_id not in entry_b[field]:
            entry_b[field].append(word_a_id)
