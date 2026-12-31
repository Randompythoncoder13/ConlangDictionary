"""Qt-specific font loading utilities for the desktop frontend."""

from pathlib import Path
from PySide6.QtGui import QFont, QFontDatabase


def get_font(file_name):
    """Loads a custom font into Qt and returns a QFont(family, 11) or error string."""
    try:
        font_id = QFontDatabase.addApplicationFont(str(file_name))
        if font_id == -1:
            return "Could not load custom font."

        families = QFontDatabase.applicationFontFamilies(font_id)
        if not families:
            return "Could not load custom font."

        return QFont(families[0], 11)
    except Exception:
        return "Could not load custom font."


def process_font(path):
    """Registers a font file with Qt and returns its first family name, or None."""
    if not path or not Path(path).exists():
        return None
    font_id = QFontDatabase.addApplicationFont(str(path))
    if font_id == -1:
        return None
    families = QFontDatabase.applicationFontFamilies(font_id)
    return families[0] if families else None
