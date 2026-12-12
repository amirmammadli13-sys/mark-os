# mark-os

Ein plattformübergreifender Paketmanager für **Linux, Windows und macOS** mit:

* **Eigenem Archiv** (eigene `index.json`)
* **Externe Repositories** (HTTP/HTTPS oder lokale Dateien)
* **Installieren / Entfernen / Auflisten / Suchen**
* **Abhängigkeitsauflösung** (inkl. Zykluserkennung)
* **Hash-Prüfung** (SHA-256) bei Downloads

## Installation

```bash
cd /home/amir/pkgman
pip install .
```

Danach ist der Befehl `mark-os` verfügbar.

## Erste Schritte

### 1. Eigenes Archiv einrichten
Das Repository legt standardmäßig ein lokales Archiv unter `~/.local/share/mark-os/index.json` (Linux) an.  
Du kannst eigene Pakete darin ablegen und mit `build_index` einen Index erzeugen:

```bash
python -m mark_os.build_index ./meine_pakete ~/.local/share/mark-os/index.json
```

### 2. Paket installieren
```bash
mark-os install hello-cli
mark-os install calc editor
```

### 3. Paket entfernen
```bash
mark-os remove hello-cli
mark-os remove calc --version 1.2.0
```

### 4. Installierte Pakete auflisten
```bash
mark-os list
```

### 5. In Repos suchen
```bash
mark-os search texteditor
```

### 6. Externes Repository hinzufügen
```bash
mark-os repo add mein-repo https://mein-server.org/repo/index.json
mark-os repo list
```

## Paket-Format (pkg.json)

Ein Paketordner sieht so aus:

```
mein-paket/
├── pkg.json
└── mein-binary
```

`pkg.json` Beispiel:

```json
{
  "name": "mein-paket",
  "version": "1.0.0",
  "description": "Ein Beispielprogramm",
  "depends": [],
  "platforms": ["linux", "windows", "macos"],
  "files": [
    {
      "url": "https://mein-server.org/mein-paket-1.0.0.tar.gz",
      "filename": "mein-binary",
      "sha256": "...",
      "dest": null
    }
  ],
  "installer": "binary",
  "install_script": null,
  "homepage": "https://mein-server.org",
  "license": "MIT"
}
```

* `depends` — Liste von Paketnamen, die zuerst installiert werden müssen.
* `platforms` — Plattformen, auf denen das Paket läuft. Fehlt die Angabe, sind alle erlaubt.
* `files` — Zu herunterladende Dateien. `url` kann leer sein für lokale Platzhalter.
* `dest` — Absoluter Zielpfad bei Installation. `null` bedeutet: nur in den Paketordner entpacken.
* `installer` — `script`, `binary`, `zip` oder `python`.
* `install_script` — optionales Skript, das nach dem Download ausgeführt wird.

## Architektur

```
mark_os/
├── mark_os/
│   ├── main.py          # Befehlszeile (argparse)
│   ├── config.py        # OS-spezifische Pfade
│   ├── pkg.py           # Paket-Datenmodell
│   ├── repo.py          # Index-Laden (lokal / HTTP)
│   ├── resolve.py       # Abhängigkeitsauflösung
│   ├── install.py       # Download, Hash, Installation
│   └── build_index.py   # Index-Generator für eigene Archive
├── setup.py
└── README.md
```

## Lizenz

MIT