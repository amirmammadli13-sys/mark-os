#!/usr/bin/env python3
"""Beispiel-Programm für mark_os."""

import sys


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else "Welt"
    print(f"Hallo, {name}! Das Paketmanager-Beispiel funktioniert.")


if __name__ == "__main__":
    main()