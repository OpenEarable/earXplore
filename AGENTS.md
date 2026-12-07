# AGENTS.md

Guidance for coding agents working in this repository. Read [README.md](./README.md) for the user-facing overview.

## What this is

EarXplore is a Flask app that serves a curated database of 141 studies on interaction with earables, annotated along 33 criteria, through four views (Tabular, Graphical, Similarity, Timeline). It accompanies the paper *EarXplore: An Open Research Database on Earable Interaction* (Hummel et al., IMWUT 10(4), Article 222, 2026, doi:10.1145/3857924). The paper defines the scope, the inclusion criteria and the meaning of every criterion. Do not change what a criterion means, add criteria or recode values without the maintainers asking for it.

There is no build step, no database server and no test suite. The data lives in CSV, BibTeX and YAML files; the frontend is plain ES modules.

## Map

| Path | What it is |
|---|---|
| `app.py` | In this order: constants, app setup, the `Config` object and data loading (`load_data`), sidebar generation (`generate_sidebar_panels`), the cached view data, error handling, then the routes (views, BibTeX export, forms, chatbot proxy). |
| `bibtex_metadata.py` | Flask-free module: BibTeX parsing, venue tagging, `load_study_data()` (data.csv plus the BibTeX columns) and an entry check (`python bibtex_metadata.py`). Imported by `app.py`, the update scripts and `similarity_human_matching/app.py`; safe to import from CI and notebooks. |
| `configs/earXplore_interaction.yaml` | Runtime configuration: paths and which columns get which filter UI. |
| `configs/venues.yaml` | Ordered regex patterns that map a BibTeX venue to a Venue tag. |
| `datasets/data.csv` | One row per study, hand-annotated columns only, ordered by Year then ID. |
| `datasets/bibtexs.bib` | One entry per study; the only source of the bibliographic columns. |
| `datasets/explanations.csv` | Tooltip text, one row per `data.csv` column. |
| `datasets/{abstract_similarity,database_similarity,interconnections}/` | Derived matrices (see below). `interconnections/extracted_citations/paper_<ID>_citations.bib` are the GROBID-extracted reference lists. |
| `templates/base.html` | Layout, sidebar, modals, chatbot; passes all server data to the browser as `data-*` attributes on `<body>`. |
| `static/scripts/dataUtility.mjs` | Shared frontend hub: reads the `data-*` attributes, `filterData`, `showStudyModal`, `studyTableHTML` (the study tables in the pop-ups), colour scales, downloads. |
| `static/scripts/base.mjs` | Sidebar wiring, filter persistence, chatbot UI. |
| `static/scripts/{tableView,barChart,similarity,timeline}.mjs` | One module per view; `d3DrawingUtility.mjs` holds shared D3 drawing code. |
| `static/scripts/{filter,tokenSearch,studyLogger}.mjs`, `add_study.js` | Column toggles, search-box filters, opt-in usage logger for the user study (included only with `study-logger: true` in the config), contribution form. |
| `static/scripts/nouislider.js` | Vendored third-party library. Do not edit. |
| `git_actions_scripts/update_similarity_matrices_and_author_connections.py` | Recomputes the Database and Abstract Similarity and the co-author matrix; run by the GitHub Action. |
| `.github/workflows/update-matrices.yml` | Runs on merged PRs into `master`: BibTeX check, update script, commit. |
| `computation_notebooks/` | Initial computation of the matrices and the analyses behind the paper's figures. Not part of the app. |
| `similarity_human_matching/` | Separate small Flask app used for the paper's human validation of the similarity metrics. Its `ratings_*.json` and `pair_assignments.json` are research data: do not modify them. |

Out of scope: `git_actions_scripts/{search_candidates,screen_candidates,extract_studies,categorise_proposed}.py` are an unfinished pipeline for finding and categorising new studies. Do not document, refactor or depend on them unless asked.

## Running and verifying

```bash
pip install -r requirements.txt
python app.py                  # http://localhost:888
python bibtex_metadata.py      # list studies with a missing BibTeX entry or field
```

With no test suite, verify changes through Flask's test client. Every route should return 200:

