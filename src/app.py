"""Backwards-compatible entry point shim for the desktop build.

The desktop UI now lives in src/frontend/desktop/ and shares src/backend/
with the mobile build in src/frontend/mobile/.
"""

from src.frontend.desktop.app import ConlangDictionaryApp, run_desktop_app

__all__ = ["ConlangDictionaryApp", "run_desktop_app"]

if __name__ == "__main__":
    run_desktop_app()
