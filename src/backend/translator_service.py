import re

from src.backend.morphology_service import normalize_capitalization_rules

try:
    import lemminflect as _lemminflect
except ImportError:
    _lemminflect = None

WORD_ORDERS = ("SVO", "SOV", "VSO", "VOS", "OVS", "OSV")
ADJ_ORDERS = ("ADJ-N", "N-ADJ")

CLAUSE_CONJUNCTIONS = {
    "when",
    "while",
    "where",
    "because",
    "since",
    "although",
    "though",
    "if",
    "unless",
    "until",
    "before",
    "after",
    "that",
    "and",
    "but",
    "or",
    "so",
    "yet",
    "as",
}

COMMON_PREPOSITIONS = {
    "in",
    "on",
    "at",
    "of",
    "with",
    "by",
    "for",
    "from",
    "to",
    "into",
    "onto",
    "through",
    "under",
    "over",
    "about",
    "between",
    "among",
    "near",
    "against",
    "around",
    "during",
    "without",
    "within",
    "toward",
    "towards",
    "upon",
    "across",
    "behind",
    "beyond",
    "beside",
}

POSSESSIVE_PRONOUN_FALLBACKS = {
    "my": "i",
    "your": "you",
    "his": "he",
    "her": "she",
    "its": "it",
    "our": "we",
    "their": "they",
}

