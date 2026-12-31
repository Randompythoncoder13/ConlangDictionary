# Conlang Dictionary App
A desktop application built with Python and PySide6 designed to help you create, manage, evolve, translate, and document your constructed language (conlang).

---

### Features
This application provides a large suite of tools for conlang development, organized into dockable, rearrangeable workspace panels:

1. **Dictionary Tab**
   + Word Management: Add, edit, duplicate, and delete words (`Ctrl+N`, `Ctrl+E`, `Delete`), plus Quick Jump (`Ctrl+P`) and a Core Vocabulary Checklist (Swadesh 100 / Leipzig-Jakarta 100, `Ctrl+Shift+S`).
   + Rich Word Entries: Each entry includes:
     + Conlang word & custom script rendering
     + One or more English translations (comma-separated)
     + Syllabication
     + IPA Pronunciation (with one-click auto-fill from your Custom Alphabet)
     + Multi-select Parts of Speech (customizable)
     + Description / definition field
     + Tags (customizable, with quick tag picker)
     + Custom Fields: Define project-level custom fields (free text or dropdown choices). Custom fields appear in word details, search, CSV/Reference/Flashcard exports & imports, and Morphology rule filters.
   + Etymology & Lexical Relations: Link Root and Derived words with a recursive Etymology Tree viewer, plus Synonyms and Antonyms (double-click any linked word to jump straight to it).
   + Search, Health Filters, and Bulk Actions: Search across All Fields, Conlang, English, IPA, or Description with optional Regex matching. Filter by POS, multi-tag match, or Lexicon Health (Missing IPA, Missing Syllabication, Missing Description, Homonyms). Apply Bulk Actions (Add/Remove Tag, Add POS, Generate IPA, Delete) to multi-selected rows.

2. **Morphology & Paradigms Tab**
   + Affixation Rules: Define Prefix, Suffix, Infix, Circumfix, and Stem Replacement rules with gloss tags, stem stripping, POS filters, Custom Field filters, phonological stem conditions, and starter templates.
   + Rule Execution Order & In Series / In Parallel Toggle: Reorder rules top-to-bottom via drag-and-drop or `▲`/`▼` buttons, and toggle each rule between:
     + In Series: Modifies the word immediately and passes the updated word to later rules.
     + In Parallel: Evaluates against the unedited stem and queues its modification to apply in sequence once all rules finish or an In Series rule is reached.
   + Live Inflection Sandbox: Test stems and gloss tags live with an applied rule trace.
   + Paradigms & Automatic Notes Table Generation: Build 2D paradigms and generate them directly into the Notes page's Grammar Tables and chapters (`{{table:...}}`).

3. **Translate Tab**
   + Bidirectional Translation: Translate English → Conlang or Conlang → English using your Dictionary and Morphology rules, with configurable Word Order (`SVO`, `SOV`, `VSO`, `VOS`, `OVS`, `OSV`) and Adjective Order (`ADJ-N`, `N-ADJ`).
   + Smart Morphology & Glossing: Detects natural English inflections (plurals, irregulars, possessives like `river's`/`rivers'`, progressive/perfect auxiliaries like *"we were standing"*, imperatives, 3rd-person noun subjects, and subject lookahead), plus explicit dot-tags like `dog.PL` or `walk.PST.1SG`. Unrecognized words appear in brackets like `[[this]]`.
   + Pass-Through Names: Keep proper names and loanwords untranslated without brackets via inline `{Alice}`, `{New York}`, or `@Alice` (still supporting inflection like `{Alice}'s`), automatic pass-through for mid-sentence proper names, or a saved project pass-through list.
   + Capitalization Rules: Configure per-language capitalization (standard rule-based, unicameral all-lowercase, all-uppercase, title case, sentence start, POS/Tag/Custom Field rules, and whole-digraph capitalization).
   + Mini-Tabbed Output & Export to Notes: Switch cleanly between Translation, IPA, Morphemes, Gloss, and Breakdown, and export directly to any Notes chapter as either a Conlang Text Block or an Interlinear Gloss.

