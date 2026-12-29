import csv
import html
import re
import uuid
from collections import Counter
from pathlib import Path

STANDARD_CSV_COLUMNS = {
    "conlang",
    "word",
    "english",
    "translation",
    "definition",
    "syllabication",
    "syllable",
    "ipa",
    "pos",
    "part of speech",
    "part_of_speech",
    "description",
    "notes",
    "tags",
    "roots",
    "derived",
    "synonyms",
    "antonyms",
}


def get_conlang_sort_key(word: str, alphabet: list[str] | list[list[str]] | None = None):
    lower_word = (word or "").lower()
    if not alphabet:
        return lower_word

    if alphabet and isinstance(alphabet[0], str):
        groups: list[list[str]] = [[g] for g in alphabet if g]
    else:
        groups = [[g for g in grp if g] for grp in alphabet if grp]

    if not groups:
        return lower_word

    primary_map: dict[str, tuple[int, int]] = {}
    secondary_map: dict[str, int] = {}
    all_graphemes: list[str] = []

    for stack_idx, stack in enumerate(groups):
        for sub_idx, grapheme in enumerate(stack):
            g = grapheme.lower()
            if g not in primary_map:
                primary_map[g] = (0, stack_idx)
                secondary_map[g] = sub_idx
                all_graphemes.append(g)

    has_multigraph = any(len(g) > 1 for g in all_graphemes)
    primary_key: list[tuple[int, int]] = []
    secondary_key: list[int] = []

    if not has_multigraph:
        for ch in lower_word:
            if ch in primary_map:
                primary_key.append(primary_map[ch])
                secondary_key.append(secondary_map[ch])
            else:
                primary_key.append((1, ord(ch)))
                secondary_key.append(0)

        return (primary_key, secondary_key)

    graphemes = sorted(all_graphemes, key=len, reverse=True)
    i = 0
    n = len(lower_word)
    while i < n:
        matched = None
        for g in graphemes:
            if lower_word.startswith(g, i):
                matched = g
                break
        if matched is not None:
            primary_key.append(primary_map[matched])
            secondary_key.append(secondary_map[matched])
            i += len(matched)
        else:
            primary_key.append((1, ord(lower_word[i])))
            secondary_key.append(0)
            i += 1

    return (primary_key, secondary_key)


def get_words(dictionary: list[dict], flag: str = "C") -> list:
    if flag == "C":
        return [word["conlang"] for word in dictionary]

    if flag == "E":
        return [word["english"] for word in dictionary]

    return []


