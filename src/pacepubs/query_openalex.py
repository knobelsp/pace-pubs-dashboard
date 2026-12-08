"""
query_openalex.py

Functions for querying the OpenAlex API (no key required; include an
email for the "polite pool" - faster, more reliable rate limits).
"""

import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

OPENALEX_BASE_URL = "https://api.openalex.org/works"


def _get_email():
    email = os.getenv("OPENALEX_EMAIL")
    if not email:
        raise ValueError("OPENALEX_EMAIL not set - check your .env file")
    return email


def get_openalex_by_doi(doi):
    """
    Fetch a single work from OpenAlex by DOI. Returns the work dict,
    or None if not found.
    """
    email = _get_email()
    url = f"{OPENALEX_BASE_URL}/doi:{doi}"
    params = {"mailto": email}

    response = requests.get(url, params=params)

    if response.status_code == 404:
        return None
    response.raise_for_status()

    return response.json()


def search_openalex_title_abstract(query_terms, cursor="*", per_page=200):
    """
    Search OpenAlex for works where the title OR abstract contains any
    of the given terms. Returns one page of raw JSON response; caller
    handles cursor-based pagination.
    """
    email = _get_email()

    # OpenAlex supports title.search and abstract.search filters, OR'd
    # together via a pipe-separated filter value within the same field,
    # but to OR across *different* fields we combine via filter=title.search:X|abstract.search:X
    # NOTE: I have not been able to verify this exact filter syntax against
    # live OpenAlex documentation in this conversation - please sanity-check
    # the first response carefully and consult https://docs.openalex.org
    # if results look wrong, and let me know so we can adjust.
    term_filter = "|".join(query_terms)
    filter_string = f"title_and_abstract.search:{term_filter}"

    params = {
        "filter": filter_string,
        "per-page": per_page,
        "cursor": cursor,
        "mailto": email,
    }

    response = requests.get(OPENALEX_BASE_URL, params=params)
    response.raise_for_status()

    return response.json()


def search_openalex_all(query_terms, per_page=200, sleep_sec=0.2):
    """
    Paginate through all OpenAlex results using cursor pagination.
    """
    all_results = []
    cursor = "*"

    while cursor:
        result = search_openalex_title_abstract(query_terms, cursor=cursor, per_page=per_page)
        results_page = result["results"]
        all_results.extend(results_page)

        cursor = result["meta"].get("next_cursor")

        print(f"  OpenAlex: retrieved {len(all_results)} of {result['meta']['count']}")

        if not cursor or not results_page:
            break

        time.sleep(sleep_sec)

    return all_results

def reconstruct_abstract(inverted_index):
    """
    Reconstruct plain-text abstract from OpenAlex's inverted index format:
        {'The': [0], 'quick': [1], 'fox': [2, 5], ...}
    -> 'The quick fox ... fox'

    Returns None if inverted_index is None or empty.
    """
    if not inverted_index:
        return None

    # build position -> word mapping, then sort by position
    position_word_pairs = []
    for word, positions in inverted_index.items():
        for pos in positions:
            position_word_pairs.append((pos, word))

    position_word_pairs.sort(key=lambda pair: pair[0])

    words = [word for _, word in position_word_pairs]
    return " ".join(words)


def extract_openalex_fields(work):
    """
    Given a raw OpenAlex 'work' dict (from get_openalex_by_doi or a
    search result), extract a flat dict of just the fields we need,
    using consistent names matching our internal schema.
    """
    authors = [a["author"]["display_name"] for a in work.get("authorships", [])]

    journal = None
    primary_location = work.get("primary_location")
    if primary_location and primary_location.get("source"):
        journal = primary_location["source"].get("display_name")

    abstract = reconstruct_abstract(work.get("abstract_inverted_index"))

    return {
        "title": work.get("title"),
        "author": authors,
        "year": work.get("publication_year"),
        "pub_date": work.get("publication_date"),
        "doi": work.get("doi"),  # still full URL - normalize later via dedupe.normalize_doi()
        "citation_count": work.get("cited_by_count"),
        "journal": journal,
        "abstract": abstract,
        "source": "OpenAlex",
    }