import os
import re
import shutil
import sys
import zipfile
from pathlib import Path


def zip_folder(source_folder, output_filename):
    """Zips a specified folder into a .zip archive."""
    source_folder = Path(source_folder)
    output_path = Path(output_filename)
    base_name = str(output_path.with_suffix("")) if output_path.suffix.lower() == ".zip" else str(output_path)
    archive_path = shutil.make_archive(base_name, "zip", str(source_folder))
    return Path(archive_path)


def unzip_file(zip_filepath, extract_to_dir):
    """Unzips a .zip file to a target directory."""
    extract_path = Path(extract_to_dir)
    extract_path.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_filepath, "r") as zf:
        zf.extractall(extract_path)


def get_folder_names(directory_path):
    """Returns a sorted list of names of all immediate subfolders in a directory."""
    directory = Path(directory_path)
    if not directory.exists() or not directory.is_dir():
        return []
    return sorted(item.name for item in directory.iterdir() if item.is_dir())


def clear_folder(folder_path):
    """Removes all files and subdirectories inside folder_path."""
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        return
    for item in folder.iterdir():
        if item.is_file() or item.is_symlink():
            item.unlink()
        elif item.is_dir():
            shutil.rmtree(item)


def unique_filename(directory, filename):
    """Returns a filename that does not yet exist in directory."""
    directory = Path(directory)
    stem, ext = os.path.splitext(filename)
    candidate = filename
    counter = 1
    while (directory / candidate).exists():
        candidate = f"{stem}_{counter}{ext}"
        counter += 1
    return candidate


def sanitize_filename(name):
    """Sanitizes user-provided text for safe use as a filename stem."""
    cleaned = re.sub(r"[^A-Za-z0-9_\-]+", "_", name.strip())
    return cleaned or "file"


def get_correct_path(relative_path):
    """Gets the absolute path to a file, whether running as a script or a packaged executable."""
    if getattr(sys, "frozen", False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


def resolve_assets_root(start_path=None):
    """Resolves the project's assets directory without brittle string splitting."""
    candidates = []
    if start_path is not None:
        base = Path(start_path).resolve()
        candidates.extend([base / "assets", base.parent / "assets", base.parent.parent / "assets"])

    here = Path(__file__).resolve()
    # src/backend/file_utils.py -> parents: [backend, src, project_root, ...]
    for parent in here.parents:
        candidates.append(parent / "assets")

    candidates.append(Path(get_correct_path("assets")))
    candidates.append(Path.cwd() / "assets")

    for candidate in candidates:
        if candidate.exists() and candidate.is_dir():
            return candidate

    # Default to sibling of src/ (project_root/assets)
    return here.parents[2] / "assets"
