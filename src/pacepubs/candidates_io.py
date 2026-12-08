"""
candidates_io.py

Simple JSON read/write helpers for the candidate pending/rejected
working files used by the discovery and review scripts.
"""

import json


def load_candidates_json(path):
    """Load a candidates JSON file; return an empty list if it doesn't exist yet."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []


def save_candidates_json(candidates, path):
    """Write a list of candidate dicts to a JSON file, pretty-printed."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(candidates, f, indent=2, ensure_ascii=False)