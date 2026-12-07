from flask import Flask, render_template, request, jsonify, url_for, redirect, Response
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_mailman import Mail, EmailMessage
from flask_wtf.csrf import CSRFProtect, CSRFError
from werkzeug.exceptions import HTTPException
from collections import Counter
from dataclasses import dataclass, field, fields
from dotenv import load_dotenv
import numpy as np
import pandas as pd
import json
import threading
import os
import mimetypes
import re
import yaml
import requests
import bibtex_metadata

mimetypes.add_type('application/javascript', '.mjs')
load_dotenv()  # Load environment variables from .env file


# ── Paths and constants ─────────────────────────────────────────────────────────

APP_DIR = os.path.dirname(os.path.abspath(__file__))

# The YAML configuration used by all main views
CONFIG_PATH = os.path.join(APP_DIR, "configs", "earXplore_interaction.yaml")

# Link preview image for templates/_head_meta.html; the tag is left out until the file exists
OG_IMAGE_PATH = os.path.join(APP_DIR, "static", "images", "og-image.png")

SIMILARITY_MATRICES = {
    "abstract": os.path.join(APP_DIR, "datasets", "abstract_similarity", "normalized_abstract_similarity.csv"),
    "database": os.path.join(APP_DIR, "datasets", "database_similarity", "normalized_database_similarity.csv"),
}
LINK_MATRICES = {
    "citation": os.path.join(APP_DIR, "datasets", "interconnections", "citation_matrix.csv"),
    "coauthor": os.path.join(APP_DIR, "datasets", "interconnections", "coauthor_matrix.csv"),
}

# Token-search columns searched by keyword (substring) instead of by picking whole values.
# Not a config key: the browser receives only the titles and abstracts as separate texts
FREE_TEXT_COLUMNS = {"Title", "Abstract"}

# Order of qualitative values in the sidebar, the Add Study form, the charts and the
# colour legends (the browser gets it as data-special-orders); unlisted values come
# first, alphabetically
SPECIAL_ORDERS = {'Yes': 1, 'Partly': 2, 'No': 3, 'Low': 1, 'Medium': 2, 'High': 3,
                  'Semantic': 1, 'Coarse': 2, 'Fine': 3, 'N/A': 4, 'Yes (Performance Loss)': 2, 'Visual Attention': 2,
                  'Other': 3.5}  # "Other" (e.g. the Venue catch-all) goes last, just before N/A

# The combined slider of the performance-metrics-columns, which has no column of its own
PERFORMANCE_SLIDER_LABEL = "Accuracy/F1-Score of Interaction Detection"
PERFORMANCE_SLIDER_EXPLANATION = (
    "The system's ability to accurately detect and interpret interactions, considering only the most "
    "basic reported condition and setting (e.g., sitting in a lab) for consistency. Only applies to "
    "studies reporting accuracies/F-1 scores.")

# Visitors see a short message; the details go to the server log only
ERROR_PAGES = {
    404: ("Page not found", "The page you are looking for does not exist."),
    500: ("Something went wrong", "Sorry, an error occurred while loading this page. Please try again later."),
}
FORM_ERROR = ("Your submission could not be sent",
              "Sorry, something went wrong on our side. Go back to the form, where your input "
              "should still be filled in, and try again later.")

# Messages the start page shows after a form was sent (?success=...)
SUCCESS_MESSAGES = {
    'study_submitted': 'Study submitted successfully!',
    'mistake_reported': 'Mistake report submitted successfully!',
}

CHAT_UNAVAILABLE = "Sorry, EarBot is not available at the moment. Please try again later."


# ── App setup ───────────────────────────────────────────────────────────────────

app = Flask(__name__)

app.config['MAIL_SERVER'] = os.getenv("MAIL_SERVER")
app.config['MAIL_PORT'] = int(os.getenv("MAIL_PORT") or 587)
app.config['MAIL_USE_TLS'] = os.getenv("MAIL_USE_TLS", "True").lower() == "true"
app.config['MAIL_USE_SSL'] = False
# Only for SMTP servers that need a login; Flask-Mailman logs in when both are set
app.config['MAIL_USERNAME'] = os.getenv("MAIL_USERNAME")
app.config['MAIL_PASSWORD'] = os.getenv("MAIL_PASSWORD")
app.config['MAIL_DEFAULT_SENDER'] = os.getenv("MAIL_DEFAULT_SENDER")

app.config['SECRET_KEY'] = os.getenv("SECRET_KEY", os.urandom(24).hex())
if not os.getenv("SECRET_KEY"):
    # Every worker process then makes up its own key, and a form rendered by one
    # worker fails the CSRF check when another one receives it
    app.logger.warning("SECRET_KEY is not set; set it in .env when running more than one worker")
