import gc
from collections import defaultdict
from pathlib import Path

from src.backend.alphabet_service import AlphabetService
from src.backend.database import DatabaseManager
from src.backend.dictionary_service import DictionaryService
from src.backend.flashcard_service import build_flashcard_deck, export_flashcards_tsv
from src.backend.grammar_service import GrammarService
from src.backend.markup import render_full_reference_html, render_full_reference_markdown
from src.backend.morphology_service import MorphologyService
from src.backend.project_manager import ProjectManager
from src.backend.sound_change_service import SoundChangeService
from src.backend.stats_service import compute_stats, format_stats_markdown, format_stats_text
from src.backend.sync_service import (
    GitHubSyncClient,
    apply_bundle_to_project,
    ensure_local_manifest,
    has_local_changes_since_manifest,
    load_local_manifest,
    prepare_local_snapshot_for_sync,
)
from src.backend.translator_service import TranslatorService
from src.backend.undo_manager import UndoManager
from src.backend.word_generator import WordGeneratorService


class EventBus:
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
    def __init__(
            self, app_data_root: str | Path | None = None, assets_root: str | Path | None = None,
            app_font_path: str | Path | None = None, images_root: str | Path | None = None
    ):
        self.events = EventBus()
        self.projects = ProjectManager(app_data_root=app_data_root, assets_root=assets_root, images_root=images_root)
        self.app_font_path: Path | None = Path(app_font_path) if app_font_path else None

        self.db: DatabaseManager | None = None
        self.current_project_name: str | None = None
        self.current_project_dir: Path | None = None

        self.dictionary = DictionaryService()
        self.alphabet = AlphabetService()
        self.grammar = GrammarService()
        self.word_generator = WordGeneratorService()
        self.sound_changes = SoundChangeService()
        self.morphology = MorphologyService()
        self.translator = TranslatorService(self.dictionary, self.morphology, self.alphabet)
        self.undo_manager = UndoManager()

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
        self.morphology.load(project_dir)
        self.undo_manager.clear()

        ensure_local_manifest(project_dir, project_name, self.db)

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

    def fork_current_project(self, new_name: str, open_fork: bool = True) -> Path:
        if not self.current_project_dir or not self.current_project_name:
            raise RuntimeError("No active project to fork.")

        orig_name = self.current_project_name
        orig_dir = self.current_project_dir

        self.close_project()

        try:
            fork_dir = self.projects.fork_project_dir(orig_dir, new_name)
        except Exception:
            self._bind_project_dir(orig_name, orig_dir)
            raise

        if open_fork:
            self._bind_project_dir(new_name.strip(), fork_dir)
        else:
            fork_db = DatabaseManager(fork_dir / "project.db")
            try:
                ensure_local_manifest(fork_dir, new_name.strip(), fork_db)
            finally:
                fork_db.close()

            self._bind_project_dir(orig_name, orig_dir)

        self.events.emit("project_forked", project_name=new_name.strip(), project_dir=fork_dir)
        return fork_dir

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

        self.undo_manager.clear()
        self.events.emit("project_deleted", project_dir=target_dir)

    def export_current_project_zip(self, output_zip_path: str | Path) -> Path:
        if not self.current_project_dir:
            raise RuntimeError("No active project to export.")

        return self.projects.export_project_zip(self.current_project_dir, output_zip_path)

    def import_project_zip(self, zip_path: str | Path, overwrite: bool = False) -> str:
        project_name, target_dir = self.projects.import_project_zip(zip_path, overwrite=overwrite)
        self._bind_project_dir(project_name, target_dir)

        return project_name

    # --- Undo / Redo ---

    def record_undo(self, label: str, domains: tuple[str, ...] = ("dictionary",)):
        if not self.current_project_dir:
            return

        self.undo_manager.push_state(label, self, domains=domains)
        self.events.emit("undo_stack_changed")

    def undo(self) -> str | None:
        label = self.undo_manager.undo(self)

        if label is not None:
            self.events.emit("undo_stack_changed")

        return label

    def redo(self) -> str | None:
        label = self.undo_manager.redo(self)

        if label is not None:
            self.events.emit("undo_stack_changed")

        return label

    # --- Manual Manifest & GitHub Sync ---

    def get_local_manifest(self) -> dict | None:
        if not self.current_project_dir:
            return None

        return load_local_manifest(self.current_project_dir)

    def has_local_unsynced_changes(self) -> bool:
        if not self.current_project_dir or not self.db:
            return False

        return has_local_changes_since_manifest(self.current_project_dir, self.db)

    def save_local_manifest_snapshot(self, force_new_uuid: bool = False) -> dict:
        if not self.current_project_dir or not self.current_project_name or not self.db:
            raise RuntimeError("No active project.")

        manifest, _ = prepare_local_snapshot_for_sync(
            self.current_project_dir, self.current_project_name, self.db, force_new_uuid=force_new_uuid
        )

        return manifest

    def get_github_sync_client(self, config_override: dict | None = None) -> GitHubSyncClient:
        cfg = config_override or self.projects.get_github_sync_config()
        return GitHubSyncClient(
            token=cfg.get("token", ""), repo=cfg.get("repo", ""), branch=cfg.get("branch", "main"),
            base_path=cfg.get("base_path", "conlang_projects")
        )

    def check_github_sync_status(self, client: GitHubSyncClient | None = None) -> dict:
        if not self.current_project_dir or not self.current_project_name or not self.db:
            raise RuntimeError("No active project.")

        gh = client or self.get_github_sync_client()

        return gh.check_sync_status(self.current_project_dir, self.current_project_name, self.db)

    def push_current_project_to_github(
            self, commit_message: str | None = None, client: GitHubSyncClient | None = None
    ) -> dict:
        if not self.current_project_dir or not self.current_project_name or not self.db:
            raise RuntimeError("No active project.")

        gh = client or self.get_github_sync_client()

        return gh.push_project(
            self.current_project_dir, self.current_project_name, self.db, commit_message=commit_message
        )

    def fetch_remote_project_bundle(
            self, project_name: str | None = None, client: GitHubSyncClient | None = None
    ) -> tuple[dict, dict[str, str], dict]:
        target_name = project_name or self.current_project_name
        if not target_name:
            raise RuntimeError("No project name specified.")

        gh = client or self.get_github_sync_client()
        return gh.fetch_remote_bundle(target_name)

    def apply_pulled_bundle(
            self, files_map: dict[str, str], remote_manifest: dict, project_name: str | None = None
    ) -> dict:
        target_name = (project_name or self.current_project_name or remote_manifest.get("project_name") or "").strip()
        if not target_name:
            raise RuntimeError("No project name specified for pull.")

        if target_name == self.current_project_name and self.current_project_dir and self.db:
            self.record_undo("Pull from GitHub", domains=("dictionary", "alphabet", "grammar", "morphology"))

            manifest = apply_bundle_to_project(self.current_project_dir, self.db, files_map, remote_manifest)

            self.dictionary.load()
            self.grammar.load()
            self.word_generator.load()
            self.alphabet.load(self.current_project_dir)
            self.sound_changes.load(self.current_project_dir)
            self.morphology.load(self.current_project_dir)
            self.events.emit("project_synced", project_name=target_name)

            return manifest

        target_dir = self.projects.get_project_dir(target_name)
        target_dir.mkdir(parents=True, exist_ok=True)

        temp_db = DatabaseManager(target_dir / "project.db")
        try:
            manifest = apply_bundle_to_project(target_dir, temp_db, files_map, remote_manifest)
        finally:
            temp_db.close()

        self._bind_project_dir(target_name, target_dir)
        self.events.emit("project_synced", project_name=target_name)

        return manifest

    # --- Custom Font ---

    @property
    def has_custom_font(self) -> bool:
        return self.custom_font_path is not None and self.custom_font_path.exists()

    def get_effective_conlang_font_path(self) -> Path | None:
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
        self.events.emit("font_toggled", font_path=self.custom_font_path, enabled=self.custom_font_enabled)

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
            self, search_term: str = "", search_in: str = "conlang", pos_filter=None, tag_filters=None,
            use_regex: bool = False, missing_field: str | None = None, only_homonyms: bool = False
    ) -> list[dict]:
        return self.dictionary.filter_words(
            search_term=search_term, search_in=search_in, pos_filter=pos_filter, tag_filters=tag_filters,
            alphabet=self.alphabet.get_sort_groups(), use_regex=use_regex, missing_field=missing_field,
            only_homonyms=only_homonyms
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
                for i in range(len(ipa) - 2):
                    if ipa[i + 1] == "\u0361":
                        symbols.add(ipa[i : i + 3])

        return symbols

    def generate_paradigm_into_notes(
            self, paradigm_id: str, table_name: str | None = None, sample_stem: str | None = None,
            include_ipa: bool = False, insert_into_chapter_index: int | None = None,
    ) -> str:
        par = self.morphology.get_paradigm_by_id(paradigm_id)
        effective_stem = (
            sample_stem if sample_stem is not None else (par.get("sample_word", "") if par else "")
        ).strip()

        word_entry = None
        if effective_stem and "," not in effective_stem:
            matches = self.dictionary.find_words_by_conlang(effective_stem)
            if matches:
                word_entry = matches[0]

        generated = self.morphology.generate_paradigm_table(
            paradigm_id, sample_stem=sample_stem, include_ipa=include_ipa, alphabet_service=self.alphabet,
            word_entry=word_entry
        )

        final_name = (table_name or generated["name"]).strip() or generated["name"]
        self.grammar.save_table(
            final_name,
            generated["data"],
            generated["row_headers"],
            generated["col_headers"],
        )

        if insert_into_chapter_index is not None:
            sec = self.grammar.get_section(insert_into_chapter_index)
            if sec is not None:
                macro = f"{{{{table:{final_name}}}}}"
                content = sec.get("content", "")
                if macro not in content:
                    sep = "\n\n" if content and not content.endswith("\n") else ("\n" if content else "")
                    self.grammar.update_section_content(
                        insert_into_chapter_index, f"{content}{sep}{macro}\n", persist=True
                    )

        return final_name

    def build_flashcards(
            self, pos_filter=None, tag_filters=None, direction: str = "conlang_to_en", shuffle: bool = False,
    ) -> list[dict]:
        return build_flashcard_deck(
            self.dictionary.entries, pos_filter=pos_filter, tag_filters=tag_filters, direction=direction,
            shuffle=shuffle
        )

    def export_flashcards_tsv(
            self, file_path: str | Path, entries: list[dict] | None = None, include_header: bool = True
    ) -> Path:
        target_entries = (
            entries if entries is not None else self.dictionary.sort_words(
                self.dictionary.entries, alphabet=self.alphabet.get_sort_groups()
            )
        )

        return export_flashcards_tsv(
            target_entries, file_path, include_header=include_header,
            custom_field_names=self.dictionary.get_custom_field_names(),
        )

    def get_stats(self) -> dict:
        return compute_stats(
            self.dictionary.entries, self.dictionary.word_classes, self.dictionary.tags, alphabet_service=self.alphabet,
            grammar_service=self.grammar
        )

    def get_stats_text(self) -> str:
        return format_stats_text(self.get_stats())

    def get_stats_markdown(self) -> str:
        return format_stats_markdown(self.get_stats(), project_name=self.current_project_name or "Conlang")

    def render_notes_html(self, markdown_text: str, is_dark_mode: bool | None = None) -> str:
        dark = (self.get_theme_mode() == "dark") if is_dark_mode is None else is_dark_mode

        return self.grammar.render_section_html(
            markdown_text=markdown_text, is_dark_mode=dark, font_path=self.get_effective_conlang_font_path(),
            dictionary_entries=self.dictionary.entries,
        )

    def export_language_reference(self, file_path: str | Path, is_dark_mode: bool = False) -> Path:
        out_path = Path(file_path)
        sorted_words = self.dictionary.sort_words(self.dictionary.entries, alphabet=self.alphabet.get_sort_groups())
        project_name = self.current_project_name or "Conlang"

        if out_path.suffix.lower() in (".md", ".markdown"):
            content = render_full_reference_markdown(
                project_name=project_name, alphabet_entries=self.alphabet.get_entries(),
                sections=self.grammar.get_sections(), tables=self.grammar.grammar_data.get("tables", {}),
                dictionary_entries=sorted_words
            )

        else:
            content = render_full_reference_html(
                project_name=project_name, alphabet_entries=self.alphabet.get_entries(),
                sections=self.grammar.get_sections(), tables=self.grammar.grammar_data.get("tables", {}),
                dictionary_entries=sorted_words, is_dark_mode=is_dark_mode,
                font_path=self.get_effective_conlang_font_path()
            )

        out_path.write_text(content, encoding="utf-8")

        return out_path

    def get_debug_info(self) -> dict:
        manifest = self.get_local_manifest() or {}

        return {
            "data_directory": str(self.projects.app_data_master_dir),
            "active_project": self.current_project_name or "(none)",
            "project_directory": str(self.current_project_dir) if self.current_project_dir else "(none)",
            "manifest_uuid": manifest.get("sync_uuid", "(none)"),
            "assets_root": str(self.projects.assets_root),
            "sound_location": str(self.projects.get_ipa_sounds_dir()),
            "images_location": str(self.projects.get_images_dir()),
        }
