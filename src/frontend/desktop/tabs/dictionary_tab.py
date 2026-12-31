from PySide6.QtWidgets import (
    QWidget, QTabWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, QLineEdit, QTextEdit, QPushButton, QToolButton,
    QListWidget, QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QMessageBox, QInputDialog,
    QListWidgetItem, QComboBox, QCheckBox, QMenu, QHeaderView, QAbstractItemView, QApplication, QSplitter
)
from PySide6.QtCore import Qt, QTimer, QEvent
from PySide6.QtGui import QAction, QKeySequence, QShortcut

from src.frontend.desktop.custom_widgets import DeselectableListWidget, ConlangTableWidgetItem
from src.frontend.desktop.dialogs import (
    ManageCustomFieldsDialog, ManagePOSDialog, ManageTagsDialog, WordDialog, WordPickerDialog
)


class DictionaryTab(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.backend = main_app.backend

        main_layout = QHBoxLayout(self)
        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        main_layout.addWidget(splitter)

        # --- Left Panel ---
        left_panel = QWidget()
        left_panel_layout = QVBoxLayout(left_panel)
        left_panel_layout.setContentsMargins(0, 0, 4, 0)
        left_panel.setMinimumWidth(240)
        left_panel.setMaximumWidth(360)

        search_frame = QGroupBox("Search & Filter")
        search_frame_layout = QVBoxLayout(search_frame)
        search_frame_layout.setSpacing(6)

        search_frame_layout.addWidget(QLabel("Search Term:"))
        self.search_entry = QLineEdit()
        self.search_entry.setPlaceholderText("Search lexicon...")
        self.search_entry.setClearButtonEnabled(True)

        search_shortcut = QShortcut(QKeySequence("Ctrl+F"), self)
        search_shortcut.activated.connect(self.search_entry.setFocus)

        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(250)
        self.search_timer.timeout.connect(self.update_word_display)

        self.search_entry.textChanged.connect(self.search_timer.start)
        self.default_font = self.search_entry.font()
        if self.main_app.custom_qfont and self.backend.custom_font_enabled:
            self.search_entry.setFont(self.main_app.custom_qfont)
        search_frame_layout.addWidget(self.search_entry)

        scope_row = QHBoxLayout()
        self.search_scope_combo = QComboBox()
        self.search_scope_combo.addItem("All Fields", "all")
        self.search_scope_combo.addItem("Conlang", "conlang")
        self.search_scope_combo.addItem("English", "english")
        self.search_scope_combo.addItem("IPA", "ipa")
        self.search_scope_combo.addItem("Description", "description")
        self.search_scope_combo.currentIndexChanged.connect(self.update_word_display)
        scope_row.addWidget(self.search_scope_combo, 1)

        self.regex_checkbox = QCheckBox("Regex")
        self.regex_checkbox.setToolTip("Use Regular Expression matching in search")
        self.regex_checkbox.toggled.connect(self.update_word_display)
        scope_row.addWidget(self.regex_checkbox)
        search_frame_layout.addLayout(scope_row)

        search_frame_layout.addWidget(QLabel("Quick Health Filter:"))
        self.health_filter_combo = QComboBox()
        self.health_filter_combo.addItem("All Words", "")
        self.health_filter_combo.addItem("Missing IPA", "missing_ipa")
        self.health_filter_combo.addItem("Missing Syllabication", "missing_syllable")
        self.health_filter_combo.addItem("Missing Description", "missing_description")
        self.health_filter_combo.addItem("Homonyms Only", "homonyms")
        self.health_filter_combo.currentIndexChanged.connect(self.update_word_display)
        search_frame_layout.addWidget(self.health_filter_combo)

        search_frame_layout.addSpacing(8)

        search_frame_layout.addWidget(QLabel("Filter by Part of Speech:"))
        self.filter_pos_listbox = DeselectableListWidget()
        self.filter_pos_listbox.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.filter_pos_listbox.itemSelectionChanged.connect(self.update_word_display)
        self.filter_pos_listbox.setFixedHeight(115)
        search_frame_layout.addWidget(self.filter_pos_listbox)

        self.update_filter_pos_listbox()

        search_frame_layout.addSpacing(6)

        search_frame_layout.addWidget(QLabel("Filter by Tags (match all):"))
        self.tag_filter_listbox = DeselectableListWidget()
        self.tag_filter_listbox.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.tag_filter_listbox.itemSelectionChanged.connect(self.update_word_display)
        self.tag_filter_listbox.setFixedHeight(115)
        search_frame_layout.addWidget(self.tag_filter_listbox)

        search_frame_layout.addSpacing(6)

        manage_row = QHBoxLayout()
        manage_tags_button = QPushButton("Tags")
        manage_tags_button.setToolTip("Manage project tags")
        manage_tags_button.clicked.connect(self.manage_tags)
        pos_button = QPushButton("POS")
        pos_button.setToolTip("Manage Parts of Speech")
        pos_button.clicked.connect(self.manage_pos)
        cf_button = QPushButton("Custom Fields")
        cf_button.setToolTip("Manage custom word fields (e.g., Gender, Transitivity)")
        cf_button.clicked.connect(self.manage_custom_fields)
        manage_row.addWidget(manage_tags_button)
        manage_row.addWidget(pos_button)
        manage_row.addWidget(cf_button)
        search_frame_layout.addLayout(manage_row)

        clear_button = QPushButton("Clear Filters / Show All")
        clear_button.clicked.connect(self.clear_filters)
        search_frame_layout.addWidget(clear_button)

        left_panel_layout.addWidget(search_frame)
        left_panel_layout.addStretch(1)
        splitter.addWidget(left_panel)

        # --- Right Panel ---
        right_panel = QWidget()
        right_panel_layout = QVBoxLayout(right_panel)
        right_panel_layout.setContentsMargins(4, 0, 0, 0)

        right_v_splitter = QSplitter(Qt.Orientation.Vertical, self)
        right_panel_layout.addWidget(right_v_splitter)

        dict_frame = QGroupBox("Dictionary")
        dict_frame_layout = QVBoxLayout(dict_frame)

        top_info_row = QHBoxLayout()
        self.word_count_label = QLabel("Showing 0 of 0 words")
        self.word_count_label.setStyleSheet("color: gray; font-weight: 600;")
        top_info_row.addWidget(self.word_count_label)
        top_info_row.addStretch()

        swadesh_btn = QPushButton("Core Vocab Checklist")
        swadesh_btn.setToolTip("Check Swadesh 100 / Leipzig-Jakarta coverage (Ctrl+Shift+S)")
        swadesh_btn.clicked.connect(self._open_swadesh)
        top_info_row.addWidget(swadesh_btn)
        dict_frame_layout.addLayout(top_info_row)

        self.cols = ("Conlang Word", "IPA", "English Translation", "Part of Speech", "Tags")
        self.tree = QTableWidget(0, len(self.cols))
        self.tree.setStyleSheet("QTableWidget { background-color: palette(base); }")
        self.tree.setHorizontalHeaderLabels(self.cols)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tree.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_table_context_menu)
        self.tree.verticalHeader().setVisible(False)
        self.tree.horizontalHeader().setStretchLastSection(True)
        self.tree.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.tree.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.tree.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tree.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        self.tree.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
        self.tree.horizontalHeader().setMinimumSectionSize(95)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(0, Qt.SortOrder.AscendingOrder)

        self.tree.installEventFilter(self)
        self.tree.itemSelectionChanged.connect(self.on_item_select)
        self.tree.itemDoubleClicked.connect(self.on_item_double_click)

        dict_frame_layout.addWidget(self.tree)

        button_frame = QHBoxLayout()
        add_button = QPushButton("+ Add Word")
        add_button.clicked.connect(lambda: self.add_word(flag=True))
        add_button.setShortcut("Ctrl+N")

        edit_button = QPushButton("Edit")
        edit_button.clicked.connect(self.edit_word)
        edit_button.setShortcut("Ctrl+E")

        dup_button = QPushButton("Duplicate")
        dup_button.clicked.connect(self.duplicate_selected_word)

        delete_button = QPushButton("Delete")
        delete_button.clicked.connect(self.delete_word)

        bulk_btn = QToolButton()
        bulk_btn.setText("Bulk Actions ▾")
        bulk_btn.setToolTip("Apply actions to all selected rows (Shift+Click / Ctrl+Click)")
        bulk_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        bulk_menu = QMenu(bulk_btn)

        act_bulk_add_tag = QAction("Add Tag to Selected...", self)
        act_bulk_add_tag.triggered.connect(self.bulk_add_tag)
        bulk_menu.addAction(act_bulk_add_tag)

        act_bulk_rem_tag = QAction("Remove Tag from Selected...", self)
        act_bulk_rem_tag.triggered.connect(self.bulk_remove_tag)
        bulk_menu.addAction(act_bulk_rem_tag)

        act_bulk_add_pos = QAction("Add Part of Speech to Selected...", self)
        act_bulk_add_pos.triggered.connect(self.bulk_add_pos)
        bulk_menu.addAction(act_bulk_add_pos)

        act_bulk_ipa = QAction("Generate IPA for Selected", self)
        act_bulk_ipa.triggered.connect(self.bulk_generate_ipa)
        bulk_menu.addAction(act_bulk_ipa)

        bulk_menu.addSeparator()
        act_bulk_del = QAction("Delete All Selected...", self)
        act_bulk_del.triggered.connect(self.delete_word)
        bulk_menu.addAction(act_bulk_del)
        bulk_btn.setMenu(bulk_menu)

        font_toggle_button = QPushButton("Toggle Custom Font")
        font_toggle_button.clicked.connect(self.toggle_font)

        button_frame.addWidget(add_button)
        button_frame.addWidget(edit_button)
        button_frame.addWidget(dup_button)
        button_frame.addWidget(delete_button)
        button_frame.addWidget(bulk_btn)
        button_frame.addStretch(1)
        button_frame.addWidget(font_toggle_button)
        dict_frame_layout.addLayout(button_frame)

        right_v_splitter.addWidget(dict_frame)

        # Details Notebook
        self.details_notebook = QTabWidget()

        desc_tab = QWidget()
        desc_tab_layout = QVBoxLayout(desc_tab)
        self.display_description_text = QTextEdit()
        self.display_description_text.setReadOnly(True)
        desc_tab_layout.addWidget(self.display_description_text)
        self.details_notebook.addTab(desc_tab, "Description")

        etym_tab = QWidget()
        etym_tab_layout = QHBoxLayout(etym_tab)

        roots_frame = QGroupBox("Root Words (comes from)")
        roots_frame_layout = QVBoxLayout(roots_frame)
        self.roots_listbox = QListWidget()
        self.roots_listbox.itemDoubleClicked.connect(self.jump_to_word_from_listbox)
        roots_frame_layout.addWidget(self.roots_listbox)
        roots_btn_layout = QHBoxLayout()
        add_root_btn = QPushButton("Add Root")
        add_root_btn.clicked.connect(lambda: self.add_etymology_link("root"))
        del_root_btn = QPushButton("Remove")
        del_root_btn.clicked.connect(lambda: self.remove_etymology_link("root"))
        roots_btn_layout.addWidget(add_root_btn)
        roots_btn_layout.addWidget(del_root_btn)
        roots_frame_layout.addLayout(roots_btn_layout)

        derived_frame = QGroupBox("Derived Words (leads to)")
        derived_frame_layout = QVBoxLayout(derived_frame)
        self.derived_listbox = QListWidget()
        self.derived_listbox.itemDoubleClicked.connect(self.jump_to_word_from_listbox)
        derived_frame_layout.addWidget(self.derived_listbox)
        derived_btn_layout = QHBoxLayout()
        add_derived_btn = QPushButton("Add Derived")
        add_derived_btn.clicked.connect(lambda: self.add_etymology_link("derived"))
        del_derived_btn = QPushButton("Remove")
        del_derived_btn.clicked.connect(lambda: self.remove_etymology_link("derived"))
        derived_btn_layout.addWidget(add_derived_btn)
        derived_btn_layout.addWidget(del_derived_btn)
        derived_frame_layout.addLayout(derived_btn_layout)

        tree_frame = QGroupBox("Etymology Tree (double-click to jump)")
        tree_frame_layout = QVBoxLayout(tree_frame)
        self.etymology_tree = QTreeWidget()
        self.etymology_tree.setHeaderHidden(True)
        self.etymology_tree.itemDoubleClicked.connect(self._jump_to_word_from_tree)
        tree_frame_layout.addWidget(self.etymology_tree)

        etym_tab_layout.addWidget(roots_frame, 1)
        etym_tab_layout.addWidget(derived_frame, 1)
        etym_tab_layout.addWidget(tree_frame, 1)
        self.details_notebook.addTab(etym_tab, "Etymology")

        lex_rel_tab = QWidget()
        lex_rel_tab_layout = QHBoxLayout(lex_rel_tab)

        synonyms_frame = QGroupBox("Synonyms")
        synonyms_frame_layout = QVBoxLayout(synonyms_frame)
        self.synonyms_listbox = QListWidget()
        self.synonyms_listbox.itemDoubleClicked.connect(self.jump_to_word_from_listbox)
        synonyms_frame_layout.addWidget(self.synonyms_listbox)
        synonyms_btn_layout = QHBoxLayout()
        add_synonym_btn = QPushButton("Add Synonym")
        add_synonym_btn.clicked.connect(lambda: self.add_lex_rel_link("synonym"))
        del_synonym_btn = QPushButton("Remove")
        del_synonym_btn.clicked.connect(lambda: self.remove_lex_rel_link("synonym"))
        synonyms_btn_layout.addWidget(add_synonym_btn)
        synonyms_btn_layout.addWidget(del_synonym_btn)
        synonyms_frame_layout.addLayout(synonyms_btn_layout)

        antonyms_frame = QGroupBox("Antonyms")
        antonyms_frame_layout = QVBoxLayout(antonyms_frame)
        self.antonyms_listbox = QListWidget()
        self.antonyms_listbox.itemDoubleClicked.connect(self.jump_to_word_from_listbox)
        antonyms_frame_layout.addWidget(self.antonyms_listbox)
        antonyms_btn_layout = QHBoxLayout()
        add_antonym_btn = QPushButton("Add Antonym")
        add_antonym_btn.clicked.connect(lambda: self.add_lex_rel_link("antonym"))
        del_antonym_btn = QPushButton("Remove")
        del_antonym_btn.clicked.connect(lambda: self.remove_lex_rel_link("antonym"))
        antonyms_btn_layout.addWidget(add_antonym_btn)
        antonyms_btn_layout.addWidget(del_antonym_btn)
        antonyms_frame_layout.addLayout(antonyms_btn_layout)

        lex_rel_tab_layout.addWidget(synonyms_frame)
        lex_rel_tab_layout.addWidget(antonyms_frame)
        self.details_notebook.addTab(lex_rel_tab, "Lexical Relations")

        right_v_splitter.addWidget(self.details_notebook)
        right_v_splitter.setSizes([500, 240])
        splitter.addWidget(right_panel)
        splitter.setSizes([270, 820])

    # --- Helpers ---

    def _open_swadesh(self):
        if hasattr(self.main_app, "open_swadesh_checklist"):
            self.main_app.open_swadesh_checklist()

    def _notify_status(self, message: str):
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(message)

    def _refresh_dependent_views(self):
        if hasattr(self.main_app, "tab_stats"):
            self.main_app.tab_stats.refresh_stats_page()
        if hasattr(self.main_app, "tab_ipa"):
            self.main_app.tab_ipa.refresh_inventory_highlight()
        if hasattr(self.main_app, "tab_flashcards"):
            self.main_app.tab_flashcards.refresh_filters()
        if hasattr(self.main_app, "update_status_bar"):
            self.main_app.update_status_bar()
        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

    def get_selected_word_ids(self) -> list[str]:
        selected_rows = sorted({idx.row() for idx in self.tree.selectedIndexes()})
        ids: list[str] = []
        for row in selected_rows:
            item = self.tree.item(row, 0)
            if item:
                wid = item.data(Qt.ItemDataRole.UserRole)
                if wid:
                    ids.append(wid)
        return ids

    def apply_health_filter(self, filter_code: str):
        self.clear_filters()
        idx = self.health_filter_combo.findData(filter_code)
        if idx >= 0:
            self.health_filter_combo.setCurrentIndex(idx)
        self.main_app.focus_dictionary_panel()

    # --- Table Rendering ---

    def populate_dictionary_list(self, entries):
        self.tree.setSortingEnabled(False)
        try:
            self.tree.itemSelectionChanged.disconnect(self.on_item_select)
        except TypeError:
            pass

        self.tree.setRowCount(0)

        for entry in entries:
            row_position = self.tree.rowCount()
            self.tree.insertRow(row_position)

            tags_str = ", ".join(entry.get("tags", []))
            english_str = ", ".join(entry.get("english", []))
            pos_str = ", ".join(entry.get("pos", []))
            ipa_str = f"/{entry['ipa']}/" if entry.get("ipa") else ""

            conlang_item = ConlangTableWidgetItem(entry["conlang"], self.backend)
            if self.backend.custom_font_enabled and self.main_app.custom_qfont:
                conlang_item.setFont(self.main_app.custom_qfont)
            else:
                conlang_item.setFont(QApplication.font())

            ipa_item = QTableWidgetItem(ipa_str)
            english_item = QTableWidgetItem(english_str)
            pos_item = QTableWidgetItem(pos_str)
            tags_item = QTableWidgetItem(tags_str)

            for cell in (ipa_item, english_item, pos_item, tags_item):
                cell.setFont(QApplication.font())

            if entry.get("syllable"):
                conlang_item.setToolTip(f"Syllabication: {entry['syllable']}")

            conlang_item.setData(Qt.ItemDataRole.UserRole, entry["id"])

            self.tree.setItem(row_position, 0, conlang_item)
            self.tree.setItem(row_position, 1, ipa_item)
            self.tree.setItem(row_position, 2, english_item)
            self.tree.setItem(row_position, 3, pos_item)
            self.tree.setItem(row_position, 4, tags_item)

        total_count = len(self.backend.dictionary.entries)
        shown_count = len(entries)
        self.word_count_label.setText(f"Showing {shown_count:,} of {total_count:,} words")

        self.tree.setSortingEnabled(True)
        self.tree.itemSelectionChanged.connect(self.on_item_select)
        self.on_item_select()

    def update_word_display(self, event=None):
        search_in = self.search_scope_combo.currentData() or "all"
        if self.backend.custom_font_enabled and search_in == "conlang" and self.main_app.custom_qfont:
            self.search_entry.setFont(self.main_app.custom_qfont)
        else:
            self.search_entry.setFont(self.default_font)

        selected_pos = {item.text() for item in self.filter_pos_listbox.selectedItems()}
        selected_tags = {item.text() for item in self.tag_filter_listbox.selectedItems()}

        health_code = self.health_filter_combo.currentData() or ""
        missing_field = None
        only_homonyms = False
        if health_code == "missing_ipa":
            missing_field = "ipa"
        elif health_code == "missing_syllable":
            missing_field = "syllable"
        elif health_code == "missing_description":
            missing_field = "description"
        elif health_code == "homonyms":
            only_homonyms = True

        filtered_list = self.backend.filter_dictionary(
            search_term=self.search_entry.text(),
            search_in=search_in,
            pos_filter=selected_pos or None,
            tag_filters=selected_tags or None,
            use_regex=self.regex_checkbox.isChecked(),
            missing_field=missing_field,
            only_homonyms=only_homonyms,
        )
        self.populate_dictionary_list(filtered_list)

    # --- Context Menu ---

    def _show_table_context_menu(self, pos):
        index = self.tree.indexAt(pos)
        if not index.isValid():
            return

        selected_ids = self.get_selected_word_ids()
        if not selected_ids:
            self.tree.selectRow(index.row())
            selected_ids = self.get_selected_word_ids()

        menu = QMenu(self)
        if len(selected_ids) == 1:
            entry = self.backend.dictionary.get_word_by_id(selected_ids[0])
            if not entry:
                return

            act_edit = QAction(f"Edit '{entry['conlang']}'...", self)
            act_edit.triggered.connect(self.edit_word)
            menu.addAction(act_edit)

            act_dup = QAction("Duplicate Word", self)
            act_dup.triggered.connect(self.duplicate_selected_word)
            menu.addAction(act_dup)

            copy_menu = menu.addMenu("Copy")
            act_copy_word = QAction("Copy Conlang Word", self)
            act_copy_word.triggered.connect(lambda: self._copy_text(entry["conlang"], "word"))
            copy_menu.addAction(act_copy_word)

            if entry.get("ipa"):
                act_copy_ipa = QAction(f"Copy IPA (/{entry['ipa']}/)", self)
                act_copy_ipa.triggered.connect(lambda: self._copy_text(f"/{entry['ipa']}/", "IPA"))
                copy_menu.addAction(act_copy_ipa)

            act_copy_script = QAction(f"Copy ConlangMark Script {{{{f:{entry['conlang']}}}}}", self)
            act_copy_script.triggered.connect(
                lambda: self._copy_text(f"{{{{f:{entry['conlang']}}}}}", "ConlangMark script")
            )
            copy_menu.addAction(act_copy_script)

            act_copy_cite = QAction(f"Copy ConlangMark Citation {{{{w:{entry['conlang']}}}}}", self)
            act_copy_cite.triggered.connect(
                lambda: self._copy_text(f"{{{{w:{entry['conlang']}}}}}", "ConlangMark citation")
            )
            copy_menu.addAction(act_copy_cite)

            rel_menu = menu.addMenu("Add Relation")
            rel_menu.addAction("Add Root Word...", lambda: self.add_etymology_link("root"))
            rel_menu.addAction("Add Derived Word...", lambda: self.add_etymology_link("derived"))
            rel_menu.addAction("Add Synonym...", lambda: self.add_lex_rel_link("synonym"))
            rel_menu.addAction("Add Antonym...", lambda: self.add_lex_rel_link("antonym"))

            menu.addSeparator()
            act_del = QAction(f"Delete '{entry['conlang']}'", self)
            act_del.triggered.connect(self.delete_word)
            menu.addAction(act_del)
        else:
            menu.addAction(f"Add Tag to {len(selected_ids)} Words...", self.bulk_add_tag)
            menu.addAction(f"Remove Tag from {len(selected_ids)} Words...", self.bulk_remove_tag)
            menu.addAction(f"Add POS to {len(selected_ids)} Words...", self.bulk_add_pos)
            menu.addAction(f"Generate IPA for {len(selected_ids)} Words", self.bulk_generate_ipa)
            menu.addSeparator()
            menu.addAction(f"Delete {len(selected_ids)} Selected Words...", self.delete_word)

        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _copy_text(self, text: str, label: str):
        QApplication.clipboard().setText(text)
        self._notify_status(f"Copied {label}: {text}")

    # --- CRUD & Bulk Operations ---

    def add_word(self, word=None, flag=None, default_english=None, on_saved=None):
        dialog = WordDialog(
            self.backend.dictionary.word_classes,
            parent=self,
            default_word=word,
            default_english=default_english,
        )
        self.add_word_dialog = dialog
        dialog.save_and_continue.connect(
            lambda data: self._commit_new_word_data(data, select_after=bool(flag), on_saved=on_saved)
        )
        dialog.accepted.connect(
            lambda dlg=dialog: self._process_new_word(dialog=dlg, flag=flag, on_saved=on_saved)
        )
        dialog.finished.connect(
            lambda _res, dlg=dialog: self._clear_dialog_ref("add_word_dialog", dlg)
        )
        dialog.show()

    def _clear_dialog_ref(self, attr_name: str, dialog):
        if getattr(self, attr_name, None) is dialog:
            setattr(self, attr_name, None)

    def _commit_new_word_data(self, new_data: dict, select_after: bool = False, on_saved=None):
        self.backend.record_undo(f"Add word '{new_data['conlang']}'", domains=("dictionary",))

        try:
            new_entry, tags_updated = self.backend.dictionary.add_word(
                conlang=new_data["conlang"], english=new_data["english"], pos=new_data["pos"],
                description=new_data["description"], tags=new_data["tags"], ipa=new_data["ipa"],
                syllable=new_data["syllable"], custom_fields=new_data.get("custom_fields"),
            )
        except ValueError as e:
            QMessageBox.warning(self, "Input Error", str(e))
            return

        if tags_updated:
            self.update_tag_filter_listbox()

        self.update_word_display()
        if select_after:
            self.select_word_in_table(new_entry["id"])

        self._refresh_dependent_views()
        self._notify_status(f"Added word '{new_entry['conlang']}'.")
        if callable(on_saved):
            on_saved(new_entry)

    def _process_new_word(self, dialog=None, flag=None, on_saved=None):
        dlg = dialog or getattr(self, "add_word_dialog", None)
        new_data = dlg.new_entry_data if dlg is not None else None
        if not new_data:
            return
        self._commit_new_word_data(new_data, select_after=bool(flag), on_saved=on_saved)

    def duplicate_selected_word(self):
        selected_ids = self.get_selected_word_ids()
        if not selected_ids:
            QMessageBox.warning(self, "Selection Error", "Please select a word to duplicate.")
            return

        self.backend.record_undo("Duplicate word", domains=("dictionary",))
        copy_entry = self.backend.dictionary.duplicate_word(selected_ids[0])
        if copy_entry:
            self.update_word_display()
            self.select_word_in_table(copy_entry["id"])
            self._refresh_dependent_views()
            self._notify_status(f"Duplicated '{copy_entry['conlang']}'.")

    def delete_word(self):
        selected_ids = self.get_selected_word_ids()
        if not selected_ids:
            QMessageBox.warning(self, "Selection Error", "Please select a word to delete.")
            return

        if len(selected_ids) == 1:
            entry = self.backend.dictionary.get_word_by_id(selected_ids[0])
            if not entry:
                return
            prompt = f"Are you sure you want to delete '{entry['conlang']}'?"
        else:
            prompt = f"Are you sure you want to delete {len(selected_ids)} selected words?"

        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            prompt,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self.backend.record_undo(f"Delete {len(selected_ids)} word(s)", domains=("dictionary",))
        deleted = self.backend.dictionary.bulk_delete_words(selected_ids)
        self.update_word_display()
        self._refresh_dependent_views()
        self._notify_status(f"Deleted {deleted} word(s).")

    def bulk_add_tag(self):
        selected_ids = self.get_selected_word_ids()
        if not selected_ids:
            QMessageBox.information(self, "Bulk Action", "Select one or more words first.")
            return

        tags = self.backend.dictionary.get_tags()
        tag, ok = QInputDialog.getItem(
            self, "Bulk Add Tag", f"Add tag to {len(selected_ids)} selected word(s):", tags, 0,
            True
        )

        if not ok or not tag.strip():
            return

        self.backend.record_undo(f"Bulk add tag '{tag.strip()}'", domains=("dictionary",))
        count = self.backend.dictionary.bulk_add_tag(selected_ids, tag)
        self.update_tag_filter_listbox()
        self.update_word_display()
        self._refresh_dependent_views()
        self._notify_status(f"Added tag '{tag.strip()}' to {count} word(s).")

    def bulk_remove_tag(self):
        selected_ids = self.get_selected_word_ids()
        if not selected_ids:
            QMessageBox.information(self, "Bulk Action", "Select one or more words first.")
            return

        tags = self.backend.dictionary.get_tags()
        if not tags:
            return

        tag, ok = QInputDialog.getItem(
            self, "Bulk Remove Tag", f"Remove tag from {len(selected_ids)} selected word(s):", tags, 0,
            False
        )

        if not ok or not tag.strip():
            return

        self.backend.record_undo(f"Bulk remove tag '{tag.strip()}'", domains=("dictionary",))
        count = self.backend.dictionary.bulk_remove_tag(selected_ids, tag)
        self.update_word_display()
        self._refresh_dependent_views()
        self._notify_status(f"Removed tag '{tag.strip()}' from {count} word(s).")

    def bulk_add_pos(self):
        selected_ids = self.get_selected_word_ids()
        if not selected_ids:
            QMessageBox.information(self, "Bulk Action", "Select one or more words first.")
            return

        pos_list = self.backend.dictionary.get_parts_of_speech()
        pos, ok = QInputDialog.getItem(
            self, "Bulk Add Part of Speech", f"Add POS to {len(selected_ids)} selected word(s):", pos_list, 0, True
        )
        if not ok or not pos.strip():
            return

        self.backend.record_undo(f"Bulk add POS '{pos.strip()}'", domains=("dictionary",))
        count = self.backend.dictionary.bulk_add_pos(selected_ids, pos)
        self.update_filter_pos_listbox()
        self.update_word_display()
        self._refresh_dependent_views()
        self._notify_status(f"Added POS '{pos.strip()}' to {count} word(s).")

    def bulk_generate_ipa(self):
        selected_ids = self.get_selected_word_ids()
        if not selected_ids:
            QMessageBox.information(self, "Bulk Action", "Select one or more words first.")
            return

        self.backend.record_undo("Generate IPA for selected", domains=("dictionary",))
        modified = []
        for wid in selected_ids:
            entry = self.backend.dictionary.get_word_by_id(wid)
            if entry:
                entry["ipa"] = self.backend.word_to_ipa(entry.get("conlang", ""))
                modified.append(entry)

        if modified:
            self.backend.dictionary.persist_words(modified)
            self.update_word_display()
            self._refresh_dependent_views()
            self._notify_status(f"Generated IPA for {len(modified)} selected word(s).")

    def edit_word(self):
        selected_row = self.tree.currentRow()
        if selected_row == -1:
            QMessageBox.warning(self, "Selection Error", "Please select a word to edit.")
            return

        word_id = self.tree.item(selected_row, 0).data(Qt.ItemDataRole.UserRole)
        entry = self.backend.dictionary.get_word_by_id(word_id)
        self.entry_to_edit = entry
        if not entry:
            return

        dialog = WordDialog(self.backend.dictionary.word_classes, self, entry)
        self.edit_word_dialog = dialog
        dialog.accepted.connect(lambda dlg=dialog, target=entry: self._process_edit_word(dlg, target))
        dialog.finished.connect(
            lambda _res, dlg=dialog: self._clear_dialog_ref("edit_word_dialog", dlg)
        )
        dialog.show()

    def _process_edit_word(self, dialog=None, entry_to_edit=None):
        dlg = dialog or getattr(self, "edit_word_dialog", None)
        target_entry = entry_to_edit or getattr(self, "entry_to_edit", None)
        new_data = dlg.new_entry_data if dlg is not None else None
        if not new_data or not target_entry:
            return

        self.backend.record_undo(f"Edit word '{target_entry['conlang']}'", domains=("dictionary",))

        try:
            updated_entry, tags_updated = self.backend.dictionary.update_word(
                word_id=target_entry["id"], conlang=new_data["conlang"], english=new_data["english"],
                pos=new_data["pos"], description=new_data["description"], tags=new_data["tags"], ipa=new_data["ipa"],
                syllable=new_data["syllable"], custom_fields=new_data.get("custom_fields")
            )
        except ValueError as e:
            QMessageBox.warning(self, "Input Error", str(e))
            return

        if tags_updated:
            self.update_tag_filter_listbox()

        self.update_word_display()
        self.select_word_in_table(updated_entry["id"])
        self._refresh_dependent_views()
        self._notify_status(f"Updated '{updated_entry['conlang']}'.")

    def on_item_double_click(self, item):
        self.edit_word()

    def on_item_select(self):
        selected_row = self.tree.currentRow()
        entry = None
        if selected_row != -1 and self.tree.item(selected_row, 0):
            word_id = self.tree.item(selected_row, 0).data(Qt.ItemDataRole.UserRole)
            entry = self.backend.dictionary.get_word_by_id(word_id)

        font_family = (
            self.main_app.font_family_name
            if (self.backend.custom_font_enabled and self.main_app.custom_qfont and self.main_app.font_family_name)
            else None
        )
        description = self.backend.dictionary.format_word_detail_html(entry, custom_font_family=font_family)
        self.display_description_text.setText(description)
        self.update_etymology_display(entry)
        self.update_lex_rel_display(entry)

    def clear_filters(self):
        self.search_entry.clear()
        self.regex_checkbox.setChecked(False)
        self.health_filter_combo.setCurrentIndex(0)
        self.search_scope_combo.setCurrentIndex(0)
        self.filter_pos_listbox.clearSelection()
        self.tag_filter_listbox.clearSelection()
        self.update_word_display()

    def update_tag_filter_listbox(self):
        selected_tags = {item.text() for item in self.tag_filter_listbox.selectedItems()}
        self.tag_filter_listbox.clear()

        new_items = []
        for tag in self.backend.dictionary.get_tags():
            item = QListWidgetItem(tag)
            item.setFont(QApplication.font())
            self.tag_filter_listbox.addItem(item)
            if tag in selected_tags:
                new_items.append(item)

        for item in new_items:
            item.setSelected(True)

    def update_filter_pos_listbox(self):
        selected_pos = {item.text() for item in self.filter_pos_listbox.selectedItems()}
        self.filter_pos_listbox.clear()

        new_items = []
        for pos in self.backend.dictionary.get_parts_of_speech():
            item = QListWidgetItem(pos)
            item.setFont(QApplication.font())
            self.filter_pos_listbox.addItem(item)
            if pos in selected_pos:
                new_items.append(item)

        for item in new_items:
            item.setSelected(True)

    def manage_tags(self):
        dialog = ManageTagsDialog(self.backend, self)
        try:
            dialog.exec()
            if dialog.tags_changed:
                self.update_tag_filter_listbox()
        finally:
            dialog.deleteLater()

    def manage_pos(self):
        dialog = ManagePOSDialog(self.backend, self)
        try:
            dialog.exec()
            if dialog.pos_changed:
                self.update_filter_pos_listbox()
        finally:
            dialog.deleteLater()

    def manage_custom_fields(self):
        dialog = ManageCustomFieldsDialog(self.backend, self)
        try:
            dialog.exec()
            if dialog.changed:
                self.update_word_display()
                self._refresh_dependent_views()
        finally:
            dialog.deleteLater()

    def toggle_font(self, no_recur=False):
        saved_row = self.tree.currentRow()
        has_selection = saved_row != -1

        if not no_recur:
            self.backend.toggle_custom_font()

        self.tree.blockSignals(True)
        self.update_word_display()
        self.tree.blockSignals(False)

        if has_selection:
            QTimer.singleShot(0, lambda: self._force_reselect(saved_row))

        if not no_recur:
            self.main_app.toggle_font("dict")

    def _force_reselect(self, row):
        if 0 <= row < self.tree.rowCount():
            self.tree.selectRow(row)
            self.tree.setCurrentCell(row, 0)
            item = self.tree.item(row, 0)
            if item:
                self.tree.scrollToItem(item)

    def get_entry_by_id(self, word_id):
        return self.backend.dictionary.get_word_by_id(word_id)

    # --- Etymology & Relations ---

    def update_etymology_display(self, entry):
        self.roots_listbox.clear()
        self.derived_listbox.clear()
        self.etymology_tree.clear()
        if not entry:
            return

        related = self.backend.dictionary.get_related_words(entry["id"])
        for root_entry in related["roots"]:
            gloss = ", ".join(root_entry.get("english", []))
            item = QListWidgetItem(f"{root_entry['conlang']} — {gloss}")
            item.setData(Qt.ItemDataRole.UserRole, root_entry["id"])
            self.roots_listbox.addItem(item)

        for derived_entry in related["derived"]:
            gloss = ", ".join(derived_entry.get("english", []))
            item = QListWidgetItem(f"{derived_entry['conlang']} — {gloss}")
            item.setData(Qt.ItemDataRole.UserRole, derived_entry["id"])
            self.derived_listbox.addItem(item)

        tree_data = self.backend.dictionary.get_etymology_tree(entry["id"])
        ancestors_root = QTreeWidgetItem(["↑ Ancestors (Roots)"])
        descendants_root = QTreeWidgetItem(["↓ Descendants (Derived)"])

        def _populate_branch(parent_node: QTreeWidgetItem, nodes: list[dict]):
            for node in nodes:
                e = node["entry"]
                gloss = ", ".join(e.get("english", []))
                child = QTreeWidgetItem([f"{e['conlang']} — {gloss}"])
                child.setData(0, Qt.ItemDataRole.UserRole, e["id"])
                parent_node.addChild(child)
                _populate_branch(child, node.get("children", []))

        _populate_branch(ancestors_root, tree_data["ancestors"])
        _populate_branch(descendants_root, tree_data["descendants"])

        if ancestors_root.childCount() > 0:
            self.etymology_tree.addTopLevelItem(ancestors_root)
            ancestors_root.setExpanded(True)
        if descendants_root.childCount() > 0:
            self.etymology_tree.addTopLevelItem(descendants_root)
            descendants_root.setExpanded(True)
        self.etymology_tree.expandAll()

    def update_lex_rel_display(self, entry):
        self.synonyms_listbox.clear()
        self.antonyms_listbox.clear()
        if not entry:
            return

        related = self.backend.dictionary.get_related_words(entry["id"])
        for syn_entry in related["synonyms"]:
            gloss = ", ".join(syn_entry.get("english", []))
            item = QListWidgetItem(f"{syn_entry['conlang']} — {gloss}")
            item.setData(Qt.ItemDataRole.UserRole, syn_entry["id"])
            self.synonyms_listbox.addItem(item)

        for ant_entry in related["antonyms"]:
            gloss = ", ".join(ant_entry.get("english", []))
            item = QListWidgetItem(f"{ant_entry['conlang']} — {gloss}")
            item.setData(Qt.ItemDataRole.UserRole, ant_entry["id"])
            self.antonyms_listbox.addItem(item)

    def _pick_target_word_id(self, title: str, prompt: str, exclude_id: str) -> str | None:
        sorted_entries = self.backend.filter_dictionary()
        picker = WordPickerDialog(sorted_entries, title=title, prompt=prompt, exclude_ids={exclude_id}, parent=self)
        try:
            if picker.exec():
                return picker.selected_uuid
        finally:
            picker.deleteLater()

        return None

    def add_etymology_link(self, link_type):
        selected_row = self.tree.currentRow()
        if selected_row == -1:
            return

        selected_word_id = self.tree.item(selected_row, 0).data(Qt.ItemDataRole.UserRole)
        entry_a = self.backend.dictionary.get_word_by_id(selected_word_id)
        if not entry_a:
            return

        prompt = f"Choose a word that is a {link_type} of '{entry_a['conlang']}':"
        word_b_id = self._pick_target_word_id(f"Add {link_type.title()} Word", prompt, selected_word_id)
        if not word_b_id:
            return

        try:
            self.backend.dictionary.add_etymology_link(selected_word_id, word_b_id, link_type)
        except ValueError as e:
            QMessageBox.warning(self, "Self-Link", str(e))
            return

        self.update_etymology_display(entry_a)
        self._refresh_dependent_views()

    def remove_etymology_link(self, link_type):
        selected_row = self.tree.currentRow()
        if selected_row == -1:
            return

        selected_word_id = self.tree.item(selected_row, 0).data(Qt.ItemDataRole.UserRole)
        entry_a = self.backend.dictionary.get_word_by_id(selected_word_id)
        if not entry_a:
            return

        listbox = self.roots_listbox if link_type == "root" else self.derived_listbox
        selected_items = listbox.selectedItems()
        if not selected_items:
            return

        word_b_id = selected_items[0].data(Qt.ItemDataRole.UserRole)
        self.backend.dictionary.remove_etymology_link(selected_word_id, word_b_id, link_type)
        self.update_etymology_display(entry_a)
        self._refresh_dependent_views()

    def add_lex_rel_link(self, link_type):
        selected_row = self.tree.currentRow()
        if selected_row == -1:
            return

        selected_word_id = self.tree.item(selected_row, 0).data(Qt.ItemDataRole.UserRole)
        entry_a = self.backend.dictionary.get_word_by_id(selected_word_id)
        if not entry_a:
            return

        prompt = f"Choose a word that is a {link_type} of '{entry_a['conlang']}':"
        word_b_id = self._pick_target_word_id(f"Add {link_type.title()}", prompt, selected_word_id)
        if not word_b_id:
            return

        try:
            self.backend.dictionary.add_lexical_relation(selected_word_id, word_b_id, link_type)
        except ValueError as e:
            QMessageBox.warning(self, "Self-Link", str(e))
            return

        self.update_lex_rel_display(entry_a)

    def remove_lex_rel_link(self, link_type):
        selected_row = self.tree.currentRow()
        if selected_row == -1:
            return

        selected_word_id = self.tree.item(selected_row, 0).data(Qt.ItemDataRole.UserRole)
        entry_a = self.backend.dictionary.get_word_by_id(selected_word_id)
        if not entry_a:
            return

        listbox = self.synonyms_listbox if link_type == "synonym" else self.antonyms_listbox
        selected_items = listbox.selectedItems()
        if not selected_items:
            return

        word_b_id = selected_items[0].data(Qt.ItemDataRole.UserRole)
        self.backend.dictionary.remove_lexical_relation(selected_word_id, word_b_id, link_type)
        self.update_lex_rel_display(entry_a)

    def select_word_in_table(self, word_id):
        for row in range(self.tree.rowCount()):
            item = self.tree.item(row, 0)
            if item and item.data(Qt.ItemDataRole.UserRole) == word_id:
                self.tree.clearSelection()
                self.tree.selectRow(row)
                self.tree.setCurrentItem(item)
                self.tree.scrollToItem(item, QAbstractItemView.ScrollHint.EnsureVisible)
                return

        if self.search_entry.text() or self.health_filter_combo.currentIndex() != 0 or self.filter_pos_listbox.selectedItems() or self.tag_filter_listbox.selectedItems():
            self.clear_filters()
            for row in range(self.tree.rowCount()):
                item = self.tree.item(row, 0)
                if item and item.data(Qt.ItemDataRole.UserRole) == word_id:
                    self.tree.clearSelection()
                    self.tree.selectRow(row)
                    self.tree.setCurrentItem(item)
                    self.tree.scrollToItem(item, QAbstractItemView.ScrollHint.EnsureVisible)
                    return

    def jump_to_word_from_listbox(self, item: QListWidgetItem):
        word_id = item.data(Qt.ItemDataRole.UserRole)
        if word_id:
            self.select_word_in_table(word_id)
            self.main_app.focus_dictionary_panel()

    def _jump_to_word_from_tree(self, item: QTreeWidgetItem, _col: int):
        word_id = item.data(0, Qt.ItemDataRole.UserRole)
        if word_id:
            self.select_word_in_table(word_id)
            self.main_app.focus_dictionary_panel()

    def eventFilter(self, source, event):
        if source == self.tree and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
                self.delete_word()
                return True

            if event.key() in (Qt.Key.Key_Enter, Qt.Key.Key_Return):
                self.edit_word()
                return True

        return super().eventFilter(source, event)

    def refresh_font(self):
        self.update_word_display()
