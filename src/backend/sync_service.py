import base64
import hashlib
import json
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

MANIFEST_FILENAME = "manifest.json"
MANIFEST_SCHEMA_VERSION = 1

BUNDLE_JSON_FILES = (
    "dictionary.json", "tags_and_pos.json", "custom_fields.json", "grammar.json", "presets.json", "alphabet.json",
    "sound_changes.json", "morphology.json",
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical_json(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True)


def _read_optional_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def build_json_bundle_files(
        project_dir: Path, db
) -> dict[str, str]:
    entries = sorted(db.get_dictionary(), key=lambda e: str(e.get("id", "")))
    tags, pos_list = db.get_tags_and_pos()
    custom_fields = db.get_custom_field_defs()
    grammar = db.get_grammar()
    presets = sorted(db.get_presets(), key=lambda p: str(p.get("name", "")))

    alphabet_raw = _read_optional_json(project_dir / "alphabet.json", [])
    sound_changes_raw = _read_optional_json(project_dir / "sound_changes.json", [])
    morphology_raw = _read_optional_json(project_dir / "morphology.json", {"rules": [], "paradigms": []})

    return {
        "dictionary.json": _canonical_json(entries),
        "tags_and_pos.json": _canonical_json({"tags": sorted(tags), "parts_of_speech": sorted(pos_list)}),
        "custom_fields.json": _canonical_json(custom_fields),
        "grammar.json": _canonical_json(grammar),
        "presets.json": _canonical_json(presets),
        "alphabet.json": _canonical_json(alphabet_raw),
        "sound_changes.json": _canonical_json(sound_changes_raw),
        "morphology.json": _canonical_json(morphology_raw),
    }


def compute_bundle_hashes(bundle_files: dict[str, str]) -> dict[str, str]:
    return {name: _sha256_text(content) for name, content in sorted(bundle_files.items())}


def load_local_manifest(project_dir: Path) -> dict | None:
    manifest_path = Path(project_dir) / MANIFEST_FILENAME
    if not manifest_path.exists():
        return None

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("sync_uuid"):
            return data
    except (OSError, json.JSONDecodeError):
        pass

    return None


def save_local_manifest(project_dir: Path, manifest: dict) -> Path:
    manifest_path = Path(project_dir) / MANIFEST_FILENAME
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(_canonical_json(manifest), encoding="utf-8")

    return manifest_path


def ensure_local_manifest(
        project_dir: Path, project_name: str, db
) -> dict:
    existing = load_local_manifest(project_dir)
    if existing is not None:
        if existing.get("project_name") != project_name:
            existing["project_name"] = project_name
            save_local_manifest(project_dir, existing)

        return existing

    bundle = build_json_bundle_files(project_dir, db)
    hashes = compute_bundle_hashes(bundle)
    manifest = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "project_name": project_name,
        "sync_uuid": str(uuid.uuid4()),
        "last_synced_uuid": None,
        "updated_at": _utc_now_iso(),
        "files": hashes,
    }
    save_local_manifest(project_dir, manifest)
    return manifest


def has_local_changes_since_manifest(
        project_dir: Path, db
) -> bool:
    manifest = load_local_manifest(project_dir)
    if manifest is None:
        return True

    bundle = build_json_bundle_files(project_dir, db)

    return compute_bundle_hashes(bundle) != manifest.get("files", {})


def prepare_local_snapshot_for_sync(
        project_dir: Path, project_name: str, db,
        force_new_uuid: bool = False
) -> tuple[dict, dict[str, str]]:
    manifest = ensure_local_manifest(project_dir, project_name, db)
    bundle = build_json_bundle_files(project_dir, db)
    hashes = compute_bundle_hashes(bundle)

    if force_new_uuid or hashes != manifest.get("files", {}):
        manifest["sync_uuid"] = str(uuid.uuid4())
        manifest["updated_at"] = _utc_now_iso()
        manifest["files"] = hashes
        manifest["project_name"] = project_name
        save_local_manifest(project_dir, manifest)

    all_files = dict(bundle)
    all_files[MANIFEST_FILENAME] = _canonical_json(manifest)

    return manifest, all_files


