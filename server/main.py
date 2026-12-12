"""mark-os Web-Server – FastAPI für Online-Paketverwaltung."""

import json
import os
from typing import List, Optional

import base64
import hashlib
import secrets
from typing import Optional

from fastapi import (
    FastAPI, Depends, HTTPException, Query, UploadFile, File, Body, Request, Header,
)
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import or_

from database import engine, get_db, Base
from models import Package, Repository
from schemas import (
    PackageCreate, PackageOut, RepositoryCreate, RepositoryOut,
    IndexExport, SearchResponse,
)

# Tabellen anlegen
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="mark-os Server",
    description="Online-Paketmanager für mark-os CLI",
    version="1.0.0",
)


# ──────────────────────────────────────────────
# Schreibschutz
#
# Lesen (index.json, /packages, /files) muss öffentlich sein – davon hängt
# jede Installation ab. SCHREIBEN aber nicht: Ohne Token könnte jeder
# Pakete ins Archiv laden und damit beliebige Dateien auf den Rechnern
# aller Nutzer ausspielen, die dieses Archiv verwenden.
# ──────────────────────────────────────────────
ARCHIVE_TOKEN = os.environ.get("ARCHIVE_TOKEN", "").strip()


def require_write_access(authorization: Optional[str] = Header(None)):
    """Depends() für alle schreibenden Endpunkte. Fail-closed: ohne
    gesetztes ARCHIVE_TOKEN bleibt das Archiv schreibgeschützt."""
    if not ARCHIVE_TOKEN:
        raise HTTPException(
            503,
            "Archiv ist schreibgeschützt: ENV-Variable ARCHIVE_TOKEN ist nicht gesetzt.",
        )
    if not authorization:
        raise HTTPException(
            401, "Authorization fehlt. Erwartet: 'Authorization: Bearer <token>'"
        )
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer" or not secrets.compare_digest(
        value.encode("utf-8"), ARCHIVE_TOKEN.encode("utf-8")
    ):
        raise HTTPException(403, "Ungültiges Token")
    return True


# ──────────────────────────────────────────────
# Health-Check
# ──────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "service": "mark-os"}