mail = Mail(app)
csrf = CSRFProtect(app)

# Rate limiter — IP-based, no cookies or user tracking required.
# When running behind a reverse proxy (e.g. nginx), set BEHIND_PROXY=true in
# the server .env so the real client IP is read from X-Forwarded-For instead
# of always seeing 127.0.0.1, which would make the limit shared across all users,
# and the protocol from X-Forwarded-Proto, so absolute URLs (the link preview
# image) use https. Trusts exactly one proxy in front of the app.
if os.getenv("BEHIND_PROXY", "false").lower() == "true":
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=[],          # no blanket limit on other routes
    storage_uri="memory://",    # in-memory; resets on restart — fine for single-worker
)


# ── Configuration and data ──────────────────────────────────────────────────────

@dataclass
class Config:
    """The settings of configs/earXplore_interaction.yaml, explained in that file.

    Each field reads the YAML key of the same name, with dashes for underscores
    (``slider_caps`` reads ``slider-caps``); a missing key keeps the default. To add
    a setting, add a field here and the key to the YAML file.
    """
    explanations_path: str = "explanations.csv"
    excluded_sidebar_categories: list = field(default_factory=list)
    metadata_sidebar_categories: list = field(default_factory=list)
    colourable_metadata_categories: list = field(default_factory=list)
    slider_categories: list = field(default_factory=list)
    slider_caps: dict = field(default_factory=dict)
    performance_metrics_columns: list = field(default_factory=list)
    select_deselect_all_categories: list = field(default_factory=list)
    exclusive_filtering_categories: list = field(default_factory=list)
    select_deselect_all_panels: list = field(default_factory=list)
    initially_hidden_panels: list = field(default_factory=list)
    parenthical_columns: list = field(default_factory=list)
    start_category_filters: list = field(default_factory=list)
    device_model_column: str = ""
    device_model_options: list = field(default_factory=list)
    other_threshold_columns: list = field(default_factory=list)
    token_search_columns: list = field(default_factory=list)
    study_logger: bool = False
    # Set by load(): the config file and the absolute paths of the data files it names
    path: str = field(init=False, default="")
    database_path: str = field(init=False, default="")
    bibtex_path: str = field(init=False, default="")
    venues_path: str = field(init=False, default="")

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        keys = {f.name: f.name.replace("_", "-") for f in fields(cls) if f.init}
        config = cls(**{name: raw[key] for name, key in keys.items() if key in raw})
        config.path = path
        config.database_path, config.bibtex_path, config.venues_path = bibtex_metadata.paths_from_config(path)
        # Only an explicit `true` switches the logger on
        config.study_logger = config.study_logger is True
        # Performance columns are left out of the regular filters and read as parenthetical,
        # so the YAML lists them only under performance-metrics-columns
        for col in config.performance_metrics_columns:
            if col not in config.excluded_sidebar_categories:
                config.excluded_sidebar_categories.append(col)
            if col not in config.parenthical_columns:
                config.parenthical_columns.append(col)
        return config

def load_data(config):
    """``(data, explanations, abstracts, titles)``; raises if a file cannot be read.

    ``data`` holds one dict per study without its abstract; ``abstracts`` and
    ``titles`` are ``[{ID, Abstract}]`` and ``[{ID, Title}]`` for the free-text
    search and the study modal.
    """
    # data.csv plus the BibTeX columns (Title, Authors, Abstract, Keywords, Venue,
    # Pages, Study Link), with the paths from the config
    df = bibtex_metadata.load_study_data(config.path)
    # Studies in chronological order; IDs are permanent, so later additions get
    # higher IDs regardless of their year
    df = df.sort_values(['Year', 'ID'], kind='stable')
    df = df.fillna('N/A')  # Replace actual NaN values
    df = df.replace('nan', 'N/A')  # Replace string 'nan' values
    abstracts = df[["ID", "Abstract"]].to_dict(orient="records")
    titles = df[["ID", "Title"]].to_dict(orient="records")
    # The abstracts are too long to send with every row, and are looked up by ID
    data = df.drop(columns="Abstract").to_dict(orient="records")

    explanations_df = pd.read_csv(os.path.join(APP_DIR, config.explanations_path))
    explanations = dict(zip(explanations_df["Column"], explanations_df["Explanation"]))
    return data, explanations, abstracts, titles

