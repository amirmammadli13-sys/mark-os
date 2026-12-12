"""Pydantic-Schemas für die API."""

from pydantic import BaseModel, field_validator
from typing import List, Optional, Any
from datetime import datetime


class PackageFileSchema(BaseModel):
    url: Optional[str] = None
    filename: str
    sha256: Optional[str] = None
    dest: Optional[str] = None
    # Dateiinhalt: Klartext (content) oder Base64 für Binärdateien (content_b64)
    content: Optional[str] = None
    content_b64: Optional[str] = None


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
