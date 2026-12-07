# EarXplore: An Open Research Database on Earable Interaction

![EarXplore development pipeline and platform](./readme_figures/teaser_figure_interactive.svg)

EarXplore is an open, interactive database of research on interaction with earables: devices worn in, on or near the ear that offer more than audio in- and output. It annotates 141 peer-reviewed studies (1987 to April 2026) along 33 criteria and lets researchers explore them in four views.

**Live platform:** [earxplore.teco.edu](https://earxplore.teco.edu/) · **Paper:** [doi:10.1145/3857924](https://doi.org/10.1145/3857924) (preprint: [arXiv:2507.20656](https://arxiv.org/abs/2507.20656))

## About the paper

*EarXplore: An Open Research Database on Earable Interaction* (Hummel et al., IMWUT 10(4), 2026) presents the database and the platform:

- **Corpus.** The interaction studies from the survey on sensing with earables by Röddiger et al. (IMWUT 2022), extended by a systematic search in the ACM Digital Library, IEEE Xplore and SpringerLink up to April 2026 and by backward chaining.
- **Criteria.** Eleven questions researchers ask about the field, such as *What interactions can be performed with a particular earable, given its sensors?*, led to 33 criteria on the interaction, sensing, device, study design, motivations and applications. The paper defines each criterion; the platform shows the definitions as tooltips.
- **Views.** Eight of the questions are answered by filtering the criteria in a Tabular and a Graphical View. Two have dedicated views: a Similarity View that relates studies by their criteria or by their abstracts, and a Timeline View that shows shared authors and citations over time. The eleventh, *Where are the gaps in the literature?*, is answered by the database as a whole.
- **Validation.** The two similarity measures correlate with similarity judgments by four of the authors at r̄ = 0.56 (criteria) and r̄ = 0.39 (abstracts).
- **A living resource.** New studies and corrections can be submitted through the platform or this repository.

## Citation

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

## Using the platform

| View | What it shows |
|---|---|
| **Tabular** | One row per study. Choose the columns, sort them, and open all information on a study. |
| **Graphical** | One bar chart per criterion. Clicking a bar lists its studies. |
| **Similarity** | Links between similar studies, by their criteria (*Database Similarity*) or their abstracts (*Abstract Similarity*). A threshold sets how similar two studies must be to be linked. |
| **Timeline** | Studies by year, linked by shared authors and citations. |

The filters in the sidebar apply to all four views and are kept when you switch between them. The full or filtered dataset can be downloaded as CSV or BibTeX. EarBot, an optional chatbot, helps with choosing filters.

<details>
<summary>Walkthrough and annotated screenshots</summary>

**View selection menu**

![navbar_demonstration gif](https://github.com/user-attachments/assets/35882867-cc68-4fb3-a751-a620af3d7141)

**Filter sidebar**

![sidebar_demonstration gif](https://github.com/user-attachments/assets/ebfe356d-436f-4bb1-b6f5-89214b0ef8a2)

**Display customization**

![filter_demonstration gif](https://github.com/user-attachments/assets/b41978e1-dd71-4031-ab6a-c6ee65fe1129)

**Modal overlays**

![modal_demonstration gif](https://github.com/user-attachments/assets/d4f809e5-bd01-49d7-857a-8685bd7ce8bd)

**Tabular View**

![Tabular View](./readme_figures/Tabular_View.svg)

(1) The Tabular View serves as the landing page and can also be selected via the view selection menu. (2) By default, key information on each study (*Main Author*, *Year*, *Location*, *Input Body Part*, and *Gesture*) is displayed. (3) The top toggle menu allows users to show or hide columns with additional information. (4) Filters in the sidebar enable users to refine the database by including or excluding specific attribute values. (5) A chatbot can optionally be consulted for assistance in selecting and filtering criteria. (6) Clicking the info icons at the beginning of each row opens a modal overlay that displays all available information for the selected study. (7) The entire dataset or a selected subset can be downloaded as a csv file.

**Graphical View**

![Graphical View](./readme_figures/Graphical_View.svg)

(1) The Graphical View can be selected via the view selection menu. (2) The top toggle menu allows users to show or hide bar charts with additional information. (3) Filters in the sidebar enable users to refine the database by including or excluding specific attribute values. (4) A chatbot can optionally be consulted for assistance in selecting and filtering criteria. (5) For each selected criterion, a bar chart displays the distribution of answer options. Chart size automatically adapts to the number of bars. (6) Users can adjust the threshold for the maximum number of bars shown per chart. (7) Clicking on a bar opens a modal overlay showing key information on all studies represented by that bar. (8) Clicking on the info icons at the beginning of each row within the modal overlay reveals the full information modal overlay for the respective study. (9) The entire dataset or a selected subset can be downloaded as a csv file.

**Similarity View**

![Similarity View](./readme_figures/Similarity_View.svg)

(1) The Similarity View can be selected via the view selection menu. (2) Filters allow the user to refine the database along several criteria. (3) A chatbot can optionally be consulted for assistance in selecting and filtering criteria. (4) The user can choose between *Database Similarity* and *Abstract Similarity*. (5) A threshold slider controls which similarity connections are displayed. (6) The nodes representing the studies can be colored and sorted along several criteria. (7) Clicking on a node opens a modal overlay showing key information on all studies that meet the similarity threshold with the selected study. (8) Clicking the info icons at the beginning of each row within the modal overlay reveals the full information modal overlay for the respective study. The full information view can also be displayed via the info icons attached to each study node.

**Timeline View**

![Timeline View](./readme_figures/Timeline_View.svg)

(1) The Timeline View can be selected via the view selection menu. (2) Filters allow the user to refine the database along several criteria. (3) A chatbot can optionally be consulted for assistance in selecting and filtering criteria. (4) The user can display shared author connections as dashed lines. (5) Citation connections, including their direction, can be shown as solid lines. (6) The nodes representing the studies can be colored and sorted along several criteria. (7) Clicking on a node opens a modal overlay displaying key information on all studies connected to the selected study through shared authorship or citations based on the user's selection. (8) Clicking the info icons at the beginning of each row within the modal overlay reveals the full information modal overlay for the respective study.

</details>

## Running EarXplore yourself

Requires Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                      # http://localhost:888
```

Settings go into a `.env` file in the repository root (never commit it). Only `SECRET_KEY` is needed to browse the database; without the mail or chatbot settings, the forms and EarBot say that they are unavailable.

| Variable | Used for |
|---|---|
| `SECRET_KEY` | Any long random string. Keeps forms valid across restarts and worker processes. |
| `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_DEFAULT_SENDER`, `RECIPIENTS` | The *Add Study* and *Report Mistake* forms, which are e-mailed to `RECIPIENTS` (several addresses separated by commas). Add `MAIL_USERNAME` and `MAIL_PASSWORD` if the server needs a login. |
| `LLM_API_URL`, `LLM_API_KEY`, `LLM_MODEL` | EarBot. Any OpenAI-compatible chat-completions endpoint. The app sends no system prompt, so EarBot's instructions have to be set up at the provider. |
| `GEMINI_API_KEY` | Recomputing the Abstract Similarity (text embeddings). |
| `BEHIND_PROXY` | `true` behind a reverse proxy (see below). |
| `FLASK_DEBUG` | `true` for Flask's debug mode with `python app.py`. Never on a public server. |

### Deploying on a server

`python app.py` runs Flask's development server. On a public server:

- Run the app with a WSGI server, installed separately, e.g. `gunicorn --workers 1 --threads 8 --bind 127.0.0.1:8000 app:app` on Linux or `waitress-serve --listen=127.0.0.1:8000 app:app` on Windows. EarBot's limit of 20 requests per day and IP address is counted per worker process, so it only holds exactly with one worker.
- Put a reverse proxy such as nginx in front for HTTPS and set `BEHIND_PROXY=true`. The app then takes the visitor's IP address and protocol from the proxy's headers. Do not set it if the app is also reachable without the proxy, as visitors could then fake their IP address. Each page carries the whole database (0.8 to 1.3 MB), so let the proxy compress it:

  ```nginx
  location / {
      proxy_pass http://127.0.0.1:8000;
      proxy_set_header Host $host;
      proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
      proxy_set_header X-Forwarded-Proto $scheme;
  }
  gzip on;
  gzip_types text/css application/javascript;
  ```

- Changes to the data and configuration show on the next page load; changes to the code need a restart.
- Optional: a 1200×630 PNG at `static/images/og-image.png` becomes the preview image when the site is shared.

## Data and configuration

| File | Content |
|---|---|
| `datasets/data.csv` | One row per study with the 33 hand-annotated criteria. |
| `datasets/explanations.csv` | The tooltip text of every column. |
| `datasets/bibtexs.bib` | Title, authors, abstract, keywords, pages, link and venue of every study. They are not stored in `data.csv`. |
| `configs/earXplore_interaction.yaml` | Which columns get sliders, search boxes, select-all buttons and so on. Every key is explained in the file. |
| `configs/venues.yaml` | Patterns that map each BibTeX venue to a venue tag. The first match wins, otherwise *Other*. |

When editing the data:

- **IDs are permanent.** A study's `ID` links its row to its BibTeX entry and to the similarity and connection data. A new study gets the next free ID, whatever its year.
- **Columns** named `<Panel>_PANEL_<Criterion>` go to that sidebar panel. Every column needs a row in `explanations.csv`.
- **Cells** separate several values with commas and add details in parentheses, e.g. `Yes (N=18)`. Empty cells show as *N/A*.
- **BibTeX entries** need the key `<ID>_<first author's last name>_<year>`, one field per line, and the closing brace at the start of a line. Run `python bibtex_metadata.py` to list studies with a missing entry or field.

### Similarity and connection data

The Similarity and Timeline Views read precomputed matrices from `datasets/`. When a pull request into `master` is merged, a GitHub Action recomputes the Database and Abstract Similarity and the shared-author matrix and commits them. It needs the repository secret `GEMINI_API_KEY`. To do the same locally:

```bash
python bibtex_metadata.py
python git_actions_scripts/update_similarity_matrices_and_author_connections.py
```

Citations are not updated automatically. The citation matrix comes from `computation_notebooks/grobid_citations_metadata.ipynb`, which needs the study PDFs and a [GROBID](https://grobid.readthedocs.io/) server. The other notebooks in that folder made the initial computations and contain the analyses in the paper.

### Reusing EarXplore for another field

The platform is generated from the files above, so another field needs its own `data.csv`, `explanations.csv`, BibTeX file and configuration. The Tabular and Graphical Views work with these alone. For the Similarity and Timeline Views, run the update script. Its Database Similarity lists the criteria explicitly, so adapt those lists to your columns.

## Contributing

Suggest a study or report a mistake on the platform's *Add Study* page, or open a pull request that adds the study to `datasets/data.csv` and `datasets/bibtexs.bib`. The maintainers review every submission.

## License, funding and contact

The code is licensed under the [MIT License](./LICENSE). The paper is published under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Funded by the Deutsche Forschungsgemeinschaft (DFG, German Research Foundation) – GRK2739/2 – Project Nr. 447089431 – Research Training Group: KD2School – Designing Biosignal-Adaptive Systems for Decision-Making Processes.

**Contact:** Jonas Hummel ([@98JoHu](https://github.com/98JoHu), jonas.hummel@kit.edu)
