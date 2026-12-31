"""Backwards-compatible shim re-exporting backend file utilities and desktop font helpers."""

from src.backend.dictionary_service import get_words
from src.backend.file_utils import (
    clear_folder,
    get_correct_path,
    get_folder_names,
    unzip_file,
    zip_folder,
)
from src.backend.grammar_service import parse_sections_from_raw
from src.frontend.desktop.font_utils import get_font, process_font


def load_sections(main_app):
    """Legacy helper preserved for backwards compatibility."""
    raw = main_app.grammar_data.get("rules", "") if hasattr(main_app, "grammar_data") else ""
    return parse_sections_from_raw(raw)


__all__ = [
    "clear_folder",
    "get_correct_path",
    "get_folder_names",
    "get_font",
    "get_words",
    "load_sections",
    "process_font",
    "unzip_file",
    "zip_folder",
]