def other_threshold_rare_values(data, config):
    """``{column: [values]}``: the values of the other-threshold columns found in at
    most two studies, which the filters and charts group as "Other"."""
    rare_values = {}
    for col in config.other_threshold_columns:
        counts = Counter()
        for row in data:
            for part in str(row.get(col, 'N/A')).split(','):
                part = part.strip()
                if part:
                    counts[part] += 1
        rare_values[col] = [value for value, count in counts.items() if count <= 2]
    return rare_values

def token_search_options(data, config):
    """``{column: [options]}``: the suggestions of the search boxes."""
    options_by_column = {}
    for col in config.token_search_columns:
        # Free-text columns get no suggestion list, so tokenSearch.mjs lets the user
        # type any keyword and dataUtility.mjs matches it anywhere in the text
        if col in FREE_TEXT_COLUMNS:
            continue
        counts = Counter()
        for row in data:
            raw = row.get(col, 'N/A')
            if raw and str(raw) != 'N/A':
                for part in str(raw).split(','):
                    part = part.strip()
                    if part and part != 'N/A':
                        counts[part] += 1
        # Matching ignores case (dataUtility.mjs), so spellings that differ only in
        # case ("Acoustic Sensing", "acoustic sensing") become one option, shown in
        # the most frequent spelling (ties: the capitalised one)
        options = {}
        for part in sorted(counts, key=lambda p: (counts[p], p[:1].isupper()), reverse=True):
            options.setdefault(part.lower(), part)
        options_by_column[col] = sorted(options.values(), key=lambda x: x.lower())
    return options_by_column

def performance_metrics_mapping(config):
    """``{metric: {evaluation: column}}`` for the combined performance filter, read from
    the names of the performance-metrics-columns: the metric is the criterion's first
    word and the evaluation the final parenthesis, e.g. 'Interaction_PANEL_Accuracy of
    Interaction Detection (User-Dependent)' gives Accuracy / User-Dependent.
    """
    mapping = {}
    for col in config.performance_metrics_columns:
        match = re.fullmatch(r'(?:.*_PANEL_)?(\S+) .*\(([^()]+)\)', col)
        if match:
            mapping.setdefault(match.group(1), {})[match.group(2)] = col
        else:
            app.logger.warning(f"Performance column {col!r} does not read '<Metric> ... (<Evaluation>)'; left out of the filter")
    return mapping

def filter_categories(data, config):
    """The columns that get a filter in the sidebar."""
    return [category for category in data[0].keys() if category not in config.excluded_sidebar_categories]

def colour_excluded_categories(config):
    """Columns the Similarity and Timeline Views must not offer for colouring
    and sorting the nodes."""
    return (config.excluded_sidebar_categories
            + [c for c in config.metadata_sidebar_categories if c not in config.colourable_metadata_categories]
            + ["Year"])

def custom_sort(values):
    return sorted(values, key=lambda x: (SPECIAL_ORDERS.get(x, 0), str(x).lower()))


# ── Sidebar ─────────────────────────────────────────────────────────────────────

# Widgets of a sidebar panel; `kind` tells base.html which markup to render
@dataclass
class Slider:
    value: str
    min_value: float
    max_value: float
    explanation: str = None
    unbounded_max: bool = False
    kind = "slider"

@dataclass
class Filter:
    value: str
    explanation: str = None
    unique_values: list = None
    exclusive_filtering: bool = False
    select_deselect_all: bool = False
    kind = "filter"

@dataclass
class Panel:
    value: str
    select_deselect_buttons: bool = False
    initial_visibility: str = "block"
    # Sliders, Filters and token-search entries ({kind: "token", column, label,
    # explanation}) in the order the panel shows them
    widgets: list = field(default_factory=list)
    performance_block: dict = None   # Optional special block rendered at the bottom of the panel
    device_model_block: dict = None  # Optional custom device model filter block

def _token_widget(col, explanations):
    return {'kind': 'token', 'column': col, 'label': col.split('_')[-1], 'explanation': explanations.get(col, None)}

def widget_column(widget):
    """The data column a sidebar widget filters."""
    return widget['column'] if isinstance(widget, dict) else widget.value

def _leading_number(value):
    """The number before an optional parenthesis, e.g. 97.0 for '97 (N=2)', or None."""
    try:
        return float(str(value).split('(')[0].strip())
    except ValueError:
        return None