```bash
python -c "import app; c = app.app.test_client(); print([(r, c.get(r).status_code) for r in ['/', '/bar-chart', '/similarity', '/timeline', '/add_study', '/export_bibtex']])"
```

Frontend changes cannot be checked this way: say so when you hand over, and ask the user to check the affected view in a browser.

## Data invariants

- **Study IDs are permanent.** `ID` keys the BibTeX citation keys, the row and column labels of every matrix, the embeddings, `extracted_citations/paper_<ID>_citations.bib`, the human-validation ratings and the participants' usage logs. Never renumber or reuse an ID; a new study gets the next free ID, whatever its year. Rows of `data.csv` and the app's data are ordered by Year, then ID; the update scripts sort by ID, so the matrices stay in ID order.
- **The BibTeX file is the only source** of `Title`, `Authors`, `Abstract`, `Keywords`, `Venue`, `Pages` and `Study Link` (`bibtex_metadata.DERIVED_COLUMNS`). They are not columns of `data.csv`: every reader joins them on ID at load time (`bibtex_metadata.load_study_data()`), so never read them from `data.csv` directly. They are always the last columns of the loaded data, in that order, which the toggle menu, the table and the CSV downloads follow. Fields missing from an entry show as `N/A`; `python bibtex_metadata.py` lists them.
- **BibTeX format the parser relies on:** citation key `<ID>_<first author's last name>_<year>`, one field per line as `field = {value},`, and the entry's closing `}` at the start of a line. The parser is a regex, not a BibTeX library.
- **Venue tags:** the venue text is `series | booktitle | journal`; the first tag in `venues.yaml` whose pattern matches wins, otherwise `Other`. Keep specific tags above broad ones (`CHI EA` before `CHI`, `UbiComp Companion` before `ISWC`). A venue gets its own tag at about three studies.
- **Columns:** `<Panel>_PANEL_<Criterion>` puts a column into that sidebar panel; unprefixed columns go to *General Information* unless they are listed in `metadata-sidebar-categories`. Panels show their widgets (sliders, checkboxes, search boxes) in column order (`Panel.widgets`); the Metadata panel follows the order of `metadata-sidebar-categories` instead. The performance and device-model blocks always come last in their panels. Every column needs a row in `explanations.csv`. The 33 criteria are all columns except `ID`, `Abstract`, `Study Link`, `Title`, `Authors`, `Pages` and `Venue`.
- **Cell values:** in the filterable columns, multiple values are comma-separated, so a single value must not contain a comma. Empty cells become `N/A` on load. The parenthetical columns use `Value (details)`, e.g. `Yes (N=18)`, and the performance columns use `97 (N=2)`; filters use the part before the parenthesis. Reuse existing labels rather than adding near-duplicates; the paper describes the label consolidation.
- **Reading `data.csv` from Python without reformatting it:** use `pd.read_csv(path, dtype=str, keep_default_na=False)` and write back with the file's own CRLF line endings. Default `read_csv` turns integer columns with gaps into floats.

## Derived data

| File | Produced by | Notes |
|---|---|---|
| `database_similarity/normalized_database_similarity.csv` | update script, `database_similarity.ipynb` | The script uses explicit column lists (`single_value_columns`, `multi_value_and_string_columns`, ...). A new criterion is ignored until it is added there and in the notebook. |
| `abstract_similarity/data_with_embeddings.csv` (+ `abstract_similarity.csv`, `normalized_abstract_similarity.csv`) | update script, `abstract_similarity.ipynb` | Needs `GEMINI_API_KEY`. Only IDs missing from `data_with_embeddings.csv` get embedded, so changing an existing abstract does not refresh its embedding. Remove that row first to re-embed it. |
| `interconnections/coauthor_matrix.csv` | update script, `author_connections_timeline.ipynb` | Exact (case-insensitive) author-name overlap, using the BibTeX author lists. |
| `interconnections/citation_matrix.csv` | `grobid_citations_metadata.ipynb` only | Row cites column. Needs the PDFs and a GROBID server; never updated automatically. |

