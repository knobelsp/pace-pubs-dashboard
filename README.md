


# PACE Publications Dashboard

A bibliometric tracking tool for the NASA PACE (Plankton, Aerosol, Cloud,
ocean Ecosystem) mission. This project discovers, curates, categorizes,
and displays peer-reviewed publications associated with the PACE mission
and its instruments (OCI, HARP2, SPEXone).


## What this project does

1. **Discovers** candidate publications by searching the [NASA SciX](https://scixplorer.org)
   literature database for mission- and instrument-related terms
2. **Filters** out non-article records (datasets, conference abstracts,
   preprints, etc.) and anything published before 2015
3. Provides a **manual review interface** (built with Streamlit) to
   accept or reject discovered candidates
4. Supports **manually adding known publications** by DOI, for cases
   where a publication is known but wasn't found via automated discovery
5. Provides a **secondary categorization interface** to tag each accepted
   publication by instrument, scientific discipline, type/purpose, and
   pre-/post-launch status
6. **Computes bibliometric statistics**, including an overall mission-level
   h-index (and per-filter h-index, computed live in the dashboard)
7. **Displays results** in an interactive, sortable, filterable dashboard
   (filter by instrument, discipline, type/purpose, launch period, author,
   or free-text keyword search across author/title/abstract), with export
   to BibTeX, RIS, and plain-text citation list formats


## Dashboard features
**Live dashboard:** https://knobelsp.github.io/pace-pubs-dashboard/

1. Sortable table (citations, year, first author, title, journal)
2. Filter by instrument, discipline, type/purpose, launch period, or author
3. Free-text keyword search across author, title, and abstract fields
4. Cumulative citation chart (reacts live to active filters)
5. Select individual publications (or all visible) and export to BibTeX, RIS, or a plain-text citation list

## Repository structure

```
pace-pubs-dashboard/
├── configs/
│   ├── search_terms.yml        # PACE-related search terms/acronyms
│   ├── mission_config.yml      # mission data-release date (for pre/post-launch classification)
│   └── categories.yml          # instrument/discipline/type category options
├── data/
│   ├── pace_publications.bib   # curated archive of accepted publications
│   ├── categorized_publications.json  # instrument/discipline/type/launch-period tags
│   ├── manual_additions.txt    # DOIs to manually add (one per line, see below)
│   ├── candidates_pending.json # discovered candidates awaiting review (gitignored)
│   └── candidates_rejected.json # rejected candidates, excluded from future discovery (gitignored)
├── src/pacepubs/                # core Python package
│   ├── query_scix.py           # SciX API search and lookup functions
│   ├── bibtex_io.py            # .bib read/write, backup, sanitization
│   ├── categorize_io.py        # categorization JSON read/write
│   ├── candidates_io.py        # candidate JSON read/write
│   ├── dedupe.py               # DOI normalization and deduplication
│   ├── classify.py             # term-matching and launch-period classification
│   ├── metrics.py              # h-index calculation
│   └── config.py               # YAML config loading
├── scripts/
│   ├── discover_candidates.py  # B1: search SciX for new candidate publications
│   ├── review_candidates.py    # B1: Streamlit app to accept/reject candidates
│   ├── add_manual_citations.py # B2a: manually add known publications by DOI
│   ├── categorize_publications.py  # B3: Streamlit app to categorize accepted publications
│   ├── refresh_citations.py    # B2: update citation counts for accepted publications
│   └── build_dashboard_data.py # builds docs/data.json for the public dashboard
└── docs/                        # static dashboard, served via GitHub Pages
    ├── index.html
    ├── dashboard.css
    ├── dashboard.js
    └── data.json                # generated snapshot (see "Updating the dashboard" below)
```

## Setup

### Requirements
- Python 3.13 (or similar)
- A [NASA SciX](https://scixplorer.org) API token (free account required)

### Installation

```bash
conda create -n pacepubs python=3.13
conda activate pacepubs
pip install -e .
```

### Configuration

Create a `.env` file in the project root (see `.env.example`):

```
SCIX_API_TOKEN=your_token_here
```

## Usage: updating the publication archive

These scripts are run locally and are **not** part of the public dashboard
itself - they maintain the underlying data that the dashboard displays.

### 1. Discover new candidate publications

```bash
python scripts/discover_candidates.py
```

Searches SciX for all configured terms, excluding already-accepted and
previously-rejected DOIs. Results are written to `data/candidates_pending.json`.

### 2. Review candidates

```bash
streamlit run scripts/review_candidates.py
```

Interactively accept or reject each candidate. Accepted publications are
appended to `data/pace_publications.bib`; rejected ones are recorded in
`data/candidates_rejected.json` so they won't reappear in future searches.

### 2a. Manually add known publications (optional)

If you know of a specific PACE-related publication that wasn't found by
automated discovery, add its DOI to `data/manual_additions.txt` (one DOI
per line; lines starting with `#` are treated as comments), then run:

```bash
python scripts/add_manual_citations.py
```

This queries SciX for each listed DOI and, if found, adds it directly to
`data/pace_publications.bib` (bypassing the accept/reject review queue,
since you've already vetted it). Publications added this way are assumed
to be peer-reviewed. Entries already accepted, rejected, or pending review
are skipped and reported, not duplicated.

**Note:** not every publication is indexed in SciX. If a DOI isn't found,
it will be reported but not added - see "Data sources and limitations" below.

### 3. Categorize accepted publications

```bash
streamlit run scripts/categorize_publications.py
```

Tag each accepted publication by instrument, discipline, type/purpose,
and launch period. Only publications marked **finalized** here appear in
the public dashboard.

### 4. Refresh citation counts

```bash
python scripts/refresh_citations.py
```

Re-queries SciX for updated citation counts on all accepted publications.

### 5. Rebuild the dashboard data

```bash
python scripts/build_dashboard_data.py
```

Generates `docs/data.json` from the finalized, categorized publications.
Commit and push this file to update the live dashboard.

## Dashboard features

- Sortable table (citations, year, first author, title, journal)
- Filter by instrument, discipline, type/purpose, launch period, or author
- Free-text keyword search across author, title, and abstract fields
- Cumulative citation chart (reacts live to active filters; publication
  count and h-index are shown in the chart title)
- Select individual publications (or all visible) and export to BibTeX,
  RIS, or a plain-text citation list

## Viewing the dashboard locally

```bash
cd docs
python -m http.server 8000
```

Then open http://localhost:8000 in a browser.

## Data sources and limitations

- Publication metadata (titles, authors, abstracts, citation counts) is
  sourced from the [NASA SciX](https://scixplorer.org) Discovery Platform.
- **SciX does not index every publication.** Some publications relevant
  to the PACE mission may not be found by `discover_candidates.py` or
  `add_manual_citations.py` because SciX has no record for them. Known
  cases of this are tracked informally; a secondary data source may be
  added in the future to help close this gap.
- Peer-review status and launch-period classification are derived
  automatically where possible, with manual review for ambiguous cases.
- Citation counts reflect SciX's indexing at the time of the last
  `refresh_citations.py` run and may not perfectly match other citation
  databases.
- This archive aims for completeness but is actively maintained and
  may not yet include every eligible publication. Suggestions for
  missing publications are welcome - please use the contact information
  on the dashboard itself.

## License
## License

This project is licensed under the Apache License 2.0 - see the
[LICENSE](LICENSE) file for details.

## Contact

For comments, questions, or suggested publications, please see the
contact information provided on the live dashboard.
