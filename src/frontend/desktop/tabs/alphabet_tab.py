import json

from PySide6.QtCore import Qt, QRect, QSize, QPoint
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QToolButton, QLineEdit, QScrollArea, QLayout, QStyle, QMessageBox,
    QProgressDialog, QDialog, QDialogButtonBox, QLabel, QGroupBox, QMenu, QApplication
)
from PySide6.QtGui import QAction

from src.frontend.desktop.custom_widgets import LETTER_DRAG_MIME, IPALineEdit, LetterBlock, LetterStackWidget
from src.frontend.desktop.dialogs import WarningDialog


class _AlphabetDropCanvas(QWidget):
    def __init__(self, tab, parent=None):
        super().__init__(parent)
        self.tab = tab
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(LETTER_DRAG_MIME):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat(LETTER_DRAG_MIME):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        if not event.mimeData().hasFormat(LETTER_DRAG_MIME):
            event.ignore()
            return

        payload = json.loads(bytes(event.mimeData().data(LETTER_DRAG_MIME)).decode("utf-8"))
        event.acceptProposedAction()
        self.tab.handle_canvas_drop(payload)


class AlphabetTab(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.backend = main_app.backend
        self.blocks: list[LetterBlock] = []
        self.stack_widgets: list[LetterStackWidget] = []

        self.init_ui()
        self.load_data()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        control_layout = QHBoxLayout()

        self.input_letter = QLineEdit()
        self.input_letter.setPlaceholderText("Letter / Digraph (e.g., A, sh, ö)")
        self.input_letter.returnPressed.connect(self.add_block)

        self.input_ipa = IPALineEdit()
        self.input_ipa.setPlaceholderText("IPA (e.g., æ, ʃ, ø)")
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

        hint_lbl = QLabel(
            "Drag & drop cards onto left/right edges to reorder, or onto the center of another card to stack "
            "(stacked letters sort equally; bottom sorts first and top sorts last on ties, e.g. o bottom + ö top → block, blöck, blot)."
        )
        hint_lbl.setWordWrap(True)
        hint_lbl.setStyleSheet("color: gray; font-size: 11px; padding: 0 4px;")
        main_layout.addWidget(hint_lbl)

        # --- Letter Blocks Area ---
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)

        self.flow_widget = _AlphabetDropCanvas(self)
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

    def _make_block_widget(
            self, letter: str, ipa: str, stack_idx: int, pos_in_stack: int, stack_size: int
    ) -> LetterBlock:
        custom_qfont = self.main_app.custom_qfont if self.backend.has_custom_font else None
        sound_path = self.backend.projects.get_ipa_sound_path(ipa) if ipa else None
        block = LetterBlock(
            letter, ipa, custom_qfont, sound_path=sound_path, stack_idx=stack_idx, pos_in_stack=pos_in_stack,
            stack_size=stack_size
        )
        block.update_display(self.backend.custom_font_enabled and self.backend.has_custom_font)

        block.move_left_sig.connect(self.move_block_left)
        block.move_right_sig.connect(self.move_block_right)
        block.move_up_sig.connect(self.move_block_up_in_stack)
        block.move_down_sig.connect(self.move_block_down_in_stack)
        block.unstack_sig.connect(self.unstack_block)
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
        self.stack_widgets = []

        for s_idx, stack in enumerate(self.backend.alphabet.get_stacks()):
            stack_blocks: list[LetterBlock] = []
            for p_idx, entry in enumerate(stack):
                block = self._make_block_widget(
                    entry["letter"], entry["ipa"], stack_idx=s_idx, pos_in_stack=p_idx, stack_size=len(stack)
                )
                self.blocks.append(block)
                stack_blocks.append(block)

            stack_widget = LetterStackWidget(s_idx, stack_blocks)
            stack_widget.drop_requested.connect(self.handle_stack_drop)
            stack_widget.move_stack_left_sig.connect(lambda idx: self._move_stack(idx, -1))
            stack_widget.move_stack_right_sig.connect(lambda idx: self._move_stack(idx, 1))
            self.stack_widgets.append(stack_widget)
            self.flow_layout.addWidget(stack_widget)

        self._update_tester_output()

    def _notify_dictionary_sort_changed(self):
        if hasattr(self.main_app, "tab_dictionary"):
            self.main_app.tab_dictionary.update_word_display()
        if hasattr(self.main_app, "tab_ipa"):
            self.main_app.tab_ipa.refresh_inventory_highlight()
        if hasattr(self.main_app, "update_undo_redo_actions"):
            self.main_app.update_undo_redo_actions()

    def handle_stack_drop(self, payload: dict, target_stack_idx: int, zone: str, insert_pos: int):
        src_stack = payload.get("stack_idx")
        src_pos = payload.get("pos")
        mode = payload.get("mode", "letter")
        if src_stack is None:
            return

        stacks = self.backend.alphabet.get_stacks()
        if not (0 <= src_stack < len(stacks)) or not (0 <= target_stack_idx < len(stacks)):
            return

        if zone == "reorder_in_stack" and mode == "letter" and src_pos is not None:
            if src_pos == insert_pos:
                return

            self.backend.record_undo("Reorder letters in stack", domains=("alphabet",))
            self.backend.alphabet.reorder_within_stack(src_stack, src_pos, insert_pos)
            self._rebuild_blocks_from_backend()
            self._notify_dictionary_sort_changed()
            return

        if zone == "stack":
            if src_stack == target_stack_idx:
                return

            self.backend.record_undo("Stack alphabet letters", domains=("alphabet",))
            pos_arg = src_pos if mode == "letter" else None
            self.backend.alphabet.stack_letter_onto(src_stack, pos_arg, target_stack_idx, insert_pos=insert_pos)
            self._rebuild_blocks_from_backend()
            self._notify_dictionary_sort_changed()
            return

        if mode == "letter" and src_pos is not None and len(stacks[src_stack]) > 1:
            dest_idx = target_stack_idx if zone == "before" else target_stack_idx + 1
            self.backend.record_undo("Unstack letter card", domains=("alphabet",))
            self.backend.alphabet.unstack_letter(src_stack, src_pos, target_stack_idx=dest_idx)
        else:
            if src_stack == target_stack_idx:
                return

            dest_idx = target_stack_idx if zone == "before" else target_stack_idx + 1
            if src_stack < dest_idx:
                dest_idx -= 1

            if src_stack == dest_idx:
                return

            self.backend.record_undo("Reorder alphabet", domains=("alphabet",))
            self.backend.alphabet.reorder_stack(src_stack, dest_idx)

        self._rebuild_blocks_from_backend()
        self._notify_dictionary_sort_changed()

    def handle_canvas_drop(self, payload: dict):
        src_stack = payload.get("stack_idx")
        src_pos = payload.get("pos")
        mode = payload.get("mode", "letter")
        stacks = self.backend.alphabet.get_stacks()
        if src_stack is None or not (0 <= src_stack < len(stacks)):
            return

        if mode == "letter" and src_pos is not None and len(stacks[src_stack]) > 1:
            self.backend.record_undo("Unstack letter card", domains=("alphabet",))
            self.backend.alphabet.unstack_letter(src_stack, src_pos, target_stack_idx=len(stacks))
        else:
            if src_stack == len(stacks) - 1:
                return

            self.backend.record_undo("Reorder alphabet", domains=("alphabet",))
            self.backend.alphabet.reorder_stack(src_stack, len(stacks) - 1)

        self._rebuild_blocks_from_backend()
        self._notify_dictionary_sort_changed()

    def add_block(self):
        letter = self.input_letter.text().strip().lower()
        ipa = self.input_ipa.text().strip()
        if not letter:
            return

        self.backend.record_undo(f"Add letter '{letter}'", domains=("alphabet",))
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
        self.backend.record_undo("Add default Latin alphabet", domains=("alphabet",))
        added = self.backend.alphabet.load_default_latin(replace=False)
        self._rebuild_blocks_from_backend()
        self._notify_dictionary_sort_changed()
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Added {added} Latin alphabet letter(s).")

    def _move_stack(self, stack_idx: int, direction: int):
        self.backend.record_undo("Move alphabet card", domains=("alphabet",))
        self.backend.alphabet.move_stack(stack_idx, direction)
        self._rebuild_blocks_from_backend()
        self._notify_dictionary_sort_changed()

    def move_block_left(self, block: LetterBlock):
        self._move_stack(block.stack_idx, -1)

    def move_block_right(self, block: LetterBlock):
        self._move_stack(block.stack_idx, 1)

    def move_block_up_in_stack(self, block: LetterBlock):
        self.backend.record_undo(f"Move '{block.letter}' up in stack", domains=("alphabet",))
        self.backend.alphabet.reorder_within_stack(block.stack_idx, block.pos_in_stack, block.pos_in_stack + 1)
        self._rebuild_blocks_from_backend()
        self._notify_dictionary_sort_changed()

    def move_block_down_in_stack(self, block: LetterBlock):
        self.backend.record_undo(f"Move '{block.letter}' down in stack", domains=("alphabet",))
        self.backend.alphabet.reorder_within_stack(block.stack_idx, block.pos_in_stack, block.pos_in_stack - 1)
        self._rebuild_blocks_from_backend()
        self._notify_dictionary_sort_changed()

    def unstack_block(self, block: LetterBlock):
        self.backend.record_undo(f"Unstack '{block.letter}'", domains=("alphabet",))
        self.backend.alphabet.unstack_letter(block.stack_idx, block.pos_in_stack)
        self._rebuild_blocks_from_backend()
        self._notify_dictionary_sort_changed()

    def edit_block(self, block: LetterBlock):
        dialog = QDialog(self)
        try:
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

            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)

            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.backend.record_undo(f"Edit letter '{block.letter}'", domains=("alphabet",))
                try:
                    self.backend.alphabet.edit_letter_in_stack(
                        block.stack_idx, block.pos_in_stack, input_letter.text(), input_ipa.text()
                    )
                except ValueError as e:
                    QMessageBox.warning(self, "Error", str(e))
                    return

                self._rebuild_blocks_from_backend()
                self._notify_dictionary_sort_changed()
        finally:
            dialog.deleteLater()

    def delete_block(self, block: LetterBlock):
        dialog = WarningDialog(f"Are you sure you wish to delete '{block.letter}'?", self)
        try:
            if dialog.exec():
                self.backend.record_undo(f"Delete letter '{block.letter}'", domains=("alphabet",))
                self.backend.alphabet.remove_letter_in_stack(block.stack_idx, block.pos_in_stack)
                self._rebuild_blocks_from_backend()
                self._notify_dictionary_sort_changed()
        finally:
            dialog.deleteLater()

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
        try:
            if not dialog.exec():
                return
        finally:
            dialog.deleteLater()

        self.backend.record_undo("Populate IPA fields", domains=("dictionary",))
        total = len(self.backend.dictionary.entries)
        progress = QProgressDialog("Populating IPA Fields...", "Cancel", 0, total, self)
        try:
            progress.setWindowTitle("Please Wait")
            progress.setWindowModality(Qt.WindowModality.WindowModal)
            progress.setMinimumDuration(0)

            def _on_progress(current, _total):
                progress.setValue(current)
                return not progress.wasCanceled()

            updated = self.backend.populate_empty_ipa(progress_callback=_on_progress, overwrite=overwrite)
            progress.setValue(total)
        finally:
            progress.deleteLater()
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
        return self.smartSpacing(QStyle.PixelMetric.PM_LayoutHorizontalSpacing) if self.parent() else 0

    def verticalSpacing(self):
        if self.v_space >= 0:
            return self.v_space
        return self.smartSpacing(QStyle.PixelMetric.PM_LayoutVerticalSpacing) if self.parent() else 0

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
