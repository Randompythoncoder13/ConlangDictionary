from PySide6.QtCore import Qt, QRect, QSize, QPoint
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QToolButton,
    QLineEdit,
    QScrollArea,
    QLayout,
    QStyle,
    QMessageBox,
    QProgressDialog,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QGroupBox,
    QMenu,
    QApplication,
)
from PySide6.QtGui import QAction

from src.frontend.desktop.custom_widgets import LetterBlock, IPALineEdit
from src.frontend.desktop.dialogs import WarningDialog


class AlphabetTab(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.backend = main_app.backend
        self.blocks: list[LetterBlock] = []

        self.init_ui()
        self.load_data()

    def init_ui(self):
        main_layout = QVBoxLayout(self)

        # --- Add Letter / Digraph Bar ---
        control_layout = QHBoxLayout()

        self.input_letter = QLineEdit()
        self.input_letter.setPlaceholderText("Letter / Digraph (e.g., A, sh, ng)")
        self.input_letter.returnPressed.connect(self.add_block)

        self.input_ipa = IPALineEdit()
        self.input_ipa.setPlaceholderText("IPA (e.g., æ, ʃ, ŋ)")
        self.input_ipa.returnPressed.connect(self.add_block)

        btn_add = QPushButton("+ Add")
        btn_add.clicked.connect(self.add_block)

        btn_font = QPushButton("Toggle Custom Font")
        btn_font.clicked.connect(self.toggle_font)

        btn_ipa_tools = QToolButton()
        btn_ipa_tools.setText("IPA & Starter Tools ▾")
        btn_ipa_tools.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        ipa_menu = QMenu(btn_ipa_tools)

        act_pop_empty = QAction("Populate Empty IPA Fields", self)
        act_pop_empty.triggered.connect(lambda: self.populate_ipa(overwrite=False))
        ipa_menu.addAction(act_pop_empty)

        act_pop_all = QAction("Regenerate ALL IPA Fields (Overwrite)...", self)
        act_pop_all.triggered.connect(lambda: self.populate_ipa(overwrite=True))
        ipa_menu.addAction(act_pop_all)

        ipa_menu.addSeparator()
        act_latin = QAction("Add Default Latin Alphabet (a–z)", self)
        act_latin.triggered.connect(self.load_default_latin)
        ipa_menu.addAction(act_latin)

        btn_ipa_tools.setMenu(ipa_menu)

        control_layout.addWidget(self.input_letter, 1)
        control_layout.addWidget(self.input_ipa, 1)
        control_layout.addWidget(btn_add)
        control_layout.addWidget(btn_font)
        control_layout.addWidget(btn_ipa_tools)

        main_layout.addLayout(control_layout)

        # --- Live Transliteration & IPA Tester ---
        tester_box = QGroupBox("Live Orthography → IPA Tester")
        tester_layout = QHBoxLayout(tester_box)
        self.tester_input = QLineEdit()
        self.tester_input.setPlaceholderText("Type any conlang word to test digraph splitting & IPA output...")
        self.tester_input.setClearButtonEnabled(True)
        self.tester_input.textChanged.connect(self._update_tester_output)

        self.tester_tokens_label = QLabel("Tokens: —")
        self.tester_tokens_label.setStyleSheet("color: gray;")

        self.tester_ipa_label = QLabel("IPA: /—/")
        self.tester_ipa_label.setStyleSheet("font-weight: 600; padding: 0 8px;")
        self.tester_ipa_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        copy_ipa_btn = QPushButton("Copy IPA")
        copy_ipa_btn.clicked.connect(self._copy_tester_ipa)

        tester_layout.addWidget(self.tester_input, 2)
        tester_layout.addWidget(self.tester_tokens_label, 1)
        tester_layout.addWidget(self.tester_ipa_label, 1)
        tester_layout.addWidget(copy_ipa_btn)
        main_layout.addWidget(tester_box)

        # --- Letter Blocks Area ---
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QScrollArea.NoFrame)

        self.flow_widget = QWidget()
        self.flow_layout = FlowLayout(self.flow_widget, margin=10, h_spacing=10, v_spacing=10)
        self.scroll_area.setWidget(self.flow_widget)

        main_layout.addWidget(self.scroll_area, 1)

    def _update_tester_output(self, text: str | None = None):
        word = (self.tester_input.text() if text is None else text).strip()
        if not word:
            self.tester_tokens_label.setText("Tokens: —")
            self.tester_ipa_label.setText("IPA: /—/")
            return
        tokens = self.backend.alphabet.tokenize_word(word)
        ipa = self.backend.word_to_ipa(word)
        self.tester_tokens_label.setText("Tokens: " + " · ".join(tokens))
        self.tester_ipa_label.setText(f"IPA: /{ipa}/")

    def _copy_tester_ipa(self):
        word = self.tester_input.text().strip()
        if not word:
            return
        ipa = self.backend.word_to_ipa(word)
        QApplication.clipboard().setText(f"/{ipa}/")
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Copied IPA: /{ipa}/")

    def _make_block_widget(self, letter: str, ipa: str) -> LetterBlock:
        custom_qfont = self.main_app.custom_qfont if self.backend.has_custom_font else None
        sound_path = self.backend.projects.get_ipa_sound_path(ipa) if ipa else None
        block = LetterBlock(letter, ipa, custom_qfont, sound_path=sound_path)
        block.update_display(self.backend.custom_font_enabled and self.backend.has_custom_font)

        block.move_left_sig.connect(self.move_block_left)
        block.move_right_sig.connect(self.move_block_right)
        block.delete_sig.connect(self.delete_block)
        block.edit_sig.connect(self.edit_block)
        return block

    def _rebuild_blocks_from_backend(self):
        while self.flow_layout.count():
            item = self.flow_layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
                item.widget().deleteLater()

        self.blocks = []
        for entry in self.backend.alphabet.get_entries():
            block = self._make_block_widget(entry["letter"], entry["ipa"])
            self.blocks.append(block)
            self.flow_layout.addWidget(block)
        self._update_tester_output()

    def _notify_dictionary_sort_changed(self):
        if hasattr(self.main_app, "tab_dictionary"):
            self.main_app.tab_dictionary.update_word_display()
        if hasattr(self.main_app, "tab_ipa"):
            self.main_app.tab_ipa.refresh_inventory_highlight()

    def add_block(self):
        letter = self.input_letter.text().strip().lower()
        ipa = self.input_ipa.text().strip()
        if not letter:
            return

        try:
            self.backend.alphabet.add_letter(letter, ipa)
        except ValueError as e:
            QMessageBox.warning(self, "Error", str(e))
            return

        self._rebuild_blocks_from_backend()
        self._notify_dictionary_sort_changed()

        self.input_letter.clear()
        self.input_ipa.clear()
        self.input_letter.setFocus()

    def load_default_latin(self):
        added = self.backend.alphabet.load_default_latin(replace=False)
        self._rebuild_blocks_from_backend()
        self._notify_dictionary_sort_changed()
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Added {added} Latin alphabet letter(s).")

    def move_block_left(self, block):
        idx = self.blocks.index(block)
        self.backend.alphabet.move_letter(idx, -1)
        self._rebuild_blocks_from_backend()
        self._notify_dictionary_sort_changed()

    def move_block_right(self, block):
        idx = self.blocks.index(block)
        self.backend.alphabet.move_letter(idx, 1)
        self._rebuild_blocks_from_backend()
        self._notify_dictionary_sort_changed()

    def edit_block(self, block):
        idx = self.blocks.index(block)
        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Letter / Digraph Block")
        layout = QVBoxLayout(dialog)

        layout_letter = QHBoxLayout()
        layout_letter.addWidget(QLabel("Letter / Digraph:"))
        input_letter = QLineEdit()
        input_letter.setText(block.letter)
        layout_letter.addWidget(input_letter)
        layout.addLayout(layout_letter)

        layout_ipa = QHBoxLayout()
        layout_ipa.addWidget(QLabel("IPA:"))
        input_ipa = IPALineEdit()
        input_ipa.setText(block.ipa)
        layout_ipa.addWidget(input_ipa)
        layout.addLayout(layout_ipa)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        if dialog.exec() == QDialog.Accepted:
            try:
                self.backend.alphabet.edit_letter(idx, input_letter.text(), input_ipa.text())
            except ValueError as e:
                QMessageBox.warning(self, "Error", str(e))
                return

            self._rebuild_blocks_from_backend()
            self._notify_dictionary_sort_changed()

    def delete_block(self, block):
        dialog = WarningDialog(f"Are you sure you wish to delete '{block.letter}'?", self)
        if dialog.exec():
            idx = self.blocks.index(block)
            self.backend.alphabet.remove_letter(idx)
            self._rebuild_blocks_from_backend()
            self._notify_dictionary_sort_changed()

    def toggle_font(self, no_recur=False):
        if not no_recur:
            self.backend.toggle_custom_font()
            self.main_app.toggle_font("alpha")

        use_custom = self.backend.custom_font_enabled and self.backend.has_custom_font
        for block in self.blocks:
            block.update_display(use_custom)

    def load_data(self):
        self._rebuild_blocks_from_backend()

    def populate_ipa(self, overwrite: bool = False):
        if overwrite:
            msg = (
                "This will OVERWRITE the IPA field of EVERY word in your dictionary using your "
                "alphabet rules below. Any manually edited IPA transcriptions will be replaced. Continue?"
            )
        else:
            msg = (
                "This will write the default IPA you have made below to all empty IPA fields. "
                "Any ones manually entered will remain the same. Do you wish to continue?"
            )
        dialog = WarningDialog(msg, self)
        if not dialog.exec():
            return

        total = len(self.backend.dictionary.entries)
        progress = QProgressDialog("Populating IPA Fields...", "Cancel", 0, total, self)
        progress.setWindowTitle("Please Wait")
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(0)

        def _on_progress(current, _total):
            progress.setValue(current)
            return not progress.wasCanceled()

        updated = self.backend.populate_empty_ipa(progress_callback=_on_progress, overwrite=overwrite)
        progress.setValue(total)
        self._notify_dictionary_sort_changed()
        if hasattr(self.main_app, "tab_stats"):
            self.main_app.tab_stats.refresh_stats_page()
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Updated IPA for {updated} word(s).")

    def word_to_ipa(self, word: str) -> str:
        return self.backend.word_to_ipa(word)

    def update_font(self):
        custom_qfont = self.main_app.custom_qfont if self.backend.has_custom_font else None
        use_custom = self.backend.custom_font_enabled and self.backend.has_custom_font
        for block in self.blocks:
            block.change_font(custom_qfont)
            block.update_display(use_custom)


