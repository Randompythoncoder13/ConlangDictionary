import json
import os
import sqlite3
import uuid
from pathlib import Path

DEFAULT_PARTS_OF_SPEECH = [
    "Noun",
    "Verb",
    "Adjective",
    "Adverb",
    "Pronoun",
    "Preposition",
    "Conjunction",
    "Interjection",
    "Prefix",
    "Suffix",
]


class DatabaseManager:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self._create_tables()
        self._migrate_to_uuid()
        self._migrate_pos_to_list()
        self._migrate_custom_fields_column()

    def _create_tables(self):
        cursor = self.conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS dictionary
            (
                id TEXT PRIMARY KEY,
                conlang TEXT,
                english TEXT,
                pos TEXT,
                description TEXT,
                tags TEXT,
                roots TEXT,
                derived TEXT,
                ipa TEXT,
                syllable TEXT,
                synonyms TEXT,
                antonyms TEXT,
                custom_fields TEXT DEFAULT '{}'
            )
            """
        )
        cursor.execute("CREATE TABLE IF NOT EXISTS tags (name TEXT PRIMARY KEY)")
        cursor.execute("CREATE TABLE IF NOT EXISTS parts_of_speech (name TEXT PRIMARY KEY)")
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS custom_field_defs
            (
                name TEXT PRIMARY KEY,
                field_type TEXT DEFAULT 'text',
                options TEXT DEFAULT '[]'
            )
            """
        )
        cursor.execute("CREATE TABLE IF NOT EXISTS grammar (id INTEGER PRIMARY KEY, rules TEXT, tables TEXT)")
        cursor.execute("CREATE TABLE IF NOT EXISTS presets (name TEXT PRIMARY KEY, main_pattern TEXT, patterns TEXT)")
        self.conn.commit()

    def _migrate_custom_fields_column(self):
        cursor = self.conn.cursor()
        cursor.execute("PRAGMA table_info(dictionary)")
        columns = [row["name"] for row in cursor.fetchall()]
        if "custom_fields" not in columns:
            cursor.execute("ALTER TABLE dictionary ADD COLUMN custom_fields TEXT DEFAULT '{}'")
            self.conn.commit()

    def _migrate_pos_to_list(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT id, pos FROM dictionary")
        rows = cursor.fetchall()

        changed = False
        for row in rows:
            pos_val = row["pos"]
            if pos_val and not (pos_val.startswith("[") and pos_val.endswith("]")):
                new_pos = json.dumps([pos_val])
                cursor.execute("UPDATE dictionary SET pos = ? WHERE id = ?", (new_pos, row["id"]))
                changed = True
            elif not pos_val:
                cursor.execute("UPDATE dictionary SET pos = ? WHERE id = ?", (json.dumps([]), row["id"]))
                changed = True

        if changed:
            self.conn.commit()

    def _migrate_to_uuid(self):
        cursor = self.conn.cursor()
        cursor.execute("PRAGMA table_info(dictionary)")
        columns = [row["name"] for row in cursor.fetchall()]

        if "id" not in columns:
            cursor.execute("ALTER TABLE dictionary RENAME TO old_dictionary")
            self._create_tables()

            cursor.execute("SELECT * FROM old_dictionary")
            old_rows = cursor.fetchall()

            word_map = {}
            migrated_data = []

            for row in old_rows:
                entry = dict(row)
                new_id = str(uuid.uuid4())
                word_map[entry["conlang"]] = new_id
                entry["id"] = new_id

                for field in ["english", "tags", "roots", "derived", "synonyms", "antonyms"]:
                    entry[field] = json.loads(entry[field]) if entry[field] else []

                entry["custom_fields"] = {}
                migrated_data.append(entry)

            for entry in migrated_data:
                for field in ["roots", "derived", "synonyms", "antonyms"]:
                    entry[field] = [word_map.get(w, w) for w in entry[field] if w in word_map]

            self.save_dictionary(migrated_data)
            cursor.execute("DROP TABLE old_dictionary")
            self.conn.commit()

    def migrate_from_json(self, json_dir):
        json_dir = Path(json_dir)
        dict_file = json_dir / "conlang_dictionary.json"
        tags_file = json_dir / "conlang_tags.json"
        grammar_file = json_dir / "conlang_grammar.json"
        presets_file = json_dir / "generator_presents.json"

        cursor = self.conn.cursor()

        if dict_file.exists():
            with open(dict_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            word_map = {}
            for entry in data:
                new_id = str(uuid.uuid4())
                entry["id"] = new_id
                word_map[entry.get("conlang", "")] = new_id

            for entry in data:
                for field in ["roots", "derived", "synonyms", "antonyms"]:
                    entry[field] = [word_map.get(w, w) for w in entry.get(field, []) if w in word_map]

                pos_raw = entry.get("pos", [])
                pos_list = pos_raw if isinstance(pos_raw, list) else [pos_raw or "Other"]

                cursor.execute(
                    """
                    INSERT INTO dictionary
                    (id, conlang, english, pos, description, tags, roots, derived, ipa, syllable,
                     synonyms, antonyms, custom_fields)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entry["id"],
                        entry.get("conlang", ""),
                        json.dumps(entry.get("english", [])),
                        json.dumps(pos_list),
                        entry.get("description", ""),
                        json.dumps(entry.get("tags", [])),
                        json.dumps(entry.get("roots", [])),
                        json.dumps(entry.get("derived", [])),
                        entry.get("ipa", ""),
                        entry.get("syllable", ""),
                        json.dumps(entry.get("synonyms", [])),
                        json.dumps(entry.get("antonyms", [])),
                        json.dumps(entry.get("custom_fields", {}) or {}),
                    ),
                )
            os.rename(dict_file, str(dict_file) + ".bak")

        if tags_file.exists():
            with open(tags_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            tags = data if isinstance(data, list) else data.get("tags", [])
            pos_list = (
                data.get("pos", ["Noun", "Verb", "Adjective"])
                if isinstance(data, dict)
                else ["Noun", "Verb", "Adjective"]
            )
            for t in tags:
                cursor.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (t,))
            for p in pos_list:
                cursor.execute("INSERT OR IGNORE INTO parts_of_speech (name) VALUES (?)", (p,))
            os.rename(tags_file, str(tags_file) + ".bak")

        if grammar_file.exists():
            with open(grammar_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            cursor.execute(
                "INSERT OR REPLACE INTO grammar (id, rules, tables) VALUES (1, ?, ?)",
                (data.get("rules", ""), json.dumps(data.get("tables", {}))),
            )
            os.rename(grammar_file, str(grammar_file) + ".bak")

        if presets_file.exists():
            with open(presets_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            for p in data:
                cursor.execute(
                    "INSERT OR IGNORE INTO presets (name, main_pattern, patterns) VALUES (?, ?, ?)",
                    (p.get("name"), p.get("mainPattern", ""), json.dumps(p.get("patterns", []))),
                )
            os.rename(presets_file, str(presets_file) + ".bak")

        self.conn.commit()

    # --- Dictionary CRUD (Incremental + Bulk Sync) ---

    @staticmethod
    def _entry_to_row_tuple(entry: dict) -> tuple:
        custom_fields = entry.get("custom_fields", {})

        if not isinstance(custom_fields, dict):
            custom_fields = {}

        return (
            entry.get("id") or str(uuid.uuid4()), entry["conlang"], json.dumps(entry.get("english", [])),
            json.dumps(entry.get("pos", [])), entry.get("description", ""), json.dumps(entry.get("tags", [])),
            json.dumps(entry.get("roots", [])), json.dumps(entry.get("derived", [])), entry.get("ipa", ""),
            entry.get("syllable", ""), json.dumps(entry.get("synonyms", [])), json.dumps(entry.get("antonyms", [])),
            json.dumps(custom_fields)
        )

    def get_dictionary(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM dictionary")
        rows = cursor.fetchall()
        dict_list = []

        for row in rows:
            entry = dict(row)
            for field in ["english", "pos", "tags", "roots", "derived", "synonyms", "antonyms"]:
                entry[field] = json.loads(entry[field]) if entry[field] else []

            raw_cf = entry.get("custom_fields")
            if raw_cf:
                try:
                    parsed_cf = json.loads(raw_cf)
                    entry["custom_fields"] = parsed_cf if isinstance(parsed_cf, dict) else {}
                except (json.JSONDecodeError, TypeError):
                    entry["custom_fields"] = {}
            else:
                entry["custom_fields"] = {}

            dict_list.append(entry)

        return dict_list

    def upsert_word(self, entry: dict):
        cursor = self.conn.cursor()
        cursor.execute(
            """
            INSERT INTO dictionary
            (id, conlang, english, pos, description, tags, roots, derived, ipa, syllable,
             synonyms, antonyms, custom_fields)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                conlang = excluded.conlang,
                english = excluded.english,
                pos = excluded.pos,
                description = excluded.description,
                tags = excluded.tags,
                roots = excluded.roots,
                derived = excluded.derived,
                ipa = excluded.ipa,
                syllable = excluded.syllable,
                synonyms = excluded.synonyms,
                antonyms = excluded.antonyms,
                custom_fields = excluded.custom_fields
            """,
            self._entry_to_row_tuple(entry),
        )

        self.conn.commit()

    def upsert_words(self, entries: list[dict]):
        if not entries:
            return

        cursor = self.conn.cursor()
        cursor.executemany(
            """
            INSERT INTO dictionary
            (id, conlang, english, pos, description, tags, roots, derived, ipa, syllable,
             synonyms, antonyms, custom_fields)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                conlang = excluded.conlang,
                english = excluded.english,
                pos = excluded.pos,
                description = excluded.description,
                tags = excluded.tags,
                roots = excluded.roots,
                derived = excluded.derived,
                ipa = excluded.ipa,
                syllable = excluded.syllable,
                synonyms = excluded.synonyms,
                antonyms = excluded.antonyms,
                custom_fields = excluded.custom_fields
            """,
            [self._entry_to_row_tuple(e) for e in entries],
        )

        self.conn.commit()

    def delete_word(self, word_id: str):
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM dictionary WHERE id = ?", (word_id,))
        self.conn.commit()

    def delete_words(self, word_ids: list[str]):
        if not word_ids:
            return

        cursor = self.conn.cursor()
        cursor.executemany("DELETE FROM dictionary WHERE id = ?", [(wid,) for wid in word_ids])
        self.conn.commit()

    def save_dictionary(self, dict_data):
        cursor = self.conn.cursor()
        existing_ids = {row["id"] for row in cursor.execute("SELECT id FROM dictionary")}
        incoming_ids = set()
        rows_to_upsert = []

        for entry in dict_data:
            if not entry.get("id"):
                entry["id"] = str(uuid.uuid4())

            incoming_ids.add(entry["id"])
            rows_to_upsert.append(self._entry_to_row_tuple(entry))

        ids_to_delete = existing_ids - incoming_ids
        if ids_to_delete:
            cursor.executemany("DELETE FROM dictionary WHERE id = ?", [(wid,) for wid in ids_to_delete])

        if rows_to_upsert:
            cursor.executemany(
                """
                INSERT INTO dictionary
                (id, conlang, english, pos, description, tags, roots, derived, ipa, syllable,
                 synonyms, antonyms, custom_fields)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    conlang = excluded.conlang,
                    english = excluded.english,
                    pos = excluded.pos,
                    description = excluded.description,
                    tags = excluded.tags,
                    roots = excluded.roots,
                    derived = excluded.derived,
                    ipa = excluded.ipa,
                    syllable = excluded.syllable,
                    synonyms = excluded.synonyms,
                    antonyms = excluded.antonyms,
                    custom_fields = excluded.custom_fields
                """,
                rows_to_upsert,
            )

        self.conn.commit()

    # --- Tags & Parts of Speech ---

    def get_tags_and_pos(self):
        cursor = self.conn.cursor()
        tags = [row["name"] for row in cursor.execute("SELECT name FROM tags")]
        pos = [row["name"] for row in cursor.execute("SELECT name FROM parts_of_speech")]

        if not pos:
            pos = list(DEFAULT_PARTS_OF_SPEECH)

        return tags, pos

    def add_tag(self, name: str):
        cursor = self.conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (name,))
        self.conn.commit()

    def add_tags(self, names: list[str]):
        if not names:
            return

        cursor = self.conn.cursor()
        cursor.executemany("INSERT OR IGNORE INTO tags (name) VALUES (?)", [(n,) for n in names])
        self.conn.commit()

    def remove_tag(self, name: str):
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM tags WHERE name = ?", (name,))
        self.conn.commit()

    def add_pos(self, name: str):
        cursor = self.conn.cursor()

        existing_count = cursor.execute("SELECT COUNT(*) FROM parts_of_speech").fetchone()[0]

        if existing_count == 0:
            cursor.executemany(
                "INSERT OR IGNORE INTO parts_of_speech (name) VALUES (?)",
                [(p,) for p in DEFAULT_PARTS_OF_SPEECH],
            )

        cursor.execute("INSERT OR IGNORE INTO parts_of_speech (name) VALUES (?)", (name,))
        self.conn.commit()

    def remove_pos(self, name: str):
        cursor = self.conn.cursor()
        existing_count = cursor.execute("SELECT COUNT(*) FROM parts_of_speech").fetchone()[0]

        if existing_count == 0:
            cursor.executemany(
                "INSERT OR IGNORE INTO parts_of_speech (name) VALUES (?)",
                [(p,) for p in DEFAULT_PARTS_OF_SPEECH],
            )

        cursor.execute("DELETE FROM parts_of_speech WHERE name = ?", (name,))
        self.conn.commit()

    def save_tags_and_pos(self, tags, pos_list):
        cursor = self.conn.cursor()
        existing_tags = {row["name"] for row in cursor.execute("SELECT name FROM tags")}
        target_tags = set(tags)

        for rem in existing_tags - target_tags:
            cursor.execute("DELETE FROM tags WHERE name = ?", (rem,))

        for add in target_tags - existing_tags:
            cursor.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (add,))

        existing_pos = {row["name"] for row in cursor.execute("SELECT name FROM parts_of_speech")}
        target_pos = set(pos_list)
        for rem in existing_pos - target_pos:
            cursor.execute("DELETE FROM parts_of_speech WHERE name = ?", (rem,))

        for add in target_pos - existing_pos:
            cursor.execute("INSERT OR IGNORE INTO parts_of_speech (name) VALUES (?)", (add,))

        self.conn.commit()

    # --- Custom Field Definitions ---

    def get_custom_field_defs(self) -> list[dict]:
        cursor = self.conn.cursor()
        defs = []

        for row in cursor.execute("SELECT name, field_type, options FROM custom_field_defs ORDER BY name"):
            try:
                opts = json.loads(row["options"]) if row["options"] else []
                if not isinstance(opts, list):
                    opts = []
            except (json.JSONDecodeError, TypeError):
                opts = []

            defs.append(
                {
                    "name": row["name"],
                    "type": row["field_type"] or "text",
                    "options": [str(o) for o in opts],
                }
            )

        return defs

    def upsert_custom_field_def(self, field_def: dict):
        cursor = self.conn.cursor()
        cursor.execute(
            """
            INSERT INTO custom_field_defs (name, field_type, options)
            VALUES (?, ?, ?)
            ON CONFLICT(name) DO UPDATE SET
                field_type = excluded.field_type,
                options = excluded.options
            """,
            (
                field_def["name"],
                field_def.get("type", "text"),
                json.dumps(field_def.get("options", [])),
            ),
        )

        self.conn.commit()

    def delete_custom_field_def(self, name: str):
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM custom_field_defs WHERE name = ?", (name,))
        self.conn.commit()

    def save_custom_field_defs(self, defs: list[dict]):
        cursor = self.conn.cursor()
        existing = {row["name"] for row in cursor.execute("SELECT name FROM custom_field_defs")}
        target = {d["name"] for d in defs}

        for rem in existing - target:
            cursor.execute("DELETE FROM custom_field_defs WHERE name = ?", (rem,))

        for d in defs:
            cursor.execute(
                """
                INSERT INTO custom_field_defs (name, field_type, options)
                VALUES (?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    field_type = excluded.field_type,
                    options = excluded.options
                """,
                (d["name"], d.get("type", "text"), json.dumps(d.get("options", []))),
            )

        self.conn.commit()

    # --- Grammar ---

    def get_grammar(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT rules, tables FROM grammar WHERE id = 1")
        row = cursor.fetchone()

        if row:
            return {"rules": row["rules"], "tables": json.loads(row["tables"])}

        return {"rules": "", "tables": {}}

    def save_grammar(self, grammar_data):
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO grammar (id, rules, tables) VALUES (1, ?, ?)",
            (grammar_data.get("rules", ""), json.dumps(grammar_data.get("tables", {}))),
        )

        self.conn.commit()

    # --- Word Generator Presets ---

    def get_presets(self):
        cursor = self.conn.cursor()
        presets = []

        for row in cursor.execute("SELECT * FROM presets"):
            presets.append(
                {
                    "name": row["name"],
                    "mainPattern": row["main_pattern"],
                    "patterns": json.loads(row["patterns"]),
                }
            )

        return presets

    def upsert_preset(self, preset: dict):
        cursor = self.conn.cursor()
        cursor.execute(
            """
            INSERT INTO presets (name, main_pattern, patterns)
            VALUES (?, ?, ?)
            ON CONFLICT(name) DO UPDATE SET
                main_pattern = excluded.main_pattern,
                patterns = excluded.patterns
            """,
            (preset["name"], preset["mainPattern"], json.dumps(preset["patterns"])),
        )

        self.conn.commit()

    def delete_preset(self, name: str):
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM presets WHERE name = ?", (name,))
        self.conn.commit()

    def save_presets(self, presets):
        cursor = self.conn.cursor()
        existing = {row["name"] for row in cursor.execute("SELECT name FROM presets")}
        target = {p["name"] for p in presets}

        for rem in existing - target:
            cursor.execute("DELETE FROM presets WHERE name = ?", (rem,))

        for p in presets:
            cursor.execute(
                """
                INSERT INTO presets (name, main_pattern, patterns)
                VALUES (?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    main_pattern = excluded.main_pattern,
                    patterns = excluded.patterns
                """,
                (p["name"], p["mainPattern"], json.dumps(p["patterns"])),
            )

        self.conn.commit()

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None
