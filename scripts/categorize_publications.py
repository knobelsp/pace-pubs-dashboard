"""
categorize_publications.py

B3: secondary review - categorize each accepted publication in
pace_publications.bib by instrument, discipline, and type/purpose, and
confirm/resolve its launch_period. Presented one entry at a time so the
full title/abstract are comfortably readable while classifying.

Results are saved to data/categorized_publications.json, keyed by DOI,
with a per-entry status of 'pending' or 'finalized'. Navigation
(Previous/Next) does NOT auto-save - use the Save button explicitly.

Run from the project root:
    streamlit run scripts/categorize_publications.py
"""

import sys
import pathlib
import datetime

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import streamlit as st

from pacepubs.bibtex_io import load_bib, save_bib, backup_bib
from pacepubs.categorize_io import load_categorized, save_categorized
from pacepubs.candidates_io import load_candidates_json, save_candidates_json
from pacepubs.config import load_categories_config
from pacepubs.dedupe import normalize_doi


BIB_PATH = PROJECT_ROOT / "data" / "pace_publications.bib"
CATEGORIZED_PATH = PROJECT_ROOT / "data" / "categorized_publications.json"
CATEGORIES_CONFIG_PATH = PROJECT_ROOT / "configs" / "categories.yml"
REJECTED_PATH = PROJECT_ROOT / "data" / "candidates_rejected.json"

ALWAYS_INCLUDED_INSTRUMENT = "PACE"
LAUNCH_PERIOD_OPTIONS = ["pre-launch", "post-launch", "unknown"]


def parse_matched_terms(entry):
    raw = entry.get("matched_terms") or ""
    return [t.strip() for t in raw.split(",") if t.strip()]


def default_record_for_entry(entry, categories_config):
    doi = normalize_doi(entry.get("doi"))
    matched_terms = parse_matched_terms(entry)

    instrument_map = categories_config.get("acronym_instrument_map", {})
    type_map = categories_config.get("acronym_type_map", {})

    suggested_instruments = {ALWAYS_INCLUDED_INSTRUMENT}
    for t in matched_terms:
        suggested_instruments.update(instrument_map.get(t, []))

    suggested_types = set()
    for t in matched_terms:
        suggested_types.update(type_map.get(t, []))

    return {
        "doi": doi,
        "instruments": sorted(suggested_instruments),
        "disciplines": [],
        "types": sorted(suggested_types),
        "launch_period": entry.get("launch_period") or "unknown",
        "status": "pending",
        "date_reviewed": None,
    }


def citation_sort_key(entry):
    try:
        return -float(entry.get("citation_count") or 0)
    except (ValueError, TypeError):
        return 0


st.set_page_config(page_title="PACE Categorization", layout="wide")

categories_config = load_categories_config(CATEGORIES_CONFIG_PATH)

bib_entries = load_bib(BIB_PATH)
entries_by_doi = {}
for e in bib_entries:
    doi = normalize_doi(e.get("doi"))
    if doi:
        entries_by_doi[doi] = e

categorized = load_categorized(CATEGORIZED_PATH)

added_any = False
for doi, entry in entries_by_doi.items():
    if doi not in categorized:
        categorized[doi] = default_record_for_entry(entry, categories_config)
        added_any = True
if added_any:
    save_categorized(categorized, CATEGORIZED_PATH)

ordered_dois = sorted(entries_by_doi.keys(),
                       key=lambda d: citation_sort_key(entries_by_doi[d]))

# --- sidebar: compact summary + filter ---
total = len(ordered_dois)
finalized_count = sum(1 for d in ordered_dois if categorized[d]["status"] == "finalized")
st.sidebar.write(f"**{finalized_count} / {total} finalized**")
show_filter = st.sidebar.radio("Show", ["Pending only", "All"], label_visibility="collapsed")

if show_filter == "Pending only":
    filtered_dois = [d for d in ordered_dois if categorized[d]["status"] == "pending"]
else:
    filtered_dois = ordered_dois

if not filtered_dois:
    st.success("Nothing to review under the current filter.")
    st.stop()

if "cat_index" not in st.session_state:
    st.session_state.cat_index = 0
st.session_state.cat_index = max(0, min(st.session_state.cat_index, len(filtered_dois) - 1))

current_doi = filtered_dois[st.session_state.cat_index]
entry = entries_by_doi[current_doi]
record = categorized[current_doi]


