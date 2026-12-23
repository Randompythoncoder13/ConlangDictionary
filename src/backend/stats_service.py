"""UI-agnostic dictionary statistics computation and text/Markdown formatting."""

from collections import Counter


def compute_stats(
    dictionary: list[dict],
    word_classes: list[str],
    all_tags: list[str],
    alphabet_service=None,
    grammar_service=None,
) -> dict:
    """Computes structured dictionary statistics suitable for desktop analytics or mobile cards."""
    total_words = len(dictionary)
    parts_of_speech = {pos: 0 for pos in word_classes}
    tags = {tag: 0 for tag in all_tags}

    root_words = 0
    terminal_words = 0
    derived_words = 0
    with_ipa = 0
    with_syllable = 0
    with_description = 0
    total_chars = 0
    length_counter: Counter[int] = Counter()
    grapheme_counter: Counter[str] = Counter()
    spelling_counter: Counter[str] = Counter()

    for word in dictionary:
        conlang = (word.get("conlang") or "").strip()
        if conlang:
            clean_len = len(conlang.replace(" ", ""))
            total_chars += clean_len
            length_counter[clean_len] += 1
            spelling_counter[conlang.lower()] += 1

            if alphabet_service is not None and alphabet_service.entries:
                tokens = alphabet_service.tokenize_word(conlang)
            else:
                tokens = list(conlang.lower())
            for tok in tokens:
                if tok.strip() and not tok.isspace():
                    grapheme_counter[tok] += 1

        pos_field = word.get("pos", [])
        if isinstance(pos_field, str):
            pos_field = [pos_field]
        for part in pos_field:
            if part in parts_of_speech:
                parts_of_speech[part] += 1
            elif part:
                parts_of_speech[part] = parts_of_speech.get(part, 0) + 1

        for tag in word.get("tags", []):
            if tag in tags:
                tags[tag] += 1
            elif tag:
                tags[tag] = tags.get(tag, 0) + 1

        if not word.get("roots"):
            root_words += 1
        else:
            derived_words += 1

        if not word.get("derived"):
            terminal_words += 1

        if str(word.get("ipa") or "").strip():
            with_ipa += 1
        if str(word.get("syllable") or "").strip():
            with_syllable += 1
        if str(word.get("description") or "").strip():
            with_description += 1

    avg_word_length = round(total_chars / total_words, 2) if total_words else 0.0
    ipa_pct = round((with_ipa / total_words) * 100, 1) if total_words else 0.0
    syllable_pct = round((with_syllable / total_words) * 100, 1) if total_words else 0.0
    description_pct = round((with_description / total_words) * 100, 1) if total_words else 0.0

    homonym_groups = {w: c for w, c in sorted(spelling_counter.items()) if c > 1}
    unused_tags = sorted(tag for tag, count in tags.items() if count == 0)

    notes_chapters = 0
    notes_words = 0
    grammar_tables = 0
    if grammar_service is not None:
        sections = grammar_service.get_sections()
        notes_chapters = len(sections)
        for sec in sections:
            w_cnt, _ = grammar_service.count_words_and_chars(sec.get("content", ""))
            notes_words += w_cnt
        grammar_tables = len(grammar_service.list_tables())

    letter_frequencies = grapheme_counter.most_common(30)
    length_distribution = sorted(length_counter.items())

    return {
        "total_words": total_words,
        "root_words": root_words,
        "derived_words": derived_words,
        "terminal_words": terminal_words,
        "pos_counts": {k: v for k, v in sorted(parts_of_speech.items(), key=lambda kv: (-kv[1], kv[0])) if v > 0},
        "tag_counts": {k: v for k, v in sorted(tags.items()) if v > 0},
        "avg_word_length": avg_word_length,
        "ipa_coverage_count": with_ipa,
        "ipa_coverage_pct": ipa_pct,
        "syllable_coverage_count": with_syllable,
        "syllable_coverage_pct": syllable_pct,
        "description_coverage_count": with_description,
        "description_coverage_pct": description_pct,
        "missing_ipa_count": total_words - with_ipa,
        "missing_syllable_count": total_words - with_syllable,
        "missing_description_count": total_words - with_description,
        "homonym_groups": homonym_groups,
        "homonym_count": sum(homonym_groups.values()),
        "unused_tags": unused_tags,
        "letter_frequencies": letter_frequencies,
        "length_distribution": length_distribution,
        "notes_chapters": notes_chapters,
        "notes_words": notes_words,
        "grammar_tables": grammar_tables,
    }


