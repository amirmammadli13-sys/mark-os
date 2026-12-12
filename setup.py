from setuptools import setup, find_packages

setup(
    name="mark-os",
    version="0.1.0",
    description="Plattformübergreifender Paketmanager mit eigenem Archiv",
    packages=find_packages(),
    entry_points={
        "console_scripts": [
            "mark-os=mark_os.main:main",
        ],
    },
    python_requires=">=3.8",
)