from PySide6.QtWidgets import (
    QTableWidget,
    QTableWidgetItem,
    QWidget,
    QLabel,
    QHBoxLayout,
    QStyle,
    QToolButton,
    QListWidget,
    QSizePolicy,
    QApplication,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QGridLayout,
    QScrollArea,
    QComboBox,
    QTextEdit,
)
from PySide6.QtGui import (
    QFont,
    QColor,
    QPalette,
    QMouseEvent,
    QFontMetrics,
    QStandardItemModel,
    QStandardItem,
)
from PySide6.QtCore import Qt, QSize, Signal, QPoint, QEvent, QRect

import pyperclip
from playsound3 import playsound

from src.backend.dictionary_service import get_conlang_sort_key
from src.backend.ipa_data import IPA_PICKER_CATEGORIES, strip_ipa_placeholder


class DeselectableListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

    def mousePressEvent(self, event: QMouseEvent):
        item = self.itemAt(event.pos())
        if item is not None and item.isSelected():
            item.setSelected(False)
        else:
            super().mousePressEvent(event)


class IPACellWidget(QWidget):
    symbol_copied = Signal(str)

    def __init__(self, ipa_text, parent=None):
        super().__init__(None)
        self.ipa_text = ipa_text
        self.is_active = True
        self._highlighted = False
        self._dimmed = False
        self._is_dark = False
        self.parent = parent

        self.setAutoFillBackground(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.label = QLabel(self.ipa_text)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setFixedHeight(24)

        font = QFont("Arial", 10)
        self.label.setFont(font)
        font_metrics = QFontMetrics(font)

        tallest_possible_string = "t͡s"
        text_height = font_metrics.boundingRect(tallest_possible_string).height() + 4

        if ipa_text and ipa_text != "etc":
            self.speaker_button = QToolButton()
            self.speaker_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))
            self.speaker_button.setFixedSize(QSize(text_height, text_height))
            self.speaker_button.setIconSize(QSize(text_height - 4, text_height - 4))
            self.speaker_button.setToolTip(f"Play sound for {self.ipa_text}")
            self.setToolTip(f"Click to copy '{self.ipa_text}'")
        else:
            self.speaker_button = None

        layout = QHBoxLayout(self)
        layout.addWidget(self.label, 1, Qt.AlignmentFlag.AlignCenter)
        if self.speaker_button:
            layout.addWidget(self.speaker_button, 0)

        layout.setContentsMargins(4, 1, 4, 1)
        layout.setSpacing(1)
        self.setLayout(layout)

        self.setFixedHeight(text_height + 2)
        self.setSizePolicy(QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Fixed)

        if self.speaker_button:
            self.speaker_button.clicked.connect(self.play_sound)

        self.update_background()

    def set_inventory_state(self, highlighted: bool, dimmed: bool, is_dark: bool = False):
        self._highlighted = highlighted
        self._dimmed = dimmed
        self._is_dark = is_dark
        self.is_active = not dimmed
        self.update_background()

    def update_background(self):
        if self._highlighted:
            bg = "rgba(42, 130, 218, 0.30)" if self._is_dark else "rgba(9, 105, 218, 0.16)"
            fg = "#79c0ff" if self._is_dark else "#0550ae"
            self.setStyleSheet(f"IPACellWidget {{ background-color: {bg}; border-radius: 4px; }}")
            self.label.setStyleSheet(f"color: {fg}; font-weight: bold;")
        elif self._dimmed or not self.is_active:
            fg = "#555c66" if self._is_dark else "#b0b8c1"
            self.setStyleSheet("IPACellWidget { background-color: transparent; }")
            self.label.setStyleSheet(f"color: {fg};")
        else:
            self.setStyleSheet("")
            self.label.setStyleSheet("")

    def mousePressEvent(self, event):
        if not self.speaker_button:
            return

        child = self.childAt(event.position().toPoint())
        if child == self.speaker_button:
            super().mousePressEvent(event)
            return

        if event.button() == Qt.MouseButton.LeftButton:
            self.copy_to_clipboard()

        super().mousePressEvent(event)

    def copy_to_clipboard(self):
        try:
            pyperclip.copy(self.ipa_text)
        except Exception:
            QApplication.clipboard().setText(self.ipa_text)
        self.symbol_copied.emit(self.ipa_text)

    def play_sound(self):
        backend = self.parent.main_app.backend
        sound_path = backend.projects.get_ipa_sound_path(self.label.text())
        if sound_path:
            playsound(str(sound_path), block=False)


