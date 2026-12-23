import csv
import os
import sys
from pathlib import Path

from PySide6.QtWidgets import (
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QComboBox,
    QTextEdit,
    QPushButton,
    QToolButton,
    QListWidget,
    QMessageBox,
    QDialog,
    QDialogButtonBox,
    QListWidgetItem,
    QStyle,
    QFormLayout,
    QScrollArea,
    QWidget,
    QFileDialog,
    QMenu,
    QCheckBox,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QProgressBar,
    QApplication,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QFont, QFontDatabase, QKeySequence, QPixmap, QShortcut

from src.backend.dictionary_service import DictionaryService
from src.backend.markup import build_gloss_markdown
from src.backend.swadesh_data import CORE_VOCAB_LISTS, check_core_vocab_coverage
from src.frontend.desktop.custom_widgets import IPALineEdit, MultiSelectComboBox


class WordDialog(QDialog):
    """Unified dialog window for adding a new word or editing an existing dictionary entry."""

    save_and_continue = Signal(dict)

    def __init__(
        self,
        word_classes,
        parent=None,
        entry_to_edit=None,
        default_word=None,
        default_english=None,
    ):
        super().__init__(parent)
        self.info_parent = parent
        self.word_classes = word_classes or []
        self.entry_to_edit = entry_to_edit
        self.is_edit_mode = entry_to_edit is not None
        self.new_entry_data = None

        self.main_app = getattr(self.info_parent, "main_app", None)
        self.backend = self.main_app.backend if self.main_app else getattr(self.info_parent, "backend", None)

        title = f"Edit '{self.entry_to_edit['conlang']}'" if self.is_edit_mode else "Add Word"
        self.setWindowTitle(title)
        self.setModal(False)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setMinimumSize(540, 440)

        layout = QGridLayout(self)
        self.setLayout(layout)

        # 1. Conlang Word
        layout.addWidget(QLabel("Conlang Word:"), 0, 0)
        self.con_entry = QLineEdit()
        if self.is_edit_mode:
            self.con_entry.setText(self.entry_to_edit["conlang"])
        elif default_word:
            self.con_entry.setText(default_word)
        self.con_entry.textChanged.connect(self._check_homonym_notice)
        layout.addWidget(self.con_entry, 0, 1, 1, 2)

        # Live homonym / duplicate indicator
        self.homonym_notice = QLabel("")
        self.homonym_notice.setStyleSheet(
            "color: #d97706; font-size: 11px; padding: 2px 4px;"
        )
        self.homonym_notice.setWordWrap(True)
        self.homonym_notice.hide()
        layout.addWidget(self.homonym_notice, 1, 1, 1, 2)

        # 2. English Translation
        layout.addWidget(QLabel("English Translation:"), 2, 0)
        self.eng_entry = QLineEdit()
        if self.is_edit_mode:
            self.eng_entry.setText(", ".join(self.entry_to_edit.get("english", [])))
        elif default_english:
            self.eng_entry.setText(default_english)
        else:
            self.eng_entry.setPlaceholderText("e.g., set, place")
        layout.addWidget(self.eng_entry, 2, 1, 1, 2)

        # 3. Syllabication
        layout.addWidget(QLabel("Syllabication:"), 3, 0)
        self.syllable_entry = QLineEdit()
        if self.is_edit_mode and self.entry_to_edit.get("syllable"):
            self.syllable_entry.setText(self.entry_to_edit["syllable"])
        else:
            self.syllable_entry.setPlaceholderText("e.g., ex·am·ple")
        layout.addWidget(self.syllable_entry, 3, 1, 1, 2)

        if self.main_app and self.main_app.backend.custom_font_enabled and self.main_app.custom_qfont:
            self.con_entry.setFont(self.main_app.custom_qfont)
            self.syllable_entry.setFont(self.main_app.custom_qfont)

        # 4. IPA Pronunciation
        layout.addWidget(QLabel("IPA Pronunciation:"), 4, 0)
        self.ipa_entry = IPALineEdit()
        if self.is_edit_mode and self.entry_to_edit.get("ipa"):
            self.ipa_entry.setText(self.entry_to_edit["ipa"])
        layout.addWidget(self.ipa_entry, 4, 1)

        self.btn_refresh_ipa = QPushButton("")
        refresh_icon = self.btn_refresh_ipa.style().standardIcon(QStyle.StandardPixmap.SP_BrowserReload)
        self.btn_refresh_ipa.setIcon(refresh_icon)
        self.btn_refresh_ipa.setToolTip("Auto-fill IPA from Custom Alphabet")
        self.btn_refresh_ipa.clicked.connect(self.fill_ipa)
        layout.addWidget(self.btn_refresh_ipa, 4, 2)

        # 5. Part of Speech
        layout.addWidget(QLabel("Part of Speech:"), 5, 0)
        self.pos_box = MultiSelectComboBox()
        self.pos_box.addItems(self.word_classes)
        if self.is_edit_mode:
            self.pos_box.set_selected(self.entry_to_edit.get("pos", []))
        layout.addWidget(self.pos_box, 5, 1, 1, 2)

        # 6. Description
        layout.addWidget(QLabel("Description:"), 6, 0, Qt.AlignmentFlag.AlignTop)
        self.desc_text = QTextEdit()
        self.desc_text.setMinimumHeight(100)
        if self.is_edit_mode:
            self.desc_text.setText(self.entry_to_edit.get("description", ""))
        layout.addWidget(self.desc_text, 6, 1, 1, 2)

        # 7. Tags + quick tag picker
        layout.addWidget(QLabel("Tags (comma-sep):"), 7, 0)
        self.tags_entry = QLineEdit()
        if self.is_edit_mode:
            self.tags_entry.setText(", ".join(self.entry_to_edit.get("tags", [])))
        else:
            self.tags_entry.setPlaceholderText("e.g., informal, tech")
        layout.addWidget(self.tags_entry, 7, 1)

        self.pick_tags_btn = QToolButton()
        self.pick_tags_btn.setText("Tags ▾")
        self.pick_tags_btn.setToolTip("Toggle existing project tags")
        self.pick_tags_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._tags_menu = QMenu(self.pick_tags_btn)
        self._tags_menu.aboutToShow.connect(self._populate_tags_menu)
        self.pick_tags_btn.setMenu(self._tags_menu)
        layout.addWidget(self.pick_tags_btn, 7, 2)

        # Buttons
        button_box = QHBoxLayout()
        hint_label = QLabel("Tip: Ctrl+Enter to save")
        hint_label.setStyleSheet("color: gray; font-size: 11px;")
        button_box.addWidget(hint_label)
        button_box.addStretch()

        if not self.is_edit_mode:
            self.save_another_button = QPushButton("Save && Add Another")
            self.save_another_button.clicked.connect(self._save_and_add_another)
            button_box.addWidget(self.save_another_button)

        self.save_button = QPushButton("Save")
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self.save_changes)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.reject)

        button_box.addWidget(self.save_button)
        button_box.addWidget(self.cancel_button)
        layout.addLayout(button_box, 8, 0, 1, 3)

        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.save_changes)
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=self.save_changes)

        self._check_homonym_notice(self.con_entry.text())

    def _populate_tags_menu(self):
        self._tags_menu.clear()
        if not self.backend:
            return
        existing_tags = self.backend.dictionary.get_tags()
        if not existing_tags:
            empty_act = QAction("(No saved tags yet)", self)
            empty_act.setEnabled(False)
            self._tags_menu.addAction(empty_act)
            return

        current_tags = set(DictionaryService.normalize_list_field(self.tags_entry.text()))
        for tag in existing_tags:
            act = QAction(tag, self)
            act.setCheckable(True)
            act.setChecked(tag in current_tags)
            act.triggered.connect(lambda checked=False, t=tag: self._toggle_tag_in_entry(t, checked))
            self._tags_menu.addAction(act)

    def _toggle_tag_in_entry(self, tag: str, checked: bool):
        tags = DictionaryService.normalize_list_field(self.tags_entry.text())
        if checked and tag not in tags:
            tags.append(tag)
        elif not checked and tag in tags:
            tags.remove(tag)
        self.tags_entry.setText(", ".join(tags))

    def _check_homonym_notice(self, text: str):
        if not self.backend:
            self.homonym_notice.hide()
            return
        clean = (text or "").strip()
        if not clean:
            self.homonym_notice.hide()
            return
        matches = self.backend.dictionary.find_words_by_conlang(clean)
        if self.is_edit_mode and self.entry_to_edit:
            matches = [m for m in matches if m.get("id") != self.entry_to_edit.get("id")]
        if matches:
            glosses = "; ".join(", ".join(m.get("english", [])) for m in matches[:2])
            extra = f" (+{len(matches) - 2} more)" if len(matches) > 2 else ""
            self.homonym_notice.setText(
                f"Note: '{clean}' already exists ({glosses}{extra}). Saving creates a homonym."
            )
            self.homonym_notice.show()
        else:
            self.homonym_notice.hide()

    def _collect_validated_data(self) -> dict | None:
        conlang = self.con_entry.text().strip()
        english = DictionaryService.normalize_list_field(self.eng_entry.text())
        pos = self.pos_box.get_selected()

        try:
            DictionaryService.validate_word_data(conlang, english, pos)
        except ValueError as e:
            QMessageBox.warning(self, "Input Error", str(e))
            return None

        return {
            "conlang": conlang,
            "english": english,
            "pos": pos,
            "description": self.desc_text.toPlainText().strip(),
            "tags": DictionaryService.normalize_list_field(self.tags_entry.text()),
            "ipa": self.ipa_entry.text().strip(),
            "syllable": self.syllable_entry.text().strip(),
        }

    def save_changes(self):
        data = self._collect_validated_data()
        if data is None:
            self.new_entry_data = None
            return
        self.new_entry_data = data
        self.accept()

    def _save_and_add_another(self):
        data = self._collect_validated_data()
        if data is None:
            return
        self.new_entry_data = data
        self.save_and_continue.emit(data)
        self.con_entry.clear()
        self.eng_entry.clear()
        self.syllable_entry.clear()
        self.ipa_entry.clear()
        self.desc_text.clear()
        self.tags_entry.clear()
        self.homonym_notice.hide()
        self.con_entry.setFocus()

    def fill_ipa(self):
        if not self.backend:
            return
        word = self.con_entry.text().strip()
        ipa = self.backend.word_to_ipa(word)
        self.ipa_entry.setText(ipa)


