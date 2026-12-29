import base64
import sys
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QMessageBox, QFileDialog, QErrorMessage, QDockWidget, QLabel, QLineEdit, QTextEdit
)
from PySide6.QtCore import Qt, QByteArray
from PySide6.QtGui import (
    QIcon, QAction, QGuiApplication, QShortcut, QKeySequence, QFont, QFontDatabase, QFontMetrics
)

import PySide6QtAds as QtAds
import qdarktheme

from src.backend import ConlangBackend, SUPPORT_LINKS
from src.frontend.desktop.dialogs import (
    AppearanceSettingsDialog, CustomFontManagerDialog, DebugDialog, FontManagerDialog, ForkProjectDialog,
    GitHubSyncDialog, ImageManagementDialog, ImportantWarningDialog, ImportCsvDialog, ManageCustomFieldsDialog,
    OpenProjectDialog, RenameProjectDialog, SwadeshChecklistDialog, WordPickerDialog,
)
from src.frontend.desktop.font_utils import get_font, process_font
from src.frontend.desktop.tabs.alphabet_tab import AlphabetTab
from src.frontend.desktop.tabs.dictionary_tab import DictionaryTab
from src.frontend.desktop.tabs.flashcards_tab import FlashcardsTab
from src.frontend.desktop.tabs.help_tab import HelpTab
from src.frontend.desktop.tabs.ipa_tab import IPATab
from src.frontend.desktop.tabs.morphology_tab import MorphologyTab
from src.frontend.desktop.tabs.notes_tab import NotesTab
from src.frontend.desktop.tabs.sca_tab import SoundChangeTab
from src.frontend.desktop.tabs.stats_tab import StatsTab
from src.frontend.desktop.tabs.translation_tab import TranslationTab
from src.frontend.desktop.tabs.word_gen_tab import WordGenTab


