import os
import re
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, QTextBrowser, QPushButton, QToolButton, QListWidget,
    QTableWidget, QTableWidgetItem, QMessageBox, QInputDialog, QSplitter, QDialog, QFileDialog, QMenu, QApplication,
    QLineEdit, QFrame, QButtonGroup, QCheckBox
)
from PySide6.QtGui import (
    QTextCursor, QTextDocument, QFont, QAction, QImage, QSyntaxHighlighter, QTextCharFormat, QColor, QKeySequence,
    QShortcut
)
from PySide6.QtCore import Qt, QTimer, QPoint, QRect, QEvent, QUrl, QBuffer, QIODevice
from PySide6.QtWebEngineWidgets import QWebEngineView

from src.backend.help_content import CONLANGMARK_SYNTAX_HELP_HTML
from src.backend.markup import build_callout_template, build_gloss_block_template
from src.frontend.desktop.custom_widgets import IPAPickerPopup, GrammarEditor
from src.frontend.desktop.dialogs import GlossDialog, WordPickerDialog


class ConlangMarkupHighlighter(QSyntaxHighlighter):
    def __init__(self, document, is_dark=False):
        super().__init__(document)
        self.is_dark = is_dark
        self._rebuild_rules()

    def set_theme(self, is_dark: bool):
        self.is_dark = is_dark
        self._rebuild_rules()
        self.rehighlight()

    def _rebuild_rules(self):
        self.rules = []

        if self.is_dark:
            c_heading = "#58a6ff"
            c_macro = "#d2a8ff"
            c_block = "#ffa657"
            c_bold = "#f0f6fc"
            c_italic = "#a5d6ff"
            c_quote = "#8b949e"
        else:
            c_heading = "#0969da"
            c_macro = "#8250df"
            c_block = "#bc4c00"
            c_bold = "#1f2328"
            c_italic = "#0550ae"
            c_quote = "#57606a"

        h_fmt = QTextCharFormat()
        h_fmt.setForeground(QColor(c_heading))
        h_fmt.setFontWeight(QFont.Weight.Bold)
        self.rules.append((re.compile(r"^#{1,6}\s.*$"), h_fmt))

        b_fmt = QTextCharFormat()
        b_fmt.setForeground(QColor(c_bold))
        b_fmt.setFontWeight(QFont.Weight.Bold)
        self.rules.append((re.compile(r"\*\*[^*]+\*\*"), b_fmt))

        i_fmt = QTextCharFormat()
        i_fmt.setForeground(QColor(c_italic))
        i_fmt.setFontItalic(True)
        self.rules.append((re.compile(r"(?<!\*)\*[^*\n]+\*(?!\*)"), i_fmt))

        m_fmt = QTextCharFormat()
        m_fmt.setForeground(QColor(c_macro))
        m_fmt.setFontWeight(QFont.Weight.DemiBold)
        self.rules.append((re.compile(r"\{\{[a-zA-Z]+:[^}]+\}\}"), m_fmt))

        blk_fmt = QTextCharFormat()
        blk_fmt.setForeground(QColor(c_block))
        blk_fmt.setFontWeight(QFont.Weight.Bold)
        self.rules.append((re.compile(r"^:::.*$"), blk_fmt))

        q_fmt = QTextCharFormat()
        q_fmt.setForeground(QColor(c_quote))
        q_fmt.setFontItalic(True)
        self.rules.append((re.compile(r"^>\s.*$"), q_fmt))

    def highlightBlock(self, text):
        for pattern, fmt in self.rules:
            for match in pattern.finditer(text):
                start, end = match.span()
                self.setFormat(start, end - start, fmt)


