"""Erstellt einen Archiv-Index (index.json) aus einem Verzeichnis mit Paket-Ordnern."""

import hashlib
import json
import os
import sys

from .pkg import Package


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def build_index(packages_dir: str, output: str) -> None:
    pkgs = []
    for entry in sorted(os.listdir(packages_dir)):
        pkg_file = os.path.join(packages_dir, entry, "pkg.json")
        if not os.path.isfile(pkg_file):
            continue
        with open(pkg_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        pkg = Package.from_dict(data)

        # Dateien hashen, falls sie lokal im Archiv-Ordner liegen
        new_files = []
        for file in pkg.files:
            local_path = os.path.join(packages_dir, entry, file.filename)
            if file.url and os.path.isfile(local_path):
                file.sha256 = sha256_file(local_path)
            new_files.append(file)
        pkg.files = new_files

        pkgs.append(pkg.to_dict())

    index = {"packages": pkgs}
    os.makedirs(os.path.dirname(output) or ".", exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)
    print(f"Index geschrieben: {output} ({len(pkgs)} Pakete)")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python -m mark_os.build_index <paketordner> <ausgabe.json>")
        sys.exit(1)
    build_index(sys.argv[1], sys.argv[2])