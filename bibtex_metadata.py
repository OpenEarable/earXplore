"""BibTeX is the only source of the bibliographic study metadata.

datasets/bibtexs.bib supplies Title, Authors, Abstract, Keywords, Study Link,
Pages and Venue; datasets/data.csv holds only the hand-annotated columns.
Venue is not a BibTeX field: it is a tag derived from the entry's series,
booktitle and journal with the patterns in configs/venues.yaml.

Anything that needs these columns joins them on ID when it loads the data:
the app, the update scripts and the notebooks via load_study_data(). Running
the module lists the studies whose BibTeX entry or fields are missing:

    python bibtex_metadata.py

The GitHub Action runs that check before recomputing the similarity matrices.
This module needs only pandas and PyYAML (no Flask), so CI can import it.
"""
import os
import re
import sys
import unicodedata

import pandas as pd
import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(ROOT, "configs", "earXplore_interaction.yaml")

# One BibTeX entry: the citation key up to the first comma, then the fields up
# to the closing brace in column 0
BIBTEX_ENTRY = re.compile(r'^@\w+\s*\{\s*([^,]+),(.*?)^\}', re.M | re.S)

# BibTeX field -> the data column name the rest of the app already uses
BIBTEX_COLUMNS = {
    "keywords": "Keywords",
    "author": "Authors",
    "url": "Study Link",
    "title": "Title",
    "abstract": "Abstract",
    "numpages": "Pages",  # falls back to the length of the `pages` range
}

VENUE_COLUMN = "Venue"
# Joined in this order into the text the venue patterns are matched against
VENUE_FIELDS = ("series", "booktitle", "journal")
# Tag for studies whose venue text matches no pattern in venues.yaml
OTHER_VENUE = "Other"

# All columns this module adds. They always come last in the data, in this
# order, which the toggle menu, the table and the CSV downloads follow.
DERIVED_COLUMNS = ["Title", "Authors", "Abstract", "Keywords", VENUE_COLUMN, "Pages", "Study Link"]

# BibTeX accent commands -> Unicode combining marks, e.g. {\"o} -> ö
_BIBTEX_ACCENTS = {
    '"': "\u0308", "'": "\u0301", "`": "\u0300", "^": "\u0302", "~": "\u0303",
    "=": "\u0304", ".": "\u0307", "c": "\u0327", "v": "\u030c", "u": "\u0306",
    "H": "\u030b",
}


def _unescape_bibtex(value):
    """Turn BibTeX markup into the plain text the frontend displays.

    Handles accent commands (``Tr{\\"o}ster`` -> ``Tröster``), escaped
    characters (``94.7\\%`` -> ``94.7%``) and the braces used to protect
    capitalisation (``{Earphone}`` -> ``Earphone``).
    """
    # Accents written as \"o, \"{o} or \c{c}
    value = re.sub(r'\\([\"\'`^~=.])\{?(\w)\}?',
                   lambda m: m.group(2) + _BIBTEX_ACCENTS[m.group(1)], value)
    value = re.sub(r'\\([cvuH])\{(\w)\}',
                   lambda m: m.group(2) + _BIBTEX_ACCENTS[m.group(1)], value)
    value = value.replace(r'\l{}', 'ł').replace(r'\L{}', 'Ł')
    for escaped in ('&', '%', '_', '$', '#'):
        value = value.replace('\\' + escaped, escaped)
    value = value.replace('{', '').replace('}', '')
    return unicodedata.normalize('NFC', ' '.join(value.split()))


def _format_authors(value):
    """``Last, First and Last, First`` -> ``First Last, First Last``.

    Matches the format the CSV used, which the token-search filter and the
    study modal both expect.
    """
    names = []
    for name in value.split(' and '):
        name = name.strip()
        if ',' in name:
            last, first = name.split(',', 1)
            name = f"{first.strip()} {last.strip()}".strip()
        if name:
            names.append(name)
    return ', '.join(names)


def _format_keywords(value):
    """Normalise to comma-separated — a third of the entries use IEEE-style
    semicolons, which the token-search and other-threshold filters do not split
    on."""
    parts = [part.strip() for part in value.replace(';', ',').split(',')]
    return ', '.join(part for part in parts if part)


def _page_count(numpages, pages):
    """``numpages`` as an int, else the length of a ``473–480`` page range,
    else ``''`` (left out, so the study shows as N/A)."""
    if numpages.strip().isdigit():
        return int(numpages)
    page_range = re.fullmatch(r'\s*(\d+)\s*[-–—]+\s*(\d+)\s*', pages)
    if page_range:
        return int(page_range.group(2)) - int(page_range.group(1)) + 1
    return ''


def load_venue_patterns(path):
    """Read venues.yaml into ``[(tag, [compiled patterns])]`` in file order.

    Returns an empty list when the file is missing, so every study gets
    OTHER_VENUE instead of the app failing to start.
    """
    try:
        with open(path, encoding='utf-8') as f:
            venues = yaml.safe_load(f) or {}
    except OSError:
        return []
    return [(tag, [re.compile(p, re.I) for p in patterns])
            for tag, patterns in venues.items()]


def derive_venue(fields, venue_patterns):
    """The first tag whose pattern matches the entry's venue text, else
    OTHER_VENUE. Order in venues.yaml matters: specific tags (CHI EA) must
    come before broader ones (CHI)."""
    text = ' | '.join(fields.get(field, '') for field in VENUE_FIELDS)
    for tag, patterns in venue_patterns:
        if any(pattern.search(text) for pattern in patterns):
            return tag
    return OTHER_VENUE


def _read_bibtex(path):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ''


