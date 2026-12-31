"""UI-agnostic grammar chapters and paradigm tables service."""

import csv
import json
import uuid
from pathlib import Path

from src.backend.markup import render_document_html, table_to_markdown


def parse_sections_from_raw(raw_rules: str) -> list[dict]:
    """Loads structured chapters from grammar_data['rules'], migrating legacy plain text."""
    if raw_rules:
        try:
            parsed = json.loads(raw_rules)
            if isinstance(parsed, dict):
                sections = parsed.get("sections")
                if isinstance(sections, list) and sections:
                    clean = []
                    for s in sections:
                        if isinstance(s, dict) and "title" in s:
                            clean.append(
                                {
                                    "id": s.get("id") or str(uuid.uuid4()),
                                    "title": s["title"],
                                    "content": s.get("content", ""),
                                }
                            )
                    if clean:
                        return clean
        except (json.JSONDecodeError, TypeError):
            pass

    legacy_text = raw_rules if isinstance(raw_rules, str) else ""
    return [{"id": str(uuid.uuid4()), "title": "General", "content": legacy_text}]


class GrammarService:
    """Manages grammar chapters (notes) and grammar tables for the active project."""

    def __init__(self, db=None):
        self.db = db
        self.grammar_data: dict = {"rules": "", "tables": {}}
        self.sections: list[dict] = parse_sections_from_raw("")

    def bind_db(self, db):
        self.db = db
        self.load()

    def load(self):
        if self.db is None:
            self.grammar_data = {"rules": "", "tables": {}}
            self.sections = parse_sections_from_raw("")
            return
        self.grammar_data = self.db.get_grammar()
        self.sections = parse_sections_from_raw(self.grammar_data.get("rules", ""))

    def save(self):
        self.grammar_data["rules"] = json.dumps({"sections": self.sections})
        if self.db:
            self.db.save_grammar(self.grammar_data)

    # --- Chapters / Sections ---

    def get_sections(self) -> list[dict]:
        return self.sections

    def get_section(self, index: int) -> dict | None:
        if 0 <= index < len(self.sections):
            return self.sections[index]
        return None

    def filter_sections(self, query: str) -> list[tuple[int, dict]]:
        q = (query or "").strip().lower()
        return [
            (idx, section)
            for idx, section in enumerate(self.sections)
            if not q or q in section.get("title", "").lower()
        ]

    def add_section(self, title: str, content: str | None = None) -> dict:
        clean_title = (title or "").strip()
        if not clean_title:
            raise ValueError("Chapter title cannot be empty.")
        if any(s["title"] == clean_title for s in self.sections):
            raise ValueError(f"A chapter named '{clean_title}' already exists.")

        new_section = {
            "id": str(uuid.uuid4()),
            "title": clean_title,
            "content": content if content is not None else f"# {clean_title}\n\n",
        }
        self.sections.append(new_section)
        self.save()
        return new_section

    def rename_section(self, index: int, new_title: str) -> dict:
        if not (0 <= index < len(self.sections)):
            raise IndexError("Chapter index out of range.")

        clean_title = (new_title or "").strip()
        if not clean_title:
            raise ValueError("Chapter title cannot be empty.")
        if any(i != index and s["title"] == clean_title for i, s in enumerate(self.sections)):
            raise ValueError(f"A chapter named '{clean_title}' already exists.")

        self.sections[index]["title"] = clean_title
        self.save()
        return self.sections[index]

    def delete_section(self, index: int) -> int:
        if not (0 <= index < len(self.sections)):
            raise IndexError("Chapter index out of range.")

        del self.sections[index]
        if not self.sections:
            self.sections.append({"id": str(uuid.uuid4()), "title": "General", "content": ""})
        self.save()
        return max(0, index - 1)

    def move_section(self, index: int, direction: int) -> int:
        new_index = index + direction
        if not (0 <= index < len(self.sections)) or not (0 <= new_index < len(self.sections)):
            return index
        self.sections[index], self.sections[new_index] = self.sections[new_index], self.sections[index]
        self.save()
        return new_index

    def duplicate_section(self, index: int) -> dict:
        if not (0 <= index < len(self.sections)):
            raise IndexError("Chapter index out of range.")
        source = self.sections[index]
        base_title = f"{source['title']} (Copy)"
        candidate = base_title
        counter = 2
        existing = {s["title"] for s in self.sections}
        while candidate in existing:
            candidate = f"{source['title']} (Copy {counter})"
            counter += 1
        new_section = {
            "id": str(uuid.uuid4()),
            "title": candidate,
            "content": source.get("content", ""),
        }
        self.sections.insert(index + 1, new_section)
        self.save()
        return new_section

    def update_section_content(self, index: int, content: str, persist: bool = False):
        if not (0 <= index < len(self.sections)):
            raise IndexError("Chapter index out of range.")
        self.sections[index]["content"] = content
        if persist:
            self.save()

    @staticmethod
    def count_words_and_chars(text: str) -> tuple[int, int]:
        words = len(text.split()) if text and text.strip() else 0
        chars = len(text or "")
        return words, chars

    def render_section_html(
        self,
        markdown_text: str,
        is_dark_mode: bool = False,
        font_path: str | Path | None = None,
        dictionary_entries: list[dict] | None = None,
    ) -> str:
        return render_document_html(
            markdown_text=markdown_text,
            tables=self.grammar_data.get("tables", {}),
            is_dark_mode=is_dark_mode,
            font_path=font_path,
            dictionary_entries=dictionary_entries,
        )

    # --- Grammar Tables ---

    def list_tables(self) -> list[str]:
        return sorted(self.grammar_data.get("tables", {}).keys())

    def get_table(self, name: str) -> dict | None:
        table = self.grammar_data.get("tables", {}).get(name)
        return table if isinstance(table, dict) else None

    def create_table(self, name: str, rows: int, cols: int) -> dict:
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValueError("Table name cannot be empty.")
        if clean_name in self.grammar_data.get("tables", {}):
            raise ValueError(f"A table named '{clean_name}' already exists.")
        if rows < 1 or cols < 1:
            raise ValueError("Table must have at least 1 row and 1 column.")

        new_table = {
            "data": [["" for _ in range(cols)] for _ in range(rows)],
            "row_headers": [str(i + 1) for i in range(rows)],
            "col_headers": [f"Header {i + 1}" for i in range(cols)],
        }
        self.grammar_data.setdefault("tables", {})[clean_name] = new_table
        self.save()
        return new_table

    def save_table(
        self,
        name: str,
        data: list[list[str]],
        row_headers: list[str],
        col_headers: list[str],
    ) -> dict:
        table_object = {
            "data": data,
            "row_headers": row_headers,
            "col_headers": col_headers,
        }
        self.grammar_data.setdefault("tables", {})[name] = table_object
        self.save()
        return table_object

    def delete_table(self, name: str) -> bool:
        tables = self.grammar_data.get("tables", {})
        if name not in tables:
            return False
        del tables[name]
        self.save()
        return True

    def rename_table(self, old_name: str, new_name: str) -> str:
        clean_new = (new_name or "").strip()
        tables = self.grammar_data.get("tables", {})
        if old_name not in tables:
            raise KeyError(f"Table '{old_name}' not found.")
        if not clean_new:
            raise ValueError("Table name cannot be empty.")
        if clean_new != old_name and clean_new in tables:
            raise ValueError(f"A table named '{clean_new}' already exists.")
        tables[clean_new] = tables.pop(old_name)
        # Also update {{table:old_name}} macros in chapters
        old_macro = f"{{{{table:{old_name}}}}}"
        new_macro = f"{{{{table:{clean_new}}}}}"
        for sec in self.sections:
            if old_macro in sec.get("content", ""):
                sec["content"] = sec["content"].replace(old_macro, new_macro)
        self.save()
        return clean_new

    def duplicate_table(self, name: str) -> str:
        tables = self.grammar_data.get("tables", {})
        if name not in tables:
            raise KeyError(f"Table '{name}' not found.")
        source = tables[name]
        candidate = f"{name} (Copy)"
        counter = 2
        while candidate in tables:
            candidate = f"{name} (Copy {counter})"
            counter += 1
        tables[candidate] = {
            "data": [list(row) for row in source.get("data", [])],
            "row_headers": list(source.get("row_headers", [])),
            "col_headers": list(source.get("col_headers", [])),
        }
        self.save()
        return candidate

    def export_table(self, name: str, file_path: str | Path) -> Path:
        """Exports a grammar table to CSV or Markdown depending on file extension."""
        table_data = self.get_table(name)
        if table_data is None:
            raise KeyError(f"Table '{name}' not found.")

        out_path = Path(file_path)
        if out_path.suffix.lower() == ".md":
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(table_to_markdown(table_data, name))
        else:
            row_headers = table_data.get("row_headers", [])
            col_headers = table_data.get("col_headers", [])
            data = table_data.get("data", [])
            with open(out_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                header_row = ([""] + list(col_headers)) if row_headers else list(col_headers)
                writer.writerow(header_row)
                for r_idx, row in enumerate(data):
                    row_label = [row_headers[r_idx]] if row_headers and r_idx < len(row_headers) else []
                    writer.writerow(row_label + list(row))
        return out_path

    def import_table_csv(self, name: str, file_path: str | Path) -> dict:
        """Imports CSV data into the named grammar table and persists it."""
        with open(file_path, newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))

        if not rows:
            raise ValueError("The selected CSV file is empty.")

        has_row_headers = bool(rows[0]) and rows[0][0] == ""
        col_headers = rows[0][1:] if has_row_headers else rows[0]

        new_row_headers = []
        new_data = []
        for row in rows[1:]:
            if not row:
                continue
            if has_row_headers:
                new_row_headers.append(row[0])
                new_data.append(row[1:])
            else:
                new_row_headers.append(str(len(new_data) + 1))
                new_data.append(row)

        num_cols = len(col_headers)
        for row in new_data:
            if len(row) < num_cols:
                row.extend([""] * (num_cols - len(row)))

        return self.save_table(name, new_data, new_row_headers, col_headers)
