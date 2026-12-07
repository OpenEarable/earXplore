# EarXplore: An Open Research Database on Earable Interaction

![EarXplore development pipeline and platform](./readme_figures/teaser_figure_interactive.svg)

EarXplore is a curated, interactive online database of research on interaction with earables, i.e. sensor-augmented earphones (also called hearables). It annotates **141 peer-reviewed studies** (1987 to April 2026) along **33 criteria** and makes them explorable through four integrated views: a **Tabular**, a **Graphical**, a **Similarity** and a **Timeline View**. The structure of the database and the platform was derived from eleven key questions researchers ask about the field. Community contributions keep it up to date.

- **Live platform:** [earxplore.teco.edu](https://earxplore.teco.edu/)
- **Paper:** Hummel et al. 2026. *EarXplore: An Open Research Database on Earable Interaction.* Proc. ACM Interact. Mob. Wearable Ubiquitous Technol. (IMWUT) 10, 4, Article 222. [doi:10.1145/3857924](https://doi.org/10.1145/3857924) (preprint: [arXiv:2507.20656](https://arxiv.org/abs/2507.20656))

This repository contains the dataset, the Flask web application and the scripts that compute the similarity and connection data.

---

## Table of Contents

1. [Citation](#citation)
2. [The Database](#the-database)
3. [The Four Views](#the-four-views)
4. [Repository Structure](#repository-structure)
5. [Running EarXplore Locally](#running-earxplore-locally)
6. [Environment Variables (.env)](#environment-variables-env)
7. [Deploying EarXplore](#deploying-earxplore)
8. [Configuration via YAML](#configuration-via-yaml)
9. [Dataset and File Conventions](#dataset-and-file-conventions)
10. [Recomputing Similarity and Connection Data](#recomputing-similarity-and-connection-data)
11. [Contributing](#contributing)
12. [Reusing EarXplore for Other Domains](#reusing-earxplore-for-other-domains)
13. [Usage Walkthrough](#usage-walkthrough)
14. [License, Acknowledgments and Contact](#license-acknowledgments-and-contact)

---

## Citation

If you use EarXplore or its dataset in your research, please cite:

```bibtex
@article{hummel2026earxplore,
  author    = {Hummel, Jonas and R{\"o}ddiger, Tobias and Zitz, Valeria and Lepold, Philipp and K{\"u}ttner, Michael and Prill, Marius and Clarke, Christopher and Gellersen, Hans and Beigl, Michael},
  title     = {EarXplore: An Open Research Database on Earable Interaction},
  journal   = {Proc. ACM Interact. Mob. Wearable Ubiquitous Technol.},
  volume    = {10},
  number    = {4},
  articleno = {222},
  numpages  = {31},
  year      = {2026},
  month     = dec,
  doi       = {10.1145/3857924},
  url       = {https://doi.org/10.1145/3857924}
}
```

---

## The Database

### Scope

EarXplore builds on the survey on sensing with earables by Röddiger et al. (IMWUT 2022). It adopts that survey's definitions and its taxonomy of eight interaction locations (e.g., *Ear and Earable*, *Mouth*):

> **Earables** are devices that attach in, on, or in the immediate vicinity of the ear to offer functionalities beyond basic audio in- and output.
>
> **Interaction with Earables** is the engagement between a user and devices that attach in, on, or in the immediate vicinity of the ear through intentional control inputs and/or non-auditory feedback modalities.

Elicitation studies without sensing are included as well. Excluded are papers that (1) are not peer-reviewed (e.g., theses, patents, preprints), (2) present larger head-worn or off-body systems (e.g., VR headsets), (3) are technical designs of audio earphones, or (4) are not written in English.

### Literature corpus

At publication, the corpus comprises 141 studies:

- **63 studies** from the interaction corpus of Röddiger et al. (until January 21, 2022), re-examined against the criteria above.
- **67 studies** from a follow-up search in the ACM Digital Library and IEEE Xplore (January 21, 2022 to April 10, 2026) and in SpringerLink (full time span). The search covered titles, abstracts and keywords with the keywords *earable(s), hearable(s), ear-worn, ear AND wearable(s), earbud(s), earphone(s), headphone(s), earpiece(s), ear(-)mounted, ear(-)attached, ear(-)based*. Two authors screened the 1,753 results independently.
- **22 studies** from backward-chaining, which also adds publishers beyond these three libraries (e.g., MDPI, Sage).
- **11 removed** as alternative versions of papers already included.

### Key questions and criteria

Eleven key questions, identified in discussions among the authors, guided the design. Eight of them are answered through filter criteria; the remaining three needed dedicated views.

| | Key question | Answered by |
|---|---|---|
| Q1 | What interactions with earables have been performed? | *General Information* filters: Location, Input Body Part, Gesture; Main Author and Year are in the *Metadata* panel |
| Q2 | What are the defining characteristics of the interaction technique? | *Interaction* filters: Number of Selected Gestures, Resolution, Hands-Free, Eyes-Free, Possible on One Ear, Adaptation to the User, Accuracy and F1-Score (user-dependent and user-independent) |
| Q3 | What interactions can be performed with a particular earable, given its sensors? | *Sensing* filters: Sensors, No Additional Sensing |
| Q4 | How were studies on interaction with earables conducted? | *Study* filters: Elicitation Study, Usability, Cognitive Load and Social Acceptability Evaluations, Evaluation of Settings and of User-, Environment- and Device-Related Conditions |
| Q5 | What devices and processing architectures did researchers use? | *Device* filters: Earphone Type, Development Stage, Device Model, Real-Time Processing, On-Device Processing |
| Q6 | What motivations were behind the study? | *Motivations* filter |
| Q7 | What are the intended applications? | *Applications* filter |
| Q8 | What keywords can researchers use when searching? | *Keywords* filter |
| Q9 | How can I find similar work on a specific earable interaction paper? | Similarity View |
| Q10 | What are time trends in research on interaction with earables? | Timeline View |
| Q11 | Where are the gaps in the literature? | The whole database |

Each criterion is encoded as binary, categorical or numeric. Similar categorical terms were consolidated under unified labels to keep filtering consistent. The paper (Table 2 and Appendix C) gives the full definition of every criterion; the platform shows each definition as a tooltip next to its filter.

On top of the 33 criteria, the database holds bibliographic metadata for every study: title, authors, abstract, link, page count and a publication **venue** tag (e.g., *IMWUT*, *CHI*, *ISWC*, *UbiComp Companion*, *Other*). These can be filtered as well.

---

## The Four Views

All four views share one filter sidebar. The filter state persists while switching views (in the browser's session storage), so a selection made in one view carries over to the others.

| View (menu label) | Route | Purpose |
|---|---|---|
| **Tabular View** (*Tabular Overview*) | `/` | Sortable table with one row per study, for record-level access (Q1–Q8). Toggle additional columns and open a modal with all information on a study. |
| **Graphical View** (*Distribution Charts*) | `/bar-chart` | One bar chart per criterion showing the distribution of answer options, for high-level overviews (Q1–Q8). Clicking a bar lists the studies it represents. |
| **Similarity View** (*Study Similarity*) | `/similarity` | Pairwise similarity between studies (Q9), with a threshold slider, colouring and sorting of nodes by criteria, and two similarity modes (see below). |
| **Timeline View** (*Study Timeline*) | `/timeline` | Studies placed by publication year with shared-author links (dashed) and directed citation links (solid), for temporal and relational trends (Q10). |

Across the views, the full or filtered dataset can be downloaded as `.csv` and as `.bib`, and each study's BibTeX entry can be downloaded from its detail modal. An optional chatbot (*EarBot*) helps with choosing filters.

### Similarity metrics

- **Database Similarity** is computed from the 33 criteria. Numeric criteria are min–max normalized (*Number of Selected Gestures* is log-transformed first). Per criterion, numeric values contribute one minus their absolute difference, and categorical fields contribute an adjusted Jaccard index (the intersection divided by the geometric mean of both set sizes). The scores are summed with equal weight per criterion. Comparisons involving N/A count as maximally dissimilar.
- **Abstract Similarity** is the cosine similarity between text embeddings of the abstracts, created with `gemini-embedding-001` (clustering task).

Both metrics are converted to z-scores relative to all pairwise similarities in the corpus. In a validation with four authors as raters, the computed scores correlated with human similarity judgments at r̄ = 0.56 (Database Similarity) and r̄ = 0.39 (Abstract Similarity). The rating tool and its data are in [`similarity_human_matching/`](./similarity_human_matching/).

### Timeline connections

- **Shared authors** link studies with at least one identical author name. The author lists come from the BibTeX entries.
- **Citations** between corpus studies were extracted from the reference lists with [GROBID](https://github.com/grobidOrg/grobid) and matched against the corpus with fuzzy matching. Matches with low confidence were reviewed manually.

---

## Repository Structure

```text
earXplore/
├── app.py                          # Flask app: routes, data loading, sidebar generation, forms, chatbot proxy
├── bibtex_metadata.py              # BibTeX parsing and venue tagging; run as a script to check the entries
├── configs/
│   ├── earXplore_interaction.yaml  # Main runtime configuration (paths, filter behaviour)
│   └── venues.yaml                 # Patterns that map BibTeX venues to Venue tags
├── datasets/
│   ├── data.csv                    # One row per study: the hand-annotated criteria
│   ├── bibtexs.bib                 # One BibTeX entry per study (the only source of the metadata)
│   ├── explanations.csv            # Column definitions shown as tooltips
│   ├── abstract_similarity/        # Abstract embeddings and Abstract Similarity matrices
│   ├── database_similarity/        # Database Similarity matrix
│   └── interconnections/           # Citation and co-author matrices, extracted references per study
├── git_actions_scripts/            # Update scripts run by the GitHub Action
├── computation_notebooks/          # Notebooks for the initial computations and the analyses in the paper
├── similarity_human_matching/      # Small Flask app used for the human validation of the similarity metrics
├── static/                         # Frontend JavaScript modules, CSS, images
├── templates/                      # Jinja templates of the main app
├── readme_figures/                 # Figures used in this README
└── .github/workflows/              # GitHub Action that keeps derived data up to date
```

---

## Running EarXplore Locally

Requires **Python 3.11+** (tested with 3.13). `requirements.txt` pins every package to the version tested.

1. Create and activate a virtual environment.

   Windows (PowerShell):

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   macOS/Linux:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Create a `.env` file in the repository root. Setting `SECRET_KEY` is enough to browse the database; the forms and the chatbot need further variables (see [below](#environment-variables-env)).

4. Start the app:

   ```bash
   python app.py
   ```

   and open [http://localhost:888](http://localhost:888). For auto-reload during development, use `flask run --debug` instead (served on port 5000).

---

## Environment Variables (.env)

The app reads environment variables via `python-dotenv` on startup. Never commit the `.env` file.

### Core / security

```bash
SECRET_KEY="a-long-random-secret"
FLASK_DEBUG=false
BEHIND_PROXY=false
```

- `SECRET_KEY`: needed for stable CSRF protection and sessions. Without it, a random key is generated on every start.
- `BEHIND_PROXY=true`: only behind a reverse proxy. Enables `ProxyFix`, so that the app takes the visitor's IP address (for the rate limit) and protocol from the proxy's headers; see [Deploying EarXplore](#deploying-earxplore).

### Mail (Add Study / Report Mistake forms)

```bash
MAIL_SERVER="your-smtp-server.example.com"
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_DEFAULT_SENDER="default-sender@example.com"
RECIPIENTS="reviewer@example.com"
```

> **SMTP authentication:** `app.py` configures only `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS` and `MAIL_DEFAULT_SENDER`. If your SMTP server requires a username and password, add these lines next to the other `app.config` assignments in `app.py` and set both variables in `.env`:
> ```python
> app.config['MAIL_USERNAME'] = os.getenv("MAIL_USERNAME")
> app.config['MAIL_PASSWORD'] = os.getenv("MAIL_PASSWORD")
> ```

### Chatbot (EarBot)

```bash
LLM_API_URL="https://your-llm-endpoint/chat/completions"
LLM_API_KEY="your-key"
LLM_MODEL="your-model-name"
```

The endpoint must accept OpenAI-style chat-completions requests (`POST` with `Authorization: Bearer <key>`, a `messages` array, `model`, `max_tokens`, ...). It may return either `choices[0].message.content` or a plain `response`/`reply` field. This works with OpenAI, Azure OpenAI, Mistral, Groq, university API gateways and other OpenAI-compatible providers.

The app sends no system prompt, only the user's question and up to the last ten messages of the conversation. The instructions that make the model act as EarBot therefore have to be configured on the provider side (e.g., as a custom model or assistant). Requests are limited to 20 per day per IP address and 400 characters per message. If the variables are missing or the provider fails, EarBot answers that it is unavailable, and the cause is written to the server log.

### Similarity recomputation

```bash
GEMINI_API_KEY="your-gemini-api-key"
```

Used by the update script and the notebook that create the abstract embeddings.

---

## Deploying EarXplore

`python app.py` starts Flask's built-in development server, which is meant for local use. On a public server, run the app with a production WSGI server, usually behind a reverse proxy (such as nginx or Apache) that handles HTTPS. Whatever the setup, check the following:

- **WSGI server.** For example [Gunicorn](https://gunicorn.org/) on Linux (`gunicorn --bind 127.0.0.1:8000 app:app`) or [Waitress](https://docs.pylonsproject.org/projects/waitress/), which also runs on Windows (`waitress-serve --listen=127.0.0.1:8000 app:app`). Neither is in `requirements.txt`; install the one you use. Port 888 and `FLASK_DEBUG` apply only to `python app.py`.
- **`SECRET_KEY` is set** in `.env`. Without it, every worker process generates its own key, so a form can fail its CSRF check when another worker receives it, and every restart invalidates the forms that are open in a browser.
- **Debug mode stays off.** Never run `python app.py` with `FLASK_DEBUG=true` on a public server: its interactive debugger can execute code.
- **Workers and the chatbot limit.** The limit of 20 chatbot requests per day per IP address is counted in the memory of each worker process and resets on restart, so with several workers a visitor can make up to 20 requests per worker. For a strict limit, run a single worker with threads (e.g. `gunicorn --workers 1 --threads 8 ...`), or point `storage_uri` in `app.py` at a shared store such as Redis.
- **Behind a reverse proxy, `BEHIND_PROXY=true`.** The app then reads the visitor's IP address and protocol from the `X-Forwarded-For` and `X-Forwarded-Proto` headers, trusting exactly one proxy. Without it, all visitors share one chatbot limit, because the app only sees the proxy's address. Do not set it if the app can also be reached without the proxy, as visitors could then fake their IP address. The proxy has to send these headers and the original `Host`, from which absolute URLs such as the link preview image are built. In nginx:

  ```nginx
  location / {
      proxy_pass http://127.0.0.1:8000;
      proxy_set_header Host $host;
      proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
      proxy_set_header X-Forwarded-Proto $scheme;
  }
  ```

- **Compression.** Every page carries the whole database (about 0.8 MB, the Similarity View about 1.3 MB), which gzip shrinks to a fifth or less. The app does not compress its responses, so let the proxy do it; in nginx, `gzip on;` compresses the pages, and `gzip_types text/css application/javascript;` adds the stylesheets and scripts.
- **Link preview image (optional).** A 1200×630 PNG at `static/images/og-image.png` is announced to link previews (`og:image`) as soon as the file exists.
- **Updates.** The app rereads the configuration and the data files as soon as they change, so new data needs no restart; changed code does.

The app writes no files while it runs.

---

## Configuration via YAML

Most of the platform's behaviour is configured in `configs/earXplore_interaction.yaml` rather than in code. The app rereads it, and the data files it names, as soon as one of them changes, without a restart.

| Key | Purpose |
|---|---|
| `database-path` | The main CSV dataset. |
| `explanations-path` | The CSV with the tooltip explanations. |
| `bibtex-path` | The BibTeX file, the source of truth for the bibliographic columns. |
| `venues-path` | The patterns that derive the Venue tag from each BibTeX entry. |
| `excluded-sidebar-categories` | Columns that get no filter in the sidebar. |
| `metadata-sidebar-categories` | Columns of the *Metadata* panel, in the order the panel shows them. |
| `slider-categories` | Numeric columns rendered as range sliders. |
| `colourable-metadata-categories` | Metadata columns that may colour and sort the nodes in the Similarity and Timeline Views. |
| `slider-caps` | Sliders that end at a cap (`column: cap`); the top position reads e.g. *25+* and includes all larger values. |
| `select-deselect-all-categories` | Columns with select/deselect-all buttons. |
| `exclusive-filtering-categories` | Columns that support exclusive matching (all values of a study must be selected). |
| `select-deselect-all-panels` | Panels with panel-level select/deselect-all buttons. |
| `initially-hidden-panels` | Panels collapsed by default. |
| `parenthical-columns` | Columns in `Value (details)` format, where only `Value` is used for filtering. |
| `start-category-filters` | Columns and charts shown by default in the Tabular and Graphical Views. |
| `performance-metrics-columns` | Accuracy/F1 columns merged into one combined filter block. |
| `device-model-column` / `device-model-options` | The column and fixed options of the Device Model keyword filter. |
| `other-threshold-columns` | Columns where values occurring at most twice are grouped into *Other*. |
| `token-search-columns` | Columns filtered through a search box instead of checkboxes. Selecting nothing means no constraint. *Title* and *Abstract* are free-text searches matching any typed keyword; the others suggest existing values. |
| `study-logger` | `true` shows the *Start Recording Usage* button of the user-study logger, which records a participant's interactions in their browser and downloads them as a JSON file. Off by default. |

Notes:

- Performance metric columns are automatically excluded from the regular checkboxes and treated as parenthetical.
- The rare values of the other-threshold columns and the suggestions of the token searches are computed from the current dataset on every load.

---

## Dataset and File Conventions

### `datasets/data.csv`

- One row per study, in order of Year and then ID. `ID` is a unique integer that also keys the BibTeX entries, the similarity and connection matrices and the extracted references. IDs never change; a new study gets the next free ID, whatever its year.
- The bibliographic columns are not stored here: they come from the BibTeX file (see below).
- Columns named `<Panel>_PANEL_<Criterion>` are grouped into that sidebar panel (e.g., `Interaction_PANEL_Resolution` goes to *Interaction*). Columns without the prefix belong to *General Information*, unless they are listed under `metadata-sidebar-categories`.
- Cells holding several values separate them with commas. Empty cells are shown as `N/A` (not applicable / not reported).
- Some cells add details in parentheses, such as participant counts (`Yes (N=18)`) or accuracies (`97 (N=2)`).
- Every column needs an entry in `datasets/explanations.csv` (headers `Column` and `Explanation`).

### `datasets/bibtexs.bib` holds the metadata

The **Title**, **Authors**, **Abstract**, **Keywords**, **Study Link** and **Pages** columns come from the BibTeX entries and are not stored in `data.csv`; the app, the update scripts and the human-validation app join them on ID when they load the data (`bibtex_metadata.load_study_data()`). **Venue** is derived from each entry's `series`, `booktitle` and `journal` fields with the patterns in `configs/venues.yaml`: the first matching tag wins, and studies matching none get *Other*.

- Each entry's citation key starts with the study ID: `<ID>_<first author's last name>_<year>`, e.g. `@article{7_simpson_2008, ...}`.
- Write one field per line (`field = {value},`) and put the entry's closing brace at the start of a line; the parser relies on this format.
- To change these columns, edit the BibTeX file (or `venues.yaml`). The website shows them as the last columns, in the order Title, Authors, Abstract, Keywords, Venue, Pages, Study Link, which the column toggles and the CSV downloads follow.
- To list studies whose entry or fields are missing (they show as N/A), run

  ```bash
  python bibtex_metadata.py
  ```

  It fails if a study in `data.csv` has no BibTeX entry at all.

### Derived files used by the views

| File | Produced by |
|---|---|
| `datasets/database_similarity/normalized_database_similarity.csv` | Update script / `database_similarity.ipynb` |
| `datasets/abstract_similarity/data_with_embeddings.csv`, `abstract_similarity.csv`, `normalized_abstract_similarity.csv` | Update script / `abstract_similarity.ipynb` |
| `datasets/interconnections/coauthor_matrix.csv` | Update script / `author_connections_timeline.ipynb` |
| `datasets/interconnections/citation_matrix.csv` | `grobid_citations_metadata.ipynb` only |

If the citation or co-author matrix is missing, the Timeline View falls back to empty matrices so that the page still renders.

---

## Recomputing Similarity and Connection Data

### Automatically (GitHub Action)

The workflow `.github/workflows/update-matrices.yml` runs when a pull request into `master` is merged, and can also be started manually from the *Actions* tab. It

1. checks that every study has a BibTeX entry (`python bibtex_metadata.py`),
2. runs `git_actions_scripts/update_similarity_matrices_and_author_connections.py`, which recomputes the Database Similarity, creates embeddings for new studies and recomputes the Abstract Similarity, and rebuilds the co-author matrix,
3. commits the changed files back to the repository.

It requires the repository secret `GEMINI_API_KEY`.

### Manually

From the repository root:

```bash
python bibtex_metadata.py
python git_actions_scripts/update_similarity_matrices_and_author_connections.py
```

### Initial computation or full rebuild

The notebooks in `computation_notebooks/` compute the derived files from scratch. They predate the BibTeX-only metadata and read `data.csv` directly; when re-running them, load the data with `bibtex_metadata.load_study_data()` instead, so that Title, Authors, Abstract and Keywords are present:

| Notebook | Output |
|---|---|
| `database_similarity.ipynb` | Database Similarity matrix |
| `abstract_similarity.ipynb` | Embeddings and Abstract Similarity matrices (requires `GEMINI_API_KEY`) |
| `author_connections_timeline.ipynb` | Co-author matrix |
| `grobid_citations_metadata.ipynb` | Citation matrix (requires the study PDFs and a running [GROBID](https://grobid.readthedocs.io/en/latest/Run-Grobid/) instance) |

> **Note:** Only the GROBID notebook produces the citation matrix; the automated update does not. Citations of newly added studies have to be added through the notebook.

The remaining notebooks (`insights_statistics`, `similarity_correlations`, `soscisurvey_expert_eval`, `usage_logs`) contain the analyses reported in the paper.

---

## Contributing

EarXplore is meant to be a living community resource. There are two ways to contribute:

1. **Via the platform:** use the *Add Study / Report Mistake* page (`/add_study`) to suggest a study or report an error.
2. **Via GitHub:** fork this repository and open a pull request, e.g. adding a study to `datasets/data.csv` and `datasets/bibtexs.bib`.

The maintainers review all submissions before accepted entries are integrated into all views. When a pull request is merged, the GitHub Action updates the similarity and co-author data automatically. When adding a study by hand, please follow the [dataset conventions](#dataset-and-file-conventions) and the criteria definitions in `datasets/explanations.csv`.

---

## Reusing EarXplore for Other Domains

EarXplore is generated dynamically from its data and configuration, so it can serve as a blueprint for interactive databases in other fields:

- The **Tabular** and **Graphical Views** work from a structured CSV dataset, an explanations CSV and the YAML configuration. Panels follow from the `<Panel>_PANEL_<Criterion>` column names.
- The **Similarity** and **Timeline Views** additionally need the similarity and connection matrices. The notebooks and scripts above compute them; the Database Similarity script lists its criteria explicitly, so adapt those lists to your own columns.

---

## Usage Walkthrough

The following recordings show the main interaction flow on the hosted platform.

### View selection menu

Navigate between the four views and the contribution page.

![navbar_demonstration gif](https://github.com/user-attachments/assets/35882867-cc68-4fb3-a751-a620af3d7141)

### Filter sidebar

Use panel and category controls, sliders, search boxes and bulk selection.

![sidebar_demonstration gif](https://github.com/user-attachments/assets/ebfe356d-436f-4bb1-b6f5-89214b0ef8a2)

### Display customization

Toggle visible columns and charts and change colour mappings while the active filters are kept across views.

![filter_demonstration gif](https://github.com/user-attachments/assets/b41978e1-dd71-4031-ab6a-c6ee65fe1129)

### Modal overlays

Open the full information on a study and the overlays for bars, nodes and connections.

![modal_demonstration gif](https://github.com/user-attachments/assets/d4f809e5-bd01-49d7-857a-8685bd7ce8bd)

### The four views

#### Tabular View

![Tabular View](./readme_figures/Tabular_View.svg)

(1) The Tabular View serves as the landing page and can also be selected via the view selection menu. (2) By default, key information on each study (*Main Author*, *Year*, *Location*, *Input Body Part*, and *Gesture*) is displayed. (3) The top toggle menu allows users to show or hide columns with additional information. (4) Filters in the sidebar enable users to refine the database by including or excluding specific attribute values. (5) A chatbot can optionally be consulted for assistance in selecting and filtering criteria. (6) Clicking the info icons at the beginning of each row opens a modal overlay that displays all available information for the selected study. (7) The entire dataset or a selected subset can be downloaded as a csv file.

#### Graphical View

![Graphical View](./readme_figures/Graphical_View.svg)

(1) The Graphical View can be selected via the view selection menu. (2) The top toggle menu allows users to show or hide bar charts with additional information. (3) Filters in the sidebar enable users to refine the database by including or excluding specific attribute values. (4) A chatbot can optionally be consulted for assistance in selecting and filtering criteria. (5) For each selected criterion, a bar chart displays the distribution of answer options. Chart size automatically adapts to the number of bars. (6) Users can adjust the threshold for the maximum number of bars shown per chart. (7) Clicking on a bar opens a modal overlay showing key information on all studies represented by that bar. (8) Clicking on the info icons at the beginning of each row within the modal overlay reveals the full information modal overlay for the respective study. (9) The entire dataset or a selected subset can be downloaded as a csv file.

#### Similarity View

![Similarity View](./readme_figures/Similarity_View.svg)

(1) The Similarity View can be selected via the view selection menu. (2) Filters allow the user to refine the database along several criteria. (3) A chatbot can optionally be consulted for assistance in selecting and filtering criteria. (4) The user can choose between *Database Similarity* and *Abstract Similarity*. (5) A threshold slider controls which similarity connections are displayed. (6) The nodes representing the studies can be colored and sorted along several criteria. (7) Clicking on a node opens a modal overlay showing key information on all studies that meet the similarity threshold with the selected study. (8) Clicking the info icons at the beginning of each row within the modal overlay reveals the full information modal overlay for the respective study. The full information view can also be displayed via the info icons attached to each study node.

#### Timeline View

![Timeline View](./readme_figures/Timeline_View.svg)

(1) The Timeline View can be selected via the view selection menu. (2) Filters allow the user to refine the database along several criteria. (3) A chatbot can optionally be consulted for assistance in selecting and filtering criteria. (4) The user can display shared author connections as dashed lines. (5) Citation connections, including their direction, can be shown as solid lines. (6) The nodes representing the studies can be colored and sorted along several criteria. (7) Clicking on a node opens a modal overlay displaying key information on all studies connected to the selected study through shared authorship or citations based on the user's selection. (8) Clicking the info icons at the beginning of each row within the modal overlay reveals the full information modal overlay for the respective study.

---

## License, Acknowledgments and Contact

The code in this repository is licensed under the [MIT License](./LICENSE). The paper is published under a [Creative Commons Attribution 4.0 International License](https://creativecommons.org/licenses/by/4.0/).

Funded by the Deutsche Forschungsgemeinschaft (DFG, German Research Foundation) – GRK2739/2 – Project Nr. 447089431 – Research Training Group: KD2School – Designing Biosignal-Adaptive Systems for Decision-Making Processes.

**Contact:** Jonas Hummel ([@98JoHu](https://github.com/98JoHu), jonas.hummel@kit.edu)