IRREGULAR_ENGLISH = {
    "children": ("child", ["PL"]),
    "men": ("man", ["PL"]),
    "women": ("woman", ["PL"]),
    "people": ("person", ["PL"]),
    "mice": ("mouse", ["PL"]),
    "teeth": ("tooth", ["PL"]),
    "feet": ("foot", ["PL"]),
    "geese": ("goose", ["PL"]),
    "oxen": ("ox", ["PL"]),
    "wolves": ("wolf", ["PL"]),
    "leaves": ("leaf", ["PL"]),
    "knives": ("knife", ["PL"]),
    "lives": ("life", ["PL"]),
    "wives": ("wife", ["PL"]),
    "thieves": ("thief", ["PL"]),
    "halves": ("half", ["PL"]),
    "calves": ("calf", ["PL"]),
    "shelves": ("shelf", ["PL"]),
    "elves": ("elf", ["PL"]),
    "loaves": ("loaf", ["PL"]),
    "scarves": ("scarf", ["PL"]),
    "dice": ("die", ["PL"]),
    "lice": ("louse", ["PL"]),
    "cacti": ("cactus", ["PL"]),
    "fungi": ("fungus", ["PL"]),
    "nuclei": ("nucleus", ["PL"]),
    "radii": ("radius", ["PL"]),
    "phenomena": ("phenomenon", ["PL"]),
    "criteria": ("criterion", ["PL"]),
    # Copula & auxiliaries
    "am": ("be", ["PRS", "1SG"]),
    "is": ("be", ["PRS", "3SG"]),
    "are": ("be", ["PRS", "PL"]),
    "was": ("be", ["PST", "SG"]),
    "were": ("be", ["PST", "PL"]),
    "been": ("be", ["PTCP"]),
    "being": ("be", ["PROG"]),
    "had": ("have", ["PST"]),
    "has": ("have", ["PRS", "3SG"]),
    "did": ("do", ["PST"]),
    "does": ("do", ["PRS", "3SG"]),
    "done": ("do", ["PTCP"]),
    # Irregular verbs (past & past participle)
    "arose": ("arise", ["PST"]),
    "arisen": ("arise", ["PTCP"]),
    "awoke": ("awake", ["PST"]),
    "awoken": ("awake", ["PTCP"]),
    "bore": ("bear", ["PST"]),
    "borne": ("bear", ["PTCP"]),
    "born": ("bear", ["PTCP"]),
    "beaten": ("beat", ["PTCP"]),
    "became": ("become", ["PST"]),
    "began": ("begin", ["PST"]),
    "begun": ("begin", ["PTCP"]),
    "bent": ("bend", ["PST"]),
    "bound": ("bind", ["PST"]),
    "bit": ("bite", ["PST"]),
    "bitten": ("bite", ["PTCP"]),
    "bled": ("bleed", ["PST"]),
    "blew": ("blow", ["PST"]),
    "blown": ("blow", ["PTCP"]),
    "broke": ("break", ["PST"]),
    "broken": ("break", ["PTCP"]),
    "bred": ("breed", ["PST"]),
    "brought": ("bring", ["PST"]),
    "built": ("build", ["PST"]),
    "burnt": ("burn", ["PST"]),
    "bought": ("buy", ["PST"]),
    "caught": ("catch", ["PST"]),
    "chose": ("choose", ["PST"]),
    "chosen": ("choose", ["PTCP"]),
    "clung": ("cling", ["PST"]),
    "came": ("come", ["PST"]),
    "crept": ("creep", ["PST"]),
    "dealt": ("deal", ["PST"]),
    "dug": ("dig", ["PST"]),
    "drew": ("draw", ["PST"]),
    "drawn": ("draw", ["PTCP"]),
    "dreamt": ("dream", ["PST"]),
    "drank": ("drink", ["PST"]),
    "drunk": ("drink", ["PTCP"]),
    "drove": ("drive", ["PST"]),
    "driven": ("drive", ["PTCP"]),
    "ate": ("eat", ["PST"]),
    "eaten": ("eat", ["PTCP"]),
    "fell": ("fall", ["PST"]),
    "fallen": ("fall", ["PTCP"]),
    "fed": ("feed", ["PST"]),
    "felt": ("feel", ["PST"]),
    "fought": ("fight", ["PST"]),
    "found": ("find", ["PST"]),
    "fled": ("flee", ["PST"]),
    "flung": ("fling", ["PST"]),
    "flew": ("fly", ["PST"]),
    "flown": ("fly", ["PTCP"]),
    "forbade": ("forbid", ["PST"]),
    "forbidden": ("forbid", ["PTCP"]),
    "forgot": ("forget", ["PST"]),
    "forgotten": ("forget", ["PTCP"]),
    "forgave": ("forgive", ["PST"]),
    "forgiven": ("forgive", ["PTCP"]),
    "froze": ("freeze", ["PST"]),
    "frozen": ("freeze", ["PTCP"]),
    "got": ("get", ["PST"]),
    "gotten": ("get", ["PTCP"]),
    "gave": ("give", ["PST"]),
    "given": ("give", ["PTCP"]),
    "went": ("go", ["PST"]),
    "gone": ("go", ["PTCP"]),
    "grew": ("grow", ["PST"]),
    "grown": ("grow", ["PTCP"]),
    "hung": ("hang", ["PST"]),
    "heard": ("hear", ["PST"]),
    "hid": ("hide", ["PST"]),
    "hidden": ("hide", ["PTCP"]),
    "held": ("hold", ["PST"]),
    "kept": ("keep", ["PST"]),
    "knelt": ("kneel", ["PST"]),
    "knew": ("know", ["PST"]),
    "known": ("know", ["PTCP"]),
    "laid": ("lay", ["PST"]),
    "led": ("lead", ["PST"]),
    "leant": ("lean", ["PST"]),
    "leapt": ("leap", ["PST"]),
    "learnt": ("learn", ["PST"]),
    "left": ("leave", ["PST"]),
    "lent": ("lend", ["PST"]),
    "lay": ("lie", ["PST"]),
    "lain": ("lie", ["PTCP"]),
    "lit": ("light", ["PST"]),
    "lost": ("lose", ["PST"]),
    "made": ("make", ["PST"]),
    "meant": ("mean", ["PST"]),
    "met": ("meet", ["PST"]),
    "mistook": ("mistake", ["PST"]),
    "mistaken": ("mistake", ["PTCP"]),
    "overcame": ("overcome", ["PST"]),
    "paid": ("pay", ["PST"]),
    "ran": ("run", ["PST"]),
    "rang": ("ring", ["PST"]),
    "rung": ("ring", ["PTCP"]),
    "rose": ("rise", ["PST"]),
    "risen": ("rise", ["PTCP"]),
    "rode": ("ride", ["PST"]),
    "ridden": ("ride", ["PTCP"]),
    "said": ("say", ["PST"]),
    "saw": ("see", ["PST"]),
    "seen": ("see", ["PTCP"]),
    "sought": ("seek", ["PST"]),
    "sold": ("sell", ["PST"]),
    "sent": ("send", ["PST"]),
    "shook": ("shake", ["PST"]),
    "shaken": ("shake", ["PTCP"]),
    "shone": ("shine", ["PST"]),
    "shot": ("shoot", ["PST"]),
    "shown": ("show", ["PTCP"]),
    "shrank": ("shrink", ["PST"]),
    "shrunk": ("shrink", ["PTCP"]),
    "sang": ("sing", ["PST"]),
    "sung": ("sing", ["PTCP"]),
    "sank": ("sink", ["PST"]),
    "sunk": ("sink", ["PTCP"]),
    "sat": ("sit", ["PST"]),
    "slept": ("sleep", ["PST"]),
    "slid": ("slide", ["PST"]),
    "slung": ("sling", ["PST"]),
    "smelt": ("smell", ["PST"]),
    "spoke": ("speak", ["PST"]),
    "spoken": ("speak", ["PTCP"]),
    "sped": ("speed", ["PST"]),
    "spelt": ("spell", ["PST"]),
    "spent": ("spend", ["PST"]),
    "spilt": ("spill", ["PST"]),
    "spun": ("spin", ["PST"]),
    "spat": ("spit", ["PST"]),
    "spoilt": ("spoil", ["PST"]),
    "sprang": ("spring", ["PST"]),
    "sprung": ("spring", ["PTCP"]),
    "stood": ("stand", ["PST"]),
    "stole": ("steal", ["PST"]),
    "stolen": ("steal", ["PTCP"]),
    "stuck": ("stick", ["PST"]),
    "stung": ("sting", ["PST"]),
    "stank": ("stink", ["PST"]),
    "stunk": ("stink", ["PTCP"]),
    "strode": ("stride", ["PST"]),
    "struck": ("strike", ["PST"]),
    "strung": ("string", ["PST"]),
    "strove": ("strive", ["PST"]),
    "striven": ("strive", ["PTCP"]),
    "swore": ("swear", ["PST"]),
    "sworn": ("swear", ["PTCP"]),
    "swept": ("sweep", ["PST"]),
    "swam": ("swim", ["PST"]),
    "swum": ("swim", ["PTCP"]),
    "swung": ("swing", ["PST"]),
    "took": ("take", ["PST"]),
    "taken": ("take", ["PTCP"]),
    "taught": ("teach", ["PST"]),
    "tore": ("tear", ["PST"]),
    "torn": ("tear", ["PTCP"]),
    "told": ("tell", ["PST"]),
    "thought": ("think", ["PST"]),
    "threw": ("throw", ["PST"]),
    "thrown": ("throw", ["PTCP"]),
    "understood": ("understand", ["PST"]),
    "undertook": ("undertake", ["PST"]),
    "undertaken": ("undertake", ["PTCP"]),
    "woke": ("wake", ["PST"]),
    "woken": ("wake", ["PTCP"]),
    "wore": ("wear", ["PST"]),
    "worn": ("wear", ["PTCP"]),
    "wove": ("weave", ["PST"]),
    "woven": ("weave", ["PTCP"]),
    "wept": ("weep", ["PST"]),
    "won": ("win", ["PST"]),
    "wound": ("wind", ["PST"]),
    "withdrew": ("withdraw", ["PST"]),
    "withdrawn": ("withdraw", ["PTCP"]),
    "withstood": ("withstand", ["PST"]),
    "wrung": ("wring", ["PST"]),
    "wrote": ("write", ["PST"]),
    "written": ("write", ["PTCP"]),
    # Irregular comparatives / superlatives
    "better": ("good", ["COMP"]),
    "best": ("good", ["SUP"]),
    "worse": ("bad", ["COMP"]),
    "worst": ("bad", ["SUP"]),
    "farther": ("far", ["COMP"]),
    "farthest": ("far", ["SUP"]),
    "further": ("far", ["COMP"]),
    "furthest": ("far", ["SUP"]),
    "less": ("little", ["COMP"]),
    "least": ("little", ["SUP"]),
    "more": ("much", ["COMP"]),
    "most": ("much", ["SUP"]),
}

PRONOUN_PERSON_TAGS = {
    "i": "1SG",
    "me": "1SG",
    "you": "2SG",
    "he": "3SG",
    "him": "3SG",
    "she": "3SG",
    "her": "3SG",
    "it": "3SG",
    "we": "1PL",
    "us": "1PL",
    "they": "3PL",
    "them": "3PL",
    "what": "3SG",
    "who": "3SG",
    "whom": "3SG",
    "which": "3SG",
    "this": "3SG",
    "that": "3SG",
    "someone": "3SG",
    "somebody": "3SG",
    "something": "3SG",
    "everyone": "3SG",
    "everybody": "3SG",
    "everything": "3SG",
    "anyone": "3SG",
    "anybody": "3SG",
    "anything": "3SG",
    "nobody": "3SG",
    "nothing": "3SG",
    "these": "3PL",
    "those": "3PL",
    "both": "3PL",
}