class IPATable(QTableWidget):
    symbol_copied = Signal(str)

    def __init__(self, table, rows, cols, parent, variant=0):
        super().__init__()

        self.table = table
        self.parent = parent
        self.variant = variant
        self.cell_widgets: list[IPACellWidget] = []

        self.setStyleSheet("QTableWidget { background-color: palette(base); }")

        self.setRowCount(rows)
        self.setColumnCount(cols)

        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setVisible(False)

        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.header_font = QFont("Arial", 10)
        self.header_font.setBold(True)

        self.populate_table()
        self.resize_table()

    def _register_cell_widget(self, widget: IPACellWidget) -> IPACellWidget:
        widget.symbol_copied.connect(self.symbol_copied.emit)
        self.cell_widgets.append(widget)
        return widget

    def apply_inventory_highlight(self, active_symbols: set[str] | None, is_dark: bool = False):
        if active_symbols is None:
            for cell in self.cell_widgets:
                cell.set_inventory_state(False, False, is_dark=is_dark)
            return
        for cell in self.cell_widgets:
            sym = cell.ipa_text.strip()
            is_used = bool(sym) and sym in active_symbols
            cell.set_inventory_state(highlighted=is_used, dimmed=not is_used, is_dark=is_dark)

    def create_item(self, text, is_header=False):
        item = QTableWidgetItem(text)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        if is_header:
            item.setFont(self.header_font)
        return item

    def populate_table(self):
        self.cell_widgets = []
        for r_idx, row_data in enumerate(self.table):
            for c_idx, cell_text in enumerate(row_data):
                if cell_text is None:
                    continue

                if self.variant == 0:
                    is_header = (r_idx < 1) or (c_idx == 0)
                elif self.variant == 1:
                    is_header = r_idx < 1
                else:
                    is_header = False

                is_special_cell = cell_text == "/"
                cell_text = "" if cell_text == "/" else cell_text

                if is_header or is_special_cell:
                    item = self.create_item(cell_text, is_header)
                    self.setItem(r_idx, c_idx, item)
                else:
                    cell = QWidget()
                    container = QHBoxLayout(cell)

                    if self.variant == 0:
                        left_sym, right_sym = cell_text.split("/")
                        cell_widget_l = (
                            self._register_cell_widget(IPACellWidget(left_sym, self.parent))
                            if left_sym != " "
                            else QLabel("           ")
                        )
                        cell_widget_r = (
                            self._register_cell_widget(IPACellWidget(right_sym, self.parent))
                            if right_sym != " "
                            else QLabel("           ")
                        )
                        container.addWidget(cell_widget_l)
                        container.addWidget(cell_widget_r)
                    elif self.variant == 1:
                        container.addWidget(self._register_cell_widget(IPACellWidget(cell_text, self.parent)))

                    self.setCellWidget(r_idx, c_idx, cell)

    def resize_table(self):
        self.resizeColumnsToContents()
        self.resizeRowsToContents()
        self.setColumnWidth(0, self.columnWidth(0) + 15)

        total_width = sum(self.columnWidth(c) for c in range(self.columnCount()))
        total_height = sum(self.rowHeight(r) for r in range(self.rowCount()))

        self.setMinimumSize(total_width + 2, total_height + 2)


class IPAPickerPopup(QWidget):
    character_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        self.ipa_categories = IPA_PICKER_CATEGORIES
        self.init_ui()

    def init_ui(self):
        scroll_area = QScrollArea(self)
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll_area)

        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setSpacing(15)

        for category_name, symbols_grid in self.ipa_categories.items():
            header = QLabel(category_name)
            header.setStyleSheet("font-weight: bold; text-decoration: underline;")
            content_layout.addWidget(header)

            grid_widget = QWidget()
            grid_layout = QGridLayout(grid_widget)
            grid_layout.setSpacing(4)
            grid_layout.setContentsMargins(0, 0, 0, 0)

            for row_idx, row_data in enumerate(symbols_grid):
                for col_idx, symbol in enumerate(row_data):
                    btn = QPushButton(symbol)
                    btn.setFixedSize(36, 36)
                    btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)

                    clean_symbol = strip_ipa_placeholder(symbol)
                    btn.clicked.connect(lambda checked=False, s=clean_symbol: self.on_button_clicked(s))

                    grid_layout.addWidget(btn, row_idx, col_idx)

            content_layout.addWidget(grid_widget)

        content_layout.addStretch()
        scroll_area.setWidget(content_widget)
        self.setFixedSize(340, 320)

    def on_button_clicked(self, symbol):
        self.character_selected.emit(symbol)


