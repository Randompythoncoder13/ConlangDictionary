"""Shared help text, ConlangMark syntax reference, and support links."""

SUPPORT_LINKS = {
    "feature_request": "https://forms.gle/y6wGKhbLVQ2SP1Bo6",
    "bug_report": "https://forms.gle/sepe4PwjWyoKszB66",
    "kofi": "https://ko-fi.com/mastercheese129",
    "kozuka_help": "https://kozuka.kmwc.org/help.html",
}

HELP_TEXT = """Welcome to Conlang Dictionary!

This application helps you create, manage, and explore your constructed language. Here's a quick guide to its features.


== Menu Bar ==

* File:
    - Open/New Project: Open or create a new conlang project.
    - Rename Project: Renames the current conlang project.
    - Delete Project: Deletes the current conlang project.
    - Export as CSV: Exports just the dictionary as a CSV file.
    - Export as ZIP: Exports all the project's save files in a .zip to move projects to other computers.
    - Import as ZIP: Opens an exported .zip file and makes a new project, automatically populating it with the data contained in the .zip file.

* Settings:
    - Dark Mode: Sets the program to dark mode and saves this setting.
    - Light Mode: Sets the program to light mode and saves this setting.

* Project:
    - Import Font: Imports a custom .ttf or .otf font file to display your conlang words in the application.

* Support & Feedback:
    - Request a Feature: Link to a Google Form where you can request a new feature.
    - Report a Bug: Link to a Google Form where you can report a bug.
    - Support Project on Ko-Fi: Give a small donation to the project.


== Dictionary Tab ==

* Search & Filter:
    - Search Term: Type to search in either the Conlang or English words.
    - Filter by Part of Speech: Select a Part of Speech to see only words of that type.
    - Filter by Tags: Select one or more tags to find words that have ALL of those tags.
    - Manage Tags: Add or remove tags from the global list. This does not remove tags from words that already use them.
    - Clear Filters: Resets all search and filter fields.

* Word List: This is the main list of your words.
    - Double-click (or select and click "Edit Selected") to edit a word.
    - Single-click to select a word and view its details below.
    - Delete Selected: Permanently deletes the selected word.
    - Add Word: Adds a new word. "Conlang Word", "English Translation", and "Part of Speech" are required.
    - Manage Parts of Speech: Add or remove parts of speech to fit the needs of your conlang.
    - Toggle Custom Font: Turns your imported custom font on or off for the word list and details.

* Description Tab: Shows the definition, syllabication, and IPA pronunciation for the selected word.

* Etymology Tab: Tracks word origins.
    - Root Words (comes from): Words that this word comes from.
    - Derived Words (leads to): Words that come from this word.
    - Double-click a word in the lists to jump to it in the main dictionary.

* Lexical Relations Tab: Tracks related words.
    - Synonyms: Words with similar meanings.
    - Antonyms: Words with opposite meanings.
    - Double-click a word in the lists to jump to it in the main dictionary.


== Word Generator Tab ==

* Generate Random Words:
    - This generator is based on a site called Kozuka (creator: https://github.com/auctumnus). It follows the same rules and they already made a very good page explaining them so view rules here: https://kozuka.kmwc.org/help.html
    - Using Output: Double-click on one of the generated words to automatically open the Add Word window with it autofilled.
    - Managing Patterns: Use "+ Add pattern" and "- Remove" to add or remove pattern rules dynamically. You can also specify the "Number of words" to generate.
    - Save/Load/Delete Pattern: Save your generator configurations (main pattern and rules) as presets to easily reuse them later, load existing ones, or delete presets you no longer need.


== Grammar Appendix / Notes Tab ==

This tab is for your language's documentation.

* Chapters (Grammar Rules):
    - Create multiple separate chapters for your grammar notes using the "Add", "Rename", and "Delete" buttons.
    - Use the text editor toolbar to format headings, bold/italic text, lists, and more.
    - Insert IPA characters via a popup picker, insert images, and use the Gloss Builder.
    - Chapters autosave automatically after you stop typing, but you can also click the "Save Chapter Now" button.


* Grammar Tables: A place to store multiple, separate tables.
    - Create Table: Prompts you for a name and size and creates a new, blank table.
    - Delete Table: Deletes the selected table.
    - Add/Remove Row/Column: Use the editor buttons to resize the table. Double-click headers to edit them.
    - Import/Export: Export tables as CSV or Markdown (.md), or import existing CSV data into a table.
    - Embed in Chapters: Click "Insert into Chapter" to embed a selected table into your current chapter text (using a macro like `{{table:name}}`).
    - Tables automatically save as you edit them, but you can also click "Save Current Table".


== Custom Alphabet Tab ==

This tab allows you to define the specific letters of your conlang, set their default pronunciations, and establish your language's unique alphabetical sorting order.

* Adding Letters:
    - Use the "Letter" field to input a single character for your alphabet. You cannot add duplicate letters.
    - Use the "IPA" field to enter the default pronunciation for that letter.
    - Click "Add to Alphabet" to create a new letter block.

* Managing Your Alphabet:
    - Custom Sorting: The left-to-right sequence of your letter blocks directly controls how words are sorted alphabetically in the Dictionary Tab.
    - Moving Blocks: Use the left (◀) and right (▶) arrow buttons at the bottom of each block to change their order.
    - Editing Blocks: You can edit an existing letter block to change its assigned letter or IPA symbol.
    - Deleting Blocks: Click the red "✕" in the top-right corner of a block to remove it from your alphabet.

* Populating IPA:
    - Click the "Populate Empty IPA Fields" button to automatically generate pronunciations for your dictionary words based on the letter-to-IPA mapping you defined in this tab.
    - This tool will only fill in blank IPA fields. Any pronunciations you have manually entered in your dictionary will be completely safe and left as-is.

* Display Options:
    - Click "Toggle Custom Font" to switch the letter blocks between your default system font and your imported custom conlang font.


== IPA Chart Tab ==

* Interactive Tables: Displays Consonant, Non-Pulmonic Consonant, Vowel, and Other charts.
    - Click any IPA symbol to automatically copy it to your clipboard.
    - Click the play button next to a symbol to play its audio.


== Saving Your Data ==

* Database Storage: Your dictionary, tags, grammar rules, tables, and word generator presets are automatically managed and saved to a local SQLite database file named "project.db" within your project's folder. (Note: Old JSON projects are automatically migrated to this database upon opening if updating from an older version).
* Dictionary & Tags: Changes to your dictionary entries and tags are saved to the database immediately.
* Grammar: Chapters and tables are automatically saved shortly after you stop typing or modifying them. You can also use the manual save buttons."""