class ConlangDictionaryApp(QMainWindow):
    def __init__(self, font_path=None, backend: ConlangBackend | None = None):
        super().__init__()
        self.setWindowTitle("Conlang Dictionary")
        self.setGeometry(100, 100, 1240, 840)

        try:
            self.backend = backend or ConlangBackend(app_font_path=font_path)
        except OSError as e:
            QMessageBox.critical(self, "Fatal Error", f"Could not create data directory: {e}")
            sys.exit(1)

        self.custom_qfont = None
        self.font_family_name = ""
        self._default_dock_state: QByteArray | None = None
        self._swadesh_dialog: SwadeshChecklistDialog | None = None

        logo_path = self.backend.projects.get_logo_path()
        self.setWindowIcon(QIcon(str(logo_path)) if logo_path else QIcon("assets/logo.png"))

        if not self.backend.current_project_dir:
            auto_open = self.backend.projects.get_auto_open_last_project()
            last_project = self.backend.projects.get_last_project()
            if auto_open and last_project:
                try:
                    self.backend.open_project(last_project)
                except Exception:
                    pass

        if not self.backend.current_project_dir:
            dialog = OpenProjectDialog(self, allow_cancel=False)
            dialog.exec()

        if self.backend.current_project_name:
            self.setWindowTitle(f"{self.backend.current_project_name} Dictionary")

        self.reload_qt_custom_font()

        self.create_widgets()
        self._create_status_bar()
        self._restore_workspace_layout()
        self._apply_saved_theme()
        self.apply_ui_zoom_and_font_size(persist=False)

        self.tab_dictionary.update_word_display()
        self.tab_dictionary.update_tag_filter_listbox()
        self.tab_grammar.update_grammar_table_listbox()
        self.tab_grammar.load_grammar_rules()
        self.tab_morphology.refresh_all()
        self.tab_translation.refresh_chapters()
        self.tab_flashcards.refresh_filters()
        self.tab_flashcards.rebuild_deck(shuffle=False)
        self.tab_stats.refresh_stats_page()
        self.update_status_bar()
        self.update_undo_redo_actions()

        self.shortcut = QShortcut(QKeySequence("Ctrl+D"), self)
        self.shortcut.activated.connect(self.debug)

    # --- Font, Zoom & Theme Sync ---

    def reload_qt_custom_font(self):
        font_path = self.backend.custom_font_path
        if font_path and font_path.exists():
            result = get_font(font_path)
            if isinstance(result, str):
                QMessageBox.warning(self, "Error", result)
                self.custom_qfont = None
                self.font_family_name = ""
                self.backend.custom_font_enabled = False
            else:
                self.custom_qfont = result
                self.font_family_name = process_font(font_path) or ""
        else:
            self.custom_qfont = None
            self.font_family_name = ""

    def apply_ui_zoom_and_font_size(
            self, font_size: int | None = None, zoom_percent: int | None = None, persist: bool = True
    ):
        size = (
            self.backend.projects.set_ui_font_size(font_size) if (
                    font_size is not None and persist
            ) else (font_size if font_size is not None else self.backend.projects.get_ui_font_size())
        )
        zoom = (
            self.backend.projects.set_ui_zoom(zoom_percent)
            if (zoom_percent is not None and persist)
            else (zoom_percent if zoom_percent is not None else self.backend.projects.get_ui_zoom())
        )

        effective_pt = max(7, min(36, int(round(size * (zoom / 100.0)))))
        app = QApplication.instance()
        if app is not None:
            current_font = QFont(app.font())
            current_font.setPointSize(effective_pt)
            app.setFont(current_font)

        if self.custom_qfont is not None:
            self.custom_qfont.setPointSize(max(10, int(round(14 * (zoom / 100.0)))))

        if hasattr(self, "tab_grammar"):
            self.tab_grammar.set_ui_zoom(zoom)
        if hasattr(self, "tab_dictionary"):
            self.tab_dictionary.update_word_display()
        if hasattr(self, "tab_alphabet"):
            self.tab_alphabet.update_font()
        if hasattr(self, "tab_flashcards"):
            self.tab_flashcards.refresh_font()
        if hasattr(self, "tab_translation"):
            self.tab_translation.refresh_font()

        self._apply_tab_descender_fix()
        self.update_status_bar()

    def _apply_tab_descender_fix(self):
        app = QApplication.instance()
        base_font = app.font() if app is not None else self.font()
        fm = QFontMetrics(base_font)
        line_h = max(18, fm.height() + fm.descent())
        tab_min_h = max(32, line_h + 12)
        title_bar_h = tab_min_h + 4
        label_min_h = line_h + 6

        tab_qss = f"""
            ads--CDockAreaTitleBar {{
                min-height: {title_bar_h}px;
            }}
            ads--CDockAreaTabBar {{
                min-height: {tab_min_h}px;
            }}
            ads--CDockWidgetTab {{
                min-height: {tab_min_h}px;
                padding: 4px 10px 6px 10px;
            }}
            ads--CDockWidgetTab QLabel {{
                min-height: {label_min_h}px;
                padding-top: 2px;
                padding-bottom: 4px;
            }}
            QTabBar::tab {{
                min-height: {max(28, tab_min_h - 2)}px;
                padding: 5px 12px 7px 12px;
            }}
        """

        self.setStyleSheet(tab_qss)
        if hasattr(self, "dock_manager") and hasattr(self.dock_manager, "setStyleSheet"):
            try:
                self.dock_manager.setStyleSheet(tab_qss)
            except Exception:
                pass

        for dock in getattr(self, "docks", []):
            if hasattr(dock, "tabWidget"):
                tw = dock.tabWidget()
                if tw is not None and hasattr(tw, "setMinimumHeight"):
                    try:
                        tw.setMinimumHeight(tab_min_h)
                        if tw.layout() is not None:
                            tw.layout().setContentsMargins(6, 3, 6, 5)
                    except Exception:
                        pass

    def adjust_zoom(self, delta_percent: int):
        new_zoom = max(75, min(175, self.backend.projects.get_ui_zoom() + delta_percent))
        self.apply_ui_zoom_and_font_size(zoom_percent=new_zoom, persist=True)
        self.show_status(f"UI Zoom set to {new_zoom}%.")

    def reset_zoom(self):
        self.apply_ui_zoom_and_font_size(zoom_percent=100, persist=True)
        self.show_status("UI Zoom reset to 100%.")

    def _apply_saved_theme(self):
        if self.backend.get_theme_mode() == "dark":
            self.set_dark_mode()
        else:
            self.set_light_mode()

    def _propagate_theme_to_tabs(self, is_dark: bool):
        self.tab_grammar.update_theme(is_dark)
        self.tab_stats.update_theme(is_dark)
        self.tab_ipa.update_theme(is_dark)
        self.tab_help.update_theme(is_dark)

    def set_dark_mode(self):
        QGuiApplication.styleHints().setColorScheme(Qt.ColorScheme.Dark)
        qdarktheme.setup_theme("dark", corner_shape="rounded")
        self._apply_tab_descender_fix()
        self._propagate_theme_to_tabs(True)

    def set_light_mode(self):
        QGuiApplication.styleHints().setColorScheme(Qt.ColorScheme.Light)
        qdarktheme.setup_theme("light", corner_shape="rounded")
        self._apply_tab_descender_fix()
        self._propagate_theme_to_tabs(False)

    def toggle_light_dark_mode(self):
        mode = self.backend.toggle_theme_mode()
        if mode == "dark":
            self.set_dark_mode()
        else:
            self.set_light_mode()
        self.show_status(f"Switched to {mode} mode.")

    # --- Status Bar ---

    def _create_status_bar(self):
        sb = self.statusBar()
        self.status_project_label = QLabel("")
        self.status_words_label = QLabel("")
        self.status_font_label = QLabel("")
        self.status_zoom_label = QLabel("")

        for lbl in (self.status_project_label, self.status_words_label, self.status_font_label, self.status_zoom_label):
            lbl.setStyleSheet("padding: 0 8px; color: gray;")
            sb.addPermanentWidget(lbl)

    def show_status(self, message: str, timeout_ms: int = 4000):
        if self.statusBar():
            self.statusBar().showMessage(message, timeout_ms)

    def update_status_bar(self):
        if not hasattr(self, "status_project_label"):
            return

        project = self.backend.current_project_name or "(none)"
        total_words = len(self.backend.dictionary.entries)
        self.status_project_label.setText(f"Project: {project}")
        self.status_words_label.setText(f"{total_words:,} words")

        if self.backend.has_custom_font:
            state = "ON" if self.backend.custom_font_enabled else "OFF"
            self.status_font_label.setText(f"Custom Font: {state}")
        else:
            self.status_font_label.setText("Custom Font: None")

        zoom = self.backend.projects.get_ui_zoom()
        fsize = self.backend.projects.get_ui_font_size()
        self.status_zoom_label.setText(f"{fsize}pt • {zoom}%")

    # --- UI Creation ---

    def create_widgets(self):
        QtAds.CDockManager.setConfigFlag(QtAds.CDockManager.eConfigFlag.FloatingContainerHasWidgetTitle, True)
        QtAds.CDockManager.setConfigFlag(QtAds.CDockManager.eConfigFlag.OpaqueSplitterResize, True)
        QtAds.CDockManager.setConfigFlag(QtAds.CDockManager.eConfigFlag.DockAreaHasTabsMenuButton, True)

        self.dock_manager = QtAds.CDockManager(self)

        self.tab_dictionary = DictionaryTab(self)
        self.tab_morphology = MorphologyTab(self)
        self.tab_translation = TranslationTab(self)
        self.tab_word_generator = WordGenTab(self)
        self.tab_sca = SoundChangeTab(self)
        self.tab_grammar = NotesTab(self)
        self.tab_alphabet = AlphabetTab(self)
        self.tab_flashcards = FlashcardsTab(self)
        self.tab_ipa = IPATab(self)
        self.tab_stats = StatsTab(self)
        self.tab_help = HelpTab(self)

        panels = [
            ("Dictionary", self.tab_dictionary), ("Morphology", self.tab_morphology),
            ("Translate", self.tab_translation), ("Word Generator", self.tab_word_generator),
            ("Sound Changes", self.tab_sca), ("Notes", self.tab_grammar), ("Alphabet", self.tab_alphabet),
            ("Flashcards", self.tab_flashcards), ("IPA", self.tab_ipa), ("Stats", self.tab_stats),
            ("How To / Help", self.tab_help)
        ]

        self.docks = []
        self.dock_by_name = {}
        first_area = None

        for title, widget in panels:
            dock = QtAds.CDockWidget(self.dock_manager, title)
            dock.setObjectName(title)
            dock.setWidget(widget)

            if hasattr(dock, "tabWidget") and dock.tabWidget() is not None:
                dock.tabWidget().setElideMode(Qt.TextElideMode.ElideNone)

            if first_area is None:
                first_area = self.dock_manager.addDockWidget(QtAds.DockWidgetArea.CenterDockWidgetArea, dock)
            else:
                self.dock_manager.addDockWidgetTabToArea(dock, first_area)

            self.docks.append(dock)
            self.dock_by_name[title] = dock

        self.docks[0].raise_()
        self._default_dock_state = self.dock_manager.saveState()
        self.create_menu_bar()

    def make_dock(self, title: str, widget) -> QDockWidget:
        dock = QDockWidget(title, self)
        dock.setObjectName(title)
        dock.setWidget(widget)
        dock.setAllowedAreas(Qt.DockWidgetArea.AllDockWidgetAreas)

        return dock

    def focus_panel(self, name: str):
        dock = self.dock_by_name.get(name)
        if dock:
            if dock.isClosed():
                dock.toggleView(True)
            dock.raise_()

    def focus_dictionary_panel(self):
        if self.docks:
            if self.docks[0].isClosed():
                self.docks[0].toggleView(True)
            self.docks[0].raise_()

    # --- Layout Persistence ---

    def _save_workspace_layout(self):
        try:
            geom_b64 = base64.b64encode(bytes(self.saveGeometry())).decode("ascii")
            dock_b64 = base64.b64encode(bytes(self.dock_manager.saveState())).decode("ascii")
            self.backend.projects.set_desktop_state({"window_geometry": geom_b64, "dock_state": dock_b64})
        except Exception:
            pass

    def _restore_workspace_layout(self):
        state = self.backend.projects.get_desktop_state()
        geom_b64 = state.get("window_geometry")
        dock_b64 = state.get("dock_state")

        if geom_b64:
            try:
                self.restoreGeometry(QByteArray(base64.b64decode(geom_b64)))
            except Exception:
                pass

        if dock_b64:
            try:
                self.dock_manager.restoreState(QByteArray(base64.b64decode(dock_b64)))
            except Exception:
                pass

    def reset_panel_layout(self):
        if self._default_dock_state is not None:
            self.dock_manager.restoreState(self._default_dock_state)
            self.backend.projects.clear_desktop_state()
            self.focus_dictionary_panel()
            self.show_status("Panel layout reset to default.")

    # --- Undo / Redo ---

    def update_undo_redo_actions(self):
        if not hasattr(self, "undo_action"):
            return

        um = self.backend.undo_manager
        self.undo_action.setEnabled(um.can_undo)
        self.undo_action.setText(f"Undo {um.undo_label}" if um.can_undo else "Undo")
        self.redo_action.setEnabled(um.can_redo)
        self.redo_action.setText(f"Redo {um.redo_label}" if um.can_redo else "Redo")

    def perform_undo(self):
        focused = QApplication.focusWidget()

        if isinstance(focused, QTextEdit) and not focused.isReadOnly() and focused.document().isUndoAvailable():
            focused.undo()
            return

        if isinstance(focused, QLineEdit) and not focused.isReadOnly() and focused.isUndoAvailable():
            focused.undo()
            return

        label = self.backend.undo()
        if label is not None:
            self._refresh_all_views(keep_focus=True)
            self.show_status(f"Undid: {label}")
        else:
            self.show_status("Nothing to undo.")

    def perform_redo(self):
        focused = QApplication.focusWidget()
        if isinstance(focused, QTextEdit) and not focused.isReadOnly() and focused.document().isRedoAvailable():
            focused.redo()
            return

        if isinstance(focused, QLineEdit) and not focused.isReadOnly() and focused.isRedoAvailable():
            focused.redo()
            return

        label = self.backend.redo()
        if label is not None:
            self._refresh_all_views(keep_focus=True)
            self.show_status(f"Redid: {label}")
        else:
            self.show_status("Nothing to redo.")

    # --- Menu Bar ---

    def create_menu_bar(self):
        self.menu_bar = self.menuBar()
        self.menu_bar.setStyleSheet(
            """
            QMenuBar::item {
                padding-left: 10px;
                padding-right: 10px;
                padding-top: 6px;
                padding-bottom: 6px;
            }
            """
        )

        file_menu = self.menu_bar.addMenu("&File")
        edit_menu = self.menu_bar.addMenu("&Edit")
        tools_menu = self.menu_bar.addMenu("&Tools")
        settings_menu = self.menu_bar.addMenu("Settings")
        project_menu = self.menu_bar.addMenu("Project")
        view_menu = self.menu_bar.addMenu("Panels")
        support_menu = self.menu_bar.addMenu("Support && Feedback")

        # File Menu
        open_new_action = QAction("Open / New Project...", self)
        open_new_action.setShortcut("Ctrl+Shift+O")
        open_new_action.triggered.connect(self.open_make_new_project)
        file_menu.addAction(open_new_action)

        self.recent_projects_menu = file_menu.addMenu("Recent Projects")
        self._rebuild_recent_projects_menu()

        file_menu.addSeparator()

        fork_act = QAction("Fork Project...", self)
        fork_act.triggered.connect(self.fork_project)
        file_menu.addAction(fork_act)

        rename = QAction("Rename Project...", self)
        rename.triggered.connect(self.rename_project)
        file_menu.addAction(rename)

        delete = QAction("Delete Project...", self)
        delete.triggered.connect(self.delete_project)
        file_menu.addAction(delete)

        file_menu.addSeparator()

        sync_act = QAction("GitHub Cross-Device Sync...", self)
        sync_act.setShortcut("Ctrl+Shift+G")
        sync_act.triggered.connect(self.open_github_sync)
        file_menu.addAction(sync_act)

        file_menu.addSeparator()

        import_csv = QAction("Import Dictionary from CSV...", self)
        import_csv.triggered.connect(self.import_csv_file)
        file_menu.addAction(import_csv)

        export_csv = QAction("Export Dictionary as CSV...", self)
        export_csv.triggered.connect(self.save_csv_file)
        file_menu.addAction(export_csv)

        export_tsv = QAction("Export Flashcards as TSV...", self)
        export_tsv.triggered.connect(self.export_flashcards_tsv)
        file_menu.addAction(export_tsv)

        export_ref = QAction("Export Full Language Reference (HTML / MD)...", self)
        export_ref.triggered.connect(self.export_language_reference)
        file_menu.addAction(export_ref)

        file_menu.addSeparator()

        export_zip = QAction("Export Project Backup as ZIP...", self)
        export_zip.triggered.connect(self.export_to_zip)
        file_menu.addAction(export_zip)

        import_zip = QAction("Import Project Backup from ZIP...", self)
        import_zip.triggered.connect(self.import_from_zip)
        file_menu.addAction(import_zip)

        # Edit Menu
        self.undo_action = QAction("Undo", self)
        self.undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        self.undo_action.triggered.connect(self.perform_undo)
        edit_menu.addAction(self.undo_action)

        self.redo_action = QAction("Redo", self)
        self.redo_action.setShortcuts([QKeySequence.StandardKey.Redo, QKeySequence("Ctrl+Shift+Z")])
        self.redo_action.triggered.connect(self.perform_redo)
        edit_menu.addAction(self.redo_action)

        # Tools Menu
        quick_jump_act = QAction("Quick Jump to Word...", self)
        quick_jump_act.setShortcut("Ctrl+P")
        quick_jump_act.triggered.connect(self.open_quick_word_jump)
        tools_menu.addAction(quick_jump_act)

        swadesh_act = QAction("Core Vocabulary Checklist (Swadesh / Leipzig-Jakarta)...", self)
        swadesh_act.setShortcut("Ctrl+Shift+S")
        swadesh_act.triggered.connect(self.open_swadesh_checklist)
        tools_menu.addAction(swadesh_act)

        morph_act = QAction("Morphology & Paradigms", self)
        morph_act.triggered.connect(lambda: self.focus_panel("Morphology"))
        tools_menu.addAction(morph_act)

        trans_act = QAction("Translator", self)
        trans_act.triggered.connect(lambda: self.focus_panel("Translate"))
        tools_menu.addAction(trans_act)

        flash_act = QAction("Flashcards Practice", self)
        flash_act.triggered.connect(lambda: self.focus_panel("Flashcards"))
        tools_menu.addAction(flash_act)

        sca_act = QAction("Sound Change Applier", self)
        sca_act.triggered.connect(lambda: self.focus_panel("Sound Changes"))
        tools_menu.addAction(sca_act)

        tools_menu.addSeparator()
        pop_ipa_act = QAction("Populate Empty IPA Fields...", self)
        pop_ipa_act.triggered.connect(lambda: self.tab_alphabet.populate_ipa(overwrite=False))
        tools_menu.addAction(pop_ipa_act)

        # Settings Menu
        set_dark_mode = QAction("Toggle Light / Dark Mode", self)
        set_dark_mode.setShortcut("Ctrl+Shift+T")
        set_dark_mode.triggered.connect(self.toggle_light_dark_mode)
        settings_menu.addAction(set_dark_mode)

        manage_fonts = QAction("App UI Font...", self)
        manage_fonts.triggered.connect(self.manage_fonts)
        settings_menu.addAction(manage_fonts)

        appearance_act = QAction("UI Zoom && Font Size...", self)
        appearance_act.triggered.connect(self.open_appearance_settings)
        settings_menu.addAction(appearance_act)

        zoom_in_act = QAction("Zoom In (+10%)", self)
        zoom_in_act.setShortcuts([QKeySequence("Ctrl++"), QKeySequence("Ctrl+=")])
        zoom_in_act.triggered.connect(lambda: self.adjust_zoom(10))
        settings_menu.addAction(zoom_in_act)

        zoom_out_act = QAction("Zoom Out (-10%)", self)
        zoom_out_act.setShortcut(QKeySequence("Ctrl+-"))
        zoom_out_act.triggered.connect(lambda: self.adjust_zoom(-10))
        settings_menu.addAction(zoom_out_act)

        zoom_reset_act = QAction("Reset Zoom (100%)", self)
        zoom_reset_act.setShortcut(QKeySequence("Ctrl+0"))
        zoom_reset_act.triggered.connect(self.reset_zoom)
        settings_menu.addAction(zoom_reset_act)

        settings_menu.addSeparator()
        self.auto_open_action = QAction("Auto-Open Last Project on Startup", self)
        self.auto_open_action.setCheckable(True)
        self.auto_open_action.setChecked(self.backend.projects.get_auto_open_last_project())
        self.auto_open_action.toggled.connect(self.backend.projects.set_auto_open_last_project)
        settings_menu.addAction(self.auto_open_action)

        # Project Menu
        manage_cf_act = QAction("Manage Custom Word Fields...", self)
        manage_cf_act.triggered.connect(self.manage_custom_fields)
        project_menu.addAction(manage_cf_act)

        cap_rules_act = QAction("Capitalization Rules...", self)
        cap_rules_act.triggered.connect(self.tab_translation.open_capitalization_rules)
        project_menu.addAction(cap_rules_act)

        import_font = QAction("Manage Custom Conlang Font...", self)
        import_font.triggered.connect(self.add_font_script)
        project_menu.addAction(import_font)

        manage_images = QAction("Manage Images...", self)
        manage_images.triggered.connect(self.manage_images)
        project_menu.addAction(manage_images)

        project_menu.addSeparator()
        proj_sync_act = QAction("GitHub Sync (Push / Pull)...", self)
        proj_sync_act.triggered.connect(self.open_github_sync)
        project_menu.addAction(proj_sync_act)

        # Panels Menu
        for dock in self.docks:
            view_menu.addAction(dock.toggleViewAction())

        view_menu.addSeparator()
        reset_layout_act = QAction("Reset Panel Layout", self)
        reset_layout_act.triggered.connect(self.reset_panel_layout)
        view_menu.addAction(reset_layout_act)

        # Support Menu
        feature_request = QAction("Request a Feature", self)
        feature_request.triggered.connect(self.make_feature_request)
        support_menu.addAction(feature_request)

        bug_report = QAction("Report a Bug", self)
        bug_report.triggered.connect(self.make_bug_report)
        support_menu.addAction(bug_report)

        ko_fi = QAction("Support Project on Ko-Fi", self)
        ko_fi.triggered.connect(self.donate_kofi)
        support_menu.addAction(ko_fi)

    def _rebuild_recent_projects_menu(self):
        self.recent_projects_menu.clear()
        recent = self.backend.projects.get_recent_projects()
        if not recent:
            empty = QAction("(No recent projects)", self)
            empty.setEnabled(False)
            self.recent_projects_menu.addAction(empty)
            return

        for name in recent:
            act = QAction(name, self)
            if name == self.backend.current_project_name:
                act.setEnabled(False)

            act.triggered.connect(lambda checked=False, proj=name: self.open_project_by_name(proj))
            self.recent_projects_menu.addAction(act)

    # --- Project Actions ---

    def _refresh_all_views(self, keep_focus: bool = False):
        self.reload_qt_custom_font()
        if self.backend.current_project_name:
            self.setWindowTitle(f"{self.backend.current_project_name} Dictionary")

        self.tab_word_generator.reset()
        self.tab_sca.reset()
        self.tab_dictionary.update_filter_pos_listbox()
        self.tab_dictionary.update_tag_filter_listbox()
        self.tab_dictionary.update_word_display()
        self.tab_grammar.update_grammar_table_listbox()
        self.tab_grammar.load_grammar_rules()
        self.tab_alphabet.load_data()
        self.tab_morphology.refresh_all()
        self.tab_translation.refresh_chapters()
        self.tab_translation.refresh_font()
        self.tab_flashcards.refresh_filters()
        self.tab_flashcards.rebuild_deck(shuffle=False)
        self.tab_ipa.refresh_inventory_highlight()
        self.tab_stats.refresh_stats_page()
        self._rebuild_recent_projects_menu()
        self.update_status_bar()
        self.update_undo_redo_actions()

        if self._swadesh_dialog and self._swadesh_dialog.isVisible():
            self._swadesh_dialog.refresh()

        if not keep_focus:
            self.focus_dictionary_panel()

    def open_project_by_name(self, name: str):
        try:
            self.backend.open_project(name)
        except Exception as e:
            QMessageBox.warning(self, "Open Error", f"Could not open project '{name}':\n{e}")
            return

        self._refresh_all_views()
        self.show_status(f"Opened project '{name}'.")

    def open_make_new_project(self):
        dialog = OpenProjectDialog(self, allow_cancel=True)
        if dialog.exec():
            self.auto_open_action.setChecked(self.backend.projects.get_auto_open_last_project())
            self._refresh_all_views()

    def fork_project(self):
        dialog = ForkProjectDialog(self)
        if dialog.exec() and dialog.forked_name:
            if dialog.opened_fork:
                self._refresh_all_views()
                self.show_status(f"Forked and switched to project '{dialog.forked_name}'.")
            else:
                self._rebuild_recent_projects_menu()
                self.show_status(f"Created fork '{dialog.forked_name}'.")

    def rename_project(self):
        dialog = RenameProjectDialog(self)
        if dialog.exec():
            self._rebuild_recent_projects_menu()
            self.update_status_bar()

    def delete_project(self):
        dialog = ImportantWarningDialog("Are you sure you wish to delete this project?", self)
        if not dialog.exec():
            return

        try:
            self.backend.delete_current_project()
        except OSError as e:
            QMessageBox.critical(self, "Deletion Error", f"Could not delete project folder:\n{e}")
            return

        open_dialog = OpenProjectDialog(self, allow_cancel=True)
        if open_dialog.exec():
            self._refresh_all_views()
        else:
            sys.exit()

    def open_github_sync(self):
        dialog = GitHubSyncDialog(self)
        dialog.exec()
        if dialog.did_pull:
            self._refresh_all_views()

    def import_csv_file(self):
        self.backend.record_undo("Import CSV", domains=("dictionary",))
        dialog = ImportCsvDialog(self.backend, self)
        if dialog.exec() and dialog.import_summary:
            s = dialog.import_summary
            self.tab_dictionary.update_filter_pos_listbox()
            self.tab_dictionary.update_tag_filter_listbox()
            self.tab_dictionary.update_word_display()
            self.tab_stats.refresh_stats_page()
            self.tab_ipa.refresh_inventory_highlight()
            self.tab_flashcards.refresh_filters()
            self.update_status_bar()
            self.update_undo_redo_actions()

            msg = f"CSV Import complete: {s['added']} added, {s['updated']} updated, {s['skipped']} skipped."
            if s["errors"]:
                msg += f"\n\nWarnings ({len(s['errors'])}):\n" + "\n".join(s["errors"][:5])

            QMessageBox.information(self, "CSV Import", msg)
            self.show_status(f"Imported {s['added']} word(s) from CSV.")

    def save_csv_file(self):
        default_name = f"{self.backend.current_project_name or 'dictionary'}.csv"
        file_name, _ = QFileDialog.getSaveFileName(self, "Export Dictionary CSV", default_name, "CSV Files (*.csv)")
        if file_name:
            try:
                self.backend.dictionary.export_csv(file_name)
                self.show_status(f"Exported {len(self.backend.dictionary.entries)} words to CSV.")
            except OSError as e:
                QMessageBox.critical(self, "Export Error", f"Could not export CSV:\n{e}")

    def export_flashcards_tsv(self):
        self.tab_flashcards.export_tsv()

    def export_language_reference(self):
        project = self.backend.current_project_name or "language_reference"
        file_name, _ = QFileDialog.getSaveFileName(
            self, "Export Full Language Reference", f"{project}_reference.html",
            "Standalone HTML Book (*.html);;Markdown Document (*.md)"
        )

        if not file_name:
            return

        try:
            is_dark = self.backend.get_theme_mode() == "dark"
            self.backend.export_language_reference(file_name, is_dark_mode=is_dark)
            self.show_status(f"Exported complete language reference to {Path(file_name).name}.")
        except OSError as e:
            QMessageBox.critical(self, "Export Error", f"Could not export language reference:\n{e}")

    def export_to_zip(self):
        default_name = f"{self.backend.current_project_name or 'project'}.zip"
        file_name, _ = QFileDialog.getSaveFileName(self, "Export Project", default_name, "ZIP Files (*.zip)")
        if file_name:
            try:
                self.backend.export_current_project_zip(file_name)
                self.show_status(f"Exported project backup to {Path(file_name).name}.")
            except Exception as e:
                error_dialog = QErrorMessage(self)
                error_dialog.showMessage(f"Error exporting project: {e}")

    def import_from_zip(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "Import Project", "", "ZIP Files (*.zip)")
        if not file_name:
            return

        try:
            try:
                project_name = self.backend.import_project_zip(file_name, overwrite=False)
            except FileExistsError:
                dialog = ImportantWarningDialog(
                    "A project with the same name already exists! Do you wish to replace this project?", self
                )

                if not dialog.exec():
                    return

                project_name = self.backend.import_project_zip(file_name, overwrite=True)

            self._refresh_all_views()
            QMessageBox.information(self, "Success", f"Project '{project_name}' imported successfully!")
        except Exception as e:
            error_dialog = QErrorMessage(self)
            error_dialog.showMessage(f"Error importing project: {e}")

    # --- Quick Tools ---

    def open_quick_word_jump(self):
        entries = self.backend.filter_dictionary()
        if not entries:
            self.show_status("Dictionary is currently empty.")
            return

        picker = WordPickerDialog(
            entries, title="Quick Jump to Word (Ctrl+P)",
            prompt="Type a conlang word, English translation, or IPA to jump straight to it:", parent=self
        )

        if picker.exec() and picker.selected_uuid:
            self.tab_dictionary.select_word_in_table(picker.selected_uuid)
            self.focus_dictionary_panel()

    def open_swadesh_checklist(self):
        def _coin_word(concept: str):
            self.tab_dictionary.add_word(
                default_english=concept, flag=True,
                on_saved=lambda _: self._swadesh_dialog.refresh() if self._swadesh_dialog else None
            )

        if self._swadesh_dialog is None:
            self._swadesh_dialog = SwadeshChecklistDialog(self.backend, on_coin_word=_coin_word, parent=self)
        else:
            self._swadesh_dialog.refresh()

        self._swadesh_dialog.show()
        self._swadesh_dialog.raise_()
        self._swadesh_dialog.activateWindow()

    # --- Settings / Dialog Actions ---

    def open_appearance_settings(self):
        AppearanceSettingsDialog(self).exec()

    def manage_fonts(self):
        FontManagerDialog(self).exec()
        self.apply_ui_zoom_and_font_size(persist=False)

    def manage_custom_fields(self):
        dlg = ManageCustomFieldsDialog(self.backend, self)
        dlg.exec()
        if dlg.changed:
            self.tab_dictionary.update_word_display()
            self.update_undo_redo_actions()

    def add_font_script(self):
        CustomFontManagerDialog(self).exec()

    def manage_images(self):
        ImageManagementDialog(self).exec()

    def make_feature_request(self):
        msg = QMessageBox(self)
        msg.setWindowTitle("Feature Request")
        msg.setText(f"Make a feature request at <a href='{SUPPORT_LINKS['feature_request']}'>this google form</a>.")
        msg.exec()

    def make_bug_report(self):
        msg = QMessageBox(self)
        msg.setWindowTitle("Report a Bug")
        msg.setText(f"Make a bug report at <a href='{SUPPORT_LINKS['bug_report']}'>this google form</a>.")
        msg.exec()

    def donate_kofi(self):
        msg = QMessageBox(self)
        msg.setWindowTitle("Donation")
        url = SUPPORT_LINKS["kofi"]
        msg.setText(f"Make a donation at the website below or click <a href='{url}'>here</a>.\n{url}")
        msg.exec()

    def closeEvent(self, event):
        self._save_workspace_layout()
        self.backend.close_project()
        event.accept()

    def debug(self):
        dialog = DebugDialog(self)
        dialog.show()

    def toggle_font(self, origin):
        if origin == "dict":
            self.tab_alphabet.toggle_font(True)
        elif origin == "alpha":
            self.tab_dictionary.toggle_font(True)

        if hasattr(self, "tab_flashcards"):
            self.tab_flashcards.refresh_font()
        if hasattr(self, "tab_translation"):
            self.tab_translation.refresh_font()

        self._apply_tab_descender_fix()
        self.update_status_bar()

    def _apply_tab_descender_fix(self):
        app = QApplication.instance()
        base_font = app.font() if app is not None else self.font()
        fm = QFontMetrics(base_font)
        line_h = max(18, fm.height() + fm.descent())
        tab_min_h = max(32, line_h + 12)
        title_bar_h = tab_min_h + 4
        label_min_h = line_h + 6

        tab_qss = f"""
            ads--CDockAreaTitleBar {{
                min-height: {title_bar_h}px;
            }}
            ads--CDockAreaTabBar {{
                min-height: {tab_min_h}px;
            }}
            ads--CDockWidgetTab {{
                min-height: {tab_min_h}px;
                padding: 4px 10px 6px 10px;
            }}
            ads--CDockWidgetTab QLabel {{
                min-height: {label_min_h}px;
                padding-top: 2px;
                padding-bottom: 4px;
            }}
            QTabBar::tab {{
                min-height: {max(28, tab_min_h - 2)}px;
                padding: 5px 12px 7px 12px;
            }}
        """

        self.setStyleSheet(tab_qss)
        if hasattr(self, "dock_manager") and hasattr(self.dock_manager, "setStyleSheet"):
            try:
                self.dock_manager.setStyleSheet(tab_qss)
            except Exception:
                pass

        for dock in getattr(self, "docks", []):
            if hasattr(dock, "tabWidget"):
                tw = dock.tabWidget()
                if tw is not None and hasattr(tw, "setMinimumHeight"):
                    try:
                        tw.setMinimumHeight(tab_min_h)
                        if tw.layout() is not None:
                            tw.layout().setContentsMargins(6, 3, 6, 5)
                    except Exception:
                        pass


