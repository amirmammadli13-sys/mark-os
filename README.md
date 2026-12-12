# mark-os

[![PyPI version](https://img.shields.io/pypi/v/mark-os-pkg?color=blue)](https://pypi.org/project/mark-os-pkg/)
[![Python versions](https://img.shields.io/pypi/pyversions/mark-os-pkg)](https://pypi.org/project/mark-os-pkg/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Ein plattformübergreifender Paketmanager für **Linux, Windows und macOS** mit:

* **Eigenem Online-Archiv** (FastAPI-Server + Neon-Datenbank)
* **Externe Repositories** (HTTP/HTTPS oder lokale Dateien)
* **Installieren / Entfernen / Auflisten / Suchen / Ausführen**
* **Abhängigkeitsauflösung** (inkl. Zykluserkennung)
* **Hash-Prüfung** (SHA-256) bei Downloads

---

## Installation (für andere Nutzer)

### Linux / macOS / Windows

```bash
pip install mark-os-pkg
```

Danach steht der Befehl **`mark-os`** zur Verfügung.

> **Warum `mark-os-pkg`?** Der reine Name `mark-os` war auf PyPI nicht
> verfügbar (zu ähnlich zum bestehenden Projekt `markos` – PyPI ignoriert
> bei der Prüfung Bindestriche). Der **Befehl** heißt trotzdem `mark-os`.

Falls `pip` sich wehrt (PEP 668 / „externally managed environment"), sauber
isoliert mit pipx:

```bash
pipx install mark-os-pkg
```

Oder direkt aus dem Repo:

```bash
pip install git+https://github.com/amirmammadli13-sys/mark-os.git
```

### Aus einer Wheel-Datei (ohne PyPI)

```bash
pip install mark_os_pkg-0.1.0-py3-none-any.whl
```

> Der Wheel ist `py3-none-any` – **eine Datei für alle drei Betriebssysteme**.

---

## Schnellstart

```bash
# Pakete suchen und installieren – das Online-Archiv ist ab Werk aktiv,
# KEIN repo add nötig (wie bei apt/pip/npm)
mark-os search tetris
mark-os install tetris

# Was ist installiert?
mark-os list

# Paket ausführen – ohne PATH-Eintrag, plattformübergreifend
mark-os run tetris
mark-os run calc-cli 5 + 3

# Entfernen
mark-os remove tetris

# Welche Quellen sind aktiv?
mark-os repo list
```

### Mitgelieferte Quellen

| Quelle | Inhalt | Ändern |
|---|---|---|
| `mitgeliefert` | Beispiele, die mit dem Paket kommen | `mark-os repo remove mitgeliefert` |
| `online` | Das öffentliche Archiv auf Render | `mark-os repo remove online` |

Zusätzliche eigene Archiven:

```bash
mark-os repo add firmen-intern https://archive.example.com
mark-os repo remove firmen-intern
```

Die Online-Quelle ist per Umgebungsvariable überschreibbar, ohne Codeänderung:

```bash
export MARK_OS_REPO=https://mein-eigener-server.example.com
```

### Warum kein `sudo`?

mark-os installiert bewusst **nur für den aktuellen Benutzer**:

| OS | Speicherort |
|---|---|
| Linux | `~/.local/share/mark-os/` |
| macOS | `~/Library/Application Support/mark-os/` |
| Windows | `%LOCALAPPDATA%\mark-os\` |

Mit `sudo` landeten Pakete stattdessen in `/root/` und wären für dich unbrauchbar.

### Startbefehle im PATH (optional)

Damit installierte Programme auch direkt (`tetris` statt `mark-os run tetris`) laufen:

**Linux** – in `~/.bashrc` ergänzen:
```bash
export PATH="$HOME/.local/share/mark-os/bin:$PATH"
```

**macOS** – in `~/.zshrc` ergänzen:
```bash
export PATH="$HOME/Library/Application Support/mark-os/bin:$PATH"
```

**Windows** – Umgebungsvariable `Path` erweitern:
```
%LOCALAPPDATA%\mark-os\bin
```

---

## Eigenes Archiv betreiben (für mehrere Nutzer)

Der Server teilt ein Archiv mit allen. Andere Nutzer brauchen dafür **keinen**
`repo add` – die URL steht als Standard im Paket (`MARK_OS_REPO` überschreibt sie).

```bash
cd server
pip install -r requirements.txt
uvicorn main:app --port 8000
```

Lokal testen: http://localhost:8000 (Web-UI), http://localhost:8000/docs (API)

### Pakete hochladen

**Lesen ist öffentlich, Schreiben nicht.** Alle schreibenden Endpunkte
verlangen ein Bearer-Token aus der Env-Variable `ARCHIVE_TOKEN`. Ist sie
nicht gesetzt, ist das Archiv schreibgeschützt (Fail-Closed).

```bash
export ARCHIVE_TOKEN="$(openssl rand -hex 24)"

# Alle lokalen Beispiele mit Inhalt ins Archiv laden
python server/seed.py --url http://localhost:8000

# Oder gezielt über die API
curl -X POST http://localhost:8000/packages \
  -H "Authorization: Bearer $ARCHIVE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"mein-paket","version":"1.0.0","description":"...",
       "platforms":["linux","windows","macos"],
       "files":[{"filename":"main.py","content":"print('hi')"}]}'
```

### API-Endpunkte

| Endpunkt | Beschreibung | Zugriff |
|---|---|---|
| `GET /` | Web-UI | öffentlich |
| `GET /packages` | Alle Pakete (`?search=`, `?platform=`) | öffentlich |
| `GET /packages/{name}` | Ein Paket | öffentlich |
| `POST /packages` | Paket hochladen (inkl. `content`) | **Token** |
| `DELETE /packages/{name}` | Paket entfernen | **Token** |
| `GET /files/{name}/{filename}` | **Dateiinhalt** – das eigentliche Archiv | öffentlich |
| `GET /index.json` | CLI-kompatibler Archiv-Index (mit Download-URLs) | öffentlich |
| `GET /search?q=` | Suchen | öffentlich |
| `GET /docs` | Interaktive API-Doku | öffentlich |
| `GET /health` | Health-Check | öffentlich |

`POST /repos` und `POST /repos/{name}/sync` ebenfalls nur mit Token.

### Sicherheit

Der Archiv-Index kommt von einem Server und steuert, wohin der CLI schreibt.
Beide Seiten prüfen deshalb jedes Ziel:

| Maßnahme | CLI (`mark_os/install.py`) | Server (`server/schemas.py`) |
|---|---|---|
| Path-Traversal (`../../.bashrc`) | `_safe_join` / `_check_inside` prüfen jeden Pfad | `filename`, `dest`, `install_script` verwerfen `..` |
| Paketname/Version in Pfaden | `_safe_name`: nur `A-Za-z0-9._-` | gleiche Regel per Pydantic |
| `dest` | nur relativ zum Datenverzeichnis | absolute Pfade abgelehnt |
| Integrität | SHA-256 wird bei jedem Download geprüft | Hash wird beim Anlegen berechnet und gegen den Inhalt geprüft |
| Schreibschutz | – | `Authorization: Bearer <ARCHIVE_TOKEN>` |

Ohne gültigen Hash bricht die Installation ab und das halbe Paket wird
entfernt.

### Deployment (kostenlos)

| Dienst | Zweck | Kosten |
|---|---|---|
| **Render.com** | FastAPI-Server + gratis `*.onrender.com` | Free-Tier |
| **Neon.tech** | PostgreSQL | Free-Tier |

`Dockerfile` und `render.yaml` liegen im Repo – Render deployed direkt daraus.
Als Env-Variablen eintragen:

| Variable | Inhalt |
|---|---|
| `DATABASE_URL` | Neon-PostgreSQL-Verbindung |
| `ARCHIVE_TOKEN` | `openssl rand -hex 24` – nötig zum Hochladen von Paketen |

---

## Paket-Format (`pkg.json`)

```
mein-paket/
├── pkg.json
└── mein-programm.py
```

```json
{
  "name": "mein-paket",
  "version": "1.0.0",
  "description": "Ein Beispielprogramm",
  "depends": ["anderes-paket"],
  "platforms": ["linux", "windows", "macos"],
  "files": [
    {
      "url": "https://mein-server.org/mein-paket-1.0.0.tar.gz",
      "filename": "mein-programm.py",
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

| Feld | Bedeutung |
|---|---|
| `depends` | Pakete, die zuerst installiert werden |
| `platforms` | Erlaubte Plattformen (fehlt die Angabe: alle) |
| `files[].url` | Download-URL; `null` = lokale Datei aus dem Archiv |
| `files[].dest` | Absoluter Zielpfad; `null` = nur in Paketordner |
| `installer` | `script`, `binary`, `zip`, `python` |
| `install_script` | Optionales Skript nach dem Download |

**Windows-Hinweis:** `curses`-Programme (wie Tetris) tragen
`"platforms": ["linux", "macos"]` – auf Windows lehnt der Resolver sie
automatisch ab, statt sie fehlschlagen zu lassen.

### Archiv-Index erzeugen

```bash
python -m mark_os.build_index ./meine_pakete ./index.json
```

---

## Entwicklung

```bash
git clone https://github.com/amirmammadli13-sys/mark-os.git
cd mark-os
pip install -e .
mark-os --help
```

Neues Paket ins eigene Archiv:

```bash
mkdir -p mark_os/packages/neues-paket
# pkg.json + Programmdatei ablegen
python -m mark_os.build_index mark_os/packages mark_os/index.json
```

### Neues Release veröffentlichen

```bash
# Version in mark_os/__init__.py erhöhen
vim mark_os/__init__.py

# Bauen und prüfen (TMPDIR zuerst, sonst scheitert build an vollem /tmp)
TMPDIR=$HOME/tmp python -m build
TMPDIR=$HOME/tmp python -m twine check dist/*

# Hochladen (Token von https://pypi.org/manage/account/token/)
TWINE_USERNAME=__token__ TWINE_PASSWORD=pypi-... python -m twine upload dist/*

# Nur bei Serveränderungen: Pakete neu einspielen (berechnet die Hashes neu)
ARCHIVE_TOKEN=$(cat ~/.config/mark-os/archive_token) python server/seed.py --prune
```

Nach dem Upload gilt: erst mit `--no-cache-dir` testen, sonst liefert pip
eventuell noch die alte Version aus dem Cache.

> **Hinweis:** Wenn `/tmp` (tmpfs) voll ist, mit `TMPDIR=$HOME/tmp` bauen.

---

## Architektur

```
mark_os/
├── mark_os/
│   ├── main.py          # Befehlszeile (install/remove/list/search/run/repo)
│   ├── config.py        # OS-spezifische Pfade
│   ├── pkg.py           # Paket-Datenmodell
│   ├── repo.py          # Index-Laden (lokal / HTTP)
│   ├── resolve.py       # Abhängigkeitsauflösung
│   ├── install.py       # Download, Hash, Installation, Wrapper
│   └── build_index.py   # Index-Generator
├── server/              # FastAPI-Online-Archiv
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   └── database.py
├── Dockerfile
├── render.yaml
├── setup.py
└── README.md
```

## Lizenz

MIT
