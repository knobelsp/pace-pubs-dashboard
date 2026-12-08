"""
bibtex_io.py

Read and write the curated .bib archive, preserving custom fields
(matched_terms, source, citation_count, peer_reviewed, launch_period, abstract).
"""

import bibtexparser
from bibtexparser.bwriter import BibTexWriter
from bibtexparser.bparser import BibTexParser
from .dedupe import normalize_doi
import shutil
import datetime
import pathlib
import re

def sanitize_bibtex_value(text):
    """
    Conservative sanitization for free-text fields (abstract, title)
    pulled from external APIs or pandas DataFrames. Strips literal
    brace characters, since an unmatched '{' or '}' in a field value
    can corrupt the entire .bib file's structure for all subsequent
    parsing. This is a structural safety measure, not full LaTeX
    escaping.

    Handles None, NaN (pandas/numpy missing-value representation),
    and non-string input defensively.
    """
    if text is None:
        return ""
    if isinstance(text, float):
        # pandas represents missing values as float('nan'); any other
        # float here is also unexpected for a text field, so treat
        # both cases the same way: no usable text.
        return ""
    if not isinstance(text, str):
        text = str(text)

    return text.replace("{", "").replace("}", "")

def backup_bib(path, backup_dir="data/backups"):
    """
    Create a timestamped backup copy of the given .bib file, if it
    currently exists and is non-empty. Returns the backup path, or
    None if there was nothing to back up.
    """
    path = pathlib.Path(path)
    if not path.exists() or path.stat().st_size == 0:
        return None

    backup_dir = pathlib.Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
    backup_path = backup_dir / f"{path.stem}_{timestamp}{path.suffix}"
    shutil.copy2(path, backup_path)
    return backup_path

def load_bib(path):
    """
    Load a .bib file and return a list of entry dicts (bibtexparser's
    native representation - each entry is a dict with lowercase field
    names plus 'ENTRYTYPE' and 'ID').
    """
    parser = BibTexParser(common_strings=True)
    parser.ignore_nonstandard_types = False  # keep @inproceedings, etc.

    with open(path, 'r', encoding='utf-8') as f:
        bib_database = bibtexparser.load(f, parser=parser)

    return bib_database.entries

def save_bib(entries, path):
    """
    Write entries to a .bib file using an atomic write (write to a
    temp file, then rename) so a reader can never observe a partially
    written file. Also refuses to overwrite a previously non-empty
    file with zero entries, as a hard guard against silent data loss.
    """
    path = pathlib.Path(path)

    if path.exists() and path.stat().st_size > 0 and len(entries) == 0:
        raise RuntimeError(
            f"Refusing to overwrite non-empty {path} with zero entries. "
            f"This looks like a bug upstream - aborting save."
        )

    db = bibtexparser.bibdatabase.BibDatabase()
    db.entries = entries

    writer = BibTexWriter()
    writer.indent = '\t'
    writer.order_entries_by = ('ID',)

    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with open(tmp_path, 'w', encoding='utf-8') as f:
        f.write(writer.write(db))

    tmp_path.replace(path)  # atomic on the same filesystem


def get_normalized_doi(entry):
    """Return the normalized DOI for a bibtexparser entry dict, or None."""
    return normalize_doi(entry.get('doi'))


def set_default_field(entry, field_name, value):
    """Set a field only if it isn't already present (don't clobber existing data)."""
    if field_name not in entry or not entry[field_name]:
        entry[field_name] = value

def parse_authors(entry):
    """Split a BibTeX 'author' field ('A and B and C') into a list."""
    raw = entry.get("author", "")
    if not raw:
        return []
    return [a.strip() for a in raw.split(" and ") if a.strip()]


def strip_html_tags(text):
    """
    Clean up HTML/XML-like markup sometimes present in SciX abstract
    text. Handles the common '<SUP>o</SUP>' pattern (superscript 'o'
    used to represent a degree symbol) by converting it to a literal
    '°' character, then strips any remaining tags generically.

    This is a simple pattern-based cleaner, not a full HTML parser -
    sufficient for the limited markup SciX abstracts typically contain,
    but may not catch every possible encoding quirk.
    """
    if not text:
        return text

    # specific known pattern: superscript 'o' -> degree symbol
    text = re.sub(r'<SUP>\s*o\s*</SUP>', '°', text, flags=re.IGNORECASE)

    # generic fallback: strip any remaining tags
    text = re.sub(r'<[^>]+>', '', text)

    return text