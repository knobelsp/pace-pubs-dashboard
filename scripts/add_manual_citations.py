"""
add_manual_citations.py

Manually add known publications (by DOI) directly to the accepted
archive (data/pace_publications.bib), bypassing the discovery/review
queue entirely. Intended for publications you've already identified
and vetted yourself.

Sits in the workflow after step 2 (review_candidates.py) and before
step 3 (categorize_publications.py) - newly added entries will appear
as "pending" the next time categorize_publications.py is run.

Every publication added through this script is assumed to be
peer-reviewed (peer_reviewed is set to "yes" unconditionally).

Usage:
    python scripts/add_manual_citations.py [path_to_doi_list.txt]

If no path is given, defaults to data/manual_additions.txt. The input
file should contain one DOI per line; blank lines and lines starting
with '#' are ignored.
"""

import sys
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from pacepubs.bibtex_io import (
    load_bib, save_bib, backup_bib, sanitize_bibtex_value, parse_authors
)
from pacepubs.dedupe import normalize_doi
from pacepubs.query_scix import get_scix_by_doi, extract_scix_fields
from pacepubs.classify import compute_matched_terms, compute_launch_period, get_data_release_date
from pacepubs.config import load_search_terms_config, load_mission_config
from pacepubs.candidates_io import load_candidates_json


BIB_PATH = PROJECT_ROOT / "data" / "pace_publications.bib"
PENDING_PATH = PROJECT_ROOT / "data" / "candidates_pending.json"
REJECTED_PATH = PROJECT_ROOT / "data" / "candidates_rejected.json"
DEFAULT_INPUT_PATH = PROJECT_ROOT / "data" / "manual_additions.txt"

# Same exclusion list used in discover_candidates.py - kept in sync
# manually for now.
EXCLUDED_DOCTYPES = {"dataset", "software", "catalog", "talk",
                     "proposal", "pressrelease", "bookreview",
                     "obituary", "erratum", "eprint"}


def read_doi_list(path):
    """Read a plain text file of DOIs, one per line, ignoring blank
    lines and lines starting with '#' (comments)."""
    dois = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                dois.append(line)
    return dois


def build_url(record):
    if record.get("url"):
        return record["url"]
    doi = record.get("doi")
    if doi:
        return f"https://doi.org/{doi}"
    return None


def record_to_bibtex_entry(record, doi, matched_terms, launch_period, existing_ids):
    """Convert an extracted SciX record into a bibtexparser-style entry
    dict, with a unique citation key."""
    authors = record.get("author") or []
    first_author_last = "unknown"
    if authors:
        first_author_last = authors[0].split(",")[0].strip()

    year = record.get("year") or ""
    base_id = f"{first_author_last}{year}".replace(" ", "")
    cite_key = base_id
    suffix = ord("a")
    while cite_key in existing_ids:
        cite_key = f"{base_id}{chr(suffix)}"
        suffix += 1

    entry = {
        "ENTRYTYPE": "article" if record.get("doctype") == "article" else "inproceedings",
        "ID": cite_key,
        "title": sanitize_bibtex_value(record.get("title") or ""),
        "year": str(year),
        "doi": doi,
        "url": build_url(record) or "",
        "journal": record.get("journal") or "",
        "abstract": sanitize_bibtex_value(record.get("abstract") or ""),
        "citation_count": str(record.get("citation_count") or ""),
        "matched_terms": ", ".join(matched_terms),
        "source": "manual",
        "peer_reviewed": "yes",
        "launch_period": launch_period,
    }

    if authors:
        entry["author"] = " and ".join(authors)

    return entry


def main():
    input_path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_INPUT_PATH

    if not input_path.exists():
        print(f"ERROR: input file not found: {input_path}")
        print(f"Create it with one DOI per line, e.g.:\n"
              f"  10.3390/rs18081168\n")
        sys.exit(1)

    print(f"Reading DOI list from {input_path} ...")
    raw_dois = read_doi_list(input_path)
    print(f"  {len(raw_dois)} DOIs listed.\n")

    print("Loading search terms and mission config...")
    search_terms_config = load_search_terms_config(PROJECT_ROOT / "configs" / "search_terms.yml")
    mission_config = load_mission_config(PROJECT_ROOT / "configs" / "mission_config.yml")
    release_date = get_data_release_date(mission_config)

    print("Loading existing accepted archive...")
    accepted_entries = load_bib(BIB_PATH)
    known_dois = {normalize_doi(e.get("doi")) for e in accepted_entries if e.get("doi")}
    existing_ids = {e["ID"] for e in accepted_entries}
    print(f"  {len(known_dois)} known DOIs already accepted.\n")

    print("Loading previously rejected candidates...")
    rejected = load_candidates_json(REJECTED_PATH)
    rejected_dois = {normalize_doi(r.get("doi")) for r in rejected if r.get("doi")}
    print(f"  {len(rejected_dois)} known DOIs already rejected.\n")

    print("Loading currently pending candidates...")
    pending = load_candidates_json(PENDING_PATH)
    pending_dois = {normalize_doi(p.get("doi")) for p in pending if p.get("doi")}
    print(f"  {len(pending_dois)} DOIs currently awaiting review.\n")

    already_accepted = []
    already_rejected = []
    already_pending = []
    excluded_doctype = []
    not_found = []
    added = []

    for raw_doi in raw_dois:
        doi = normalize_doi(raw_doi)

        if doi in known_dois:
            already_accepted.append(raw_doi)
            continue

        if doi in rejected_dois:
            already_rejected.append(raw_doi)
            continue

        if doi in pending_dois:
            already_pending.append(raw_doi)
            continue

        print(f"Querying SciX for {doi} ...")
        try:
            doc = get_scix_by_doi(doi)
        except Exception as e:
            print(f"    WARNING: query failed: {e}")
            not_found.append(raw_doi)
            continue

        if not doc:
            print(f"    not found in SciX")
            not_found.append(raw_doi)
            continue

        record = extract_scix_fields(doc)

        if record.get("doctype") in EXCLUDED_DOCTYPES:
            print(f"    excluded - doctype is '{record.get('doctype')}'")
            excluded_doctype.append(raw_doi)
            continue

        text = f"{record.get('title', '')} {record.get('abstract', '')}"
        matched_terms = compute_matched_terms(text, search_terms_config)

        year = record.get("year")
        launch_period = "unknown"
        if year:
            launch_period = compute_launch_period(year=year, release_date=release_date)

        new_entry = record_to_bibtex_entry(record, doi, matched_terms, launch_period, existing_ids)
        existing_ids.add(new_entry["ID"])
        accepted_entries.append(new_entry)
        added.append(raw_doi)
        print(f"    added as '{new_entry['ID']}'")

    print("\n--- Summary ---")
    print(f"Added:                   {len(added)} -> {added}")
    print(f"Already accepted:        {len(already_accepted)} -> {already_accepted}")
    print(f"Already rejected:        {len(already_rejected)} -> {already_rejected}")
    print(f"Already pending review:  {len(already_pending)} -> {already_pending}")
    print(f"Excluded doctype:        {len(excluded_doctype)} -> {excluded_doctype}")
    print(f"Not found in SciX:       {len(not_found)} -> {not_found}")

    if added:
        backup_path = backup_bib(BIB_PATH)
        if backup_path:
            print(f"\nBacked up archive to {backup_path}")
        save_bib(accepted_entries, BIB_PATH)
        print(f"Saved {len(added)} new entries to {BIB_PATH}")
    else:
        print("\nNo new entries to save.")


if __name__ == "__main__":
    main()