class DictionaryService:
    def __init__(self, db=None):
        self.db = db
        self.entries: list[dict] = []
        self.tags: list[str] = []
        self.word_classes: list[str] = []
        self.custom_field_defs: list[dict] = []

    def bind_db(self, db):
        self.db = db
        self.load()

    def load(self):
        if self.db is None:
            self.entries = []
            self.tags = []
            self.word_classes = []
            self.custom_field_defs = []
            return

        self.entries = self.db.get_dictionary()
        self.tags, self.word_classes = self.db.get_tags_and_pos()
        self.custom_field_defs = self.db.get_custom_field_defs()

    def save_dictionary(self):
        if self.db:
            self.db.save_dictionary(self.entries)

    def persist_word(self, entry: dict):
        if self.db:
            self.db.upsert_word(entry)

    def persist_words(self, entries: list[dict]):
        if self.db and entries:
            self.db.upsert_words(entries)

    def save_tags_and_pos(self):
        self.tags.sort()
        if self.db:
            self.db.save_tags_and_pos(self.tags, self.word_classes)

    def save_custom_field_defs(self):
        self.custom_field_defs.sort(key=lambda d: d["name"].lower())
        if self.db:
            self.db.save_custom_field_defs(self.custom_field_defs)

    # --- Custom Field Schema ---

    def get_custom_field_defs(self) -> list[dict]:
        return [
            {"name": d["name"], "type": d.get("type", "text"), "options": list(d.get("options", []))}
            for d in sorted(self.custom_field_defs, key=lambda x: x["name"].lower())
        ]

    def get_custom_field_names(self) -> list[str]:
        names = {d["name"] for d in self.custom_field_defs}
        for entry in self.entries:
            cf = entry.get("custom_fields")
            if isinstance(cf, dict):
                names.update(k for k, v in cf.items() if k and str(v).strip())

        return sorted(names, key=str.lower)

    def add_custom_field_def(self, name: str, field_type: str = "text", options: list[str] | None = None) -> dict:
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValueError("Custom field name cannot be empty.")
        if clean_name.lower() in STANDARD_CSV_COLUMNS:
            raise ValueError(f"'{clean_name}' is a reserved standard field name.")

        clean_type = "choice" if field_type == "choice" else "text"
        clean_opts = self.normalize_list_field(options or [])

        for existing in self.custom_field_defs:
            if existing["name"].lower() == clean_name.lower():
                existing["name"] = clean_name
                existing["type"] = clean_type
                existing["options"] = clean_opts
                if self.db:
                    self.db.upsert_custom_field_def(existing)

                return dict(existing)

        new_def = {"name": clean_name, "type": clean_type, "options": clean_opts}
        self.custom_field_defs.append(new_def)
        self.custom_field_defs.sort(key=lambda d: d["name"].lower())

        if self.db:
            self.db.upsert_custom_field_def(new_def)

        return dict(new_def)

    def remove_custom_field_def(self, name: str) -> bool:
        for idx, d in enumerate(self.custom_field_defs):
            if d["name"] == name:
                del self.custom_field_defs[idx]
                if self.db:
                    self.db.delete_custom_field_def(name)

                return True

        return False

    def ensure_custom_field_defs(self, field_names: list[str]) -> bool:
        existing_lower = {d["name"].lower() for d in self.custom_field_defs}
        added = False

        for fname in field_names:
            clean = (fname or "").strip()
            if clean and clean.lower() not in existing_lower and clean.lower() not in STANDARD_CSV_COLUMNS:
                new_def = {"name": clean, "type": "text", "options": []}
                self.custom_field_defs.append(new_def)
                existing_lower.add(clean.lower())
                if self.db:
                    self.db.upsert_custom_field_def(new_def)
                added = True

        if added:
            self.custom_field_defs.sort(key=lambda d: d["name"].lower())

        return added

    @staticmethod
    def normalize_custom_fields(custom_fields: dict | None) -> dict[str, str]:
        if not isinstance(custom_fields, dict):
            return {}

        clean: dict[str, str] = {}
        for k, v in custom_fields.items():
            ck = str(k or "").strip()
            cv = str(v or "").strip()
            if ck and cv:
                clean[ck] = cv

        return clean

    # --- Queries ---

    def get_all_words(self) -> list[dict]:
        return list(self.entries)

    def get_word_by_id(self, word_id: str) -> dict | None:
        return next((item for item in self.entries if item.get("id") == word_id), None)

    def find_words_by_conlang(self, conlang_word: str) -> list[dict]:
        target = conlang_word.strip().lower()
        return [item for item in self.entries if item.get("conlang", "").lower() == target]

    def sort_words(self, entries: list[dict], alphabet: list[str] | list[list[str]] | None = None) -> list[dict]:
        if alphabet:
            return sorted(entries, key=lambda e: get_conlang_sort_key(e.get("conlang", ""), alphabet))

        return sorted(entries, key=lambda e: e.get("conlang", "").lower())

    def get_homonym_words(self) -> set[str]:
        counts = Counter(e.get("conlang", "").strip().lower() for e in self.entries if e.get("conlang", "").strip())
        return {word for word, count in counts.items() if count > 1}

    def filter_words(
            self, search_term: str = "", search_in: str = "conlang", pos_filter: set[str] | list[str] | None = None,
            tag_filters: set[str] | list[str] | None = None, alphabet: list[str] | list[list[str]] | None = None,
            use_regex: bool = False, missing_field: str | None = None, only_homonyms: bool = False
    ) -> list[dict]:
        filtered = list(self.entries)

        if pos_filter:
            selected_pos = set(pos_filter)
            filtered = [entry for entry in filtered if any(pos in selected_pos for pos in entry.get("pos", []))]

        if tag_filters:
            selected_tags = set(tag_filters)
            filtered = [entry for entry in filtered if selected_tags.issubset(set(entry.get("tags", [])))]

        if missing_field in ("ipa", "syllable", "description"):
            filtered = [entry for entry in filtered if not str(entry.get(missing_field, "")).strip()]

        if only_homonyms:
            homonyms = self.get_homonym_words()
            filtered = [entry for entry in filtered if entry.get("conlang", "").strip().lower() in homonyms]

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
                    cf = entry.get("custom_fields") or {}
                    return (
                        _match_text(entry.get("conlang", ""))
                        or any(_match_text(w) for w in entry.get("english", []))
                        or _match_text(entry.get("ipa", ""))
                        or _match_text(entry.get("syllable", ""))
                        or _match_text(entry.get("description", ""))
                        or any(_match_text(t) for t in entry.get("tags", []))
                        or any(_match_text(f"{k}: {v}") for k, v in cf.items())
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
            self, conlang: str, english, pos, description: str = "", tags=None, ipa: str = "", syllable: str = "",
            custom_fields: dict[str, str] | None = None
    ) -> tuple[dict, bool]:
        validated = self.validate_word_data(conlang, english, pos)
        clean_tags = self.normalize_list_field(tags or [])
        clean_cf = self.normalize_custom_fields(custom_fields)

        tags_updated = self.ensure_tags(clean_tags)

        if clean_cf:
            self.ensure_custom_field_defs(list(clean_cf.keys()))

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
            "custom_fields": clean_cf,
        }

        self.entries.append(new_entry)
        self.persist_word(new_entry)

        return new_entry, tags_updated

    def update_word(
            self, word_id: str, conlang: str, english, pos, description: str = "", tags=None, ipa: str = "",
            syllable: str = "", custom_fields: dict[str, str] | None = None
    ) -> tuple[dict, bool]:
        entry = self.get_word_by_id(word_id)
        if entry is None:
            raise KeyError(f"Word with id '{word_id}' not found.")

        validated = self.validate_word_data(conlang, english, pos)
        clean_tags = self.normalize_list_field(tags or [])
        tags_updated = self.ensure_tags(clean_tags)

        update_payload = {
            "conlang": validated["conlang"],
            "english": validated["english"],
            "pos": validated["pos"],
            "description": (description or "").strip(),
            "tags": clean_tags,
            "ipa": (ipa or "").strip(),
            "syllable": (syllable or "").strip(),
        }

        if custom_fields is not None:
            clean_cf = self.normalize_custom_fields(custom_fields)
            update_payload["custom_fields"] = clean_cf
            if clean_cf:
                self.ensure_custom_field_defs(list(clean_cf.keys()))

        entry.update(update_payload)
        self.persist_word(entry)

        return entry, tags_updated

    def delete_word(self, word_id: str) -> dict | None:
        entry = self.get_word_by_id(word_id)
        if entry is None:
            return None

        modified_neighbors: dict[str, dict] = {}

        for root_id in list(entry.get("roots", [])):
            root_entry = self.get_word_by_id(root_id)
            if root_entry and word_id in root_entry.get("derived", []):
                root_entry["derived"].remove(word_id)
                modified_neighbors[root_id] = root_entry

        for derived_id in list(entry.get("derived", [])):
            derived_entry = self.get_word_by_id(derived_id)
            if derived_entry and word_id in derived_entry.get("roots", []):
                derived_entry["roots"].remove(word_id)
                modified_neighbors[derived_id] = derived_entry

        for syn_id in list(entry.get("synonyms", [])):
            syn_entry = self.get_word_by_id(syn_id)
            if syn_entry and word_id in syn_entry.get("synonyms", []):
                syn_entry["synonyms"].remove(word_id)
                modified_neighbors[syn_id] = syn_entry

        for ant_id in list(entry.get("antonyms", [])):
            ant_entry = self.get_word_by_id(ant_id)
            if ant_entry and word_id in ant_entry.get("antonyms", []):
                ant_entry["antonyms"].remove(word_id)
                modified_neighbors[ant_id] = ant_entry

        self.entries.remove(entry)

        if self.db:
            self.db.delete_word(word_id)
            if modified_neighbors:
                self.db.upsert_words(list(modified_neighbors.values()))

        return entry

    def duplicate_word(self, word_id: str) -> dict | None:
        source = self.get_word_by_id(word_id)
        if source is None:
            return None

        new_entry, _ = self.add_word(
            conlang=source["conlang"], english=list(source.get("english", [])), pos=list(source.get("pos", [])),
            description=source.get("description", ""), tags=list(source.get("tags", [])), ipa=source.get("ipa", ""),
            syllable=source.get("syllable", ""), custom_fields=dict(source.get("custom_fields", {}) or {})
        )

        return new_entry

    def bulk_add_tag(self, word_ids: list[str], tag: str) -> int:
        clean = (tag or "").strip()
        if not clean:
            return 0

        self.ensure_tags([clean])
        modified = []

        for wid in word_ids:
            entry = self.get_word_by_id(wid)
            if entry and clean not in entry.get("tags", []):
                entry.setdefault("tags", []).append(clean)
                modified.append(entry)

        if modified:
            self.persist_words(modified)

        return len(modified)

    def bulk_remove_tag(self, word_ids: list[str], tag: str) -> int:
        clean = (tag or "").strip()
        if not clean:
            return 0

        modified = []

        for wid in word_ids:
            entry = self.get_word_by_id(wid)
            if entry and clean in entry.get("tags", []):
                entry["tags"].remove(clean)
                modified.append(entry)

        if modified:
            self.persist_words(modified)

        return len(modified)

    def bulk_add_pos(self, word_ids: list[str], pos: str) -> int:
        clean = (pos or "").strip()
        if not clean:
            return 0

        if clean not in self.word_classes:
            self.add_part_of_speech(clean)

        modified = []

        for wid in word_ids:
            entry = self.get_word_by_id(wid)
            if entry and clean not in entry.get("pos", []):
                entry.setdefault("pos", []).append(clean)
                modified.append(entry)

        if modified:
            self.persist_words(modified)

        return len(modified)

    def bulk_delete_words(self, word_ids: list[str]) -> int:
        id_set = set(word_ids)
        to_remove = [e for e in self.entries if e.get("id") in id_set]
        if not to_remove:
            return 0

        removed_ids = {e["id"] for e in to_remove}
        modified_neighbors: dict[str, dict] = {}
        for entry in to_remove:
            wid = entry["id"]
            for field, rev_field in (
                    ("roots", "derived"), ("derived", "roots"), ("synonyms", "synonyms"), ("antonyms", "antonyms"),
            ):
                for rel_id in list(entry.get(field, [])):
                    if rel_id in removed_ids:
                        continue

                    neighbor = self.get_word_by_id(rel_id)
                    if neighbor and wid in neighbor.get(rev_field, []):
                        neighbor[rev_field].remove(wid)
                        modified_neighbors[rel_id] = neighbor

        self.entries = [e for e in self.entries if e.get("id") not in removed_ids]

        if self.db:
            self.db.delete_words(list(removed_ids))
            if modified_neighbors:
                self.db.upsert_words(list(modified_neighbors.values()))

        return len(removed_ids)

    # --- Etymology & Lexical Relations ---

    def get_etymology_tree(self, word_id: str, max_depth: int = 5) -> dict:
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

        self.persist_words([entry_a, entry_b])

    def remove_etymology_link(self, word_a_id: str, word_b_id: str, link_type: str):
        if link_type not in ("root", "derived"):
            raise ValueError(f"Invalid etymology link type: {link_type}")

        entry_a = self.get_word_by_id(word_a_id)
        entry_b = self.get_word_by_id(word_b_id)
        if not entry_a:
            return

        modified = [entry_a]
        if link_type == "root":
            if word_b_id in entry_a["roots"]:
                entry_a["roots"].remove(word_b_id)
            if entry_b and word_a_id in entry_b["derived"]:
                entry_b["derived"].remove(word_a_id)
                modified.append(entry_b)

        else:
            if word_b_id in entry_a["derived"]:
                entry_a["derived"].remove(word_b_id)
            if entry_b and word_a_id in entry_b["roots"]:
                entry_b["roots"].remove(word_a_id)
                modified.append(entry_b)

        self.persist_words(modified)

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

        self.persist_words([entry_a, entry_b])

    def remove_lexical_relation(self, word_a_id: str, word_b_id: str, link_type: str):
        if link_type not in ("synonym", "antonym"):
            raise ValueError(f"Invalid lexical relation type: {link_type}")

        entry_a = self.get_word_by_id(word_a_id)
        entry_b = self.get_word_by_id(word_b_id)
        if not entry_a:
            return

        modified = [entry_a]
        field = "synonyms" if link_type == "synonym" else "antonyms"
        if word_b_id in entry_a[field]:
            entry_a[field].remove(word_b_id)
        if entry_b and word_a_id in entry_b[field]:
            entry_b[field].remove(word_a_id)
            modified.append(entry_b)

        self.persist_words(modified)

    # --- Tags & Parts of Speech ---

    def get_tags(self) -> list[str]:
        return sorted(self.tags)

    def ensure_tags(self, tags_list: list[str]) -> bool:
        new_tags = []
        for tag in tags_list:
            clean = tag.strip()
            if clean and clean not in self.tags:
                self.tags.append(clean)
                new_tags.append(clean)

        if new_tags:
            self.tags.sort()
            if self.db:
                self.db.add_tags(new_tags)

        return bool(new_tags)

    def add_tag(self, tag: str) -> bool:
        clean = tag.strip()
        if not clean or clean in self.tags:
            return False

        self.tags.append(clean)
        self.tags.sort()

        if self.db:
            self.db.add_tag(clean)

        return True

    def remove_tag(self, tag: str) -> bool:
        if tag not in self.tags:
            return False

        self.tags.remove(tag)

        if self.db:
            self.db.remove_tag(tag)

        return True

    def get_parts_of_speech(self) -> list[str]:
        return sorted(self.word_classes)

    def add_part_of_speech(self, pos: str) -> bool:
        clean = pos.strip()
        if not clean or clean in self.word_classes:
            return False

        self.word_classes.append(clean)
        self.word_classes.sort()

        if self.db:
            self.db.add_pos(clean)

        return True

    def remove_part_of_speech(self, pos: str) -> bool:
        if pos not in self.word_classes:
            return False

        self.word_classes.remove(pos)

        if self.db:
            self.db.remove_pos(pos)

        return True

    # --- Formatting & Export ---

    @staticmethod
    def format_word_detail_html(entry: dict | None, custom_font_family: str | None = None) -> str:
        if not entry:
            return ""

        english_words = html.escape(", ".join(entry.get("english", [])))
        parts_of_speech = html.escape(", ".join(entry.get("pos", [])))
        conlang = html.escape(entry.get("conlang", ""))
        syllable = html.escape(entry.get("syllable", ""))
        ipa = html.escape(entry.get("ipa", ""))
        description = html.escape(entry.get("description", "")).replace("\n", "<br>")
        custom_fields = entry.get("custom_fields") or {}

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

        if isinstance(custom_fields, dict) and custom_fields:
            cf_parts = [
                f"<b>{html.escape(str(k))}:</b> {html.escape(str(v))}"
                for k, v in custom_fields.items()
                if str(v).strip()
            ]

            if cf_parts:
                lines.append(" &nbsp;•&nbsp; ".join(cf_parts) + "<br>")

        lines.append(f"{description}</p>")

        return "".join(lines)

    def export_csv(self, file_path: str | Path) -> Path:
        out_path = Path(file_path)
        custom_cols = self.get_custom_field_names()
        headers = [
            "conlang", "english", "syllabication", "ipa", "pos", "description", "tags", "roots", "derived", "synonyms",
            "antonyms",
        ] + custom_cols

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
                cf = entry.get("custom_fields") or {}
                row_data = {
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

                for col in custom_cols:
                    row_data[col] = str(cf.get(col, ""))

                writer.writerow(row_data)

        return out_path

    def import_csv(self, file_path: str | Path, duplicate_mode: str = "skip") -> dict:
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

            raw_fieldnames = [fn.strip() for fn in reader.fieldnames if fn and fn.strip()]
            rows = list(reader)

        custom_header_map: list[tuple[str, str]] = []
        for orig_fn in raw_fieldnames:
            low = orig_fn.lower()
            if low not in STANDARD_CSV_COLUMNS:
                clean_display = orig_fn[3:].strip() if low.startswith("cf:") else orig_fn
                if clean_display:
                    custom_header_map.append((low, clean_display))

        if custom_header_map:
            self.ensure_custom_field_defs([display for _, display in custom_header_map])

        added = 0
        updated = 0
        skipped = 0
        errors: list[str] = []
        pending_relations: list[tuple[str, dict]] = []
        changed_entries: dict[str, dict] = {}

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

            custom_vals: dict[str, str] = {}
            for low_key, display_name in custom_header_map:
                val = row.get(low_key, "")
                if val:
                    custom_vals[display_name] = val

            for p in pos:
                if p not in self.word_classes:
                    self.add_part_of_speech(p)

            self.ensure_tags(tags)

            existing = self.find_words_by_conlang(conlang)
            target_id = None

            if existing and duplicate_mode == "skip":
                skipped += 1
                continue

            elif existing and duplicate_mode == "overwrite":
                entry = existing[0]
                merged_cf = dict(entry.get("custom_fields") or {})
                merged_cf.update(custom_vals)
                entry.update(
                    {
                        "conlang": conlang,
                        "english": english,
                        "pos": pos,
                        "description": description,
                        "tags": tags,
                        "ipa": ipa,
                        "syllable": syllable,
                        "custom_fields": merged_cf,
                    }
                )
                target_id = entry["id"]
                changed_entries[target_id] = entry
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
                    "custom_fields": custom_vals,
                }
                self.entries.append(new_entry)
                target_id = new_entry["id"]
                changed_entries[target_id] = new_entry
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

        for word_id, rels in pending_relations:
            for r_name in rels["roots"]:
                matches = self.find_words_by_conlang(r_name)
                if matches and matches[0]["id"] != word_id:
                    self._link_etymology_no_save(word_id, matches[0]["id"], "root")
                    changed_entries[word_id] = self.get_word_by_id(word_id)
                    changed_entries[matches[0]["id"]] = matches[0]

            for d_name in rels["derived"]:
                matches = self.find_words_by_conlang(d_name)
                if matches and matches[0]["id"] != word_id:
                    self._link_etymology_no_save(word_id, matches[0]["id"], "derived")
                    changed_entries[word_id] = self.get_word_by_id(word_id)
                    changed_entries[matches[0]["id"]] = matches[0]

            for s_name in rels["synonyms"]:
                matches = self.find_words_by_conlang(s_name)
                if matches and matches[0]["id"] != word_id:
                    self._link_lex_no_save(word_id, matches[0]["id"], "synonym")
                    changed_entries[word_id] = self.get_word_by_id(word_id)
                    changed_entries[matches[0]["id"]] = matches[0]

            for a_name in rels["antonyms"]:
                matches = self.find_words_by_conlang(a_name)
                if matches and matches[0]["id"] != word_id:
                    self._link_lex_no_save(word_id, matches[0]["id"], "antonym")
                    changed_entries[word_id] = self.get_word_by_id(word_id)
                    changed_entries[matches[0]["id"]] = matches[0]

        if changed_entries:
            self.persist_words([e for e in changed_entries.values() if e is not None])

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
