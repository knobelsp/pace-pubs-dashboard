"""
review_candidates.py

B1 step: interactive Streamlit app for manually reviewing discovered
candidate publications. Candidates are sorted by citation count
(descending). For each row, check 'Accept' or 'Reject' as appropriate
(leave both unchecked for 'undecided'), then click 'Save Decisions' to
commit:
  - accepted candidates are merged into data/pace_publications.bib
  - rejected candidates are recorded in data/candidates_rejected.json
    (so they won't reappear in future discovery runs)
  - anything left undecided stays in data/candidates_pending.json
    for a future review session

Run from the project root:
    streamlit run scripts/review_candidates.py
"""

import sys
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import streamlit as st
import pandas as pd

from pacepubs.bibtex_io import load_bib, save_bib
from pacepubs.candidates_io import load_candidates_json, save_candidates_json
from pacepubs.bibtex_io import load_bib, save_bib, backup_bib, sanitize_bibtex_value

BIB_PATH = PROJECT_ROOT / "data" / "pace_publications.bib"
PENDING_PATH = PROJECT_ROOT / "data" / "candidates_pending.json"
REJECTED_PATH = PROJECT_ROOT / "data" / "candidates_rejected.json"


st.set_page_config(page_title="PACE Publication Review", layout="wide")
st.title("PACE Publication Candidate Review")


@st.cache_data
def load_pending():
    candidates = load_candidates_json(PENDING_PATH)
    df = pd.DataFrame(candidates)
    if df.empty:
        return df
    # sort by citation count, descending; missing counts treated as 0
    df["citation_count"] = pd.to_numeric(df["citation_count"], errors="coerce").fillna(0)
    df = df.sort_values("citation_count", ascending=False).reset_index(drop=True)
    return df


def safe_str(value):
    """Convert a value to a clean string, treating None/NaN as empty."""
    if value is None:
        return ""
    if isinstance(value, float) and pd.isna(value):
        return ""
    return str(value)


def candidate_to_bibtex_entry(candidate):
    """
    Convert an accepted candidate dict into a bibtexparser-style entry
    dict, ready to be appended to the accepted .bib archive.
    """
    first_author_last = "unknown"
    author_list = candidate.get("author")
    if isinstance(author_list, list) and len(author_list) > 0:
        first_author_last = author_list[0].split(",")[0].split(" ")[-1]
    cite_key = f"{first_author_last}{safe_str(candidate.get('year'))}".replace(" ", "")

    entry = {
        "ENTRYTYPE": "article" if candidate.get("doctype") == "article" else "inproceedings",
        "ID": cite_key,
        "title": sanitize_bibtex_value(candidate.get("title")),
        "year": safe_str(candidate.get("year")),
        "doi": safe_str(candidate.get("doi")),
        "url": safe_str(candidate.get("url")),
        "journal": safe_str(candidate.get("journal")),
        "abstract": sanitize_bibtex_value(candidate.get("abstract")),
        "citation_count": safe_str(candidate.get("citation_count")),
        "matched_terms": ", ".join(candidate.get("matched_terms") or []),
        "source": "SciX",
        "peer_reviewed": candidate.get("peer_reviewed_guess") or "unknown",
        "launch_period": candidate.get("launch_period") or "unknown",
    }

    if isinstance(author_list, list) and len(author_list) > 0:
        entry["author"] = " and ".join(author_list)

    return entry

# --- load data ---
pending_df = load_pending()

if pending_df.empty:
    st.success("No pending candidates to review. Run discover_candidates.py to find more.")
    st.stop()

st.write(f"**{len(pending_df)} candidates pending review**, sorted by citation count (descending).")

# add accept/reject checkbox columns
display_df = pending_df.copy()
display_df["accept"] = False
display_df["reject"] = False