class WordPickerDialog(QDialog):
    """Searchable live-filtered word picker for etymology, relations, Notes, and Quick Jump."""

    def __init__(
        self,
        entries: list[dict],
        title: str = "Select Word",
        prompt: str = "Search by conlang word, English meaning, or IPA:",
        exclude_ids: set[str] | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumSize(460, 420)

        self.exclude_ids = exclude_ids or set()
        self.all_entries = [e for e in entries if e.get("id") not in self.exclude_ids]
        self.selected_word: dict | None = None
        self.selected_uuid: str | None = None

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(prompt))

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Type to filter words...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._populate_list)
        layout.addWidget(self.search_input)

        self.listbox = QListWidget()
        self.listbox.itemDoubleClicked.connect(lambda _: self.accept_selection())
        layout.addWidget(self.listbox, 1)

        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: gray; font-size: 11px;")
        layout.addWidget(self.count_label)

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btn_box.accepted.connect(self.accept_selection)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

        self._populate_list("")
        self.search_input.setFocus()

    def _populate_list(self, query: str):
        q = (query or "").strip().lower()
        self.listbox.clear()
        shown = 0
        for entry in self.all_entries:
            conlang = entry.get("conlang", "")
            english = ", ".join(entry.get("english", []))
            pos = ", ".join(entry.get("pos", []))
            ipa = entry.get("ipa", "")
            haystack = f"{conlang} {english} {ipa} {pos}".lower()
            if q and q not in haystack:
                continue

            ipa_part = f" /{ipa}/" if ipa else ""
            pos_part = f" ({pos})" if pos else ""
            item = QListWidgetItem(f"{conlang}{ipa_part}{pos_part} — {english}")
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self.listbox.addItem(item)
            shown += 1

        self.count_label.setText(f"{shown} of {len(self.all_entries)} words")
        if self.listbox.count() > 0:
            self.listbox.setCurrentRow(0)

    def accept_selection(self):
        selected = self.listbox.selectedItems()
        if not selected:
            QMessageBox.warning(self, "Selection Required", "Please select a word.")
            return
        entry = selected[0].data(Qt.ItemDataRole.UserRole)
        self.selected_word = entry
        self.selected_uuid = entry.get("id") if entry else None
        self.accept()