def load_bibtex_metadata(bibtex_path, venues_path):
    """Parse the BibTeX file into ``{ID: {column: value}}``.

    The entry key's leading number is the study ID, so ``@article{7_simpson_2008``
    supplies the metadata for ID 7. Returns an empty dict when the file is
    missing or unreadable, which leaves the CSV values untouched.
    """
    # ponytail: assumes one field per line and no nested @-entries, which holds
    # for this file. Swap in bibtexparser if the format ever gets hairier.
    venue_patterns = load_venue_patterns(venues_path)
    wanted_fields = set(BIBTEX_COLUMNS) | set(VENUE_FIELDS) | {'pages'}

    metadata = {}
    for entry in BIBTEX_ENTRY.finditer(_read_bibtex(bibtex_path)):
        study_id = entry.group(1).strip().split('_')[0]
        if not study_id.isdigit():
            continue
        fields = {}
        for field, raw_value in re.findall(r'^\s*(\w+)\s*=\s*\{(.*)\}\s*,?\s*$',
                                           entry.group(2), re.M):
            field = field.lower()
            if field in wanted_fields:
                fields[field] = _unescape_bibtex(raw_value)

        row = {}
        for field, column in BIBTEX_COLUMNS.items():
            value = fields.get(field, '')
            if field == 'author':
                value = _format_authors(value)
            elif field == 'keywords':
                value = _format_keywords(value)
            elif field == 'numpages':
                value = _page_count(value, fields.get('pages', ''))
            # Fields the entry does not define are left out and show as N/A
            # (a CSV column of the same name would survive, see apply_bibtex_metadata)
            if value:
                row[column] = value
        row[VENUE_COLUMN] = derive_venue(fields, venue_patterns)
        metadata[study_id] = row

    return metadata


def load_bibtex_entries(bibtex_path):
    """Parse the BibTeX file into ``{ID: raw entry text}`` for the export.

    Entries are kept verbatim rather than rebuilt from BIBTEX_COLUMNS, so every
    BibTeX field the file carries (journal, year, doi, pages, ...) survives the
    round trip into a reference manager.
    """
    entries = {}
    for entry in BIBTEX_ENTRY.finditer(_read_bibtex(bibtex_path)):
        study_id = entry.group(1).strip().split('_')[0]
        if study_id.isdigit():
            entries[study_id] = entry.group(0).strip()
    return entries


def apply_bibtex_metadata(df, bibtex_path, venues_path):
    """Add the DERIVED_COLUMNS to ``df`` from the BibTeX values, keyed on ID,
    at the end in DERIVED_COLUMNS order. Values the BibTeX lacks stay empty
    (NaN), or keep the CSV value if ``df`` already has that column."""
    metadata = load_bibtex_metadata(bibtex_path, venues_path)
    if not metadata:
        return df

    ids = df['ID'].astype(str).str.strip()
    for column in DERIVED_COLUMNS:
        if column not in df.columns:
            df[column] = None
        df[column] = ids.map(
            lambda study_id: metadata.get(study_id, {}).get(column)
        ).fillna(df[column])
    # Callers may read only some columns (e.g. ID, Title, Abstract) — the
    # missing derived ones were just added, so all of them are present here
    others = [c for c in df.columns if c not in DERIVED_COLUMNS]
    return df[others + DERIVED_COLUMNS]


def paths_from_config(config_path=CONFIG_PATH):
    """``(database, bibtex, venues)`` absolute paths from the app's YAML config."""
    with open(config_path, encoding='utf-8') as f:
        config = yaml.safe_load(f) or {}
    return tuple(
        os.path.join(ROOT, config.get(key, default))
        for key, default in (("database-path", "datasets/data.csv"),
                             ("bibtex-path", "datasets/bibtexs.bib"),
                             ("venues-path", "configs/venues.yaml"))
    )


def load_study_data(config_path=CONFIG_PATH):
    """data.csv with the BibTeX columns added, as the app sees it.

    Use this instead of reading data.csv directly whenever Title, Authors,
    Abstract, Keywords, Venue, Pages or Study Link are needed.
    """
    database_path, bibtex_path, venues_path = paths_from_config(config_path)
    return apply_bibtex_metadata(pd.read_csv(database_path), bibtex_path, venues_path)


def check_bibtex(config_path=CONFIG_PATH):
    """List the studies of data.csv whose BibTeX entry or fields are missing.

    Returns ``(ids_without_entry, {id: [missing columns]})``.
    """
    database_path, bibtex_path, venues_path = paths_from_config(config_path)
    ids = pd.read_csv(database_path, dtype=str, keep_default_na=False)['ID'].str.strip()
    metadata = load_bibtex_metadata(bibtex_path, venues_path)
    without_entry = [i for i in ids if i not in metadata]
    missing_fields = {i: [c for c in DERIVED_COLUMNS if c not in metadata[i]]
                      for i in ids if i in metadata}
    return without_entry, {i: cols for i, cols in missing_fields.items() if cols}


if __name__ == "__main__":
    without_entry, missing_fields = check_bibtex(sys.argv[1] if len(sys.argv) > 1 else CONFIG_PATH)
    for study_id, columns in missing_fields.items():
        print(f"ID {study_id}: BibTeX entry has no {', '.join(columns)} (shown as N/A)")
    if without_entry:
        # A study without an entry has no title or abstract, and its abstract
        # cannot be embedded: stop the GitHub Action here
        sys.exit(f"No BibTeX entry for ID(s) {', '.join(without_entry)}")
    print(f"Every study has a BibTeX entry ({len(missing_fields)} with missing fields)")
