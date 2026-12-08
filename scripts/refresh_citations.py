"""
refresh_citations.py

B2 step: re-query SciX by DOI for every entry in the accepted archive
(data/pace_publications.bib) and update citation_count in place.

Run from the project root:
    python scripts/refresh_citations.py
"""

import sys
import pathlib
import time

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from pacepubs.bibtex_io import load_bib, save_bib, backup_bib
from pacepubs.dedupe import normalize_doi
from pacepubs.query_scix import get_scix_by_doi, extract_scix_fields

BIB_PATH = PROJECT_ROOT / "data" / "pace_publications.bib"
SLEEP_BETWEEN_QUERIES_SEC = 0.5


def main():
    backup_path = backup_bib(BIB_PATH)
    if backup_path:
        print(f"Backed up current archive to {backup_path}")

    entries = load_bib(BIB_PATH)
    print(f"Refreshing citation counts for {len(entries)} entries...\n")

    updated = 0
    not_found = []

    for i, entry in enumerate(entries):
        doi = normalize_doi(entry.get("doi"))
        title_preview = (entry.get("title") or "")[:60]

        if not doi:
            print(f"[{i+1}/{len(entries)}] SKIP (no DOI): {title_preview}")
            continue

        try:
            doc = get_scix_by_doi(doi)
        except Exception as e:
            print(f"[{i+1}/{len(entries)}] WARNING: query failed for {doi}: {e}")
            not_found.append(doi)
            continue

        if not doc:
            print(f"[{i+1}/{len(entries)}] not found in SciX: {title_preview}")
            not_found.append(doi)
            continue

        record = extract_scix_fields(doc)
        new_count = record.get("citation_count")
        old_count = entry.get("citation_count")

        if new_count is not None:
            entry["citation_count"] = str(new_count)
            if str(new_count) != str(old_count):
                print(f"[{i+1}/{len(entries)}] {title_preview}: "
                      f"{old_count} -> {new_count}")
                updated += 1

        time.sleep(SLEEP_BETWEEN_QUERIES_SEC)

    save_bib(entries, BIB_PATH)
    print(f"\nDone. {updated} citation counts changed. "
          f"{len(not_found)} entries not found/failed.")
    if not_found:
        print("Not found/failed DOIs:", not_found)


if __name__ == "__main__":
    main()