def generate_sidebar_panels(data, explanations, config, rare_values):
    """The sidebar panels with their widgets, in the order base.html renders them."""
    # Group the columns into panels by their prefix (<Panel>_PANEL_<Criterion>)
    panels = {}
    for col in data[0].keys():
        if col in config.metadata_sidebar_categories:
            prefix = "Metadata"
        else:
            prefix = col.split("_")[0] if "_" in col else "General Information"
        panels.setdefault(prefix, []).append(col)

    sidebar_panels = []
    for panel, columns in panels.items():
        new_panel = Panel(value=panel,
                          select_deselect_buttons=panel in config.select_deselect_all_panels,
                          initial_visibility="none" if panel in config.initially_hidden_panels else "block")

        for col in columns:
            # Excluded columns get no filter; the device model gets its own block below
            if col in config.excluded_sidebar_categories or (config.device_model_column and col == config.device_model_column):
                continue

            if col in config.token_search_columns:
                new_panel.widgets.append(_token_widget(col, explanations))
                continue

            if col in config.slider_categories:
                # numeric values only: 'N/A' would break min()/max()
                numeric = [entry[col] for entry in data if isinstance(entry[col], (int, float))]
                min_value, max_value = min(numeric), max(numeric)

                # Capped sliders end at the cap, whose position ("25+") also captures
                # all larger values (dataUtility.mjs reads data-unbounded-max)
                cap = config.slider_caps.get(col)
                unbounded_max = cap is not None and max_value > cap
                if unbounded_max:
                    max_value = cap

                new_panel.widgets.append(Slider(value=col, min_value=min_value, max_value=max_value,
                                                explanation=explanations.get(col, None), unbounded_max=unbounded_max))
                continue

            # Checkboxes: every value of the comma-separated cells, for the parenthetical
            # columns only the part before the parenthesis
            unique_values = set()
            for row in data:
                for value in row[col].split(","):
                    value = value.strip()
                    unique_values.add(value.split("(")[0].strip() if col in config.parenthical_columns else value)
            sorted_unique_values = custom_sort(list(unique_values))

            # Other-threshold columns show their rare values as one "Other" option,
            # placed before N/A (Other is still a valid answer, not not-applicable)
            if col in rare_values:
                rare = set(rare_values[col])
                frequent_values = [v for v in sorted_unique_values if v not in rare]
                if rare:
                    has_na = "N/A" in frequent_values
                    if has_na:
                        frequent_values = [v for v in frequent_values if v != "N/A"]
                    frequent_values.append("Other")
                    if has_na:
                        frequent_values.append("N/A")
                sorted_unique_values = frequent_values

            exclusive = col in config.exclusive_filtering_categories
            new_panel.widgets.append(Filter(
                value=col,
                explanation=explanations.get(col, None),
                unique_values=sorted_unique_values,
                exclusive_filtering=exclusive,
                select_deselect_all=exclusive or col in config.select_deselect_all_categories,
            ))
        sidebar_panels.append(new_panel)

    # The combined performance block (slider + metric and evaluation checkboxes + N/A)
    # at the bottom of the Interaction panel; the slider always spans 0 to 100
    interaction = next((p for p in sidebar_panels if p.value == "Interaction"), None)
    if config.performance_metrics_columns and interaction:
        has_values = any(_leading_number(row.get(col, 'N/A')) is not None
                         for row in data for col in config.performance_metrics_columns)
        interaction.performance_block = {
            'slider': Slider(value=PERFORMANCE_SLIDER_LABEL, min_value=0, max_value=100,
                             explanation=PERFORMANCE_SLIDER_EXPLANATION) if has_values else None,
            'metric_types': ["Accuracy", "F1-Score"],
            'eval_types': ["User-Dependent", "User-Independent"],
            'col_map': performance_metrics_mapping(config),
        }

    # Metadata panel comes first (the sort is stable, so the other panels keep their order)
    sidebar_panels.sort(key=lambda x: x.value != "Metadata")

    # The Metadata panel shows its columns in the order of metadata-sidebar-categories.
    # Columns without a regular filter (Title, Authors are excluded from the sidebar,
    # Abstract is not part of `data`) still get a search box there if they are
    # token-search columns. Title and Abstract (FREE_TEXT_COLUMNS) have no suggestion
    # list, so tokenSearch.mjs treats them as free text.
    metadata = next((p for p in sidebar_panels if p.value == "Metadata"), None)
    if metadata:
        order = config.metadata_sidebar_categories
        existing_cols = {widget_column(w) for w in metadata.widgets}
        for col in order:
            if col in config.token_search_columns and col not in existing_cols:
                metadata.widgets.append(_token_widget(col, explanations))
        metadata.widgets.sort(key=lambda w: order.index(widget_column(w)) if widget_column(w) in order else len(order))

    # The device model keyword filter at the bottom of the Device panel
    device = next((p for p in sidebar_panels if p.value == "Device"), None)
    if config.device_model_column and config.device_model_options and device:
        device.device_model_block = {
            'column': config.device_model_column,
            'options': config.device_model_options,
            'explanation': explanations.get(config.device_model_column, None),
        }

    return sidebar_panels


