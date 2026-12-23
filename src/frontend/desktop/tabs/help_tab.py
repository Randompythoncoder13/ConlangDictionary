from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTextBrowser,
    QLineEdit,
    QPushButton,
)
from PySide6.QtGui import QTextCursor, QTextDocument

from src.backend.help_content import DESKTOP_HELP_HTML


class HelpTab(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self._is_dark = main_app.backend.get_theme_mode() == "dark"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search documentation & keyboard shortcuts...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.returnPressed.connect(lambda: self._find_in_help(False))

        prev_btn = QPushButton("Prev")
        prev_btn.clicked.connect(lambda: self._find_in_help(True))
        next_btn = QPushButton("Next")
        next_btn.clicked.connect(lambda: self._find_in_help(False))

        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(prev_btn)
        search_row.addWidget(next_btn)
        layout.addLayout(search_row)

        self.help_browser = QTextBrowser()
        self.help_browser.setOpenExternalLinks(True)
        layout.addWidget(self.help_browser, 1)

        self._render_html()

    def update_theme(self, is_dark: bool):
        self._is_dark = is_dark
        self._render_html()

    def _render_html(self):
        if self._is_dark:
            text_c = "#e6edf3"
            border_c = "#30363d"
            code_bg = "#21262d"
            th_bg = "#161b22"
            accent = "#58a6ff"
        else:
            text_c = "#1f2328"
            border_c = "#d0d7de"
            code_bg = "#eff1f3"
            th_bg = "#f6f8fa"
            accent = "#0969da"

        styled = f"""
        <style>
            body {{ color: {text_c}; font-size: 13px; line-height: 1.55; padding: 8px 14px; }}
            h1 {{ color: {accent}; border-bottom: 2px solid {border_c}; padding-bottom: 4px; }}
            h2 {{ color: {accent}; margin-top: 18px; border-bottom: 1px solid {border_c}; padding-bottom: 2px; }}
            code {{ background-color: {code_bg}; padding: 1px 5px; border-radius: 4px; font-family: Consolas, monospace; }}
            table {{ border-collapse: collapse; width: 100%; margin: 8px 0 14px 0; }}
            th, td {{ border: 1px solid {border_c}; padding: 6px 10px; text-align: left; }}
            th {{ background-color: {th_bg}; }}
        </style>
        {DESKTOP_HELP_HTML}
        """
        self.help_browser.setHtml(styled)

    def _find_in_help(self, backward: bool = False):
        query = self.search_input.text().strip()
        if not query:
            return
        flags = QTextDocument.FindFlag.FindBackward if backward else QTextDocument.FindFlag(0)
        if not self.help_browser.find(query, flags):
            cursor = self.help_browser.textCursor()
            cursor.movePosition(
                QTextCursor.MoveOperation.End if backward else QTextCursor.MoveOperation.Start
            )
            self.help_browser.setTextCursor(cursor)
            self.help_browser.find(query, flags)