NON_SUBJECT_FUNCTION_WORDS = {
    "the",
    "a",
    "an",
    "very",
    "just",
    "really",
    "always",
    "never",
    "also",
    "only",
    "even",
    "still",
    "not",
    "no",
    "up",
    "down",
    "again",
    "here",
    "there",
    "now",
    "then",
    "well",
    "so",
    "too",
    "quite",
    "almost",
}

CLAUSE_SPLIT_RE = re.compile(r"([!?;:\n]+|\.(?=\s|$))")
BRACE_TOKEN_RE = re.compile(r"\{[^}]+\}\S*|\S+")


def _tokenize_clause_preserving_braces(chunk: str) -> list[str]:
    return BRACE_TOKEN_RE.findall(chunk or "")


def has_lemminflect() -> bool:
    return _lemminflect is not None


def _normalize_english_gloss(text: str) -> str:
    s = (text or "").strip().lower()
    if s.startswith("to "):
        s = s[3:].strip()

    return s


def _build_english_index(entries: list[dict]) -> dict[str, list[dict]]:
    index: dict[str, list[dict]] = {}
    for entry in entries:
        for eng in entry.get("english", []):
            raw = (eng or "").strip().lower()
            if not raw:
                continue
            index.setdefault(raw, []).append(entry)
            norm = _normalize_english_gloss(raw)
            if norm and norm != raw:
                index.setdefault(norm, []).append(entry)

    return index


def _lemminflect_candidates(word: str) -> list[tuple[str, list[str], str | None]]:
    if _lemminflect is None:
        return []

    low = word.lower()
    out: list[tuple[str, list[str], str | None]] = []
    seen: set[tuple[str, tuple[str, ...]]] = set()

    try:
        all_lemmas = _lemminflect.getAllLemmas(low)
    except Exception:
        return []

    for upos, lemmas in all_lemmas.items():
        for lemma in lemmas:
            lem_low = lemma.lower()
            if lem_low == low:
                continue
            tags: list[str] = []
            pref_pos: str | None = None
            if upos == "NOUN":
                pref_pos = "Noun"
                tags = ["PL"]
            elif upos == "VERB":
                pref_pos = "Verb"
                if low.endswith("ing"):
                    tags = ["PROG"]
                elif low.endswith("s"):
                    tags = ["PRS", "3SG"]
                else:
                    tags = ["PST"]
                    try:
                        vbd = {x.lower() for x in _lemminflect.getInflection(lem_low, tag="VBD")}
                        vbn = {x.lower() for x in _lemminflect.getInflection(lem_low, tag="VBN")}
                        if low in vbn and low not in vbd:
                            tags = ["PTCP"]
                    except Exception:
                        pass

            elif upos == "ADJ":
                pref_pos = "Adjective"
                if low.endswith("est") or low in ("best", "worst", "least", "most"):
                    tags = ["SUP"]
                else:
                    tags = ["COMP"]

            sig = (lem_low, tuple(tags))
            if tags and sig not in seen:
                seen.add(sig)
                out.append((lem_low, tags, pref_pos))

    return out


def _english_stem_candidates(word: str) -> list[tuple[str, list[str], str | None]]:
    low = word.lower()
    cands: list[tuple[str, list[str], str | None]] = [(low, [], None)]

    if len(low) > 2 and (low.endswith("'s") or low.endswith("’s")):
        base_poss = low[:-2]
        if base_poss in IRREGULAR_ENGLISH:
            irr_lem, irr_tags = IRREGULAR_ENGLISH[base_poss]
            cands.append((irr_lem, list(irr_tags) + ["GEN"], "Noun"))

        cands.append((base_poss, ["GEN"], "Noun"))
        if base_poss.endswith("s") and len(base_poss) > 2:
            cands.append((base_poss[:-1], ["PL", "GEN"], "Noun"))

    elif len(low) > 2 and (low.endswith("s'") or low.endswith("s’")):
        plural_base = low[:-1]  # e.g. "rivers'" -> "rivers"
        if len(plural_base) > 3 and plural_base.endswith("ies"):
            cands.append((plural_base[:-3] + "y", ["PL", "GEN"], "Noun"))

        if len(plural_base) > 3 and plural_base.endswith("es"):
            cands.append((plural_base[:-2], ["PL", "GEN"], "Noun"))

        cands.append((plural_base[:-1], ["PL", "GEN"], "Noun"))
        cands.append((plural_base, ["GEN"], "Noun"))

    if low in POSSESSIVE_PRONOUN_FALLBACKS:
        cands.append((POSSESSIVE_PRONOUN_FALLBACKS[low], ["GEN"], "Pronoun"))

    for item in _lemminflect_candidates(low):
        cands.append(item)

    if low in IRREGULAR_ENGLISH:
        lemma, tags = IRREGULAR_ENGLISH[low]
        pref = (
            "Noun" if "PL" in tags and "PST" not in tags and "PRS" not in tags else (
                "Verb" if any(t in tags for t in ("PST", "PRS", "PTCP", "PROG")) else "Adjective"
            )
        )
        cands.append((lemma, list(tags), pref))

    if len(low) > 3 and low.endswith("ies"):
        cands.append((low[:-3] + "y", ["PL"], "Noun"))
        cands.append((low[:-3] + "y", ["PRS", "3SG"], "Verb"))

    if len(low) > 3 and low.endswith("ves"):
        cands.append((low[:-3] + "f", ["PL"], "Noun"))
        cands.append((low[:-3] + "fe", ["PL"], "Noun"))

    if len(low) > 3 and low.endswith("es"):
        cands.append((low[:-2], ["PL"], "Noun"))
        cands.append((low[:-2], ["PRS", "3SG"], "Verb"))

    if len(low) > 2 and low.endswith("s") and not low.endswith("ss"):
        cands.append((low[:-1], ["PL"], "Noun"))
        cands.append((low[:-1], ["PRS", "3SG"], "Verb"))

    if len(low) > 4 and low.endswith("ied"):
        cands.append((low[:-3] + "y", ["PST"], "Verb"))

    if len(low) > 3 and low.endswith("ed"):
        stem = low[:-2]
        cands.append((stem, ["PST"], "Verb"))
        cands.append((low[:-1], ["PST"], "Verb"))  # pierced -> pierce, loved -> love
        if len(stem) >= 2 and stem[-1] == stem[-2]:
            cands.append((stem[:-1], ["PST"], "Verb"))  # stopped -> stop

    if len(low) > 4 and low.endswith("ing"):
        stem = low[:-3]
        cands.append((stem, ["PROG"], "Verb"))
        cands.append((stem + "e", ["PROG"], "Verb"))  # making -> make
        if len(stem) >= 2 and stem[-1] == stem[-2]:
            cands.append((stem[:-1], ["PROG"], "Verb"))  # running -> run

    if len(low) > 4 and low.endswith("est"):
        cands.append((low[:-3], ["SUP"], "Adjective"))
        cands.append((low[:-2], ["SUP"], "Adjective"))

    if len(low) > 3 and low.endswith("er"):
        cands.append((low[:-2], ["COMP"], "Adjective"))
        cands.append((low[:-1], ["COMP"], "Adjective"))

    return cands


