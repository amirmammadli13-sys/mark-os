"""Lädt Paket-Indizes von lokalen Dateien oder entfernten URLs."""

import json
import os
import urllib.request
from typing import Dict, List, Optional

from .pkg import Package


class Repository:
    def __init__(self, name: str, url: str, local: bool = False):
        self.name = name
        self.url = url  # Dateipfad oder http(s)-URL
        self.local = local
        self._index: Optional[Dict[str, Package]] = None

    def load(self) -> Dict[str, Package]:
        if self._index is not None:
            return self._index

        if self.local and os.path.isfile(self.url):
            with open(self.url, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            with urllib.request.urlopen(self.url, timeout=20) as r:
                data = json.loads(r.read().decode("utf-8"))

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