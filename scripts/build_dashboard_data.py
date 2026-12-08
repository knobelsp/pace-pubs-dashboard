"""
build_dashboard_data.py

Builds docs/data.json, the single static data file the public
dashboard reads. Only includes publications whose categorization
status is 'finalized' in data/categorized_publications.json.

Run from the project root:
    python scripts/build_dashboard_data.py
"""

import sys
import pathlib
import json
import datetime

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from pacepubs.bibtex_io import load_bib, parse_authors, strip_html_tags
from pacepubs.categorize_io import load_categorized
from pacepubs.dedupe import normalize_doi
from pacepubs.metrics import compute_h_index

BIB_PATH = PROJECT_ROOT / "data" / "pace_publications.bib"
CATEGORIZED_PATH = PROJECT_ROOT / "data" / "categorized_publications.json"
OUTPUT_PATH = PROJECT_ROOT / "docs" / "data.json"


def safe_int(value, default=0):
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


def main():
    bib_entries = load_bib(BIB_PATH)
    entries_by_doi = {}
    for e in bib_entries:
        doi = normalize_doi(e.get("doi"))
        if doi:
            entries_by_doi[doi] = e

    categorized = load_categorized(CATEGORIZED_PATH)

    publications = []
    skipped_no_bib_match = []

    for doi, cat_record in categorized.items():
        if cat_record.get("status") != "finalized":
            continue

        bib_entry = entries_by_doi.get(doi)
        if not bib_entry:
            skipped_no_bib_match.append(doi)
            continue

        publications.append({
            "doi": doi,
            "title": strip_html_tags(bib_entry.get("title", "")),
            "authors": parse_authors(bib_entry),
            "year": safe_int(bib_entry.get("year")),
            "journal": bib_entry.get("journal", ""),
            "citation_count": safe_int(bib_entry.get("citation_count")),
            "url": bib_entry.get("url") or f"https://doi.org/{doi}",
            "abstract": strip_html_tags(bib_entry.get("abstract", "")),
            "entrytype": bib_entry.get("ENTRYTYPE", ""),
            "peer_reviewed": bib_entry.get("peer_reviewed", "unknown"),
            "instruments": cat_record.get("instruments", []),
            "disciplines": cat_record.get("disciplines", []),
            "types": cat_record.get("types", []),
            "launch_period": cat_record.get("launch_period", "unknown"),
        })

    overall_h_index = compute_h_index([p["citation_count"] for p in publications])

    output = {
        "generated_date": datetime.date.today().isoformat(),
        "overall_h_index": overall_h_index,
        "total_publications": len(publications),
        "publications": publications,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"Wrote {len(publications)} finalized publications to {OUTPUT_PATH}")
    print(f"Overall h-index: {overall_h_index}")
    if skipped_no_bib_match:
        print(f"WARNING: {len(skipped_no_bib_match)} categorized DOIs had no "
              f"matching .bib entry (possibly removed since categorization): "
              f"{skipped_no_bib_match}")


if __name__ == "__main__":
    main()