def _pick_best_entry(matches: list[dict], preferred_pos: str | None = None) -> dict:
    if len(matches) == 1 or not preferred_pos:
        return matches[0]

    pref_low = preferred_pos.lower()
    for m in matches:
        if any(p.lower() == pref_low for p in m.get("pos", [])):
            return m

    return matches[0]


def _is_pos(token_info: dict, pos_names: set[str]) -> bool:
    entry = token_info.get("entry")
    if not entry:
        return False

    return any(p.lower() in pos_names for p in entry.get("pos", []))


def _reorder_clause_tokens(tokens: list[dict], word_order: str, adj_order: str) -> list[dict]:
    if not tokens:
        return tokens

    ordered = list(tokens)
    if adj_order == "N-ADJ":
        i = 0
        while i < len(ordered) - 1:
            if _is_pos(ordered[i], {"adjective", "adj"}) and _is_pos(ordered[i + 1], {"noun", "n"}):
                ordered[i], ordered[i + 1] = ordered[i + 1], ordered[i]
                i += 2
            else:
                i += 1

    if word_order == "SVO":
        return ordered

    verb_indices = [idx for idx, t in enumerate(ordered) if _is_pos(t, {"verb", "v"})]
    if len(verb_indices) != 1:
        return ordered

    v_idx = verb_indices[0]
    subj = ordered[:v_idx]
    verb = [ordered[v_idx]]
    obj = ordered[v_idx + 1 :]

    if word_order == "SOV":
        return subj + obj + verb
    if word_order == "VSO":
        return verb + subj + obj
    if word_order == "VOS":
        return verb + obj + subj
    if word_order == "OVS":
        return obj + verb + subj
    if word_order == "OSV":
        return obj + subj + verb

    return ordered


def _capitalize_word_form(word: str, alphabet_service=None, whole_digraph: bool = False) -> str:
    if not word:
        return word

    if word.startswith("[[") and word.endswith("]]"):
        return word

    m = re.match(r"^([^A-Za-zÀ-ÖØ-öø-ÿĀ-ž]*)(.+)$", word)
    if not m:
        return word

    prefix, core = m.groups()
    if whole_digraph and alphabet_service is not None and alphabet_service.entries:
        tokens = alphabet_service.tokenize_word(core)
        if tokens and len(tokens[0]) > 1 and core.lower().startswith(tokens[0]):
            dlen = len(tokens[0])
            return prefix + core[:dlen].upper() + core[dlen:]

    return prefix + core[0].upper() + core[1:]


def apply_capitalization_to_tokens(
        tokens: list[dict], cap_rules: dict | None, alphabet_service=None, is_sentence_start: bool = True
) -> list[dict]:
    rules = normalize_capitalization_rules(cap_rules)
    mode = rules["case_mode"]
    cap_pos = {p.lower() for p in rules.get("capitalize_pos", [])}
    cap_tags = {t.lower() for t in rules.get("capitalize_tags", [])}
    cap_cf = {k.lower(): v.lower() for k, v in (rules.get("capitalize_custom_fields") or {}).items()}
    whole_digraph = bool(rules.get("capitalize_whole_digraph", False))

    for idx, tok in enumerate(tokens):
        out = tok.get("output", "")
        if not out:
            continue
        if not tok.get("matched", False):
            continue

        if tok.get("pass_through", False):
            if mode == "all_lower":
                tok["output"] = out.lower()
            elif mode == "all_upper":
                tok["output"] = out.upper()
            continue

        lower_out = out.lower()

        if mode == "all_lower":
            tok["output"] = lower_out
            continue

        if mode == "all_upper":
            tok["output"] = lower_out.upper()
            continue

        if mode == "title_case":
            tok["output"] = _capitalize_word_form(lower_out, alphabet_service, whole_digraph)
            continue

        entry = tok.get("entry") or {}
        should_cap = False

        if idx == 0 and is_sentence_start and rules["capitalize_sentence_start"]:
            should_cap = True

        if not should_cap and cap_pos:
            if any(p.lower() in cap_pos for p in entry.get("pos", [])):
                should_cap = True

        if not should_cap and cap_tags:
            if any(t.lower() in cap_tags for t in entry.get("tags", [])):
                should_cap = True

        if not should_cap and cap_cf:
            entry_cf = {str(k).lower(): str(v).lower() for k, v in (entry.get("custom_fields") or {}).items()}
            for req_k, req_v in cap_cf.items():
                if entry_cf.get(req_k) == req_v:
                    should_cap = True
                    break

        if not should_cap and rules["capitalize_first_person"]:
            src_low = (tok.get("source") or "").strip().lower()
            if src_low in ("i", "me") or (
                    "1SG" in tok.get("applied_tags", []) and any(p.lower() == "pronoun" for p in entry.get("pos", []))
            ):
                should_cap = True

        if not should_cap and rules["preserve_source_proper_caps"]:
            if tok.get("source_was_proper_cap", False):
                should_cap = True

        tok["output"] = (_capitalize_word_form(lower_out, alphabet_service, whole_digraph) if should_cap else lower_out)

    return tokens


