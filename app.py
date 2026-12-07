from flask import Flask, render_template, request, jsonify, url_for, redirect, Response
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_mailman import Mail, EmailMessage
from flask_wtf.csrf import CSRFProtect, CSRFError
from werkzeug.exceptions import HTTPException
from collections import Counter
from typing import List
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
from bibtex_metadata import BIBTEX_ENTRY
mimetypes.add_type('application/javascript', '.mjs')

# Categories that should not be filtered for
EXCLUDED_SIDEBAR_CATEGORIES = []

# Categories that go in the metadata panel
METADATA_SIDEBAR_CATEGORIES = []

# Categories that are displayed as sliders in the sidebar, should be numerical !
SLIDER_CATEGORIES = []

# Sliders that end at a cap: { column: cap }; the top position includes every larger value
SLIDER_CAPS = {}

# Categories that should have a "select/deselect all" button in the sidebar
SELECT_DESELECT_ALL_CATEGORIES = []

# Categories that should have an "exclusive filtering" button in the sidebar
EXCLUSIVE_FILTERING_CATEGORIES = []

# Panels that should have a "select/deselect all" button in the sidebar
SELECT_DESELECT_ALL_PANELS = []

# Panels that should be initially hidden in the sidebar
INITIALLY_HIDDEN_PANELS = []

# Columns that contain parentheses but only the part before the parentheses should be used for filtering
PARENTHICAL_COLUMNS = []

# Categories that should be displayed initially in the tabular and bar chart views 
# Do not delete the "INFO" category !
START_CATEGORY_FILTERS = json.dumps([])

# Categories whose explanations should be formatted in a special way
SPECIAL_FORMAT_EXPLANATIONS = []

# Columns for combined performance metrics filtering
PERFORMANCE_METRICS_COLUMNS = []

# Column name for device model custom filter
DEVICE_MODEL_COLUMN = ""

# Fixed answer options for device model filter
DEVICE_MODEL_OPTIONS = []

# Columns whose rare values (at most two studies) are grouped into "Other" in sidebar/charts/colors
OTHER_THRESHOLD_COLUMNS = []

# Computed by load_data(): { column: [list of rare values] }
OTHER_THRESHOLD_RARE_VALUES = {}

# Columns that use token-search UI instead of checkboxes (opt-in filter: empty = show all)
TOKEN_SEARCH_COLUMNS = []

# Token-search columns searched by keyword (substring) instead of by picking whole values.
# Not a config key: the browser receives only the titles and abstracts as separate texts
FREE_TEXT_COLUMNS = {"Title", "Abstract"}

# Computed by load_data(): { column: sorted list of unique individual options }
TOKEN_SEARCH_OPTIONS = {}

# Metadata columns that may still colour/sort the nodes in the Similarity and
# Timeline Views (the other metadata columns have too many distinct values)
COLOURABLE_METADATA_CATEGORIES = []

# Whether the pages include the user-study logger (studyLogger.mjs and its button)
STUDY_LOGGER = False

app = Flask(__name__)

load_dotenv() # Load environment variables from .env file

# Path to the YAML configuration file used by all main views
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "configs", "earXplore_interaction.yaml")

# Configure Flask-Mail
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

@app.errorhandler(429)
def ratelimit_handler(e):
    """Return JSON (not HTML) when the chat rate limit is exceeded."""
    return jsonify({
        "ok": False,
        "response": "You have reached the daily limit of 20 questions. Please come back tomorrow.",
    }), 429

# Visitors see a short message; the details go to the server log only
ERROR_PAGES = {
    404: ("Page not found", "The page you are looking for does not exist."),
    500: ("Something went wrong", "Sorry, an error occurred while loading this page. Please try again later."),
}
FORM_ERROR = ("Your submission could not be sent",
              "Sorry, something went wrong on our side. Go back to the form, where your input "
              "should still be filled in, and try again later.")

# Link preview image for templates/_head_meta.html; the tag is left out until the file exists
OG_IMAGE_PATH = os.path.join(os.path.dirname(__file__), "static", "images", "og-image.png")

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
    """Every other HTTP error, including unhandled exceptions (500), which Flask logs itself."""
    if e.code in ERROR_PAGES:
        return error_page(e.code)
    return error_page(e.code, f"{e.code} {e.name}", e.description)

@app.context_processor
def og_image():
    if os.path.exists(OG_IMAGE_PATH):
        return {"og_image": url_for("static", filename="images/og-image.png", _external=True)}
    return {"og_image": None}

# Template classes for sidebar panel. `kind` tells base.html which markup to render.
class Slider:
    kind = "slider"

    def __init__(self, value:str, min_value:int, max_value:int, explanation:str = None, unbounded_max:bool = False):
        self.value = value
        self.min_value = min_value
        self.max_value = max_value
        self.explanation = explanation
        self.unbounded_max = unbounded_max

