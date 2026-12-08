"""
query_scix.py

Functions for querying the NASA SciX (ADS) Search API.
"""

import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

SCIX_BASE_URL = "https://api.adsabs.harvard.edu/v1/search/query"
SCIX_FIELDS = "title,author,year,citation_count,doctype,bibcode,doi,abstract,pub"


def _get_token():
    token = os.getenv("SCIX_API_TOKEN")
    if not token:
        raise ValueError("SCIX_API_TOKEN not set - check your .env file")
    return token


def get_scix_by_doi(doi):
    """
    Fetch a single record from SciX by DOI. Returns the doc dict, or
    None if not found.
    """
    token = _get_token()
    headers = {"Authorization": f"Bearer {token}"}
    params = {
        "q": f'doi:"{doi}"',
        "fl": SCIX_FIELDS,
        "rows": 1,
    }
    response = requests.get(SCIX_BASE_URL, headers=headers, params=params)
    response.raise_for_status()

    docs = response.json()["response"]["docs"]
    return docs[0] if docs else None


def search_scix_title_abstract(query_terms, start=0, rows=200):
    """
    Search SciX for any of the given terms appearing in the title OR
    abstract fields. `query_terms` is a flat list of strings (acronyms
    and/or full-name phrases).

    Returns the raw JSON response (caller handles pagination using
    'start' and checking response['numFound']).
    """
    token = _get_token()
    headers = {"Authorization": f"Bearer {token}"}

    # build (title:"X" OR abstract:"X" OR title:"Y" OR abstract:"Y" OR ...)
    clauses = []
    for term in query_terms:
        clauses.append(f'title:"{term}"')
        clauses.append(f'abstract:"{term}"')
    query_string = "(" + " OR ".join(clauses) + ")"

    params = {
        "q": query_string,
        "fl": SCIX_FIELDS,
        "rows": rows,
        "start": start,
    }

    response = requests.get(SCIX_BASE_URL, headers=headers, params=params)
    response.raise_for_status()

    return response.json()


def search_scix_all(query_terms, rows_per_page=200, sleep_sec=0.5):
    """
    Paginate through all SciX results for the given query terms and
    return a combined list of docs.

    NOTE: SciX/ADS rate limits are not something I can verify directly -
    the sleep_sec delay between pages is a conservative precaution.
    Check your SciX account dashboard for your actual daily quota and
    adjust if needed.
    """
    all_docs = []
    start = 0

    while True:
        result = search_scix_title_abstract(query_terms, start=start, rows=rows_per_page)
        docs = result["response"]["docs"]
        num_found = result["response"]["numFound"]

        all_docs.extend(docs)
        start += rows_per_page

        print(f"  SciX: retrieved {len(all_docs)} of {num_found}")

        if start >= num_found:
            break

        time.sleep(sleep_sec)

    return all_docs

def _first_or_none(value):
    """Unwrap a single-element list to its contents, or pass through
    a plain value unchanged. Handles ADS/SciX's inconsistent list-wrapping."""
    if isinstance(value, list):
        return value[0] if value else None
    return value


def extract_scix_fields(doc):
    """
    Given a raw SciX 'doc' dict, extract a flat dict of just the fields
    we need, matching the same schema produced by extract_openalex_fields().
    """
    return {
        "title": _first_or_none(doc.get("title")),
        "author": doc.get("author", []),  # already a clean list of "Last, First" strings
        "year": doc.get("year"),
        "pub_date": None,  # SciX doesn't give us a precise date in our current field list
        "doi": _first_or_none(doc.get("doi")),
        "citation_count": doc.get("citation_count"),
        "journal": doc.get("pub"),
        "abstract": doc.get("abstract"),
        "doctype": doc.get("doctype"),
        "source": "SciX",
    }