class FlowLayout(QLayout):
    def __init__(self, parent=None, margin=-1, h_spacing=-1, v_spacing=-1):
        super().__init__(parent)
        self._item_list = []
        self.setContentsMargins(margin, margin, margin, margin)
        self.h_space = h_spacing
        self.v_space = v_spacing

    def addItem(self, item):
        self._item_list.append(item)

    def horizontalSpacing(self):
        if self.h_space >= 0:
            return self.h_space
        return self.smartSpacing(QStyle.PM_LayoutHorizontalSpacing) if self.parent() else 0

    def verticalSpacing(self):
        if self.v_space >= 0:
            return self.v_space
        return self.smartSpacing(QStyle.PM_LayoutVerticalSpacing) if self.parent() else 0

    def count(self):
        return len(self._item_list)

    def itemAt(self, index):
        if 0 <= index < len(self._item_list):
            return self._item_list[index]
        return None

    def takeAt(self, index):
        if 0 <= index < len(self._item_list):
            return self._item_list.pop(index)
        return None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self.doLayout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self.doLayout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._item_list:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        size += QSize(margins.left() + margins.right(), margins.top() + margins.bottom())
        return size

    def doLayout(self, rect, test_only):
        x = rect.x()
        y = rect.y()
        line_height = 0

        for item in self._item_list:
            space_x = self.horizontalSpacing()
            space_y = self.verticalSpacing()
            next_x = x + item.sizeHint().width() + space_x

            if next_x - space_x > rect.right() and line_height > 0:
                x = rect.x()
                y = y + line_height + space_y
                next_x = x + item.sizeHint().width() + space_x
                line_height = 0

            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), item.sizeHint()))

            x = next_x
            line_height = max(line_height, item.sizeHint().height())

        return y + line_height - rect.y()

    def smartSpacing(self, pm):
        parent = self.parent()
        if not parent:
            return -1
        if parent.isWidgetType():
            return parent.style().pixelMetric(pm, None, parent)
        return parent.spacing()
