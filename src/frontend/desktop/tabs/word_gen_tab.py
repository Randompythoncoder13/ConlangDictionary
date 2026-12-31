from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QMessageBox,
    QScrollArea,
    QFrame,
    QComboBox,
    QCheckBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QApplication,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

from src.backend.help_content import SUPPORT_LINKS
from src.frontend.desktop.dialogs import WarningDialog

IPA_VOWEL_CHARS = set("aeiouyæøœɑɒɛɜɪɔʊʌəɨʉɯɘɵɐ")


class WordGenTab(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.backend = main_app.backend
        self._last_generated_words: list[str] = []

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #dc2626; font-weight: 600; padding: 4px;")
        self.error_label.setWordWrap(True)
        self.error_label.hide()

        main_layout = QHBoxLayout(self)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_widget = QWidget()

        self.content_layout = QVBoxLayout(scroll_widget)
        scroll_area.setWidget(scroll_widget)
        main_layout.addWidget(scroll_area)

        # --- Top Header + Collapsible Cheat Sheet ---
        header_row = QHBoxLayout()
        label = QLabel(f"Kozuka-style Word Generator — Syntax docs: {SUPPORT_LINKS['kozuka_help']}")
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        header_row.addWidget(label, 1)

        self.cheat_btn = QPushButton("Syntax Cheat Sheet ▾")
        self.cheat_btn.setCheckable(True)
        self.cheat_btn.toggled.connect(self._toggle_cheat_sheet)
        header_row.addWidget(self.cheat_btn)
        self.content_layout.addLayout(header_row)

        self.cheat_sheet = QLabel(
            "<b>Choices:</b> <code>p/t/k</code>  •  "
            "<b>Reference:</b> <code>{C}{V}</code>  •  "
            "<b>Optional (50%):</b> <code>(s)</code>  •  "
            "<b>Group:</b> <code>[a/i]</code>  •  "
            "<b>Weight:</b> <code>a*3/e*2/u</code>  •  "
            "<b>Exclude substring (in Main Pattern):</b> <code>{C}{V}{C}^kk^tt</code>"
        )
        self.cheat_sheet.setWordWrap(True)
        self.cheat_sheet.setStyleSheet(
            "padding: 8px; border: 1px solid palette(mid); border-radius: 6px; background: palette(window);"
        )
        self.cheat_sheet.hide()
        self.content_layout.addWidget(self.cheat_sheet)
        self.content_layout.addWidget(self.error_label)

        # --- Patterns Section ---
        patterns_group = QGroupBox("Phoneme / Syllable Patterns")
        patterns_layout = QVBoxLayout(patterns_group)

        self.pattern_rows_layout = QVBoxLayout()
        patterns_layout.addLayout(self.pattern_rows_layout)

        pat_btn_row = QHBoxLayout()
        add_pattern_button = QPushButton("+ Add Pattern Row")
        add_pattern_button.clicked.connect(lambda: self.add_pattern_row())
        pat_btn_row.addWidget(add_pattern_button)

        from_alpha_btn = QPushButton("Fill C / V from Custom Alphabet")
        from_alpha_btn.setToolTip("Automatically populate Consonant (C) and Vowel (V) classes from your Alphabet tab")
        from_alpha_btn.clicked.connect(self.load_from_alphabet)
        pat_btn_row.addWidget(from_alpha_btn)
        pat_btn_row.addStretch()
        patterns_layout.addLayout(pat_btn_row)

        self.content_layout.addWidget(patterns_group)

        # --- Main Pattern & Options ---
        main_pattern_layout = QHBoxLayout()
        main_pattern_layout.addWidget(QLabel("Main Pattern:"))
        self.main_pattern_input = QLineEdit()
        self.main_pattern_input.setPlaceholderText("e.g., {C}{V}({C}){V}({C})^aa^ii")
        self.main_pattern_input.returnPressed.connect(self.generate_output)
        main_pattern_layout.addWidget(self.main_pattern_input, 1)
        self.content_layout.addLayout(main_pattern_layout)

        # --- Controls & Presets (Responsive Grid) ---
        gen_box = QGroupBox("Generation & Presets")
        gen_layout = QGridLayout(gen_box)

        gen_layout.addWidget(QLabel("Count:"), 0, 0)
        self.num_words_input = QLineEdit("100")
        self.num_words_input.setFixedWidth(75)
        gen_layout.addWidget(self.num_words_input, 0, 1)

        self.exclude_existing_chk = QCheckBox("Exclude words already in dictionary")
        self.exclude_existing_chk.setChecked(True)
        gen_layout.addWidget(self.exclude_existing_chk, 0, 2, 1, 2)

        self.use_custom_font_chk = QCheckBox("Preview in Custom Font")
        self.use_custom_font_chk.toggled.connect(self._render_output_table)
        gen_layout.addWidget(self.use_custom_font_chk, 0, 4)

        generate_button = QPushButton(QIcon.fromTheme("view-refresh"), "Generate Words")
        generate_button.clicked.connect(self.generate_output)
        gen_layout.addWidget(generate_button, 1, 0, 1, 2)

        self.pattern_save_name = QLineEdit()
        self.pattern_save_name.setPlaceholderText("Preset name...")
        gen_layout.addWidget(self.pattern_save_name, 1, 2)

        save_pattern_button = QPushButton("Save Preset")
        save_pattern_button.clicked.connect(self.save_pattern)
        gen_layout.addWidget(save_pattern_button, 1, 3)

        preset_load_row = QHBoxLayout()
        self.pattern_load_box = QComboBox()
        self.pattern_load_box.addItems(self.backend.word_generator.list_preset_names())
        load_pattern_button = QPushButton("Load")
        load_pattern_button.clicked.connect(self.load_pattern)
        delete_pattern_button = QPushButton("Delete")
        delete_pattern_button.clicked.connect(self.delete_pattern)
        preset_load_row.addWidget(self.pattern_load_box, 1)
        preset_load_row.addWidget(load_pattern_button)
        preset_load_row.addWidget(delete_pattern_button)
        gen_layout.addLayout(preset_load_row, 1, 4)

        gen_layout.setColumnStretch(2, 1)
        gen_layout.setColumnStretch(4, 2)
        self.content_layout.addWidget(gen_box)

        # --- Output Table & Action Bar ---
        out_header = QHBoxLayout()
        self.output_count_label = QLabel("Generated Words (double-click any word to add to Dictionary):")
        self.output_count_label.setStyleSheet("font-weight: 600;")
        out_header.addWidget(self.output_count_label)
        out_header.addStretch()

        copy_sel_btn = QPushButton("Copy Selected")
        copy_sel_btn.clicked.connect(self.copy_selected_words)
        copy_all_btn = QPushButton("Copy All")
        copy_all_btn.clicked.connect(self.copy_all_words)
        add_sel_btn = QPushButton("Add Selected to Dictionary...")
        add_sel_btn.clicked.connect(self.add_selected_to_dictionary)
        out_header.addWidget(copy_sel_btn)
        out_header.addWidget(copy_all_btn)
        out_header.addWidget(add_sel_btn)
        self.content_layout.addLayout(out_header)

        self.gen_output_table = QTableWidget(0, 3)
        self.gen_output_table.setHorizontalHeaderLabels(["Generated Word", "Auto IPA", "Dictionary Status"])
        self.gen_output_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.gen_output_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.gen_output_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.gen_output_table.verticalHeader().setVisible(False)
        self.gen_output_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.gen_output_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.gen_output_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.gen_output_table.setMinimumHeight(240)
        self.gen_output_table.itemDoubleClicked.connect(self.make_word_from_gen)
        self.content_layout.addWidget(self.gen_output_table, 1)

        self.add_pattern_row("C", "p/t/k/m/n/s/l/r")
        self.add_pattern_row("V", "a/e/i/o/u")

    def _toggle_cheat_sheet(self, checked: bool):
        self.cheat_sheet.setVisible(checked)
        self.cheat_btn.setText("Syntax Cheat Sheet ▴" if checked else "Syntax Cheat Sheet ▾")

    def add_pattern_row(self, name="", pattern=""):
        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 0, 0, 0)

        name_input = QLineEdit()
        name_input.setPlaceholderText("Class Name (e.g., C)")
        name_input.setText(name)

        pattern_input = QLineEdit()
        pattern_input.setPlaceholderText("Options (e.g., p/t/k/m/n)")
        pattern_input.setText(pattern)

        remove_button = QPushButton("- Remove")
        remove_button.clicked.connect(lambda checked=False, widget=row_widget: self.remove_pattern_row(widget))

        row_layout.addWidget(name_input, 1)
        row_layout.addWidget(pattern_input, 3)
        row_layout.addWidget(remove_button)

        self.pattern_rows_layout.addWidget(row_widget)

    def remove_pattern_row(self, row_widget):
        if self.pattern_rows_layout.count() > 1:
            self.pattern_rows_layout.removeWidget(row_widget)
            row_widget.deleteLater()
        else:
            self.show_error("You must have at least one pattern.")

    def clear_pattern_rows(self):
        while self.pattern_rows_layout.count() > 0:
            item = self.pattern_rows_layout.takeAt(self.pattern_rows_layout.count() - 1)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    def load_from_alphabet(self):
        entries = self.backend.alphabet.get_entries()
        if not entries:
            QMessageBox.information(
                self,
                "Empty Alphabet",
                "Define letters in the Alphabet tab first to auto-populate phoneme classes.",
            )
            return

        vowels: list[str] = []
        consonants: list[str] = []
        for entry in entries:
            letter = entry["letter"]
            ipa = entry.get("ipa", "")
            check_str = ipa or letter
            if any(ch in IPA_VOWEL_CHARS for ch in check_str.lower()):
                vowels.append(letter)
            else:
                consonants.append(letter)

        self.clear_pattern_rows()
        if consonants:
            self.add_pattern_row("C", "/".join(consonants))
        if vowels:
            self.add_pattern_row("V", "/".join(vowels))
        if not consonants and not vowels:
            self.add_pattern_row("L", "/".join(e["letter"] for e in entries))
        if not self.main_pattern_input.text().strip():
            self.main_pattern_input.setText("{C}{V}({C}){V}")

    def generate_output(self):
        self.error_label.hide()
        try:
            settings = self.get_settings()
            request_count = settings["numWords"]
            raw_words = self.backend.word_generator.generate(
                settings["mainPattern"],
                settings["patterns"],
                count=request_count * 2 if self.exclude_existing_chk.isChecked() else request_count,
            )
        except ValueError as e:
            self.show_error(str(e))
            return

        existing_lower = {
            e.get("conlang", "").strip().lower() for e in self.backend.dictionary.entries
        }
        if self.exclude_existing_chk.isChecked():
            words = [w for w in raw_words if w.strip().lower() not in existing_lower][:request_count]
        else:
            words = raw_words[:request_count]

        self._last_generated_words = words
        self._render_output_table()

    def _render_output_table(self):
        existing_lower = {
            e.get("conlang", "").strip().lower() for e in self.backend.dictionary.entries
        }
        use_custom = (
            self.use_custom_font_chk.isChecked()
            and self.main_app.custom_qfont is not None
            and self.backend.has_custom_font
        )
        has_alphabet = bool(self.backend.alphabet.entries)

        self.gen_output_table.setRowCount(0)
        for word in self._last_generated_words:
            r = self.gen_output_table.rowCount()
            self.gen_output_table.insertRow(r)

            word_item = QTableWidgetItem(word)
            if use_custom:
                word_item.setFont(self.main_app.custom_qfont)

            ipa_val = f"/{self.backend.word_to_ipa(word)}/" if has_alphabet else ""
            ipa_item = QTableWidgetItem(ipa_val)

            in_dict = word.strip().lower() in existing_lower
            status_item = QTableWidgetItem("In Dictionary" if in_dict else "New")

            self.gen_output_table.setItem(r, 0, word_item)
            self.gen_output_table.setItem(r, 1, ipa_item)
            self.gen_output_table.setItem(r, 2, status_item)

        self.output_count_label.setText(
            f"Generated {len(self._last_generated_words)} word(s) (double-click to add to Dictionary):"
        )

    def refresh_font(self):
        self._render_output_table()

    def get_settings(self):
        try:
            num_words = int(self.num_words_input.text().strip())
        except ValueError:
            raise ValueError("Number of words must be a valid integer.")

        settings = {
            "patterns": [],
            "mainPattern": self.main_pattern_input.text(),
            "numWords": num_words,
        }

        for i in range(self.pattern_rows_layout.count()):
            row_widget = self.pattern_rows_layout.itemAt(i).widget()
            all_line_edits = row_widget.findChildren(
                QLineEdit, None, Qt.FindChildOption.FindChildrenRecursively
            )
            if len(all_line_edits) >= 2:
                settings["patterns"].append({all_line_edits[0].text(): all_line_edits[1].text()})

        return settings

    def _get_selected_words(self) -> list[str]:
        rows = sorted({idx.row() for idx in self.gen_output_table.selectedIndexes()})
        return [
            self.gen_output_table.item(r, 0).text()
            for r in rows
            if self.gen_output_table.item(r, 0) is not None
        ]

    def copy_selected_words(self):
        words = self._get_selected_words()
        if not words:
            return
        QApplication.clipboard().setText("\n".join(words))
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Copied {len(words)} generated word(s).")

    def copy_all_words(self):
        if not self._last_generated_words:
            return
        QApplication.clipboard().setText("\n".join(self._last_generated_words))
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Copied all {len(self._last_generated_words)} generated word(s).")

    def add_selected_to_dictionary(self):
        words = self._get_selected_words()
        if not words:
            QMessageBox.information(self, "No Selection", "Select one or more generated words first.")
            return
        if len(words) == 1:
            self.main_app.tab_dictionary.add_word(words[0], on_saved=lambda _: self._render_output_table())
            return

        # Batch add with placeholder gloss & chosen POS
        pos_list = self.backend.dictionary.get_parts_of_speech() or ["Noun"]
        from PySide6.QtWidgets import QInputDialog

        pos, ok = QInputDialog.getItem(
            self,
            "Batch Add Words",
            f"Add {len(words)} words to dictionary with placeholder gloss '(unassigned)'?\nChoose Part of Speech:",
            pos_list,
            0,
            False,
        )
        if not ok or not pos:
            return

        for w in words:
            ipa = self.backend.word_to_ipa(w) if self.backend.alphabet.entries else ""
            self.backend.dictionary.add_word(
                conlang=w,
                english=["(unassigned)"],
                pos=[pos],
                tags=["generated"],
                ipa=ipa,
            )

        self.main_app.tab_dictionary.update_tag_filter_listbox()
        self.main_app.tab_dictionary.update_word_display()
        self.main_app.tab_stats.refresh_stats_page()
        self._render_output_table()
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Added {len(words)} generated words to dictionary.")

    def make_word_from_gen(self, item: QTableWidgetItem):
        row = item.row()
        word_item = self.gen_output_table.item(row, 0)
        if word_item:
            self.main_app.tab_dictionary.add_word(
                word_item.text(),
                on_saved=lambda _: self._render_output_table(),
            )

    def _refresh_presets_box(self):
        self.pattern_load_box.clear()
        self.pattern_load_box.addItems(self.backend.word_generator.list_preset_names())

    def save_pattern(self):
        name = self.pattern_save_name.text().strip()
        if not name:
            return

        try:
            settings = self.get_settings()
        except ValueError as e:
            self.show_error(str(e))
            return

        if self.backend.word_generator.preset_exists(name):
            dialog = WarningDialog(
                "An existing pattern has this name, are you sure you want to overwrite that?", self
            )
            try:
                if not dialog.exec():
                    return
            finally:
                dialog.deleteLater()

        self.backend.word_generator.save_preset(
            name, settings["mainPattern"], settings["patterns"], overwrite=True
        )
        self.pattern_save_name.clear()
        self._refresh_presets_box()

    def load_pattern(self):
        name = self.pattern_load_box.currentText()
        preset_data = self.backend.word_generator.get_preset(name)
        if not preset_data:
            QMessageBox.warning(self, "Critical Error", "Error: Preset not found.")
            return

        self.clear_pattern_rows()
        self.main_pattern_input.setText(preset_data.get("mainPattern", ""))

        for pattern_dict in preset_data.get("patterns", []):
            if pattern_dict:
                try:
                    p_name = list(pattern_dict.keys())[0]
                    p_val = list(pattern_dict.values())[0]
                    self.add_pattern_row(p_name, p_val)
                except IndexError:
                    QMessageBox.warning(
                        self, "Load Error", f"Warning: Could not load pattern_dict: {pattern_dict}"
                    )

    def delete_pattern(self):
        name = self.pattern_load_box.currentText()
        if self.backend.word_generator.delete_preset(name):
            self._refresh_presets_box()

    def show_error(self, message):
        self.error_label.setText(message)
        self.error_label.show()

    def reset(self):
        self._refresh_presets_box()
        if self.pattern_load_box.count() > 0:
            self.pattern_load_box.setCurrentIndex(0)

        self.clear_pattern_rows()
        self.add_pattern_row("C", "p/t/k/m/n/s/l/r")
        self.add_pattern_row("V", "a/e/i/o/u")
        self.main_pattern_input.setText("")
        self.num_words_input.setText("100")
        self.pattern_save_name.setText("")
        self._last_generated_words = []
        self.gen_output_table.setRowCount(0)
        self.error_label.hide()
