"""Pfad-Konfiguration pro Betriebssystem."""

import os
import sys

APP_NAME = "mark-os"

# ──────────────────────────────────────────────────────────────
# Standard-Repositories: sind ab Werk aktiv, KEIN repo add nötig.
# Per Umgebungsvariable überschreibbar (z. B. für eigene Server):
#   MARK_OS_REPO=https://mein-server.example.com
# ──────────────────────────────────────────────────────────────
_DEFAULT_URL = os.environ.get("MARK_OS_REPO", "https://mark-os-khb2.onrender.com").rstrip("/")

# Index der Beispiele-Pakete, die mit dem Paket mitgeliefert werden
_BUNDLED_INDEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.json")

DEFAULT_REPOS = [
    {"name": "mitgeliefert", "url": _BUNDLED_INDEX, "local": True},
    {"name": "online", "url": _DEFAULT_URL, "local": False},
]


def _user_base() -> str:
    if sys.platform == "win32":
        return os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
    if sys.platform == "darwin":
        return os.path.expanduser("~")
    return os.path.expanduser("~")


def get_cache_dir() -> str:
    if sys.platform == "win32":
        return os.path.join(_user_base(), APP_NAME, "cache")
    if sys.platform == "darwin":
        return os.path.expanduser(f"~/Library/Caches/{APP_NAME}")
    return os.path.expanduser(f"~/.cache/{APP_NAME}")


def get_data_dir() -> str:
    if sys.platform == "win32":
        return os.path.join(_user_base(), APP_NAME)
    if sys.platform == "darwin":
        return os.path.expanduser(f"~/Library/Application Support/{APP_NAME}")
    return os.path.expanduser(f"~/.local/share/{APP_NAME}")


def get_install_dir() -> str:
    return os.path.join(get_data_dir(), "packages")


def get_bin_dir() -> str:
    return os.path.join(get_data_dir(), "bin")


def get_config_file() -> str:
    return os.path.join(get_data_dir(), "config.json")


def get_repos_dir() -> str:
    return os.path.join(get_data_dir(), "repos")


def current_platform() -> str:
    p = sys.platform
    if p == "win32":
        return "windows"
    if p == "darwin":
        return "macos"
    return "linux"