"""Pure-Python ConlangMark renderer (Markdown + linguistic macros, glosses, callouts, tables)."""

import base64
import html
import os
import re
from pathlib import Path

try:
    import markdown as _python_markdown
except ImportError:
    _python_markdown = None

try:
    from markdown_it import MarkdownIt as _MarkdownIt
except ImportError:
    _MarkdownIt = None

TABLE_MACRO_RE = re.compile(r"\{\{table:([^}]+)\}\}")
FONT_MACRO_RE = re.compile(r"\{\{f:([^}]+)\}\}")
IPA_MACRO_RE = re.compile(r"\{\{ipa:([^}]+)\}\}")
SC_MACRO_RE = re.compile(r"\{\{sc:([^}]+)\}\}")
RULE_MACRO_RE = re.compile(r"\{\{rule:([^}]+)\}\}")
WORD_MACRO_RE = re.compile(r"\{\{(?:w|word):([^}]+)\}\}")

GLOSS_BLOCK_RE = re.compile(r"^:::\s*gloss(?:\s+([^\n]*))?\n(.*?)\n^:::\s*$", re.MULTILINE | re.DOTALL)
CALLOUT_BLOCK_RE = re.compile(
    r"^:::\s*(note|example|rule|warning)(?:\s+([^\n]*))?\n(.*?)\n^:::\s*$",
    re.MULTILINE | re.DOTALL | re.IGNORECASE,
)
GRAMMAR_TAG_RE = re.compile(r"\b([123]?(?:SG|PL|DU)|[A-Z]{2,6})\b")

CALLOUT_DEFAULT_TITLES = {
    "note": "Note",
    "example": "Example",
    "rule": "Grammar / Sound Rule",
    "warning": "Irregularity / Exception",
}

CALLOUT_TEMPLATE_TITLES = {
    "note": "Usage Note",
    "example": "Corpus Example",
    "rule": "Phonological Shift",
    "warning": "Irregular Form",
}


def render_markdown_fragment(text: str) -> str:
    """Converts Markdown (with inline HTML preserved) to HTML using the best available engine."""
    if _python_markdown is not None:
        return _python_markdown.markdown(
            text,
            extensions=["tables", "sane_lists", "fenced_code", "nl2br"],
        )
    if _MarkdownIt is not None:
        md = _MarkdownIt("commonmark", {"html": True, "breaks": True}).enable("table")
        return md.render(text)
    # Minimal fallback if neither markdown package is installed
    paragraphs = [f"<p>{p.replace(chr(10), '<br>')}</p>" for p in text.split("\n\n") if p.strip()]
    return "\n".join(paragraphs)


def build_gloss_markdown(original: str, morphemes: str, gloss: str, translation: str) -> str:
    """Builds the inner lines for a Leipzig-style interlinear gloss block."""
    orig = (original or "").strip()
    morph = (morphemes or "").strip()
    gl = (gloss or "").strip()
    trans = (translation or "").strip()
    return f'{orig}\n{orig}\n{morph}\n{gl}\n"{trans}"'


def build_gloss_block_template() -> str:
    return (
        "\n::: gloss Example Clause\n"
        "word1 word2\n"
        "stem1-affix stem2\n"
        "1SG.NOM verb.PST\n"
        '"Free translation here."\n'
        ":::\n"
    )


def build_callout_template(kind: str) -> str:
    title = CALLOUT_TEMPLATE_TITLES.get(kind, "Note")
    return f"\n::: {kind} {title}\nWrite your {kind} details here...\n:::\n"


def expand_inline_macros(text: str) -> str:
    text = FONT_MACRO_RE.sub(
        lambda m: f'<span class="conlang-script">{html.escape(m.group(1))}</span>',
        text,
    )
    text = IPA_MACRO_RE.sub(
        lambda m: f'<span class="ipa-badge">{html.escape(m.group(1))}</span>',
        text,
    )
    text = SC_MACRO_RE.sub(
        lambda m: f'<span class="sc">{html.escape(m.group(1).lower())}</span>',
        text,
    )

    def _format_rule(match):
        raw = html.escape(match.group(1).strip())
        raw = raw.replace("-&gt;", "→").replace("&gt;", "→")
        return f'<span class="sound-rule">{raw}</span>'

    return RULE_MACRO_RE.sub(_format_rule, text)


