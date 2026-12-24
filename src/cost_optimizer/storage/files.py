"""File storage helpers for project descriptions, profiles, billing, and reports."""

import json
from pathlib import Path
from typing import Any

from cost_optimizer.config.settings import settings


class StorageError(Exception):
    """Raised when reading or writing storage artifacts fails."""


def save_text(path: Path, content: str) -> Path:
    """Write UTF-8 text to path, creating parent directories if needed."""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def load_text(path: Path) -> str | None:
    """Read UTF-8 text from path, returning None if missing or unreadable."""

    if not path.exists() or not path.is_file():
        return None
    try:
        content = path.read_text(encoding="utf-8").strip()
        return content or None
    except OSError:
        return None


def save_json(path: Path, data: Any) -> Path:
    """Serialize data as formatted JSON and write it to path."""

    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(data, indent=2, ensure_ascii=False)
    path.write_text(serialized + "\n", encoding="utf-8")
    return path


def load_json(path: Path, raise_on_error: bool = False) -> Any | None:
    """
    Load JSON from path.

    Returns None when the file does not exist or contains malformed JSON
    (unless raise_on_error=True, in which case StorageError is raised).
    """

    if not path.exists() or not path.is_file():
        return None
    try:
        raw = path.read_text(encoding="utf-8")
        return json.loads(raw)
    except (json.JSONDecodeError, OSError) as exc:
        if raise_on_error:
            raise StorageError(f"Failed to read JSON from {path}: {exc}") from exc
        return None


def save_project_description(
    description: str,
    path: Path | None = None,
) -> Path:
    """Save the user's project description text."""

    target = path or settings.project_description_file
    return save_text(target, description.strip() + "\n")


def load_project_description(path: Path | None = None) -> str | None:
    """Load the saved project description text, or None if unavailable."""

    target = path or settings.project_description_file
    return load_text(target)


def save_project_profile(
    profile: dict[str, Any],
    path: Path | None = None,
) -> Path:
    """Save the extracted project profile as JSON."""

    target = path or settings.project_profile_file
    return save_json(target, profile)


def load_project_profile(path: Path | None = None) -> dict[str, Any] | None:
    """Load the saved project profile JSON, or None if missing/malformed."""

    target = path or settings.project_profile_file
    data = load_json(target)
    return data if isinstance(data, dict) else None


def save_billing_data(
    billing_data: dict[str, Any],
    path: Path | None = None,
) -> Path:
    """Save synthetic billing data as JSON."""

    target = path or settings.billing_file
    return save_json(target, billing_data)


def load_billing_data(path: Path | None = None) -> dict[str, Any] | None:
    """Load saved billing data JSON, or None if missing/malformed."""

    target = path or settings.billing_file
    data = load_json(target)
    return data if isinstance(data, dict) else None


def save_report(
    report: dict[str, Any],
    path: Path | None = None,
) -> Path:
    """Save the final cost optimization report as JSON."""

    target = path or settings.report_file
    return save_json(target, report)


def load_report(path: Path | None = None) -> dict[str, Any] | None:
    """Load the saved cost optimization report JSON, or None if missing/malformed."""

    target = path or settings.report_file
    data = load_json(target)
    return data if isinstance(data, dict) else None


def list_example_projects(examples_dir: Path | None = None) -> list[Path]:
    """Return sorted list of .txt example project files."""

    target_dir = examples_dir or settings.examples_dir
    if not target_dir.exists() or not target_dir.is_dir():
        return []
    return sorted(
        p for p in target_dir.glob("*.txt")
        if p.is_file()
        and p.stat().st_size > 2
        # sample artifact of a full run, not a selectable example input
        and p.name != "project_description.txt"
    )
