"""Lädt Paket-Dateien herunter, prüft Hashes und installiert sie plattformspezifisch."""

import hashlib
import os
import shutil
import stat
import subprocess
import sys
import urllib.request
from typing import Optional, List

from .config import get_bin_dir, get_install_dir, current_platform
from .pkg import Package


def ensure_dirs() -> None:
    os.makedirs(get_install_dir(), exist_ok=True)
    os.makedirs(get_bin_dir(), exist_ok=True)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dest: str) -> None:
    with urllib.request.urlopen(url, timeout=30) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)


def _copy_files(pkg: Package, pkg_dir: str, local_search_dirs: Optional[List[str]]) -> None:
    for file in pkg.files:
        target = os.path.join(pkg_dir, file.filename)

        if file.url:
            print(f"[herunterladen] {file.filename} ...")
            tmp = target + ".part"
            download(file.url, tmp)
            if file.sha256:
                actual = sha256_file(tmp)
                if actual != file.sha256:
                    os.remove(tmp)
                    raise RuntimeError(
                        f"Hash-Stimme nicht übereinstimmend für {file.filename}: "
                        f"erwartet {file.sha256}, erhalten {actual}"
                    )
            os.replace(tmp, target)

            # Ausführbar markieren bei Skripten/Binaries
            if file.filename.endswith((".sh", ".py", ".bin")) or pkg.installer == "binary":
                os.chmod(target, os.stat(target).st_mode | stat.S_IXUSR)
        else:
            # Lokale Datei suchen. Mögliche Layouts:
            #   <repo>/<datei>                   (direkt neben index.json)
            #   <repo>/packages/<name>/<datei>   (Paket-Unterverzeichnis)
            #   <repo>/<name>/<datei>
            source = None
            for d in local_search_dirs or []:
                for candidate in (
                    os.path.join(d, file.filename),
                    os.path.join(d, "packages", pkg.name, file.filename),
                    os.path.join(d, pkg.name, file.filename),
                ):
                    if os.path.isfile(candidate):
                        source = candidate
                        break
                if source is not None:
                    break
            if source is None and os.path.isfile(file.filename):
                source = file.filename

            if source is not None:
                print(f"[kopiere] {file.filename} ...")
                shutil.copy2(source, target)
                if file.filename.endswith((".sh", ".py", ".bin")):
                    os.chmod(target, os.stat(target).st_mode | stat.S_IXUSR)
            else:
                # NIEMALS eine leere Datei erzeugen – das wäre ein stiller Fehler.
                raise RuntimeError(
                    f"Quelle für '{file.filename}' nicht gefunden. "
                    f"Paket '{pkg.name}' hat weder eine Download-URL noch "
                    f"einen lokalen Dateiinhalt."
                )


def install_package(pkg: Package, force: bool = False, local_search_dirs: Optional[List[str]] = None) -> None:
    ensure_dirs()
    plat = current_platform()
    pkg_dir = os.path.join(get_install_dir(), f"{pkg.name}-{pkg.version}")

    if os.path.exists(pkg_dir) and not force:
        print(f"[übersprungen] {pkg.name} {pkg.version} ist bereits installiert")
        return

    os.makedirs(pkg_dir, exist_ok=True)

    try:
        _copy_files(pkg, pkg_dir, local_search_dirs)
    except Exception:
        # Kein halb installiertes Paket zurücklassen
        shutil.rmtree(pkg_dir, ignore_errors=True)
        raise

    # optionales Install-Skript ausführen
    if pkg.install_script:
        script_path = os.path.join(pkg_dir, pkg.install_script)
        if os.path.exists(script_path):
            os.chmod(script_path, os.stat(script_path).st_mode | stat.S_IXUSR)
            if script_path.endswith(".py"):
                subprocess.run([sys.executable, script_path], check=True)
            elif sys.platform == "win32":
                # .bat/.cmd brauchen cmd.exe, .sh existiert auf Windows nicht
                if script_path.endswith((".bat", ".cmd")):
                    subprocess.run([script_path], shell=True, check=True)
                else:
                    print(f"[warnung] Skript {pkg.install_script} wird auf Windows übersprungen")
            else:
                subprocess.run([script_path], check=True)

    # Binär-Wrapper in bin-Verzeichnis verknüpfen
    for file in pkg.files:
        if file.dest and os.path.isabs(file.dest):
            dest_dir = os.path.dirname(file.dest)
            os.makedirs(dest_dir, exist_ok=True)
            shutil.copy2(os.path.join(pkg_dir, file.filename), file.dest)
            os.chmod(file.dest, os.stat(file.dest).st_mode | stat.S_IXUSR)
        elif pkg.installer == "binary" and not file.dest:
            # Wrapper erstellen
            if sys.platform == "win32":
                # cmd.exe kennt kein "exec" -> .cmd-Wrapper ohne exec
                wrapper = os.path.join(get_bin_dir(), pkg.name + ".cmd")
                target_bin = os.path.join(pkg_dir, file.filename)
                with open(wrapper, "w", encoding="utf-8", newline="\r\n") as w:
                    w.write(f'@echo off\r\n"{target_bin}" %*\r\n')
            else:
                wrapper = os.path.join(get_bin_dir(), pkg.name)
                target_bin = os.path.join(pkg_dir, file.filename)
                with open(wrapper, "w", encoding="utf-8") as w:
                    w.write(f"#!/bin/sh\nexec \"{target_bin}\" \"$@\"\n")
                os.chmod(wrapper, 0o755)

    print(f"[installiert] {pkg.name} {pkg.version} installiert nach {pkg_dir}")


def uninstall_package(name: str, version: Optional[str] = None) -> List[str]:
    install_dir = get_install_dir()
    removed: List[str] = []

    if os.path.isdir(install_dir):
        for entry in os.listdir(install_dir):
            if entry.startswith(f"{name}-"):
                if version is None or entry.endswith(f"-{version}"):
                    shutil.rmtree(os.path.join(install_dir, entry))
                    removed.append(entry)

    # Wrapper entfernen (Unix ohne Endung, Windows mit .cmd)
    for wname in (name, name + ".cmd"):
        wrapper = os.path.join(get_bin_dir(), wname)
        if os.path.exists(wrapper):
            os.remove(wrapper)

    return removed