class ImportCsvDialog(QDialog):
    """Dialog to preview and import a UTF-8 CSV file into the active dictionary."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.csv_path: str | None = None
        self.import_summary: dict | None = None

        self.setWindowTitle("Import Dictionary from CSV")
        self.setModal(True)
        self.setMinimumSize(640, 440)

        layout = QVBoxLayout(self)

        file_row = QHBoxLayout()
        self.path_input = QLineEdit()
        self.path_input.setReadOnly(True)
        self.path_input.setPlaceholderText("Select a .csv file (columns: conlang, english, pos, ipa, ...)")
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_file)
        file_row.addWidget(self.path_input, 1)
        file_row.addWidget(browse_btn)
        layout.addLayout(file_row)

        mode_group = QGroupBox("Duplicate Conlang Word Handling")
        mode_layout = QHBoxLayout(mode_group)
        self.radio_skip = QRadioButton("Skip duplicates")
        self.radio_skip.setChecked(True)
        self.radio_overwrite = QRadioButton("Overwrite existing")
        self.radio_allow = QRadioButton("Allow homonyms")
        mode_layout.addWidget(self.radio_skip)
        mode_layout.addWidget(self.radio_overwrite)
        mode_layout.addWidget(self.radio_allow)
        layout.addWidget(mode_group)

        layout.addWidget(QLabel("File Preview (first 8 rows):"))
        self.preview_table = QTableWidget(0, 0)
        self.preview_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.preview_table, 1)

        self.info_label = QLabel(
            "Required headers: conlang (or word), english (or translation). "
            "Optional: pos, ipa, syllabication, description, tags, roots, derived, synonyms, antonyms."
        )
        self.info_label.setWordWrap(True)
        self.info_label.setStyleSheet("color: gray; font-size: 11px;")
        layout.addWidget(self.info_label)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.import_btn = QPushButton("Import Words")
        self.import_btn.setEnabled(False)
        self.import_btn.clicked.connect(self._run_import)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.import_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def _browse_file(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "Choose CSV File", "", "CSV Files (*.csv)")
        if not file_name:
            return
        self.load_csv_preview(file_name)

    def load_csv_preview(self, file_name: str):
        self.csv_path = file_name
        self.path_input.setText(file_name)
        try:
            with open(file_name, "r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
        except OSError as e:
            QMessageBox.warning(self, "Read Error", f"Could not read CSV file:\n{e}")
            self.import_btn.setEnabled(False)
            return

        if not rows:
            QMessageBox.warning(self, "Empty File", "The selected CSV file is empty.")
            self.import_btn.setEnabled(False)
            return

        headers = rows[0]
        sample = rows[1:9]
        self.preview_table.clear()
        self.preview_table.setColumnCount(len(headers))
        self.preview_table.setHorizontalHeaderLabels(headers)
        self.preview_table.setRowCount(len(sample))
        for r_idx, row in enumerate(sample):
            for c_idx in range(len(headers)):
                val = row[c_idx] if c_idx < len(row) else ""
                self.preview_table.setItem(r_idx, c_idx, QTableWidgetItem(val))
        self.preview_table.resizeColumnsToContents()
        self.info_label.setText(f"Detected {len(rows) - 1} data rows and {len(headers)} columns.")
        self.import_btn.setEnabled(True)

    def _run_import(self):
        if not self.csv_path:
            return
        mode = "skip"
        if self.radio_overwrite.isChecked():
            mode = "overwrite"
        elif self.radio_allow.isChecked():
            mode = "allow"
        try:
            self.import_summary = self.backend.dictionary.import_csv(self.csv_path, duplicate_mode=mode)
        except Exception as e:
            QMessageBox.critical(self, "Import Failed", f"Could not import CSV:\n{e}")
            return
        self.accept()


class SwadeshChecklistDialog(QDialog):
    """Interactive Swadesh 100 / Leipzig-Jakarta 100 core vocabulary coverage tool."""

    def __init__(self, backend, on_coin_word=None, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.on_coin_word = on_coin_word

        self.setWindowTitle("Core Vocabulary Checklist (Swadesh / Leipzig-Jakarta)")
        self.setModal(False)
        self.setMinimumSize(700, 540)

        layout = QVBoxLayout(self)

        top_bar = QHBoxLayout()
        top_bar.addWidget(QLabel("Word List:"))
        self.list_selector = QComboBox()
        self.list_selector.addItems(list(CORE_VOCAB_LISTS.keys()))
        self.list_selector.currentTextChanged.connect(self.refresh)
        top_bar.addWidget(self.list_selector)

        top_bar.addSpacing(12)
        self.filter_combo = QComboBox()
        self.filter_combo.addItems(["All Concepts", "Missing Only", "Covered Only"])
        self.filter_combo.currentIndexChanged.connect(self.refresh)
        top_bar.addWidget(self.filter_combo)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Filter concepts or category...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.refresh)
        top_bar.addWidget(self.search_input, 1)
        layout.addLayout(top_bar)

        progress_row = QHBoxLayout()
        self.coverage_label = QLabel("")
        self.coverage_label.setStyleSheet("font-weight: 600;")
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        progress_row.addWidget(self.coverage_label)
        progress_row.addWidget(self.progress_bar, 1)
        layout.addLayout(progress_row)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Category", "Concept", "Status", "Matching Conlang Words"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.itemDoubleClicked.connect(lambda _: self._coin_selected())
        layout.addWidget(self.table, 1)

        btn_row = QHBoxLayout()
        self.coin_btn = QPushButton("Coin Word for Selected Concept...")
        self.coin_btn.clicked.connect(self._coin_selected)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(self.coin_btn)
        btn_row.addWidget(refresh_btn)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        self.refresh()

    def refresh(self):
        list_name = self.list_selector.currentText()
        report = check_core_vocab_coverage(self.backend.dictionary.entries, list_name=list_name)
        self.coverage_label.setText(
            f"{report['covered']} / {report['total']} covered ({report['coverage_pct']}%)"
        )
        self.progress_bar.setValue(int(round(report["coverage_pct"])))

        mode = self.filter_combo.currentIndex()
        query = self.search_input.text().strip().lower()

        rows = []
        for item in report["items"]:
            if mode == 1 and item["covered"]:
                continue
            if mode == 2 and not item["covered"]:
                continue
            if query and query not in item["concept"].lower() and query not in item["category"].lower():
                continue
            rows.append(item)

        self.table.setRowCount(0)
        for item in rows:
            r = self.table.rowCount()
            self.table.insertRow(r)
            cat_item = QTableWidgetItem(item["category"])
            concept_item = QTableWidgetItem(item["concept"])
            concept_item.setData(Qt.ItemDataRole.UserRole, item["concept"])
            status_item = QTableWidgetItem("Covered" if item["covered"] else "Missing")
            matches_str = ", ".join(m["conlang"] for m in item["matches"])
            matches_item = QTableWidgetItem(matches_str)

            self.table.setItem(r, 0, cat_item)
            self.table.setItem(r, 1, concept_item)
            self.table.setItem(r, 2, status_item)
            self.table.setItem(r, 3, matches_item)

    def _coin_selected(self):
        row = self.table.currentRow()
        if row == -1:
            return
        concept = self.table.item(row, 1).data(Qt.ItemDataRole.UserRole)
        # Strip parenthetical hints like "1SG (I)" -> "I" or "fly (insect)" -> "fly"
        clean_concept = concept.split("(")[0].strip() or concept
        if self.on_coin_word:
            self.on_coin_word(clean_concept)


class ManageTagsDialog(QDialog):
    """Dialog window for managing the global list of tags."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.setWindowTitle("Manage Tags")
        self.setModal(False)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setMinimumSize(320, 420)

        layout = QVBoxLayout(self)

        self.listbox = QListWidget()
        self.listbox.addItems(self.backend.dictionary.get_tags())
        layout.addWidget(self.listbox)

        entry_frame = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("Enter new tag...")
        self.entry.returnPressed.connect(self.add_tag)
        self.add_btn = QPushButton("Add Tag")
        self.add_btn.clicked.connect(self.add_tag)
        entry_frame.addWidget(self.entry)
        entry_frame.addWidget(self.add_btn)
        layout.addLayout(entry_frame)

        self.remove_btn = QPushButton("Remove Selected Tag")
        self.remove_btn.clicked.connect(self.remove_tag)
        layout.addWidget(self.remove_btn)

        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self.accept)
        layout.addWidget(self.close_btn)

        self.tags_changed = False

    def add_tag(self):
        if self.backend.dictionary.add_tag(self.entry.text()):
            self.listbox.clear()
            self.listbox.addItems(self.backend.dictionary.get_tags())
            self.entry.clear()
            self.tags_changed = True

    def remove_tag(self):
        selected_items = self.listbox.selectedItems()
        if not selected_items:
            return

        tag_to_remove = selected_items[0].text()
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Really remove '{tag_to_remove}' from the global tag list?\n"
            "(This does NOT remove it from words.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            if self.backend.dictionary.remove_tag(tag_to_remove):
                self.listbox.takeItem(self.listbox.row(selected_items[0]))
                self.tags_changed = True