class NotesTab(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.backend = main_app.backend
        self.is_dark_mode = self.backend.get_theme_mode() == "dark"

        self._loading = False
        self._loading_table = False
        self.current_section_index = None

        self.autosave_timer = QTimer(self)
        self.autosave_timer.setSingleShot(True)
        self.autosave_timer.setInterval(1000)
        self.autosave_timer.timeout.connect(self._autosave_rules)

        self.preview_debounce_timer = QTimer(self)
        self.preview_debounce_timer.setSingleShot(True)
        self.preview_debounce_timer.setInterval(300)
        self.preview_debounce_timer.timeout.connect(self._render_debounced_preview)

        self.table_autosave_timer = QTimer(self)
        self.table_autosave_timer.setSingleShot(True)
        self.table_autosave_timer.setInterval(1200)
        self.table_autosave_timer.timeout.connect(self._autosave_current_table)

        self._build_ui()
        self._setup_shortcuts()
        self._populate_section_list()
        self.update_grammar_table_listbox()

    def _build_ui(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(8, 8, 8, 8)
        outer_layout.setSpacing(6)

        main_splitter = QSplitter(Qt.Orientation.Vertical, self)
        main_splitter.setHandleWidth(6)
        outer_layout.addWidget(main_splitter)

        main_splitter.addWidget(self._build_editor_frame())
        main_splitter.addWidget(self._build_tables_pane())
        main_splitter.setSizes([560, 300])

        self._init_ipa_picker()

    def _build_editor_frame(self):
        editor_frame = QWidget()
        editor_h_layout = QHBoxLayout(editor_frame)
        editor_h_layout.setContentsMargins(0, 0, 0, 0)
        editor_h_layout.setSpacing(10)

        sections_pane = self._build_sections_pane()
        sections_pane.setMinimumWidth(210)
        sections_pane.setMaximumWidth(260)
        editor_h_layout.addWidget(sections_pane)

        editor_pane = QFrame()
        editor_pane.setObjectName("NotesWorkspaceFrame")
        editor_v_layout = QVBoxLayout(editor_pane)
        editor_v_layout.setContentsMargins(0, 0, 0, 0)
        editor_v_layout.setSpacing(6)

        editor_v_layout.addWidget(self._build_toolbar())
        editor_v_layout.addWidget(self._build_find_replace_bar())

        self.editor_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.editor_splitter.setHandleWidth(6)

        self.editor = GrammarEditor(self)
        self.editor.setPlaceholderText(
            "Write chapter notes here...\n"
            "Tip: Use {{f:word}} for conlang script, {{table:Name}} for tables, "
            "or click 'Gloss Block' / 'Callout' in the toolbar."
        )
        self.editor.setStyleSheet(
            """
            QTextEdit {
                background-color: palette(base);
                border: 1px solid palette(mid);
                border-radius: 6px;
                padding: 10px;
                font-family: "JetBrains Mono", "Cascadia Code", "Consolas", monospace;
                font-size: 13px;
                line-height: 1.5;
            }
            """
        )
        self.highlighter = ConlangMarkupHighlighter(self.editor.document(), self.is_dark_mode)
        self.editor.textChanged.connect(self._on_editor_text_changed)

        self.preview = QWebEngineView()
        self.preview.setStyleSheet("background-color: palette(base); border-radius: 6px;")

        self.editor_splitter.addWidget(self.editor)
        self.editor_splitter.addWidget(self.preview)
        self.editor_splitter.setSizes([450, 450])

        editor_v_layout.addWidget(self.editor_splitter, 1)
        editor_v_layout.addWidget(self._build_status_bar())

        editor_h_layout.addWidget(editor_pane, 1)

        return editor_frame

    def _build_sections_pane(self):
        frame = QGroupBox("Chapters")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(8, 10, 8, 8)
        layout.setSpacing(6)

        self.chapter_search = QLineEdit()
        self.chapter_search.setPlaceholderText("Filter chapters...")
        self.chapter_search.setClearButtonEnabled(True)
        self.chapter_search.textChanged.connect(self._filter_section_list)
        layout.addWidget(self.chapter_search)

        self.section_list = QListWidget()
        self.section_list.setAlternatingRowColors(False)
        self.section_list.setStyleSheet(
            """
            QListWidget {
                border: 1px solid palette(mid);
                border-radius: 5px;
                padding: 4px;
            }
            QListWidget::item {
                padding: 6px 8px;
                border-radius: 4px;
            }
            QListWidget::item:selected {
                font-weight: bold;
            }
            """
        )
        self.section_list.currentRowChanged.connect(self._on_section_selected)
        layout.addWidget(self.section_list, 1)

        btn_row_top = QHBoxLayout()
        btn_row_top.setSpacing(4)

        add_btn = QPushButton("+ New")
        add_btn.setToolTip("Create a new grammar chapter")
        add_btn.clicked.connect(self._add_section)

        rename_btn = QPushButton("Rename")
        rename_btn.setToolTip("Rename the selected chapter")
        rename_btn.clicked.connect(self._rename_section)

        delete_btn = QPushButton("Delete")
        delete_btn.setToolTip("Delete the selected chapter")
        delete_btn.clicked.connect(self._delete_section)

        for b in (add_btn, rename_btn, delete_btn):
            btn_row_top.addWidget(b)
        layout.addLayout(btn_row_top)

        btn_row_order = QHBoxLayout()
        btn_row_order.setSpacing(4)

        dup_btn = QPushButton("Duplicate")
        dup_btn.setToolTip("Duplicate the selected chapter")
        dup_btn.clicked.connect(self._duplicate_section)

        move_up_btn = QPushButton("↑ Up")
        move_up_btn.setToolTip("Move chapter up")
        move_up_btn.clicked.connect(lambda: self._move_section(-1))

        move_down_btn = QPushButton("↓ Down")
        move_down_btn.setToolTip("Move chapter down")
        move_down_btn.clicked.connect(lambda: self._move_section(1))

        btn_row_order.addWidget(dup_btn)
        btn_row_order.addWidget(move_up_btn)
        btn_row_order.addWidget(move_down_btn)
        layout.addLayout(btn_row_order)

        return frame

    def _build_toolbar(self):
        bar = QFrame()
        bar.setStyleSheet(
            """
            QFrame {
                background-color: palette(window);
                border: 1px solid palette(mid);
                border-radius: 6px;
            }
            QPushButton, QToolButton {
                padding: 4px 8px;
                border-radius: 4px;
            }
            """
        )
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(4)

        heading_btn = QToolButton()
        heading_btn.setText("Heading ▾")
        heading_menu = QMenu(heading_btn)

        for level, desc in ((1, "H1 — Chapter Section"), (2, "H2 — Sub-section"), (3, "H3 — Topic")):
            action = QAction(desc, self)
            action.triggered.connect(lambda checked=False, lvl=level: self._insert_heading(lvl))
            heading_menu.addAction(action)

        heading_btn.setMenu(heading_menu)
        heading_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        layout.addWidget(heading_btn)

        bold_btn = QPushButton("B")
        bold_btn.setToolTip("Bold (Ctrl+B)")
        bold_font = QFont()
        bold_font.setBold(True)
        bold_btn.setFont(bold_font)
        bold_btn.setFixedWidth(28)
        bold_btn.clicked.connect(lambda: self._wrap_selection("**"))
        layout.addWidget(bold_btn)

        italic_btn = QPushButton("I")
        italic_btn.setToolTip("Italic (Ctrl+I)")
        italic_font = QFont()
        italic_font.setItalic(True)
        italic_btn.setFont(italic_font)
        italic_btn.setFixedWidth(28)
        italic_btn.clicked.connect(lambda: self._wrap_selection("*"))
        layout.addWidget(italic_btn)

        bullet_btn = QPushButton("• List")
        bullet_btn.setToolTip("Toggle bullet list")
        bullet_btn.clicked.connect(self._toggle_bullet_list)
        layout.addWidget(bullet_btn)

        layout.addWidget(self._make_vsep())

        conlang_btn = QPushButton("Conlang Script")
        conlang_btn.setToolTip("Wrap text in custom conlang font {{f:...}} (Ctrl+K)")
        conlang_btn.clicked.connect(lambda: self._wrap_selection("{{f:", "}}"))
        layout.addWidget(conlang_btn)

        ling_btn = QToolButton()
        ling_btn.setText("Linguistics ▾")
        ling_btn.setToolTip("Insert phonetic, small-caps, or sound-change notation")
        ling_menu = QMenu(ling_btn)

        act_ipa = QAction("IPA Transcription  {{ipa:/.../}}", self)
        act_ipa.triggered.connect(lambda: self._wrap_selection("{{ipa:/", "/}}"))
        ling_menu.addAction(act_ipa)

        act_sc = QAction("Small Caps Gloss Tag  {{sc:NOM}}", self)
        act_sc.triggered.connect(lambda: self._wrap_selection("{{sc:", "}}"))
        ling_menu.addAction(act_sc)

        act_rule = QAction("Sound Change Rule  {{rule:A > B / C _ D}}", self)
        act_rule.triggered.connect(lambda: self._wrap_selection("{{rule:", "}}"))
        ling_menu.addAction(act_rule)

        ling_btn.setMenu(ling_menu)
        ling_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        layout.addWidget(ling_btn)

        self.ipa_btn = QPushButton("IPA Chart")
        self.ipa_btn.setToolTip("Open interactive IPA character picker")
        self.ipa_btn.clicked.connect(self._toggle_ipa_picker)
        layout.addWidget(self.ipa_btn)

        gloss_btn = QToolButton()
        gloss_btn.setText("Gloss ▾")
        gloss_btn.setToolTip("Insert an interlinear gloss")
        gloss_menu = QMenu(gloss_btn)

        act_gloss_block = QAction("Insert Auto-Aligned Gloss Block (::: gloss)", self)
        act_gloss_block.triggered.connect(self._insert_gloss_template)
        gloss_menu.addAction(act_gloss_block)

        act_gloss_dlg = QAction("Open Gloss Builder Dialog...", self)
        act_gloss_dlg.triggered.connect(self._open_gloss_dialog)
        gloss_menu.addAction(act_gloss_dlg)

        gloss_btn.setMenu(gloss_menu)
        gloss_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        layout.addWidget(gloss_btn)

        callout_btn = QToolButton()
        callout_btn.setText("Callout ▾")
        callout_btn.setToolTip("Insert a styled Note, Example, Sound Rule, or Warning box")
        callout_menu = QMenu(callout_btn)
        for kind, label in (
            ("note", "Note Box"),
            ("example", "Example Box"),
            ("rule", "Grammar / Sound Rule Box"),
            ("warning", "Irregularity / Warning Box"),
        ):
            act = QAction(label, self)
            act.triggered.connect(lambda checked=False, k=kind: self._insert_callout(k))
            callout_menu.addAction(act)

        callout_btn.setMenu(callout_menu)
        callout_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        layout.addWidget(callout_btn)

        layout.addWidget(self._make_vsep())

        word_macro_btn = QPushButton("Cite Word")
        word_macro_btn.setToolTip("Insert a live dictionary word citation {{w:word}}")
        word_macro_btn.clicked.connect(self._insert_word_macro)
        layout.addWidget(word_macro_btn)

        table_macro_btn = QPushButton("Embed Table")
        table_macro_btn.setToolTip("Embed a dynamic Grammar Table {{table:Name}}")
        table_macro_btn.clicked.connect(self._insert_table_macro)
        layout.addWidget(table_macro_btn)

        image_btn = QPushButton("Image")
        image_btn.setToolTip("Import and embed an image")
        image_btn.clicked.connect(self._insert_image)
        layout.addWidget(image_btn)

        find_btn = QPushButton("Find")
        find_btn.setToolTip("Find & Replace in chapter (Ctrl+F / Ctrl+H)")
        find_btn.clicked.connect(self._toggle_find_bar)
        layout.addWidget(find_btn)

        export_btn = QToolButton()
        export_btn.setText("Export ▾")
        export_btn.setToolTip("Export current chapter or entire language reference")
        export_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        export_menu = QMenu(export_btn)
        export_menu.addAction("Export Chapter as HTML...", self._export_chapter_html)
        export_menu.addAction("Export Chapter as Markdown...", self._export_chapter_markdown)
        export_menu.addAction("Export Chapter as PDF...", self._export_chapter_pdf)
        export_menu.addSeparator()
        export_menu.addAction("Export Full Language Reference...", self._export_full_reference)
        export_btn.setMenu(export_menu)
        layout.addWidget(export_btn)

        help_btn = QPushButton("Syntax")
        help_btn.setToolTip("ConlangMark Syntax Guide")
        help_btn.clicked.connect(self._show_syntax_help)
        layout.addWidget(help_btn)

        layout.addStretch()

        self.view_group = QButtonGroup(self)
        self.view_group.setExclusive(True)

        for idx, (label, tip) in enumerate(
            (
                ("Write", "Editor only"), ("Split", "Side-by-side Editor and Live Preview"),
                ("Read", "Clean Reader view only")
            )
        ):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setToolTip(tip)
            if idx == 1:
                btn.setChecked(True)
            self.view_group.addButton(btn, idx)
            layout.addWidget(btn)

        self.view_group.idClicked.connect(self._set_view_mode)

        return bar

    def _build_status_bar(self):
        footer = QFrame()
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(12)

        self.chapter_title_label = QLabel("Chapter: —")
        self.chapter_title_label.setStyleSheet("font-weight: 600;")
        layout.addWidget(self.chapter_title_label)

        self.word_count_label = QLabel("0 words  •  0 chars")
        self.word_count_label.setStyleSheet("color: gray;")
        layout.addWidget(self.word_count_label)

        layout.addStretch()

        self.save_status_label = QLabel("All changes saved")
        self.save_status_label.setStyleSheet("color: gray;")
        layout.addWidget(self.save_status_label)

        save_now_btn = QPushButton("Save Now")
        save_now_btn.setToolTip("Save chapter immediately (Ctrl+S)")
        save_now_btn.clicked.connect(self.save_grammar_rules)
        layout.addWidget(save_now_btn)

        return footer

    @staticmethod
    def _make_vsep():
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        return sep

    def _build_find_replace_bar(self):
        self.find_bar = QFrame()
        self.find_bar.setStyleSheet(
            """
            QFrame {
                background-color: palette(window);
                border: 1px solid palette(mid);
                border-radius: 6px;
            }
            """
        )
        layout = QHBoxLayout(self.find_bar)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(6)

        self.find_input = QLineEdit()
        self.find_input.setPlaceholderText("Find...")
        self.find_input.setClearButtonEnabled(True)
        self.find_input.returnPressed.connect(lambda: self._find_text(backward=False))
        layout.addWidget(self.find_input, 2)

        self.replace_input = QLineEdit()
        self.replace_input.setPlaceholderText("Replace with...")
        self.replace_input.setClearButtonEnabled(True)
        layout.addWidget(self.replace_input, 2)

        self.find_case_chk = QCheckBox("Case")
        layout.addWidget(self.find_case_chk)

        btn_prev = QPushButton("Prev")
        btn_prev.clicked.connect(lambda: self._find_text(backward=True))
        btn_next = QPushButton("Next")
        btn_next.clicked.connect(lambda: self._find_text(backward=False))
        btn_replace = QPushButton("Replace")
        btn_replace.clicked.connect(self._replace_current)
        btn_replace_all = QPushButton("Replace All")
        btn_replace_all.clicked.connect(self._replace_all)
        btn_close = QPushButton("✕")
        btn_close.setFixedWidth(26)
        btn_close.clicked.connect(self.find_bar.hide)

        for b in (btn_prev, btn_next, btn_replace, btn_replace_all, btn_close):
            layout.addWidget(b)

        self.find_bar.hide()
        return self.find_bar

    def _toggle_find_bar(self, focus_replace: bool = False):
        self.find_bar.setVisible(True)
        selected = self.editor.textCursor().selectedText()
        if selected and "\u2029" not in selected:
            self.find_input.setText(selected)
        if focus_replace:
            self.replace_input.setFocus()
            self.replace_input.selectAll()
        else:
            self.find_input.setFocus()
            self.find_input.selectAll()

    def _find_text(self, backward: bool = False):
        query = self.find_input.text()
        if not query:
            return

        flags = QTextDocument.FindFlag(0)
        if backward:
            flags |= QTextDocument.FindFlag.FindBackward
        if self.find_case_chk.isChecked():
            flags |= QTextDocument.FindFlag.FindCaseSensitively

        found = self.editor.find(query, flags)
        if not found:
            cursor = self.editor.textCursor()
            cursor.movePosition(
                QTextCursor.MoveOperation.End if backward else QTextCursor.MoveOperation.Start
            )
            self.editor.setTextCursor(cursor)
            self.editor.find(query, flags)

    def _replace_current(self):
        query = self.find_input.text()
        if not query:
            return

        cursor = self.editor.textCursor()
        selected = cursor.selectedText()
        matches = (selected == query if self.find_case_chk.isChecked() else selected.lower() == query.lower())

        if matches:
            cursor.insertText(self.replace_input.text())
        self._find_text(backward=False)

    def _replace_all(self):
        query = self.find_input.text()
        if not query:
            return

        replacement = self.replace_input.text()
        text = self.editor.toPlainText()
        if self.find_case_chk.isChecked():
            count = text.count(query)
            new_text = text.replace(query, replacement)
        else:
            pattern = re.compile(re.escape(query), re.IGNORECASE)
            new_text, count = pattern.subn(lambda _: replacement, text)

        if count:
            self.editor.setPlainText(new_text)
            if hasattr(self.main_app, "show_status"):
                self.main_app.show_status(f"Replaced {count} occurrence(s).")

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+B"), self.editor, activated=lambda: self._wrap_selection("**"))
        QShortcut(QKeySequence("Ctrl+I"), self.editor, activated=lambda: self._wrap_selection("*"))
        QShortcut(QKeySequence("Ctrl+K"), self.editor, activated=lambda: self._wrap_selection("{{f:", "}}"))
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: self._toggle_find_bar(False))
        QShortcut(QKeySequence("Ctrl+H"), self, activated=lambda: self._toggle_find_bar(True))
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save_grammar_rules)

    def _set_view_mode(self, mode_id: int):
        if mode_id == 0:
            self.editor.setVisible(True)
            self.preview.setVisible(False)
        elif mode_id == 1:
            self.editor.setVisible(True)
            self.preview.setVisible(True)
            self.editor_splitter.setSizes([450, 450])
        elif mode_id == 2:
            self.editor.setVisible(False)
            self.preview.setVisible(True)

    def _build_tables_pane(self):
        tables_frame = QGroupBox("Grammar Tables")
        tables_layout = QHBoxLayout(tables_frame)

        table_controls_frame = QWidget()
        table_controls_layout = QVBoxLayout(table_controls_frame)
        table_controls_layout.addWidget(QLabel("Tables:"))
        self.table_listbox = QListWidget()
        self.table_listbox.itemSelectionChanged.connect(self.load_table_into_editor)
        table_controls_layout.addWidget(self.table_listbox)

        create_table_btn = QPushButton("Create Table")
        create_table_btn.clicked.connect(self.create_grammar_table)
        table_controls_layout.addWidget(create_table_btn)

        table_manage_row = QHBoxLayout()
        rename_table_btn = QPushButton("Rename")
        rename_table_btn.clicked.connect(self.rename_grammar_table)
        dup_table_btn = QPushButton("Duplicate")
        dup_table_btn.clicked.connect(self.duplicate_grammar_table)
        table_manage_row.addWidget(rename_table_btn)
        table_manage_row.addWidget(dup_table_btn)
        table_controls_layout.addLayout(table_manage_row)

        delete_table_btn = QPushButton("Delete Table")
        delete_table_btn.clicked.connect(self.delete_grammar_table)
        table_controls_layout.addWidget(delete_table_btn)

        export_btn = QPushButton("Export to CSV / MD")
        export_btn.clicked.connect(self.export_table_csv)
        table_controls_layout.addWidget(export_btn)

        import_btn = QPushButton("Import from CSV")
        import_btn.clicked.connect(self.import_table_csv)
        table_controls_layout.addWidget(import_btn)

        insert_btn = QPushButton("Insert into Chapter")
        insert_btn.clicked.connect(self.insert_table_into_section)
        table_controls_layout.addWidget(insert_btn)

        table_controls_frame.setMaximumWidth(250)
        tables_layout.addWidget(table_controls_frame)

        table_editor_frame = QWidget()
        table_editor_layout = QVBoxLayout(table_editor_frame)

        table_edit_controls_layout = QHBoxLayout()
        self.add_row_btn = QPushButton("Add Row")
        self.add_row_btn.clicked.connect(self.add_table_row)
        self.remove_row_btn = QPushButton("Remove Row")
        self.remove_row_btn.clicked.connect(self.remove_table_row)
        self.add_col_btn = QPushButton("Add Column")
        self.add_col_btn.clicked.connect(self.add_table_column)
        self.remove_col_btn = QPushButton("Remove Column")
        self.remove_col_btn.clicked.connect(self.remove_table_column)

        self.table_custom_font_chk = QCheckBox("Conlang Font")
        self.table_custom_font_chk.setToolTip("Display grammar table cells in the project's custom font")
        self.table_custom_font_chk.toggled.connect(self._apply_table_font)

        table_edit_controls_layout.addWidget(self.add_row_btn)
        table_edit_controls_layout.addWidget(self.remove_row_btn)
        table_edit_controls_layout.addWidget(self.add_col_btn)
        table_edit_controls_layout.addWidget(self.remove_col_btn)
        table_edit_controls_layout.addStretch()
        table_edit_controls_layout.addWidget(self.table_custom_font_chk)

        table_editor_layout.addLayout(table_edit_controls_layout)

        self.table_editor = QTableWidget()
        self.table_editor.setStyleSheet("QTableWidget { background-color: palette(base); }")
        self.table_editor.horizontalHeader().setSectionsClickable(True)
        self.table_editor.verticalHeader().setSectionsClickable(True)
        self.table_editor.horizontalHeader().sectionDoubleClicked.connect(self.edit_table_header)
        self.table_editor.verticalHeader().sectionDoubleClicked.connect(self.edit_table_header)
        self.table_editor.itemChanged.connect(self._on_table_item_changed)

        table_editor_layout.addWidget(self.table_editor)

        save_table_btn = QPushButton("Save Current Table")
        save_table_btn.clicked.connect(self.save_grammar_table)
        table_editor_layout.addWidget(save_table_btn)

        tables_layout.addWidget(table_editor_frame)

        return tables_frame

    def load_grammar_rules(self):
        keep_index = self.current_section_index or 0
        self._populate_section_list(select_index=keep_index)

    def save_grammar_rules(self):
        self.autosave_timer.stop()
        self.backend.grammar.save()
        self.save_status_label.setText("All changes saved")

    def _autosave_rules(self):
        if self.backend.db is None or self.backend.db.conn is None:
            return
        self.backend.grammar.save()
        self.save_status_label.setText("All changes saved")

    def _populate_section_list(self, select_index=0):
        sections = self.backend.grammar.get_sections()
        self._loading = True
        self.section_list.clear()
        for section in sections:
            self.section_list.addItem(section["title"])
        self._loading = False

        if sections:
            select_index = max(0, min(select_index, len(sections) - 1))
            self.section_list.setCurrentRow(select_index)

        if hasattr(self, "chapter_search") and self.chapter_search.text():
            self._filter_section_list(self.chapter_search.text())

    def _filter_section_list(self, query: str):
        q = query.strip().lower()
        for idx in range(self.section_list.count()):
            item = self.section_list.item(idx)
            item.setHidden(bool(q) and q not in item.text().lower())

    def _on_section_selected(self, row):
        section = self.backend.grammar.get_section(row)
        if section is None:
            self.current_section_index = None
            self.chapter_title_label.setText("Chapter: —")
            return

        self.current_section_index = row
        content = section.get("content", "")
        title = section.get("title", "Untitled")

        self.chapter_title_label.setText(f"Chapter: {title}")

        self._loading = True
        self.editor.setPlainText(content)
        self._loading = False

        self._update_word_count(content)
        self._update_preview(content)

    def _add_section(self):
        title, ok = QInputDialog.getText(self, "New Chapter", "Chapter title:")
        if not ok or not title.strip():
            return

        try:
            self.backend.record_undo("Add chapter", domains=("grammar",))
            self.backend.grammar.add_section(title)
        except ValueError as e:
            QMessageBox.warning(self, "Duplicate", str(e))
            return

        self._populate_section_list(select_index=len(self.backend.grammar.get_sections()) - 1)
        self.editor.setFocus()
        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

    def _rename_section(self):
        row = self.section_list.currentRow()
        section = self.backend.grammar.get_section(row)
        if section is None:
            return

        title, ok = QInputDialog.getText(self, "Rename Chapter", "Chapter title:", text=section["title"])
        if not ok or not title.strip():
            return

        try:
            self.backend.grammar.rename_section(row, title)
        except ValueError as e:
            QMessageBox.warning(self, "Duplicate", str(e))
            return

        self._populate_section_list(select_index=row)

    def _duplicate_section(self):
        row = self.section_list.currentRow()
        if self.backend.grammar.get_section(row) is None:
            return

        self.backend.grammar.duplicate_section(row)
        self._populate_section_list(select_index=row + 1)

    def _delete_section(self):
        row = self.section_list.currentRow()
        section = self.backend.grammar.get_section(row)
        if section is None:
            return

        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Delete chapter '{section['title']}'? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self.backend.record_undo(f"Delete chapter '{section['title']}'", domains=("grammar",))
        next_index = self.backend.grammar.delete_section(row)
        self._populate_section_list(select_index=next_index)
        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

    def _move_section(self, direction: int):
        row = self.section_list.currentRow()
        if row < 0:
            return

        new_row = self.backend.grammar.move_section(row, direction)
        if new_row != row:
            self._populate_section_list(select_index=new_row)

    def _on_editor_text_changed(self):
        if self._loading or self.current_section_index is None:
            return

        text = self.editor.toPlainText()
        self.backend.grammar.update_section_content(self.current_section_index, text, persist=False)
        self.save_status_label.setText("Unsaved changes...")
        self._update_word_count(text)

        self.preview_debounce_timer.start()
        self.autosave_timer.start()

    def _render_debounced_preview(self):
        if self.current_section_index is None:
            return

        self._update_preview(self.editor.toPlainText())

    def set_ui_zoom(self, zoom_percent: int):
        if hasattr(self.preview, "setZoomFactor"):
            try:
                self.preview.setZoomFactor(max(0.5, min(2.5, zoom_percent / 100.0)))
            except Exception:
                pass

    def append_markdown_to_chapter(self, chapter_index: int, markdown_block: str):
        sec = self.backend.grammar.get_section(chapter_index)
        if sec is None:
            return

        self.backend.record_undo(f"Insert into '{sec['title']}'", domains=("grammar",))
        existing = sec.get("content", "")
        sep = "\n\n" if existing and not existing.endswith("\n") else ("\n" if existing else "")
        updated = f"{existing}{sep}{markdown_block.strip()}\n"
        self.backend.grammar.update_section_content(chapter_index, updated, persist=True)
        if self.current_section_index == chapter_index:
            self._loading = True
            self.editor.setPlainText(updated)
            self._loading = False
            self._update_word_count(updated)
            self._update_preview(updated)
            self.save_status_label.setText("All changes saved")
        else:
            self.section_list.setCurrentRow(chapter_index)

        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

    def _update_word_count(self, text: str):
        words, chars = self.backend.grammar.count_words_and_chars(text)
        self.word_count_label.setText(f"{words:,} words  •  {chars:,} chars")

    def _update_preview(self, markdown_text: str):
        full_html = self.backend.render_notes_html(markdown_text, is_dark_mode=self.is_dark_mode)
        images_dir = str(self.backend.projects.get_images_dir())
        base_url = QUrl.fromLocalFile(images_dir + os.sep)
        self.preview.setHtml(full_html, base_url)

    def _wrap_selection(self, prefix, suffix=None):
        suffix = suffix if suffix is not None else prefix
        cursor = self.editor.textCursor()

        if cursor.hasSelection():
            text = cursor.selectedText().replace("\u2029", "\n")
            cursor.insertText(f"{prefix}{text}{suffix}")
        else:
            pos = cursor.position()
            cursor.insertText(f"{prefix}{suffix}")
            cursor.setPosition(pos + len(prefix))
            self.editor.setTextCursor(cursor)

        self.editor.setFocus()

    def _insert_heading(self, level):
        cursor = self.editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.StartOfLine)
        cursor.insertText("#" * level + " ")
        self.editor.setFocus()

    def _insert_gloss_template(self):
        self.editor.insertPlainText(build_gloss_block_template())
        self.editor.setFocus()

    def _insert_callout(self, kind: str):
        self.editor.insertPlainText(build_callout_template(kind))
        self.editor.setFocus()

    def _toggle_bullet_list(self):
        cursor = self.editor.textCursor()
        if not cursor.hasSelection():
            cursor.movePosition(QTextCursor.MoveOperation.StartOfLine)
            cursor.insertText("- ")
            self.editor.setFocus()
            return

        doc = self.editor.document()
        start_block = doc.findBlock(cursor.selectionStart())
        end_block = doc.findBlock(cursor.selectionEnd())

        blocks = []
        block = start_block
        while block.isValid():
            blocks.append(block)
            if block == end_block:
                break

            block = block.next()

        edit_cursor = QTextCursor(doc)
        edit_cursor.beginEditBlock()
        for b in blocks:
            line_cursor = QTextCursor(b)
            line_cursor.movePosition(QTextCursor.MoveOperation.StartOfLine)
            line_cursor.insertText("- ")

        edit_cursor.endEditBlock()
        self.editor.setFocus()

    def _init_ipa_picker(self):
        self._ipa_picker: IPAPickerPopup | None = None

    @property
    def ipa_picker(self) -> IPAPickerPopup:
        if self._ipa_picker is None:
            self._ipa_picker = IPAPickerPopup(self, toggle_button=self.ipa_btn)
            self._ipa_picker.character_selected.connect(self._insert_ipa_character)
        return self._ipa_picker

    def _toggle_ipa_picker(self):
        if self._ipa_picker is not None and self._ipa_picker.isVisible():
            self._ipa_picker.hide()
            return

        picker = self.ipa_picker
        button_pos = self.ipa_btn.mapToGlobal(QPoint(0, 0))
        picker.move(button_pos.x(), button_pos.y() + self.ipa_btn.height())
        picker.show()

    def _insert_ipa_character(self, character):
        self.editor.insertPlainText(character)
        self.editor.setFocus()

    def hideEvent(self, event):
        if self._ipa_picker is not None and self._ipa_picker.isVisible():
            self._ipa_picker.hide()
        super().hideEvent(event)

    def _insert_image(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Insert Image", "", "Images (*.png *.jpg *.jpeg *.gif *.bmp *.webp)"
        )

        if not file_path:
            return

        dest_name = self.backend.projects.import_image(file_path)
        default_alt = os.path.splitext(dest_name)[0]
        alt_text, ok = QInputDialog.getText(
            self, "Image Alt Text", "Enter a short description:", text=default_alt
        )

        if not ok or not alt_text.strip():
            alt_text = default_alt

        self.editor.insertPlainText(f"![{alt_text}]({dest_name})")

    def handle_clipboard_image(self, mime_data):
        image = mime_data.imageData()
        qimage = image if isinstance(image, QImage) else QImage(image)
        if qimage is None or qimage.isNull():
            return

        name, ok = QInputDialog.getText(self, "Name Pasted Image", "Enter a name for this image:")
        if not ok or not name.strip():
            return

        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        qimage.save(buf, "PNG")
        png_bytes = bytes(buf.data())
        buf.close()

        filename = self.backend.projects.save_image_bytes(name.strip(), png_bytes, ext=".png")
        alt = os.path.splitext(filename)[0]
        self.editor.insertPlainText(f"![{alt}]({filename})")

    def _open_gloss_dialog(self):
        dialog = GlossDialog(self)
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                gloss_text = dialog.get_markdown().strip()
                self.editor.insertPlainText(f"\n::: gloss\n{gloss_text}\n:::\n")
        finally:
            dialog.deleteLater()

    def _insert_table_macro(self):
        table_names = self.backend.grammar.list_tables()
        if not table_names:
            QMessageBox.information(self, "No Tables", "Create a grammar table first.")
            return

        name, ok = QInputDialog.getItem(self, "Insert Table", "Choose a table to embed:", table_names, 0, False)
        if ok and name:
            self.editor.insertPlainText(f"{{{{table:{name}}}}}")

    def _insert_word_macro(self):
        entries = self.backend.filter_dictionary()
        if not entries:
            QMessageBox.information(self, "Empty Dictionary", "Add words to your dictionary first.")
            return

        picker = WordPickerDialog(
            entries, title="Cite Dictionary Word", prompt="Choose a word to cite in your chapter ({{w:word}}):",
            parent=self
        )
        try:
            if picker.exec() and picker.selected_word:
                self.editor.insertPlainText(f"{{{{w:{picker.selected_word['conlang']}}}}}")
                self.editor.setFocus()
        finally:
            picker.deleteLater()

    def _export_chapter_html(self):
        if self.current_section_index is None:
            return

        section = self.backend.grammar.get_section(self.current_section_index)
        title = section["title"] if section else "chapter"
        file_path, _ = QFileDialog.getSaveFileName(self, "Export Chapter as HTML", f"{title}.html", "HTML Files (*.html)")
        if not file_path:
            return

        try:
            html_doc = self.backend.render_notes_html(self.editor.toPlainText(), is_dark_mode=self.is_dark_mode)
            Path(file_path).write_text(html_doc, encoding="utf-8")
            if hasattr(self.main_app, "show_status"):
                self.main_app.show_status(f"Exported chapter '{title}' to HTML.")
        except OSError as e:
            QMessageBox.critical(self, "Export Error", f"Could not save HTML:\n{e}")

    def _export_chapter_markdown(self):
        if self.current_section_index is None:
            return

        section = self.backend.grammar.get_section(self.current_section_index)
        title = section["title"] if section else "chapter"
        file_path, _ = QFileDialog.getSaveFileName(self, "Export Chapter as Markdown", f"{title}.md", "Markdown Files (*.md)")
        if not file_path:
            return

        try:
            Path(file_path).write_text(self.editor.toPlainText(), encoding="utf-8")
            if hasattr(self.main_app, "show_status"):
                self.main_app.show_status(f"Exported chapter '{title}' to Markdown.")
        except OSError as e:
            QMessageBox.critical(self, "Export Error", f"Could not save Markdown:\n{e}")

    def _export_chapter_pdf(self):
        if self.current_section_index is None:
            return

        section = self.backend.grammar.get_section(self.current_section_index)
        title = section["title"] if section else "chapter"
        file_path, _ = QFileDialog.getSaveFileName(self, "Export Chapter as PDF", f"{title}.pdf", "PDF Files (*.pdf)")
        if not file_path:
            return

        try:
            self.preview.page().printToPdf(file_path)
            if hasattr(self.main_app, "show_status"):
                self.main_app.show_status(f"Exporting chapter '{title}' to PDF...")
        except Exception as e:
            QMessageBox.critical(self, "PDF Export Error", f"Could not export PDF:\n{e}")

    def _export_full_reference(self):
        if hasattr(self.main_app, "export_language_reference"):
            self.main_app.export_language_reference()

    def update_grammar_table_listbox(self):
        self.table_listbox.clear()
        for table_name in self.backend.grammar.list_tables():
            self.table_listbox.addItem(table_name)

    def load_table_into_editor(self):
        selected_items = self.table_listbox.selectedItems()

        self._loading_table = True
        self.table_editor.clear()
        self.table_editor.setRowCount(0)
        self.table_editor.setColumnCount(0)

        if not selected_items:
            self._loading_table = False
            return

        table_name = selected_items[0].text()
        table_data = self.backend.grammar.get_table(table_name)
        if not table_data:
            self._loading_table = False
            return

        data = table_data.get("data", [[]])
        row_headers = table_data.get("row_headers", [])
        col_headers = table_data.get("col_headers", [])

        num_rows = len(data)
        num_cols = len(data[0]) if num_rows > 0 else 0

        self.table_editor.setRowCount(num_rows)
        self.table_editor.setColumnCount(num_cols)
        self.table_editor.setVerticalHeaderLabels(row_headers)
        self.table_editor.setHorizontalHeaderLabels(col_headers)

        for r_idx, row in enumerate(data):
            padded = list(row) + [""] * max(0, num_cols - len(row))
            for c_idx, cell_content in enumerate(padded):
                self.table_editor.setItem(r_idx, c_idx, QTableWidgetItem(str(cell_content)))

        self._loading_table = False

    def _on_table_item_changed(self, _item):
        if not self._loading_table:
            self.table_autosave_timer.start()

    def _autosave_current_table(self):
        if self.backend.db is None or self.backend.db.conn is None:
            return
        if self.table_listbox.selectedItems():
            self.save_grammar_table(silent=True)

    def save_grammar_table(self, silent=False):
        selected_items = self.table_listbox.selectedItems()
        if not selected_items:
            if not silent:
                QMessageBox.warning(self, "No Table Selected", "Please select a table to save.")
            return

        table_name = selected_items[0].text()
        num_rows = self.table_editor.rowCount()
        num_cols = self.table_editor.columnCount()

        new_data = []
        new_row_headers = []
        new_col_headers = []

        for r in range(num_rows):
            header_item = self.table_editor.verticalHeaderItem(r)
            new_row_headers.append(header_item.text() if header_item else str(r + 1))
            row_data = []
            for c in range(num_cols):
                item = self.table_editor.item(r, c)
                row_data.append(item.text() if item and item.text() is not None else "")
            new_data.append(row_data)

        for c in range(num_cols):
            header_item = self.table_editor.horizontalHeaderItem(c)
            new_col_headers.append(header_item.text() if header_item else f"Col {c + 1}")

        self.backend.grammar.save_table(table_name, new_data, new_row_headers, new_col_headers)
        if self.current_section_index is not None:
            self._update_preview(self.editor.toPlainText())

    def create_grammar_table(self):
        table_name, ok = QInputDialog.getText(self, "Create Table", "Enter a name for the new table:")
        if not ok or not table_name.strip():
            return

        table_name = table_name.strip()
        if self.backend.grammar.get_table(table_name) is not None:
            QMessageBox.warning(self, "Duplicate", f"A table named '{table_name}' already exists.")
            return

        num_rows, ok_r = QInputDialog.getInt(self, "Create Table", "Enter number of rows:", 3, 1, 100)
        if not ok_r:
            return

        num_cols, ok_c = QInputDialog.getInt(self, "Create Table", "Enter number of columns:", 3, 1, 100)
        if not ok_c:
            return

        self.backend.grammar.create_table(table_name, num_rows, num_cols)
        self.update_grammar_table_listbox()

        items = self.table_listbox.findItems(table_name, Qt.MatchFlag.MatchExactly)
        if items:
            self.table_listbox.setCurrentItem(items[0])

    def delete_grammar_table(self):
        selected_items = self.table_listbox.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "No Table Selected", "Please select a table to delete.")
            return

        table_name = selected_items[0].text()
        reply = QMessageBox.question(
            self, "Confirm Delete", f"Are you sure you want to delete the table '{table_name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self.backend.record_undo(f"Delete table '{table_name}'", domains=("grammar",))
            self.backend.grammar.delete_table(table_name)
            self.update_grammar_table_listbox()
            self.table_editor.clear()
            self.table_editor.setRowCount(0)
            self.table_editor.setColumnCount(0)
            if hasattr(self.main_app, "update_undo_redo_actions"):
                self.main_app.update_undo_redo_actions()

    def rename_grammar_table(self):
        selected_items = self.table_listbox.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "No Table Selected", "Please select a table to rename.")
            return

        old_name = selected_items[0].text()
        new_name, ok = QInputDialog.getText(self, "Rename Table", "New table name:", text=old_name)
        if not ok or not new_name.strip():
            return

        try:
            final_name = self.backend.grammar.rename_table(old_name, new_name)
        except (ValueError, KeyError) as e:
            QMessageBox.warning(self, "Rename Error", str(e))
            return

        self.update_grammar_table_listbox()
        items = self.table_listbox.findItems(final_name, Qt.MatchFlag.MatchExactly)
        if items:
            self.table_listbox.setCurrentItem(items[0])
        if self.current_section_index is not None:
            self._on_section_selected(self.current_section_index)

    def duplicate_grammar_table(self):
        selected_items = self.table_listbox.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "No Table Selected", "Please select a table to duplicate.")
            return

        source_name = selected_items[0].text()
        try:
            copy_name = self.backend.grammar.duplicate_table(source_name)
        except KeyError as e:
            QMessageBox.warning(self, "Duplicate Error", str(e))
            return

        self.update_grammar_table_listbox()
        items = self.table_listbox.findItems(copy_name, Qt.MatchFlag.MatchExactly)
        if items:
            self.table_listbox.setCurrentItem(items[0])

    def _apply_table_font(self, checked: bool | None = None):
        use_custom = self.table_custom_font_chk.isChecked() if checked is None else checked
        if use_custom and self.main_app.custom_qfont:
            self.table_editor.setFont(self.main_app.custom_qfont)
        else:
            self.table_editor.setFont(QApplication.font())

    def add_table_row(self):
        current_row = self.table_editor.currentRow()
        if current_row == -1:
            current_row = self.table_editor.rowCount()

        old_headers = [
            (self.table_editor.verticalHeaderItem(r).text() if self.table_editor.verticalHeaderItem(r) else str(r + 1))
            for r in range(self.table_editor.rowCount())
        ]

        self.table_editor.insertRow(current_row)
        old_headers.insert(current_row, f"Row {current_row + 1}")
        self.table_editor.setVerticalHeaderLabels(old_headers)
        self.table_autosave_timer.start()

    def remove_table_row(self):
        current_row = self.table_editor.currentRow()
        if current_row != -1:
            old_headers = [
                (self.table_editor.verticalHeaderItem(r).text() if self.table_editor.verticalHeaderItem(r) else str(r + 1))
                for r in range(self.table_editor.rowCount())
            ]
            self.table_editor.removeRow(current_row)
            del old_headers[current_row]
            self.table_editor.setVerticalHeaderLabels(old_headers)
            self.table_autosave_timer.start()

    def add_table_column(self):
        current_col = self.table_editor.currentColumn()

        if current_col == -1:
            current_col = self.table_editor.columnCount()

        old_headers = [
            (
                self.table_editor.horizontalHeaderItem(c).text() if self.table_editor.horizontalHeaderItem(c)
                else f"Header {c + 1}"
            )
            for c in range(self.table_editor.columnCount())
        ]
        self.table_editor.insertColumn(current_col)
        old_headers.insert(current_col, f"Header {current_col + 1}")
        self.table_editor.setHorizontalHeaderLabels(old_headers)
        self.table_autosave_timer.start()

    def remove_table_column(self):
        current_col = self.table_editor.currentColumn()
        if current_col != -1:
            old_headers = [
                (
                    self.table_editor.horizontalHeaderItem(c).text()
                    if self.table_editor.horizontalHeaderItem(c)
                    else f"Header {c + 1}"
                )
                for c in range(self.table_editor.columnCount())
            ]
            self.table_editor.removeColumn(current_col)
            del old_headers[current_col]
            self.table_editor.setHorizontalHeaderLabels(old_headers)
            self.table_autosave_timer.start()

    def edit_table_header(self, logical_index):
        sender = self.sender()
        if sender == self.table_editor.horizontalHeader():
            header_item = self.table_editor.horizontalHeaderItem(logical_index)
            old_text = header_item.text() if header_item else f"Header {logical_index + 1}"
            new_text, ok = QInputDialog.getText(self, "Edit Header", "Enter new column header:", text=old_text)
            if ok and new_text:
                self.table_editor.setHorizontalHeaderItem(logical_index, QTableWidgetItem(new_text))
                self.table_autosave_timer.start()

        elif sender == self.table_editor.verticalHeader():
            header_item = self.table_editor.verticalHeaderItem(logical_index)
            old_text = header_item.text() if header_item else str(logical_index + 1)
            new_text, ok = QInputDialog.getText(self, "Edit Header", "Enter new row header:", text=old_text)
            if ok and new_text:
                self.table_editor.setVerticalHeaderItem(logical_index, QTableWidgetItem(new_text))
                self.table_autosave_timer.start()

    def export_table_csv(self):
        selected_items = self.table_listbox.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "No Table Selected", "Please select a table to export.")
            return

        table_name = selected_items[0].text()
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Export Table", f"{table_name}.csv", "CSV Files (*.csv);;Markdown Files (*.md)"
        )
        if not file_path:
            return

        try:
            self.backend.grammar.export_table(table_name, file_path)
        except (OSError, KeyError) as e:
            QMessageBox.critical(self, "Export Failed", f"Could not write file: {e}")
            return

        QMessageBox.information(self, "Exported", f"Table '{table_name}' exported.")

    def import_table_csv(self):
        selected_items = self.table_listbox.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "No Table Selected", "Please select a table to import into.")
            return

        table_name = selected_items[0].text()
        file_path, _ = QFileDialog.getOpenFileName(self, "Import CSV", "", "CSV Files (*.csv)")
        if not file_path:
            return

        try:
            self.backend.grammar.import_table_csv(table_name, file_path)
        except ValueError as e:
            QMessageBox.warning(self, "Empty File", str(e))
            return
        except OSError as e:
            QMessageBox.critical(self, "Import Failed", f"Could not read file: {e}")
            return

        items = self.table_listbox.findItems(table_name, Qt.MatchFlag.MatchExactly)
        if items:
            self.table_listbox.setCurrentItem(items[0])
        else:
            self.load_table_into_editor()

        QMessageBox.information(self, "Imported", f"Table '{table_name}' updated from CSV.")

    def insert_table_into_section(self):
        selected_items = self.table_listbox.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "No Table Selected", "Please select a table to insert.")
            return

        if self.current_section_index is None:
            QMessageBox.warning(self, "No Chapter Selected", "Please select a chapter to insert into.")
            return

        table_name = selected_items[0].text()
        cursor = self.editor.textCursor()
        cursor.insertText(f"\n{{{{table:{table_name}}}}}\n")

    def update_theme(self, is_dark_mode: bool):
        self.is_dark_mode = is_dark_mode
        if hasattr(self, "highlighter"):
            self.highlighter.set_theme(is_dark_mode)
        if self.current_section_index is not None:
            self._update_preview(self.editor.toPlainText())

    def _show_syntax_help(self):
        dialog = QDialog(self)
        try:
            dialog.setWindowTitle("ConlangMark & Syntax Guide")
            dialog.resize(580, 540)
            layout = QVBoxLayout(dialog)

            browser = QTextBrowser()
            browser.setOpenExternalLinks(True)
            browser.setHtml(CONLANGMARK_SYNTAX_HELP_HTML)
            layout.addWidget(browser)

            close_btn = QPushButton("Close Guide")
            close_btn.clicked.connect(dialog.accept)
            layout.addWidget(close_btn)
            dialog.exec()
        finally:
            dialog.deleteLater()
