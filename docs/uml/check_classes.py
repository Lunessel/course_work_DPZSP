"""Checks that every class on the class diagram exists in the backend code.

Run from the repository root:  python docs/uml/check_classes.py
Exits with 1 and lists the missing names if the diagram and the code drift apart.
"""

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIAGRAM = ROOT / "docs" / "uml" / "classes.puml"
CODE = ROOT / "backend" / "app"

DECLARATION = re.compile(r"^\s*(?:abstract\s+class|class|interface)\s+(\w+)", re.MULTILINE)


def diagram_classes() -> set[str]:
    return set(DECLARATION.findall(DIAGRAM.read_text(encoding="utf-8")))


def code_classes() -> set[str]:
    names = set()
    for path in CODE.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        names.update(node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef))
    return names


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    on_diagram = diagram_classes()
    missing = sorted(on_diagram - code_classes())
    if missing:
        print("Немає в коді:", ", ".join(missing))
        return 1
    print(f"Розбіжностей немає (класів на діаграмі: {len(on_diagram)}, усі є в backend/app)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
