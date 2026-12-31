"""Visual Language Analytics & Lexicon Health Dashboard for the desktop build."""

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QPushButton,
    QScrollArea,
    QFrame,
    QApplication,
)


class HorizontalBarChartWidget(QWidget):
    """Lightweight theme-aware horizontal bar chart painted directly with QPainter."""

    def __init__(self, accent_hex: str = "#3b82f6", parent=None):
        super().__init__(parent)
        self.accent_color = QColor(accent_hex)
        self._items: list[tuple[str, int, str]] = []
        self._is_dark = False
        self.setMinimumHeight(140)

    def set_data(self, items: list[tuple[str, int, str]], is_dark: bool = False):
        self._items = items[:12]
        self._is_dark = is_dark
        row_h = 26
        needed_h = max(110, len(self._items) * row_h + 16)
        self.setMinimumHeight(needed_h)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect()
        text_color = QColor("#e6edf3") if self._is_dark else QColor("#1f2328")
        muted_color = QColor("#8b949e") if self._is_dark else QColor("#57606a")
        track_color = QColor("#21262d") if self._is_dark else QColor("#eaeef2")

        if not self._items:
            painter.setPen(muted_color)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "No data yet")
            return

        max_val = max((v for _, v, _ in self._items), default=1) or 1
        label_w = 115
        value_w = 82
        bar_area_w = max(40, rect.width() - label_w - value_w - 20)

        row_h = 26
        y = 8
        font = QFont(self.font())
        font.setPointSize(9)
        painter.setFont(font)

        for label, count, suffix in self._items:
            # Label
            painter.setPen(text_color)
            lbl_rect = QRectF(4, y, label_w - 8, row_h - 4)
            elided = painter.fontMetrics().elidedText(label, Qt.TextElideMode.ElideRight, int(lbl_rect.width()))
            painter.drawText(lbl_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, elided)

            # Track background
            bar_x = label_w + 4
            bar_y = y + 4
            bar_h = row_h - 12
            track_path = QPainterPath()
            track_path.addRoundedRect(QRectF(bar_x, bar_y, bar_area_w, bar_h), 4, 4)
            painter.fillPath(track_path, track_color)

            # Filled bar
            fill_w = max(4.0, (count / max_val) * bar_area_w)
            fill_path = QPainterPath()
            fill_path.addRoundedRect(QRectF(bar_x, bar_y, fill_w, bar_h), 4, 4)
            painter.fillPath(fill_path, self.accent_color)

            # Value label
            painter.setPen(muted_color)
            val_rect = QRectF(bar_x + bar_area_w + 8, y, value_w, row_h - 4)
            painter.drawText(
                val_rect,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                f"{count} {suffix}".strip(),
            )
            y += row_h