def save_current():
    record["instruments"] = list(st.session_state[f"instr_{current_doi}"] or [])
    record["disciplines"] = list(st.session_state[f"disc_{current_doi}"] or [])
    record["types"] = list(st.session_state[f"type_{current_doi}"] or [])
    record["launch_period"] = st.session_state[f"launch_{current_doi}"] or "unknown"
    finalize_checked = st.session_state[f"final_{current_doi}"]
    record["status"] = "finalized" if finalize_checked else "pending"
    if finalize_checked and not record.get("date_reviewed"):
        record["date_reviewed"] = datetime.date.today().isoformat()
    categorized[current_doi] = record
    save_categorized(categorized, CATEGORIZED_PATH)


# --- TOP navigation row (stays in a fixed position regardless of
#     abstract length below) ---
nav_col1, nav_col2, nav_col3 = st.columns(3)
with nav_col1:
    if st.button("⬅ Previous", use_container_width=True, key="prev_top"):
        st.session_state.cat_index = max(0, st.session_state.cat_index - 1)
        st.rerun()
with nav_col2:
    if st.button("💾 Save", use_container_width=True, type="primary", key="save_top"):
        save_current()
        st.success("Saved.")
with nav_col3:
    if st.button("Next ➡", use_container_width=True, key="next_top"):
        st.session_state.cat_index = min(len(filtered_dois) - 1, st.session_state.cat_index + 1)
        st.rerun()

# --- compact header line (title, authors, journal, links, progress) ---
authors = entry.get("author", "")
year = entry.get("year", "")
journal = entry.get("journal", "")
doi_url = entry.get("url") or f"https://doi.org/{current_doi}"
citation_count = entry.get("citation_count", "")

st.markdown(f"##### {entry.get('title', '(no title)')}")
st.markdown(
    f"{authors} — *{journal}*, **{year}** &nbsp;|&nbsp; "
    f"[DOI →]({doi_url}) &nbsp;|&nbsp; Citations: {citation_count} &nbsp;|&nbsp; "
    f"**{st.session_state.cat_index + 1} / {len(filtered_dois)}** ({show_filter}) "
    f"— `{record['status']}`"
)

abstract = entry.get("abstract", "")
if abstract:
    st.markdown(f"**Abstract:** {abstract}")
else:
    st.caption("(no abstract available)")

# --- categorization widgets ---
col1, col2 = st.columns(2)
with col1:
    st.pills("Instruments", options=categories_config["instruments"],
             selection_mode="multi", default=record["instruments"],
             key=f"instr_{current_doi}")
with col2:
    st.pills("Discipline", options=categories_config["disciplines"],
             selection_mode="multi", default=record["disciplines"],
             key=f"disc_{current_doi}")

st.pills("Type / Purpose", options=categories_config["types"],
         selection_mode="multi", default=record["types"],
         key=f"type_{current_doi}")

st.pills("Launch period", options=LAUNCH_PERIOD_OPTIONS,
         selection_mode="single", default=record["launch_period"],
         key=f"launch_{current_doi}")

st.checkbox("Mark as finalized", value=(record["status"] == "finalized"),
            key=f"final_{current_doi}")

with st.expander("⚠️ Remove this publication from the archive"):
    st.warning("This permanently removes the entry from pace_publications.bib "
               "and records it as rejected so it won't reappear in future "
               "discovery runs. This cannot be undone from this app (though "
               "a backup of the .bib file is created automatically).")
    confirm = st.checkbox("Yes, I'm sure I want to remove this publication",
                           key=f"confirm_remove_{current_doi}")
    if st.button("🗑 Remove Permanently", disabled=not confirm,
                 key=f"remove_btn_{current_doi}"):
        backup_path = backup_bib(BIB_PATH)

        all_bib_entries = load_bib(BIB_PATH)
        remaining_entries = [
            e for e in all_bib_entries if normalize_doi(e.get("doi")) != current_doi
        ]
        save_bib(remaining_entries, BIB_PATH)

        if current_doi in categorized:
            del categorized[current_doi]
            save_categorized(categorized, CATEGORIZED_PATH)

        rejected = load_candidates_json(REJECTED_PATH)
        rejected_dois = {r.get("doi") for r in rejected}
        if current_doi not in rejected_dois:
            rejected.append({
                "doi": current_doi,
                "title": entry.get("title"),
                "reason": "removed during categorization review",
                "date_removed": datetime.date.today().isoformat(),
            })
            save_candidates_json(rejected, REJECTED_PATH)

        st.session_state.cat_index = min(st.session_state.cat_index,
                                          len(filtered_dois) - 2)
        st.success(f"Removed. Backup saved to {backup_path}.")
        st.rerun()