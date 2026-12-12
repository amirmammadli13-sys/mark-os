"""Datenmodell für ein Paket."""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class PackageFile:
    url: str
    filename: str
    sha256: Optional[str] = None
    dest: Optional[str] = None  # Zielpfad bei Installation (None = nur in Paketordner)


@dataclass
class Package:
    name: str
    version: str
    description: str = ""
    depends: List[str] = field(default_factory=list)
    platforms: List[str] = field(default_factory=lambda: ["linux", "windows", "macos"])
    files: List[PackageFile] = field(default_factory=list)
    installer: str = "script"  # script | binary | zip | python
    install_script: Optional[str] = None
    homepage: Optional[str] = None
    license: Optional[str] = None

    def supports(self, platform_name: str) -> bool:
        return not self.platforms or platform_name in self.platforms

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "depends": self.depends,
            "platforms": self.platforms,
            "files": [
                {
                    "url": f.url,
                    "filename": f.filename,
                    "sha256": f.sha256,
                    "dest": f.dest,
                }
                for f in self.files
            ],
            "installer": self.installer,
            "install_script": self.install_script,
            "homepage": self.homepage,
            "license": self.license,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Package":
        return cls(
            name=d["name"],
            version=d["version"],
            description=d.get("description", ""),
            depends=d.get("depends", []),
            platforms=d.get("platforms", ["linux", "windows", "macos"]),
            files=[PackageFile(**f) for f in d.get("files", [])],
            installer=d.get("installer", "script"),
            install_script=d.get("install_script"),
            homepage=d.get("homepage"),
            license=d.get("license"),
        )