class MetricCard(QFrame):
    """Compact summary stat card."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            """
            MetricCard {
                border: 1px solid palette(mid);
                border-radius: 8px;
                background-color: palette(base);
                padding: 8px;
            }
            """
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(2)

        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("color: gray; font-size: 11px; font-weight: 600;")
        self.value_lbl = QLabel("0")
        self.value_lbl.setStyleSheet("font-size: 22px; font-weight: 700;")
        self.sub_lbl = QLabel("")
        self.sub_lbl.setStyleSheet("color: gray; font-size: 11px;")

        layout.addWidget(self.title_lbl)
        layout.addWidget(self.value_lbl)
        layout.addWidget(self.sub_lbl)

    def set_values(self, value: str, subtitle: str = ""):
        self.value_lbl.setText(value)
        self.sub_lbl.setText(subtitle)


class StatsTab(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.backend = main_app.backend
        self._is_dark = self.backend.get_theme_mode() == "dark"

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        # Top toolbar
        top_bar = QHBoxLayout()
        title = QLabel("Language Analytics Dashboard")
        title.setStyleSheet("font-size: 15px; font-weight: 700;")
        top_bar.addWidget(title)
        top_bar.addStretch()

        swadesh_btn = QPushButton("Core Vocab Checklist...")
        swadesh_btn.clicked.connect(self._open_swadesh)
        copy_md_btn = QPushButton("Copy Report (Markdown)")
        copy_md_btn.clicked.connect(self.copy_markdown_report)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh_stats_page)

        top_bar.addWidget(swadesh_btn)
        top_bar.addWidget(copy_md_btn)
        top_bar.addWidget(refresh_btn)
        outer.addLayout(top_bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(12)

        # Metric cards row
        cards_grid = QGridLayout()
        self.card_total = MetricCard("Total Words")
        self.card_roots = MetricCard("Roots / Derived")
        self.card_length = MetricCard("Avg Word Length")
        self.card_ipa = MetricCard("IPA Coverage")
        self.card_syl = MetricCard("Syllabication")
        self.card_notes = MetricCard("Grammar & Notes")

        cards = [
            self.card_total,
            self.card_roots,
            self.card_length,
            self.card_ipa,
            self.card_syl,
            self.card_notes,
        ]
        for idx, card in enumerate(cards):
            cards_grid.addWidget(card, idx // 3, idx % 3)
        layout.addLayout(cards_grid)

        # Clickable Lexicon Health section
        health_box = QGroupBox("Lexicon Health Checks (click to inspect in Dictionary)")
        health_layout = QHBoxLayout(health_box)

        self.btn_missing_ipa = QPushButton("Missing IPA: 0")
        self.btn_missing_ipa.clicked.connect(lambda: self._jump_filter("missing_ipa"))
        self.btn_missing_syl = QPushButton("Missing Syllabication: 0")
        self.btn_missing_syl.clicked.connect(lambda: self._jump_filter("missing_syllable"))
        self.btn_missing_desc = QPushButton("Missing Description: 0")
        self.btn_missing_desc.clicked.connect(lambda: self._jump_filter("missing_description"))
        self.btn_homonyms = QPushButton("Homonyms: 0")
        self.btn_homonyms.clicked.connect(lambda: self._jump_filter("homonyms"))

        for btn in (self.btn_missing_ipa, self.btn_missing_syl, self.btn_missing_desc, self.btn_homonyms):
            health_layout.addWidget(btn)
        layout.addWidget(health_box)

        # 2x2 Visual Charts Grid
        charts_grid = QGridLayout()

        pos_group = QGroupBox("Part of Speech Distribution")
        pos_l = QVBoxLayout(pos_group)
        self.chart_pos = HorizontalBarChartWidget("#3b82f6")
        pos_l.addWidget(self.chart_pos)
        charts_grid.addWidget(pos_group, 0, 0)

        freq_group = QGroupBox("Top Grapheme / Phoneme Frequencies")
        freq_l = QVBoxLayout(freq_group)
        self.chart_freq = HorizontalBarChartWidget("#10b981")
        freq_l.addWidget(self.chart_freq)
        charts_grid.addWidget(freq_group, 0, 1)

        len_group = QGroupBox("Word Length Distribution (characters)")
        len_l = QVBoxLayout(len_group)
        self.chart_len = HorizontalBarChartWidget("#8b5cf6")
        len_l.addWidget(self.chart_len)
        charts_grid.addWidget(len_group, 1, 0)

        tags_group = QGroupBox("Top Tags")
        tags_l = QVBoxLayout(tags_group)
        self.chart_tags = HorizontalBarChartWidget("#f59e0b")
        tags_l.addWidget(self.chart_tags)
        charts_grid.addWidget(tags_group, 1, 1)

        layout.addLayout(charts_grid)
        layout.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

        self.refresh_stats_page()

    def _jump_filter(self, filter_code: str):
        if hasattr(self.main_app, "tab_dictionary"):
            self.main_app.tab_dictionary.apply_health_filter(filter_code)

    def _open_swadesh(self):
        if hasattr(self.main_app, "open_swadesh_checklist"):
            self.main_app.open_swadesh_checklist()

    def copy_markdown_report(self):
        md = self.backend.get_stats_markdown()
        QApplication.clipboard().setText(md)
        if hasattr(self.main_app, "show_status"):
            self.main_app.show_status("Copied Markdown statistics report to clipboard.")

    def update_theme(self, is_dark: bool):
        self._is_dark = is_dark
        self.refresh_stats_page()

    def refresh_stats_page(self):
        stats = self.backend.get_stats()
        total = stats["total_words"]

        self.card_total.set_values(f"{total:,}", f"{stats['terminal_words']:,} terminal words")
        self.card_roots.set_values(
            f"{stats['root_words']:,} / {stats['derived_words']:,}",
            "root words / derived words",
        )
        self.card_length.set_values(f"{stats['avg_word_length']:.1f}", "characters per word")
        self.card_ipa.set_values(
            f"{stats['ipa_coverage_pct']:.0f}%",
            f"{stats['ipa_coverage_count']:,} of {total:,} entries",
        )
        self.card_syl.set_values(
            f"{stats['syllable_coverage_pct']:.0f}%",
            f"{stats['syllable_coverage_count']:,} of {total:,} entries",
        )
        self.card_notes.set_values(
            f"{stats['notes_chapters']} ch · {stats['grammar_tables']} tbl",
            f"{stats['notes_words']:,} words in notes",
        )

        self.btn_missing_ipa.setText(f"Missing IPA: {stats['missing_ipa_count']}")
        self.btn_missing_syl.setText(f"Missing Syllabication: {stats['missing_syllable_count']}")
        self.btn_missing_desc.setText(f"Missing Description: {stats['missing_description_count']}")
        self.btn_homonyms.setText(
            f"Homonyms: {stats['homonym_count']} ({len(stats['homonym_groups'])} spellings)"
        )

        pos_items = [
            (pos, cnt, f"({round(cnt / total * 100)}%)" if total else "")
            for pos, cnt in stats.get("pos_counts", {}).items()
        ]
        self.chart_pos.set_data(pos_items, is_dark=self._is_dark)

        total_graphemes = sum(cnt for _, cnt in stats.get("letter_frequencies", [])) or 1
        ipa_map = self.backend.alphabet.letter_to_ipa
        freq_items = []
        for grapheme, cnt in stats.get("letter_frequencies", []):
            ipa_val = ipa_map.get(grapheme, "")
            label = f"{grapheme} /{ipa_val}/" if ipa_val and ipa_val != grapheme else grapheme
            pct = round(cnt / total_graphemes * 100, 1)
            freq_items.append((label, cnt, f"({pct}%)"))
        self.chart_freq.set_data(freq_items, is_dark=self._is_dark)

        len_items = [(f"{length} chars", cnt, "words") for length, cnt in stats.get("length_distribution", [])]
        self.chart_len.set_data(len_items, is_dark=self._is_dark)

        tag_items = sorted(stats.get("tag_counts", {}).items(), key=lambda kv: (-kv[1], kv[0]))
        self.chart_tags.set_data([(t, c, "words") for t, c in tag_items], is_dark=self._is_dark)
