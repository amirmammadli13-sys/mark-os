"""Befehlszeilen-Schnittstelle für mark_os."""

import argparse
import json
import os
import stat
import subprocess
import sys
from typing import List, Optional

from .config import (
    DEFAULT_REPOS,
    current_platform,
    get_bin_dir,
    get_config_file,
    get_data_dir,
    get_install_dir,
)
from .install import install_package, uninstall_package
from .pkg import Package
from .repo import Repository
from .resolve import ResolutionError, resolve_order


def load_config() -> dict:
    cfg_file = get_config_file()
    if os.path.exists(cfg_file):
        with open(cfg_file, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"repos": []}


def save_config(cfg: dict) -> None:
    os.makedirs(os.path.dirname(get_config_file()), exist_ok=True)
    with open(get_config_file(), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def get_repositories() -> List[Repository]:
    """Alle Repositories: eigene zuerst, dann die mitgelieferten Standards."""
    cfg = load_config()
    repos: List[Repository] = []
    seen: set = set()

    # 1) Nutzer-konfigurierte Repos (haben Vorrang gleichen Namens)
    for r in cfg.get("repos", []):
        repos.append(Repository(r["name"], r["url"], local=r.get("local", False)))
        seen.add(r["name"])

    # 2) Mitgelieferte Standards – außer sie wurden deaktiviert oder überschrieben
    disabled = set(cfg.get("disabled_repos", []))
    for r in DEFAULT_REPOS:
        if r["name"] in seen or r["name"] in disabled:
            continue
        repos.append(Repository(r["name"], r["url"], local=r.get("local", False)))
        seen.add(r["name"])

    # Eigenes lokales Archiv automatisch einbinden, falls vorhanden
    own_index = os.path.join(get_data_dir(), "index.json")
    if os.path.exists(own_index) and "lokal" not in seen:
        repos.insert(0, Repository("lokal", own_index, local=True))
    return repos


def _is_default_repo(name: str) -> bool:
    return any(r["name"] == name for r in DEFAULT_REPOS)


def _all_available(repos: List[Repository]) -> dict:
    available: dict = {}
    for r in repos:
        try:
            for p in r.list_all():
                available[p.name] = p
        except RuntimeError as e:
            print(f"[warnung] {e}", file=sys.stderr)
    return available


def cmd_install(args: argparse.Namespace) -> None:
    repos = get_repositories()
    available = _all_available(repos)
    try:
        order = resolve_order(
            args.pakete,
            available,
            args.plattform if args.plattform else current_platform(),
        )
    except ResolutionError as e:
        print(f"[fehler] {e}", file=sys.stderr)
        sys.exit(1)
    # Collect local_search_dirs (directories of repo URLs)
    local_search_dirs = []
    for r in repos:
        if os.path.isfile(r.url):
            # Local file (e.g., index.json)
            local_search_dirs.append(os.path.dirname(r.url))
    for pkg in order:
        try:
            install_package(pkg, force=args.force, local_search_dirs=local_search_dirs)
        except RuntimeError as e:
            print(f"[fehler] {e}", file=sys.stderr)
            sys.exit(1)

    # Hinweis: bin-Ordner evtl. nicht im PATH
    bin_dir = get_bin_dir()
    path_entries = os.environ.get("PATH", "").split(os.pathsep)
    if bin_dir not in path_entries:
        print(f"\n[tipp] Startbefehle liegen in: {bin_dir}")
        print("       Ohne PATH-Eintrag einfach so ausführen:")
        print(f"       mark-os run {order[0].name}")


def cmd_remove(args: argparse.Namespace) -> None:
    removed = uninstall_package(args.name, args.version)
    if removed:
        for entry in removed:
            print(f"[entfernt] {entry}")
    else:
        print(f"[info] {args.name} ist nicht installiert")


def cmd_list(args: argparse.Namespace) -> None:
    install_dir = get_install_dir()
    if not os.path.isdir(install_dir):
        print("[info] nichts installiert")
        return
    for entry in sorted(os.listdir(install_dir)):
        print(entry)


def _find_script(pkg_dir: str) -> Optional[str]:
    """Findet das Startskript eines installierten Pakets."""
    for fn in sorted(os.listdir(pkg_dir)):
        if fn.endswith(".py") and fn != "__init__.py":
            return os.path.join(pkg_dir, fn)
    for fn in ("main", "run", "start"):
        for ext in ("", ".sh", ".bat", ".cmd"):
            cand = os.path.join(pkg_dir, fn + ext)
            if os.path.isfile(cand):
                return cand
    # Einzige ausführbare Datei
    entries = [e for e in os.listdir(pkg_dir) if os.path.isfile(os.path.join(pkg_dir, e))]
    if len(entries) == 1:
        return os.path.join(pkg_dir, entries[0])
    return None


def cmd_run(args: argparse.Namespace) -> None:
    """Führt ein installiertes Paket aus – ohne dass der bin-Ordner im PATH steht."""
    install_dir = get_install_dir()
    matches = sorted(
        (e for e in os.listdir(install_dir) if e.startswith(f"{args.name}-")),
        reverse=True,
    ) if os.path.isdir(install_dir) else []
    if not matches:
        print(f"[fehler] '{args.name}' ist nicht installiert", file=sys.stderr)
        sys.exit(1)

    pkg_dir = os.path.join(install_dir, matches[0])
    script = _find_script(pkg_dir)
    if script is None:
        print(f"[fehler] Kein Startskript in {pkg_dir} gefunden", file=sys.stderr)
        sys.exit(1)

    if script.endswith(".py"):
        cmd = [sys.executable, script] + args.argumente
    elif sys.platform == "win32":
        cmd = [script] + args.argumente
    else:
        os.chmod(script, os.stat(script).st_mode | stat.S_IXUSR)
        cmd = [script] + args.argumente

    sys.exit(subprocess.call(cmd))


def cmd_search(args: argparse.Namespace) -> None:
    """Sucht Pakete – mit exakt derselben Priorität wie `install`.

    Früher wurde die erste gefundene Version angezeigt, `install` nimmt aber
    die letzte (höchste Priorität). Beides muss übereinstimmen.
    """
    term = args.suchbegriff.lower()
    available = _all_available(get_repositories())
    for name in sorted(available):
        p = available[name]
        if term in name.lower() or term in (p.description or "").lower():
            print(f"{p.name} {p.version} - {p.description}")


def cmd_repo_add(args: argparse.Namespace) -> None:
    cfg = load_config()

    # Nicht doppelt anlegen
    cfg["repos"] = [r for r in cfg.get("repos", []) if r["name"] != args.name]

    # Falls es ein (deaktivierter) Standard war: wieder aktivieren
    if _is_default_repo(args.name):
        disabled = set(cfg.get("disabled_repos", []))
        disabled.discard(args.name)
        cfg["disabled_repos"] = sorted(disabled)

    cfg.setdefault("repos", []).append(
        {"name": args.name, "url": args.url, "local": args.lokal}
    )
    save_config(cfg)
    print(f"[repo] {args.name} hinzugefügt ({args.url})")


def cmd_repo_list(args: argparse.Namespace) -> None:
    cfg = load_config()
    seen = set()
    for r in cfg.get("repos", []):
        mark = " (lokal)" if r.get("local") else ""
        print(f"{r['name']}: {r['url']}{mark}")
        seen.add(r["name"])
    disabled = set(cfg.get("disabled_repos", []))
    for r in DEFAULT_REPOS:
        if r["name"] in seen:
            continue
        if r["name"] in disabled:
            print(f"{r['name']}: {r['url']} (deaktiviert)")
        else:
            tag = "Standard, lokal" if r.get("local") else "Standard"
            print(f"{r['name']}: {r['url']} ({tag})")


def cmd_repo_remove(args: argparse.Namespace) -> None:
    cfg = load_config()

    if _is_default_repo(args.name):
        # Standard-Repository deaktivieren (Code bleibt, wird nur übersprungen)
        disabled = set(cfg.get("disabled_repos", []))
        disabled.add(args.name)
        cfg["disabled_repos"] = sorted(disabled)
        cfg["repos"] = [r for r in cfg.get("repos", []) if r["name"] != args.name]
        save_config(cfg)
        print(f"[repo] Standard-Repository '{args.name}' deaktiviert")
        print(f"[tipp] Wieder aktivieren: mark-os repo add {args.name} <url>")
    else:
        before = len(cfg.get("repos", []))
        cfg["repos"] = [r for r in cfg.get("repos", []) if r["name"] != args.name]
        if len(cfg["repos"]) == before:
            print(f"[warnung] Repository '{args.name}' nicht gefunden", file=sys.stderr)
            sys.exit(1)
        save_config(cfg)
        print(f"[repo] '{args.name}' entfernt")


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        prog="mark-os",
        description="Plattformübergreifender Paketmanager mit eigenem Archiv",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # install
    p_install = sub.add_parser("install", help="Pakete installieren")
    p_install.add_argument("pakete", nargs="+", help="Paketnamen")
    p_install.add_argument("--force", action="store_true", help="Neuinstallation erzwingen")
    p_install.add_argument("--plattform", help="Zielplattform überschreiben (linux/windows/macos)")
    p_install.set_defaults(func=cmd_install)

    # remove
    p_remove = sub.add_parser("remove", help="Paket entfernen")
    p_remove.add_argument("name", help="Paketname")
    p_remove.add_argument("--version", help="Version (optional)")
    p_remove.set_defaults(func=cmd_remove)

    # list
    p_list = sub.add_parser("list", help="Installierte Pakete auflisten")
    p_list.set_defaults(func=cmd_list)

    # run
    p_run = sub.add_parser("run", help="Installiertes Paket ausführen")
    p_run.add_argument("name", help="Paketname")
    p_run.add_argument("argumente", nargs="*", help="Argumente an das Paket")
    p_run.set_defaults(func=cmd_run)

    # search
    p_search = sub.add_parser("search", help="In Repositories suchen")
    p_search.add_argument("suchbegriff")
    p_search.set_defaults(func=cmd_search)

    # repo
    p_repo = sub.add_parser("repo", help="Repositories verwalten")
    repo_sub = p_repo.add_subparsers(dest="repo_cmd")
    p_repo_add = repo_sub.add_parser("add", help="Repository hinzufügen")
    p_repo_add.add_argument("name")
    p_repo_add.add_argument("url")
    p_repo_add.add_argument("--lokal", action="store_true")
    p_repo_add.set_defaults(func=cmd_repo_add)
    p_repo_list = repo_sub.add_parser("list", help="Repositories auflisten")
    p_repo_list.set_defaults(func=cmd_repo_list)
    p_repo_remove = repo_sub.add_parser("remove", help="Repository entfernen/deaktivieren")
    p_repo_remove.add_argument("name")
    p_repo_remove.set_defaults(func=cmd_repo_remove)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()