def apply_desktop_app_font(
        qt_app: QApplication, font_path: str | Path | None, font_size: int = 11, zoom_percent: int = 100
) -> bool:
    effective_pt = max(7, min(36, int(round(font_size * (zoom_percent / 100.0)))))
    if not font_path:
        f = QFont(qt_app.font())
        f.setPointSize(effective_pt)
        qt_app.setFont(f)
        return False

    path = Path(font_path)
    if not path.exists():
        return False

    font_id = QFontDatabase.addApplicationFont(str(path))
    if font_id == -1:
        return False

    families = QFontDatabase.applicationFontFamilies(font_id)
    if not families:
        return False

    qt_app.setFont(QFont(families[0], effective_pt))
    return True


def run_desktop_app(font_path=None, app_data_root=None, assets_root=None):
    app = QApplication.instance() or QApplication(sys.argv)

    try:
        backend = ConlangBackend(app_data_root=app_data_root, assets_root=assets_root, app_font_path=font_path)
    except OSError:
        sys.exit(1)

    resolved_font = Path(font_path) if font_path else backend.projects.get_app_font_path()
    backend.app_font_path = resolved_font
    apply_desktop_app_font(
        app, resolved_font, font_size=backend.projects.get_ui_font_size(), zoom_percent=backend.projects.get_ui_zoom()
    )

    main_window = ConlangDictionaryApp(font_path=resolved_font, backend=backend)
    main_window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run_desktop_app()
