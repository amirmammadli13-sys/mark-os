"""Pydantic-Schemas für die API."""

from pydantic import BaseModel
from typing import List, Optional, Any
from datetime import datetime


class PackageFileSchema(BaseModel):
    url: Optional[str] = None
    filename: str
    sha256: Optional[str] = None
    dest: Optional[str] = None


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
