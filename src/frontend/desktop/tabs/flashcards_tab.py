from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QProgressBar,
    QPushButton, QVBoxLayout, QWidget
)


class FlashcardsTab(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.backend = main_app.backend

        self.deck: list[dict] = []
        self.current_index: int = 0
        self.is_flipped: bool = False
        self.known_ids: set[str] = set()
        self.review_ids: set[str] = set()

        self._build_ui()
        self._setup_shortcuts()
        self.refresh_filters()
        self.rebuild_deck(shuffle=False)

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        top_bar = QHBoxLayout()

        top_bar.addWidget(QLabel("POS:"))
        self.pos_combo = QComboBox()
        self.pos_combo.currentIndexChanged.connect(lambda: self.rebuild_deck(shuffle=False))
        top_bar.addWidget(self.pos_combo)

        top_bar.addWidget(QLabel("Tag:"))
        self.tag_combo = QComboBox()
        self.tag_combo.currentIndexChanged.connect(lambda: self.rebuild_deck(shuffle=False))
        top_bar.addWidget(self.tag_combo)

        top_bar.addWidget(QLabel("Mode:"))
        self.direction_combo = QComboBox()
        self.direction_combo.addItem("Conlang → English", "conlang_to_en")
        self.direction_combo.addItem("English → Conlang", "en_to_conlang")
        self.direction_combo.addItem("Mixed", "mixed")
        self.direction_combo.currentIndexChanged.connect(lambda: self.rebuild_deck(shuffle=False))
        top_bar.addWidget(self.direction_combo)

        self.show_ipa_chk = QCheckBox("Show IPA")
        self.show_ipa_chk.setChecked(True)
        self.show_ipa_chk.toggled.connect(self._render_current_card)
        top_bar.addWidget(self.show_ipa_chk)

        self.custom_font_chk = QCheckBox("Conlang Font")
        self.custom_font_chk.setChecked(self.backend.custom_font_enabled and self.backend.has_custom_font)
        self.custom_font_chk.toggled.connect(self._render_current_card)
        top_bar.addWidget(self.custom_font_chk)

        top_bar.addStretch()

        shuffle_btn = QPushButton("Shuffle & Restart")
        shuffle_btn.clicked.connect(lambda: self.rebuild_deck(shuffle=True))
        top_bar.addWidget(shuffle_btn)

        export_tsv_btn = QPushButton("Export .tsv...")
        export_tsv_btn.setToolTip("Export current flashcard deck to Anki-compatible .tsv file")
        export_tsv_btn.clicked.connect(self.export_tsv)
        top_bar.addWidget(export_tsv_btn)

        main_layout.addLayout(top_bar)

        prog_row = QHBoxLayout()
        self.progress_label = QLabel("0 / 0 cards")
        self.progress_label.setStyleSheet("font-weight: 600;")
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.stats_label = QLabel("Known: 0  •  Review Again: 0")
        self.stats_label.setStyleSheet("color: gray;")
        prog_row.addWidget(self.progress_label)
        prog_row.addWidget(self.progress_bar, 1)
        prog_row.addWidget(self.stats_label)
        main_layout.addLayout(prog_row)

        self.card_frame = QFrame()
        self.card_frame.setFrameShape(QFrame.Shape.StyledPanel)
        self.card_frame.setCursor(Qt.CursorShape.PointingHandCursor)
        self.card_frame.setStyleSheet(
            """
            QFrame {
                border: 2px solid palette(mid);
                border-radius: 14px;
                background-color: palette(base);
                padding: 24px;
            }
            """
        )
        self.card_frame.mousePressEvent = lambda _ev: self.flip_card()

        card_layout = QVBoxLayout(self.card_frame)
        card_layout.setSpacing(10)

        self.side_badge = QLabel("FRONT")
        self.side_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.side_badge.setStyleSheet("color: #2a82da; font-weight: bold; letter-spacing: 1px;")
        card_layout.addWidget(self.side_badge)

        card_layout.addStretch(1)

        self.card_main_label = QLabel("No words in deck yet.")
        self.card_main_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.card_main_label.setWordWrap(True)
        card_layout.addWidget(self.card_main_label)

        self.card_sub_label = QLabel("")
        self.card_sub_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.card_sub_label.setWordWrap(True)
        self.card_sub_label.setStyleSheet("color: gray; font-size: 13pt;")
        card_layout.addWidget(self.card_sub_label)

        self.card_details_label = QLabel("")
        self.card_details_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.card_details_label.setWordWrap(True)
        self.card_details_label.setStyleSheet("color: gray; font-size: 11pt;")
        card_layout.addWidget(self.card_details_label)

        card_layout.addStretch(1)

        self.flip_hint_label = QLabel("Click card or press Space to flip")
        self.flip_hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.flip_hint_label.setStyleSheet("color: gray; font-size: 10pt;")
        card_layout.addWidget(self.flip_hint_label)

        main_layout.addWidget(self.card_frame, 1)

        nav_row = QHBoxLayout()
        self.btn_prev = QPushButton("◀ Previous")
        self.btn_prev.clicked.connect(self.prev_card)

        self.btn_flip = QPushButton("Flip Card (Space)")
        self.btn_flip.clicked.connect(self.flip_card)

        self.btn_review = QPushButton("Still Learning ↻ (1)")
        self.btn_review.clicked.connect(self.mark_review_again)

        self.btn_known = QPushButton("Known ✓ (2)")
        self.btn_known.clicked.connect(self.mark_known)

        self.btn_next = QPushButton("Next ▶")
        self.btn_next.clicked.connect(self.next_card)

        self.btn_practice_missed = QPushButton("Practice Missed Only")
        self.btn_practice_missed.clicked.connect(self.practice_missed_only)
        self.btn_practice_missed.setEnabled(False)

        nav_row.addWidget(self.btn_prev)
        nav_row.addWidget(self.btn_flip)
        nav_row.addStretch()
        nav_row.addWidget(self.btn_review)
        nav_row.addWidget(self.btn_known)
        nav_row.addStretch()
        nav_row.addWidget(self.btn_practice_missed)
        nav_row.addWidget(self.btn_next)
        main_layout.addLayout(nav_row)

    def _setup_shortcuts(self):
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, activated=self.flip_card)
        QShortcut(QKeySequence(Qt.Key.Key_Left), self, activated=self.prev_card)
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, activated=self.next_card)
        QShortcut(QKeySequence("1"), self, activated=self.mark_review_again)
        QShortcut(QKeySequence("2"), self, activated=self.mark_known)

    def refresh_filters(self):
        prev_pos = self.pos_combo.currentData()
        prev_tag = self.tag_combo.currentData()

        self.pos_combo.blockSignals(True)
        self.pos_combo.clear()
        self.pos_combo.addItem("All POS", "")

        for p in self.backend.dictionary.get_parts_of_speech():
            self.pos_combo.addItem(p, p)

        if prev_pos:
            idx = self.pos_combo.findData(prev_pos)
            if idx >= 0:
                self.pos_combo.setCurrentIndex(idx)

        self.pos_combo.blockSignals(False)

        self.tag_combo.blockSignals(True)
        self.tag_combo.clear()
        self.tag_combo.addItem("All Tags", "")

        for t in self.backend.dictionary.get_tags():
            self.tag_combo.addItem(t, t)

        if prev_tag:
            idx = self.tag_combo.findData(prev_tag)
            if idx >= 0:
                self.tag_combo.setCurrentIndex(idx)

        self.tag_combo.blockSignals(False)

    def _get_filtered_entries(self) -> list[dict]:
        pos_val = self.pos_combo.currentData() or ""
        tag_val = self.tag_combo.currentData() or ""

        return self.backend.filter_dictionary(
            pos_filter=[pos_val] if pos_val else None, tag_filters=[tag_val] if tag_val else None
        )

    def rebuild_deck(self, shuffle: bool = False):
        pos_val = self.pos_combo.currentData() or ""
        tag_val = self.tag_combo.currentData() or ""
        direction = self.direction_combo.currentData() or "conlang_to_en"

        self.deck = self.backend.build_flashcards(
            pos_filter=[pos_val] if pos_val else None, tag_filters=[tag_val] if tag_val else None, direction=direction,
            shuffle=shuffle
        )
        self.current_index = 0
        self.is_flipped = False
        self.known_ids.clear()
        self.review_ids.clear()
        self._render_current_card()

    def practice_missed_only(self):
        if not self.review_ids:
            return

        missed_entries = [e for e in self.backend.dictionary.entries if e.get("id") in self.review_ids]
        direction = self.direction_combo.currentData() or "conlang_to_en"

        from src.backend.flashcard_service import build_flashcard_deck

        self.deck = build_flashcard_deck(missed_entries, direction=direction, shuffle=True)
        self.current_index = 0
        self.is_flipped = False
        self.review_ids.clear()
        self._render_current_card()

    def _render_current_card(self):
        total = len(self.deck)
        self.btn_practice_missed.setEnabled(bool(self.review_ids))
        self.stats_label.setText(f"Known: {len(self.known_ids)}  •  Review Again: {len(self.review_ids)}")

        if total == 0:
            self.progress_label.setText("0 / 0 cards")
            self.progress_bar.setValue(0)
            self.side_badge.setText("EMPTY DECK")
            self.card_main_label.setFont(QFont(QApplication.font().family(), 20))
            self.card_main_label.setText("Add words to your dictionary (or widen filters) to practice!")
            self.card_sub_label.setText("")
            self.card_details_label.setText("")
            return

        self.current_index = max(0, min(self.current_index, total - 1))
        card = self.deck[self.current_index]
        self.progress_label.setText(f"Card {self.current_index + 1} / {total}")
        self.progress_bar.setValue(int(round(((self.current_index + 1) / total) * 100)))

        use_custom = self.custom_font_chk.isChecked() and self.main_app.custom_qfont is not None
        showing_conlang = card["front_is_conlang"] if not self.is_flipped else (not card["front_is_conlang"])

        main_font = QFont(self.main_app.custom_qfont) if (use_custom and showing_conlang) else QFont(QApplication.font())
        main_font.setPointSize(28)
        main_font.setBold(not use_custom or not showing_conlang)
        self.card_main_label.setFont(main_font)

        if not self.is_flipped:
            self.side_badge.setText("CONLANG" if card["front_is_conlang"] else "ENGLISH")
            self.card_main_label.setText(card["front"])
            sub_parts = []

            if card["front_is_conlang"] and self.show_ipa_chk.isChecked() and card["ipa"]:
                sub_parts.append(f"/{card['ipa']}/")

            if card["pos"]:
                sub_parts.append(f"({card['pos']})")

            self.card_sub_label.setText("   ".join(sub_parts))
            self.card_details_label.setText("")
            self.flip_hint_label.setText("Click card or press Space to reveal answer")
        else:
            self.side_badge.setText("ANSWER")
            self.card_main_label.setText(card["back"])
            sub_parts = []

            if self.show_ipa_chk.isChecked() and card["ipa"]:
                sub_parts.append(f"/{card['ipa']}/")

            if card["syllable"]:
                sub_parts.append(card["syllable"])

            if card["pos"]:
                sub_parts.append(f"({card['pos']})")

            self.card_sub_label.setText("   •   ".join(sub_parts))

            details_lines = []
            cf = card.get("custom_fields") or {}
            if cf:
                details_lines.append("  •  ".join(f"{k}: {v}" for k, v in cf.items()))

            if card.get("description"):
                details_lines.append(card["description"])

            self.card_details_label.setText("\n".join(details_lines))
            self.flip_hint_label.setText("Press 1 (Still Learning) or 2 (Known)")

    def flip_card(self):
        if not self.deck:
            return

        self.is_flipped = not self.is_flipped
        self._render_current_card()

    def next_card(self):
        if not self.deck:
            return

        self.current_index = (self.current_index + 1) % len(self.deck)
        self.is_flipped = False
        self._render_current_card()

    def prev_card(self):
        if not self.deck:
            return

        self.current_index = (self.current_index - 1) % len(self.deck)
        self.is_flipped = False
        self._render_current_card()

    def mark_known(self):
        if not self.deck:
            return

        cid = self.deck[self.current_index]["id"]
        self.known_ids.add(cid)
        self.review_ids.discard(cid)
        self.next_card()

    def mark_review_again(self):
        if not self.deck:
            return

        cid = self.deck[self.current_index]["id"]
        self.review_ids.add(cid)
        self.known_ids.discard(cid)
        self.next_card()

    def export_tsv(self):
        entries = self._get_filtered_entries()
        if not entries:
            QMessageBox.information(self, "No Cards", "There are no matching dictionary words to export.")
            return

        default_name = f"{self.backend.current_project_name or 'conlang'}_flashcards.tsv"
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            "Export Flashcards as TSV",
            default_name,
            "TSV Files (*.tsv);;All Files (*)",
        )

        if not file_name:
            return

        try:
            self.backend.export_flashcards_tsv(file_name, entries=entries, include_header=True)

            if hasattr(self.main_app, "show_status"):
                self.main_app.show_status(f"Exported {len(entries)} flashcard(s) to TSV.")

            QMessageBox.information(
                self,
                "Flashcards Exported",
                f"Exported {len(entries)} flashcard(s) to:\n{file_name}\n\n"
                "Tip: In Anki, use File → Import and select Tab-separated values.",
            )
        except OSError as e:
            QMessageBox.critical(self, "Export Error", f"Could not write TSV file:\n{e}")

    def refresh_font(self):
        self._render_current_card()
