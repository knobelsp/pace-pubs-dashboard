"""
discover_candidates.py

B1 step: search SciX (title/abstract) for all configured PACE-related
terms, exclude anything already accepted or previously rejected, and
write the remaining new candidates to data/candidates_pending.json for
manual review via the Streamlit app.

Run from the project root:
    python scripts/discover_candidates.py
"""

import sys
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from pacepubs.bibtex_io import load_bib
from pacepubs.dedupe import normalize_doi, merge_duplicate_records
from pacepubs.query_scix import search_scix_all, extract_scix_fields
from pacepubs.classify import compute_matched_terms, compute_launch_period, get_data_release_date
from pacepubs.config import load_search_terms_config, load_mission_config
from pacepubs.candidates_io import load_candidates_json, save_candidates_json


BIB_PATH = PROJECT_ROOT / "data" / "pace_publications.bib"
PENDING_PATH = PROJECT_ROOT / "data" / "candidates_pending.json"
REJECTED_PATH = PROJECT_ROOT / "data" / "candidates_rejected.json"
MIN_PUBLICATION_YEAR = 2016

# Doctypes that are categorically not eligible publications - excluded
# entirely before reaching the manual review queue. Based on observed
# SciX doctype values; extend this list if other non-publication types
# are spotted in future runs.
EXCLUDED_DOCTYPES = {"dataset", "software", "catalog", "talk",
                     "proposal", "pressrelease", "bookreview",
                     "obituary", "erratum", "eprint"}

def flatten_search_terms(search_terms_config):
    """
    Flatten search_terms.yml into a single list of strings (acronyms
    and all full-name variants) to pass to the search functions, which
    OR all terms together across title/abstract fields.
    """
    flat_terms = []
    for term_entry in search_terms_config["terms"]:
        flat_terms.append(term_entry["acronym"])
        flat_terms.extend(term_entry.get("full", []))
    return flat_terms


def determine_peer_reviewed_guess(record):
    """
    Best-effort peer_reviewed guess for a newly discovered candidate,
    based on SciX's doctype field.
    """
    doctype = record.get("doctype")
    if doctype == "article":
        return "yes"
    elif doctype is not None:
        return "unknown"  # e.g. 'inproceedings', 'abstract', etc. - needs human check
    return "unknown"


def build_url(record):
    """Construct a clickable DOI link if we don't already have a URL."""
    if record.get("url"):
        return record["url"]
    doi = record.get("doi")
    if doi:
        return f"https://doi.org/{doi}"
    return None


def main():
    print("Loading search terms and mission config...")
    search_terms_config = load_search_terms_config(PROJECT_ROOT / "configs" / "search_terms.yml")
    mission_config = load_mission_config(PROJECT_ROOT / "configs" / "mission_config.yml")
    release_date = get_data_release_date(mission_config)
    flat_terms = flatten_search_terms(search_terms_config)
    print(f"Searching for {len(flat_terms)} term variants:\n  {flat_terms}\n")

    print("Loading existing accepted archive...")
    accepted_entries = load_bib(BIB_PATH)
    known_dois = {normalize_doi(e.get("doi")) for e in accepted_entries if e.get("doi")}
    print(f"  {len(known_dois)} known DOIs already accepted.\n")

    print("Loading previously rejected candidates...")
    rejected = load_candidates_json(REJECTED_PATH)
    rejected_dois = {normalize_doi(r.get("doi")) for r in rejected if r.get("doi")}
    print(f"  {len(rejected_dois)} known DOIs already rejected.\n")

    print("Querying SciX...")
    scix_docs = search_scix_all(flat_terms, rows_per_page=100)
    scix_records = [extract_scix_fields(doc) for doc in scix_docs]
    print(f"  {len(scix_records)} raw records from SciX.\n")

    print("Merging any duplicate records (e.g. repeated pages)...")
    merged_records = merge_duplicate_records(scix_records)
    print(f"  {len(merged_records)} unique records after merging.\n")

    print("Filtering out already-known (accepted or rejected) DOIs...")
    new_candidates = []
    skipped_no_doi = 0

    for record in merged_records:
        doi = normalize_doi(record.get("doi"))

        if not doi:
            skipped_no_doi += 1
            continue  # can't reliably dedupe/track without a DOI - skip for now

        doctype = record.get("doctype")
        if doctype in EXCLUDED_DOCTYPES:
            continue  # not a publication at all - skip silently, don't even log as a candidate

        year = record.get("year")
        try:
            if year and int(year) < MIN_PUBLICATION_YEAR:
                continue  # too old to be relevant - skip silently
        except (ValueError, TypeError):
            pass  # if year is malformed/missing, don't exclude on this basis alone

        if doi in known_dois or doi in rejected_dois:
            continue

        # compute matched terms from title + abstract (strict word-boundary
        # matching - this is our real filter, independent of SciX's own
        # internal search relevance logic)
        text = f"{record.get('title', '')} {record.get('abstract', '')}"
        matched = compute_matched_terms(text, search_terms_config)

        if not matched:
            # SciX's search matched something (e.g. via stemming or a
            # field we didn't account for), but our strict post-filter
            # found no genuine term match in title/abstract - skip.
            continue

        # compute launch period (SciX doesn't give us a precise pub_date,
        # so this will often land on 'unknown' for release-year entries)
        year = record.get("year")
        launch_period = "unknown"
        if year:
            launch_period = compute_launch_period(year=year, release_date=release_date)

        candidate = {
            "doi": doi,
            "title": record.get("title"),
            "author": record.get("author"),
            "year": year,
            "journal": record.get("journal"),
            "abstract": record.get("abstract"),
            "url": build_url(record),
            "citation_count": record.get("citation_count"),
            "matched_terms": matched,
            "source": record.get("source"),
            "doctype": record.get("doctype"),
            "peer_reviewed_guess": determine_peer_reviewed_guess(record),
            "launch_period": launch_period,
            "decision": "undecided",  # to be set by the Streamlit review app
        }
        new_candidates.append(candidate)

    print(f"  {len(new_candidates)} new candidates found "
          f"({skipped_no_doi} skipped for missing DOI).\n")

    print("Merging with any existing pending candidates...")
    existing_pending = load_candidates_json(PENDING_PATH)
    existing_pending_dois = {normalize_doi(c.get("doi")) for c in existing_pending if c.get("doi")}

    truly_new = [c for c in new_candidates if c["doi"] not in existing_pending_dois]
    combined_pending = existing_pending + truly_new

    print(f"  {len(truly_new)} candidates are newly added to the pending list.")
    print(f"  {len(combined_pending)} total candidates now pending review.\n")

    save_candidates_json(combined_pending, PENDING_PATH)
    print(f"Saved to {PENDING_PATH}")


if __name__ == "__main__":
    main()