"""
normalize_existing_bib.py

One-time migration script: enriches the manually-curated
data/pace_publications.bib with metadata fetched from SciX/OpenAlex
(abstract, citation_count, matched_terms, peer_reviewed, launch_period),
and normalizes DOI formatting.

Run from the project root:
    python scripts/normalize_existing_bib.py
"""

import sys
import os
import time
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from pacepubs.bibtex_io import load_bib, save_bib
from pacepubs.dedupe import normalize_doi
from pacepubs.query_scix import get_scix_by_doi, extract_scix_fields
from pacepubs.query_openalex import get_openalex_by_doi, extract_openalex_fields
from pacepubs.classify import compute_matched_terms, compute_launch_period, get_data_release_date
from pacepubs.config import load_search_terms_config, load_mission_config
from pacepubs.bibtex_io import load_bib, save_bib, sanitize_bibtex_value

BIB_PATH = PROJECT_ROOT / "data" / "pace_publications.bib"
SLEEP_BETWEEN_QUERIES_SEC = 0.5


def determine_peer_reviewed_default(entry):
    """
    For existing manually-curated entries:
      - @article entries -> 'yes'
      - everything else (e.g. @inproceedings) -> 'unknown', flagged for
        manual review per the user's stated workflow.
    Only sets the field if not already present (won't clobber a manual
    override if one is ever added by hand).
    """
    if "peer_reviewed" in entry and entry["peer_reviewed"]:
        return  # already set - don't overwrite

    if entry.get("ENTRYTYPE", "").lower() == "article":
        entry["peer_reviewed"] = "yes"
    else:
        entry["peer_reviewed"] = "unknown"


def fetch_metadata_for_doi(doi):
    """
    Query SciX first, then OpenAlex, for the given DOI.
    Returns (scix_fields_or_None, openalex_fields_or_None).
    Any individual query failure is caught and reported, not fatal.
    """
    scix_fields = None
    openalex_fields = None

    try:
        scix_doc = get_scix_by_doi(doi)
        if scix_doc:
            scix_fields = extract_scix_fields(scix_doc)
    except Exception as e:
        print(f"    WARNING: SciX query failed for doi={doi}: {e}")

    try:
        openalex_work = get_openalex_by_doi(doi)
        if openalex_work:
            openalex_fields = extract_openalex_fields(openalex_work)
    except Exception as e:
        print(f"    WARNING: OpenAlex query failed for doi={doi}: {e}")

    return scix_fields, openalex_fields


def merge_metadata_into_entry(entry, scix_fields, openalex_fields,
                               search_terms_config, release_date):
    """
    Update `entry` (a bibtexparser entry dict) in place using whatever
    metadata is available from scix_fields / openalex_fields (either
    may be None if that source had no record for this DOI).
    """
    # --- abstract: prefer SciX (plain text, no reconstruction needed),
    #     fall back to OpenAlex's reconstructed abstract ---
    abstract = None
    if scix_fields and scix_fields.get("abstract"):
        abstract = scix_fields["abstract"]
    elif openalex_fields and openalex_fields.get("abstract"):
        abstract = openalex_fields["abstract"]

    if abstract:
        entry["abstract"] = sanitize_bibtex_value(abstract)

    # --- citation count: prefer SciX, fall back to OpenAlex ---
    citation_count = None
    if scix_fields and scix_fields.get("citation_count") is not None:
        citation_count = scix_fields["citation_count"]
    elif openalex_fields and openalex_fields.get("citation_count") is not None:
        citation_count = openalex_fields["citation_count"]

    if citation_count is not None:
        entry["citation_count"] = str(citation_count)

    # --- matched terms: computed from title + abstract ---
    title = entry.get("title", "")
    text_for_matching = f"{title} {abstract or ''}"
    matched = compute_matched_terms(text_for_matching, search_terms_config)
    if matched:
        entry["matched_terms"] = ", ".join(matched)
    else:
        entry["matched_terms"] = ""
        print(f"    NOTE: no matched terms found for '{title[:60]}...' - "
              f"flag for manual review")

    # --- launch period: prefer OpenAlex's precise pub_date, fall back
    #     to year-only logic from the entry itself ---
    year = entry.get("year")
    month = None
    day = None

    if openalex_fields and openalex_fields.get("pub_date"):
        try:
            date_parts = openalex_fields["pub_date"].split("-")
            year, month, day = date_parts[0], date_parts[1], date_parts[2]
        except (IndexError, ValueError):
            pass

    if year:
        period = compute_launch_period(year=year, release_date=release_date,
                                        month=month, day=day)
        entry["launch_period"] = period
        if period == "unknown":
            print(f"    NOTE: launch_period is 'unknown' for '{title[:60]}...' - "
                  f"flag for manual review")
    else:
        entry["launch_period"] = "unknown"

    # --- source tracking: this entry came from the user's manual
    #     curation, regardless of where the *metadata* came from ---
    entry["source"] = "manual"


def main():
    print(f"Loading existing archive from {BIB_PATH} ...")
    entries = load_bib(BIB_PATH)
    print(f"Loaded {len(entries)} entries.\n")

    search_terms_config = load_search_terms_config(PROJECT_ROOT / "configs" / "search_terms.yml")
    mission_config = load_mission_config(PROJECT_ROOT / "configs" / "mission_config.yml")
    release_date = get_data_release_date(mission_config)

    flagged_for_review = []

    for i, entry in enumerate(entries):
        title_preview = entry.get("title", "(no title)")[:60]
        print(f"[{i+1}/{len(entries)}] {title_preview}...")

        # --- normalize DOI in place ---
        raw_doi = entry.get("doi")
        doi = normalize_doi(raw_doi)

        if not doi:
            print(f"    WARNING: no DOI present - skipping metadata fetch")
            entry["peer_reviewed"] = entry.get("peer_reviewed") or "unknown"
            entry["source"] = "manual"
            entry["matched_terms"] = entry.get("matched_terms", "")
            entry["launch_period"] = entry.get("launch_period", "unknown")
            flagged_for_review.append((entry.get("ID"), "no DOI"))
            continue

        entry["doi"] = doi  # overwrite with normalized bare form

        # --- fetch metadata from SciX / OpenAlex ---
        scix_fields, openalex_fields = fetch_metadata_for_doi(doi)

        if not scix_fields and not openalex_fields:
            print(f"    WARNING: not found in SciX or OpenAlex")
            flagged_for_review.append((entry.get("ID"), "not found in either source"))

        # --- merge whatever we got into the entry ---
        merge_metadata_into_entry(entry, scix_fields, openalex_fields,
                                   search_terms_config, release_date)

        # --- peer_reviewed default (only sets if not already present) ---
        determine_peer_reviewed_default(entry)

        time.sleep(SLEEP_BETWEEN_QUERIES_SEC)

    print(f"\nSaving enriched archive back to {BIB_PATH} ...")
    save_bib(entries, BIB_PATH)
    print("Done.")

    if flagged_for_review:
        print(f"\n{len(flagged_for_review)} entries flagged for manual review:")
        for entry_id, reason in flagged_for_review:
            print(f"  - {entry_id}: {reason}")


if __name__ == "__main__":
    main()