# ──────────────────────────────────────────────
# Pakete
# ──────────────────────────────────────────────
@app.get("/packages", response_model=List[PackageOut])
def list_packages(
    search: Optional[str] = Query(None, description="Suchbegriff"),
    platform: Optional[str] = Query(None, description="Plattform-Filter"),
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    q = db.query(Package)
    if search:
        q = q.filter(
            or_(
                Package.name.ilike(f"%{search}%"),
                Package.description.ilike(f"%{search}%"),
            )
        )
    if platform:
        q = q.filter(Package.platforms.contains([platform]))
    return q.offset(skip).limit(limit).all()


@app.get("/packages/{name}", response_model=List[PackageOut])
def get_package(name: str, db: Session = Depends(get_db)):
    pkgs = db.query(Package).filter(Package.name == name).all()
    if not pkgs:
        raise HTTPException(404, f"Paket '{name}' nicht gefunden")
    return pkgs


@app.get("/packages/{name}/latest", response_model=PackageOut)
def get_latest(name: str, db: Session = Depends(get_db)):
    pkg = (
        db.query(Package)
        .filter(Package.name == name)
        .order_by(Package.created_at.desc())
        .first()
    )
    if not pkg:
        raise HTTPException(404, f"Paket '{name}' nicht gefunden")
    return pkg


@app.post("/packages", response_model=PackageOut, status_code=201)
def create_package(
    pkg: PackageCreate,
    db: Session = Depends(get_db),
    _auth: bool = Depends(require_write_access),
):
    # Repository finden oder anlegen
    repo = db.query(Repository).filter(Repository.name == pkg.repository).first()
    if not repo:
        repo = Repository(name=pkg.repository, url="", is_local=True)
        db.add(repo)
        db.flush()

    # SHA-256 nachträglich berechnen bzw. gegen den Inhalt prüfen.
    # Ohne Hash ist die Integritätsprüfung des CLI wirkungslos.
    files = []
    for f in pkg.files:
        d = f.model_dump()
        expected = None
        if d.get("content") is not None:
            expected = hashlib.sha256(d["content"].encode("utf-8")).hexdigest()
        elif d.get("content_b64"):
            expected = hashlib.sha256(base64.b64decode(d["content_b64"])).hexdigest()

        if expected is not None:
            if d.get("sha256") and d["sha256"].lower() != expected:
                raise HTTPException(
                    400,
                    f"sha256 für '{d['filename']}' stimmt nicht mit dem Inhalt überein "
                    f"(erwartet {expected})",
                )
            d["sha256"] = expected
        files.append(d)

    new_pkg = Package(
        name=pkg.name,
        version=pkg.version,
        description=pkg.description,
        depends=pkg.depends,
        platforms=pkg.platforms,
        files=files,
        installer=pkg.installer,
        install_script=pkg.install_script,
        homepage=pkg.homepage,
        license=pkg.license,
        repository_id=repo.id,
    )
    db.add(new_pkg)
    db.commit()
    db.refresh(new_pkg)
    return new_pkg


@app.post("/packages/{name}/download")
def increment_download(name: str, db: Session = Depends(get_db)):
    pkg = db.query(Package).filter(Package.name == name).order_by(Package.created_at.desc()).first()
    if not pkg:
        raise HTTPException(404)
    pkg.downloads += 1
    db.commit()
    return {"name": name, "downloads": pkg.downloads}


# ──────────────────────────────────────────────
# Datei-Auslieferung – das eigentliche Archiv
# ──────────────────────────────────────────────
@app.get("/files/{name}/{filename}")
def get_package_file(name: str, filename: str, db: Session = Depends(get_db)):
    """Liefert den Dateiinhalt eines Pakets (Klartext oder Base64-Binär)."""
    pkg = (
        db.query(Package)
        .filter(Package.name == name)
        .order_by(Package.created_at.desc())
        .first()
    )
    if not pkg:
        raise HTTPException(404, f"Paket '{name}' nicht gefunden")

    for f in pkg.files or []:
        if f.get("filename") != filename:
            continue
        if f.get("content_b64"):
            return Response(
                content=base64.b64decode(f["content_b64"]),
                media_type="application/octet-stream",
            )
        if f.get("content") is not None:
            return Response(
                content=f["content"].encode("utf-8"),
                media_type="text/plain; charset=utf-8",
            )
        raise HTTPException(
            404,
            f"Für '{filename}' ist nur Metadaten hinterlegt – kein Dateiinhalt.",
        )
    raise HTTPException(404, f"Datei '{filename}' nicht in Paket '{name}' gefunden")


@app.delete("/packages/{name}")
def delete_package(
    name: str,
    db: Session = Depends(get_db),
    _auth: bool = Depends(require_write_access),
):
    deleted = db.query(Package).filter(Package.name == name).delete()
    db.commit()
    if not deleted:
        raise HTTPException(404)
    return {"deleted": deleted}


# ──────────────────────────────────────────────
# Repositories
# ──────────────────────────────────────────────
@app.get("/repos", response_model=List[RepositoryOut])
def list_repos(db: Session = Depends(get_db)):
    return db.query(Repository).all()


@app.post("/repos", response_model=RepositoryOut, status_code=201)
def create_repo(
    repo: RepositoryCreate,
    db: Session = Depends(get_db),
    _auth: bool = Depends(require_write_access),
):
    existing = db.query(Repository).filter(Repository.name == repo.name).first()
    if existing:
        raise HTTPException(409, f"Repo '{repo.name}' existiert bereits")
    new_repo = Repository(**repo.model_dump())
    db.add(new_repo)
    db.commit()
    db.refresh(new_repo)
    return new_repo


@app.post("/repos/{name}/sync")
def sync_repo(
    name: str,
    db: Session = Depends(get_db),
    _auth: bool = Depends(require_write_access),
):
    """Importiert einen index.json von einer URL ins eigene Archiv."""
    import urllib.request
    repo = db.query(Repository).filter(Repository.name == name).first()
    if not repo:
        raise HTTPException(404)
    try:
        with urllib.request.urlopen(repo.url, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        raise HTTPException(502, f"Repo-URL nicht erreichbar: {e}")

    count = 0
    for entry in data.get("packages", []):
        exists = (
            db.query(Package)
            .filter(Package.name == entry["name"], Package.version == entry["version"])
            .first()
        )
        if not exists:
            pkg = Package(
                name=entry["name"],
                version=entry["version"],
                description=entry.get("description", ""),
                depends=entry.get("depends", []),
                platforms=entry.get("platforms", []),
                files=entry.get("files", []),
                installer=entry.get("installer", "script"),
                install_script=entry.get("install_script"),
                homepage=entry.get("homepage"),
                license=entry.get("license"),
                repository_id=repo.id,
            )
            db.add(pkg)
            count += 1
    db.commit()
    return {"repo": name, "imported": count}


# ──────────────────────────────────────────────
# index.json Export (für den mark-os CLI)
# ──────────────────────────────────────────────
@app.get("/index.json", response_model=IndexExport)
def export_index(request: Request, db: Session = Depends(get_db)):
    """Liefert ein index.json, das der mark-os CLI direkt konsumieren kann.

    Dateien ohne externe URL bekommen einen Link auf den eigenen
    /files/-Endpunkt, damit der CLI sie herunterladen kann.
    """
    base = str(request.base_url).rstrip("/")
    pkgs = db.query(Package).all()
    packages = []
    for p in pkgs:
        files = []
        for f in p.files or []:
            f2 = dict(f)
            if not f2.get("url") and (
                f2.get("content") is not None or f2.get("content_b64")
            ):
                f2["url"] = f"{base}/files/{p.name}/{f2.get('filename', '')}"
            # Inhalte nicht mitschicken – die kommen über /files/
            f2.pop("content", None)
            f2.pop("content_b64", None)
            files.append(f2)
        packages.append({
            "name": p.name,
            "version": p.version,
            "description": p.description,
            "depends": p.depends,
            "platforms": p.platforms,
            "files": files,
            "installer": p.installer,
            "install_script": p.install_script,
            "homepage": p.homepage,
            "license": p.license,
        })
    return {"packages": packages}


@app.get("/search", response_model=SearchResponse)
def search_packages(q: str, db: Session = Depends(get_db)):
    pkgs = (
        db.query(Package)
        .filter(
            or_(
                Package.name.ilike(f"%{q}%"),
                Package.description.ilike(f"%{q}%"),
            )
        )
        .limit(50)
        .all()
    )
    return SearchResponse(query=q, results=pkgs, total=len(pkgs))


# ──────────────────────────────────────────────
# Web-UI (einfache HTML-Seite)
# ──────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
def home():
    return """<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>mark-os – Paketmanager</title>
<style>
  :root { --bg: #0d1117; --card: #161b22; --border: #30363d; --text: #c9d1d9; --accent: #58a6ff; --green: #3fb950; }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: -apple-system, 'Segoe UI', Roboto, sans-serif; background: var(--bg); color: var(--text); min-height: 100vh; }
  .container { max-width: 900px; margin: 0 auto; padding: 40px 20px; }
  h1 { font-size: 2.5em; margin-bottom: 8px; }
  h1 span { color: var(--accent); }
  .subtitle { color: #8b949e; margin-bottom: 32px; font-size: 1.1em; }
  .search-box { display: flex; gap: 12px; margin-bottom: 32px; }
  .search-box input { flex: 1; padding: 14px 18px; background: var(--card); border: 1px solid var(--border); border-radius: 8px; color: var(--text); font-size: 16px; outline: none; }
  .search-box input:focus { border-color: var(--accent); }
  .search-box button { padding: 14px 28px; background: var(--accent); color: #fff; border: none; border-radius: 8px; font-size: 16px; cursor: pointer; font-weight: 600; }
  .search-box button:hover { opacity: 0.9; }
  .pkg-list { display: flex; flex-direction: column; gap: 12px; }
  .pkg-card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 20px; transition: border-color 0.2s; }
  .pkg-card:hover { border-color: var(--accent); }
  .pkg-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
  .pkg-name { font-size: 1.2em; font-weight: 600; color: var(--accent); }
  .pkg-version { background: var(--border); padding: 3px 10px; border-radius: 20px; font-size: 0.85em; }
  .pkg-desc { color: #8b949e; margin-bottom: 12px; }
  .pkg-meta { display: flex; gap: 16px; font-size: 0.85em; color: #6e7681; }
  .pkg-meta span { display: flex; align-items: center; gap: 4px; }
  .install-cmd { margin-top: 12px; padding: 10px 14px; background: #0d1117; border: 1px solid var(--border); border-radius: 6px; font-family: monospace; color: var(--green); cursor: pointer; font-size: 0.9em; }
  .install-cmd:hover { border-color: var(--green); }
  .empty { text-align: center; padding: 60px; color: #484f58; }
  .stats { display: flex; gap: 24px; margin-bottom: 32px; flex-wrap: wrap; }
  .stat { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px 24px; flex: 1; min-width: 140px; }
  .stat-num { font-size: 1.8em; font-weight: 700; color: var(--accent); }
  .stat-label { color: #8b949e; font-size: 0.9em; }
  .footer { text-align: center; margin-top: 48px; color: #484f58; font-size: 0.9em; }
  .footer a { color: var(--accent); text-decoration: none; }
</style>
</head>
<body>
<div class="container">
  <h1><span>mark</span>-os</h1>
  <p class="subtitle">Plattformübergreifender Paketmanager – Online-Archiv</p>

  <div class="stats" id="stats">
    <div class="stat"><div class="stat-num" id="stat-packages">–</div><div class="stat-label">Pakete</div></div>
    <div class="stat"><div class="stat-num" id="stat-downloads">–</div><div class="stat-label">Downloads</div></div>
    <div class="stat"><div class="stat-num" id="stat-repos">–</div><div class="stat-label">Repositories</div></div>
  </div>

  <div class="search-box">
    <input type="text" id="search" placeholder="Pakete suchen..." onkeyup="doSearch(event)">
    <button onclick="doSearch()">Suchen</button>
  </div>

  <div class="pkg-list" id="packages"></div>

  <div class="footer">
    <p>CLI installieren: <code>pip install mark-os</code> &nbsp;|&nbsp;
    <a href="/docs" target="_blank">API-Doku</a> &nbsp;|&nbsp;
    <a href="/index.json" target="_blank">index.json</a></p>
  </div>
</div>

<script>
async function loadPackages(search) {
  const url = search ? `/packages?search=${encodeURIComponent(search)}` : '/packages';
  const res = await fetch(url);
  const pkgs = await res.json();
  const el = document.getElementById('packages');
  if (!pkgs.length) { el.innerHTML = '<div class="empty">Keine Pakete gefunden.</div>'; return; }
  el.innerHTML = pkgs.map(p => `
    <div class="pkg-card">
      <div class="pkg-header">
        <span class="pkg-name">${p.name}</span>
        <span class="pkg-version">v${p.version}</span>
      </div>
      <div class="pkg-desc">${p.description || 'Keine Beschreibung'}</div>
      <div class="pkg-meta">
        <span>⬇ ${p.downloads} Downloads</span>
        <span>📋 ${(p.depends||[]).length} Abhängigkeiten</span>
        <span>💻 ${(p.platforms||[]).join(', ')}</span>
        ${p.license ? `<span>📄 ${p.license}</span>` : ''}
      </div>
      <div class="install-cmd" onclick="navigator.clipboard.writeText('mark-os install ${p.name}');this.textContent='✓ Kopiert!';setTimeout(()=>this.textContent='mark-os install ${p.name}',1500)">mark-os install ${p.name}</div>
    </div>
  `).join('');
}

async function loadStats() {
  try {
    const [pkgsRes, reposRes] = await Promise.all([fetch('/packages'), fetch('/repos')]);
    const pkgs = await pkgsRes.json();
    const repos = await reposRes.json();
    const totalDl = pkgs.reduce((s, p) => s + (p.downloads || 0), 0);
    document.getElementById('stat-packages').textContent = pkgs.length;
    document.getElementById('stat-downloads').textContent = totalDl;
    document.getElementById('stat-repos').textContent = repos.length;
  } catch(e) {}
}

function doSearch(ev) {
  if (ev && ev.key !== 'Enter') return;
  loadPackages(document.getElementById('search').value);
}

loadPackages();
loadStats();
setInterval(loadStats, 30000);
</script>
</body>
</html>"""


# Statische Dateien (falls vorhanden)
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.isdir(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
