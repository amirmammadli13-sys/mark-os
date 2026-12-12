import os
import re

from setuptools import setup, find_packages

HERE = os.path.dirname(os.path.abspath(__file__))


def read(path: str) -> str:
    with open(os.path.join(HERE, path), encoding="utf-8") as f:
        return f.read()


def find_version() -> str:
    text = read(os.path.join("mark_os", "__init__.py"))
    return re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', text).group(1)


setup(
    name="mark-os-pkg",
    version=find_version(),
    description="Plattformübergreifender Paketmanager mit eigenem Online-Archiv",
    long_description=read("README.md"),
    long_description_content_type="text/markdown",
    author="amirmammadli13-sys",
    url="https://github.com/amirmammadli13-sys/mark-os",
    project_urls={
        "Source": "https://github.com/amirmammadli13-sys/mark-os",
        "Bug Tracker": "https://github.com/amirmammadli13-sys/mark-os/issues",
        "Documentation": "https://github.com/amirmammadli13-sys/mark-os#readme",
    },
    license="MIT",
    packages=find_packages(exclude=("server", "server.*", "tests", "tests.*")),
    include_package_data=True,
    package_data={
        "mark_os": ["index.json", "packages/*/pkg.json", "packages/*/*.py"],
    },
    entry_points={
        "console_scripts": [
            "mark-os=mark_os.main:main",
        ],
    },
    python_requires=">=3.8",
    install_requires=[],
    keywords=[
        "package-manager",
        "packetmanager",
        "packages",
        "repository",
        "repo",
        "archive",
        "cli",
        "cross-platform",
        "linux",
        "windows",
        "macos",
    ],
    classifiers=[
        "Development Status :: 4 - Beta",
        "Environment :: Console",
        "Intended Audience :: Developers",
        "Intended Audience :: System Administrators",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Operating System :: Microsoft :: Windows",
        "Operating System :: POSIX :: Linux",
        "Operating System :: MacOS",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3 :: Only",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "Topic :: System :: Installation/Setup",
        "Topic :: System :: Software Distribution",
        "Topic :: Utilities",
    ],
)