class ManagePOSDialog(QDialog):
    """Dialog window for managing the list of Parts of Speech."""

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.setWindowTitle("Manage Parts of Speech")
        self.setModal(False)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setMinimumSize(320, 420)

        layout = QVBoxLayout(self)

        self.listbox = QListWidget()
        self.listbox.addItems(self.backend.dictionary.get_parts_of_speech())
        layout.addWidget(self.listbox)

        entry_frame = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("Enter Part of Speech...")
        self.entry.returnPressed.connect(self.add_pos)
        self.add_btn = QPushButton("Add POS")
        self.add_btn.clicked.connect(self.add_pos)
        entry_frame.addWidget(self.entry)
        entry_frame.addWidget(self.add_btn)
        layout.addLayout(entry_frame)

        self.remove_btn = QPushButton("Remove Selected Part of Speech")
        self.remove_btn.clicked.connect(self.remove_pos)
        layout.addWidget(self.remove_btn)

        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self.accept)
        layout.addWidget(self.close_btn)

        self.pos_changed = False

    def add_pos(self):
        if self.backend.dictionary.add_part_of_speech(self.entry.text()):
            self.listbox.clear()
            self.listbox.addItems(self.backend.dictionary.get_parts_of_speech())
            self.entry.clear()
            self.pos_changed = True

    def remove_pos(self):
        selected_items = self.listbox.selectedItems()
        if not selected_items:
            return

        pos_to_remove = selected_items[0].text()
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Really remove '{pos_to_remove}' from the Parts of Speech list?\n"
            "(This does NOT remove it from words.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            if self.backend.dictionary.remove_part_of_speech(pos_to_remove):
                self.listbox.takeItem(self.listbox.row(selected_items[0]))
                self.pos_changed = True