CONLANGMARK_SYNTAX_HELP_HTML = """
<h2 style="margin-bottom: 4px;">ConlangMark Reference Guide</h2>
<hr>
<p><b>Standard Markdown:</b> <code># H1</code>, <code>## H2</code>, <code>**bold**</code>,
<code>*italic*</code>, <code>- bullet list</code>, <code>&gt; blockquote</code></p>

<h3>Inline Linguistic Macros</h3>
<ul>
    <li><b>Conlang Script:</b> <code>{{f:text}}</code> — Renders text in your custom conlang font.</li>
    <li><b>IPA Transcription:</b> <code>{{ipa:/kaltxɪ/}}</code> — Styled phonetic badge with IPA font stack.</li>
    <li><b>Small Caps Tag:</b> <code>{{sc:erg}}</code> — Renders grammatical labels in small caps.</li>
    <li><b>Sound Change Rule:</b> <code>{{rule:a &gt; e / _ i}}</code> — Formats phonological shift rules.</li>
    <li><b>Dictionary Word Citation:</b> <code>{{w:kaltxì}}</code> — Embeds a live dictionary word with its IPA, POS, and English gloss.</li>
    <li><b>Embed Grammar Table:</b> <code>{{table:TableName}}</code> — Live-embeds a table from below.</li>
</ul>

<h3>Auto-Aligned Interlinear Glosses</h3>
<pre style="padding:8px; border-radius:4px;">::: gloss Example Clause
kaltxì ma frapo
kaltxì ma fra-po
hello VOC all-person
"Hello, everyone!"
:::</pre>
<p><i>Words align automatically column-by-column, and uppercase tags like <code>VOC</code>, <code>1SG</code>, or <code>NOM</code> render in small caps.</i></p>

<h3>Callout Boxes</h3>
<pre style="padding:8px; border-radius:4px;">::: note Historical Note
Final vowels were dropped in unstressed syllables.
:::</pre>
<p><i>Supported types: <code>::: note</code>, <code>::: example</code>, <code>::: rule</code>, <code>::: warning</code>.</i></p>
"""

