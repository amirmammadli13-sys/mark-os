#!/usr/bin/env python3
"""Einfacher CLI-Taschenrechner für mark_os."""

import sys


def main() -> None:
    if len(sys.argv) != 4:
        print("Usage: calc.py <zahl1> <+|-|*|/> <zahl2>")
        sys.exit(1)

    a = float(sys.argv[1])
    op = sys.argv[2]
    b = float(sys.argv[3])

    if op == "+":
        print(a + b)
    elif op == "-":
        print(a - b)
    elif op == "*":
        print(a * b)
    elif op == "/":
        if b == 0:
            print("Fehler: Division durch Null")
            sys.exit(1)
        print(a / b)
    else:
        print(f"Unbekannter Operator: {op}")
        sys.exit(1)


if __name__ == "__main__":
    main()