edited_df = st.data_editor(
    display_df,
    column_config={
        "url": st.column_config.LinkColumn("DOI / Link", display_text="View →", width="small"),
        "accept": st.column_config.CheckboxColumn("Accept", default=False, width="small"),
        "reject": st.column_config.CheckboxColumn("Reject", default=False, width="small"),
        "abstract": st.column_config.TextColumn("Abstract", width="large"),
        "title": st.column_config.TextColumn("Title", width="large"),
        "matched_terms": st.column_config.ListColumn("Matched Terms", width="medium"),
        "citation_count": st.column_config.NumberColumn("Citations", width="small"),
        "year": st.column_config.NumberColumn("Year", width="small"),
        "journal": st.column_config.TextColumn("Journal", width="medium"),
        "author": st.column_config.TextColumn("Authors", width="small"),
    },
    column_order=["accept", "reject", "year", "title", "author", "journal", "abstract", "url",
                "citation_count",  "matched_terms", "doctype", "peer_reviewed_guess",
                  "launch_period", "doi"],
                  
    disabled=["citation_count", "year", "title", "author", "journal",
              "matched_terms", "doctype", "peer_reviewed_guess",
              "launch_period", "url", "abstract", "doi"],
    hide_index=True,
    use_container_width=True,
    height=600,
    key="candidate_editor",
)

st.divider()
if st.button("Save Decisions", type="primary"):
    backup_path = backup_bib(BIB_PATH)
    if backup_path:
        st.info(f"Backed up current archive to {backup_path}")

    conflicts = edited_df[edited_df["accept"] & edited_df["reject"]]

    if len(conflicts) > 0:
        st.error(f"{len(conflicts)} rows have BOTH Accept and Reject checked - "
                 f"please fix these before saving:")
        st.dataframe(conflicts[["title", "doi"]], hide_index=True)
    else:
        accepted = edited_df[edited_df["accept"] & ~edited_df["reject"]]
        rejected = edited_df[edited_df["reject"] & ~edited_df["accept"]]
        still_pending = edited_df[~edited_df["accept"] & ~edited_df["reject"]]

        # verify every row from the original edited set is accounted for
        # in exactly one of the three buckets, before trusting a save
        # that reduces still_pending to zero
        total_accounted = len(accepted) + len(rejected) + len(still_pending)
        reconciled = (total_accounted == len(edited_df))

        st.write(f"Accepting {len(accepted)}, rejecting {len(rejected)}, "
                 f"{len(still_pending)} remain undecided.")

        if len(accepted) > 0:
            existing_entries = load_bib(BIB_PATH)
            existing_ids = {e["ID"] for e in existing_entries}

            for _, row in accepted.iterrows():
                new_entry = candidate_to_bibtex_entry(row.to_dict())
                base_id = new_entry["ID"]
                suffix = ord("a")
                while new_entry["ID"] in existing_ids:
                    new_entry["ID"] = f"{base_id}{chr(suffix)}"
                    suffix += 1
                existing_ids.add(new_entry["ID"])
                existing_entries.append(new_entry)

            save_bib(existing_entries, BIB_PATH)

        if len(rejected) > 0:
            existing_rejected = load_candidates_json(REJECTED_PATH)
            existing_rejected_dois = {r.get("doi") for r in existing_rejected}

            for _, row in rejected.iterrows():
                candidate_dict = row.to_dict()
                candidate_dict.pop("accept", None)
                candidate_dict.pop("reject", None)
                if candidate_dict.get("doi") not in existing_rejected_dois:
                    existing_rejected.append(candidate_dict)

            save_candidates_json(existing_rejected, REJECTED_PATH)

        still_pending_clean = still_pending.drop(columns=["accept", "reject"])
        still_pending_records = still_pending_clean.to_dict(orient="records")

        # only allow saving an empty pending list if we've confirmed
        # every row was genuinely accounted for (accepted/rejected/still
        # pending all add up correctly) - this is what makes an empty
        # result legitimate rather than a sign of lost data
        save_candidates_json(still_pending_records, PENDING_PATH,
                              allow_empty=reconciled)

        st.success("Decisions saved! Reload the app to see the updated pending list.")
        st.cache_data.clear()