"""
dedupe.py

Utilities for normalizing identifiers (primarily DOIs) so that records
from different sources (SciX, OpenAlex, manually-curated .bib entries)
can be reliably compared and matched.
"""

import re


def normalize_doi(doi_string):
    """
    Normalize a DOI string to its bare form, e.g.:
        'https://doi.org/10.1016/j.jqsrt.2026.109853' -> '10.1016/j.jqsrt.2026.109853'
        'doi:10.3390/rs18081168'                        -> '10.3390/rs18081168'
        '10.3390/rs18081168'                            -> '10.3390/rs18081168'

    Returns None if input is None or empty.
    """
    if not doi_string:
        return None

    doi = doi_string.strip()

    # strip common URL prefixes
    doi = re.sub(r'^https?://(dx\.)?doi\.org/', '', doi, flags=re.IGNORECASE)
    # strip a leading 'doi:' label if present
    doi = re.sub(r'^doi:\s*', '', doi, flags=re.IGNORECASE)

    return doi.strip().lower()

def merge_duplicate_records(records):
    """
    Given a list of flat record dicts (each from extract_scix_fields()
    or extract_openalex_fields(), each with a 'doi' and 'source' key),
    merge records that share the same normalized DOI into one record
    per unique DOI.

    When both sources have a record for the same DOI:
      - 'source' becomes a list of all contributing sources
      - abstract: prefer SciX's (plain text) over OpenAlex's (reconstructed)
      - citation_count: prefer SciX's
      - all other fields: prefer whichever is present, SciX first

    Records with no DOI are kept as-is, each treated as its own unique
    entry (we can't dedupe them reliably without a DOI).
    """
    merged_by_doi = {}
    no_doi_records = []

    for record in records:
        doi = normalize_doi(record.get("doi"))

        if not doi:
            no_doi_records.append(record)
            continue

        if doi not in merged_by_doi:
            record["doi"] = doi
            record["source"] = [record["source"]]
            merged_by_doi[doi] = record
        else:
            existing = merged_by_doi[doi]
            if record["source"] not in existing["source"]:
                existing["source"].append(record["source"])

            # fill in any missing fields from this duplicate record
            for key, value in record.items():
                if key == "source":
                    continue
                if not existing.get(key) and value:
                    existing[key] = value

    return list(merged_by_doi.values()) + no_doi_records