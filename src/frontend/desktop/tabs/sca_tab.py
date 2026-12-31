"""Desktop Sound Change Applier (SCA) tab for diachronic phonology and lexicon evolution."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QTextEdit,
    QPushButton,
    QToolButton,
    QComboBox,
    QCheckBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QMessageBox,
    QInputDialog,
    QMenu,
)

from src.backend.sound_change_service import (
    STARTER_SCA_EXAMPLES,
    apply_sound_changes,
    preview_dictionary_sound_changes,
)
from src.frontend.desktop.dialogs import WarningDialog


class SoundChangeTab(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.backend = main_app.backend
        self._last_preview_rows: list[dict] = []

        self._build_ui()
        self.reset()

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(6)

        # --- Top Preset Bar ---
        top_bar = QHBoxLayout()
        top_bar.addWidget(QLabel("Preset:"))
        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumWidth(180)
        top_bar.addWidget(self.preset_combo)

        load_btn = QPushButton("Load")
        load_btn.clicked.connect(self.load_preset)
        top_bar.addWidget(load_btn)

        save_btn = QPushButton("Save Preset...")
        save_btn.clicked.connect(self.save_preset)
        top_bar.addWidget(save_btn)

        del_btn = QPushButton("Delete")
        del_btn.clicked.connect(self.delete_preset)
        top_bar.addWidget(del_btn)

        examples_btn = QToolButton()
        examples_btn.setText("Load Example ▾")
        examples_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        examples_menu = QMenu(examples_btn)
        for ex_name in STARTER_SCA_EXAMPLES:
            act = QAction(ex_name, self)
            act.triggered.connect(lambda checked=False, name=ex_name: self.load_example(name))
            examples_menu.addAction(act)
        examples_btn.setMenu(examples_menu)
        top_bar.addWidget(examples_btn)

        top_bar.addStretch()
        main_layout.addLayout(top_bar)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #dc2626; font-weight: 600; padding: 4px;")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        main_layout.addWidget(self.error_label)

        # --- Main Splitter ---
        main_splitter = QSplitter(Qt.Orientation.Horizontal, self)
        main_layout.addWidget(main_splitter, 1)

        # Left Pane: Classes & Rules
        left_pane = QWidget()
        left_layout = QVBoxLayout(left_pane)
        left_layout.setContentsMargins(0, 0, 4, 0)

        classes_group = QGroupBox("Sound Classes (e.g., V = a e i o u)")
        classes_layout = QVBoxLayout(classes_group)
        self.classes_edit = QTextEdit()
        self.classes_edit.setAcceptRichText(False)
        self.classes_edit.setPlaceholderText("V = a e i o u\nP = p t k\nB = b d g")
        self.classes_edit.setStyleSheet(
            'font-family: "JetBrains Mono", "Cascadia Code", "Consolas", monospace; font-size: 13px;'
        )
        classes_layout.addWidget(self.classes_edit)
        left_layout.addWidget(classes_group, 2)

        rules_group = QGroupBox("Ordered Sound Change Rules")
        rules_layout = QVBoxLayout(rules_group)
        self.rules_edit = QTextEdit()
        self.rules_edit.setAcceptRichText(False)
        self.rules_edit.setPlaceholderText(
            "# Syntax: target > replacement / left _ right ! exception\n"
            "# Use '#' for word boundary, '0' or '∅' for deletion/insertion\n"
            "P > B / V _ V\n"
            "a > ∅ / _ #"
        )
        self.rules_edit.setStyleSheet(
            'font-family: "JetBrains Mono", "Cascadia Code", "Consolas", monospace; font-size: 13px;'
        )
        rules_layout.addWidget(self.rules_edit)

        syntax_hint = QLabel(
            "Syntax: A > B / L _ R (! Exc)  •  # = word edge  •  0 or ∅ = delete/insert  •  (X) = optional  •  [a/e] = choice"
        )
        syntax_hint.setWordWrap(True)
        syntax_hint.setStyleSheet("color: gray; font-size: 11px;")
        rules_layout.addWidget(syntax_hint)
        left_layout.addWidget(rules_group, 3)

        main_splitter.addWidget(left_pane)

        # Right Pane: Sandbox + Dictionary Preview
        right_splitter = QSplitter(Qt.Orientation.Vertical, self)

        sandbox_group = QGroupBox("Live Sandbox & Step-by-Step Derivation")
        sandbox_layout = QVBoxLayout(sandbox_group)

        sb_input_row = QHBoxLayout()
        self.sandbox_input = QLineEdit()
        self.sandbox_input.setPlaceholderText("Enter test words separated by spaces (e.g., apata kata piko)...")
        self.sandbox_input.returnPressed.connect(self.run_sandbox)
        run_sb_btn = QPushButton("Apply Rules")
        run_sb_btn.clicked.connect(self.run_sandbox)
        sb_input_row.addWidget(self.sandbox_input, 1)
        sb_input_row.addWidget(run_sb_btn)
        sandbox_layout.addLayout(sb_input_row)

        self.sandbox_output = QTextEdit()
        self.sandbox_output.setReadOnly(True)
        self.sandbox_output.setStyleSheet(
            'font-family: "JetBrains Mono", "Cascadia Code", "Consolas", monospace; font-size: 12px;'
        )
        sandbox_layout.addWidget(self.sandbox_output, 1)
        right_splitter.addWidget(sandbox_group)

        dict_group = QGroupBox("Dictionary Evolution Preview")
        dict_layout = QVBoxLayout(dict_group)

        preview_controls = QHBoxLayout()
        preview_btn = QPushButton("Preview Across Dictionary")
        preview_btn.clicked.connect(self.preview_dictionary)
        self.changed_only_chk = QCheckBox("Show changed only")
        self.changed_only_chk.setChecked(True)
        self.changed_only_chk.toggled.connect(self._render_preview_table)
        self.preview_summary_label = QLabel("Click 'Preview Across Dictionary' to test rules.")
        self.preview_summary_label.setStyleSheet("color: gray;")

        preview_controls.addWidget(preview_btn)
        preview_controls.addWidget(self.changed_only_chk)
        preview_controls.addStretch()
        preview_controls.addWidget(self.preview_summary_label)
        dict_layout.addLayout(preview_controls)

        self.preview_table = QTableWidget(0, 4)
        self.preview_table.setHorizontalHeaderLabels(["Original", "Evolved", "English", "Rules Applied"])
        self.preview_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.preview_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.preview_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.preview_table.verticalHeader().setVisible(False)
        self.preview_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.preview_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.preview_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.preview_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        dict_layout.addWidget(self.preview_table, 1)

        apply_row = QHBoxLayout()
        derive_btn = QPushButton("Add Evolved as Derived Words...")
        derive_btn.setToolTip(
            "Creates new entries for changed words and automatically links them as derivatives of the originals"
        )
        derive_btn.clicked.connect(self.create_derived_words_from_preview)

        inplace_btn = QPushButton("Apply In-Place to Dictionary...")
        inplace_btn.setToolTip("Replaces the conlang spelling of changed words directly in the dictionary")
        inplace_btn.clicked.connect(self.apply_preview_in_place)

        apply_row.addWidget(derive_btn)
        apply_row.addWidget(inplace_btn)
        apply_row.addStretch()
        dict_layout.addLayout(apply_row)

        right_splitter.addWidget(dict_group)
        right_splitter.setSizes([210, 420])

        main_splitter.addWidget(right_splitter)
        main_splitter.setSizes([410, 650])

    # --- Helpers ---

    def _show_error(self, msg: str):
        self.error_label.setText(msg)
        self.error_label.show()

    def _clear_error(self):
        self.error_label.hide()

    def _refresh_presets_box(self):
        current = self.preset_combo.currentText()
        self.preset_combo.clear()
        self.preset_combo.addItems(self.backend.sound_changes.list_preset_names())
        if current:
            idx = self.preset_combo.findText(current)
            if idx >= 0:
                self.preset_combo.setCurrentIndex(idx)

    # --- Actions ---

    def load_example(self, name: str):
        ex = STARTER_SCA_EXAMPLES.get(name)
        if not ex:
            return
        self.classes_edit.setPlainText(ex["classes"])
        self.rules_edit.setPlainText(ex["rules"])
        self._clear_error()
        if not self.sandbox_input.text().strip():
            self.sandbox_input.setText("apata kita piko taka")
        self.run_sandbox()

    def save_preset(self):
        default_name = self.preset_combo.currentText()
        name, ok = QInputDialog.getText(self, "Save Sound Change Preset", "Preset name:", text=default_name)
        if not ok or not name.strip():
            return
        self.backend.sound_changes.save_preset(
            name.strip(),
            self.classes_edit.toPlainText(),
            self.rules_edit.toPlainText(),
        )
        self._refresh_presets_box()
        self.preset_combo.setCurrentText(name.strip())
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Saved sound change preset '{name.strip()}'.")

    def load_preset(self):
        name = self.preset_combo.currentText()
        preset = self.backend.sound_changes.get_preset(name)
        if not preset:
            return
        self.classes_edit.setPlainText(preset.get("classes", ""))
        self.rules_edit.setPlainText(preset.get("rules", ""))
        self._clear_error()

    def delete_preset(self):
        name = self.preset_combo.currentText()
        if not name:
            return
        if self.backend.sound_changes.delete_preset(name):
            self._refresh_presets_box()

    def run_sandbox(self):
        self._clear_error()
        raw_words = [w for w in self.sandbox_input.text().split() if w.strip()]
        if not raw_words:
            self.sandbox_output.setPlainText("Enter one or more words above and click 'Apply Rules'.")
            return

        classes_txt = self.classes_edit.toPlainText()
        rules_txt = self.rules_edit.toPlainText()
        lines: list[str] = []
        try:
            for word in raw_words:
                evolved, steps = apply_sound_changes(word, classes_txt, rules_txt)
                if not steps:
                    lines.append(f"{word}  →  {evolved}   (unchanged)")
                else:
                    lines.append(f"{word}  →  {evolved}")
                    for st in steps:
                        lines.append(f"    • {st['before']} → {st['after']}   [{st['rule']}]")
        except ValueError as e:
            self._show_error(str(e))
            return

        self.sandbox_output.setPlainText("\n".join(lines))

    def preview_dictionary(self):
        self._clear_error()
        try:
            entries = self.backend.filter_dictionary()
            self._last_preview_rows = preview_dictionary_sound_changes(
                entries,
                self.classes_edit.toPlainText(),
                self.rules_edit.toPlainText(),
            )
        except ValueError as e:
            self._show_error(str(e))
            return
        self._render_preview_table()

    def _render_preview_table(self):
        changed_only = self.changed_only_chk.isChecked()
        total = len(self._last_preview_rows)
        changed_count = sum(1 for r in self._last_preview_rows if r["changed"])

        rows = [r for r in self._last_preview_rows if (r["changed"] or not changed_only)]
        self.preview_table.setRowCount(0)
        for row in rows:
            r_idx = self.preview_table.rowCount()
            self.preview_table.insertRow(r_idx)

            orig_item = QTableWidgetItem(row["original"])
            orig_item.setData(Qt.ItemDataRole.UserRole, row)
            evol_item = QTableWidgetItem(row["evolved"])
            eng_item = QTableWidgetItem(", ".join(row["english"]))
            rules_item = QTableWidgetItem("; ".join(row["rules_applied"]) if row["rules_applied"] else "(unchanged)")

            self.preview_table.setItem(r_idx, 0, orig_item)
            self.preview_table.setItem(r_idx, 1, evol_item)
            self.preview_table.setItem(r_idx, 2, eng_item)
            self.preview_table.setItem(r_idx, 3, rules_item)

        self.preview_summary_label.setText(f"{changed_count} of {total} words changed")

    def _get_target_preview_rows(self) -> list[dict]:
        selected_rows = sorted({idx.row() for idx in self.preview_table.selectedIndexes()})
        if selected_rows:
            chosen = []
            for r in selected_rows:
                item = self.preview_table.item(r, 0)
                if item:
                    data = item.data(Qt.ItemDataRole.UserRole)
                    if data and data.get("changed"):
                        chosen.append(data)
            return chosen
        return [r for r in self._last_preview_rows if r.get("changed")]

    def create_derived_words_from_preview(self):
        targets = self._get_target_preview_rows()
        if not targets:
            QMessageBox.information(
                self,
                "No Changed Words",
                "Run 'Preview Across Dictionary' first. Only changed words can be derived.",
            )
            return

        stage_tag, ok = QInputDialog.getText(
            self,
            "Derive Evolved Words",
            f"Create {len(targets)} derived word(s) linked to their originals?\n"
            "Optional tag to mark the evolved stage (leave blank for none):",
            text="evolved",
        )
        if not ok:
            return

        clean_tag = stage_tag.strip()
        created = 0
        for row in targets:
            orig_entry = self.backend.dictionary.get_word_by_id(row["id"])
            if not orig_entry:
                continue
            tags = list(orig_entry.get("tags", []))
            if clean_tag and clean_tag not in tags:
                tags.append(clean_tag)
            new_ipa = self.backend.word_to_ipa(row["evolved"]) if self.backend.alphabet.entries else ""
            new_entry, _ = self.backend.dictionary.add_word(
                conlang=row["evolved"],
                english=list(orig_entry.get("english", [])),
                pos=list(orig_entry.get("pos", [])),
                description=f"Evolved from '{orig_entry['conlang']}' via: {'; '.join(row['rules_applied'])}",
                tags=tags,
                ipa=new_ipa,
            )
            self.backend.dictionary.add_etymology_link(new_entry["id"], orig_entry["id"], "root")
            created += 1

        self._sync_after_mutation(f"Created {created} derived word(s) with etymology links.")

    def apply_preview_in_place(self):
        targets = self._get_target_preview_rows()
        if not targets:
            QMessageBox.information(
                self,
                "No Changed Words",
                "Run 'Preview Across Dictionary' first. No changed words found.",
            )
            return

        dialog = WarningDialog(
            f"This will overwrite the spelling of {len(targets)} dictionary word(s) in-place.\n"
            "(Tip: export a ZIP backup first, or use 'Add Evolved as Derived Words' to keep originals.)\n\n"
            "Proceed?",
            self,
        )
        try:
            if not dialog.exec():
                return
        finally:
            dialog.deleteLater()

        updated = 0
        for row in targets:
            entry = self.backend.dictionary.get_word_by_id(row["id"])
            if not entry:
                continue
            entry["conlang"] = row["evolved"]
            if self.backend.alphabet.entries:
                entry["ipa"] = self.backend.word_to_ipa(row["evolved"])
            updated += 1

        self.backend.dictionary.save_dictionary()
        self._sync_after_mutation(f"Applied sound changes in-place to {updated} word(s).")
        self.preview_dictionary()

    def _sync_after_mutation(self, status_msg: str):
        if hasattr(self.main_app, "tab_dictionary"):
            self.main_app.tab_dictionary.update_tag_filter_listbox()
            self.main_app.tab_dictionary.update_word_display()
        if hasattr(self.main_app, "tab_stats"):
            self.main_app.tab_stats.refresh_stats_page()
        if hasattr(self.main_app, "tab_ipa"):
            self.main_app.tab_ipa.refresh_inventory_highlight()
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(status_msg)

    def reset(self):
        self._refresh_presets_box()
        self._last_preview_rows = []
        self.preview_table.setRowCount(0)
        self.preview_summary_label.setText("Click 'Preview Across Dictionary' to test rules.")
        self.sandbox_output.clear()
        self._clear_error()
