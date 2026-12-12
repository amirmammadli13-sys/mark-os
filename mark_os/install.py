"""Lädt Paket-Dateien herunter, prüft Hashes und installiert sie plattformspezifisch."""

import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
import urllib.request
from typing import Optional, List

from .config import get_bin_dir, get_data_dir, get_install_dir, current_platform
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


# ──────────────────────────────────────────────────────────────
# Pfad-Sicherheit
#
# Ein index.json kommt von einem fremden Server. Ohne Prüfung könnte
#   "filename": "../../../../../.bashrc"
# eine Datei außerhalb des Paketverzeichnisses schreiben. Deshalb wird
# JEDER Zielpfad vor der Verwendung auf Aufenthaltsort geprüft.
# ──────────────────────────────────────────────────────────────
def _check_inside(base_dir: str, candidate: str, what: str) -> str:
    """Prüft, dass `candidate` innerhalb von `base_dir` liegt, und liefert den
    aufgelösten Pfad zurück. Wirft RuntimeError bei einem Versuch zu entkommen."""
    if not candidate or not candidate.strip():
        raise RuntimeError(f"{what} darf nicht leer sein")
    if "\x00" in candidate:
        raise RuntimeError(f"{what} enthält ein Null-Byte")

    base = os.path.realpath(base_dir)
    target = os.path.realpath(candidate)

    if target != base and not target.startswith(base + os.sep):
        raise RuntimeError(
            f"{what} '{candidate}' liegt außerhalb von '{base}' – "
            f"abgelehnt (Pfad-Traversal)"
        )
    return target


def _safe_join(base_dir: str, relative: str, what: str) -> str:
    """Hängt `relative` an `base_dir` an und stellt sicher, dass das Ergebnis
    innerhalb von `base_dir` bleibt (kein '..', kein absoluter Pfad)."""
    if not relative or not relative.strip():
        raise RuntimeError(f"{what} darf nicht leer sein")
    if "\x00" in relative:
        raise RuntimeError(f"{what} enthält ein Null-Byte")
    if os.path.isabs(relative):
        raise RuntimeError(f"{what} darf kein absoluter Pfad sein: '{relative}'")
    # Windows-Laufwerk (C:\...) auch auf POSIX abfangen
    if len(relative) >= 2 and relative[1] == ":":
        raise RuntimeError(f"{what} darf kein Laufwerks-Pfad sein: '{relative}'")

    parts = relative.replace("\\", "/").split("/")
    if any(p == ".." for p in parts):
        raise RuntimeError(
            f"{what} '{relative}' enthält '..' – abgelehnt (Pfad-Traversal)"
        )

    return _check_inside(base_dir, os.path.join(base_dir, relative), what)


# Paket- und Versionnamen dürfen nur harmlose Zeichen enthalten – sie fließen
# direkt in Verzeichnis- und Wrapper-Pfade ein.
_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]{0,98}[A-Za-z0-9])?$")


def _safe_name(value: str, what: str) -> str:
    """Prüft einen Paket-/Versionsnamen. Wirft RuntimeError bei '..',
    Pfad-Trennern, Leerzeichen oder sonstigen unzulässigen Zeichen."""
    if not value:
        raise RuntimeError(f"{what} darf nicht leer sein")
    if not _SAFE_NAME_RE.match(value):
        raise RuntimeError(
            f"{what} '{value}' ist ungültig – erlaubt sind nur Buchstaben, "
            f"Zahlen sowie . _ - (kein '/', '\\', '..' oder Leerzeichen)"
        )
    return value


