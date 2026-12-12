"""Pydantic-Schemas für die API."""

import os
import re

from pydantic import BaseModel, field_validator
from typing import List, Optional, Any
from datetime import datetime

# Paket-/Versionsnamen: nur harmlose Zeichen (fließen in Pfade des CLI ein)
_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]{0,98}[A-Za-z0-9])?$")


def _reject_traversal(value: str, field: str) -> str:
    """Verwirft '..'-Anteile, Null-Bytes und Windows-Laufwerke."""
    if "\x00" in value:
        raise ValueError(f"{field} enthält ein Null-Byte")
    parts = value.replace("\\", "/").split("/")
    if any(p == ".." for p in parts):
        raise ValueError(f"{field} darf keine '..' enthalten: {value!r}")
    if len(value) >= 2 and value[1] == ":":
        raise ValueError(f"{field} darf kein Laufwerks-Pfad sein: {value!r}")
    return value


class PackageFileSchema(BaseModel):
    url: Optional[str] = None
    filename: str
    sha256: Optional[str] = None
    dest: Optional[str] = None
    # Dateiinhalt: Klartext (content) oder Base64 für Binärdateien (content_b64)
    content: Optional[str] = None
    content_b64: Optional[str] = None

    @field_validator("filename")
    @classmethod
    def _valid_filename(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("filename darf nicht leer sein")
        if len(v) > 255:
            raise ValueError("filename ist zu lang (max. 255)")
        if os.path.isabs(v):
            raise ValueError(f"filename darf kein absoluter Pfad sein: {v!r}")
        return _reject_traversal(v, "filename")

    @field_validator("dest")
    @classmethod
    def _valid_dest(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if os.path.isabs(v) or v.startswith("~"):
            raise ValueError(
                f"dest muss relativ zum Datenverzeichnis sein (z.B. 'bin/foo'), "
                f"nicht absolut: {v!r}"
            )
        return _reject_traversal(v, "dest")

    @field_validator("url")
    @classmethod
    def _valid_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if not v.startswith(("http://", "https://")):
            raise ValueError("url muss mit http:// oder https:// beginnen")
        return v


class PackageCreate(BaseModel):
    name: str
    version: str
    description: str = ""
    depends: List[str] = []
    platforms: List[str] = ["linux", "windows", "macos"]
    files: List[PackageFileSchema] = []
    installer: str = "script"
    install_script: Optional[str] = None
    homepage: Optional[str] = None
    license: Optional[str] = None
    repository: Optional[str] = "local"

    @field_validator("name")
    @classmethod
    def _valid_name(cls, v: str) -> str:
        if not _SAFE_NAME_RE.match(v or ""):
            raise ValueError(
                f"Ungültiger Paketname {v!r} – erlaubt sind nur Buchstaben, "
                f"Zahlen sowie . _ - (kein '/', '\\' oder '..')"
            )
        return v

    @field_validator("version")
    @classmethod
    def _valid_version(cls, v: str) -> str:
        if not _SAFE_NAME_RE.match(v or ""):
            raise ValueError(f"Ungültige Version {v!r}")
        return v

    @field_validator("install_script")
    @classmethod
    def _valid_script(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return _reject_traversal(v, "install_script")

    @field_validator("depends")
    @classmethod
    def _valid_depends(cls, v: List[str]) -> List[str]:
        for d in v:
            if not _SAFE_NAME_RE.match(d or ""):
                raise ValueError(f"Ungültiger Abhängigkeitsname {d!r}")
        return v


class PackageOut(BaseModel):
    id: int
    name: str
    version: str
    description: str
    depends: List[str]
    platforms: List[str]
    files: List[dict]
    installer: str
    install_script: Optional[str]
    homepage: Optional[str]
    license: Optional[str]
    downloads: int
    created_at: datetime

    class Config:
        from_attributes = True

    @field_validator("files")
    @classmethod
    def _strip_content(cls, v: Any) -> Any:
        """Dateiinhalt nicht mitschicken – er läuft über /files/{name}/{filename}."""
        return [
            {k: val for k, val in (f or {}).items() if k not in ("content", "content_b64")}
            for f in (v or [])
        ]


class RepositoryCreate(BaseModel):
    name: str
    url: str
    is_local: bool = True
    description: str = ""


class RepositoryOut(BaseModel):
    id: int
    name: str
    url: str
    is_local: bool
    description: str
    created_at: datetime

    class Config:
        from_attributes = True


class IndexExport(BaseModel):
    """Format, das der mark-os CLI als index.json erwartet."""
    packages: List[dict]


class SearchResponse(BaseModel):
    query: str
    results: List[PackageOut]
    total: int
