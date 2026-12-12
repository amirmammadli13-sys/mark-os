"""SQLAlchemy-Modelle für mark-os (Pakete, Repositories, Installationen)."""

from sqlalchemy import Column, String, Text, Integer, DateTime, Boolean, ForeignKey, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base


class Repository(Base):
    __tablename__ = "repositories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    url = Column(String(500), nullable=False)
    is_local = Column(Boolean, default=True)
    description = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)

    packages = relationship("Package", back_populates="repository", cascade="all, delete-orphan")


class Package(Base):
    __tablename__ = "packages"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    version = Column(String(50), nullable=False)
    description = Column(Text, default="")
    depends = Column(JSON, default=list)       # ["pkg-a", "pkg-b"]
    platforms = Column(JSON, default=list)     # ["linux", "windows", "macos"]
    files = Column(JSON, default=list)         # [{url, filename, sha256, dest}]
    installer = Column(String(50), default="script")
    install_script = Column(String(500), nullable=True)
    homepage = Column(String(500), nullable=True)
    license = Column(String(100), nullable=True)
    repository_id = Column(Integer, ForeignKey("repositories.id"), nullable=True)
    downloads = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    repository = relationship("Repository", back_populates="packages")

    @property
    def full_name(self):
        return f"{self.name}@{self.version}"