def expand_gloss_blocks(text: str) -> str:
    """Transforms ::: gloss ... ::: blocks into aligned flexbox interlinear gloss cards."""

    def _format_gloss_tags(token: str) -> str:
        escaped = html.escape(token)
        return GRAMMAR_TAG_RE.sub(
            lambda m: f'<span class="sc">{m.group(1).lower()}</span>',
            escaped,
        )

    def _replace(match):
        title = (match.group(1) or "").strip()
        body = match.group(2).strip()
        raw_lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
        if not raw_lines:
            return ""

        translation = ""
        if len(raw_lines) >= 2 and (
            raw_lines[-1].startswith(('"', "'", "“", "‘"))
            or raw_lines[-1].endswith(('"', "'", "”", "’"))
        ):
            translation = raw_lines.pop()

        tokenized_rows = [ln.split() for ln in raw_lines]
        max_cols = max((len(r) for r in tokenized_rows), default=0)

        units_html = []
        for col_idx in range(max_cols):
            col_cells = []
            for row_idx, row_tokens in enumerate(tokenized_rows):
                tok = row_tokens[col_idx] if col_idx < len(row_tokens) else ""
                if row_idx == 0:
                    cell_txt = expand_inline_macros(tok)
                    col_cells.append(f'<span class="gloss-line-0">{cell_txt}</span>')
                elif row_idx == len(tokenized_rows) - 1:
                    col_cells.append(f'<span class="gloss-line-tags">{_format_gloss_tags(tok)}</span>')
                else:
                    col_cells.append(f'<span class="gloss-line-extra">{html.escape(tok)}</span>')

            units_html.append(f'<div class="gloss-unit">{"".join(col_cells)}</div>')

        title_html = f'<div class="gloss-title">{html.escape(title)}</div>' if title else ""
        trans_html = (
            f'<div class="gloss-translation">{html.escape(translation)}</div>' if translation else ""
        )

        return (
            f'\n<div class="gloss-card">'
            f"{title_html}"
            f'<div class="gloss-units">{"".join(units_html)}</div>'
            f"{trans_html}"
            f"</div>\n"
        )

    return GLOSS_BLOCK_RE.sub(_replace, text)


def expand_callout_blocks(text: str) -> str:
    def _replace(match):
        kind = match.group(1).lower()
        custom_title = (match.group(2) or "").strip()
        body_md = match.group(3).strip()

        header = html.escape(custom_title) if custom_title else CALLOUT_DEFAULT_TITLES.get(kind, "Note")
        inner_expanded = expand_inline_macros(body_md)
        inner_html = render_markdown_fragment(inner_expanded)
        return (
            f'\n<div class="callout callout-{kind}">'
            f'<div class="callout-header">{header}</div>'
            f'<div class="callout-body">{inner_html}</div>'
            f"</div>\n"
        )

    return CALLOUT_BLOCK_RE.sub(_replace, text)


def table_to_html(table: dict, name: str) -> str:
    col_headers = table.get("col_headers", [])
    row_headers = table.get("row_headers", [])
    data = table.get("data", [])

    ths = []
    if row_headers:
        ths.append('<th class="row-header"></th>')
    for ch in col_headers:
        ths.append(f"<th>{expand_inline_macros(html.escape(str(ch)))}</th>")

    rows_html = []
    for r_idx, row in enumerate(data):
        cells = []
        if row_headers:
            r_label = str(row_headers[r_idx]) if r_idx < len(row_headers) else ""
            cells.append(
                f'<th scope="row" class="row-header">{expand_inline_macros(html.escape(r_label))}</th>'
            )
        for cell in row:
            clean = str(cell).replace("\n", "<br>")
            cells.append(f"<td>{expand_inline_macros(clean)}</td>")
        rows_html.append(f'<tr>{"".join(cells)}</tr>')

    return (
        f'\n<div class="table-wrapper">'
        f'<div class="table-caption">{html.escape(name)}</div>'
        f"<table>"
        f'<thead><tr>{"".join(ths)}</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody>'
        f"</table>"
        f"</div>\n"
    )


