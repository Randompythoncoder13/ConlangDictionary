import copy


class UndoManager:
    def __init__(self, max_depth: int = 50):
        self.max_depth = max_depth
        self._undo_stack: list[dict] = []
        self._redo_stack: list[dict] = []

    def clear(self):
        self._undo_stack.clear()
        self._redo_stack.clear()

    @property
    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    @property
    def undo_label(self) -> str:
        return self._undo_stack[-1]["label"] if self._undo_stack else ""

    @property
    def redo_label(self) -> str:
        return self._redo_stack[-1]["label"] if self._redo_stack else ""

    @staticmethod
    def capture_domains(backend, domains: tuple[str, ...]) -> dict:
        snap: dict = {}

        if "dictionary" in domains:
            snap["dictionary"] = {
                "entries": copy.deepcopy(backend.dictionary.entries),
                "tags": list(backend.dictionary.tags),
                "word_classes": list(backend.dictionary.word_classes),
                "custom_field_defs": copy.deepcopy(backend.dictionary.custom_field_defs),
            }

        if "alphabet" in domains:
            snap["alphabet"] = copy.deepcopy(backend.alphabet.get_stacks())

        if "grammar" in domains:
            snap["grammar"] = {
                "sections": copy.deepcopy(backend.grammar.sections),
                "tables": copy.deepcopy(backend.grammar.grammar_data.get("tables", {})),
            }

        if "morphology" in domains:
            snap["morphology"] = copy.deepcopy(backend.morphology.serialize())

        return snap

    @staticmethod
    def apply_snapshot(backend, snapshot: dict):
        if "dictionary" in snapshot:
            d = snapshot["dictionary"]
            backend.dictionary.entries = copy.deepcopy(d["entries"])
            backend.dictionary.tags = list(d["tags"])
            backend.dictionary.word_classes = list(d["word_classes"])
            backend.dictionary.custom_field_defs = copy.deepcopy(d["custom_field_defs"])
            backend.dictionary.save_dictionary()
            backend.dictionary.save_tags_and_pos()
            backend.dictionary.save_custom_field_defs()

        if "alphabet" in snapshot:
            backend.alphabet.set_stacks(copy.deepcopy(snapshot["alphabet"]), persist=True)

        if "grammar" in snapshot:
            g = snapshot["grammar"]
            backend.grammar.sections = copy.deepcopy(g["sections"])
            backend.grammar.grammar_data["tables"] = copy.deepcopy(g["tables"])
            backend.grammar.save()

        if "morphology" in snapshot:
            backend.morphology.set_data(copy.deepcopy(snapshot["morphology"]), persist=True)

    def push_state(self, label: str, backend, domains: tuple[str, ...] = ("dictionary",)):
        snapshot = self.capture_domains(backend, domains)
        self._undo_stack.append({"label": label, "domains": tuple(domains), "snapshot": snapshot})

        if len(self._undo_stack) > self.max_depth:
            self._undo_stack.pop(0)

        self._redo_stack.clear()

    def undo(self, backend) -> str | None:
        if not self._undo_stack:
            return None

        record = self._undo_stack.pop()
        domains = record["domains"]
        current_snap = self.capture_domains(backend, domains)

        self._redo_stack.append({"label": record["label"], "domains": domains, "snapshot": current_snap})
        self.apply_snapshot(backend, record["snapshot"])

        return record["label"]

    def redo(self, backend) -> str | None:
        if not self._redo_stack:
            return None

        record = self._redo_stack.pop()
        domains = record["domains"]
        current_snap = self.capture_domains(backend, domains)

        self._undo_stack.append({"label": record["label"], "domains": domains, "snapshot": current_snap})
        self.apply_snapshot(backend, record["snapshot"])

        return record["label"]
