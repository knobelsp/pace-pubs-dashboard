"""
candidates_io.py

Simple JSON read/write helpers for the candidate pending/rejected
working files used by the discovery and review scripts.
"""

import json
import shutil
import datetime
import pathlib


def load_candidates_json(path):
    """Load a candidates JSON file; return an empty list if it doesn't exist yet."""
    path = pathlib.Path(path)
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def backup_candidates(path, backup_dir="data/backups"):
    """
    Create a timestamped backup copy of the given candidates JSON file,
    if it currently exists and is non-empty.
    """
    path = pathlib.Path(path)
    if not path.exists() or path.stat().st_size == 0:
        return None

    backup_dir = pathlib.Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
    backup_path = backup_dir / f"{path.stem}_{timestamp}{path.suffix}"
    shutil.copy2(path, backup_path)
    return backup_path


def save_candidates_json(candidates, path, allow_empty=False):
    """
    Write a list of candidate dicts to a JSON file using an atomic
    write (write to a temp file, then rename), with an automatic
    backup beforehand.

    If the file already exists with entries, and the new list is
    empty, this raises an error UNLESS allow_empty=True is explicitly
    passed - callers should only pass allow_empty=True when they've
    verified the reduction to zero is legitimate (e.g. all prior
    entries were accounted for as accepted/rejected elsewhere), not
    an accidental data loss.
    """
    path = pathlib.Path(path)

    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                existing_entries = json.load(f)
            existing_count = len(existing_entries)
        except (json.JSONDecodeError, OSError):
            existing_count = None

        if existing_count and existing_count > 0 and len(candidates) == 0 and not allow_empty:
            raise RuntimeError(
                f"Refusing to overwrite {path} (currently {existing_count} entries) "
                f"with zero entries. If this is expected (e.g. all candidates were "
                f"reviewed), call save_candidates_json(..., allow_empty=True)."
            )

    backup_candidates(path)

    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(candidates, f, indent=2, ensure_ascii=False)
    tmp_path.replace(path)