class Filter:
    kind = "filter"

    def __init__(self, value:str, explanation:str = None, unique_values:List[str] = None, exclusive_filtering:bool = False, select_deselect_all:bool = False):
        self.value = value
        self.explanation = explanation
        self.unique_values = unique_values
        self.exclusive_filtering = exclusive_filtering
        self.select_deselect_all = select_deselect_all

class Panel:
    def __init__ (self, value:str, select_deselect_buttons:bool = False, initial_visibility:str = "block"):
        self.value = value
        # Sliders, Filters and token-search entries ({kind: "token", column, label,
        # explanation}) in the order the panel shows them
        self.widgets = []
        self.select_deselect_buttons = select_deselect_buttons
        self.initial_visibility = initial_visibility
        self.performance_block = None  # Optional special block rendered at the bottom of the panel
        self.device_model_block = None  # Optional custom device model filter block

# Order of qualitative values in the sidebar, the Add Study form, the charts and the
# colour legends (the browser gets it as data-special-orders); unlisted values come
# first, alphabetically
SPECIAL_ORDERS = {'Yes': 1, 'Partly': 2, 'No': 3, 'Low': 1, 'Medium': 2, 'High': 3,
                  'Semantic': 1, 'Coarse': 2, 'Fine': 3, 'N/A': 4, 'Yes (Performance Loss)': 2, 'Visual Attention': 2,
                  'Other': 3.5}  # "Other" (e.g. the Venue catch-all) goes last, just before N/A

def custom_sort(values):
    return sorted(values, key=lambda x: (SPECIAL_ORDERS.get(x, 0), str(x).lower()))

def filter_categories(data):
    # Filter out categories that should not be filtered for
    return [category for category in data[0].keys() if category not in EXCLUDED_SIDEBAR_CATEGORIES]