def format_stats_text(stats: dict) -> str:
    """Formats structured statistics as plain text."""
    lines = [
        f"Total Words: {stats['total_words']}",
        f"Root Words: {stats['root_words']} (no roots)",
        f"Derived Words: {stats.get('derived_words', 0)}",
        f"Terminal Words: {stats['terminal_words']} (no derivatives)",
        f"Average Word Length: {stats.get('avg_word_length', 0.0)} chars",
        f"IPA Coverage: {stats.get('ipa_coverage_count', 0)}/{stats['total_words']} ({stats.get('ipa_coverage_pct', 0.0)}%)",
        f"Syllabication Coverage: {stats.get('syllable_coverage_count', 0)}/{stats['total_words']} ({stats.get('syllable_coverage_pct', 0.0)}%)",
        "\n== Parts of Speech ==",
    ]
    for pos, count in stats.get("pos_counts", {}).items():
        lines.append(f"{pos}: {count}")

    lines.append("\n== Tags ==")
    for tag, count in sorted(stats.get("tag_counts", {}).items()):
        lines.append(f"{tag}: {count}")

    if stats.get("letter_frequencies"):
        lines.append("\n== Top Letters / Graphemes ==")
        for letter, count in stats["letter_frequencies"][:15]:
            lines.append(f"{letter}: {count}")

    return "\n".join(lines)


def format_stats_markdown(stats: dict, project_name: str = "Conlang") -> str:
    """Formats structured statistics as a clean Markdown report."""
    lines = [
        f"# {project_name} — Lexicon Statistics",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Total Words | {stats['total_words']} |",
        f"| Root Words | {stats['root_words']} |",
        f"| Derived Words | {stats.get('derived_words', 0)} |",
        f"| Terminal Words | {stats['terminal_words']} |",
        f"| Average Word Length | {stats.get('avg_word_length', 0.0)} chars |",
        f"| IPA Coverage | {stats.get('ipa_coverage_pct', 0.0)}% ({stats.get('ipa_coverage_count', 0)}/{stats['total_words']}) |",
        f"| Syllabication Coverage | {stats.get('syllable_coverage_pct', 0.0)}% ({stats.get('syllable_coverage_count', 0)}/{stats['total_words']}) |",
        f"| Description Coverage | {stats.get('description_coverage_pct', 0.0)}% ({stats.get('description_coverage_count', 0)}/{stats['total_words']}) |",
        f"| Grammar Chapters | {stats.get('notes_chapters', 0)} ({stats.get('notes_words', 0):,} words) |",
        f"| Grammar Tables | {stats.get('grammar_tables', 0)} |",
        "",
    ]

    if stats.get("pos_counts"):
        lines.extend(["## Parts of Speech", "", "| Part of Speech | Count |", "| --- | --- |"])
        for pos, count in stats["pos_counts"].items():
            lines.append(f"| {pos} | {count} |")
        lines.append("")

    if stats.get("letter_frequencies"):
        lines.extend(["## Top Grapheme Frequencies", "", "| Grapheme | Occurrences |", "| --- | --- |"])
        for letter, count in stats["letter_frequencies"][:15]:
            lines.append(f"| `{letter}` | {count} |")
        lines.append("")

    return "\n".join(lines)
