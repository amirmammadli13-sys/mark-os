"""Löst Paket-Abhängigkeiten auf (topologische Sortierung mit Zykluserkennung)."""

from typing import Dict, List, Set

from .pkg import Package


class ResolutionError(Exception):
    pass


def resolve_order(
    root_names: List[str], available: Dict[str, Package], platform: str
) -> List[Package]:
    """Gibt Pakete in Installierreihenfolge zurück (Abhängigkeiten zuerst)."""
    visited: Set[str] = set()
    temp: Set[str] = set()
    order: List[Package] = []

    def visit(name: str, stack: List[str]) -> None:
        if name in visited:
            return
        if name in temp:
            cycle = " -> ".join(stack + [name])
            raise ResolutionError(f"Zyklus in Abhängigkeiten erkannt: {cycle}")
        pkg = available.get(name)
        if pkg is None:
            raise ResolutionError(f"Paket '{name}' wurde in keinem Repository gefunden")
        if not pkg.supports(platform):
            raise ResolutionError(
                f"Paket '{name}' unterstützt Plattform '{platform}' nicht"
            )
        temp.add(name)
        stack.append(name)
        for dep in pkg.depends:
            visit(dep, stack)
        stack.pop()
        temp.discard(name)
        visited.add(name)
        order.append(pkg)

    for name in root_names:
        visit(name, [])
    return order