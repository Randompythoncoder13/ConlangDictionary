from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMenu, QMessageBox, QPushButton, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QTextEdit,
    QVBoxLayout, QWidget
)

from src.backend.translator_service import ADJ_ORDERS, WORD_ORDERS, TranslatorService
from src.frontend.desktop.dialogs import CapitalizationRulesDialog, PassThroughDialog


class TranslationTab(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.backend = main_app.backend
        self.last_result: dict | None = None

        self._build_ui()
        self.refresh_chapters()

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(6)

        controls = QHBoxLayout()

        controls.addWidget(QLabel("Direction:"))
        self.direction_combo = QComboBox()
        self.direction_combo.addItem("English → Conlang", "en_to_conlang")
        self.direction_combo.addItem("Conlang → English", "conlang_to_en")
        self.direction_combo.currentIndexChanged.connect(self._on_direction_changed)
        controls.addWidget(self.direction_combo)

        controls.addWidget(QLabel("Word Order:"))
        self.word_order_combo = QComboBox()
        self.word_order_combo.addItems(list(WORD_ORDERS))
        controls.addWidget(self.word_order_combo)

        controls.addWidget(QLabel("Adj Order:"))
        self.adj_order_combo = QComboBox()
        self.adj_order_combo.addItems(list(ADJ_ORDERS))
        controls.addWidget(self.adj_order_combo)

        cap_btn = QPushButton("Capitalization Rules...")
        cap_btn.setToolTip("Configure language-specific capitalization rules (sentence start, POS, tags, unicameral, etc.)")
        cap_btn.clicked.connect(self.open_capitalization_rules)
        controls.addWidget(cap_btn)

        pt_btn = QPushButton("Pass-Through Names...")
        pt_btn.setToolTip("Manage pass-through names/loanwords (or wrap inline as {Name} / @Name)")
        pt_btn.clicked.connect(self.open_pass_through_settings)
        controls.addWidget(pt_btn)

        self.custom_font_chk = QCheckBox("Conlang Font")
        self.custom_font_chk.toggled.connect(self._apply_output_font)
        controls.addWidget(self.custom_font_chk)

        controls.addStretch()

        translate_btn = QPushButton("Translate")
        translate_btn.clicked.connect(self.run_translation)
        controls.addWidget(translate_btn)

        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(self.clear_all)
        controls.addWidget(clear_btn)

        main_layout.addLayout(controls)

        io_splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(io_splitter, 1)

        in_box = QGroupBox("Source Text")
        in_layout = QVBoxLayout(in_box)
        self.source_edit = QTextEdit()
        self.source_edit.setAcceptRichText(False)
        self.source_edit.setPlaceholderText(
            "Enter English text to translate...\n"
            "Tips:\n"
            "• Natural inflections are detected automatically (e.g., 'dogs walked', 'we were standing', 'river's flow').\n"
            "• Add explicit morphology tags with dots: 'dog.PL', 'walk.PST.1SG', 'house.GEN'.\n"
            "• Pass through names without [[brackets]] using {Alice}, {New York}, @Alice, or 'Pass-Through Names...'.\n"
            "• Words not in your dictionary appear in brackets like [[this]]."
        )
        in_layout.addWidget(self.source_edit, 1)
        io_splitter.addWidget(in_box)

        out_box = QGroupBox("Translation Output")
        out_layout = QVBoxLayout(out_box)

        self.output_tabs = QTabWidget()
        self.output_tabs.setDocumentMode(False)

        self.output_edit = QTextEdit()
        self.output_edit.setReadOnly(True)
        self.output_edit.setPlaceholderText("Translated text will appear here...")
        self.output_tabs.addTab(self.output_edit, "Translation")

        self.ipa_output_edit = QTextEdit()
        self.ipa_output_edit.setReadOnly(True)
        self.ipa_output_edit.setPlaceholderText("IPA pronunciation transcription will appear here...")
        self.output_tabs.addTab(self.ipa_output_edit, "IPA")

        self.morphemes_output_edit = QTextEdit()
        self.morphemes_output_edit.setReadOnly(True)
        self.morphemes_output_edit.setPlaceholderText("Morpheme-by-morpheme segmentation will appear here...")
        self.output_tabs.addTab(self.morphemes_output_edit, "Morphemes")

        self.gloss_output_edit = QTextEdit()
        self.gloss_output_edit.setReadOnly(True)
        self.gloss_output_edit.setPlaceholderText("Interlinear Leipzig gloss will appear here...")
        self.output_tabs.addTab(self.gloss_output_edit, "Gloss")

        self.tokens_table = QTableWidget(0, 6)
        self.tokens_table.setHorizontalHeaderLabels(
            ["Source", "Translated", "Morphemes", "Gloss", "Applied Rules", "Status"]
        )
        self.tokens_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tokens_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tokens_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tokens_table.customContextMenuRequested.connect(self._show_breakdown_context_menu)
        self.tokens_table.verticalHeader().setVisible(False)
        for col in range(6):
            self.tokens_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        self.output_tabs.addTab(self.tokens_table, "Breakdown")

        out_layout.addWidget(self.output_tabs, 1)

        footer_row = QHBoxLayout()
        copy_out_btn = QPushButton("Copy Current Tab")
        copy_out_btn.clicked.connect(self._copy_active_output)
        footer_row.addWidget(copy_out_btn)
        footer_row.addStretch()
        self.unknown_badge = QLabel("")
        self.unknown_badge.setStyleSheet("color: #d97706; font-weight: 600;")
        footer_row.addWidget(self.unknown_badge)
        out_layout.addLayout(footer_row)

        io_splitter.addWidget(out_box)
        io_splitter.setSizes([430, 560])

        export_box = QGroupBox("Export to Notes")
        export_layout = QHBoxLayout(export_box)

        export_layout.addWidget(QLabel("Title:"))
        self.export_title_edit = QLineEdit()
        self.export_title_edit.setPlaceholderText("Translation")
        self.export_title_edit.setMaximumWidth(180)
        export_layout.addWidget(self.export_title_edit)

        export_layout.addWidget(QLabel("Chapter:"))
        self.chapter_combo = QComboBox()
        self.chapter_combo.setMinimumWidth(150)
        export_layout.addWidget(self.chapter_combo)

        btn_export_block = QPushButton("Export as Conlang Text Block")
        btn_export_block.clicked.connect(lambda: self.export_to_notes("block"))
        export_layout.addWidget(btn_export_block)

        btn_export_gloss = QPushButton("Export as Interlinear Gloss")
        btn_export_gloss.clicked.connect(lambda: self.export_to_notes("gloss"))
        export_layout.addWidget(btn_export_gloss)

        export_layout.addStretch()
        main_layout.addWidget(export_box)

    def open_capitalization_rules(self):
        dlg = CapitalizationRulesDialog(self.backend, parent=self)
        try:
            if dlg.exec() == QDialog.DialogCode.Accepted:
                if hasattr(self.main_app, "update_undo_redo_actions"):
                    self.main_app.update_undo_redo_actions()
                if self.source_edit.toPlainText().strip():
                    self.run_translation()
                if hasattr(self.main_app, "show_status"):
                    self.main_app.show_status("Updated language capitalization rules.")
        finally:
            dlg.deleteLater()

    def open_pass_through_settings(self):
        dlg = PassThroughDialog(self.backend, parent=self)
        try:
            if dlg.exec() == QDialog.DialogCode.Accepted:
                if hasattr(self.main_app, "update_undo_redo_actions"):
                    self.main_app.update_undo_redo_actions()
                if self.source_edit.toPlainText().strip():
                    self.run_translation()
                if hasattr(self.main_app, "show_status"):
                    self.main_app.show_status("Updated pass-through names list.")
        finally:
            dlg.deleteLater()

    def _show_breakdown_context_menu(self, pos):
        index = self.tokens_table.indexAt(pos)
        if not index.isValid():
            return

        row = index.row()
        src_item = self.tokens_table.item(row, 0)
        status_item = self.tokens_table.item(row, 5)
        if not src_item or not status_item:
            return

        word = src_item.text().strip()
        if not word:
            return

        menu = QMenu(self)
        if "Unknown" in status_item.text():
            act = QAction(f"Add '{word}' to Pass-Through Names", self)
            act.triggered.connect(lambda: self._add_word_to_pass_through(word))
            menu.addAction(act)
        elif status_item.text() == "Pass-through":
            act = QAction(f"Remove '{word}' from Saved Pass-Through Names", self)
            act.triggered.connect(lambda: self._remove_word_from_pass_through(word))
            menu.addAction(act)

        if menu.actions():
            menu.exec(self.tokens_table.viewport().mapToGlobal(pos))

    def _add_word_to_pass_through(self, word: str):
        self.backend.record_undo(f"Pass through '{word}'", domains=("morphology",))
        self.backend.morphology.add_pass_through_word(word, persist=True)
        self.run_translation()
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Added '{word}' to pass-through names.")

    def _remove_word_from_pass_through(self, word: str):
        self.backend.record_undo(f"Remove pass-through '{word}'", domains=("morphology",))
        self.backend.morphology.remove_pass_through_word(word, persist=True)
        self.run_translation()

    def _on_direction_changed(self):
        is_en_to_con = self.direction_combo.currentData() == "en_to_conlang"
        self.word_order_combo.setEnabled(is_en_to_con)
        self.adj_order_combo.setEnabled(is_en_to_con)
        if is_en_to_con:
            self.source_edit.setPlaceholderText(
                "Enter English text (e.g., 'the dogs walked' or 'dog.PL walk.PST.1SG'). "
                "Unknown words will be put in [[brackets]]."
            )
        else:
            self.source_edit.setPlaceholderText(
                "Enter Conlang text to analyze using your dictionary & morphology rules..."
            )
        self._apply_output_font()

    def _apply_output_font(self):
        use_custom = self.custom_font_chk.isChecked() and self.main_app.custom_qfont is not None
        is_en_to_con = self.direction_combo.currentData() == "en_to_conlang"
        if use_custom and is_en_to_con:
            self.output_edit.setFont(self.main_app.custom_qfont)
            self.source_edit.setFont(QApplication.font())
        elif use_custom and not is_en_to_con:
            self.source_edit.setFont(self.main_app.custom_qfont)
            self.output_edit.setFont(QApplication.font())
        else:
            self.source_edit.setFont(QApplication.font())
            self.output_edit.setFont(QApplication.font())

    def refresh_chapters(self):
        cur_idx = self.chapter_combo.currentIndex()
        self.chapter_combo.clear()

        for idx, sec in enumerate(self.backend.grammar.get_sections()):
            self.chapter_combo.addItem(sec.get("title", f"Chapter {idx + 1}"), idx)

        if 0 <= cur_idx < self.chapter_combo.count():
            self.chapter_combo.setCurrentIndex(cur_idx)

    def refresh_font(self):
        self._apply_output_font()

    def run_translation(self):
        text = self.source_edit.toPlainText().strip()
        direction = self.direction_combo.currentData() or "en_to_conlang"
        if direction == "en_to_conlang":
            res = self.backend.translator.translate_en_to_conlang(
                text, word_order=self.word_order_combo.currentText(), adj_order=self.adj_order_combo.currentText()
            )
        else:
            res = self.backend.translator.translate_conlang_to_en(text)

        self.last_result = res
        self.output_edit.setPlainText(res["translated_text"])
        self.ipa_output_edit.setPlainText(f"/{res['ipa_line']}/" if res["ipa_line"] else "")
        self.morphemes_output_edit.setPlainText(res["morpheme_line"])

        if res["translated_text"]:
            conlang_line = res["source_text"] if direction == "conlang_to_en" else res["translated_text"]
            english_line = res["translated_text"] if direction == "conlang_to_en" else res["source_text"]
            gloss_preview = (
                f"{conlang_line}\n"
                f"{res['morpheme_line']}\n"
                f"{res['gloss_line']}\n"
                f'"{english_line}"'
            )
            self.gloss_output_edit.setPlainText(gloss_preview)
        else:
            self.gloss_output_edit.clear()

        unk = res.get("unknown_words", [])
        if unk:
            self.unknown_badge.setText(f"{len(unk)} untranslated word(s): {', '.join(unk[:5])}")
        else:
            self.unknown_badge.setText("")

        self.tokens_table.setRowCount(0)
        for tok in res.get("tokens", []):
            r = self.tokens_table.rowCount()
            self.tokens_table.insertRow(r)
            self.tokens_table.setItem(r, 0, QTableWidgetItem(tok["source"]))
            self.tokens_table.setItem(r, 1, QTableWidgetItem(tok["output"]))
            self.tokens_table.setItem(r, 2, QTableWidgetItem(tok["morphemes"]))
            self.tokens_table.setItem(r, 3, QTableWidgetItem(tok["gloss"]))
            self.tokens_table.setItem(r, 4, QTableWidgetItem(", ".join(tok.get("applied_rules", [])) or "—"))
            status_txt = (
                "Pass-through" if tok.get("pass_through") else ("Matched" if tok["matched"] else "Unknown [[...]]")
            )
            self.tokens_table.setItem(r, 5, QTableWidgetItem(status_txt))

    def clear_all(self):
        self.source_edit.clear()
        self.output_edit.clear()
        self.ipa_output_edit.clear()
        self.morphemes_output_edit.clear()
        self.gloss_output_edit.clear()
        self.unknown_badge.setText("")
        self.tokens_table.setRowCount(0)
        self.last_result = None

    def _copy_active_output(self):
        idx = self.output_tabs.currentIndex()
        txt = ""
        if idx == 0:
            txt = self.output_edit.toPlainText().strip()
        elif idx == 1:
            txt = self.ipa_output_edit.toPlainText().strip()
        elif idx == 2:
            txt = self.morphemes_output_edit.toPlainText().strip()
        elif idx == 3:
            txt = self.gloss_output_edit.toPlainText().strip()
        elif idx == 4:
            rows = []
            for r in range(self.tokens_table.rowCount()):
                cells = [
                    (self.tokens_table.item(r, c).text() if self.tokens_table.item(r, c) else "")
                    for c in range(self.tokens_table.columnCount())
                ]
                rows.append("\t".join(cells))
            txt = "\n".join(rows)

        if txt:
            QApplication.clipboard().setText(txt)
            tab_label = self.output_tabs.tabText(idx)
            if hasattr(self.main_app, "show_status"):
                self.main_app.show_status(f"Copied {tab_label} to clipboard.")

    def export_to_notes(self, mode: str):
        if not self.last_result or not self.last_result.get("translated_text"):
            if self.source_edit.toPlainText().strip():
                self.run_translation()
            if not self.last_result or not self.last_result.get("translated_text"):
                QMessageBox.information(self, "Nothing to Export", "Translate some text first.")
                return

        self.refresh_chapters()
        if self.chapter_combo.count() == 0:
            QMessageBox.warning(self, "No Chapters", "Create a chapter in the Notes tab first.")
            return

        chapter_idx = self.chapter_combo.currentData()
        title = self.export_title_edit.text().strip() or "Translation"

        if mode == "gloss":
            md = TranslatorService.format_as_gloss_block(self.last_result, title=title)
            label = "Interlinear Gloss"
        else:
            md = TranslatorService.format_as_conlang_block(self.last_result, title=title)
            label = "Conlang Text Block"

        if hasattr(self.main_app, "tab_grammar"):
            self.main_app.tab_grammar.append_markdown_to_chapter(chapter_idx, md)
        else:
            sec = self.backend.grammar.get_section(chapter_idx)
            if sec is not None:
                existing = sec.get("content", "")
                self.backend.grammar.update_section_content(chapter_idx, f"{existing}\n{md}", persist=True)

        chap_name = self.chapter_combo.currentText()
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Exported {label} to Notes chapter '{chap_name}'.")
        QMessageBox.information(self, "Exported to Notes", f"Added {label} to chapter '{chap_name}'.")