def table_to_markdown(table: dict, name: str) -> str:
    """Exports a grammar table to Markdown table syntax."""
    col_headers = table.get("col_headers", [])
    row_headers = table.get("row_headers", [])
    data = table.get("data", [])

    header_row = ([""] + list(col_headers)) if row_headers else list(col_headers)
    lines = [f"### {name}", ""]
    lines.append("| " + " | ".join(header_row) + " |")
    lines.append("| " + " | ".join(["---"] * len(header_row)) + " |")

    for r_idx, row in enumerate(data):
        if row_headers:
            label = str(row_headers[r_idx]) if r_idx < len(row_headers) else ""
            row_label = [label]
        else:
            row_label = []

        clean_row = [str(c).replace("\n", " ") for c in row]
        lines.append("| " + " | ".join(row_label + clean_row) + " |")

    return "\n".join(lines) + "\n\n"


def expand_table_macros(text: str, tables: dict | None) -> str:
    tables_map = tables or {}

    def _replace(match):
        name = match.group(1).strip()
        table = tables_map.get(name)
        if not table:
            return f"*[Missing table: {html.escape(name)}]*"
        return table_to_html(table, name)

    return TABLE_MACRO_RE.sub(_replace, text)


def expand_word_macros(text: str, dictionary_entries: list[dict] | None) -> str:
    """Expands {{w:conlang_word}} / {{word:conlang_word}} into live inline lexicon citations."""
    if not text or "{{" not in text:
        return text

    lookup: dict[str, dict] = {}
    for entry in dictionary_entries or []:
        key = str(entry.get("conlang", "")).strip().lower()
        if key and key not in lookup:
            lookup[key] = entry

    def _replace(match):
        raw_word = match.group(1).strip()
        entry = lookup.get(raw_word.lower())
        if not entry:
            return f'<span class="dict-cite dict-cite-missing">{html.escape(raw_word)} (not in dictionary)</span>'

        conlang = html.escape(entry.get("conlang", raw_word))
        ipa = html.escape(entry.get("ipa", ""))
        gloss = html.escape(", ".join(entry.get("english", [])))
        pos = html.escape(", ".join(entry.get("pos", [])))

        parts = [f'<strong class="dict-cite-word">{conlang}</strong>']
        if ipa:
            parts.append(f'<span class="ipa-badge">/{ipa}/</span>')
        if pos:
            parts.append(f'<em class="dict-cite-pos">({pos})</em>')
        if gloss:
            parts.append(f'‘{gloss}’')
        return f'<span class="dict-cite">{" ".join(parts)}</span>'

    return WORD_MACRO_RE.sub(_replace, text)


def _build_font_face_css(font_path, family_name: str = "ConlangCustomFont") -> str:
    if not font_path:
        return ""
    path = Path(font_path)
    if not path.exists():
        return ""
    try:
        with open(path, "rb") as f:
            font_base64 = base64.b64encode(f.read()).decode("utf-8")
        suffix = path.suffix.lower()
        mime = "font/opentype" if suffix == ".otf" else "font/truetype"
        fmt = "opentype" if suffix == ".otf" else "truetype"
        return (
            f'@font-face {{\n'
            f'    font-family: "{family_name}";\n'
            f'    src: url(data:{mime};base64,{font_base64}) format("{fmt}");\n'
            f"}}\n"
        )
    except OSError:
        return ""


