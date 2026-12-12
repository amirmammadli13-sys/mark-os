"""Lädt die lokalen Beispiele-Pakete MIT Dateiinhalt ins Online-Archiv.

Ohne Inhalte kann der CLI nichts herunterladen – das Archiv wäre nur
Metadaten. Dieses Skript liest mark_os/packages/<name>/pkg.json, liest die
zugehörigen Quelldateien und schickt beides an den Server.

Usage:
    export ARCHIVE_TOKEN=...                # vom Server (ENV-Variable)
    python server/seed.py                   # Standard: Render-URL
    python server/seed.py --url http://127.0.0.1:8010
    python server/seed.py --prune           # entfernt Pakete, die lokal nicht mehr existieren

Der Server verlangt für Schreibzugriffe ein Bearer-Token (ARCHIVE_TOKEN).
Lesen (index.json, /packages, /files) bleibt öffentlich.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGES_DIR = os.path.join(os.path.dirname(HERE), "mark_os", "packages")
DEFAULT_URL = os.environ.get("MARK_OS_REPO", "https://mark-os-khb2.onrender.com").rstrip("/")


def load_local_packages():
    """Liefert [(pkg_dict, {filename: inhalt}), ...] aus dem packages/-Verzeichnis."""
    result = []
    if not os.path.isdir(PACKAGES_DIR):
        raise SystemExit(f"Paketverzeichnis nicht gefunden: {PACKAGES_DIR}")

    for entry in sorted(os.listdir(PACKAGES_DIR)):
        pkg_dir = os.path.join(PACKAGES_DIR, entry)
        meta_path = os.path.join(pkg_dir, "pkg.json")
        if not os.path.isfile(meta_path):
            continue

        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)

        contents = {}
        for file in meta.get("files", []):
            filename = file.get("filename")
            if not filename or file.get("url"):
                continue
            src = os.path.join(pkg_dir, filename)
            if not os.path.isfile(src):
                raise SystemExit(
                    f"[fehler] {meta['name']}: Quelldatei fehlt – {src}"
                )
            with open(src, encoding="utf-8", errors="surrogateescape") as f:
                contents[filename] = f.read()

        # Inhalte in die Datei-Liste übernehmen
        for file in meta.get("files", []):
            if file.get("filename") in contents:
                file["content"] = contents[file["filename"]]
            file.pop("url", None)  # eigener /files/-Endpunkt statt Fremd-URL

        result.append((meta, contents))
    return result


def _token() -> str:
    return os.environ.get("ARCHIVE_TOKEN", "").strip()


def post_json(url, payload, method="POST"):
    headers = {"Content-Type": "application/json"}
    token = _token()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method=method,
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.read().decode("utf-8")


def get_json(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    ap = argparse.ArgumentParser(description="Pakete ins Online-Archiv laden")
    ap.add_argument("--url", default=DEFAULT_URL, help="Archiv-Base-URL")
    ap.add_argument("--prune", action="store_true",
                    help="Pakete entfernen, die lokal nicht mehr existieren")
    args = ap.parse_args()

    print(f"Archiv: {args.url}")
    if not _token():
        print(
            "[warnung] ENV-Variable ARCHIVE_TOKEN ist nicht gesetzt – "
            "der Server lehnt Schreibzugriffe ab (Fail-Closed)."
        )
    try:
        health = get_json(f"{args.url}/health")
        print(f"Health: {health}")
    except Exception as e:
        raise SystemExit(f"[fehler] Server nicht erreichbar: {e}")

    local = load_local_packages()
    print(f"Lokale Pakete: {', '.join(m['name'] for m, _ in local)}\n")

    try:
        _sync(args, local)
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = json.loads(e.read().decode("utf-8")).get("detail", "")
        except Exception:
            pass
        raise SystemExit(f"[fehler] HTTP {e.code}: {detail or e.reason}")

    # Ergebnis prüfen
    index = get_json(f"{args.url}/index.json")
    print(f"\nindex.json: {len(index['packages'])} Paket(e)")
    for p in index["packages"]:
        for f in p["files"]:
            print(
                f"  {p['name']} {p['version']}: {f['filename']} "
                f"-> {f.get('url') or '(ohne URL)'}"
                + (f"  sha256={f.get('sha256', '')[:12]}…" if f.get("sha256") else "  sha256=FEHLT")
            )


def _sync(args, local):
    for meta, contents in local:
        name, version = meta["name"], meta["version"]

        # Vorhandene Versionen löschen, damit der POST nicht doppelt anlegt
        try:
            existing = get_json(f"{args.url}/packages/{name}")
        except urllib.error.HTTPError:
            existing = []
        for old in existing:
            post_json(f"{args.url}/packages/{old['name']}", {}, method="DELETE")

        status, body = post_json(f"{args.url}/packages", meta)
        files = ", ".join(f"{fn} ({len(c)} Bytes)" for fn, c in contents.items())
        print(f"  [{status}] {name} {version}  ->  {files}")

    if args.prune:
        remote = get_json(f"{args.url}/packages")
        local_names = {m["name"] for m, _ in local}
        for pkg in remote:
            if pkg["name"] not in local_names:
                post_json(f"{args.url}/packages/{pkg['name']}", {}, method="DELETE")
                print(f"  [gelöscht] {pkg['name']} (nur noch remote vorhanden)")


if __name__ == "__main__":
    main()