def summarize_bundle(files_map: dict[str, str], manifest: dict | None = None) -> dict:
    def _parse(name, default):
        raw = files_map.get(name)
        if not raw:
            return default
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return default

    dictionary = _parse("dictionary.json", [])
    grammar = _parse("grammar.json", {"rules": "", "tables": {}})
    alphabet = _parse("alphabet.json", [])
    morphology = _parse("morphology.json", {"rules": [], "paradigms": []})

    chapters = 0
    raw_rules = grammar.get("rules", "") if isinstance(grammar, dict) else ""
    if raw_rules:
        try:
            parsed_rules = json.loads(raw_rules)
            if isinstance(parsed_rules, dict) and isinstance(parsed_rules.get("sections"), list):
                chapters = len(parsed_rules["sections"])
        except json.JSONDecodeError:
            chapters = 1

    tables = len(grammar.get("tables", {})) if isinstance(grammar, dict) else 0

    return {
        "sync_uuid": (manifest or {}).get("sync_uuid", ""),
        "updated_at": (manifest or {}).get("updated_at", ""),
        "project_name": (manifest or {}).get("project_name", ""),
        "word_count": len(dictionary) if isinstance(dictionary, list) else 0,
        "chapter_count": chapters,
        "table_count": tables,
        "alphabet_stacks": len(alphabet) if isinstance(alphabet, list) else 0,
        "morphology_rules": len(morphology.get("rules", [])) if isinstance(morphology, dict) else 0,
        "morphology_paradigms": len(morphology.get("paradigms", [])) if isinstance(morphology, dict) else 0,
    }


def apply_bundle_to_project(
        project_dir: Path, db,
        files_map: dict[str, str], remote_manifest: dict
) -> dict:
    project_dir = Path(project_dir)
    project_dir.mkdir(parents=True, exist_ok=True)

    def _load_json(name, default):
        raw = files_map.get(name)
        if raw is None:
            return default

        return json.loads(raw)

    if "dictionary.json" in files_map:
        db.save_dictionary(_load_json("dictionary.json", []))

    if "tags_and_pos.json" in files_map:
        tp = _load_json("tags_and_pos.json", {})
        db.save_tags_and_pos(tp.get("tags", []), tp.get("parts_of_speech", []))

    if "custom_fields.json" in files_map:
        db.save_custom_field_defs(_load_json("custom_fields.json", []))

    if "grammar.json" in files_map:
        db.save_grammar(_load_json("grammar.json", {"rules": "", "tables": {}}))

    if "presets.json" in files_map:
        db.save_presets(_load_json("presets.json", []))

    for json_name in ("alphabet.json", "sound_changes.json", "morphology.json"):
        if json_name in files_map:
            (project_dir / json_name).write_text(files_map[json_name], encoding="utf-8")

    bundle = build_json_bundle_files(project_dir, db)
    hashes = compute_bundle_hashes(bundle)
    synced_uuid = remote_manifest.get("sync_uuid") or str(uuid.uuid4())
    local_manifest = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "project_name": remote_manifest.get("project_name") or project_dir.name,
        "sync_uuid": synced_uuid,
        "last_synced_uuid": synced_uuid,
        "updated_at": remote_manifest.get("updated_at") or _utc_now_iso(),
        "files": hashes,
    }
    save_local_manifest(project_dir, local_manifest)

    return local_manifest


class GitHubSyncError(RuntimeError):
    """Raised when GitHub API sync fails."""


