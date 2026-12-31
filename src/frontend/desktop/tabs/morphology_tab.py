from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QAction, QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QSpinBox, QSplitter,
    QTableWidget, QTableWidgetItem, QTabWidget, QToolButton, QVBoxLayout, QWidget
)

from src.backend.morphology_service import AFFIX_TYPES, INFIX_ANCHORS, STARTER_MORPHOLOGY_TEMPLATES
from src.frontend.desktop.custom_widgets import MultiSelectComboBox
from src.frontend.desktop.dialogs import WordPickerDialog


class _TogglePill(QCheckBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(48, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track_color = QColor("#8b5cf6") if self.isChecked() else QColor("#2a82da")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 12, 12)

        knob_x = self.width() - 21 if self.isChecked() else 3
        painter.setBrush(QColor("#ffffff"))
        painter.setPen(QPen(QColor(0, 0, 0, 35), 1))
        painter.drawEllipse(QRectF(knob_x, 3, 18, 18))
        painter.end()


class ExecutionModeToggle(QWidget):
    mode_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        self.series_lbl = QLabel("In Series")
        self.series_lbl.setCursor(Qt.CursorShape.PointingHandCursor)
        self.series_lbl.mousePressEvent = lambda _ev: self.set_mode("series")

        self.switch = _TogglePill(self)
        self.switch.toggled.connect(self._on_toggled)

        self.parallel_lbl = QLabel("In Parallel")
        self.parallel_lbl.setCursor(Qt.CursorShape.PointingHandCursor)
        self.parallel_lbl.mousePressEvent = lambda _ev: self.set_mode("parallel")

        row.addWidget(self.series_lbl)
        row.addWidget(self.switch)
        row.addWidget(self.parallel_lbl)
        row.addStretch()
        layout.addLayout(row)

        self.desc_lbl = QLabel("")
        self.desc_lbl.setWordWrap(True)
        self.desc_lbl.setStyleSheet("color: gray; font-size: 11px;")
        layout.addWidget(self.desc_lbl)

        self._refresh_labels()

    def mode(self) -> str:
        return "parallel" if self.switch.isChecked() else "series"

    def set_mode(self, mode: str):
        is_parallel = (mode or "series").strip().lower() == "parallel"
        if self.switch.isChecked() != is_parallel:
            self.switch.setChecked(is_parallel)
        else:
            self._refresh_labels()

    def _on_toggled(self, _checked: bool):
        self._refresh_labels()
        self.mode_changed.emit(self.mode())

    def _refresh_labels(self):
        if self.switch.isChecked():
            self.series_lbl.setStyleSheet("color: gray;")
            self.parallel_lbl.setStyleSheet("font-weight: bold; color: #8b5cf6;")
            self.desc_lbl.setText(
                "In Parallel: checks the unedited stem and queues its change to apply in sequence once all rules finish or an In Series rule is reached."
            )
        else:
            self.series_lbl.setStyleSheet("font-weight: bold; color: #2a82da;")
            self.parallel_lbl.setStyleSheet("color: gray;")
            self.desc_lbl.setText(
                "In Series: flushes any queued parallel changes, then modifies the word immediately before passing it to the next rule."
            )


class _CellRulesDialog(QDialog):
    def __init__(self, all_rules: list[dict], selected_ids: list[str], cell_title: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Assign Rules — {cell_title}")
        self.setModal(True)
        self.setMinimumSize(420, 360)

        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                "Check the rule(s) to apply in this cell (applied in your Affixation Rules order, "
                "respecting each rule's In Series / In Parallel mode):"
            )
        )

        self.list_widget = QListWidget()
        sel_set = set(selected_ids)
        for idx, rule in enumerate(all_rules, start=1):
            tag = f"[{rule['gloss_tag']}]" if rule.get("gloss_tag") else ""
            mode_tag = "Parallel" if rule.get("execution_mode") == "parallel" else "Series"
            item = QListWidgetItem(f"{idx}. [{mode_tag}] {rule['name']} {tag} ({rule['affix_type']}: {rule['affix']})")
            item.setData(Qt.ItemDataRole.UserRole, rule["id"])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if rule["id"] in sel_set else Qt.CheckState.Unchecked)
            self.list_widget.addItem(item)

        layout.addWidget(self.list_widget, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_selected_rule_ids(self) -> list[str]:
        out: list[str] = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                out.append(item.data(Qt.ItemDataRole.UserRole))

        return out


class MorphologyTab(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.backend = main_app.backend
        self._current_rule_id: str | None = None
        self._current_paradigm_id: str | None = None

        self._build_ui()
        self.refresh_all()

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(6)

        top_bar = QHBoxLayout()
        tpl_btn = QToolButton()
        tpl_btn.setText("Load Starter Template ▾")
        tpl_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        tpl_menu = QMenu(tpl_btn)
        for tpl_name in STARTER_MORPHOLOGY_TEMPLATES:
            act = QAction(tpl_name, self)
            act.triggered.connect(lambda checked=False, name=tpl_name: self.load_template(name))
            tpl_menu.addAction(act)
        tpl_btn.setMenu(tpl_menu)
        top_bar.addWidget(tpl_btn)

        top_bar.addSpacing(12)
        top_bar.addWidget(QLabel("Quick Test Stem:"))
        self.test_stem_input = QLineEdit()
        self.test_stem_input.setPlaceholderText("e.g., kalu")
        self.test_stem_input.setMaximumWidth(150)
        self.test_stem_input.returnPressed.connect(self.run_quick_test)
        top_bar.addWidget(self.test_stem_input)

        top_bar.addWidget(QLabel("Tags:"))
        self.test_tags_input = QLineEdit()
        self.test_tags_input.setPlaceholderText("e.g., PL or PST 1SG")
        self.test_tags_input.setMaximumWidth(180)
        self.test_tags_input.returnPressed.connect(self.run_quick_test)
        top_bar.addWidget(self.test_tags_input)

        test_btn = QPushButton("Inflect")
        test_btn.clicked.connect(self.run_quick_test)
        top_bar.addWidget(test_btn)

        self.test_result_label = QLabel("Result: —")
        self.test_result_label.setStyleSheet("font-weight: 600; padding: 0 8px;")
        self.test_result_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        top_bar.addWidget(self.test_result_label, 1)

        main_layout.addLayout(top_bar)

        self.inner_tabs = QTabWidget()
        self.inner_tabs.addTab(self._build_rules_pane(), "Affixation Rules")
        self.inner_tabs.addTab(self._build_paradigms_pane(), "Paradigms & Notes Table Generator")
        main_layout.addWidget(self.inner_tabs, 1)

    def _build_rules_pane(self) -> QWidget:
        pane = QWidget()
        layout = QHBoxLayout(pane)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter)

        left = QGroupBox("Defined Rules (Application Order)")
        left_layout = QVBoxLayout(left)

        order_hint = QLabel("Rules run top-to-bottom. Drag rows or use ▲ / ▼ to change order.")
        order_hint.setWordWrap(True)
        order_hint.setStyleSheet("color: gray; font-size: 11px;")
        left_layout.addWidget(order_hint)

        self.rules_list = QListWidget()
        self.rules_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.rules_list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.rules_list.currentRowChanged.connect(self._on_rule_selected)
        self.rules_list.model().rowsMoved.connect(self._on_rules_drag_reordered)
        left_layout.addWidget(self.rules_list, 1)

        order_btns = QHBoxLayout()
        self.btn_move_rule_up = QPushButton("▲ Move Up")
        self.btn_move_rule_up.setToolTip("Apply this rule earlier")
        self.btn_move_rule_up.clicked.connect(lambda: self.move_selected_rule(-1))

        self.btn_move_rule_down = QPushButton("▼ Move Down")
        self.btn_move_rule_down.setToolTip("Apply this rule later")
        self.btn_move_rule_down.clicked.connect(lambda: self.move_selected_rule(1))

        order_btns.addWidget(self.btn_move_rule_up)
        order_btns.addWidget(self.btn_move_rule_down)
        left_layout.addLayout(order_btns)

        rule_btns = QHBoxLayout()
        new_rule_btn = QPushButton("+ New Rule")
        new_rule_btn.clicked.connect(self.new_rule_form)
        del_rule_btn = QPushButton("Delete Rule")
        del_rule_btn.clicked.connect(self.delete_selected_rule)
        rule_btns.addWidget(new_rule_btn)
        rule_btns.addWidget(del_rule_btn)
        left_layout.addLayout(rule_btns)
        splitter.addWidget(left)

        right = QGroupBox("Rule Editor")
        right_layout = QVBoxLayout(right)
        form = QFormLayout()

        self.rule_name_edit = QLineEdit()
        self.rule_name_edit.setPlaceholderText("e.g., Plural (-en), Past Tense (ta-)")
        form.addRow("Rule Name:", self.rule_name_edit)

        self.rule_tag_edit = QLineEdit()
        self.rule_tag_edit.setPlaceholderText("Gloss tag used in Translator & Paradigms (e.g., PL, PST, 1SG, ACC)")
        form.addRow("Gloss Tag:", self.rule_tag_edit)

        self.rule_exec_mode_toggle = ExecutionModeToggle(self)
        form.addRow("Execution Mode:", self.rule_exec_mode_toggle)

        self.rule_type_combo = QComboBox()
        for atype in AFFIX_TYPES:
            self.rule_type_combo.addItem(atype.title(), atype)
        self.rule_type_combo.currentIndexChanged.connect(self._on_affix_type_changed)
        form.addRow("Affix Type:", self.rule_type_combo)

        self.rule_affix_edit = QLineEdit()
        self.rule_affix_edit.setPlaceholderText("e.g., en (suffix/prefix), ge-...-t (circumfix), a>e (replace)")
        form.addRow("Affix / Pattern:", self.rule_affix_edit)

        self.rule_anchor_combo = QComboBox()
        for anchor in INFIX_ANCHORS:
            self.rule_anchor_combo.addItem(anchor.replace("_", " ").title(), anchor)
        form.addRow("Infix Position:", self.rule_anchor_combo)

        self.rule_strip_edit = QLineEdit()
        self.rule_strip_edit.setPlaceholderText("Optional: chars or suffix to strip before affixing (e.g., are or 2)")
        form.addRow("Stem Strip:", self.rule_strip_edit)

        self.rule_pos_combo = MultiSelectComboBox()
        form.addRow("Target POS (blank = any):", self.rule_pos_combo)

        self.rule_cf_edit = QLineEdit()
        self.rule_cf_edit.setPlaceholderText("Optional custom field match, e.g., Gender=Feminine; Class=I")
        form.addRow("Custom Field Filter:", self.rule_cf_edit)

        cond_row = QHBoxLayout()
        self.rule_cond_edit = QLineEdit()
        self.rule_cond_edit.setPlaceholderText("Optional stem condition: ends_with:a,e,i,o,u | ends_with_not:a,e | regex:...")
        cond_helper = QToolButton()
        cond_helper.setText("Insert ▾")
        cond_helper.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        cond_menu = QMenu(cond_helper)
        for label, snippet in (
            ("Ends with vowels", "ends_with:a,e,i,o,u"),
            ("Ends with consonant (not vowels)", "ends_with_not:a,e,i,o,u"),
            ("Starts with vowel", "starts_with:a,e,i,o,u"),
            ("Regex match", "regex:.*a$"),
        ):
            act = QAction(label, self)
            act.triggered.connect(lambda checked=False, s=snippet: self.rule_cond_edit.setText(s))
            cond_menu.addAction(act)

        cond_helper.setMenu(cond_menu)
        cond_row.addWidget(self.rule_cond_edit, 1)
        cond_row.addWidget(cond_helper)
        form.addRow("Stem Condition:", cond_row)

        self.rule_priority_spin = QSpinBox()
        self.rule_priority_spin.setRange(-100, 100)
        self.rule_priority_spin.setToolTip("Higher priority allomorphs match first for the same Gloss Tag")
        form.addRow("Allomorph Priority:", self.rule_priority_spin)

        self.rule_notes_edit = QLineEdit()
        self.rule_notes_edit.setPlaceholderText("Optional explanation / notes...")
        form.addRow("Notes:", self.rule_notes_edit)

        right_layout.addLayout(form)

        save_row = QHBoxLayout()
        save_rule_btn = QPushButton("Save Rule")
        save_rule_btn.clicked.connect(self.save_rule)
        clear_btn = QPushButton("Reset Form")
        clear_btn.clicked.connect(self.new_rule_form)
        save_row.addWidget(save_rule_btn)
        save_row.addWidget(clear_btn)
        save_row.addStretch()
        right_layout.addLayout(save_row)
        right_layout.addStretch()

        splitter.addWidget(right)
        splitter.setSizes([350, 610])
        self._on_affix_type_changed()

        return pane

    def _build_paradigms_pane(self) -> QWidget:
        pane = QWidget()
        layout = QHBoxLayout(pane)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter)

        left = QGroupBox("Paradigms")
        left_layout = QVBoxLayout(left)
        self.paradigms_list = QListWidget()
        self.paradigms_list.currentRowChanged.connect(self._on_paradigm_selected)
        left_layout.addWidget(self.paradigms_list, 1)

        p_btns = QHBoxLayout()
        new_p_btn = QPushButton("+ New Paradigm")
        new_p_btn.clicked.connect(self.new_paradigm_form)
        del_p_btn = QPushButton("Delete")
        del_p_btn.clicked.connect(self.delete_selected_paradigm)
        p_btns.addWidget(new_p_btn)
        p_btns.addWidget(del_p_btn)
        left_layout.addLayout(p_btns)
        splitter.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)

        meta_box = QGroupBox("Paradigm Configuration")
        meta_form = QFormLayout(meta_box)

        self.par_name_edit = QLineEdit()
        self.par_name_edit.setPlaceholderText("e.g., Noun Declension, Verb Conjugation")
        meta_form.addRow("Paradigm Name:", self.par_name_edit)

        self.par_pos_combo = QComboBox()
        self.par_pos_combo.setEditable(True)
        meta_form.addRow("Part of Speech:", self.par_pos_combo)

        self.par_rows_edit = QLineEdit("SG, PL")
        self.par_rows_edit.setPlaceholderText("Comma-separated row headers / gloss tags (e.g., NOM, ACC, GEN)")
        meta_form.addRow("Row Headers:", self.par_rows_edit)

        self.par_cols_edit = QLineEdit("NOM, ACC")
        self.par_cols_edit.setPlaceholderText("Comma-separated column headers / gloss tags (e.g., SG, PL)")
        meta_form.addRow("Column Headers:", self.par_cols_edit)

        sample_row = QHBoxLayout()
        self.par_sample_edit = QLineEdit()
        self.par_sample_edit.setPlaceholderText(
            "Optional sample word(s) — blank for abstract affixes, or comma-sep per column (e.g., amare, videre, dormire)"
        )
        self.par_sample_edit.editingFinished.connect(self._render_paradigm_preview)
        pick_word_btn = QPushButton("Pick Word...")
        pick_word_btn.clicked.connect(self._pick_sample_word)
        self.par_include_ipa_chk = QCheckBox("Include IPA")
        self.par_include_ipa_chk.toggled.connect(lambda _c: self._render_paradigm_preview())
        sample_row.addWidget(self.par_sample_edit, 1)
        sample_row.addWidget(pick_word_btn)
        sample_row.addWidget(self.par_include_ipa_chk)
        meta_form.addRow("Sample Word:", sample_row)

        p_save_row = QHBoxLayout()
        save_par_btn = QPushButton("Save & Refresh Preview")
        save_par_btn.clicked.connect(self.save_paradigm)
        p_save_row.addWidget(save_par_btn)
        p_save_row.addStretch()
        meta_form.addRow("", p_save_row)

        right_layout.addWidget(meta_box)

        preview_box = QGroupBox("Paradigm Preview (double-click any cell to customize assigned rules)")
        preview_layout = QVBoxLayout(preview_box)
        self.paradigm_table = QTableWidget(0, 0)
        self.paradigm_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.paradigm_table.cellDoubleClicked.connect(self._edit_paradigm_cell_rules)
        preview_layout.addWidget(self.paradigm_table, 1)
        right_layout.addWidget(preview_box, 1)

        notes_box = QGroupBox("Generate Table into Notes Page")
        notes_layout = QHBoxLayout(notes_box)

        self.notes_table_name_edit = QLineEdit()
        self.notes_table_name_edit.setPlaceholderText("Grammar Table name in Notes (defaults to Paradigm Name)")
        notes_layout.addWidget(self.notes_table_name_edit, 1)

        self.insert_chapter_chk = QCheckBox("Also embed in chapter:")
        self.insert_chapter_chk.setChecked(True)
        notes_layout.addWidget(self.insert_chapter_chk)

        self.notes_chapter_combo = QComboBox()
        self.notes_chapter_combo.setMinimumWidth(140)
        notes_layout.addWidget(self.notes_chapter_combo)

        gen_notes_btn = QPushButton("Generate into Notes")
        gen_notes_btn.clicked.connect(self.generate_table_into_notes)
        notes_layout.addWidget(gen_notes_btn)

        right_layout.addWidget(notes_box)

        splitter.addWidget(right)
        splitter.setSizes([250, 700])

        return pane

    def _on_affix_type_changed(self):
        atype = self.rule_type_combo.currentData()
        self.rule_anchor_combo.setEnabled(atype == "infix")

    @staticmethod
    def _parse_cf_filter(raw: str) -> dict[str, str]:
        result: dict[str, str] = {}
        for part in (raw or "").split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                if k.strip() and v.strip():
                    result[k.strip()] = v.strip()

        return result

    @staticmethod
    def _format_cf_filter(cf: dict) -> str:
        return "; ".join(f"{k}={v}" for k, v in (cf or {}).items())

    def refresh_all(self):
        pos_list = self.backend.dictionary.get_parts_of_speech()
        self.rule_pos_combo.custom_model.clear()
        self.rule_pos_combo.addItems(pos_list)

        cur_par_pos = self.par_pos_combo.currentText()
        self.par_pos_combo.clear()
        self.par_pos_combo.addItem("")
        self.par_pos_combo.addItems(pos_list)
        if cur_par_pos:
            self.par_pos_combo.setCurrentText(cur_par_pos)

        self.refresh_chapters_dropdown()

        self.rules_list.blockSignals(True)
        self.rules_list.clear()
        selected_r_row = -1
        for idx, r in enumerate(self.backend.morphology.get_rules()):
            tag = f"[{r['gloss_tag']}]" if r.get("gloss_tag") else ""
            mode_badge = "Parallel" if r.get("execution_mode") == "parallel" else "Series"
            item = QListWidgetItem(f"{idx + 1}. [{mode_badge}] {r['name']} {tag}  ({r['affix_type']}: {r['affix']})")
            item.setData(Qt.ItemDataRole.UserRole, r["id"])
            self.rules_list.addItem(item)
            if r["id"] == self._current_rule_id:
                selected_r_row = idx

        self.rules_list.blockSignals(False)

        if selected_r_row >= 0:
            self.rules_list.setCurrentRow(selected_r_row)

        self.paradigms_list.blockSignals(True)
        self.paradigms_list.clear()
        selected_p_row = -1
        for idx, p in enumerate(self.backend.morphology.get_paradigms()):
            item = QListWidgetItem(f"{p['name']} ({p['pos'] or 'Any POS'})")
            item.setData(Qt.ItemDataRole.UserRole, p["id"])
            self.paradigms_list.addItem(item)
            if p["id"] == self._current_paradigm_id:
                selected_p_row = idx

        self.paradigms_list.blockSignals(False)

        if selected_p_row >= 0:
            self.paradigms_list.setCurrentRow(selected_p_row)
            self._render_paradigm_preview()
        elif self.paradigms_list.count() > 0:
            self.paradigms_list.setCurrentRow(0)
        else:
            self.paradigm_table.setRowCount(0)
            self.paradigm_table.setColumnCount(0)

    def refresh_chapters_dropdown(self):
        cur_idx = self.notes_chapter_combo.currentIndex()
        self.notes_chapter_combo.clear()
        for idx, sec in enumerate(self.backend.grammar.get_sections()):
            self.notes_chapter_combo.addItem(sec.get("title", f"Chapter {idx + 1}"), idx)
        if 0 <= cur_idx < self.notes_chapter_combo.count():
            self.notes_chapter_combo.setCurrentIndex(cur_idx)

    def load_template(self, template_name: str):
        self.backend.record_undo(f"Load morphology template '{template_name}'", domains=("morphology",))
        res = self.backend.morphology.load_starter_template(template_name)
        self._current_paradigm_id = res["paradigm"]["id"]
        self.refresh_all()
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Loaded morphology template '{template_name}'.")
        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

    def run_quick_test(self):
        stem = self.test_stem_input.text().strip()
        if not stem:
            self.test_result_label.setText("Result: (enter a stem)")
            return

        raw_tags = self.test_tags_input.text().replace(",", " ").replace(".", " ")
        tags = [t.strip() for t in raw_tags.split() if t.strip()]
        matches = self.backend.dictionary.find_words_by_conlang(stem)
        word_entry = matches[0] if matches else None
        res = self.backend.morphology.inflect_word(stem, tags, word_entry=word_entry)
        ipa = self.backend.word_to_ipa(res["surface"]) if self.backend.alphabet.entries else ""
        ipa_part = f"  /{ipa}/" if ipa else ""
        steps = [
            f"{r['name']} ({'P' if r.get('execution_mode') == 'parallel' else 'S'})"
            for r in res.get("applied_rules", [])
        ]
        trace_part = f"  •  {' → '.join(steps)}" if steps else ""
        self.test_result_label.setText(f"Result: {res['surface']}{ipa_part}   [{res['morphemes']}]{trace_part}")

    def move_selected_rule(self, direction: int):
        row = self.rules_list.currentRow()
        if row < 0:
            return

        item = self.rules_list.item(row)
        if not item:
            return

        rule_id = item.data(Qt.ItemDataRole.UserRole)
        self.backend.record_undo("Reorder morphology rules", domains=("morphology",))
        self.backend.morphology.move_rule(rule_id, direction)
        self._current_rule_id = rule_id
        self.refresh_all()
        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

    def _on_rules_drag_reordered(self, *_args):
        ordered_ids = [
            self.rules_list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.rules_list.count())
            if self.rules_list.item(i) is not None
        ]

        if not ordered_ids:
            return

        self.backend.record_undo("Reorder morphology rules", domains=("morphology",))
        self.backend.morphology.reorder_rules_by_ids(ordered_ids)
        self.refresh_all()
        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

    def new_rule_form(self):
        self._current_rule_id = None
        self.rules_list.clearSelection()
        self.rule_name_edit.clear()
        self.rule_tag_edit.clear()
        self.rule_exec_mode_toggle.set_mode("series")
        self.rule_type_combo.setCurrentIndex(1)  # suffix
        self.rule_affix_edit.clear()
        self.rule_anchor_combo.setCurrentIndex(0)
        self.rule_strip_edit.clear()
        self.rule_pos_combo.set_selected([])
        self.rule_cf_edit.clear()
        self.rule_cond_edit.clear()
        self.rule_priority_spin.setValue(0)
        self.rule_notes_edit.clear()
        self.rule_name_edit.setFocus()

    def _on_rule_selected(self, row: int):
        if row < 0:
            return

        item = self.rules_list.item(row)
        if not item:
            return

        rule_id = item.data(Qt.ItemDataRole.UserRole)
        rule = self.backend.morphology.get_rule_by_id(rule_id)
        if not rule:
            return

        self._current_rule_id = rule["id"]
        self.rule_name_edit.setText(rule["name"])
        self.rule_tag_edit.setText(rule.get("gloss_tag", ""))
        self.rule_exec_mode_toggle.set_mode(rule.get("execution_mode", "series"))
        idx = self.rule_type_combo.findData(rule.get("affix_type", "suffix"))

        if idx >= 0:
            self.rule_type_combo.setCurrentIndex(idx)

        self.rule_affix_edit.setText(rule.get("affix", ""))
        a_idx = self.rule_anchor_combo.findData(rule.get("infix_anchor", "after_first_vowel"))

        if a_idx >= 0:
            self.rule_anchor_combo.setCurrentIndex(a_idx)

        self.rule_strip_edit.setText(rule.get("stem_strip", ""))
        self.rule_pos_combo.set_selected(rule.get("pos", []))
        self.rule_cf_edit.setText(self._format_cf_filter(rule.get("custom_field_filter", {})))
        self.rule_cond_edit.setText(rule.get("condition", ""))
        self.rule_priority_spin.setValue(int(rule.get("priority", 0)))
        self.rule_notes_edit.setText(rule.get("notes", ""))

    def save_rule(self):
        name = self.rule_name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing Name", "Please enter a rule name.")
            return

        payload = {
            "name": name,
            "gloss_tag": self.rule_tag_edit.text().strip(),
            "execution_mode": self.rule_exec_mode_toggle.mode(),
            "affix_type": self.rule_type_combo.currentData() or "suffix",
            "affix": self.rule_affix_edit.text().strip(),
            "infix_anchor": self.rule_anchor_combo.currentData() or "after_first_vowel",
            "stem_strip": self.rule_strip_edit.text().strip(),
            "pos": self.rule_pos_combo.get_selected(),
            "custom_field_filter": self._parse_cf_filter(self.rule_cf_edit.text()),
            "condition": self.rule_cond_edit.text().strip(),
            "priority": self.rule_priority_spin.value(),
            "notes": self.rule_notes_edit.text().strip(),
        }

        self.backend.record_undo(f"Save rule '{name}'", domains=("morphology",))

        if self._current_rule_id and self.backend.morphology.get_rule_by_id(self._current_rule_id):
            saved = self.backend.morphology.update_rule(self._current_rule_id, **payload)
        else:
            saved = self.backend.morphology.add_rule(**payload)

        self._current_rule_id = saved["id"]
        self.refresh_all()

        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Saved morphology rule '{saved['name']}'.")
        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

    def delete_selected_rule(self):
        row = self.rules_list.currentRow()
        if row < 0:
            return

        item = self.rules_list.item(row)
        rule_id = item.data(Qt.ItemDataRole.UserRole)
        self.backend.record_undo("Delete morphology rule", domains=("morphology",))
        self.backend.morphology.delete_rule(rule_id)
        self.new_rule_form()
        self.refresh_all()

        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

    # --- Paradigm Actions ---

    def new_paradigm_form(self):
        self._current_paradigm_id = None
        self.paradigms_list.clearSelection()
        self.par_name_edit.clear()
        self.par_pos_combo.setCurrentText("")
        self.par_rows_edit.setText("NOM, ACC, GEN")
        self.par_cols_edit.setText("SG, PL")
        self.par_sample_edit.clear()
        self.notes_table_name_edit.clear()
        self.paradigm_table.setRowCount(0)
        self.paradigm_table.setColumnCount(0)
        self.par_name_edit.setFocus()

    def _on_paradigm_selected(self, row: int):
        if row < 0:
            return

        item = self.paradigms_list.item(row)
        if not item:
            return

        pid = item.data(Qt.ItemDataRole.UserRole)
        par = self.backend.morphology.get_paradigm_by_id(pid)
        if not par:
            return

        self._current_paradigm_id = par["id"]
        self.par_name_edit.setText(par["name"])
        self.par_pos_combo.setCurrentText(par.get("pos", ""))
        self.par_rows_edit.setText(", ".join(par.get("row_labels", [])))
        self.par_cols_edit.setText(", ".join(par.get("col_labels", [])))
        self.par_sample_edit.setText(par.get("sample_word", ""))
        self.notes_table_name_edit.setText(par["name"])
        self._render_paradigm_preview()

    def _pick_sample_word(self):
        entries = self.backend.filter_dictionary()
        if not entries:
            QMessageBox.information(self, "Empty Dictionary", "Add words to your dictionary first.")
            return

        picker = WordPickerDialog(
            entries,
            title="Pick Sample Stem Word",
            prompt="Choose a dictionary word to preview in this paradigm:",
            parent=self,
        )
        try:
            if picker.exec() and picker.selected_word:
                self.par_sample_edit.setText(picker.selected_word["conlang"])
                if self._current_paradigm_id:
                    self.save_paradigm()
        finally:
            picker.deleteLater()

    def save_paradigm(self):
        name = self.par_name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing Name", "Please enter a paradigm name.")
            return

        row_labels = [x.strip() for x in self.par_rows_edit.text().split(",") if x.strip()]
        col_labels = [x.strip() for x in self.par_cols_edit.text().split(",") if x.strip()]
        if not row_labels or not col_labels:
            QMessageBox.warning(self, "Missing Headers", "Provide at least one row header and one column header.")
            return

        self.backend.record_undo(f"Save paradigm '{name}'", domains=("morphology",))
        existing = (
            self.backend.morphology.get_paradigm_by_id(self._current_paradigm_id)
            if self._current_paradigm_id
            else None
        )

        if existing:
            saved = self.backend.morphology.update_paradigm(
                existing["id"],
                name=name,
                pos=self.par_pos_combo.currentText().strip(),
                row_labels=row_labels,
                col_labels=col_labels,
                sample_word=self.par_sample_edit.text().strip(),
            )
        else:
            saved = self.backend.morphology.add_paradigm(
                name=name,
                pos=self.par_pos_combo.currentText().strip(),
                row_labels=row_labels,
                col_labels=col_labels,
                sample_word=self.par_sample_edit.text().strip(),
            )

        self._current_paradigm_id = saved["id"]

        if not self.notes_table_name_edit.text().strip():
            self.notes_table_name_edit.setText(saved["name"])

        self.refresh_all()

        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

    def delete_selected_paradigm(self):
        row = self.paradigms_list.currentRow()
        if row < 0:
            return

        pid = self.paradigms_list.item(row).data(Qt.ItemDataRole.UserRole)
        self.backend.record_undo("Delete paradigm", domains=("morphology",))
        self.backend.morphology.delete_paradigm(pid)
        self.new_paradigm_form()
        self.refresh_all()

        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

    def _render_paradigm_preview(self):
        if not self._current_paradigm_id:
            return

        par = self.backend.morphology.get_paradigm_by_id(self._current_paradigm_id)
        if not par:
            return

        sample = self.par_sample_edit.text().strip()
        matches = self.backend.dictionary.find_words_by_conlang(sample) if sample else []
        word_entry = matches[0] if matches else None

        table_data = self.backend.morphology.generate_paradigm_table(
            par["id"], sample_stem=sample, include_ipa=self.par_include_ipa_chk.isChecked(),
            alphabet_service=self.backend.alphabet, word_entry=word_entry
        )

        rows = table_data["row_headers"]
        cols = table_data["col_headers"]
        grid = table_data["data"]

        self.paradigm_table.clear()
        self.paradigm_table.setRowCount(len(rows))
        self.paradigm_table.setColumnCount(len(cols))
        self.paradigm_table.setVerticalHeaderLabels(rows)
        self.paradigm_table.setHorizontalHeaderLabels(cols)

        for r_idx, row_vals in enumerate(grid):
            for c_idx, val in enumerate(row_vals):
                item = QTableWidgetItem(str(val))
                assigned_ids = par["cell_rule_ids"][r_idx][c_idx]
                if assigned_ids:
                    rnames = [
                        (self.backend.morphology.get_rule_by_id(rid) or {}).get("name", rid) for rid in assigned_ids
                    ]
                    item.setToolTip("Assigned rules: " + " + ".join(rnames))
                else:
                    item.setToolTip("Auto-matched by row/column gloss tags (double-click to customize)")
                self.paradigm_table.setItem(r_idx, c_idx, item)

        self.paradigm_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

    def _edit_paradigm_cell_rules(self, row: int, col: int):
        if not self._current_paradigm_id:
            return

        par = self.backend.morphology.get_paradigm_by_id(self._current_paradigm_id)
        if not par:
            return

        cell_title = f"{par['row_labels'][row]} × {par['col_labels'][col]}"
        dlg = _CellRulesDialog(
            self.backend.morphology.get_rules(), par["cell_rule_ids"][row][col], cell_title, parent=self
        )
        try:
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self.backend.record_undo(f"Edit paradigm cell {cell_title}", domains=("morphology",))
                grid = [list(r) for r in par["cell_rule_ids"]]
                grid[row][col] = dlg.get_selected_rule_ids()
                self.backend.morphology.update_paradigm(par["id"], cell_rule_ids=grid)
                self._render_paradigm_preview()

                if hasattr(self.main_app, "update_undo_redo_actions"):
                    self.main_app.update_undo_redo_actions()
        finally:
            dlg.deleteLater()

    def generate_table_into_notes(self):
        if not self.par_name_edit.text().strip():
            QMessageBox.warning(self, "Missing Name", "Enter a paradigm name first.")
            return

        self.save_paradigm()
        if not self._current_paradigm_id:
            return

        table_name = self.notes_table_name_edit.text().strip() or self.par_name_edit.text().strip()
        chapter_idx = (
            self.notes_chapter_combo.currentData()
            if self.insert_chapter_chk.isChecked() and self.notes_chapter_combo.count() > 0 else None
        )

        self.backend.record_undo(f"Generate paradigm table '{table_name}'", domains=("grammar",))
        final_name = self.backend.generate_paradigm_into_notes(
            self._current_paradigm_id, table_name=table_name, sample_stem=self.par_sample_edit.text().strip(),
            include_ipa=self.par_include_ipa_chk.isChecked(), insert_into_chapter_index=chapter_idx
        )

        if hasattr(self.main_app, "tab_grammar"):
            self.main_app.tab_grammar.update_grammar_table_listbox()
            items = self.main_app.tab_grammar.table_listbox.findItems(final_name, Qt.MatchFlag.MatchExactly)
            if items:
                self.main_app.tab_grammar.table_listbox.setCurrentItem(items[0])
                self.main_app.tab_grammar.load_table_into_editor()
            self.main_app.tab_grammar.load_grammar_rules()

        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Generated paradigm table '{final_name}' into Notes.")

        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

        QMessageBox.information(
            self,
            "Table Generated",
            f"Saved table '{final_name}' into the Notes page"
            + (f" and embedded {{{{table:{final_name}}}}} in the selected chapter." if chapter_idx is not None else "."),
        )