# ── Cached view data ────────────────────────────────────────────────────────────

# { name: (file signature, value) }, see _cached
_cache = {}
_cache_lock = threading.Lock()

def _cached(name, paths, build):
    """``build()``, rebuilt only when one of the files in ``paths`` has changed since
    the last build, so an edited data file still shows on the next request. A build
    that raises is not cached. Builds run one at a time, so parallel requests on a
    cold cache build each value once.
    """
    signature = tuple(os.path.getmtime(p) if os.path.exists(p) else None for p in paths)
    hit = _cache.get(name)
    if hit and hit[0] == signature:
        return hit[1]
    with _cache_lock:
        hit = _cache.get(name)
        if hit and hit[0] == signature:
            return hit[1]
        value = build()
        _cache[name] = (signature, value)
        return value

def get_config():
    """The current settings (Config), reread when the YAML file changes."""
    return _cached("config", [CONFIG_PATH], lambda: Config.load(CONFIG_PATH))

def view_data():
    """Template kwargs shared by the four main views (see _build_common_kwargs).
    Raises if the data cannot be loaded."""
    config = get_config()
    files = [config.path, os.path.join(APP_DIR, config.explanations_path),
             config.database_path, config.bibtex_path, config.venues_path]

    def build():
        data, explanations, abstracts, titles = load_data(config)
        rare_values = other_threshold_rare_values(data, config)
        sidebar_panels = generate_sidebar_panels(data, explanations, config, rare_values)
        return _build_common_kwargs(config, data, explanations, sidebar_panels, abstracts, titles, rare_values)
    return _cached("views", files, build)

def _build_common_kwargs(config, data, explanations, sidebar_panels, abstracts, titles, rare_values):
    """The template kwargs shared by all four main views; base.html passes most of
    them to the browser as data-* attributes."""
    return dict(
        data=data,
        data_json=json.dumps(data),
        sidebar_panels=sidebar_panels,
        explanations=json.dumps(explanations),
        explanations_raw=explanations,
        abstracts=json.dumps(abstracts),
        titles=json.dumps(titles),
        parenthical_columns=json.dumps(config.parenthical_columns),
        filter_categories=json.dumps(filter_categories(data, config)),
        # "INFO" is the info-icon column of the table
        start_categories=json.dumps(["INFO"] + config.start_category_filters),
        performance_metrics_mapping=json.dumps(performance_metrics_mapping(config)),
        device_model_column=json.dumps(config.device_model_column),
        device_model_options=json.dumps(config.device_model_options),
        other_threshold_columns=json.dumps(config.other_threshold_columns),
        other_threshold_rare_values=json.dumps(rare_values),
        token_search_columns=json.dumps(config.token_search_columns),
        token_search_options=json.dumps(token_search_options(data, config)),
        special_orders=json.dumps(SPECIAL_ORDERS),
        # Columns the Similarity and Timeline Views do not offer for colouring the nodes
        excluded_categories=json.dumps(colour_excluded_categories(config)),
        study_logger=config.study_logger,
    )

def read_matrix(path):
    """A square matrix CSV with string row and column labels (study IDs)."""
    df = pd.read_csv(path, index_col=0)
    df.index = df.index.astype(str)
    df.columns = df.columns.astype(str)
    return df

def load_similarity_json():
    """JSON of both similarity matrices for the Similarity View; raises if one cannot be read.

    Each is ``*_study_ids`` plus ``*_matrix`` with the rows in the order of the columns,
    so the view looks up both by the position in the IDs; missing values become 'N/A'.
    Values are rounded down to 7 decimals, which halves the page: the threshold steps
    (multiples of 0.1) are multiples of 1e-7 as well, so rounding down keeps every value
    on its side of each step, and the two decimals the view shows stay the same.
    """
    def build():
        payload = {}
        for name, path in SIMILARITY_MATRICES.items():
            df = read_matrix(path)
            df = np.floor(df.reindex(index=df.columns) * 1e7) / 1e7
            payload[f"{name}_study_ids"] = df.columns.tolist()
            payload[f"{name}_matrix"] = df.astype(object).where(df.notna(), "N/A").values.tolist()
        return json.dumps(payload)
    return _cached("similarity", list(SIMILARITY_MATRICES.values()), build)