class GitHubSyncClient:
    API_BASE = "https://api.github.com"

    def __init__(
            self, token: str, repo: str, branch: str = "main", base_path: str = "conlang_projects", timeout: int = 25
    ):
        self.token = (token or "").strip()
        self.repo = (repo or "").strip().strip("/")
        self.branch = (branch or "main").strip()
        self.base_path = (base_path or "conlang_projects").strip().strip("/")
        self.timeout = timeout

    def _validate_config(self):
        if not self.token:
            raise GitHubSyncError("GitHub Personal Access Token is required.")

        if "/" not in self.repo or len(self.repo.split("/")) != 2:
            raise GitHubSyncError("GitHub repository must be formatted as 'owner/repo'.")

    def _request(
        self,
        method: str,
        endpoint: str,
        payload: dict | None = None,
        allow_empty_repo_409: bool = False,
    ) -> tuple[int, dict | list | None]:
        self._validate_config()
        url = f"{self.API_BASE}{endpoint}"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "ConlangDictionary-Sync",
        }
        body = None

        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                return resp.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8")
            except Exception:
                pass

            if e.code == 404:
                return 404, None

            parsed = None
            try:
                parsed = json.loads(err_body)
            except Exception:
                pass

            # Brand-new empty GitHub repositories return HTTP 409 ("Git Repository is empty.")
            # on GET /contents and GET /git/ref endpoints.
            if (
                allow_empty_repo_409
                and e.code == 409
                and "empty" in (
                    (parsed.get("message", "") if isinstance(parsed, dict) else err_body)
                ).lower()
            ):
                return 409, parsed

            msg = f"GitHub API HTTP {e.code}"
            if isinstance(parsed, dict) and parsed.get("message"):
                msg += f": {parsed['message']}"
            elif err_body:
                msg += f": {err_body[:200]}"

            raise GitHubSyncError(msg) from e

        except urllib.error.URLError as e:
            raise GitHubSyncError(f"Network error contacting GitHub: {e.reason}") from e

    def _remote_project_prefix(self, project_name: str) -> str:
        safe_proj = project_name.strip().strip("/")
        if self.base_path:
            return f"{self.base_path}/{safe_proj}"

        return safe_proj

    def _encode_path(self, repo_path: str) -> str:
        return "/".join(urllib.parse.quote(part, safe="") for part in repo_path.split("/") if part)

    def test_connection(self) -> dict:
        status, data = self._request("GET", f"/repos/{self.repo}")
        if status == 404 or not isinstance(data, dict):
            raise GitHubSyncError(f"Repository '{self.repo}' not found or token lacks access.")

        return {
            "full_name": data.get("full_name", self.repo),
            "private": bool(data.get("private", False)),
            "default_branch": data.get("default_branch", "main"),
        }

    def get_remote_file_text(self, repo_path: str) -> tuple[str | None, str | None]:
        encoded = self._encode_path(repo_path)
        ref_q = urllib.parse.quote(self.branch, safe="")
        status, data = self._request(
            "GET",
            f"/repos/{self.repo}/contents/{encoded}?ref={ref_q}",
            allow_empty_repo_409=True,
        )

        if status in (404, 409) or not isinstance(data, dict):
            return None, None

        content_b64 = data.get("content", "")
        encoding = data.get("encoding", "")

        if encoding == "base64" and content_b64:
            decoded = base64.b64decode(content_b64).decode("utf-8")
            return decoded, data.get("sha")

        blob_sha = data.get("sha")
        if blob_sha:
            b_status, b_data = self._request("GET", f"/repos/{self.repo}/git/blobs/{blob_sha}")
            if b_status == 200 and isinstance(b_data, dict) and b_data.get("content"):
                decoded = base64.b64decode(b_data["content"]).decode("utf-8")
                return decoded, blob_sha

        return None, blob_sha

    def get_remote_manifest(self, project_name: str) -> dict | None:
        prefix = self._remote_project_prefix(project_name)
        text, _ = self.get_remote_file_text(f"{prefix}/{MANIFEST_FILENAME}")
        if not text:
            return None

        try:
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError as e:
            raise GitHubSyncError(f"Remote manifest.json is malformed: {e}") from e

    def list_remote_projects(self) -> list[str]:
        encoded = self._encode_path(self.base_path) if self.base_path else ""
        ref_q = urllib.parse.quote(self.branch, safe="")
        endpoint = f"/repos/{self.repo}/contents/{encoded}?ref={ref_q}" if encoded else f"/repos/{self.repo}/contents?ref={ref_q}"
        status, data = self._request("GET", endpoint, allow_empty_repo_409=True)

        if status in (404, 409) or not isinstance(data, list):
            return []

        return sorted(item["name"] for item in data if isinstance(item, dict) and item.get("type") == "dir")

    def check_sync_status(
            self, project_dir: Path, project_name: str,
            db
    ) -> dict:
        local_manifest = ensure_local_manifest(project_dir, project_name, db)
        local_dirty = has_local_changes_since_manifest(project_dir, db)
        remote_manifest = self.get_remote_manifest(project_name)

        local_uuid = local_manifest.get("sync_uuid")
        last_synced_uuid = local_manifest.get("last_synced_uuid")
        remote_uuid = remote_manifest.get("sync_uuid") if remote_manifest else None

        if remote_manifest is None:
            state = "remote_missing"
        elif remote_uuid == local_uuid and not local_dirty:
            state = "in_sync"
        elif remote_uuid == last_synced_uuid:
            state = "local_ahead"
        elif not local_dirty and (last_synced_uuid == local_uuid or last_synced_uuid is None):
            state = "remote_ahead"
        else:
            state = "diverged"

        return {
            "state": state,
            "local_uuid": local_uuid,
            "remote_uuid": remote_uuid,
            "last_synced_uuid": last_synced_uuid,
            "local_dirty": local_dirty,
            "local_manifest": local_manifest,
            "remote_manifest": remote_manifest,
        }

    def fetch_remote_bundle(self, project_name: str) -> tuple[dict, dict[str, str], dict]:
        remote_manifest = self.get_remote_manifest(project_name)
        if remote_manifest is None:
            raise GitHubSyncError(f"Project '{project_name}' was not found on GitHub ({self.repo}).")

        prefix = self._remote_project_prefix(project_name)
        file_names = list((remote_manifest.get("files") or {}).keys()) or list(BUNDLE_JSON_FILES)
        files_map: dict[str, str] = {}
        for fname in file_names:
            text, _ = self.get_remote_file_text(f"{prefix}/{fname}")
            if text is not None:
                files_map[fname] = text

        summary = summarize_bundle(files_map, remote_manifest)

        return remote_manifest, files_map, summary

    def push_project(
            self, project_dir: Path, project_name: str,
            db, commit_message: str | None = None
    ) -> dict:
        manifest, all_files = prepare_local_snapshot_for_sync(project_dir, project_name, db, force_new_uuid=False)
        prefix = self._remote_project_prefix(project_name)
        msg = commit_message or f"Sync conlang project '{project_name}' ({manifest['sync_uuid'][:8]})"

        ref_enc = urllib.parse.quote(self.branch, safe="")
        ref_status, ref_data = self._request(
            "GET",
            f"/repos/{self.repo}/git/ref/heads/{ref_enc}",
            allow_empty_repo_409=True,
        )

        # If the repository is brand-new/empty (409) or branch doesn't exist yet (404),
        # bootstrap it with the Contents API (which supports initializing empty GitHub repos).
        remaining_files = dict(all_files)
        if ref_status != 200 or not isinstance(ref_data, dict):
            # Upload a data file first (leaving manifest.json for the final atomic commit)
            first_name = next(
                (k for k in remaining_files if k != MANIFEST_FILENAME),
                next(iter(remaining_files)),
            )
            first_content = remaining_files.pop(first_name)
            first_path = f"{prefix}/{first_name}"
            encoded_first = self._encode_path(first_path)
            self._request(
                "PUT",
                f"/repos/{self.repo}/contents/{encoded_first}",
                {
                    "message": msg,
                    "content": base64.b64encode(first_content.encode("utf-8")).decode("ascii"),
                    "branch": self.branch,
                },
            )
            # Re-fetch branch head now that the initial commit exists so all remaining files land in 1 atomic commit
            ref_status, ref_data = self._request(
                "GET",
                f"/repos/{self.repo}/git/ref/heads/{ref_enc}",
                allow_empty_repo_409=True,
            )

        if remaining_files and ref_status == 200 and isinstance(ref_data, dict):
            parent_sha = ref_data["object"]["sha"]
            _, commit_data = self._request("GET", f"/repos/{self.repo}/git/commits/{parent_sha}")
            base_tree_sha = commit_data["tree"]["sha"]

            tree_entries = []
            for fname, content in remaining_files.items():
                tree_entries.append(
                    {
                        "path": f"{prefix}/{fname}",
                        "mode": "100644",
                        "type": "blob",
                        "content": content,
                    }
                )

            _, new_tree = self._request(
                "POST", f"/repos/{self.repo}/git/trees",
                {"base_tree": base_tree_sha, "tree": tree_entries}
            )

            _, new_commit = self._request(
                "POST", f"/repos/{self.repo}/git/commits",
                {
                    "message": msg,
                    "tree": new_tree["sha"],
                    "parents": [parent_sha],
                }
            )

            self._request(
                "PATCH", f"/repos/{self.repo}/git/refs/heads/{ref_enc}",
                {"sha": new_commit["sha"], "force": False}
            )

        elif remaining_files:
            for fname, content in remaining_files.items():
                repo_path = f"{prefix}/{fname}"
                _, existing_sha = self.get_remote_file_text(repo_path)
                payload = {
                    "message": msg,
                    "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
                    "branch": self.branch,
                }

                if existing_sha:
                    payload["sha"] = existing_sha

                encoded = self._encode_path(repo_path)
                self._request("PUT", f"/repos/{self.repo}/contents/{encoded}", payload)

        manifest["last_synced_uuid"] = manifest["sync_uuid"]
        save_local_manifest(project_dir, manifest)

        return manifest
