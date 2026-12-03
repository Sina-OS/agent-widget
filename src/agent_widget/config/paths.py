"""Project directory paths for Agent-Widget."""
from pathlib import Path


def find_project_root(start_path: Path, marker_file: str = "pyproject.toml") -> Path:
    current = start_path.resolve()
    while not (current / marker_file).exists() and current != current.parent:
        current = current.parent
    return current


BASE_DIR = find_project_root(Path(__file__))

DATA = BASE_DIR / "datos"
DB = DATA / "db"
LOGS = BASE_DIR / "logs"
