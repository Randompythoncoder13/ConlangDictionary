import random
from pathlib import Path


def _clean_tsv_cell(value: str) -> str:
    return (value or "").replace("\t", " ").replace("\r\n", " ").replace("\n", " ").strip()


def build_flashcard_deck(
        entries: list[dict], pos_filter: set[str] | list[str] | None = None,
        tag_filters: set[str] | list[str] | None = None, direction: str = "conlang_to_en", shuffle: bool = False,
) -> list[dict]:
    filtered = list(entries)

    if pos_filter:
        selected_pos = set(pos_filter)
        filtered = [e for e in filtered if any(p in selected_pos for p in e.get("pos", []))]

    if tag_filters:
        selected_tags = set(tag_filters)
        filtered = [e for e in filtered if selected_tags.issubset(set(e.get("tags", [])))]

    cards: list[dict] = []

    for entry in filtered:
        card_dir = direction
        if direction == "mixed":
            card_dir = random.choice(("conlang_to_en", "en_to_conlang"))

        conlang = entry.get("conlang", "")
        english = ", ".join(entry.get("english", []))
        ipa = entry.get("ipa", "")
        syllable = entry.get("syllable", "")
        pos = ", ".join(entry.get("pos", []))
        description = entry.get("description", "")
        tags = list(entry.get("tags", []))
        custom_fields = dict(entry.get("custom_fields") or {})

        if card_dir == "en_to_conlang":
            front = english
            back = conlang
            front_is_conlang = False
        else:
            front = conlang
            back = english
            front_is_conlang = True

        cards.append(
            {
                "id": entry.get("id", ""),
                "front": front,
                "back": back,
                "front_is_conlang": front_is_conlang,
                "conlang": conlang,
                "english": english,
                "ipa": ipa,
                "syllable": syllable,
                "pos": pos,
                "description": description,
                "tags": tags,
                "custom_fields": custom_fields,
            }
        )

    if shuffle:
        random.shuffle(cards)

    return cards


def export_flashcards_tsv(
        entries: list[dict], file_path: str | Path, include_header: bool = True,
        custom_field_names: list[str] | None = None,
) -> Path:
    out_path = Path(file_path)

    if custom_field_names is None:
        cf_cols = sorted(
            {
                k
                for e in entries
                for k, v in (e.get("custom_fields") or {}).items()
                if k and str(v).strip()
            },
            key=str.lower,
        )
    else:
        cf_cols = list(custom_field_names)

    headers = ["Conlang", "English", "IPA", "Part of Speech", "Syllabication", "Description", "Tags"] + cf_cols
    lines: list[str] = []

    if include_header:
        lines.append("\t".join(_clean_tsv_cell(h) for h in headers))

    for entry in entries:
        cf = entry.get("custom_fields") or {}
        row = [
                  entry.get("conlang", ""), ", ".join(entry.get("english", [])),
                  f"/{entry['ipa']}/" if entry.get("ipa") else "", ", ".join(entry.get("pos", [])),
                  entry.get("syllable", ""), entry.get("description", ""),
                  " ".join(t.replace(" ", "_") for t in entry.get("tags", [])),
        ] + [str(cf.get(col, "")) for col in cf_cols]

        lines.append("\t".join(_clean_tsv_cell(cell) for cell in row))

    out_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    return out_path