4. **Word Generator Tab**
   + Kozuka-Based: Uses logic inspired by the [Kozuka](https://kozuka.kmwc.org/) word generator with one-click phoneme import from your Custom Alphabet, dictionary duplicate filtering, live IPA preview, and custom font support.
   + Presets & Batch Add: Save/load/delete named presets, double-click any word to add it, or batch-add selected words.

5. **Sound Changes (SCA) Tab**
   + Diachronic Phonology: Define uppercase phoneme classes (`V = a e i o u`) and ordered sound change rules (`A > B / L _ R ! Exc`, `#` word boundaries, `0`/`∅` insertion/deletion), with starter examples and saved project presets.
   + Sandbox & Lexicon Evolution: Test words with step-by-step derivations, preview changes across your entire dictionary, apply in-place, or batch-create evolved words linked as etymological derivatives.

6. **Notes Tab**
   + Chapters & ConlangMark: Multi-chapter Markdown editor with linguistic macros (`{{f:...}}`, `{{ipa:...}}`, `{{sc:...}}`, `{{rule:...}}`, `{{w:word}}`, `{{table:Name}}`), auto-aligned `::: gloss` blocks, callouts (`note`, `example`, `rule`, `warning`), Find & Replace (`Ctrl+F` / `Ctrl+H`), Write / Split / Read views, image embedding & clipboard paste, IPA picker, chapter HTML/Markdown/PDF export, and autosave.
   + Grammar Tables: Create, rename, duplicate, and manage tables (with custom row/column headers, custom font toggle, CSV/Markdown export, CSV import, and chapter embedding).

7. **Alphabet Tab**
   + Letters & Digraphs: Define single letters or multigraphs with IPA mappings, audio playback, a live Orthography → IPA tester, and a default Latin starter (`a–z`).
   + Full Drag-and-Drop & Letter Stacking: Drag cards onto left/right edges to reorder your custom alphabetical sorting, or drop cards onto the center of another card to stack equivalent letters (e.g., `o` at the bottom and `ö` at the top so words sort `block`, `blöck`, `blot`—stack position only breaks ties on otherwise identical words). Cards can be reordered inside a stack or unstacked freely.
   + Populate IPA: Auto-fill blank IPA fields (or regenerate all IPA) across your dictionary using your alphabet rules.

8. **Flashcards Tab**
   + Interactive Practice: Study your vocabulary with clickable flip cards (`Space` to flip, arrows to navigate, `1` Still Learning, `2` Known), Conlang → English / English → Conlang / Mixed modes, POS & Tag filters, IPA & custom font toggles, and Practice Missed Only.
   + Anki-Compatible `.tsv` Export: Export your deck (including IPA, POS, syllabication, description, tags, and custom fields) to a `.tsv` file.

9. **IPA Chart Tab**
   + Interactive Charts: Pulmonic Consonants, Non-Pulmonic Consonants, Vowels, and Other symbols with click-to-copy, an IPA Scratchpad, audio playback, and Highlight Project Phonemes.

10. **Statistics Tab**
    + Lexicon Analytics: Total, root, derived, and terminal word counts, average word length, IPA/syllabication/description coverage, clickable Lexicon Health checks, POS, tag, grapheme frequency, and word-length visualizations, and Markdown/text stats export.

11. **How To / Help Tab**
    + Built-in Guide: Searchable manual and keyboard shortcut reference.

---

### Menus & Workspace
+ **File Menu:** Multi-project switching and Recent Projects, Fork Project, Rename/Delete project, GitHub Cross-Device Sync (`Ctrl+Shift+G`), CSV Import & Export, Flashcards `.tsv` Export, Full Language Reference Export (standalone HTML book or Markdown), and ZIP project backup Import/Export.
+ **Edit Menu:** Undo / Redo (`Ctrl+Z` / `Ctrl+Y` / `Ctrl+Shift+Z`) across Dictionary, Alphabet, Notes/Tables, and Morphology edits.
+ **Settings Menu:** Light / Dark Mode (`Ctrl+Shift+T`), App UI Font manager, UI Zoom & Font Size (`Ctrl++`, `Ctrl+-`, `Ctrl+0`), and Auto-Open Last Project on Startup.
+ **Project Menu:** Manage Custom Word Fields, Capitalization Rules, Custom Conlang Font (`.ttf`/`.otf`), Manage Images, and GitHub Sync.
+ **Panels Menu:** Toggle any dock panel, drag tabs to split side-by-side or float into separate windows (layout saves automatically), or Reset Panel Layout.
+ **Support & Feedback Menu:**
  + Request a Feature: [Google Form](https://forms.gle/Tbcp4ZTEdrRSxUwF9)
  + Report a Bug: [Google Form](https://forms.gle/VxbFc5RZt55Q69a36)
  + Support Project on Ko-Fi: [Ko-Fi Link](https://ko-fi.com/mastercheese129)

---

### How to Run

#### Prerequisites
+ [Python 3](https://www.python.org/)
+ [PySide6](https://github.com/pyside/pyside-setup): GUI framework (including QtWebEngine for Notes preview).
+ [PySide6-QtAds](https://pypi.org/project/PySide6-QtAds/): Advanced docking panels.
+ [Pyperclip](https://pypi.org/project/pyperclip/): Clipboard integration.
+ [Playsound3](https://pypi.org/project/playsound3/): IPA audio playback.
+ [PyQTDarkTheme-Fork](https://pypi.org/project/PyQtDarkTheme-fork/): Light & dark themes.
+ [Markdown](https://pypi.org/project/Markdown/): Markdown rendering for Notes & Language Reference exports.
+ [lemminflect](https://pypi.org/project/lemminflect/): Automatically detected by the Translator for expanded English irregular lemmatization.

Install dependencies using pip:
```bash
pip install PySide6 PySide6-QtAds pyperclip playsound3 pyqtdarktheme-fork markdown lemminflect
```

#### Directory Structure
```text
/ConlangDictionary
|-- main.py
|-- requirements.txt
|-- /src
|   |-- /backend
|   |   |-- alphabet_service.py
|   |   |-- app_backend.py
|   |   |-- database.py
|   |   |-- dictionary_service.py
|   |   |-- file_utils.py
|   |   |-- flashcard_service.py
|   |   |-- grammar_service.py
|   |   |-- help_content.py
|   |   |-- ipa_data.py
|   |   |-- markup.py
|   |   |-- morphology_service.py
|   |   |-- project_manager.py
|   |   |-- sound_change_service.py
|   |   |-- stats_service.py
|   |   |-- swadesh_data.py
|   |   |-- sync_service.py
|   |   |-- translator_service.py
|   |   |-- undo_manager.py
|   |   |-- word_generator.py
|   |-- /frontend
|   |   |-- /desktop
|   |   |   |-- app.py
|   |   |   |-- custom_widgets.py
|   |   |   |-- dialogs.py
|   |   |   |-- font_utils.py
|   |   |   |-- wizards.py
|   |   |   |-- /tabs
|   |   |       |-- alphabet_tab.py
|   |   |       |-- dictionary_tab.py
|   |   |       |-- flashcards_tab.py
|   |   |       |-- help_tab.py
|   |   |       |-- ipa_tab.py
|   |   |       |-- morphology_tab.py
|   |   |       |-- notes_tab.py
|   |   |       |-- sca_tab.py
|   |   |       |-- stats_tab.py
|   |   |       |-- translation_tab.py
|   |   |       |-- word_gen_tab.py
|   |   |-- /mobile
|   |-- /tests
|       |-- test_backend.py
|       |-- test_desktop.py
|-- /assets
    |-- logo.png
    |-- /font
    |-- /ipa_sounds
    |-- /imported_images
```

#### Running the Application
```bash
python main.py
```

---

### Data Storage & GitHub Cross-Device Sync
Your conlang projects are stored locally in your user application data directory:
+ **Windows:** `C:\Users\<YourUser>\AppData\Local\ConlangDictionary`
+ **macOS:** `/Users/<YourUser>/Library/Application Support/ConlangDictionary`
+ **Linux:** `/home/<YourUser>/.local/share/ConlangDictionary`

Each project is stored in its own subfolder:
+ `project.db`: Local SQLite database for dictionary entries, custom fields, tags, parts of speech, grammar chapters/tables, and word generator presets. (Legacy JSON projects are automatically backed up and migrated upon opening.)
+ `alphabet.json`, `sound_changes.json`, `morphology.json`: Project alphabet stacks, sound change presets, morphology rules/paradigms, capitalization rules, and pass-through names.
+ `manifest.json`: Automatically created when opening a project to track a revision UUID and file hashes for cross-device sync.
+ Manual GitHub Sync: Configure a GitHub repository (`owner/repo`, branch) and Personal Access Token under File → GitHub Cross-Device Sync (`Ctrl+Shift+G`). Syncing is completely manual. Pushing splits `project.db` into clean JSON files bundled with the project JSONs and `manifest.json`. Pulling checks the remote UUID, downloads a summary, and asks for your confirmation before updating local project data.

---

### AI Usage Disclosure

For the purpose of transparency, I do want to state that generative AI is used in this project to an extent. That is not to say that this app is vibe coded. It is not at all. AI is used for basic prototypes, tracking down bugs, and complex refactoring that would take me ages but that AI can accomplish very quickly. I do not use any agentic environments. As much of the code as I can is manually reviewed by me and most generated code goes through multiple stages of manual edits to tweak things to just the way I want it. If this is still an issue for you, please keep in mind that I'm one guy building this for fun more than anything. AI is a tool to be used but to augment the development process not replace the human element.
