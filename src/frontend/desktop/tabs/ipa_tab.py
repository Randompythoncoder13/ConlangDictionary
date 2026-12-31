from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QScrollArea,
    QLabel,
    QLineEdit,
    QPushButton,
    QCheckBox,
    QFrame,
    QApplication,
)

from src.backend.ipa_data import NPC_TABLE_DATA, OA_TABLE_DATA, PC_TABLE_DATA, V_TABLE_DATA
from src.frontend.desktop.custom_widgets import IPATable


class IPATab(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.backend = main_app.backend
        self._is_dark = self.backend.get_theme_mode() == "dark"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # --- Top IPA Scratchpad & Phoneme Inventory Controls ---
        top_frame = QFrame()
        top_frame.setStyleSheet(
            "QFrame { border: 1px solid palette(mid); border-radius: 6px; padding: 4px; }"
        )
        top_layout = QHBoxLayout(top_frame)
        top_layout.setContentsMargins(8, 6, 8, 6)

        top_layout.addWidget(QLabel("IPA Scratchpad:"))
        self.scratchpad_input = QLineEdit()
        self.scratchpad_input.setPlaceholderText("Click IPA symbols below to copy & assemble transcriptions...")
        top_layout.addWidget(self.scratchpad_input, 1)

        self.append_chk = QCheckBox("Append clicks")
        self.append_chk.setChecked(True)
        top_layout.addWidget(self.append_chk)

        copy_btn = QPushButton("Copy All")
        copy_btn.clicked.connect(self._copy_scratchpad)
        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(self.scratchpad_input.clear)
        top_layout.addWidget(copy_btn)
        top_layout.addWidget(clear_btn)

        self.highlight_inventory_chk = QCheckBox("Highlight Project Phonemes")
        self.highlight_inventory_chk.setToolTip(
            "Highlights IPA symbols used in your Custom Alphabet and Dictionary entries"
        )
        self.highlight_inventory_chk.toggled.connect(self.refresh_inventory_highlight)
        top_layout.addWidget(self.highlight_inventory_chk)

        self.feedback_label = QLabel("")
        self.feedback_label.setStyleSheet("color: gray; font-size: 11px;")
        top_layout.addWidget(self.feedback_label)
        layout.addWidget(top_frame)

        # --- Charts ---
        self.pc_table = IPATable(PC_TABLE_DATA, 9, 12, self)
        self.npc_table = IPATable(NPC_TABLE_DATA, 6, 3, self, 1)
        self.v_table = IPATable(V_TABLE_DATA, 8, 6, self)
        self.oa_table = IPATable(OA_TABLE_DATA, 11, 2, self, 1)

        self.tables = [self.pc_table, self.npc_table, self.v_table, self.oa_table]
        for tbl in self.tables:
            tbl.symbol_copied.connect(self._on_symbol_copied)

        self.pc_table.setFixedHeight(350)
        self.npc_table.setFixedHeight(230)
        self.v_table.setFixedHeight(310)
        self.oa_table.setFixedHeight(430)

        container_widget = QWidget()
        container_layout = QVBoxLayout(container_widget)
        container_layout.setSpacing(10)

        sections = [
            ("Pulmonic Consonants (left = voiceless, right = voiced)", self.pc_table),
            ("Non-Pulmonic Consonants", self.npc_table),
            ("Vowels (left = unrounded, right = rounded)", self.v_table),
            ("Other Symbols & Affricates", self.oa_table),
        ]
        for heading, table_widget in sections:
            lbl = QLabel(heading)
            lbl.setStyleSheet("font-size: 13px; font-weight: 700; margin-top: 6px;")
            container_layout.addWidget(lbl)
            container_layout.addWidget(table_widget)

        container_layout.addStretch()

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(container_widget)
        layout.addWidget(scroll_area, 1)

    def _on_symbol_copied(self, symbol: str):
        if self.append_chk.isChecked():
            self.scratchpad_input.insert(symbol)
        self.feedback_label.setText(f"Copied '{symbol}'")
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Copied IPA symbol '{symbol}' to clipboard.")

    def _copy_scratchpad(self):
        text = self.scratchpad_input.text().strip()
        if not text:
            return
        QApplication.clipboard().setText(text)
        self.feedback_label.setText("Scratchpad copied!")
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status(f"Copied IPA scratchpad: {text}")

    def update_theme(self, is_dark: bool):
        self._is_dark = is_dark
        self.refresh_inventory_highlight()

    def refresh_inventory_highlight(self):
        if not self.highlight_inventory_chk.isChecked():
            for tbl in self.tables:
                tbl.apply_inventory_highlight(None, is_dark=self._is_dark)
            return

        active_symbols = self.backend.get_active_ipa_inventory()
        for tbl in self.tables:
            tbl.apply_inventory_highlight(active_symbols, is_dark=self._is_dark)
