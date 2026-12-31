import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path

from src.backend.file_utils import (
    clear_folder,
    get_folder_names,
    resolve_assets_root,
    sanitize_filename,
    unique_filename,
    unzip_file,
    zip_folder,
)

SUPPORTED_FONT_EXTENSIONS = {".ttf", ".otf"}
DEFAULT_APP_FONT = "JuliaMono-Regular.ttf"
LEGACY_MIGRATED_APP_FONT = "Charis-Regular.ttf"


def default_app_data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.getenv("LOCALAPPDATA") or Path.home())
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.getenv("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))

    return base / "ConlangDictionary"


class ProjectManager:
    def __init__(
            self, app_data_root: str | Path | None = None, assets_root: str | Path | None = None,
            images_root: str | Path | None = None
    ):
        self.app_data_master_dir = Path(app_data_root) if app_data_root else default_app_data_dir()
        self.app_data_master_dir.mkdir(parents=True, exist_ok=True)
        self.assets_root = Path(assets_root) if assets_root else resolve_assets_root()
        self._images_root: Path | None = Path(images_root) if images_root else None
        self.ensure_settings_initialized()

    @property
    def settings_file(self) -> Path:
        return self.app_data_master_dir / "settings.json"

    # --- Global Settings ---

    def ensure_settings_initialized(self) -> dict:
        legacy_theme_file = self.app_data_master_dir / "dark_light_mode.txt"

        if legacy_theme_file.exists():
            try:
                ld_data = legacy_theme_file.read_text(encoding="utf-8").strip()
            except OSError:
                ld_data = "l"

            data = {
                "l/d": "d" if ld_data == "d" else "l",
                "font": LEGACY_MIGRATED_APP_FONT,
            }

            self.save_settings(data)

            try:
                legacy_theme_file.unlink()
            except OSError:
                pass

            return data

        if not self.settings_file.exists() or self.settings_file.stat().st_size == 0:
            data = {"l/d": "l", "font": DEFAULT_APP_FONT}
            self.save_settings(data)
            return data

        return self.load_settings()

    def load_settings(self) -> dict:
        if not self.settings_file.exists():
            return {"l/d": "l", "font": DEFAULT_APP_FONT}

        try:
            with open(self.settings_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                data.setdefault("l/d", "l")
                data.setdefault("font", DEFAULT_APP_FONT)
                return data
        except (OSError, json.JSONDecodeError):
            pass

        return {"l/d": "l", "font": DEFAULT_APP_FONT}

    def save_settings(self, data: dict):
        self.app_data_master_dir.mkdir(parents=True, exist_ok=True)
        with open(self.settings_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)

    def get_theme_mode(self) -> str:
        data = self.load_settings()
        return "dark" if data.get("l/d") == "d" else "light"

    def set_theme_mode(self, mode: str) -> str:
        normalized = "dark" if mode in ("dark", "d") else "light"
        data = self.load_settings()
        data["l/d"] = "d" if normalized == "dark" else "l"

        self.save_settings(data)

        return normalized

    def toggle_theme_mode(self) -> str:
        current = self.get_theme_mode()
        return self.set_theme_mode("light" if current == "dark" else "dark")

    def get_app_font(self) -> str:
        return self.load_settings().get("font", DEFAULT_APP_FONT)

    def set_app_font(self, font_name: str):
        data = self.load_settings()
        data["font"] = font_name
        self.save_settings(data)

    def get_ui_font_size(self) -> int:
        val = self.load_settings().get("ui_font_size", 11)
        try:
            return max(8, min(24, int(val)))
        except (TypeError, ValueError):
            return 11

    def set_ui_font_size(self, size: int) -> int:
        clamped = max(8, min(24, int(size)))
        data = self.load_settings()
        data["ui_font_size"] = clamped

        self.save_settings(data)

        return clamped

    def get_ui_zoom(self) -> int:
        val = self.load_settings().get("ui_zoom", 100)
        try:
            return max(75, min(175, int(val)))
        except (TypeError, ValueError):
            return 100

    def set_ui_zoom(self, zoom_percent: int) -> int:
        clamped = max(75, min(175, int(zoom_percent)))
        data = self.load_settings()
        data["ui_zoom"] = clamped

        self.save_settings(data)

        return clamped

    def get_github_sync_config(self) -> dict:
        raw = self.load_settings().get("github_sync", {})
        if not isinstance(raw, dict):
            raw = {}

        return {
            "token": str(raw.get("token", "")),
            "repo": str(raw.get("repo", "")),
            "branch": str(raw.get("branch", "main") or "main"),
            "base_path": str(raw.get("base_path", "conlang_projects") or "conlang_projects"),
        }

    def set_github_sync_config(self, config: dict) -> dict:
        clean = {
            "token": str(config.get("token", "")).strip(),
            "repo": str(config.get("repo", "")).strip().strip("/"),
            "branch": str(config.get("branch", "main")).strip() or "main",
            "base_path": str(config.get("base_path", "conlang_projects")).strip().strip("/") or "conlang_projects",
        }

        data = self.load_settings()
        data["github_sync"] = clean

        self.save_settings(data)

        return clean

    def get_app_font_path(self) -> Path | None:
        font_name = self.get_app_font()
        if not font_name:
            return None

        fonts_dir = self.assets_root / "font"
        candidate = fonts_dir / font_name
        if candidate.exists():
            return candidate

        if font_name.lower().endswith(".tff"):
            fixed = fonts_dir / (font_name[:-4] + ".ttf")
            if fixed.exists():
                return fixed

        return None

    # --- Recent Projects & Desktop Workspace State ---

    def get_recent_projects(self, limit: int = 8) -> list[str]:
        existing = set(self.list_projects())
        recent = self.load_settings().get("recent_projects", [])

        if not isinstance(recent, list):
            return []

        return [name for name in recent if isinstance(name, str) and name in existing][:limit]

    def record_recent_project(self, project_name: str, limit: int = 8):
        clean = (project_name or "").strip()
        if not clean:
            return

        data = self.load_settings()
        recent = [p for p in data.get("recent_projects", []) if isinstance(p, str) and p != clean]
        recent.insert(0, clean)
        data["recent_projects"] = recent[:limit]
        data["last_project"] = clean

        self.save_settings(data)

    def remove_recent_project(self, project_name: str):
        data = self.load_settings()
        recent = [p for p in data.get("recent_projects", []) if p != project_name]
        data["recent_projects"] = recent

        if data.get("last_project") == project_name:
            data["last_project"] = recent[0] if recent else ""

        self.save_settings(data)

    def get_last_project(self) -> str | None:
        name = self.load_settings().get("last_project")

        if isinstance(name, str) and name and self.project_exists(name):
            return name

        return None

    def get_auto_open_last_project(self) -> bool:
        return bool(self.load_settings().get("auto_open_last_project", False))

    def set_auto_open_last_project(self, enabled: bool):
        data = self.load_settings()
        data["auto_open_last_project"] = bool(enabled)
        self.save_settings(data)

    def get_desktop_state(self) -> dict:
        state = self.load_settings().get("desktop_state", {})
        return state if isinstance(state, dict) else {}

    def set_desktop_state(self, state: dict):
        data = self.load_settings()
        data["desktop_state"] = dict(state or {})
        self.save_settings(data)

    def clear_desktop_state(self):
        data = self.load_settings()
        data.pop("desktop_state", None)
        self.save_settings(data)

    def get_project_summary(self, name: str) -> dict:
        project_dir = self.get_project_dir(name)
        word_count = 0
        db_path = project_dir / "project.db"

        if db_path.exists():
            conn = None
            try:
                conn = sqlite3.connect(str(db_path))
                cur = conn.cursor()
                cur.execute("SELECT COUNT(*) FROM dictionary")
                row = cur.fetchone()

                if row:
                    word_count = int(row[0])
            except sqlite3.Error:
                word_count = 0
            finally:
                if conn is not None:
                    conn.close()

        return {
            "name": name,
            "word_count": word_count,
            "has_custom_font": self.get_custom_font_path(project_dir) is not None,
        }

    # --- Project Directories ---

    def list_projects(self) -> list[str]:
        return get_folder_names(self.app_data_master_dir)

    def project_exists(self, name: str) -> bool:
        return name.strip() in self.list_projects()

    def get_project_dir(self, name: str) -> Path:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Project name cannot be empty.")

        return self.app_data_master_dir / clean_name

    def create_project_dir(self, name: str) -> Path:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Project name cannot be empty.")

        if self.project_exists(clean_name):
            raise FileExistsError(f"Project '{clean_name}' already exists.")

        project_dir = self.get_project_dir(clean_name)
        project_dir.mkdir(parents=True, exist_ok=True)

        return project_dir

    def rename_project_dir(self, old_dir: str | Path, new_name: str) -> Path:
        clean_name = new_name.strip()
        if not clean_name:
            raise ValueError("Project name cannot be empty.")

        if self.project_exists(clean_name):
            raise FileExistsError(f"Project '{clean_name}' already exists.")

        new_dir = self.get_project_dir(clean_name)
        os.rename(Path(old_dir), new_dir)

        return new_dir

    def fork_project_dir(self, source_dir: str | Path, new_name: str) -> Path:
        clean_name = new_name.strip()
        if not clean_name:
            raise ValueError("Fork project name cannot be empty.")

        if self.project_exists(clean_name):
            raise FileExistsError(f"Project '{clean_name}' already exists.")

        src = Path(source_dir)
        if not src.exists():
            raise FileNotFoundError(f"Source project directory '{src}' does not exist.")

        new_dir = self.get_project_dir(clean_name)
        shutil.copytree(src, new_dir)
        inherited_manifest = new_dir / "manifest.json"

        if inherited_manifest.exists():
            try:
                inherited_manifest.unlink()
            except OSError:
                pass

        return new_dir

    def delete_project_dir(self, project_dir: str | Path):
        target = Path(project_dir)
        if target.exists():
            shutil.rmtree(target)

    # --- ZIP Import / Export ---

    def export_project_zip(self, project_dir: str | Path, output_zip: str | Path) -> Path:
        return zip_folder(project_dir, output_zip)

    def import_project_zip(self, zip_path: str | Path, overwrite: bool = False) -> tuple[str, Path]:
        zip_file = Path(zip_path)
        project_name = zip_file.stem
        target_dir = self.get_project_dir(project_name)

        if self.project_exists(project_name):
            if not overwrite:
                raise FileExistsError(f"A project named '{project_name}' already exists.")

            clear_folder(target_dir)

        unzip_file(zip_file, target_dir)

        return project_name, target_dir

    # --- Project Custom Font ---

    @staticmethod
    def get_custom_font_path(project_dir: str | Path | None) -> Path | None:
        if not project_dir:
            return None

        folder = Path(project_dir)

        for filename in ("font.ttf", "font.otf"):
            candidate = folder / filename
            if candidate.exists():
                return candidate

        return None

    @staticmethod
    def install_custom_font(project_dir: str | Path, src_font_path: str | Path) -> Path:
        src = Path(src_font_path)
        suffix = src.suffix.lower()

        if suffix not in SUPPORTED_FONT_EXTENSIONS:
            raise ValueError("Font file extension not supported. Use .ttf or .otf.")

        folder = Path(project_dir)
        folder.mkdir(parents=True, exist_ok=True)

        for other in ("font.ttf", "font.otf"):
            other_path = folder / other
            if other_path.exists():
                other_path.unlink()

        dest = folder / f"font{suffix}"
        shutil.copy2(src, dest)

        return dest

    @staticmethod
    def remove_custom_font(project_dir: str | Path):
        folder = Path(project_dir)
        for filename in ("font.ttf", "font.otf"):
            candidate = folder / filename
            if candidate.exists():
                candidate.unlink()

    # --- Shared App Assets ---

    def get_logo_path(self) -> Path | None:
        candidate = self.assets_root / "logo.png"
        return candidate if candidate.exists() else None

    def get_ipa_sounds_dir(self) -> Path:
        return self.assets_root / "ipa_sounds"

    def get_ipa_sound_path(self, symbol: str) -> Path | None:
        candidate = self.get_ipa_sounds_dir() / f"{symbol}.mp3"
        return candidate if candidate.exists() else None

    def get_app_fonts_dir(self) -> Path:
        fonts_dir = self.assets_root / "font"
        fonts_dir.mkdir(parents=True, exist_ok=True)
        return fonts_dir

    def list_app_fonts(self) -> list[str]:
        fonts_dir = self.assets_root / "font"
        if not fonts_dir.exists():
            return []

        return sorted(f.name for f in fonts_dir.iterdir() if f.is_file())

    def upload_app_font(self, src_font_path: str | Path) -> Path:
        src = Path(src_font_path)
        if src.suffix.lower() not in SUPPORTED_FONT_EXTENSIONS:
            raise ValueError("Font file extension not supported. Use .ttf or .otf.")

        fonts_dir = self.get_app_fonts_dir()
        dest = fonts_dir / src.name
        shutil.copy2(src, dest)

        return dest

    def get_images_dir(self) -> Path:
        images_dir = self._images_root if self._images_root else (self.assets_root / "imported_images")

        try:
            images_dir.mkdir(parents=True, exist_ok=True)
            return images_dir
        except OSError:
            fallback = self.app_data_master_dir / "imported_images"
            fallback.mkdir(parents=True, exist_ok=True)
            return fallback

    def list_images(self) -> list[str]:
        images_dir = self.get_images_dir()
        return sorted(f.name for f in images_dir.iterdir() if f.is_file())

    def import_image(self, src_path: str | Path) -> str:
        src = Path(src_path)
        dest_dir = self.get_images_dir()
        dest_name = unique_filename(dest_dir, src.name)
        shutil.copy2(src, dest_dir / dest_name)

        return dest_name

    def save_image_bytes(self, name: str, image_bytes: bytes, ext: str = ".png") -> str:
        safe_stem = sanitize_filename(name)
        dest_dir = self.get_images_dir()
        filename = unique_filename(dest_dir, f"{safe_stem}{ext}")

        with open(dest_dir / filename, "wb") as f:
            f.write(image_bytes)

        return filename

    def delete_image(self, image_name: str):
        target = self.get_images_dir() / image_name
        if target.exists():
            target.unlink()