class OpenProjectDialog(QDialog):
    def __init__(self, parent=None, allow_cancel=False):
        super().__init__(parent)
        self.main_app = parent
        self.allow_cancel = allow_cancel
        self.selected_project_name = None
        self.created_new = False

        self.setWindowTitle("Open / Create Project")
        self.setModal(True)
        self.setMinimumSize(400, 460)

        layout = QVBoxLayout(self)
        top_box = QGroupBox("Existing Projects")
        bottom_box = QGroupBox("Create New Project")
        top_frame = QVBoxLayout(top_box)
        bottom_frame = QHBoxLayout(bottom_box)

        self.project_list = QListWidget()
        self.project_list.itemDoubleClicked.connect(lambda _: self.open_project())
        last_project = self.main_app.backend.projects.get_last_project()
        selected_row = -1
        for idx, name in enumerate(self.main_app.backend.list_projects()):
            summary = self.main_app.backend.projects.get_project_summary(name)
            font_tag = " • Custom Font" if summary["has_custom_font"] else ""
            item = QListWidgetItem(f"{name}   ({summary['word_count']} words{font_tag})")
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.project_list.addItem(item)
            if name == last_project:
                selected_row = idx

        if selected_row >= 0:
            self.project_list.setCurrentRow(selected_row)
        elif self.project_list.count() > 0:
            self.project_list.setCurrentRow(0)

        top_frame.addWidget(self.project_list)

        self.auto_open_chk = QCheckBox("Automatically open last project on startup")
        self.auto_open_chk.setChecked(self.main_app.backend.projects.get_auto_open_last_project())
        self.auto_open_chk.toggled.connect(self.main_app.backend.projects.set_auto_open_last_project)
        top_frame.addWidget(self.auto_open_chk)

        top_submit = QPushButton("Open Selected Project")
        top_submit.clicked.connect(self.open_project)
        top_frame.addWidget(top_submit)

        self.project_create = QLineEdit()
        self.project_create.setPlaceholderText("New language project name...")
        self.project_create.returnPressed.connect(self.create_project)
        bottom_frame.addWidget(self.project_create, 1)

        bottom_submit = QPushButton("Create")
        bottom_submit.clicked.connect(self.create_project)
        bottom_frame.addWidget(bottom_submit)

        layout.addWidget(top_box, 1)
        layout.addWidget(bottom_box)

    def open_project(self):
        selected = self.project_list.selectedItems()
        if not selected:
            return
        name = selected[0].data(Qt.ItemDataRole.UserRole)
        if not name:
            return
        try:
            self.main_app.backend.open_project(name)
        except Exception as e:
            QMessageBox.warning(self, "Open Error", str(e))
            return

        self.selected_project_name = name
        self.created_new = False
        self.accept()

    def create_project(self):
        name = self.project_create.text().strip()
        if not name:
            return
        try:
            self.main_app.backend.create_project(name)
        except FileExistsError:
            QMessageBox.warning(self, "Invalid Input", "Project with this name already exists.")
            return
        except Exception as e:
            QMessageBox.warning(self, "Create Error", str(e))
            return

        self.selected_project_name = name
        self.created_new = True
        self.accept()

    def closeEvent(self, event):
        if self.allow_cancel:
            self.reject()
            event.accept()
        else:
            sys.exit()


class RenameProjectDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_app = parent

        self.setWindowTitle("Rename Project")
        self.setModal(True)
        self.setMinimumSize(320, 160)

        layout = QVBoxLayout(self)
        box = QGroupBox("Rename Project")
        frame = QGridLayout(box)

        self.project_name = QLineEdit()
        if self.main_app and self.main_app.backend.current_project_name:
            self.project_name.setText(self.main_app.backend.current_project_name)
        self.project_name.returnPressed.connect(self.rename_project)
        frame.addWidget(self.project_name, 0, 0)

        top_submit = QPushButton("Rename")
        top_submit.clicked.connect(self.rename_project)
        frame.addWidget(top_submit, 1, 0)

        layout.addWidget(box)

    def rename_project(self):
        new_name = self.project_name.text().strip()
        if not new_name:
            return

        try:
            self.main_app.backend.rename_current_project(new_name)
        except FileExistsError:
            QMessageBox.warning(self, "Invalid Input", "Project with this name already exists.")
            return
        except Exception as e:
            QMessageBox.warning(self, "Rename Error", str(e))
            return

        self.main_app.setWindowTitle(f"{new_name} Dictionary")
        self.accept()


class WarningDialog(QDialog):
    def __init__(self, message, parent=None):
        super().__init__(parent)
        self.setWindowTitle("WARNING!")

        qbtn = QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        self.buttonBox = QDialogButtonBox(qbtn)
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)

        layout = QVBoxLayout()
        lbl = QLabel(message)
        lbl.setWordWrap(True)
        layout.addWidget(lbl)
        layout.addWidget(self.buttonBox)
        self.setLayout(layout)


class SecondaryCheckDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ARE YOU SURE?!?")

        layout = QVBoxLayout()
        qbtn = QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel

        layout.addWidget(QLabel('Type "CONFIRM" to proceed with the action.'))
        self.entry_field = QLineEdit()
        layout.addWidget(self.entry_field)

        self.buttonBox = QDialogButtonBox(qbtn)
        self.buttonBox.accepted.connect(self.check_confirm)
        self.buttonBox.rejected.connect(self.reject)
        layout.addWidget(self.buttonBox)
        self.setLayout(layout)

    def check_confirm(self):
        if self.entry_field.text().strip().lower() == "confirm":
            self.accept()


class ImportantWarningDialog(QDialog):
    def __init__(self, message, parent=None):
        super().__init__(parent)
        self.setWindowTitle("WARNING!")

        qbtn = QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        self.buttonBox = QDialogButtonBox(qbtn)
        self.buttonBox.accepted.connect(self.run_check)
        self.buttonBox.rejected.connect(self.reject)

        layout = QVBoxLayout()
        lbl = QLabel(message)
        lbl.setWordWrap(True)
        layout.addWidget(lbl)
        layout.addWidget(self.buttonBox)
        self.setLayout(layout)

    def run_check(self):
        dialog = SecondaryCheckDialog(self)
        if dialog.exec():
            self.accept()
        else:
            self.reject()


class DebugDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Debug Menu")
        self.setModal(False)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setMinimumSize(600, 300)

        layout = QVBoxLayout(self)
        self.infobox = QTextEdit(self)
        self.infobox.setReadOnly(True)
        layout.addWidget(self.infobox)

        info = parent.backend.get_debug_info()
        self.infobox.setText(
            f"Directory: {info['data_directory']}\n"
            f"Active Project: {info['active_project']}\n"
            f"Project Location: {info['project_directory']}\n"
            f"Assets Root: {info['assets_root']}\n"
            f"Sound Location: {info['sound_location']}\n"
            f"Images Location: {info['images_location']}"
        )
        self.setLayout(layout)