DESKTOP_HELP_HTML = """
<h1>Conlang Dictionary — Desktop Guide</h1>
<p>Welcome to the desktop studio for creating, documenting, evolving, and analyzing your constructed language.</p>

<h2>Keyboard Shortcuts</h2>
<table>
  <tr><th>Shortcut</th><th>Action</th></tr>
  <tr><td><code>Ctrl+N</code></td><td>Add new word (in Dictionary)</td></tr>
  <tr><td><code>Ctrl+E</code> / <code>Enter</code></td><td>Edit selected word</td></tr>
  <tr><td><code>Delete</code> / <code>Backspace</code></td><td>Delete selected word(s)</td></tr>
  <tr><td><code>Ctrl+F</code></td><td>Focus Dictionary search or Find in Notes editor</td></tr>
  <tr><td><code>Ctrl+H</code></td><td>Find &amp; Replace in Notes editor</td></tr>
  <tr><td><code>Ctrl+P</code></td><td>Quick Jump to any word in the dictionary</td></tr>
  <tr><td><code>Ctrl+Shift+O</code></td><td>Open / Create Project</td></tr>
  <tr><td><code>Ctrl+Shift+T</code></td><td>Toggle Light / Dark theme</td></tr>
  <tr><td><code>Ctrl+Shift+S</code></td><td>Open Core Vocabulary Checklist (Swadesh / Leipzig-Jakarta)</td></tr>
  <tr><td><code>Ctrl+S</code></td><td>Save current Notes chapter immediately</td></tr>
  <tr><td><code>Ctrl+B</code> / <code>Ctrl+I</code> / <code>Ctrl+K</code></td><td>Bold / Italic / Conlang Script <code>{{f:...}}</code> in Notes</td></tr>
  <tr><td><code>Ctrl+Z</code> / <code>Ctrl+Y</code></td><td>Undo / Redo project edits (or text undo when typing in editors)</td></tr>
  <tr><td><code>Ctrl+Shift+G</code></td><td>Open GitHub Cross-Device Sync</td></tr>
  <tr><td><code>Ctrl++</code> / <code>Ctrl+-</code> / <code>Ctrl+0</code></td><td>Zoom UI In / Out / Reset (100%)</td></tr>
  <tr><td><code>Ctrl+Enter</code></td><td>Save Word inside Add/Edit Word dialog</td></tr>
</table>

<h2>Dictionary Panel &amp; Custom Fields</h2>
<ul>
  <li><b>Custom Word Fields:</b> Create custom fields (e.g., <i>Gender</i>, <i>Transitivity</i>, <i>Animacy</i>) either via <b>Manage Custom Fields</b> or on-the-fly inside the Add/Edit Word dialog. Custom fields appear in word details, CSV exports/imports, Flashcard TSV exports, Language Reference exports, and Morphology rule filters.</li>
  <li><b>Rich Search &amp; Filters:</b> Search across <i>All Fields</i>, <i>Conlang</i>, <i>English</i>, <i>IPA</i>, or <i>Description</i>, with optional Regular Expression (Regex) matching and Lexicon Health filters (Missing IPA, Missing Syllabication, Missing Description, Homonyms).</li>
  <li><b>Bulk Operations:</b> Select multiple rows (<code>Shift+Click</code> or <code>Ctrl+Click</code>) to Bulk Add/Remove Tags, Bulk Add POS, Populate IPA, or Bulk Delete.</li>
  <li><b>Context Menu:</b> Right-click any word to Edit, Duplicate, Copy Conlang/IPA/ConlangMark citation (<code>{{w:...}}</code> or <code>{{f:...}}</code>), add Etymology/Relations, or Delete.</li>
  <li><b>Etymology Tree &amp; Searchable Picker:</b> Browse full ancestor and descendant trees recursively and link related words using a live-filtered picker.</li>
  <li><b>Import / Export:</b> Import vocabulary from CSV (with duplicate skip/overwrite/homonym handling and custom field columns), export to CSV, export Anki-compatible Flashcard TSVs, or publish a complete standalone HTML or Markdown Language Reference.</li>
</ul>

<h2>Morphology &amp; Paradigms</h2>
<ul>
  <li>Define affixation rules (prefix, suffix, infix, circumfix, or stem replacement) tagged with gloss labels like <code>PL</code>, <code>PST</code>, <code>1SG</code>, or <code>ACC</code>, optionally filtered by Part of Speech, Custom Fields (e.g., <code>Gender=Feminine</code>), or phonological stem conditions (e.g., <code>ends_with:a,e,i,o,u</code>).</li>
  <li>Design 2D paradigms (e.g., Case &times; Number or Person &times; Tense) and click <b>Generate into Notes</b> to automatically populate a Grammar Table in Notes and embed <code>{{table:...}}</code> in a chapter.</li>
</ul>

<h2>Translator</h2>
<ul>
  <li>Bidirectional translation (<b>English &rarr; Conlang</b> and <b>Conlang &rarr; English</b>) powered by your Dictionary and Morphology rules, with configurable word order (<code>SVO</code>, <code>SOV</code>, <code>VSO</code>, etc.) and adjective order.</li>
  <li>Supports automatic English inflection detection (<code>dogs</code>, <code>walked</code>, <code>will run</code>) and explicit dot-tags (<code>dog.PL</code>, <code>walk.PST.1SG</code>). Unrecognized words appear in double brackets like <code>[[this]]</code>.</li>
  <li>Export any translation directly to a Notes chapter as either a <b>Conlang Text Block</b> or an <b>Interlinear Gloss</b>.</li>
</ul>

<h2>Flashcards &amp; TSV Export</h2>
<ul>
  <li>Practice vocabulary with interactive flip cards (<code>Space</code> to flip, <code>1</code> Still Learning, <code>2</code> Known, filter by POS/Tag, and practice missed cards).</li>
  <li>Export your deck as an Anki-compatible <code>.tsv</code> file from the Flashcards tab or <b>File &rarr; Export Flashcards as TSV...</b>.</li>
</ul>

<h2>Sound Change Applier (SCA)</h2>
<ul>
  <li>Define uppercase phoneme classes (e.g., <code>V = a e i o u</code>, <code>P = p t k</code>, <code>B = b d g</code>).</li>
  <li>Write ordered rules using <code>target &gt; replacement / left _ right</code> (with optional <code>! exception</code>, <code>#</code> word boundaries, and <code>0</code> / <code>∅</code> for deletion or insertion).</li>
  <li>Test words live with step-by-step derivations, preview changes across your entire dictionary, or batch-create evolved words as etymologically linked derivatives.</li>
</ul>

<h2>Word Generator</h2>
<ul>
  <li>Uses Kozuka syntax (<code>a/b</code> choices, <code>(opt)</code> optional, <code>[group]</code> grouping, <code>*weight</code>, <code>^filter</code>).</li>
  <li>Auto-fill phoneme rows from your Custom Alphabet, exclude words already in your dictionary, preview live IPA transcriptions, toggle your custom font, and batch-add selected words.</li>
</ul>

<h2>Notes &amp; Grammar Tables</h2>
<ul>
  <li>Write chapters in Markdown + ConlangMark (<code>{{f:...}}</code>, <code>{{ipa:...}}</code>, <code>{{sc:...}}</code>, <code>{{rule:...}}</code>, <code>{{w:word}}</code>, <code>{{table:Name}}</code>, <code>::: gloss</code>, and callout boxes) with smooth 300ms debounced HTML preview rendering.</li>
  <li>Use Find &amp; Replace (<code>Ctrl+F</code> / <code>Ctrl+H</code>), export chapters to HTML, Markdown, or PDF, and manage grammar tables with Rename, Duplicate, CSV/Markdown I/O, and custom font previews.</li>
</ul>

<h2>Alphabet (Drag &amp; Drop + Stacking), IPA Chart &amp; Analytics</h2>
<ul>
  <li><b>Alphabet:</b> Drag &amp; drop letter/digraph cards onto left/right edges to reorder, or onto the center of another card to <b>stack</b> them (e.g., <code>o</code> at bottom, <code>ö</code> at top). Stacked letters sort equally in the custom alphabet; position in the stack only breaks ties between otherwise identical words (<code>block</code>, <code>blöck</code>, <code>blot</code>).</li>
  <li><b>IPA Chart:</b> Click symbols to copy and append to the IPA Scratchpad, play audio, and toggle <i>Highlight Project Phonemes</i> to visualize your active phoneme inventory.</li>
  <li><b>Stats Dashboard:</b> Visual charts for POS, Grapheme Frequency, Word Lengths, Tags, and clickable Lexicon Health checks.</li>
</ul>

<h2>Forking, Manual GitHub Sync &amp; Workspace</h2>
<ul>
  <li><b>Fork Project:</b> Use <b>File &rarr; Fork Project...</b> to clone your active language into a fresh independent project.</li>
  <li><b>Manual GitHub Sync:</b> Open <b>File &rarr; GitHub Cross-Device Sync...</b> (<code>Ctrl+Shift+G</code>) to split your SQLite database into JSONs + a UUID <code>manifest.json</code>, manually push edits to a GitHub repository, check sync status, or pull updates from GitHub with confirmation.</li>
  <li><b>UI Zoom &amp; Font Size:</b> Adjust base UI font size and zoom scale in <b>Settings &rarr; UI Zoom &amp; Font Size...</b> or with <code>Ctrl++</code> / <code>Ctrl+-</code> / <code>Ctrl+0</code>.</li>
  <li><b>Workspace &amp; Docking:</b> Drag any panel tab to split side-by-side or float into separate windows — your layout and window geometry save automatically between sessions. Use <b>Panels &rarr; Reset Panel Layout</b> anytime.</li>
</ul>
"""