class IPALineEdit(QWidget):
    returnPressed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.text_input = QLineEdit()
        self.text_input.setPlaceholderText("Enter IPA Sounds")
        self.text_input.returnPressed.connect(self.returnPressed.emit)

        self.ipa_btn = QPushButton("IPA")
        self.ipa_btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.ipa_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        layout.addWidget(self.text_input)
        layout.addWidget(self.ipa_btn)

        self.ipa_picker = IPAPickerPopup(self)

        self.ipa_btn.clicked.connect(self.show_ipa_picker)
        self.ipa_picker.character_selected.connect(self.insert_ipa_character)

        QApplication.instance().installEventFilter(self)

    def text(self):
        return self.text_input.text()

    def setText(self, text):
        self.text_input.setText(text)

    def show_ipa_picker(self):
        if self.ipa_picker.isVisible():
            self.ipa_picker.hide()
            return

        button_pos = self.ipa_btn.mapToGlobal(QPoint(0, 0))
        popup_x = button_pos.x()
        popup_y = button_pos.y() + self.ipa_btn.height()

        self.ipa_picker.move(popup_x, popup_y)
        self.ipa_picker.show()

    def insert_ipa_character(self, character):
        self.text_input.insert(character)
        self.text_input.setFocus()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.MouseButtonPress and self.ipa_picker.isVisible():
            click_pos = event.globalPosition().toPoint()
            if not self.ipa_picker.geometry().contains(click_pos):
                btn_pos = self.ipa_btn.mapToGlobal(QPoint(0, 0))
                btn_rect = QRect(btn_pos, self.ipa_btn.size())
                if not btn_rect.contains(click_pos):
                    self.ipa_picker.hide()
        return super().eventFilter(obj, event)

    def setPlaceholderText(self, text):
        self.text_input.setPlaceholderText(text)

    def clear(self):
        self.text_input.clear()


class LetterBlock(QWidget):
    move_left_sig = Signal(QWidget)
    move_right_sig = Signal(QWidget)
    delete_sig = Signal(QWidget)
    edit_sig = Signal(QWidget)

    def __init__(self, letter, ipa, custom_font=None, sound_path=None):
        super().__init__()
        self.letter = letter.lower()
        self.ipa = ipa
        self.custom_font = custom_font
        self.sound_path = sound_path
        self.init_ui()

    def init_ui(self):
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(
            """
            LetterBlock {
                border: 1px solid #777777;
                border-radius: 8px;
                background-color: rgba(128, 128, 128, 0.1);
            }
            """
        )
        self.setFixedSize(150, 168)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)

        top_layout = QHBoxLayout()

        self.btn_edit = QPushButton("Edit")
        self.btn_edit.setFixedSize(50, 28)
        self.btn_edit.clicked.connect(lambda: self.edit_sig.emit(self))

        self.btn_play = QToolButton()
        self.btn_play.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))
        self.btn_play.setFixedSize(28, 28)
        self.btn_play.setToolTip(f"Play IPA sound /{self.ipa}/")
        self.btn_play.clicked.connect(self.play_sound)
        self.btn_play.setVisible(bool(self.sound_path))

        self.btn_delete = QPushButton("✕")
        self.btn_delete.setFixedSize(28, 28)
        self.btn_delete.setStyleSheet("border: none; color: #ff4444; font-weight: bold;")
        self.btn_delete.clicked.connect(lambda: self.delete_sig.emit(self))

        top_layout.addWidget(self.btn_edit)
        top_layout.addStretch()
        top_layout.addWidget(self.btn_play)
        top_layout.addWidget(self.btn_delete)
        main_layout.addLayout(top_layout)

        letters_layout = QHBoxLayout()

        self.lbl_big_upper = QLabel()
        self.lbl_big_upper.setAlignment(Qt.AlignCenter | Qt.AlignRight)

        self.lbl_big_lower = QLabel()
        self.lbl_big_lower.setAlignment(Qt.AlignCenter | Qt.AlignLeft)

        letters_layout.addWidget(self.lbl_big_upper)
        letters_layout.addWidget(self.lbl_big_lower)
        main_layout.addLayout(letters_layout)

        self.lbl_small = QLabel()
        self.lbl_small.setAlignment(Qt.AlignCenter)
        self.lbl_small.setStyleSheet("color: gray;")
        main_layout.addWidget(self.lbl_small)

        main_layout.addStretch()

        bottom_layout = QHBoxLayout()
        self.btn_left = QPushButton("◀")
        self.btn_right = QPushButton("▶")
        self.btn_left.setFixedSize(30, 28)
        self.btn_right.setFixedSize(30, 28)

        self.btn_left.clicked.connect(lambda: self.move_left_sig.emit(self))
        self.btn_right.clicked.connect(lambda: self.move_right_sig.emit(self))

        bottom_layout.addWidget(self.btn_left)
        bottom_layout.addStretch()
        bottom_layout.addWidget(self.btn_right)
        main_layout.addLayout(bottom_layout)

        self.update_display(False)

    def play_sound(self):
        if self.sound_path:
            playsound(str(self.sound_path), block=False)

    def update_display(self, use_custom_font):
        font = QFont(self.custom_font) if (use_custom_font and self.custom_font) else QFont(QApplication.font())
        grapheme_len = len(self.letter)
        if grapheme_len <= 1:
            font.setPointSize(24)
        elif grapheme_len == 2:
            font.setPointSize(17)
        else:
            font.setPointSize(13)

        self.lbl_big_upper.setFont(font)
        self.lbl_big_lower.setFont(font)

        if grapheme_len == 1:
            self.lbl_big_upper.setText(self.letter.upper())
            self.lbl_big_lower.setText(self.letter.lower())
            self.lbl_big_lower.setVisible(True)
            self.lbl_big_upper.setAlignment(Qt.AlignCenter | Qt.AlignRight)
        else:
            # Show title-case + lowercase or digraph cleanly centered
            self.lbl_big_upper.setText(self.letter)
            self.lbl_big_upper.setAlignment(Qt.AlignCenter)
            self.lbl_big_lower.setVisible(False)

        if use_custom_font and self.custom_font:
            self.lbl_small.setText(f"{self.letter} /{self.ipa}/")
        else:
            self.lbl_small.setText(f"/{self.ipa}/" if self.ipa else "(no IPA)")

    def change_font(self, font):
        self.custom_font = font


