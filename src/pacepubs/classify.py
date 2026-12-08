"""
classify.py

Term-matching and pre/post-launch classification logic.
"""

import re
import datetime
from .config import load_mission_config

def get_data_release_date(mission_config, mission_key="pace"):
    """Return the data release date as a datetime.date object."""
    date_str = mission_config[mission_key]["data_release_date"]
    return datetime.date.fromisoformat(date_str)


def compute_matched_terms(text, search_terms_config):
    """
    Given a block of text (typically title + abstract concatenated) and
    the loaded search_terms.yml config (a dict with a 'terms' list),
    return a list of acronyms whose acronym or any full-name variant
    appears in the text as a whole phrase (word-boundary match).

    Acronym matching is case-sensitive (acronyms are specific capitalization).
    Full-name phrase matching is case-insensitive.
    """
    if not text:
        return []

    matched = []

    for term_entry in search_terms_config["terms"]:
        acronym = term_entry["acronym"]
        full_variants = term_entry.get("full", [])

        acronym_pattern = r'\b' + re.escape(acronym) + r'\b'
        if re.search(acronym_pattern, text):
            matched.append(acronym)
            continue

        for full_name in full_variants:
            full_pattern = r'\b' + re.escape(full_name) + r'\b'
            if re.search(full_pattern, text, flags=re.IGNORECASE):
                matched.append(acronym)
                break

    return matched


def compute_launch_period(year, release_date, month=None, day=None):
    """
    Classify a publication as 'pre-launch', 'post-launch', or 'unknown'
    relative to the mission's data release date.

    Parameters
    ----------
    year : int or str
        Publication year.
    release_date : datetime.date
        The mission's data release date (loaded via get_data_release_date()).
    month, day : int or str, optional
        If available, used to disambiguate publications in the same
        calendar year as the release date.

    Returns
    -------
    str : 'pre-launch', 'post-launch', or 'unknown'

    Notes
    -----
    If the publication year matches the release year AND no month/day
    is available to disambiguate, this returns 'unknown' rather than
    guessing - these cases should be flagged for manual review.
    """
    year = int(year)
    release_year = release_date.year

    if year < release_year:
        return "pre-launch"
    if year > release_year:
        return "post-launch"

    # year == release_year: need month (and ideally day) to disambiguate
    if month is not None:
        try:
            month = int(month)
            day = int(day) if day is not None else 1
            pub_date = datetime.date(year, month, day)
            return "post-launch" if pub_date >= release_date else "pre-launch"
        except (ValueError, TypeError):
            pass

    return "unknown"  # ambiguous - same year as release, no month/day available