class TranslatorService:
    def __init__(self, dictionary_service, morphology_service, alphabet_service=None):
        self.dictionary = dictionary_service
        self.morphology = morphology_service
        self.alphabet = alphabet_service

    def _has_plural_person_rules(self) -> bool:
        return any(r.get("gloss_tag") in ("1PL", "2PL", "3PL") for r in self.morphology.rules)

    def _resolve_person_tag_for_verb(
            self, person_tag: str | None, stem: str, word_entry: dict | None = None
    ) -> str | None:
        if not person_tag:
            return None

        if self.morphology.find_matching_rule_for_tag(person_tag, stem, word_entry=word_entry):
            return person_tag

        if not self._has_plural_person_rules():
            fallback = {"1PL": "1SG", "2PL": "2SG", "3PL": "3SG"}.get(person_tag)
            if fallback and self.morphology.find_matching_rule_for_tag(fallback, stem, word_entry=word_entry):
                return fallback

        return None

    def _lookahead_subject_person(
            self, raw_words: list[str], start_idx: int, eng_index: dict[str, list[dict]]
    ) -> str | None:
        first_noun_person: str | None = None
        for j in range(start_idx, len(raw_words)):
            raw = raw_words[j]
            if raw.startswith("{"):
                if first_noun_person is None:
                    first_noun_person = "3SG"
                continue

            m = re.match(r"^([^A-Za-z0-9@]*)([@A-Za-z0-9'’_\-\.]+)([^A-Za-z0-9]*)$", raw)
            if not m:
                continue

            core = m.group(2).lstrip("@")
            base = core.split(".", 1)[0]
            low = base.lower()

            if low in CLAUSE_CONJUNCTIONS and j > start_idx:
                if first_noun_person is not None:
                    break

            if low in PRONOUN_PERSON_TAGS:
                if low in ("i", "me", "you", "he", "him", "she", "her", "it", "we", "us", "they", "them"):
                    return PRONOUN_PERSON_TAGS[low]

                if first_noun_person is None:
                    first_noun_person = PRONOUN_PERSON_TAGS[low]
                continue

            if first_noun_person is None and low not in NON_SUBJECT_FUNCTION_WORDS and low not in COMMON_PREPOSITIONS:
                for cand_lemma, cand_tags, pref_pos in _english_stem_candidates(base):
                    if cand_lemma in eng_index:
                        entry = _pick_best_entry(eng_index[cand_lemma], preferred_pos=pref_pos)
                        pos_low = {p.lower() for p in entry.get("pos", [])}
                        if ("noun" in pos_low or "proper noun" in pos_low) and "verb" not in pos_low:
                            first_noun_person = "3PL" if "PL" in cand_tags else "3SG"
                        break

        return first_noun_person

    def _next_is_english_verb_form(
            self, raw_words: list[str], idx: int, eng_index: dict[str, list[dict]], required_tag: str
    ) -> bool:
        if not (0 <= idx < len(raw_words)):
            return False

        m = re.match(r"^[^A-Za-z0-9]*([A-Za-z'’\-]+)[^A-Za-z0-9]*$", raw_words[idx])
        if not m:
            return False

        word = m.group(1).lower()
        for lemma, tags, pref_pos in _english_stem_candidates(word):
            if required_tag in tags and (pref_pos is None or pref_pos == "Verb"):
                if lemma in eng_index and any(
                        any(p.lower() == "verb" for p in e.get("pos", [])) for e in eng_index[lemma]
                ):
                    return True

        return False

    def translate_en_to_conlang(
        self, text: str, word_order: str = "SVO", adj_order: str = "ADJ-N", capitalization_rules: dict | None = None
    ) -> dict:
        raw_text = (text or "").strip()
        if not raw_text:
            return {
                "direction": "en_to_conlang",
                "source_text": "",
                "translated_text": "",
                "morpheme_line": "",
                "gloss_line": "",
                "ipa_line": "",
                "tokens": [],
                "unknown_words": [],
            }

        cap_rules = (
            capitalization_rules if capitalization_rules is not None else self.morphology.get_capitalization_rules()
        )

        eng_index = _build_english_index(self.dictionary.entries)
        clauses = CLAUSE_SPLIT_RE.split(raw_text)

        all_tokens: list[dict] = []
        unknown_words: list[str] = []
        out_conlang_parts: list[str] = []
        out_morph_parts: list[str] = []
        out_gloss_parts: list[str] = []
        sentence_start = True

        for chunk in clauses:
            if not chunk:
                continue

            if CLAUSE_SPLIT_RE.fullmatch(chunk):
                punct = chunk.strip()
                if punct:
                    if out_conlang_parts:
                        out_conlang_parts[-1] += punct
                    else:
                        out_conlang_parts.append(punct)
                    if any(ch in ".!?" for ch in punct):
                        sentence_start = True

                if "\n" in chunk:
                    out_conlang_parts.append("\n")
                    sentence_start = True

                continue

            raw_words = _tokenize_clause_preserving_braces(chunk.strip())
            clause_tokens = self._translate_en_clause(raw_words, eng_index)
            clause_tokens = _reorder_clause_tokens(clause_tokens, word_order, adj_order)
            clause_tokens = apply_capitalization_to_tokens(
                clause_tokens, cap_rules, alphabet_service=self.alphabet, is_sentence_start=sentence_start
            )

            sentence_start = False

            for tok in clause_tokens:
                all_tokens.append(tok)
                out_conlang_parts.append(tok["output"])
                out_morph_parts.append(tok["morphemes"])
                out_gloss_parts.append(tok["gloss"])
                if not tok["matched"]:
                    unknown_words.append(tok["source"])

        translated_text = " ".join(out_conlang_parts).replace(" \n ", "\n").replace(" \n", "\n").strip()
        morpheme_line = " ".join(out_morph_parts).strip()
        gloss_line = " ".join(out_gloss_parts).strip()

        ipa_tokens = []
        if self.alphabet is not None:
            for tok in all_tokens:
                if tok["matched"]:
                    ipa_tokens.append(self.alphabet.word_to_ipa(tok["output"]))
                else:
                    ipa_tokens.append(tok["output"])

        ipa_line = " ".join(ipa_tokens).strip()

        return {
            "direction": "en_to_conlang",
            "source_text": raw_text,
            "translated_text": translated_text,
            "morpheme_line": morpheme_line,
            "gloss_line": gloss_line,
            "ipa_line": ipa_line,
            "tokens": all_tokens,
            "unknown_words": unknown_words,
        }

    def _make_pass_through_token(self, raw_name: str, lead_p: str, trail_p: str, tags: list[str]) -> dict:
        clean_name = raw_name.strip()

        if tags:
            inflected = self.morphology.inflect_word(clean_name, tags, pos=["Noun"])
            surface = f"{lead_p}{inflected['surface']}{trail_p}"
            morph = inflected["morphemes"]
            applied_tags = inflected["applied_tags"]
            applied_rules = [r["name"] for r in inflected["applied_rules"]]
            gloss = f"{clean_name}-{'-'.join(applied_tags)}" if applied_tags else clean_name
        else:
            surface = f"{lead_p}{clean_name}{trail_p}"
            morph = clean_name
            applied_tags = []
            applied_rules = []
            gloss = clean_name

        return {
            "source": clean_name,
            "output": surface,
            "morphemes": morph,
            "gloss": gloss,
            "matched": True,
            "pass_through": True,
            "entry": {"conlang": clean_name, "english": [clean_name], "pos": ["Proper Noun"]},
            "applied_tags": applied_tags,
            "applied_rules": applied_rules,
            "source_was_proper_cap": True,
        }

    def _translate_en_clause(self, raw_words: list[str], eng_index: dict[str, list[dict]]) -> list[dict]:
        tokens: list[dict] = []
        i = 0
        n = len(raw_words)
        pending_verb_tags: list[str] = []
        last_person_tag: str | None = None
        seen_verb_in_subclause = False

        pt_cfg = self.morphology.get_pass_through_settings()
        saved_pt_map = {w.lower(): w for w in pt_cfg.get("words", [])}
        auto_proper_names = bool(pt_cfg.get("auto_proper_names", True))

        while i < n:
            raw_tok = raw_words[i]

            brace_m = re.match(r"^([^A-Za-z0-9{]*)\{([^}]+)\}(.*)$", raw_tok)
            if brace_m:
                lead_p, inner_name, rest = brace_m.groups()
                pt_tags: list[str] = []
                trail_p = rest

                if rest.startswith("'s") or rest.startswith("’s"):
                    pt_tags.append("GEN")
                    trail_p = rest[2:]
                elif rest.startswith("."):
                    tag_m = re.match(r"^(\.[A-Za-z0-9_\.]+)(.*)$", rest)
                    if tag_m:
                        pt_tags.extend(p.upper() for p in tag_m.group(1).split(".") if p)
                        trail_p = tag_m.group(2)

                if not seen_verb_in_subclause and last_person_tag in (None, "3SG", "3PL"):
                    last_person_tag = "3SG"

                tokens.append(self._make_pass_through_token(inner_name, lead_p, trail_p, pt_tags))
                i += 1

                continue

            m = re.match(r"^([^A-Za-z0-9@]*)([@A-Za-z0-9'’_\-\.]+)([^A-Za-z0-9]*)$", raw_tok)
            if not m:
                i += 1
                continue

            lead_p, core, trail_p = m.groups()

            if core.startswith("@") and len(core) > 1:
                at_body = core[1:]
                pt_tags = []

                if "." in at_body:
                    parts = [p for p in at_body.split(".") if p]
                    at_name = parts[0]
                    pt_tags = [p.upper() for p in parts[1:]]
                elif at_body.lower().endswith("'s") or at_body.lower().endswith("’s"):
                    at_name = at_body[:-2]
                    pt_tags = ["GEN"]
                else:
                    at_name = at_body

                if not seen_verb_in_subclause and last_person_tag in (None, "3SG", "3PL"):
                    last_person_tag = "3SG"

                tokens.append(self._make_pass_through_token(at_name, lead_p, trail_p, pt_tags))
                i += 1

                continue

            explicit_tags: list[str] = []
            base_word = core

            if "." in core:
                parts = [p for p in core.split(".") if p]
                if len(parts) >= 2:
                    base_word = parts[0]
                    explicit_tags = [p.upper() for p in parts[1:]]

            low_base = base_word.lower()

            pt_lookup = low_base[:-2] if (low_base.endswith("'s") or low_base.endswith("’s")) else low_base
            if pt_lookup in saved_pt_map:
                pt_tags = list(explicit_tags)
                if low_base.endswith("'s") or low_base.endswith("’s"):
                    if "GEN" not in pt_tags:
                        pt_tags.append("GEN")

                display_name = saved_pt_map[pt_lookup]
                if not seen_verb_in_subclause and last_person_tag in (None, "3SG", "3PL"):
                    last_person_tag = "3SG"

                tokens.append(self._make_pass_through_token(display_name, lead_p, trail_p, pt_tags))
                i += 1

                continue

            if not explicit_tags and low_base in CLAUSE_CONJUNCTIONS:
                last_person_tag = None
                seen_verb_in_subclause = False
            elif not explicit_tags and seen_verb_in_subclause and low_base in COMMON_PREPOSITIONS:
                last_person_tag = None
                seen_verb_in_subclause = False

            if not explicit_tags and i + 1 < n:
                if low_base in ("am", "is", "are", "was", "were"):
                    next_word_low = raw_words[i + 1].lower().strip(".,!?;:")

                    if next_word_low == "not" and self._next_is_english_verb_form(raw_words, i + 2, eng_index, "PROG"):
                        tense = "PST" if low_base in ("was", "were") else "PRS"
                        pending_verb_tags.extend([tense, "NEG", "PROG"])

                        if last_person_tag is None:
                            last_person_tag = "1SG" if low_base == "am" else ("3SG" if low_base == "is" else None)

                        i += 2
                        continue

                    if self._next_is_english_verb_form(raw_words, i + 1, eng_index, "PROG"):
                        tense = "PST" if low_base in ("was", "were") else "PRS"
                        pending_verb_tags.extend([tense, "PROG"])

                        if last_person_tag is None:
                            last_person_tag = "1SG" if low_base == "am" else ("3SG" if low_base == "is" else None)

                        i += 1
                        continue

                    has_pass_rule = any(r.get("gloss_tag") in ("PASS", "PASSIVE", "PSV") for r in self.morphology.rules)
                    if has_pass_rule:
                        check_idx = i + 2 if next_word_low == "not" else i + 1
                        is_ptcp = self._next_is_english_verb_form(
                            raw_words, check_idx, eng_index, "PTCP"
                        ) or self._next_is_english_verb_form(raw_words, check_idx, eng_index, "PST")

                        if is_ptcp:
                            tense = "PST" if low_base in ("was", "were") else "PRS"
                            pending_verb_tags.append(tense)

                            if next_word_low == "not":
                                pending_verb_tags.append("NEG")

                            pending_verb_tags.append("PASS")
                            if last_person_tag is None:
                                last_person_tag = "1SG" if low_base == "am" else ("3SG" if low_base == "is" else None)

                            i = check_idx
                            continue

                if low_base == "will" and "will" not in eng_index:
                    pending_verb_tags.append("FUT")
                    next_low = raw_words[i + 1].lower().strip(".,!?;:")

                    if next_low == "be" and self._next_is_english_verb_form(
                            raw_words, i + 2, eng_index, "PROG"
                    ):
                        pending_verb_tags.append("PROG")
                        i += 2
                        continue

                    i += 1
                    continue

                if low_base in ("have", "has", "had"):
                    next_low = raw_words[i + 1].lower().strip(".,!?;:")
                    check_idx = i + 2 if next_low == "not" else i + 1
                    is_ptcp = self._next_is_english_verb_form(
                        raw_words, check_idx, eng_index, "PTCP"
                    ) or self._next_is_english_verb_form(raw_words, check_idx, eng_index, "PST")

                    if is_ptcp:
                        if low_base == "had":
                            pending_verb_tags.append("PST")
                        if next_low == "not":
                            pending_verb_tags.append("NEG")
                        pending_verb_tags.append("PERF")
                        i = check_idx
                        continue

                if low_base in ("did", "do", "does") and raw_words[i + 1].lower() == "not":
                    if low_base == "did":
                        pending_verb_tags.append("PST")

                    pending_verb_tags.append("NEG")
                    i += 2
                    continue

                if low_base in ("don't", "doesn't", "didn't"):
                    if low_base == "didn't":
                        pending_verb_tags.append("PST")

                    pending_verb_tags.append("NEG")
                    i += 1
                    continue

                if low_base == "not" and "not" not in eng_index:
                    pending_verb_tags.append("NEG")
                    i += 1
                    continue

            if low_base in PRONOUN_PERSON_TAGS and not seen_verb_in_subclause:
                last_person_tag = PRONOUN_PERSON_TAGS[low_base]

            matched_entry = None
            matched_tags: list[str] = []
            matched_source = core
            consumed = 1

            if not explicit_tags:
                for span in range(min(3, n - i), 1, -1):
                    if any(raw_words[i + k].startswith("{") for k in range(span)):
                        continue

                    phrase_words = [
                        re.sub(r"^[^A-Za-z0-9]+|[^A-Za-z0-9]+$", "", raw_words[i + k]) for k in range(span)
                    ]

                    phrase = " ".join(phrase_words).lower()
                    if phrase in eng_index:
                        matched_entry = eng_index[phrase][0]
                        matched_source = " ".join(phrase_words)
                        consumed = span
                        break

            if matched_entry is None:
                if explicit_tags:
                    if low_base in eng_index:
                        matched_entry = eng_index[low_base][0]
                        matched_tags = list(explicit_tags)

                else:
                    for cand_lemma, cand_tags, pref_pos in _english_stem_candidates(base_word):
                        if cand_lemma in eng_index:
                            matched_entry = _pick_best_entry(eng_index[cand_lemma], preferred_pos=pref_pos)
                            matched_tags = list(cand_tags)
                            break

            if (
                    matched_entry is not None and not explicit_tags and not matched_tags and low_base in (
                    "am", "is", "are", "was", "were"
            )
            ):
                norm_glosses = {_normalize_english_gloss(g) for g in matched_entry.get("english", [])}
                if "be" in norm_glosses and low_base in IRREGULAR_ENGLISH:
                    matched_tags = list(IRREGULAR_ENGLISH[low_base][1])

            if matched_entry is not None:
                pos_lower = {p.lower() for p in matched_entry.get("pos", [])}
                is_verb = "verb" in pos_lower
                is_noun = "noun" in pos_lower or "proper noun" in pos_lower
                is_prep = "preposition" in pos_lower

                if is_prep and seen_verb_in_subclause:
                    last_person_tag = None
                    seen_verb_in_subclause = False

                if is_noun and not is_verb and not seen_verb_in_subclause:
                    if last_person_tag in (None, "3SG", "3PL"):
                        is_plural_noun = "PL" in matched_tags or (
                                low_base.endswith("s") and not low_base.endswith(
                            ("ss", "us", "is", "'s", "’s")
                        ) and low_base not in ("this")
                        )
                        last_person_tag = "3PL" if is_plural_noun else "3SG"

                tags_to_apply = list(matched_tags)
                if is_verb:
                    was_before_verb = not seen_verb_in_subclause
                    seen_verb_in_subclause = True

                    if ("PERF" in pending_verb_tags or "PASS" in pending_verb_tags) and "PTCP" in tags_to_apply:
                        tags_to_apply = [t for t in tags_to_apply if t != "PTCP"]

                    if (
                        (
                                "PERF" in pending_verb_tags or "PASS" in pending_verb_tags
                        ) and "PST" not in pending_verb_tags and "PST" in tags_to_apply
                    ):
                        tags_to_apply = [t for t in tags_to_apply if t != "PST"]

                    for vt in pending_verb_tags:
                        if vt not in tags_to_apply:
                            tags_to_apply.append(vt)

                    pending_verb_tags.clear()

                    has_explicit_person = any(
                        t in ("1SG", "2SG", "3SG", "1PL", "2PL", "3PL", "1", "2", "3") for t in tags_to_apply
                    )

                    if not explicit_tags and not has_explicit_person:
                        subj_person = last_person_tag
                        if subj_person is None:
                            lookahead_person = self._lookahead_subject_person(raw_words, i + consumed, eng_index)
                            is_imperative = was_before_verb and (
                                "NEG" in tags_to_apply or (
                                    i == 0 and not any(t in tags_to_apply for t in ("PST", "PROG", "PTCP"))
                            )
                            )

                            if is_imperative:
                                subj_person = lookahead_person if lookahead_person in ("2SG", "2PL") else "2SG"
                            else:
                                subj_person = lookahead_person

                        resolved_person = self._resolve_person_tag_for_verb(
                            subj_person, matched_entry["conlang"].lower(), word_entry=matched_entry
                        )

                        if resolved_person and resolved_person not in tags_to_apply:
                            tags_to_apply.append(resolved_person)

                base_stem = matched_entry["conlang"].lower()
                inflected = self.morphology.inflect_word(
                    base_stem, tags_to_apply, pos=matched_entry.get("pos", []), word_entry=matched_entry
                )

                surface = f"{lead_p}{inflected['surface']}{trail_p}"
                lemma_gloss = (matched_entry.get("english") or [base_word])[0].lower().replace(" ", "_")

                if inflected["applied_tags"]:
                    gloss_str = f"{lemma_gloss}-{'-'.join(inflected['applied_tags'])}"
                else:
                    gloss_str = lemma_gloss

                source_was_proper_cap = (i > 0 and bool(base_word) and base_word[0].isupper() and low_base != "i")

                tokens.append(
                    {
                        "source": matched_source,
                        "output": surface,
                        "morphemes": inflected["morphemes"],
                        "gloss": gloss_str,
                        "matched": True,
                        "pass_through": False,
                        "entry": matched_entry,
                        "applied_tags": inflected["applied_tags"],
                        "applied_rules": [r["name"] for r in inflected["applied_rules"]],
                        "source_was_proper_cap": source_was_proper_cap,
                    }
                )

            else:
                is_mid_proper_name = (
                    auto_proper_names and i > 0 and bool(base_word) and base_word[0].isupper() and low_base != "i"
                )

                if is_mid_proper_name:
                    pt_tags = list(explicit_tags)
                    pt_name = base_word
                    if low_base.endswith("'s") or low_base.endswith("’s"):
                        pt_name = base_word[:-2]
                        if "GEN" not in pt_tags:
                            pt_tags.append("GEN")

                    if not seen_verb_in_subclause and last_person_tag in (None, "3SG", "3PL"):
                        last_person_tag = "3SG"

                    tokens.append(self._make_pass_through_token(pt_name, lead_p, trail_p, pt_tags))
                else:
                    if (
                            not seen_verb_in_subclause and last_person_tag in (None, "3SG", "3PL")
                            and low_base not in NON_SUBJECT_FUNCTION_WORDS and low_base not in COMMON_PREPOSITIONS
                            and low_base not in CLAUSE_CONJUNCTIONS
                    ):
                        is_unk_plural = (
                                                low_base in IRREGULAR_ENGLISH and "PL" in IRREGULAR_ENGLISH[low_base][1]
                                        ) or (
                                len(low_base) > 2 and low_base.endswith("s")
                                and not low_base.endswith(("ss", "us", "is", "'s", "’s"))
                        )

                        last_person_tag = "3PL" if is_unk_plural else "3SG"

                    bracketed = f"{lead_p}[[{core}]]{trail_p}"
                    tokens.append(
                        {
                            "source": core,
                            "output": bracketed,
                            "morphemes": f"[[{core}]]",
                            "gloss": f"[[{core}]]",
                            "matched": False,
                            "pass_through": False,
                            "entry": None,
                            "applied_tags": [],
                            "applied_rules": [],
                            "source_was_proper_cap": False,
                        }
                    )

            i += consumed

        return tokens

    def translate_conlang_to_en(self, text: str) -> dict:
        raw_text = (text or "").strip()
        if not raw_text:
            return {
                "direction": "conlang_to_en",
                "source_text": "",
                "translated_text": "",
                "morpheme_line": "",
                "gloss_line": "",
                "ipa_line": "",
                "tokens": [],
                "unknown_words": [],
            }

        all_tokens: list[dict] = []
        unknown_words: list[str] = []
        out_en_parts: list[str] = []
        out_morph_parts: list[str] = []
        out_gloss_parts: list[str] = []
        out_ipa_parts: list[str] = []

        for raw_tok in raw_text.split():
            m = re.match(r"^([\"'(]*)([^\s.,!?;:\"'()\[\]]+)([.,!?;:\"'()]*)$", raw_tok)
            if not m:
                out_en_parts.append(raw_tok)
                continue

            lead_p, core, trail_p = m.groups()
            analyses = self.morphology.analyze_conlang_word(core, self.dictionary.entries)
            if analyses:
                best = analyses[0]
                entry = best["entry"]
                base_en = (entry.get("english") or [core])[0]
                tags = best["tags"]
                en_display = f"{base_en} ({'.'.join(tags)})" if tags else base_en
                gloss_word = base_en.lower().replace(" ", "_")
                gloss_str = f"{gloss_word}-{'-'.join(tags)}" if tags else gloss_word

                out_en_parts.append(f"{lead_p}{en_display}{trail_p}")
                out_morph_parts.append(best["morphemes"].lower())
                out_gloss_parts.append(gloss_str)

                if self.alphabet is not None:
                    out_ipa_parts.append(self.alphabet.word_to_ipa(core))

                all_tokens.append(
                    {
                        "source": core,
                        "output": en_display,
                        "morphemes": best["morphemes"].lower(),
                        "gloss": gloss_str,
                        "matched": True,
                        "entry": entry,
                        "applied_tags": tags,
                        "applied_rules": [r["name"] for r in best["applied_rules"]],
                    }
                )

            else:
                bracketed = f"{lead_p}[[{core}]]{trail_p}"
                out_en_parts.append(bracketed)
                out_morph_parts.append(f"[[{core}]]")
                out_gloss_parts.append(f"[[{core}]]")

                if self.alphabet is not None:
                    out_ipa_parts.append(self.alphabet.word_to_ipa(core))

                unknown_words.append(core)
                all_tokens.append(
                    {
                        "source": core,
                        "output": bracketed,
                        "morphemes": f"[[{core}]]",
                        "gloss": f"[[{core}]]",
                        "matched": False,
                        "entry": None,
                        "applied_tags": [],
                        "applied_rules": [],
                    }
                )

        return {
            "direction": "conlang_to_en",
            "source_text": raw_text,
            "translated_text": " ".join(out_en_parts).strip(),
            "morpheme_line": " ".join(out_morph_parts).strip(),
            "gloss_line": " ".join(out_gloss_parts).strip(),
            "ipa_line": " ".join(out_ipa_parts).strip(),
            "tokens": all_tokens,
            "unknown_words": unknown_words,
        }

    # --- Notes Export Formatters ---

    @staticmethod
    def format_as_conlang_block(result: dict, title: str = "Translation") -> str:
        if result.get("direction") == "conlang_to_en":
            conlang_text = result.get("source_text", "")
            english_text = result.get("translated_text", "")
        else:
            conlang_text = result.get("translated_text", "")
            english_text = result.get("source_text", "")

        ipa_line = result.get("ipa_line", "").strip()
        lines = [f"\n::: example {title.strip() or 'Translation'}"]
        lines.append(f"{{{{f:{conlang_text}}}}}")
        lines.append(f"*{conlang_text}*")

        if ipa_line:
            lines.append(f"{{{{ipa:/{ipa_line}/}}}}")

        if english_text:
            lines.append(f'"{english_text}"')

        lines.append(":::\n")

        return "\n".join(lines)

    @staticmethod
    def format_as_gloss_block(result: dict, title: str = "Translation") -> str:
        if result.get("direction") == "conlang_to_en":
            conlang_text = result.get("source_text", "")
            english_text = result.get("translated_text", "")
        else:
            conlang_text = result.get("translated_text", "")
            english_text = result.get("source_text", "")

        morphemes = result.get("morpheme_line", "") or conlang_text
        gloss = result.get("gloss_line", "") or english_text
        header = f"::: gloss {title.strip()}" if (title or "").strip() else "::: gloss"

        return (
            f"\n{header}\n"
            f"{conlang_text}\n"
            f"{morphemes}\n"
            f"{gloss}\n"
            f'"{english_text}"\n'
            f":::\n"
        )