def load_data(config_path):
    """Read the config into the module globals and load the study data.

    Returns ``(data, explanations, abstracts, titles)``, or an error message.
    ``data`` holds one dict per study without its abstract; ``abstracts`` and
    ``titles`` are ``[{ID, Abstract}]`` and ``[{ID, Title}]`` for the free-text
    search and the study modal.
    """
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
    except FileNotFoundError:
        return f"Configuration file {config_path} not found"
    except yaml.YAMLError as e:
        return f"Error parsing configuration file {config_path}: {e}"
    
    explanations_path = config.get("explanations-path", "explanations.csv")
    global EXCLUDED_SIDEBAR_CATEGORIES, METADATA_SIDEBAR_CATEGORIES, SLIDER_CATEGORIES, SLIDER_CAPS, SELECT_DESELECT_ALL_CATEGORIES, EXCLUSIVE_FILTERING_CATEGORIES, PARENTHICAL_COLUMNS, SELECT_DESELECT_ALL_PANELS, INITIALLY_HIDDEN_PANELS, START_CATEGORY_FILTERS, SPECIAL_FORMAT_EXPLANATIONS, PERFORMANCE_METRICS_COLUMNS, DEVICE_MODEL_COLUMN, DEVICE_MODEL_OPTIONS, OTHER_THRESHOLD_COLUMNS, OTHER_THRESHOLD_RARE_VALUES, TOKEN_SEARCH_COLUMNS, TOKEN_SEARCH_OPTIONS, COLOURABLE_METADATA_CATEGORIES, STUDY_LOGGER
    EXCLUDED_SIDEBAR_CATEGORIES = config.get("excluded-sidebar-categories", [])
    METADATA_SIDEBAR_CATEGORIES = config.get("metadata-sidebar-categories", [])
    SLIDER_CATEGORIES = config.get("slider-categories", [])
    SLIDER_CAPS = config.get("slider-caps", {})
    SELECT_DESELECT_ALL_CATEGORIES = config.get("select-deselect-all-categories", [])
    EXCLUSIVE_FILTERING_CATEGORIES = config.get("exclusive-filtering-categories", [])
    PARENTHICAL_COLUMNS = config.get("parenthical-columns", [])
    SELECT_DESELECT_ALL_PANELS = config.get("select-deselect-all-panels", [])
    INITIALLY_HIDDEN_PANELS = config.get("initially-hidden-panels", [])
    START_CATEGORY_FILTERS = json.dumps(["INFO"] + config.get("start-category-filters", []))
    SPECIAL_FORMAT_EXPLANATIONS = config.get("special-format-explanations", [])
    PERFORMANCE_METRICS_COLUMNS = config.get("performance-metrics-columns", [])
    # Performance metric columns are automatically excluded from the normal sidebar filter UI
    # and treated as parenthical — users only need to list them under performance-metrics-columns.
    for _col in PERFORMANCE_METRICS_COLUMNS:
        if _col not in EXCLUDED_SIDEBAR_CATEGORIES:
            EXCLUDED_SIDEBAR_CATEGORIES.append(_col)
        if _col not in PARENTHICAL_COLUMNS:
            PARENTHICAL_COLUMNS.append(_col)
    DEVICE_MODEL_COLUMN = config.get("device-model-column", "")
    DEVICE_MODEL_OPTIONS = config.get("device-model-options", [])
    OTHER_THRESHOLD_COLUMNS = config.get("other-threshold-columns", [])
    TOKEN_SEARCH_COLUMNS = config.get("token-search-columns", [])
    COLOURABLE_METADATA_CATEGORIES = config.get("colourable-metadata-categories", [])
    STUDY_LOGGER = config.get("study-logger", False) is True

    try:
        # data.csv plus the BibTeX columns (Title, Authors, Abstract, Keywords, Venue,
        # Pages, Study Link), with the paths from the config
        df = bibtex_metadata.load_study_data(config_path)
        # Studies in chronological order; IDs are permanent, so later additions get
        # higher IDs regardless of their year
        df = df.sort_values(['Year', 'ID'], kind='stable')
        df = df.fillna('N/A')  # Replace actual NaN values
        df = df.replace('nan', 'N/A')  # Replace string 'nan' values
        abstracts = df[["ID", "Abstract"]].to_dict(orient="records")
        titles = df[["ID", "Title"]].to_dict(orient="records")
        # The abstracts are too long to send with every row, and are looked up by ID
        data = df.drop(columns="Abstract").to_dict(orient="records")
    except FileNotFoundError:
        return "data.csv file not found"
    except pd.errors.EmptyDataError:
        return "data.csv file is empty"
    except Exception as e:
        return f"Error loading data.csv: {e}"

    # Compute rare values for other-threshold columns (values appearing at most twice)
    OTHER_THRESHOLD_RARE_VALUES = {}
    for col in OTHER_THRESHOLD_COLUMNS:
        counts = {}
        for row in data:
            raw = row.get(col, 'N/A')
            parts = [v.strip() for v in str(raw).split(',')]
            for part in parts:
                if part:
                    counts[part] = counts.get(part, 0) + 1
        OTHER_THRESHOLD_RARE_VALUES[col] = [v for v, c in counts.items() if c <= 2]

    # Compute unique individual options for token-search columns
    TOKEN_SEARCH_OPTIONS = {}
    for col in TOKEN_SEARCH_COLUMNS:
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
        TOKEN_SEARCH_OPTIONS[col] = sorted(options.values(), key=lambda x: x.lower())

    # Load explanations from CSV file into explanations variable
    try:
        csv_path = os.path.join(os.path.dirname(__file__), explanations_path)
        explanations_df = pd.read_csv(csv_path)
        explanations = dict(zip(explanations_df["Column"], explanations_df["Explanation"]))
    except FileNotFoundError:
        return "explanations.csv file not found"
    except pd.errors.EmptyDataError:
        return "explanations.csv file is empty"
    except KeyError:
        return "explanations.csv file is missing required columns"
    except Exception as e:
        return f"Error loading explanations.csv: {e}"

    return data, explanations, abstracts, titles

def get_performance_metrics_mapping():
    """``{metric: {evaluation: column}}`` for the combined performance filter, read from
    the names of the performance-metrics-columns: the metric is the criterion's first
    word and the evaluation the final parenthesis, e.g. 'Interaction_PANEL_Accuracy of
    Interaction Detection (User-Dependent)' gives Accuracy / User-Dependent.
    """
    mapping = {}
    for col in PERFORMANCE_METRICS_COLUMNS:
        match = re.fullmatch(r'(?:.*_PANEL_)?(\S+) .*\(([^()]+)\)', col)
        if match:
            mapping.setdefault(match.group(1), {})[match.group(2)] = col
        else:
            app.logger.warning(f"Performance column {col!r} does not read '<Metric> ... (<Evaluation>)'; left out of the filter")
    return mapping

def _token_widget(col, explanations):
    return {'kind': 'token', 'column': col, 'label': col.split('_')[-1], 'explanation': explanations.get(col, None)}

def widget_column(widget):
    """The data column a sidebar widget filters."""
    return widget['column'] if isinstance(widget, dict) else widget.value