def load_links_json():
    """``{name: JSON}`` of the citation and co-author links for the Timeline View.

    Only the non-zero entries are sent, as ``{row ID: {column ID: value}}``; the view
    reads a missing pair as no link (citation: the row study cites the column study).
    A matrix that cannot be read gives no links, so the Timeline still renders.
    """
    def build():
        payload = {}
        for name, path in LINK_MATRICES.items():
            links = {}
            try:
                for row_id, row in read_matrix(path).iterrows():
                    nonzero = {col: int(v) for col, v in row.items() if pd.notna(v) and v != 0}
                    if nonzero:
                        links[row_id] = nonzero
            except Exception as e:
                app.logger.warning(f"Could not load the {name} matrix: {e}")
            payload[name] = json.dumps(links)
        return payload
    return _cached("links", list(LINK_MATRICES.values()), build)


# ── Error handling ──────────────────────────────────────────────────────────────

def error_page(status, heading=None, message=None, back=False):
    """Render error.html; ``back`` adds a button back to the previous page (the form)."""
    default_heading, default_message = ERROR_PAGES.get(status, ERROR_PAGES[500])
    return render_template("error.html", heading=heading or default_heading,
                           message=message or default_message, back=back), status

@app.errorhandler(CSRFError)
def csrf_error_handler(e):
    return error_page(400, "This form has expired",
                      "Forms are only valid for a limited time. Go back, reload the form and submit it again.",
                      back=True)

@app.errorhandler(HTTPException)
def http_error_handler(e):
    """Every other HTTP error, including unhandled exceptions (500), which Flask logs
    itself; so routes let errors they cannot handle propagate."""
    if e.code in ERROR_PAGES:
        return error_page(e.code)
    return error_page(e.code, f"{e.code} {e.name}", e.description)

@app.errorhandler(429)
def ratelimit_handler(e):
    """Return JSON (not HTML) when the chat rate limit is exceeded."""
    return jsonify({
        "ok": False,
        "response": "You have reached the daily limit of 20 questions. Please come back tomorrow.",
    }), 429

@app.context_processor
def og_image():
    if os.path.exists(OG_IMAGE_PATH):
        return {"og_image": url_for("static", filename="images/og-image.png", _external=True)}
    return {"og_image": None}


# ── The four views ──────────────────────────────────────────────────────────────

@app.get("/")
def home():
    return render_template(
        "table-view.html",
        current_view="tableView",
        success_message=SUCCESS_MESSAGES.get(request.args.get('success')),
        **view_data(),
    )

@app.get("/bar-chart")
def bar_chart():
    return render_template("bar-chart.html", current_view="chartView", **view_data())

@app.get("/similarity")
def similarity():
    return render_template(
        "similarity.html",
        current_view="similarityView",
        similarity_data=load_similarity_json(),
        **view_data(),
    )

@app.get("/timeline")
def timeline():
    links = load_links_json()
    return render_template(
        "timeline.html",
        current_view="timeView",
        citation_matrix=links["citation"],
        coauthor_matrix=links["coauthor"],
        **view_data(),
    )


# ── BibTeX export ───────────────────────────────────────────────────────────────