def render_document_html(
    markdown_text: str,
    tables: dict | None = None,
    is_dark_mode: bool = False,
    font_path: str | Path | None = None,
    dictionary_entries: list[dict] | None = None,
) -> str:
    """Renders ConlangMark source into a standalone themed HTML document."""
    processed = expand_gloss_blocks(markdown_text or "")
    processed = expand_callout_blocks(processed)
    processed = expand_table_macros(processed, tables)
    processed = expand_word_macros(processed, dictionary_entries)
    processed = expand_inline_macros(processed)
    body_html = render_markdown_fragment(processed)

    conlang_font_family = "ConlangCustomFont"
    font_face_css = _build_font_face_css(font_path, conlang_font_family)

    if is_dark_mode:
        bg_color = "#0d1117"
        surface_color = "#161b22"
        text_color = "#e6edf3"
        muted_color = "#8b949e"
        border_color = "#30363d"
        th_bg = "#21262d"
        row_th_bg = "#1b2028"
        accent_color = "#58a6ff"
        code_bg = "rgba(110,118,129,0.25)"
    else:
        bg_color = "#ffffff"
        surface_color = "#f6f8fa"
        text_color = "#1f2328"
        muted_color = "#57606a"
        border_color = "#d0d7de"
        th_bg = "#eaeef2"
        row_th_bg = "#f0f3f6"
        accent_color = "#0969da"
        code_bg = "#eff1f3"

    return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <style>
                {font_face_css}

                * {{ box-sizing: border-box; }}
                body {{
                    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Inter", sans-serif;
                    line-height: 1.7;
                    color: {text_color};
                    background-color: {bg_color};
                    padding: 20px 24px;
                    max-width: 880px;
                    margin: 0 auto;
                    font-size: 15px;
                }}
                h1, h2, h3, h4 {{
                    color: {text_color};
                    font-weight: 650;
                    line-height: 1.3;
                    margin-top: 1.5em;
                    margin-bottom: 0.5em;
                }}
                h1 {{
                    font-size: 1.85em;
                    padding-bottom: 0.3em;
                    border-bottom: 2px solid {border_color};
                    margin-top: 0.2em;
                }}
                h2 {{
                    font-size: 1.4em;
                    padding-bottom: 0.2em;
                    border-bottom: 1px solid {border_color};
                }}
                h3 {{ font-size: 1.15em; }}
                hr {{
                    border: none;
                    border-top: 1px solid {border_color};
                    margin: 24px 0;
                }}

                .conlang-script {{
                    font-family: "{conlang_font_family}", sans-serif;
                    font-size: 1.25em;
                    line-height: 1.2;
                    padding: 0 2px;
                }}
                .ipa-badge {{
                    font-family: "Charis SIL", "Doulos SIL", "Gentium Plus", "Noto Sans", "Segoe UI", sans-serif;
                    background-color: {code_bg};
                    padding: 1px 6px;
                    border-radius: 4px;
                    font-size: 0.95em;
                }}
                .sc {{
                    font-variant: small-caps;
                    font-size: 0.92em;
                    letter-spacing: 0.04em;
                    font-weight: 600;
                    color: {accent_color};
                }}
                .sound-rule {{
                    font-family: "Charis SIL", "Doulos SIL", "Gentium Plus", monospace;
                    background-color: {surface_color};
                    border: 1px solid {border_color};
                    padding: 2px 8px;
                    border-radius: 5px;
                    font-weight: 500;
                }}

                .gloss-card {{
                    background-color: {surface_color};
                    border: 1px solid {border_color};
                    border-left: 4px solid {accent_color};
                    border-radius: 6px;
                    padding: 12px 16px;
                    margin: 16px 0;
                    overflow-x: auto;
                }}
                .gloss-title {{
                    font-size: 0.8em;
                    text-transform: uppercase;
                    letter-spacing: 0.06em;
                    color: {muted_color};
                    margin-bottom: 6px;
                    font-weight: 600;
                }}
                .gloss-units {{
                    display: flex;
                    flex-wrap: wrap;
                    gap: 10px 22px;
                    margin-bottom: 6px;
                }}
                .gloss-unit {{
                    display: flex;
                    flex-direction: column;
                }}
                .gloss-line-0 {{
                    font-weight: 600;
                    font-style: italic;
                    color: {text_color};
                }}
                .gloss-line-extra {{
                    color: {text_color};
                }}
                .gloss-line-tags {{
                    font-size: 0.92em;
                    color: {muted_color};
                }}
                .gloss-translation {{
                    margin-top: 6px;
                    padding-top: 6px;
                    border-top: 1px dashed {border_color};
                    color: {text_color};
                }}

                .callout {{
                    background-color: {surface_color};
                    border: 1px solid {border_color};
                    border-left-width: 4px;
                    border-radius: 6px;
                    padding: 12px 16px;
                    margin: 16px 0;
                }}
                .callout-header {{
                    font-weight: 700;
                    font-size: 0.9em;
                    text-transform: uppercase;
                    letter-spacing: 0.04em;
                    margin-bottom: 6px;
                }}
                .callout-note {{ border-left-color: #3b82f6; }}
                .callout-note .callout-header {{ color: #3b82f6; }}
                .callout-example {{ border-left-color: #10b981; }}
                .callout-example .callout-header {{ color: #10b981; }}
                .callout-rule {{ border-left-color: #a855f7; }}
                .callout-rule .callout-header {{ color: #a855f7; }}
                .callout-warning {{ border-left-color: #f59e0b; }}
                .callout-warning .callout-header {{ color: #f59e0b; }}

                .table-wrapper {{
                    margin: 18px 0;
                    overflow-x: auto;
                    border: 1px solid {border_color};
                    border-radius: 6px;
                }}
                .table-caption {{
                    background-color: {th_bg};
                    padding: 8px 14px;
                    font-weight: 700;
                    font-size: 0.95em;
                    border-bottom: 1px solid {border_color};
                }}
                table {{
                    border-collapse: collapse;
                    width: 100%;
                    font-size: 0.94em;
                }}
                th, td {{
                    border: 1px solid {border_color};
                    padding: 8px 12px;
                    text-align: left;
                }}
                .table-wrapper table th, .table-wrapper table td {{
                    border-left: none;
                    border-right: 1px solid {border_color};
                    border-bottom: 1px solid {border_color};
                }}
                th {{
                    background-color: {th_bg};
                    font-weight: 600;
                }}
                th.row-header {{
                    background-color: {row_th_bg};
                    font-weight: 600;
                    width: 1%;
                    white-space: nowrap;
                }}
                tr:nth-child(even) td {{
                    background-color: {surface_color};
                }}

                img {{
                    max-width: 100%;
                    height: auto;
                    border-radius: 6px;
                    box-shadow: 0 4px 10px rgba(0,0,0,0.12);
                    margin: 10px 0;
                }}
                blockquote {{
                    margin: 0 0 16px 0;
                    padding: 8px 16px;
                    color: {muted_color};
                    border-left: 4px solid {border_color};
                    background: {surface_color};
                    border-radius: 0 6px 6px 0;
                }}
                code {{
                    background-color: {code_bg};
                    padding: 0.2em 0.4em;
                    border-radius: 4px;
                    font-family: "JetBrains Mono", "Consolas", monospace;
                    font-size: 0.9em;
                }}
                pre code {{
                    display: block;
                    padding: 12px;
                    overflow-x: auto;
                }}
                .dict-cite {{
                    display: inline-block;
                    background-color: {surface_color};
                    border: 1px solid {border_color};
                    border-radius: 5px;
                    padding: 1px 7px;
                    font-size: 0.94em;
                }}
                .dict-cite-word {{
                    color: {accent_color};
                }}
                .dict-cite-pos {{
                    color: {muted_color};
                    font-size: 0.9em;
                }}
                .dict-cite-missing {{
                    border-style: dashed;
                    color: {muted_color};
                }}
            </style>
        </head>
        <body>
            {body_html}
        </body>
        </html>
        """


def render_full_reference_markdown(
    project_name: str,
    alphabet_entries: list[dict],
    sections: list[dict],
    tables: dict,
    dictionary_entries: list[dict],
) -> str:
    """Exports an entire conlang project (Alphabet + Grammar + Dictionary) to Markdown."""
    lines = [f"# {project_name} — Complete Language Reference", ""]

    if alphabet_entries:
        lines.extend(["## Orthography & Alphabet", "", "| Letter | IPA |", "| --- | --- |"])
        for entry in alphabet_entries:
            letter = entry.get("letter", "")
            ipa = entry.get("ipa", "")
            lines.append(f"| `{letter}` | /{ipa}/ |")
        lines.append("")

    if sections:
        lines.extend(["## Grammar & Notes", ""])
        for sec in sections:
            title = sec.get("title", "Untitled")
            content = sec.get("content", "").strip()
            lines.append(f"### {title}")
            lines.append("")
            if content:
                lines.append(content)
                lines.append("")

    if tables:
        lines.extend(["## Grammar Tables", ""])
        for table_name in sorted(tables.keys()):
            lines.append(table_to_markdown(tables[table_name], table_name))

    lines.extend([f"## Dictionary ({len(dictionary_entries)} entries)", ""])
    if dictionary_entries:
        lines.extend(
            [
                "| Conlang | IPA | Syllabication | POS | English | Tags | Description |",
                "| --- | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for entry in dictionary_entries:
            conlang = str(entry.get("conlang", "")).replace("|", "\\|")
            ipa = f"/{entry['ipa']}/" if entry.get("ipa") else ""
            syl = str(entry.get("syllable", "")).replace("|", "\\|")
            pos = ", ".join(entry.get("pos", [])).replace("|", "\\|")
            eng = ", ".join(entry.get("english", [])).replace("|", "\\|")
            tags = ", ".join(entry.get("tags", [])).replace("|", "\\|")
            desc = str(entry.get("description", "")).replace("\n", " ").replace("|", "\\|")
            lines.append(f"| **{conlang}** | {ipa} | {syl} | {pos} | {eng} | {tags} | {desc} |")
        lines.append("")

    return "\n".join(lines)


def render_full_reference_html(
    project_name: str,
    alphabet_entries: list[dict],
    sections: list[dict],
    tables: dict,
    dictionary_entries: list[dict],
    is_dark_mode: bool = False,
    font_path: str | Path | None = None,
) -> str:
    """Exports an entire conlang project into a single standalone printable HTML reference book."""
    md_parts = [f"# {project_name} — Language Reference\n"]

    if alphabet_entries:
        md_parts.append("\n## Orthography & Alphabet\n\n| Grapheme | IPA |\n| --- | --- |")
        for item in alphabet_entries:
            letter = item.get("letter", "")
            ipa = item.get("ipa", "")
            md_parts.append(f"| {{{{f:{letter}}}}} (`{letter}`) | {{{{ipa:/{ipa}/}}}} |")

    if sections:
        md_parts.append("\n---\n\n## Grammar & Notes\n")
        for sec in sections:
            md_parts.append(f"\n### {sec.get('title', 'Untitled')}\n")
            if sec.get("content", "").strip():
                md_parts.append(sec["content"].strip())

    md_parts.append(f"\n---\n\n## Dictionary ({len(dictionary_entries)} entries)\n")
    if dictionary_entries:
        md_parts.append("| Word | IPA | POS | English | Description |\n| --- | --- | --- | --- | --- |")
        for entry in dictionary_entries:
            conlang = str(entry.get("conlang", "")).replace("|", "\\|")
            ipa = f"{{{{ipa:/{entry['ipa']}/}}}}" if entry.get("ipa") else ""
            pos = ", ".join(entry.get("pos", [])).replace("|", "\\|")
            eng = ", ".join(entry.get("english", [])).replace("|", "\\|")
            desc = str(entry.get("description", "")).replace("\n", " ").replace("|", "\\|")
            md_parts.append(f"| **{{{{f:{conlang}}}}}** (`{conlang}`) | {ipa} | {pos} | {eng} | {desc} |")

    combined_md = "\n".join(md_parts)
    return render_document_html(
        markdown_text=combined_md,
        tables=tables,
        is_dark_mode=is_dark_mode,
        font_path=font_path,
        dictionary_entries=dictionary_entries,
    )