Do not hand-edit these files. The GitHub Action regenerates and commits them after every merged PR into `master`, so run the update script locally if your change affects them (for example an edited keyword in the `.bib`, which feeds the Database Similarity). Otherwise the bot commit will produce a diff you did not expect. The notebooks predate the BibTeX-only metadata and read `data.csv` directly; use `bibtex_metadata.load_study_data()` when re-running them.

## Code conventions

- **Configuration before code.** Most filter behaviour is driven by `configs/earXplore_interaction.yaml`. `get_config()` returns it as a `Config` object (one field per YAML key, dashes as underscores; a new key needs a new field), and `view_data()` builds the template data from it. Both are cached until the config or a file it names changes (`_cached`, keyed on modification times), so an edited file shows on the next request without a restart. Functions take the `Config` as an argument rather than reading module state. Routes let errors propagate: the `HTTPException` handler shows the error page and Flask logs the exception. A few things are still hard-coded in `app.py`: `FREE_TEXT_COLUMNS` (Title and Abstract are substring searches; the browser receives only these two texts), the order of the known panels in the submission e-mail (panels it does not know are listed after them) and the column exclusions of the Add Study form. The Add Study form takes its number fields from `slider-categories` and its text fields from `token-search-columns`, the device model and the performance columns; the performance filter reads metric and evaluation from the column names (`<Metric> ... (<Evaluation>)`).
- **Matrices sent to the browser:** the Similarity View gets both similarity matrices rounded down to 7 decimals (`load_similarity_json`), which keeps every value on its side of each threshold step; the Timeline gets only the non-zero citation and co-author pairs (`load_links_json`) and reads a missing pair as no link.
- **Passing new data to the browser:** add it to `_build_common_kwargs` in `app.py`, add a `data-*` attribute on `<body>` in `templates/base.html`, and read it in `dataUtility.mjs`. The sort order of qualitative values (`SPECIAL_ORDERS` in `app.py`) reaches the charts and legends this way, so change it only there.
- **Paths:** `bibtex_metadata.paths_from_config()` resolves the data, BibTeX and venue paths from the config; `bibtex_metadata.load_study_data()` loads `data.csv` with the BibTeX columns. Use these rather than hard-coded paths, so every route works on its own.
- **Filter state** lives in `sessionStorage["filters"]` as `{valueFilters, rangeFilters, exclusiveFilters, tokenFilters, categoryFilters}`. Read it only with `getFilters()` and write it with `updateFilters()` (both in `dataUtility.mjs`). `getFilters()` survives a corrupt entry, and a missing part means a first visit, for which `base.mjs` and `filter.mjs` fill in the defaults; so do not fill in empty values when reading. Checkbox ids are `<value>--<column>` with spaces encoded as `€` (`convertToID` decodes them).
- **Frontend dependencies** (jQuery, Bootstrap, D3, Chart.js, marked, DOMPurify) load from CDNs in the templates, pinned to exact versions with `integrity` hashes; there is no package manager or bundler. When you update one, change the version and the hash together, or the browser refuses the file. `requirements.txt` pins the whole Python dependency tree.
- **Security:** escape data-derived strings with `escapeHtml` before inserting them as HTML; render chatbot markdown only through `DOMPurify`. Forms are CSRF-protected and use the hidden `website` field as a honeypot; `/api/chat` is CSRF-exempt but rate-limited (20 per day per IP). The single-study export only puts citation keys matching `[\w.-]+` into the download file name.
- **Chatbot:** the app sends no system prompt; EarBot's instructions are configured on the LLM provider side. History is limited to user/assistant messages, the last 10, with 400 characters each.
- **Files are CRLF** (git `autocrlf`). Keep line endings when rewriting files programmatically.
- Keep changes small, and match the surrounding style and comment density.

## Never commit

- `.env` files (API keys, SMTP settings).
- `datasets/usage_logs/`: participant data from the user study.
- Study PDFs or extracted full texts (copyright).

## Known pitfalls

- When a filter value or filterable column is new (for example a new sensor, or the Venue column), visitors who already have filter state in their session see it unchecked, which can empty their results until they open a new tab. Keep this in mind when you add values or columns.