class WordSelectionDialog(QDialog):
    def __init__(self, words, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select Word")
        self.setModal(True)
        self.selected_uuid = None

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Multiple words found."))

        self.listbox = QListWidget()
        for word in words:
            pos_str = ", ".join(word.get("pos", [])) if isinstance(word.get("pos"), list) else str(word.get("pos", ""))
            display_text = f"{word['conlang']} ({pos_str}) - {', '.join(word.get('english', []))}"
            item = QListWidgetItem(display_text)
            item.setData(Qt.ItemDataRole.UserRole, word["id"])
            self.listbox.addItem(item)
        self.listbox.itemDoubleClicked.connect(lambda _: self.accept_selection())
        layout.addWidget(self.listbox)

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btn_box.accepted.connect(self.accept_selection)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

    def accept_selection(self):
        selected = self.listbox.selectedItems()
        if selected:
            self.selected_uuid = selected[0].data(Qt.ItemDataRole.UserRole)
            self.accept()
        else:
            QMessageBox.warning(self, "Selection Required", "Please select a word.")


class GlossDialog(QDialog):
    """Modal for building a Leipzig-style interlinear gloss block."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Interlinear Gloss Builder")
        self.setMinimumWidth(460)

        layout = QFormLayout(self)
        self.original_edit = QLineEdit()
        self.morphemes_edit = QLineEdit()
        self.gloss_edit = QLineEdit()
        self.translation_edit = QLineEdit()

        layout.addRow("Original Text:", self.original_edit)
        layout.addRow("Morphemes:", self.morphemes_edit)
        layout.addRow("Gloss:", self.gloss_edit)
        layout.addRow("Free Translation:", self.translation_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def get_markdown(self):
        return build_gloss_markdown(
            self.original_edit.text(),
            self.morphemes_edit.text(),
            self.gloss_edit.text(),
            self.translation_edit.text(),
        )


class ImageManagementDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_app = parent

        self.setWindowTitle("Manage Images")
        self.setModal(True)
        self.setMinimumSize(560, 460)

        self.main_layout = QVBoxLayout(self)

        top_bar = QHBoxLayout()
        import_btn = QPushButton("Import Image...")
        import_btn.clicked.connect(self.import_image)
        top_bar.addWidget(import_btn)
        top_bar.addStretch()
        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: gray;")
        top_bar.addWidget(self.count_label)
        self.main_layout.addLayout(top_bar)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_widget = QWidget()

        self.box = QGroupBox("Imported Images")
        self.frame = QGridLayout(self.box)

        scroll_layout = QVBoxLayout(self.scroll_widget)
        scroll_layout.addWidget(self.box)
        scroll_layout.addStretch()

        self.scroll_area.setWidget(self.scroll_widget)
        self.main_layout.addWidget(self.scroll_area)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        self.main_layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

        self.populate_images()

    def import_image(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Import Image", "", "Images (*.png *.jpg *.jpeg *.gif *.bmp *.webp)"
        )
        if not file_path:
            return
        try:
            self.main_app.backend.projects.import_image(file_path)
            self.populate_images()
        except OSError as e:
            QMessageBox.warning(self, "Import Error", f"Could not import image:\n{e}")

    def populate_images(self):
        for i in reversed(range(self.frame.count())):
            widget = self.frame.itemAt(i).widget()
            if widget:
                widget.setParent(None)

        images_dir = self.main_app.backend.projects.get_images_dir()
        images = self.main_app.backend.projects.list_images()
        self.count_label.setText(f"{len(images)} image(s)")

        if not images:
            empty = QLabel("No images imported yet.")
            empty.setStyleSheet("color: gray; padding: 12px;")
            self.frame.addWidget(empty, 0, 0)
            return

        for row, image_name in enumerate(images):
            img_path = images_dir / image_name

            thumb_label = QLabel()
            thumb_label.setFixedSize(56, 56)
            thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pix = QPixmap(str(img_path))
            dim_text = ""
            if not pix.isNull():
                dim_text = f"{pix.width()}×{pix.height()} px"
                thumb_label.setPixmap(
                    pix.scaled(52, 52, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                )
            else:
                thumb_label.setText("[img]")

            size_kb = round(img_path.stat().st_size / 1024, 1) if img_path.exists() else 0
            info_text = f"{image_name}\n{dim_text} ({size_kb} KB)" if dim_text else f"{image_name} ({size_kb} KB)"
            name_label = QLabel(info_text)

            copy_btn = QPushButton("Copy Markdown")
            copy_btn.clicked.connect(lambda checked=False, name=image_name: self.copy_markdown(name))

            delete_btn = QPushButton("Delete")
            delete_btn.clicked.connect(lambda checked=False, name=image_name: self.delete_image(name))

            self.frame.addWidget(thumb_label, row, 0)
            self.frame.addWidget(name_label, row, 1)
            self.frame.addWidget(copy_btn, row, 2)
            self.frame.addWidget(delete_btn, row, 3)

    def copy_markdown(self, image_name: str):
        stem = os.path.splitext(image_name)[0]
        QApplication.clipboard().setText(f"![{stem}]({image_name})")
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Copied Markdown link for '{image_name}'.")

    def delete_image(self, image_name):
        reply = QMessageBox.question(
            self,
            "Confirm Deletion",
            f"Are you sure you want to delete '{image_name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.main_app.backend.projects.delete_image(image_name)
                self.populate_images()
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Could not delete file:\n{e}")


class CustomFontManagerDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.main_app = parent
        self.setWindowTitle("Custom Conlang Font Manager")
        self.resize(360, 180)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.load_btn = QPushButton("Load / Replace Font (.ttf / .otf)")
        self.load_btn.clicked.connect(self.load_font)
        layout.addWidget(self.load_btn)

        self.remove_btn = QPushButton("Remove Font")
        self.remove_btn.clicked.connect(self.remove_font)
        layout.addWidget(self.remove_btn)

        self.setLayout(layout)
        self.update_ui_state()

    def update_ui_state(self):
        if self.main_app.backend.has_custom_font:
            fam = self.main_app.font_family_name or Path(self.main_app.backend.custom_font_path).name
            self.status_label.setText(f"Custom font loaded: {fam}")
            self.remove_btn.setEnabled(True)
        else:
            self.status_label.setText("No custom font loaded for this project.")
            self.remove_btn.setEnabled(False)

    def load_font(self):
        if self.main_app.backend.has_custom_font:
            response = WarningDialog(
                "A font already exists for this project. Adding a new font will remove this one. Proceed?",
                self,
            )
            if not response.exec():
                return

        file_name, _ = QFileDialog.getOpenFileName(
            self, "Add Custom Font", "", "Font Files (*.ttf *.otf)"
        )
        if not file_name:
            return

        try:
            self.main_app.backend.install_custom_font(file_name)
        except Exception as e:
            QMessageBox.warning(self, "Error Loading Font", f"Could not load font file: {e}")
            return

        self.main_app.reload_qt_custom_font()
        self.main_app.tab_dictionary.refresh_font()
        self.main_app.tab_alphabet.update_font()
        if hasattr(self.main_app, "tab_word_generator"):
            self.main_app.tab_word_generator.refresh_font()
        if hasattr(self.main_app, "update_status_bar"):
            self.main_app.update_status_bar()
        self.update_ui_state()

    def remove_font(self):
        try:
            self.main_app.backend.remove_custom_font()
        except Exception as e:
            QMessageBox.warning(self, "Error Removing Font", f"Could not remove font files: {e}")
            return

        self.main_app.reload_qt_custom_font()
        self.main_app.tab_dictionary.refresh_font()
        self.main_app.tab_alphabet.update_font()
        if hasattr(self.main_app, "tab_word_generator"):
            self.main_app.tab_word_generator.refresh_font()
        if hasattr(self.main_app, "update_status_bar"):
            self.main_app.update_status_bar()
        self.update_ui_state()
        QMessageBox.information(self, "Success", "Custom font successfully removed.")


class FontManagerDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.main_app = parent
        self.setWindowTitle("App UI Font Manager")
        self.setMinimumSize(360, 200)

        layout = QVBoxLayout(self)
        box = QGroupBox("Select Application UI Font")
        frame = QGridLayout(box)

        self.font_select = QComboBox()
        self.font_select.addItems(self.main_app.backend.projects.list_app_fonts())
        current_font = self.main_app.backend.projects.get_app_font()
        if current_font:
            self.font_select.setCurrentText(current_font)
        frame.addWidget(self.font_select, 0, 0, 1, 2)

        upload_btn = QPushButton("Upload Font (.ttf/.otf)...")
        upload_btn.clicked.connect(self.upload_font)
        frame.addWidget(upload_btn, 1, 0)

        submit = QPushButton("Apply Font", self)
        submit.clicked.connect(self.select_font)
        frame.addWidget(submit, 1, 1)

        layout.addWidget(box)

    def select_font(self):
        font_name = self.font_select.currentText()
        if not font_name:
            return
        self.main_app.backend.projects.set_app_font(font_name)
        resolved = self.main_app.backend.projects.get_app_font_path()
        self.main_app.backend.app_font_path = resolved
        applied_live = False
        if resolved and resolved.exists():
            font_id = QFontDatabase.addApplicationFont(str(resolved))
            if font_id != -1:
                families = QFontDatabase.applicationFontFamilies(font_id)
                if families and QApplication.instance():
                    QApplication.instance().setFont(QFont(families[0], 11))
                    applied_live = True

        if applied_live:
            if hasattr(self.main_app, "show_status"):
                self.main_app.show_status(f"Applied app font: {font_name}")
        else:
            QMessageBox.information(self, "Success", "Font saved and will update when you restart the app.")
        self.accept()

    def upload_font(self):
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Add Font", "", "Font Files (*.ttf *.otf)"
        )
        if not file_name:
            return
        try:
            dest = self.main_app.backend.projects.upload_app_font(file_name)
        except Exception as e:
            QMessageBox.warning(self, "Error Loading Font", f"Could not load font file: {e}")
            return

        self.font_select.clear()
        self.font_select.addItems(self.main_app.backend.projects.list_app_fonts())
        self.font_select.setCurrentText(dest.name)
