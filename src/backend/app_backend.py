"""Unified UI-agnostic backend facade shared by desktop and mobile frontends."""

import gc
from collections import defaultdict
from pathlib import Path

from src.backend.alphabet_service import AlphabetService
from src.backend.database import DatabaseManager
from src.backend.dictionary_service import DictionaryService
from src.backend.grammar_service import GrammarService
from src.backend.markup import render_full_reference_html, render_full_reference_markdown
from src.backend.project_manager import ProjectManager
from src.backend.sound_change_service import SoundChangeService
from src.backend.stats_service import compute_stats, format_stats_markdown, format_stats_text
from src.backend.word_generator import WordGeneratorService


class EventBus:
    """Lightweight synchronous pub/sub bus so frontends stay decoupled from backend mutations."""

    def __init__(self):
        self._listeners: dict[str, list] = defaultdict(list)

    def subscribe(self, event_name: str, callback):
        if callback not in self._listeners[event_name]:
            self._listeners[event_name].append(callback)

    def unsubscribe(self, event_name: str, callback):
        if callback in self._listeners[event_name]:
            self._listeners[event_name].remove(callback)

    def emit(self, event_name: str, **payload):
        for callback in list(self._listeners.get(event_name, [])):
            callback(**payload)


class ConlangBackend:
    """
    Single UI-agnostic application core.

    Both desktop (PySide6) and mobile (Flet / Kivy / BeeWare / QML / etc.) frontends
    instantiate this class and delegate all data access, validation, persistence,
    filtering, markup rendering, and word generation to it.
    """

    def __init__(
        self,
        app_data_root: str | Path | None = None,
        assets_root: str | Path | None = None,
        app_font_path: str | Path | None = None,
        images_root: str | Path | None = None,
    ):
        self.events = EventBus()
        self.projects = ProjectManager(
            app_data_root=app_data_root,
            assets_root=assets_root,
            images_root=images_root,
        )
        self.app_font_path: Path | None = Path(app_font_path) if app_font_path else None

        self.db: DatabaseManager | None = None
        self.current_project_name: str | None = None
        self.current_project_dir: Path | None = None

        self.dictionary = DictionaryService()
        self.alphabet = AlphabetService()
        self.grammar = GrammarService()
        self.word_generator = WordGeneratorService()
        self.sound_changes = SoundChangeService()

        self.custom_font_path: Path | None = None
        self.custom_font_enabled: bool = False

    # --- Project Lifecycle ---

    def list_projects(self) -> list[str]:
        return self.projects.list_projects()

    def close_project(self):
        if self.db is not None:
            self.db.close()
            self.db = None
            gc.collect()

    def _bind_project_dir(self, project_name: str, project_dir: Path):
        self.close_project()
        self.current_project_name = project_name
        self.current_project_dir = project_dir
        project_dir.mkdir(parents=True, exist_ok=True)

        db_path = project_dir / "project.db"
        self.db = DatabaseManager(db_path)
        self.db.migrate_from_json(project_dir)

        self.dictionary.bind_db(self.db)
        self.grammar.bind_db(self.db)
        self.word_generator.bind_db(self.db)
        self.alphabet.load(project_dir)
        self.sound_changes.load(project_dir)

        self.custom_font_path = self.projects.get_custom_font_path(project_dir)
        self.custom_font_enabled = self.custom_font_path is not None

        self.projects.record_recent_project(project_name)
        self.events.emit("project_opened", project_name=project_name, project_dir=project_dir)

    def open_project(self, name: str) -> Path:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Project name cannot be empty.")
        project_dir = self.projects.get_project_dir(clean_name)
        if not project_dir.exists():
            raise FileNotFoundError(f"Project '{clean_name}' does not exist.")
        self._bind_project_dir(clean_name, project_dir)
        return project_dir

    def create_project(self, name: str) -> Path:
        project_dir = self.projects.create_project_dir(name)
        self._bind_project_dir(name.strip(), project_dir)
        return project_dir

    def rename_current_project(self, new_name: str) -> Path:
        if not self.current_project_dir:
            raise RuntimeError("No active project to rename.")
        old_name = self.current_project_name
        old_dir = self.current_project_dir
        self.close_project()
        new_dir = self.projects.rename_project_dir(old_dir, new_name)
        if old_name:
            self.projects.remove_recent_project(old_name)
        self._bind_project_dir(new_name.strip(), new_dir)
        self.events.emit("project_renamed", project_name=self.current_project_name)
        return new_dir

    def delete_current_project(self):
        if not self.current_project_dir:
            raise RuntimeError("No active project to delete.")
        old_name = self.current_project_name
        target_dir = self.current_project_dir
        self.close_project()
        self.projects.delete_project_dir(target_dir)
        if old_name:
            self.projects.remove_recent_project(old_name)
        self.current_project_name = None
        self.current_project_dir = None
        self.custom_font_path = None
        self.custom_font_enabled = False
        self.events.emit("project_deleted", project_dir=target_dir)

    def export_current_project_zip(self, output_zip_path: str | Path) -> Path:
        if not self.current_project_dir:
            raise RuntimeError("No active project to export.")
        return self.projects.export_project_zip(self.current_project_dir, output_zip_path)

    def import_project_zip(self, zip_path: str | Path, overwrite: bool = False) -> str:
        project_name, target_dir = self.projects.import_project_zip(zip_path, overwrite=overwrite)
        self._bind_project_dir(project_name, target_dir)
        return project_name

    # --- Custom Font ---

    @property
    def has_custom_font(self) -> bool:
        return self.custom_font_path is not None and self.custom_font_path.exists()

    def get_effective_conlang_font_path(self) -> Path | None:
        """Returns the active project's custom font path, or falls back to app_font_path."""
        if self.has_custom_font:
            return self.custom_font_path
        return self.app_font_path

    def install_custom_font(self, src_font_path: str | Path) -> Path:
        if not self.current_project_dir:
            raise RuntimeError("No active project.")
        dest = self.projects.install_custom_font(self.current_project_dir, src_font_path)
        self.custom_font_path = dest
        self.custom_font_enabled = True
        self.events.emit("font_changed", font_path=dest, enabled=True)
        return dest

    def remove_custom_font(self):
        if not self.current_project_dir:
            raise RuntimeError("No active project.")
        self.projects.remove_custom_font(self.current_project_dir)
        self.custom_font_path = None
        self.custom_font_enabled = False
        self.events.emit("font_changed", font_path=None, enabled=False)

    def toggle_custom_font(self) -> bool:
        self.custom_font_enabled = not self.custom_font_enabled
        self.events.emit(
            "font_toggled",
            font_path=self.custom_font_path,
            enabled=self.custom_font_enabled,
        )
        return self.custom_font_enabled

    # --- Theme & App Settings ---

    def get_theme_mode(self) -> str:
        return self.projects.get_theme_mode()

    def set_theme_mode(self, mode: str) -> str:
        result = self.projects.set_theme_mode(mode)
        self.events.emit("theme_changed", mode=result, is_dark=(result == "dark"))
        return result

    def toggle_theme_mode(self) -> str:
        result = self.projects.toggle_theme_mode()
        self.events.emit("theme_changed", mode=result, is_dark=(result == "dark"))
        return result

    # --- Cross-Service Convenience Operations ---

    def filter_dictionary(
        self,
        search_term: str = "",
        search_in: str = "conlang",
        pos_filter=None,
        tag_filters=None,
        use_regex: bool = False,
        missing_field: str | None = None,
        only_homonyms: bool = False,
    ) -> list[dict]:
        return self.dictionary.filter_words(
            search_term=search_term,
            search_in=search_in,
            pos_filter=pos_filter,
            tag_filters=tag_filters,
            alphabet=self.alphabet.get_sort_alphabet(),
            use_regex=use_regex,
            missing_field=missing_field,
            only_homonyms=only_homonyms,
        )

    def word_to_ipa(self, word: str) -> str:
        return self.alphabet.word_to_ipa(word)

    def populate_empty_ipa(self, progress_callback=None, overwrite: bool = False) -> int:
        updated = self.alphabet.populate_empty_ipa(
            self.dictionary, progress_callback=progress_callback, overwrite=overwrite
        )
        self.events.emit("dictionary_changed")
        return updated

    def get_active_ipa_inventory(self) -> set[str]:
        """Collects all IPA symbols used in the custom alphabet and dictionary entries."""
        symbols: set[str] = set()
        for entry in self.alphabet.entries:
            ipa = (entry.get("ipa") or "").strip()
            if ipa:
                symbols.add(ipa)
                symbols.update(ch for ch in ipa if not ch.isspace() and ch not in "/[]ˈˌ.")
        for word in self.dictionary.entries:
            ipa = (word.get("ipa") or "").strip()
            if ipa:
                symbols.update(ch for ch in ipa if not ch.isspace() and ch not in "/[]ˈˌ.")
                # Also detect common tie-bar affricates like t͡s, t͡ʃ, d͡ʒ, etc.
                for i in range(len(ipa) - 2):
                    if ipa[i + 1] == "\u0361":
                        symbols.add(ipa[i : i + 3])
        return symbols

    def get_stats(self) -> dict:
        return compute_stats(
            self.dictionary.entries,
            self.dictionary.word_classes,
            self.dictionary.tags,
            alphabet_service=self.alphabet,
            grammar_service=self.grammar,
        )

    def get_stats_text(self) -> str:
        return format_stats_text(self.get_stats())

    def get_stats_markdown(self) -> str:
        return format_stats_markdown(self.get_stats(), project_name=self.current_project_name or "Conlang")

    def render_notes_html(self, markdown_text: str, is_dark_mode: bool | None = None) -> str:
        dark = (self.get_theme_mode() == "dark") if is_dark_mode is None else is_dark_mode
        return self.grammar.render_section_html(
            markdown_text=markdown_text,
            is_dark_mode=dark,
            font_path=self.get_effective_conlang_font_path(),
            dictionary_entries=self.dictionary.entries,
        )

    def export_language_reference(self, file_path: str | Path, is_dark_mode: bool = False) -> Path:
        """Exports the full language (alphabet, grammar chapters, tables, dictionary) as HTML or Markdown."""
        out_path = Path(file_path)
        sorted_words = self.dictionary.sort_words(
            self.dictionary.entries, alphabet=self.alphabet.get_sort_alphabet()
        )
        project_name = self.current_project_name or "Conlang"

        if out_path.suffix.lower() in (".md", ".markdown"):
            content = render_full_reference_markdown(
                project_name=project_name,
                alphabet_entries=self.alphabet.get_entries(),
                sections=self.grammar.get_sections(),
                tables=self.grammar.grammar_data.get("tables", {}),
                dictionary_entries=sorted_words,
            )
        else:
            content = render_full_reference_html(
                project_name=project_name,
                alphabet_entries=self.alphabet.get_entries(),
                sections=self.grammar.get_sections(),
                tables=self.grammar.grammar_data.get("tables", {}),
                dictionary_entries=sorted_words,
                is_dark_mode=is_dark_mode,
                font_path=self.get_effective_conlang_font_path(),
            )
        out_path.write_text(content, encoding="utf-8")
        return out_path

    def get_debug_info(self) -> dict:
        return {
            "data_directory": str(self.projects.app_data_master_dir),
            "active_project": self.current_project_name or "(none)",
            "project_directory": str(self.current_project_dir) if self.current_project_dir else "(none)",
            "assets_root": str(self.projects.assets_root),
            "sound_location": str(self.projects.get_ipa_sounds_dir()),
            "images_location": str(self.projects.get_images_dir()),
        }
