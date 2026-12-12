"""Pfad-Konfiguration pro Betriebssystem."""

import os
import sys

APP_NAME = "mark-os"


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