"""Lädt Paket-Indizes von lokalen Dateien oder entfernten URLs."""

import json
import os
import urllib.error
import urllib.request
from typing import Dict, List, Optional

from .pkg import Package


class Repository:
    def __init__(self, name: str, url: str, local: bool = False):
        self.name = name
        self.url = url  # Dateipfad oder http(s)-URL
        self.local = local
        self._index: Optional[Dict[str, Package]] = None

    def _index_url(self) -> str:
        """Baut die eigentliche Index-URL: Basis-URL + /index.json falls nötig."""
        url = self.url.rstrip("/")
        if not url.endswith(".json"):
            url += "/index.json"
        return url

    def load(self) -> Dict[str, Package]:
        if self._index is not None:
            return self._index

        index_url = self._index_url()

        if self.local and os.path.isfile(self.url):
            with open(self.url, "r", encoding="utf-8") as f:
                raw = f.read()
        else:
            try:
                with urllib.request.urlopen(index_url, timeout=20) as r:
                    raw = r.read().decode("utf-8")
            except urllib.error.HTTPError as e:
                raise RuntimeError(
                    f"Repository '{self.name}': HTTP {e.code} bei {index_url}"
                ) from e
            except urllib.error.URLError as e:
                raise RuntimeError(
                    f"Repository '{self.name}': nicht erreichbar ({e.reason})"
                ) from e

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            raise RuntimeError(
                f"Repository '{self.name}': {index_url} liefert kein JSON "
                f"(vermutlich eine HTML-Seite). Erwartet wird ein Archiv-Index."
            ) from e

        self._index = {}
        for entry in data.get("packages", []):
            pkg = Package.from_dict(entry)
            self._index[pkg.name] = pkg
        return self._index

    def get(self, name: str) -> Optional[Package]:
        return self.load().get(name)

    def search(self, query: str) -> List[Package]:
        q = query.lower()
        return [
            p
            for p in self.load().values()
            if q in p.name.lower() or q in p.description.lower()
        ]

    def list_all(self) -> List[Package]:
        return list(self.load().values())