def _copy_files(pkg: Package, pkg_dir: str, local_search_dirs: Optional[List[str]]) -> None:
    for file in pkg.files:
        # Harte Prüfung: kein '..', kein absoluter Pfad, bleibt in pkg_dir
        target = _safe_join(pkg_dir, file.filename, f"Dateiname in '{pkg.name}'")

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

            # Hinweis: kein Fallback auf das aktuelle Arbeitsverzeichnis.
            # Installationen dürfen nicht davon abhängen, wo man startet.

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

    # Namen zuerst prüfen – sie fließen in Verzeichnis- und Wrapper-Pfade ein
    _safe_name(pkg.name, "Paketname")
    _safe_name(pkg.version, "Version")
    pkg_dir = os.path.join(get_install_dir(), f"{pkg.name}-{pkg.version}")
    _check_inside(get_install_dir(), pkg_dir, "Paketverzeichnis")

    if os.path.exists(pkg_dir) and not force:
        print(f"[übersprungen] {pkg.name} {pkg.version} ist bereits installiert")
        return

    os.makedirs(pkg_dir, exist_ok=True)

    try:
        _copy_files(pkg, pkg_dir, local_search_dirs)

        # optionales Install-Skript ausführen
        if pkg.install_script:
            script_path = _safe_join(pkg_dir, pkg.install_script, "Install-Skript")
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
            if file.dest:
                # dest ist IMMER relativ zum Datenverzeichnis.
                # Absolute Pfade werden abgelehnt: in einem Archiv, das viele
                # Nutzer verwenden, ist ein absoluter Pfad sowieso falsch
                # (jeder hat anderen Home-Pfad) – und er wäre ein schreibender
                # Angriff auf beliebige Dateien.
                if os.path.isabs(file.dest) or file.dest.startswith("~"):
                    raise RuntimeError(
                        f"dest für '{file.filename}' muss relativ zum "
                        f"Datenverzeichnis sein, nicht absolut: '{file.dest}'"
                    )
                dest_path = _safe_join(
                    get_data_dir(), file.dest, f"Zielpfad für '{file.filename}'"
                )
                os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                shutil.copy2(
                    _safe_join(pkg_dir, file.filename, "Quelldatei"), dest_path
                )
                os.chmod(dest_path, os.stat(dest_path).st_mode | stat.S_IXUSR)
            elif pkg.installer == "binary":
                # Wrapper erstellen
                if sys.platform == "win32":
                    # cmd.exe kennt kein "exec" -> .cmd-Wrapper ohne exec
                    wrapper = _safe_join(get_bin_dir(), pkg.name + ".cmd", "Wrapper")
                    target_bin = os.path.join(pkg_dir, file.filename)
                    with open(wrapper, "w", encoding="utf-8", newline="\r\n") as w:
                        w.write(f'@echo off\r\n"{target_bin}" %*\r\n')
                else:
                    wrapper = _safe_join(get_bin_dir(), pkg.name, "Wrapper")
                    target_bin = os.path.join(pkg_dir, file.filename)
                    with open(wrapper, "w", encoding="utf-8") as w:
                        w.write(f"#!/bin/sh\nexec \"{target_bin}\" \"$@\"\n")
                    os.chmod(wrapper, 0o755)

    except Exception:
        # Kein halb installiertes Paket zurücklassen
        shutil.rmtree(pkg_dir, ignore_errors=True)
        raise

    print(f"[installiert] {pkg.name} {pkg.version} installiert nach {pkg_dir}")


def uninstall_package(name: str, version: Optional[str] = None) -> List[str]:
    install_dir = get_install_dir()
    removed: List[str] = []

    # Namen prüfen – sonst könnte 'mark-os remove ../../x' eine beliebige
    # Datei löschen (der Wrapper-Pfad wird aus dem Namen gebaut).
    _safe_name(name, "Paketname")
    if version:
        _safe_name(version, "Version")

    if os.path.isdir(install_dir):
        for entry in os.listdir(install_dir):
            if entry.startswith(f"{name}-"):
                if version is None or entry.endswith(f"-{version}"):
                    target = _check_inside(
                        install_dir, os.path.join(install_dir, entry), "Ziel"
                    )
                    shutil.rmtree(target)
                    removed.append(entry)

    # Wrapper entfernen (Unix ohne Endung, Windows mit .cmd)
    for wname in (name, name + ".cmd"):
        wrapper = _safe_join(get_bin_dir(), wname, "Wrapper")
        if os.path.exists(wrapper):
            os.remove(wrapper)

    return removed