def generate_sidebar_panels(data, explanations):
    # Create a list for the panels on the side bar
    sidebar_panels = []
    panels = {}
    for col in data[0].keys(): # all records in the database have the same keys = column headings = data[0].keys()
        prefix = "Metadata" if col in METADATA_SIDEBAR_CATEGORIES else (col.split("_")[0] if "_" in col else "General Information")
        if prefix not in panels:
            panels.update({prefix: []})
        panels[prefix].append(col)
    # now all column headings are grouped by their prefix and in panels dictionary

    for panel, columns in panels.items():
        new_panel = Panel(value=panel)
        if panel in SELECT_DESELECT_ALL_PANELS:
            new_panel.select_deselect_buttons = True

        if panel in INITIALLY_HIDDEN_PANELS:
            new_panel.initial_visibility = "none"
        
        for col in columns:
          # skip all columns that are excluded
          if col in EXCLUDED_SIDEBAR_CATEGORIES:
            continue

          # skip the device model column – it is rendered via a custom block instead
          if DEVICE_MODEL_COLUMN and col == DEVICE_MODEL_COLUMN:
            continue

          # token-search columns use a custom UI instead of checkboxes
          if col in TOKEN_SEARCH_COLUMNS:
            new_panel.widgets.append(_token_widget(col, explanations))
            continue
          
          # for numerical columns, get min and max values and add Slider to the respective panel
          if col in SLIDER_CATEGORIES:
            # determine min and max values for the slider
            # numeric values only: 'N/A' would break min()/max()
            numeric = [entry[col] for entry in data if isinstance(entry[col], (int, float))]
            min_value = min(numeric)
            max_value = max(numeric)

            # Capped sliders end at the cap, whose position ("25+") also captures
            # all larger values (dataUtility.mjs reads data-unbounded-max)
            cap = SLIDER_CAPS.get(col)
            unbounded_max = cap is not None and max_value > cap
            if unbounded_max:
                max_value = cap

            # create a new slider
            new_slider = Slider(value=col, min_value=min_value, max_value=max_value, unbounded_max=unbounded_max)
            new_slider.explanation = explanations.get(col, None)

            # add the slider to the respective panel
            new_panel.widgets.append(new_slider)
          else:
            # for categorical columns, get unique values
            unique_values = set()
            for row in data:
              # some cells contain multiple values separated by commas
              cell_values = row[col].split(",")
              for value in cell_values:
                  # trim values
                  trimmed_value = value.strip()

                  # remove parentheses and choose the first value for values containing parentheses
                  base_value = trimmed_value.split("(")[0].strip() if col in PARENTHICAL_COLUMNS else trimmed_value
                  unique_values.add(base_value)

            # sort the unique values using custom_sort function
            sorted_unique_values = custom_sort(list(unique_values))

            # For other-threshold columns, replace rare values with a single "Other" option
            if col in OTHER_THRESHOLD_COLUMNS and col in OTHER_THRESHOLD_RARE_VALUES:
                rare = set(OTHER_THRESHOLD_RARE_VALUES[col])
                frequent_values = [v for v in sorted_unique_values if v not in rare]
                if rare:
                    # Insert "Other" before "N/A" (Other is still a valid option, not not-applicable)
                    has_na = "N/A" in frequent_values
                    if has_na:
                        frequent_values = [v for v in frequent_values if v != "N/A"]
                    frequent_values.append("Other")
                    if has_na:
                        frequent_values.append("N/A")
                sorted_unique_values = frequent_values

            # create a new filter for the column and add it to the respective panel
            if col in EXCLUSIVE_FILTERING_CATEGORIES:
                new_filter = Filter(value=col, unique_values=sorted_unique_values, exclusive_filtering=True, select_deselect_all=True)
            elif col in SELECT_DESELECT_ALL_CATEGORIES:
                new_filter = Filter(value=col, unique_values=sorted_unique_values, select_deselect_all=True)
            else:
                new_filter = Filter(value=col, unique_values=sorted_unique_values)

            # retrieve the explanation for the column from explanations dictionary
            explanation = explanations.get(col, None)

            # if the explanation is in SPECIAL_FORMAT_EXPLANATIONS, format it accordingly
            if (col in SPECIAL_FORMAT_EXPLANATIONS):
                # split the explanation by ".;" and trim each part
                parts = [part.strip() for part in explanation.split(".;")]

                # ensure the first part ends with a dot and the last part does not
                if (len(parts) > 0 and not parts[0].endswith(".")):
                    parts[0] += "."
                if parts[-1].endswith("."):
                    parts[-1] = parts[-1][:-1]

                # combine the parts into a single explanation string
                explanation = "\n".join(parts)
            new_filter.explanation = explanation
            new_panel.widgets.append(new_filter)
        sidebar_panels.append(new_panel)

    # Add special performance metrics block (slider + type checkboxes + N/A) at the bottom of the Interaction panel
    if PERFORMANCE_METRICS_COLUMNS:
        for panel in sidebar_panels:
            if panel.value == "Interaction":
                # Calculate min and max values across all 4 performance columns
                all_values = []
                for row in data:
                    for col in PERFORMANCE_METRICS_COLUMNS:
                        val = row.get(col, 'N/A')
                        if val != 'N/A' and val != '':
                            try:
                                numeric_val = float(str(val).split('(')[0].strip())
                                all_values.append(numeric_val)
                            except (ValueError, AttributeError):
                                pass

                if all_values:
                    min_value = 0    # fixed range: 0–100 regardless of data
                    max_value = 100
                    performance_slider = Slider(
                        value="Accuracy/F1-Score of Interaction Detection",
                        min_value=min_value,
                        max_value=max_value,
                        explanation="The system's ability to accurately detect and interpret interactions, considering only the most basic reported condition and setting (e.g., sitting in a lab) for consistency. Only applies to studies reporting accuracies/F-1 scores."
                    )
                else:
                    performance_slider = None

                panel.performance_block = {
                    'slider': performance_slider,
                    'metric_types': ["Accuracy", "F1-Score"],
                    'eval_types': ["User-Dependent", "User-Independent"],
                    'col_map': get_performance_metrics_mapping(),
                }
                break

    # Metadata panel comes first (the sort is stable, so the other panels keep their order)
    sidebar_panels.sort(key=lambda x: x.value != "Metadata")

    # The Metadata panel shows its columns in the order of metadata-sidebar-categories.
    # Columns without a regular filter (Title, Authors are excluded from the sidebar,
    # Abstract is not part of `data`) still get a search box there if they are
    # token-search columns. Title and Abstract (FREE_TEXT_COLUMNS) have no suggestion
    # list, so tokenSearch.mjs treats them as free text.
    for panel in sidebar_panels:
        if panel.value == "Metadata":
            existing_cols = {widget_column(w) for w in panel.widgets}
            for col in METADATA_SIDEBAR_CATEGORIES:
                if col in TOKEN_SEARCH_COLUMNS and col not in existing_cols:
                    panel.widgets.append(_token_widget(col, explanations))
            panel.widgets.sort(
                key=lambda w: METADATA_SIDEBAR_CATEGORIES.index(widget_column(w))
                if widget_column(w) in METADATA_SIDEBAR_CATEGORIES else len(METADATA_SIDEBAR_CATEGORIES)
            )
            break

    # Add custom device model filter block at the bottom of the Device panel
    if DEVICE_MODEL_COLUMN and DEVICE_MODEL_OPTIONS:
        for panel in sidebar_panels:
            if panel.value == "Device":
                panel.device_model_block = {
                    'column': DEVICE_MODEL_COLUMN,
                    'options': DEVICE_MODEL_OPTIONS,
                    'explanation': explanations.get(DEVICE_MODEL_COLUMN, None),
                }
                break

    return sidebar_panels