@app.get("/export_bibtex")
def export_bibtex():
    """Download BibTeX for the studies named in the ``ids`` query parameter
    (comma-separated), or for the whole collection when it is absent. An empty
    ``ids`` (no study selected) gives an empty file, not the whole collection.
    """
    bibtex_path = get_config().bibtex_path
    entries = bibtex_metadata.load_bibtex_entries(bibtex_path)
    if not entries:
        app.logger.error(f"No BibTeX entries found in {bibtex_path}")
        return error_page(500)

    requested = request.args.get("ids")
    if requested is not None:
        wanted = {part.strip() for part in requested.split(",")}
        # Iterate over entries, not over wanted, so the export keeps the file's
        # ID order and ignores unknown or duplicated IDs
        selected = [entry for study_id, entry in entries.items() if study_id in wanted]
        filename = "filtered_data.bib"
        if len(selected) == 1:
            # A single study downloads under its citation key, e.g.
            # 7_simpson_2008.bib. The key reaches a response header, so only
            # accept the plain word characters a BibTeX key should hold.
            match = bibtex_metadata.BIBTEX_ENTRY.match(selected[0])
            key = match.group(1).strip() if match else ""
            if re.fullmatch(r'[\w.-]+', key):
                filename = f"{key}.bib"
    else:
        selected = list(entries.values())
        filename = "full_data.bib"

    return Response(
        "\n\n".join(selected) + "\n" if selected else "",
        mimetype="application/x-bibtex",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ── Add Study and Report Mistake forms ─────────────────────────────────────────

@app.get('/add_study')
def add_study():
    config = get_config()
    # The annotated columns only: the BibTeX ones come from the study's entry
    df = pd.read_csv(config.database_path, dtype=str, keep_default_na=False)

    # Search-box columns, the device model and the performance metrics are typed in
    text_field_cols = set(config.token_search_columns) | {config.device_model_column} | set(config.performance_metrics_columns)

    # The form's sections: the <Panel>_PANEL_ columns by panel, the others under General.
    # BibTeX-derived columns (Pages, Venue, ...) come from the study's BibTeX entry,
    # not from the submitter
    panels = {}
    for col in df.columns:
        if '_PANEL_' in col:
            panels.setdefault(col.split('_PANEL_')[0], []).append(col)
        elif col not in ['ID', 'Main Author'] + bibtex_metadata.DERIVED_COLUMNS:
            panels.setdefault('General', []).append(col)

    form_categories = {}
    for panel, columns in panels.items():
        panel_options = {}
        for col in columns:
            display_name = col.split('_PANEL_')[1] if '_PANEL_' in col else col

            # The slider columns are numbers
            if col in config.slider_categories:
                numbers = pd.to_numeric(df[col], errors='coerce').dropna()
                panel_options[col] = {'type': 'numeric', 'name': display_name,
                                      'min': int(numbers.min()), 'max': int(numbers.max())}
                continue

            if col in text_field_cols:
                panel_options[col] = {'type': 'text', 'name': display_name, 'options': []}
                continue

            # The values of the comma-separated cells (N/A is what an unanswered field
            # means); for the parenthetical columns only the part before the parenthesis
            unique_values = []
            for cell in df[col]:
                if cell.strip() in ('', 'N/A'):
                    continue
                for value in cell.split(','):
                    value = value.strip()
                    if col in config.parenthical_columns and '(' in value:
                        value = value.split('(')[0].strip()
                    if value and value not in unique_values:
                        unique_values.append(value)
            unique_values = custom_sort(unique_values)

            field_data = {
                'type': 'checkbox' if len(unique_values) > 1 else 'text',
                'name': display_name,
                'options': unique_values,
            }
            # Parenthetical fields ask for the participant count as well
            if col in config.parenthical_columns:
                field_data['needs_participant_count'] = True
            panel_options[col] = field_data

        if panel_options:
            form_categories[panel] = panel_options

    return render_template('add_study.html', form_categories=form_categories)

def send_form_mail(subject, body, success, description):
    """E-mail a form submission to RECIPIENTS (comma-separated) and return to the start
    page with a success message, or show the form error page."""
    recipients = [address.strip() for address in os.getenv("RECIPIENTS", "").split(",") if address.strip()]
    if not recipients:
        app.logger.error(f"RECIPIENTS is not set; cannot send the {description}")
        return error_page(503, *FORM_ERROR, back=True)
    try:
        EmailMessage(subject=subject, body=body, to=recipients).send()
    except Exception:
        app.logger.exception(f"Could not send the {description}")
        return error_page(500, *FORM_ERROR, back=True)
    app.logger.info(f"{description.capitalize()} sent")
    return redirect(url_for('home', success=success))

def study_submission_email(form):
    """``(subject, body)`` of the e-mail for a study submitted through the Add Study form."""
    # Field names in the order of the form (skipping framework internals and the honeypot);
    # a field with several selected values becomes a list
    processed_data = {}
    for field_name in dict.fromkeys(form.keys()):
        if field_name in ('csrf_token', 'website'):
            continue
        values = form.getlist(field_name)
        processed_data[field_name] = values if len(values) > 1 else (values[0] if values else "")

    body = "📚 NEW STUDY SUBMISSION TO EARXPLORE 📚\n"
    body += "=" * 50 + "\n\n"

    # Basic information first
    basic_fields = ['title', 'authors', 'venue', 'year', 'link']
    body += "BASIC INFORMATION:\n"
    body += "-" * 20 + "\n"
    for field_name in basic_fields:
        if field_name in processed_data:
            body += f"{field_name.capitalize()}: {processed_data[field_name]}\n"
    body += "\n"

    if 'abstract' in processed_data:
        body += "ABSTRACT:\n"
        body += "-" * 20 + "\n"
        body += f"{processed_data.get('abstract')}\n\n"

    # The other non-empty fields, grouped by panel
    panels = {}
    for key in processed_data:
        if key in basic_fields + ['abstract'] or not processed_data[key]:
            continue
        if "_PANEL_" in key:
            panel = key.split("_PANEL_")[0]
        elif key == 'submitterEmail' or key == 'additionalInfo' or key.endswith('_other'):
            panel = "Submission Info"
        else:
            panel = "General"
        panels.setdefault(panel, []).append(key)

    # Known panels in a fixed order; a panel added to data.csv later is listed after
    # them instead of being dropped, and the submitter's details always come last
    panel_order = ["General", "Interaction", "Device", "Sensing", "Applications",
                   "Study", "Motivations"]
    panel_order += [p for p in panels if p not in panel_order and p != "Submission Info"]
    panel_order.append("Submission Info")

    for panel in panel_order:
        if panel not in panels:
            continue
        body += f"{panel.upper()}:\n"
        body += "-" * 20 + "\n"

        for field_name in panels[panel]:
            # The "other" text of a field is listed with that field's values
            if field_name.endswith('_other'):
                continue
            display_name = field_name.split("_PANEL_")[1] if "_PANEL_" in field_name else field_name
            display_name = display_name.replace("_", " ").title()
            value = processed_data.get(field_name)

            body += f"{display_name}:"
            if isinstance(value, list):
                other_field = f"{field_name}_other"
                if processed_data.get(other_field):
                    value.append(processed_data[other_field])
                # One value per line
                body += "\n"
                for item in value:
                    body += f"  • {item}\n"
            else:
                body += f" {value}\n"
            body += "\n"

        body = body.rstrip("\n") + "\n\n"

    return f"earXplore: New Study - {processed_data.get('title', 'Untitled')}", body

@app.post('/submit_study')
def submit_study():
    # Honeypot: hidden from real users; bots that fill it are silently rejected
    if request.form.get('website', ''):
        return redirect(url_for('home', success='study_submitted'))
    subject, body = study_submission_email(request.form)
    return send_form_mail(subject, body, 'study_submitted', 'study submission')

@app.post('/submit_mistake')
def submit_mistake():
    # Honeypot: hidden from real users; bots that fill it are silently rejected
    if request.form.get('website', ''):
        return redirect(url_for('home', success='mistake_reported'))
    form = request.form
    body = "A mistake report has been submitted to earXplore:\n\n"
    body += f"Study ID/Title: {form.get('studyId', 'Not specified')}\n\n"
    body += f"Description: {form.get('description', 'No description provided')}\n\n"
    body += f"Reporter Email: {form.get('email', 'No email provided')}"
    return send_form_mail("earXplore: Mistake Report", body, 'mistake_reported', 'mistake report')


# ── EarBot ──────────────────────────────────────────────────────────────────────

@app.post("/api/chat")
@csrf.exempt
@limiter.limit("20 per day")
def chat():
    body = request.get_json(silent=True) or {}
    user_request = (body.get("query") or "").strip()

    if not user_request:
        return jsonify({"ok": False, "response": "Please enter a message."}), 200

    if len(user_request) > 400:
        return jsonify({"ok": False, "response": "Message too long. Please keep your question under 400 characters."}), 200

    # Validate and sanitize conversation history from the client.
    # Cap at the last 10 messages (5 exchanges) to limit token usage.
    raw_history = body.get("history", [])
    validated_history = []
    if isinstance(raw_history, list):
        for msg in raw_history[-10:]:
            if isinstance(msg, dict):
                role = msg.get("role", "")
                content = str(msg.get("content", "")).strip()
                if role in ("user", "assistant") and content:
                    validated_history.append({"role": role, "content": content[:400]})

    llm_url = os.getenv("LLM_API_URL")
    api_key = os.getenv("LLM_API_KEY")

    if not llm_url or not api_key:
        app.logger.error("LLM_API_URL or LLM_API_KEY is not set; EarBot is unavailable")
        return jsonify({"ok": False, "response": CHAT_UNAVAILABLE}), 200

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": os.getenv("LLM_MODEL"),
        "messages": validated_history + [{"role": "user", "content": user_request}],
        "max_tokens": 600,
        "temperature": 0.3,
        "top_p": 0.9,
    }

    try:
        resp = requests.post(llm_url, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        reply = (
            data.get("response")
            or data.get("reply")
            or (data.get("choices", [{}])[0].get("message", {}).get("content"))
        )

        if not reply:
            app.logger.error("The LLM response held no text reply")
            return jsonify({"ok": False, "response": CHAT_UNAVAILABLE}), 200

        return jsonify({"ok": True, "response": reply}), 200

    except requests.Timeout:
        return jsonify(
            {"ok": False, "response": "The LLM request timed out. Please try again."}
        ), 200

    except requests.HTTPError as e:
        # The provider's answer usually names the cause, e.g. an unknown model
        app.logger.error(f"The LLM provider answered {e.response.status_code}: {e.response.text[:500]}")
        return jsonify({"ok": False, "response": CHAT_UNAVAILABLE}), 200

    except Exception:
        # The exception text can name the provider's URL, so it stays in the log
        app.logger.exception("The LLM request failed")
        return jsonify({"ok": False, "response": CHAT_UNAVAILABLE}), 200


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true", host="0.0.0.0", port=888)