class ConlangTableWidgetItem(QTableWidgetItem):
    def __init__(self, text, backend):
        super().__init__(text)
        self.backend = backend

    def __lt__(self, other):
        alphabet = self.backend.alphabet.get_sort_alphabet() if self.backend else None
        if not alphabet:
            return super().__lt__(other)
        return get_conlang_sort_key(self.text(), alphabet) < get_conlang_sort_key(other.text(), alphabet)


class MultiSelectComboBox(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEditable(True)
        self.lineEdit().setReadOnly(True)
        self.lineEdit().setPlaceholderText("Select POS...")

        self.custom_model = QStandardItemModel()
        self.setModel(self.custom_model)

        self.view().viewport().installEventFilter(self)
        self.lineEdit().installEventFilter(self)

    def eventFilter(self, obj, event):
        if obj == self.lineEdit() and event.type() == QEvent.Type.MouseButtonRelease:
            self.showPopup()
            return True

        if obj == self.view().viewport() and event.type() == QEvent.Type.MouseButtonRelease:
            index = self.view().indexAt(event.pos())
            item = self.custom_model.itemFromIndex(index)
            if item:
                if item.checkState() == Qt.CheckState.Checked:
                    item.setCheckState(Qt.CheckState.Unchecked)
                else:
                    item.setCheckState(Qt.CheckState.Checked)
                self._update_display_text()
            return True

        return super().eventFilter(obj, event)

    def addItems(self, texts):
        for text in texts:
            item = QStandardItem(text)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.custom_model.appendRow(item)

        self.setCurrentIndex(-1)
        self._update_display_text()

    def _update_display_text(self):
        selected = self.get_selected()
        self.lineEdit().setText(", ".join(selected) if selected else "")

    def get_selected(self):
        selected = []
        for i in range(self.custom_model.rowCount()):
            item = self.custom_model.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                selected.append(item.text())
        return selected

    def set_selected(self, selected_items):
        if isinstance(selected_items, str):
            selected_items = [selected_items]

        for i in range(self.custom_model.rowCount()):
            item = self.custom_model.item(i)
            if item.text() in selected_items:
                item.setCheckState(Qt.CheckState.Checked)
            else:
                item.setCheckState(Qt.CheckState.Unchecked)

        self._update_display_text()


class GrammarEditor(QTextEdit):
    """Plain-text Markdown editor that intercepts image pastes and forces plain-text paste."""

    def __init__(self, tab, parent=None):
        super().__init__(parent)
        self.tab = tab
        self.setAcceptRichText(False)

    def insertFromMimeData(self, source):
        if source.hasImage():
            self.tab.handle_clipboard_image(source)
            return

        if source.hasText():
            self.insertPlainText(source.text())
            return

        super().insertFromMimeData(source)