APP_DIR = os.path.dirname(os.path.abspath(__file__))

SIMILARITY_MATRICES = {
    "abstract": os.path.join(APP_DIR, "datasets", "abstract_similarity", "normalized_abstract_similarity.csv"),
    "database": os.path.join(APP_DIR, "datasets", "database_similarity", "normalized_database_similarity.csv"),
}
LINK_MATRICES = {
    "citation": os.path.join(APP_DIR, "datasets", "interconnections", "citation_matrix.csv"),
    "coauthor": os.path.join(APP_DIR, "datasets", "interconnections", "coauthor_matrix.csv"),
}

# { name: (file signature, value) }, see _cached
_cache = {}
_cache_lock = threading.Lock()

def _cached(name, paths, build):
    """``build()``, rebuilt only when one of the files in ``paths`` has changed since
    the last build, so an edited data file still shows on the next request. A build
    that raises is not cached. Builds run one at a time, which also keeps the config
    globals that load_data() fills from being written by two requests at once.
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

def _view_data_files():
    """The files the shared view data is built from: the config and the files it names."""
    with open(CONFIG_PATH, encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}
    return [CONFIG_PATH, os.path.join(APP_DIR, config.get("explanations-path", "explanations.csv")),
            *bibtex_metadata.paths_from_config(CONFIG_PATH)]

def view_data():
    """Template kwargs shared by the four main views (see _build_common_kwargs).

    Also fills the config globals (load_data), so call it before reading them.
    Raises if the data cannot be loaded.
    """
    def build():
        result = load_data(config_path=CONFIG_PATH)
        if isinstance(result, str):
            raise RuntimeError(result)
        data, explanations, abstracts, titles = result
        sidebar_panels = generate_sidebar_panels(data, explanations)
        return _build_common_kwargs(data, explanations, sidebar_panels, abstracts, titles)
    return _cached("views", _view_data_files(), build)

def _load_view_data():
    """Load everything the four main views share.

    Returns:
        ``(template_kwargs, None)`` on success (see _build_common_kwargs).
        ``(None, (response, status_code))`` on failure — routes can do
        ``if err: return err`` to short-circuit immediately.
    """
    try:
        return view_data(), None
    except Exception:
        app.logger.exception("Could not load the study data")
        return None, error_page(500)


def _build_common_kwargs(data, explanations, sidebar_panels, abstracts, titles):
    """Build the template kwargs shared by all four main views.

    Centralising these here means adding a new global config key only requires
    a change in one place instead of four.
    """
    return dict(
        data=data,
        data_json=json.dumps(data),
        sidebar_panels=sidebar_panels,
        explanations=json.dumps(explanations),
        explanations_raw=explanations,
        abstracts=json.dumps(abstracts),
        titles=json.dumps(titles),
        parenthical_columns=json.dumps(PARENTHICAL_COLUMNS),
        filter_categories=json.dumps(filter_categories(data)),
        start_categories=START_CATEGORY_FILTERS,
        performance_metrics_mapping=json.dumps(get_performance_metrics_mapping()),
        device_model_column=json.dumps(DEVICE_MODEL_COLUMN),
        device_model_options=json.dumps(DEVICE_MODEL_OPTIONS),
        other_threshold_columns=json.dumps(OTHER_THRESHOLD_COLUMNS),
        other_threshold_rare_values=json.dumps(OTHER_THRESHOLD_RARE_VALUES),
        token_search_columns=json.dumps(TOKEN_SEARCH_COLUMNS),
        token_search_options=json.dumps(TOKEN_SEARCH_OPTIONS),
        special_orders=json.dumps(SPECIAL_ORDERS),
        # Columns the Similarity and Timeline Views do not offer for colouring the nodes
        excluded_categories=json.dumps(_colour_excluded_categories()),
        study_logger=STUDY_LOGGER,
    )


def _colour_excluded_categories():
    """Columns the Similarity and Timeline Views must not offer for colouring
    and sorting the nodes."""
    return (EXCLUDED_SIDEBAR_CATEGORIES
            + [c for c in METADATA_SIDEBAR_CATEGORIES if c not in COLOURABLE_METADATA_CATEGORIES]
            + ["Year"])


@app.get("/export_bibtex")
def export_bibtex():
    """Download BibTeX for the studies named in the ``ids`` query parameter
    (comma-separated), or for the whole collection when it is absent. An empty
    ``ids`` (no study selected) gives an empty file, not the whole collection.
    """
    _, bibtex_path, _ = bibtex_metadata.paths_from_config(CONFIG_PATH)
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
            match = BIBTEX_ENTRY.match(selected[0])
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


@app.get("/")
def home():
    view_kwargs, err = _load_view_data()
    if err:
        return err

    # Map allowlisted success codes to user-visible messages
    _success_codes = {
        'study_submitted': 'Study submitted successfully!',
        'mistake_reported': 'Mistake report submitted successfully!',
    }
    success_message = _success_codes.get(request.args.get('success'))

    return render_template(
        "table-view.html",
        current_view="tableView",
        success_message=success_message,
        **view_kwargs,
    )

@app.get("/bar-chart")
def bar_chart():
    view_kwargs, err = _load_view_data()
    if err:
        return err

    return render_template("bar-chart.html", current_view="chartView", **view_kwargs)

@app.get("/similarity")
def similarity():
    view_kwargs, err = _load_view_data()
    if err:
        return err

    try:
        similarity_data = load_similarity_json()
    except Exception:
        app.logger.exception("Could not load the similarity matrices")
        return error_page(500)

    return render_template(
        "similarity.html",
        current_view="similarityView",
        similarity_data=similarity_data,
        **view_kwargs,
    )

@app.get("/timeline")
def timeline():
    view_kwargs, err = _load_view_data()
    if err:
        return err

    links = load_links_json()

    return render_template(
        "timeline.html",
        current_view="timeView",
        citation_matrix=links["citation"],
        coauthor_matrix=links["coauthor"],
        **view_kwargs,
    )

@app.get('/add_study')
def add_study():
    try:
        # Ensure global config variables (DEVICE_MODEL_COLUMN, PERFORMANCE_METRICS_COLUMNS, etc.)
        # are populated before building the form.  These are set as a side-effect of load_data(),
        # which is normally called by the main view routes.  If a worker receives /add_study
        # as its very first request, the globals would still hold their module-level defaults
        # (empty string / empty list), causing wrong field types in the rendered form.
        view_data()

        # The annotated columns only: the BibTeX ones come from the study's entry
        database_path, _, _ = bibtex_metadata.paths_from_config(CONFIG_PATH)
        df = pd.read_csv(database_path, dtype=str, keep_default_na=False)

        # Search-box columns, the device model and the performance metrics are typed in
        text_field_cols = set(TOKEN_SEARCH_COLUMNS) | {DEVICE_MODEL_COLUMN} | set(PERFORMANCE_METRICS_COLUMNS)
        
        # Extract categories and their options for the form
        form_categories = {}
        
        # Identify panel categories from column names
        panels = {}
        for col in df.columns:
            if '_PANEL_' in col:
                panel_name = col.split('_PANEL_')[0]
                if panel_name not in panels:
                    panels[panel_name] = []
                panels[panel_name].append(col)
            # BibTeX-derived columns (Pages, Venue, ...) come from the study's
            # BibTeX entry, not from the submitter
            elif col not in ['ID', 'Main Author'] + bibtex_metadata.DERIVED_COLUMNS:
                # Add general columns not in panels
                if 'General' not in panels:
                    panels['General'] = []
                panels['General'].append(col)
        
        # Process each panel to extract unique values
        for panel, columns in panels.items():
            panel_options = {}
            
            for col in columns:
                # Get the display name (remove panel prefix if exists)
                if '_PANEL_' in col:
                    display_name = col.split('_PANEL_')[1]
                else:
                    display_name = col
                
                # The slider columns are numbers
                if col in SLIDER_CATEGORIES:
                    numbers = pd.to_numeric(df[col], errors='coerce').dropna()
                    panel_options[col] = {
                        'type': 'numeric',
                        'name': display_name,
                        'min': int(numbers.min()),
                        'max': int(numbers.max())
                    }
                    continue

                if col in text_field_cols:
                    panel_options[col] = {
                        'type': 'text',
                        'name': display_name,
                        'options': []
                    }
                    continue
                
                # Extract unique values from the column
                unique_values = []
                for cell in df[col]:
                    # Handle comma-separated values; N/A is what an unanswered field means
                    if cell.strip() not in ('', 'N/A'):
                        for value in cell.split(','):
                            clean_value = value.strip()
                            
                            # For specific fields, remove parenthetical content
                            if col in PARENTHICAL_COLUMNS and '(' in clean_value:
                                base_value = clean_value.split('(')[0].strip()
                                if base_value and base_value not in unique_values:
                                    unique_values.append(base_value)
                            # For other fields, keep parenthetical content
                            elif clean_value and clean_value not in unique_values:
                                unique_values.append(clean_value)
                
                # Use custom_sort instead of default sorting
                unique_values = custom_sort(unique_values)
                
                # Determine field type and properties
                field_type = 'checkbox' if len(unique_values) > 1 else 'text'
                
                # Set up the basic field properties
                field_data = {
                    'type': field_type,
                    'name': display_name,
                    'options': unique_values
                }
                
                # For participant count fields, add a flag to include N input
                if col in PARENTHICAL_COLUMNS:
                    field_data['needs_participant_count'] = True
                
                panel_options[col] = field_data
            
            if panel_options:  # Only add non-empty panels
                form_categories[panel] = panel_options

        
        return render_template('add_study.html', form_categories=form_categories)
        
    except Exception:
        app.logger.exception("Could not build the Add Study form")
        return error_page(500)
    
@app.route('/submit_study', methods=['POST'])
def submit_study():
    try:
        # Honeypot: hidden from real users; bots that fill it are silently rejected
        if request.form.get('website', ''):
            return redirect(url_for('home', success='study_submitted'))

        # Get form data from request - use getlist for potential multiple values
        form_data = request.form
        
        # Process the form data to handle multiple selections
        processed_data = {}
        
        # Field names in the order of the form (skipping framework internals and the honeypot)
        field_names = [key for key in dict.fromkeys(form_data.keys()) if key not in ('csrf_token', 'website')]
        
        # Then process each field, using getlist to capture multiple values if present
        for field in field_names:
            values = request.form.getlist(field)
            if len(values) > 1:  # If multiple values were selected
                processed_data[field] = values
            else:
                processed_data[field] = values[0] if values else ""
        
        # Format email body with better organization
        body = "📚 NEW STUDY SUBMISSION TO EARXPLORE 📚\n"
        body += "=" * 50 + "\n\n"
        
        # Basic information section (most important fields first)
        body += "BASIC INFORMATION:\n"
        body += "-" * 20 + "\n"
        for field in ['title', 'authors', 'venue', 'year', 'link']:
            if field in processed_data:
                body += f"{field.capitalize()}: {processed_data[field]}\n"
        body += "\n"
        
        # Abstract section (if present)
        if 'abstract' in processed_data:
            body += "ABSTRACT:\n"
            body += "-" * 20 + "\n"
            body += f"{processed_data.get('abstract')}\n\n"
        
        # Group other fields by their prefixes (based on panel structure)
        panels = {}
        for key in processed_data:
            # Skip already processed fields
            if key in ['title', 'authors', 'venue', 'year', 'link', 'abstract']:
                continue
            
            # Skip empty fields
            if not processed_data[key]:
                continue
                
            # Determine panel for organization
            if "_PANEL_" in key:
                panel = key.split("_PANEL_")[0]
            elif key == 'submitterEmail' or key == 'additionalInfo' or key.endswith('_other'):
                panel = "Submission Info"
            else:
                panel = "General"
                
            if panel not in panels:
                panels[panel] = []
            panels[panel].append(key)
        
        # Known panels in a fixed order; a panel added to data.csv later is listed after
        # them instead of being dropped, and the submitter's details always come last
        panel_order = ["General", "Interaction", "Device", "Sensing", "Applications",
                       "Study", "Motivations"]
        panel_order += [p for p in panels if p not in panel_order and p != "Submission Info"]
        panel_order.append("Submission Info")
        
        # Add each panel's fields in a consistent order
        for panel in panel_order:
            if panel not in panels:
                continue  # Skip panels that weren't submitted
                
            body += f"{panel.upper()}:\n"
            body += "-" * 20 + "\n"
            
            for field in panels[panel]:
                # Skip "other" fields as they're handled with their main fields
                if field.endswith('_other'):
                    continue
                    
                # Format the display name nicely
                if "_PANEL_" in field:
                    display_name = field.split("_PANEL_")[1]
                else:
                    display_name = field
                    
                display_name = display_name.replace("_", " ").title()
                
                # Format the value based on whether it's a list or single value
                value = processed_data.get(field)
                
                # Every field gets its own paragraph/section for clarity
                body += f"{display_name}:"
                
                # Handle special formatting for values
                if isinstance(value, list):
                    # Check if there's an "other" field to include
                    other_field = f"{field}_other"
                    if other_field in processed_data and processed_data[other_field]:
                        value.append(processed_data[other_field])
                    
                    # For multiple values, display each on its own line with proper indentation
                    body += "\n"  # Start list on a new line
                    for item in value:
                        body += f"  • {item}\n"
                else:
                    # For single values, display with a space after the field name
                    body += f" {value}\n"
                
                # Add an empty line between fields for better readability
                body += "\n"
            
            # Remove extra line break at the end of the panel section
            body = body.rstrip("\n") + "\n\n"
        
        # Create and send the email
        recipients = os.getenv("RECIPIENTS")
        if not recipients:
            app.logger.error("RECIPIENTS is not set; cannot send the study submission")
            return error_page(503, *FORM_ERROR, back=True)
        msg = EmailMessage(
            subject=f"earXplore: New Study - {processed_data.get('title', 'Untitled')}",
            to=[recipients],
            body=body
        )
        msg.send()

        app.logger.info("Study submission sent")
        return redirect(url_for('home', success='study_submitted'))

    except Exception:
        app.logger.exception("Could not send the study submission")
        return error_page(500, *FORM_ERROR, back=True)

@app.route('/submit_mistake', methods=['POST'])
def submit_mistake():
    try:
        # Honeypot: hidden from real users; bots that fill it are silently rejected
        if request.form.get('website', ''):
            return redirect(url_for('home', success='mistake_reported'))

        # Get form data from request
        mistake_data = request.form
        
        # Format email body
        body = "A mistake report has been submitted to earXplore:\n\n"
        body += f"Study ID/Title: {mistake_data.get('studyId', 'Not specified')}\n\n"
        body += f"Description: {mistake_data.get('description', 'No description provided')}\n\n"
        body += f"Reporter Email: {mistake_data.get('email', 'No email provided')}"

        recipients = os.getenv("RECIPIENTS")
        if not recipients:
            app.logger.error("RECIPIENTS is not set; cannot send the mistake report")
            return error_page(503, *FORM_ERROR, back=True)
        
        # Create and send the email
        msg = EmailMessage(
            subject="earXplore: Mistake Report",
            body=body,
            to=[recipients],
        )
        msg.send()

        app.logger.info("Mistake report sent")
        return redirect(url_for('home', success='mistake_reported'))

    except Exception:
        app.logger.exception("Could not send the mistake report")
        return error_page(500, *FORM_ERROR, back=True)
    
CHAT_UNAVAILABLE = "Sorry, EarBot is not available at the moment. Please try again later."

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
    kit_api_key = os.getenv("LLM_API_KEY")

    if not llm_url or not kit_api_key:
        app.logger.error("LLM_API_URL or LLM_API_KEY is not set; EarBot is unavailable")
        return jsonify({"ok": False, "response": CHAT_UNAVAILABLE}), 200

    headers = {
        "Authorization": f"Bearer {kit_api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        # change to respective model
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
