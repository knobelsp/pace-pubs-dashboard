"""
categorize_io.py

Read/write the secondary categorization archive
(data/categorized_publications.json), keyed by normalized DOI.
"""

import json
import pathlib


def load_categorized(path):
    """Load categorization records as a dict keyed by normalized DOI.
    Returns an empty dict if the file doesn't exist yet."""
    path = pathlib.Path(path)
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        records = json.load(f)
    return {r["doi"]: r for r in records}


def save_categorized(records_by_doi, path):
    """
    Write categorization records (dict keyed by DOI) back to disk as a
    DOI-sorted list (stable, diff-friendly), using an atomic write.
    """
    path = pathlib.Path(path)
    records = sorted(records_by_doi.values(), key=lambda r: r.get("doi", ""))

    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)
    tmp_path.replace(path)