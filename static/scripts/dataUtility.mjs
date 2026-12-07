/**
 * The data passed from the backend formated as an array of objects.
 * 
 * @constant
 * @type {Array}
 */
const data = $("body").data("data");

/**
 * The categories for which parenthises should be removed when filtering.
 * 
 * @constant
 * @type {Array}
 */
const parenthicalCategories = $("body").data("parenthical-categories");

const filterCategories = $("body").data("filter-categories");
// The info icon that opens a study, used in the tables
const infoCirclePath = $("body").data("info-circle-path");

const performanceMetricsMapping = $("body").data("performance-metrics-mapping") || {};
const PERFORMANCE_SLIDER_KEY = "Accuracy/F1-Score of Interaction Detection";

// Flat set of all actual performance metric column names
const performanceColumns = new Set(
  Object.values(performanceMetricsMapping).flatMap(evalMap => Object.values(evalMap))
);

/**
 * Given a numeric performance value, returns its bucket label (e.g. "96-100", "91-95").
 * Bucket size is 5. The topmost bucket is "96-100".
 *
 * @param {number} value - Numeric accuracy / F1-score (0-100).
 * @returns {string} Bucket label.
 */
function getPerformanceBucket(value) {
  const bucketTop = Math.ceil(value / 5) * 5;  // e.g. 97 -> 100, 95 -> 95
  const bucketBot = bucketTop - 4;             // e.g. 100 -> 96, 95 -> 91
  return `${bucketBot}-${bucketTop}`;
}

/**
 * The column name for the gesture count (Number of Selected Gestures).
 * Used to apply bucket labelling in bar charts and color-by dropdowns.
 */
const GESTURE_COUNT_COL = "Interaction_PANEL_Number of Selected Gestures";

/**
 * Fixed ordered bucket labels for the gesture count column.
 * Low → high, N/A last.
 */
const GESTURE_BUCKET_ORDER = ["0", "1", "2-3", "4-6", "7-10", "11-20", "21-50", "51-100", ">100", "N/A"];

/**
 * Maps a raw gesture count value to its bucket label.
 *
 * Buckets: 0, 1, 2-3, 4-6, 7-10, 11-20, 21-50, 51-100, >100, N/A.
 *
 * @param {number|string} value - Raw numeric gesture count.
 * @returns {string} Bucket label.
 */
function getGestureBucket(value) {
  const n = parseInt(value, 10);
  if (isNaN(n)) return "N/A";
  if (n === 0) return "0";
  if (n === 1) return "1";
  if (n <= 3) return "2-3";
  if (n <= 6) return "4-6";
  if (n <= 10) return "7-10";
  if (n <= 20) return "11-20";
  if (n <= 50) return "21-50";
  if (n <= 100) return "51-100";
  return ">100";
}

// Device model filter – column name and option keywords read directly from the
// body data attributes rendered by the server, available at module load time.
//
// NOTE: jQuery's .data() only auto-JSON-parses values starting with '{' or '['.
// The device-model-column value is a JSON *string* (starts with '"'), so .data()
// returns it with the surrounding quote characters still attached.  We therefore
// read both attributes via .attr() and call JSON.parse() ourselves.
const _dmCol = (() => {
  const raw = $("body").attr("data-device-model-column");
  if (!raw) return "";
  try { return JSON.parse(raw); } catch (e) { return raw; }
})();
const _dmOptions = (() => {
  const raw = $("body").attr("data-device-model-options");
  if (!raw) return [];
  try { return JSON.parse(raw); } catch (e) { return []; }
})();
const _dmKeywords = Array.isArray(_dmOptions)
  ? _dmOptions.filter(o => o !== "Other" && o !== "N/A")
  : [];

// Other-threshold columns and their rare values (values of at most two studies)
// These are passed from the server as body data attributes.
const _otCols = (() => {
  const raw = $("body").attr("data-other-threshold-columns");
  if (!raw) return new Set();
  try { return new Set(JSON.parse(raw)); } catch (e) { return new Set(); }
})();

const _otRareValues = (() => {
  const raw = $("body").attr("data-other-threshold-rare-values");
  if (!raw) return {};
  try {
    const obj = JSON.parse(raw);
    const result = {};
    for (const [col, vals] of Object.entries(obj)) {
      result[col] = new Set(vals);
    }
    return result;
  } catch (e) { return {}; }
})();

// Token-search columns – filtering is opt-in; an empty token list means "show all"
const _tokenSearchCols = (() => {
  const raw = $("body").attr("data-token-search-columns");
  if (!raw) return new Set();
  try { return new Set(JSON.parse(raw)); } catch (e) { return new Set(); }
})();

// Sliders with unbounded upper end: when the slider handle is at data-max, values above that
// threshold are also included (e.g. "25+" gesture slider captures everything ≥25).
const _unboundedMaxThresholds = (() => {
  const map = {};
  $(".range-slider[data-unbounded-max='true']").each(function () {
    const col = $(this).data("col");
    const max = parseFloat($(this).data("max"));
    if (col && !isNaN(max)) map[col] = max;
  });
  return map;
})();

/**
 * The abstracts for the studies passed from the backend.
 * 
 * @constant
 * @type {Array}
 */
const abstracts = $("body").data("abstracts");

/**
 * The titles for the studies passed from the backend.
 *
 * @constant
 * @type {Array}
 */
const titles = $("body").data("titles");

// Title and Abstract search is free text: a token matches when it appears anywhere in
// the text, ignoring case and accents. Abstracts are not part of `data`, so both are
// looked up by ID: { column: Map(ID -> normalized text) }.
const normalizeText = s => s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
const _freeTextByCol = Object.fromEntries(
  [["Abstract", abstracts], ["Title", titles]].map(([col, entries]) => [
    col,
    new Map((entries || []).map(elem => [elem["ID"], normalizeText(String(elem[col] || ""))])),
  ])
);


/**
 * Escapes a string for safe insertion into HTML.
 * Prevents XSS when inserting data-derived values into innerHTML / jQuery .html().
 *
 * @param {*} value - Any value; will be cast to string.
 * @returns {string} HTML-escaped string.
 */
function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

/**
 * Sort position of qualitative values (e.g. 'Yes' < 'Partly' < 'No', 'Other'
 * before 'N/A'); unlisted values get 0 and sort alphabetically. Comes from
 * SPECIAL_ORDERS in app.py, so the charts and legends match the sidebar.
 *
 * @constant
 * @type {Object.<string, number>}
 */
const specialOrders = $("body").data("special-orders") || {};

const defaultColors = ['#d1615d', '#5778a4', '#6a9f58', '#e49444', '#85b6b2', '#e7ca60', '#a87c9f', '#f1a2a9', '#967662', '#b8b0ac'];
const brighterColors = defaultColors.map(color => d3.color(color).brighter(0.7).hex());
const darkerColors = defaultColors.map(color => d3.color(color).darker(0.7).hex());
/**
 * An array containing a combined set of colors from the default, brighter, and darker color palettes.
 * 
 * @constant
 * @type {string[]}
 * @see defaultColors
 * @see brighterColors
 * @see darkerColors
 */
const colorPalette = [...defaultColors, ...brighterColors, ...darkerColors];


/**
 * The default color used in the application, represented as a hexadecimal string.
 * This value is derived from the RGB color "rgb(184, 148, 145)" using D3's color utility.
 * 
 * @constant
 * @type {string}
 */
const defaultColor = d3.color("rgb(184, 148, 145)").hex();

/**
 * Updates the filters in the session storage to the provided filters object.
 * @param {Object} filters 
 */
function updateFilters(filters) {
  window.sessionStorage.setItem("filters", JSON.stringify(filters));
}

// Expected type of each part of the filter state
const FILTER_STATE_SHAPE = {
  valueFilters: "array",
  exclusiveFilters: "array",
  categoryFilters: "array",
  rangeFilters: "object",
  tokenFilters: "object",
};

/**
 * Reads the filter state from sessionStorage. Use this instead of reading the
 * storage directly.
 *
 * Returns {} when there is no state or it cannot be parsed, and leaves out any
 * part of the wrong type, so a corrupt entry cannot stop the page. A missing
 * part means "first visit": base.mjs and filter.mjs then fill in the defaults
 * (all checkboxes checked, full slider ranges, the start columns), which is why
 * this function does not fill in empty values itself.
 *
 * @returns {Object} {valueFilters, rangeFilters, exclusiveFilters, tokenFilters, categoryFilters}, each optional.
 */
function getFilters() {
  let filters;
  try {
    filters = JSON.parse(window.sessionStorage.getItem("filters"));
  } catch {
    return {};
  }
  if (!filters || typeof filters !== "object" || Array.isArray(filters)) return {};
  for (const [key, type] of Object.entries(FILTER_STATE_SHAPE)) {
    if (!(key in filters)) continue;
    const value = filters[key];
    const ok = type === "array"
      ? Array.isArray(value)
      : value !== null && typeof value === "object" && !Array.isArray(value);
    if (!ok) delete filters[key];
  }
  return filters;
}

/**
 * Converts all occurrences of the "€" character in the given HTML ID to spaces.
 *
 * @param {string} htmlID - The HTML ID string to convert.
 * @returns {string} The converted string with "€" replaced by spaces.
 */
function convertToID(htmlID) {
  return htmlID.replaceAll("€", " ");
}

/*
 * This section capsulates the utility functions for parsing and retrieving data.
 */

/**
 * Retrieves a data entry from the {@link data} by its ID.
 * If a category is specified, returns the value of that category for the found entry.
 * If no category is specified, returns the entire entry object.
 *
 * @param {string|number} id - The ID of the data entry to retrieve.
 * @param {string} [category] - Optional. The category/property to retrieve from the entry.
 * @returns {Object|any} The found data entry object, or the value of the specified category, or undefined if not found.
 */
function getDataEntry(id, category) {
  return category == undefined ?
    data.find(item => item["ID"].toString() === id.toString()) :
    data.find(item => item["ID"].toString() === id.toString())[category];
}

/**
 * Cleans a comma-separated data string based on the provided category.
 * - Splits the data string into individual values.
 * - If the category is in {@link parenthicalCategories}, removes any text after '(' in each value.
 * - Trims whitespace from each value.
 *
 * @param {string} category - The category used to determine if parenthetical cleaning is needed.
 * @param {string} dataString - The comma-separated string of data values to clean.
 * @returns {string[]} An array of cleaned data values.
 */
function cleanDataString(category, dataString) {
  // Split the data string by commas to get individual values
  let dataValues = dataString.split(",");

  // Remove parentheses for parenthical categories
  if (parenthicalCategories.includes(category)) {
    dataValues = dataValues.map(value => value.split("(")[0]);
  }

  // Remove whitespace from the values
  dataValues = dataValues.map(value => value.trim());

  return dataValues;
}

/**
 * Filters the global {@link data} array based on the provided categories and filter criteria.
 * Each data entry must match at least one value for each category to be included in the result.
 * For range filters, the data value must fall within the specified range.
 *
 * Uses {@link getActiveFilters} to retrieve active filters for each category.
 *
 * @param {string[]} allCategories - Array of category names to filter by.
 * @param {Object} filters - Object containing filter criteria, including value and range filters.
 * @returns {Object[]} Filtered array of data entries matching the filter criteria.
 */
function filterData(filters) {
  // Each data entry has to match at least one value for each category to be included in the filtered data
  const activeData = data.filter(dataItem => {
    // Each regular category has to be checked
    const passesRegularFilters = filterCategories.every(category => {
      // Token-search columns are opt-in and handled separately below; skip here
      if (_tokenSearchCols.has(category)) return true;

      const filterValues = getActiveFilters(category, filters);

      // For range filters, we need to check if the data falls within the specified range
      if (filters.rangeFilters && Object.keys(filters.rangeFilters).includes(category)) {
        const lo = parseFloat(filterValues[0]);
        const hi = parseFloat(filterValues[1]);
        // Missing values (e.g. no page count) only show while the slider spans its full range
        if (typeof dataItem[category] !== "number") {
          const sliderEl = $(`.range-slider[data-col="${category}"]`);
          return lo <= parseFloat(sliderEl.data("min")) && hi >= parseFloat(sliderEl.data("max"));
        }
        const threshold = _unboundedMaxThresholds[category];
        // When the slider is at its max on an unbounded-max slider, include all values above too
        const upperOk = (threshold !== undefined && hi >= threshold)
          ? true
          : dataItem[category] <= hi;
        return dataItem[category] >= lo && upperOk;
      }

      // Every other category is a value filter
      const dataValues = cleanDataString(category, dataItem[category].toString());

      // If there are no active filters for the category, we can skip the check
      if (filterValues.length === 0) {
        return false;
      }

      // Other-threshold columns: map rare values → "Other" label, then apply inclusive/exclusive match
      if (_otCols.has(category)) {
        const rareSet = _otRareValues[category];
        if (!rareSet) return false;
        const parts = dataItem[category].toString().split(",").map(s => s.trim());
        const labels = parts.filter(p => p !== "").map(part => rareSet.has(part) ? "Other" : part);
        if (labels.length === 0) return false;
        if (filters.exclusiveFilters.includes(category)) {
          return labels.every(label => filterValues.includes(label));
        }
        return labels.some(label => filterValues.includes(label));
      }

      // If the category is in the exclusive filters, all values must be active
      if (filters.exclusiveFilters.includes(category)) {
        return dataValues.every(dataValue => filterValues.includes(dataValue));
      }

      // Device model column: split cell by comma, trim each part, apply keyword/substring matching.
      // A part matches a selected option when:
      //   - option is "N/A"    → part must equal "N/A" (or empty)
      //   - option is "Other"  → part does not contain any known brand keyword
      //   - otherwise          → part contains the option string (case-insensitive)
      // A row passes if ANY (part, option) pair matches.
      //
      // IMPORTANT: restrict filterValues to only the configured keyword options.
      // sessionStorage may contain stale exact device names from a previous version
      // of the filter (when Device Model was a regular checklist).  Those stale
      // values act as accidental substring matches and must be ignored here.
      if (_dmCol && category === _dmCol) {
        const dmFilterValues = filterValues.filter(v => _dmOptions.includes(v));


        if (dmFilterValues.length === 0) return false;
        const parts = dataItem[category].toString().split(",").map(s => s.trim());
        return parts.some(part => {
          const isNA = part === "" || part === "N/A";
          if (isNA) return dmFilterValues.includes("N/A");
          const lower = part.toLowerCase();
          return dmFilterValues.some(opt => {
            if (opt === "N/A")    return false;  // only matched above
            if (opt === "Other")  return !_dmKeywords.some(kw => lower.includes(kw.toLowerCase()));
            return lower.includes(opt.toLowerCase());
          });
        });
      }

      // At least one value in the data must match one of the active filters for the category
      return dataValues.some(dataValue => filterValues.includes(dataValue));
    });

    if (!passesRegularFilters) return false;

    // Token-search filter: opt-in (empty token list = all rows pass)
    const tokenFilters = filters.tokenFilters || {};
    for (const [col, tokens] of Object.entries(tokenFilters)) {
      if (!tokens || tokens.length === 0) continue;
      if (_freeTextByCol[col]) {
        const text = _freeTextByCol[col].get(dataItem["ID"]) || "";
        if (!tokens.some(token => text.includes(normalizeText(token)))) return false;
        continue;
      }
      const raw = dataItem[col];
      if (raw === undefined || raw === null) return false;
      // Case-insensitive: the BibTeX keywords mix "Acoustic Sensing" and "acoustic sensing"
      const cellValues = raw.toString().split(",").map(s => s.trim().toLowerCase());
      if (!tokens.some(token => cellValues.includes(token.toLowerCase()))) return false;
    }

    // Additionally check the performance metrics slider when it is present in rangeFilters
    if (filters.rangeFilters && filters.rangeFilters[PERFORMANCE_SLIDER_KEY] !== undefined) {
      return passesPerformanceFilter(dataItem, filters);
    }

    return true;
  });

  return activeData;
}

/**
 * Checks whether a data item passes the performance metrics range filter.
 * Reads the slider range and the selected metric/evaluation type checkboxes,
 * resolves the actual column names via performanceMetricsMapping, parses
 * numeric values from strings like "97 (N=2)", and returns true if ANY
 * resolved column has a value within the selected range.
 * When the slider is at its full default range all items pass.
 * When metric type or evaluation type selections are empty all types are used.
 *
 * @param {Object} dataItem - A single data entry.
 * @param {Object} filters - The current filters object.
 * @returns {boolean} Whether the data item passes the performance metrics filter.
 */
function passesPerformanceFilter(dataItem, filters) {
  // Determine which metric types and evaluation types are selected.
  // Empty selection means none are selected → nothing passes (return false).
  const selectedMetricTypes = getActiveFilters("Performance_Metric_Type", filters);
  const selectedEvalTypes = getActiveFilters("Performance_Evaluation_Type", filters);
  if (selectedMetricTypes.length === 0 || selectedEvalTypes.length === 0) return false;

  // Build the list of actual column names to check based on selected types
  const columnsToCheck = [];
  for (const [metricType, evalMap] of Object.entries(performanceMetricsMapping)) {
    if (selectedMetricTypes.includes(metricType)) {
      for (const [evalType, colName] of Object.entries(evalMap)) {
        if (selectedEvalTypes.includes(evalType)) {
          columnsToCheck.push(colName);
        }
      }
    }
  }
  if (columnsToCheck.length === 0) return false;

  // Check whether this item has any non-N/A value in the selected columns
  const hasAnyValue = columnsToCheck.some(col => {
    const rawVal = dataItem[col];
    return rawVal && rawVal !== "N/A" && rawVal !== "";
  });

  // If all selected columns are N/A, include/exclude based on the N/A checkbox
  if (!hasAnyValue) {
    return getActiveFilters("Performance_NA_Include", filters).includes("Include N/A");
  }

  // At least one value exists – check the slider range
  const range = filters.rangeFilters[PERFORMANCE_SLIDER_KEY];
  const lo = parseFloat(range[0]);
  const hi = parseFloat(range[1]);
  const sliderEl = $(`.range-slider[data-col="${PERFORMANCE_SLIDER_KEY}"]`);
  const sliderMin = parseFloat(sliderEl.data("min"));
  const sliderMax = parseFloat(sliderEl.data("max"));

  // If slider is at full default range, any item with at least one value passes
  if (lo <= sliderMin && hi >= sliderMax) return true;

  // Otherwise require at least one selected column's value to be within [lo, hi]
  return columnsToCheck.some(col => {
    const rawVal = dataItem[col];
    if (!rawVal || rawVal === "N/A" || rawVal === "") return false;
    const numVal = parseFloat(rawVal.toString().split("(")[0].trim());
    if (isNaN(numVal)) return false;
    return numVal >= lo && numVal <= hi;
  });
}

/**
 * Retrieves the active filters for a given category from the provided filters object.
 *
 * Depending on the category, this function handles value filters, range filters, and special cases for "Gesture" and "Keywords".
 * - For range filters, it returns the min and max values from {@link filters.rangeFilters}.
 * - For other categories, it extracts values from {@link filters.valueFilters} that match the given category.
 *
 * @param {string} category - The filter category to retrieve active filters for.
 * @param {Object} filters - The filters object containing {@link filters.valueFilters} and {@link filters.rangeFilters}.
 * @returns {Array} An array of active filter values for the specified category.
 */
function getActiveFilters(category, filters) {
  // Return empty array if filters haven't been initialized yet
  if (!filters || !filters.valueFilters || !filters.rangeFilters) {
    return [];
  }
  
  const valueFilters = filters.valueFilters;
  const rangeFilters = filters.rangeFilters;

  // create an array to hold the active filters
  const activeFilters = [];

  // For range filters add the min and max values to the active filters
  if (Object.keys(rangeFilters).includes(category)) {
    return rangeFilters[category];
  }

  // For every other category: populate the active filters with the value filters
  valueFilters.forEach(filter => {
    const [value, valueCategory] = filter.split("--");
    if (category === valueCategory) {
      activeFilters.push(value);
    }
  });

  return activeFilters;
}

/**
 * Maps a raw device model cell value (possibly comma-separated) to an array of
 * keyword-based display labels (e.g. "OpenEarable", "AirPods", "Other", "N/A").
 * Uses the same substring-matching logic as the sidebar filter and bar chart.
 *
 * @param {string} rawCellValue - The raw cell value from the device model column.
 * @returns {string[]} An array of matched keyword labels (deduplicated).
 */
function getDeviceModelLabels(rawCellValue) {
  const parts = rawCellValue.split(",").map(s => s.trim());
  const labels = new Set();
  for (const part of parts) {
    if (part === "" || part === "N/A") { labels.add("N/A"); continue; }
    const lower = part.toLowerCase();
    let matched = false;
    for (const kw of _dmKeywords) {
      if (lower.includes(kw.toLowerCase())) { labels.add(kw); matched = true; }
    }
    if (!matched) labels.add("Other");
  }
  return Array.from(labels);
}

/**
 * Maps a raw comma-separated cell value for an "other-threshold" column to display labels.
 * Values of at most two studies are mapped to "Other".
 *
 * @param {string} category - The column name (must be in _otCols).
 * @param {string} rawCellValue - The raw cell value from the data.
 * @returns {string[]} Array of display labels.
 */
function getOtherGroupedLabels(category, rawCellValue) {
  const rareSet = _otRareValues[category];
  if (!rareSet) return cleanDataString(category, rawCellValue);
  const parts = rawCellValue.split(",").map(s => s.trim());
  const labels = new Set();
  for (const part of parts) {
    if (part === "") continue;
    labels.add(rareSet.has(part) ? "Other" : part);
  }
  if (labels.size === 0) labels.add("N/A");
  return Array.from(labels);
}

/**
 * Sorts an array of nodes based on a specified category, returning the sorted nodes and a color scale function.
 * 
 * This function uses {@link getDataEntry} to extract category values for each node and {@link createColorScale} to generate a color scale for the unique values.
 * Nodes are sorted by the number of category values, then by the order of their values in the color scale, and finally by their IDs.
 * 
 * @param {Array<string>} nodes - The array of node IDs to sort.
 * @param {string} category - The category by which to sort the nodes.
 * @returns {{sortedNodes: Array<string>, colorScale: function}} An object containing the sorted nodes and a color scale function for the category values.
 */
function sortNodesByCategory(nodes, category) {
  if (!category) {
    return {sortedNodes: nodes, colorScale: function(value) {return defaultColor}}; // No category selected, return original nodes and a default color function
  }

  const isPerf = performanceColumns.has(category);
  const isDm = _dmCol && category === _dmCol;
  const isGesture = category === GESTURE_COUNT_COL;

  // Get the unique values for the selected category
  const uniqueValues = new Set();
  const valueMap = {};
  nodes.forEach(node => {
    valueMap[node] = [];

    if (isDm) {
      // For device model: map raw cell to keyword labels (OpenEarable, eSense, etc.)
      const labels = getDeviceModelLabels(getDataEntry(node, category).toString());
      labels.forEach(label => {
        valueMap[node].push(label);
        uniqueValues.add(label);
      });
    } else if (_otCols.has(category)) {
      // For other-threshold columns: map rare values to "Other" label
      const labels = getOtherGroupedLabels(category, getDataEntry(node, category).toString());
      labels.forEach(label => {
        valueMap[node].push(label);
        uniqueValues.add(label);
      });
    } else if (isGesture) {
      // For gesture count: map raw value to ordered bucket label
      const bucket = getGestureBucket(getDataEntry(node, category));
      valueMap[node].push(bucket);
      uniqueValues.add(bucket);
    } else {
      // Get the values for the selected category from the data matching the node ID, category is defined at this point
      const rawValues = cleanDataString(category, getDataEntry(node, category).toString());
      rawValues.forEach(value => {
        // For performance columns, map the raw numeric string to a bucket label
        const displayVal = isPerf ? (() => {
          const num = parseFloat(value);
          return isNaN(num) ? "N/A" : getPerformanceBucket(num);
        })() : value;
        valueMap[node].push(displayVal);
        uniqueValues.add(displayVal);
      });
    }
  });

  // Create a color scale – for device model use _dmOptions order for consistency with the bar chart
  let colorScale;
  if (isDm) {
    const presentOptions = _dmOptions.filter(opt => uniqueValues.has(opt));
    colorScale = d3.scaleOrdinal()
      .domain(presentOptions)
      .range(colorPalette);
  } else if (_otCols.has(category)) {
    // For other-threshold columns: sort alphabetically, "Other" second-to-last, "N/A" last
    const sortedVals = [...uniqueValues].filter(v => v !== "Other" && v !== "N/A").sort((a, b) => a.toLowerCase().localeCompare(b.toLowerCase()));
    if (uniqueValues.has("Other")) sortedVals.push("Other");
    if (uniqueValues.has("N/A")) sortedVals.push("N/A");
    colorScale = d3.scaleOrdinal().domain(sortedVals).range(colorPalette);
  } else if (isGesture) {
    // For gesture count: use fixed bucket order (low → high, N/A last)
    const sortedVals = GESTURE_BUCKET_ORDER.filter(b => uniqueValues.has(b));
    colorScale = d3.scaleOrdinal().domain(sortedVals).range(colorPalette);
  } else {
    colorScale = createColorScale(uniqueValues);
  }

  // Sorts nodes by:
  // 1. Number of values (ascending)
  // 2. First value's position in legend
  // 3. Second value's position in legend (if any)
  // Etc.
  const sortedNodes = nodes.sort((a, b) => {
    const valuesA = valueMap[a];
    const valuesB = valueMap[b];
    
    // First sort by number of values
    if (valuesA.length !== valuesB.length) {
      return valuesA.length - valuesB.length;
    }
    
    // Sort by values in order
    for (let i = 0; i < Math.min(valuesA.length, valuesB.length); i++) {
      const indexA = colorPalette.indexOf(colorScale(valuesA[i]));
      const indexB = colorPalette.indexOf(colorScale(valuesB[i]));
      
      if (indexA !== indexB) {
          return indexA - indexB;
      }
    }
    
    // Default to ID sort if everything else is equal
    return a.localeCompare(b);
  });

  return {sortedNodes, colorScale};
}

/*
 * This section capsulates the utility functions for a D3-based data visualization.
 */

/**
 * Creates a D3 ordinal color scale for a given category and its unique values.
 * The function sorts the unique values based on custom logic, including {@link specialOrders}
 * for certain categorical values and numeric sorting for specific categories.
 * 
 * @param {string} category - The name of the category for which the color scale is created.
 * @param {Iterable<string>} uniqueValues - An iterable of unique values within the category.
 * @returns {d3.ScaleOrdinal<string, string>} A D3 ordinal scale mapping each unique value to a color.
 */
function createColorScale(uniqueValues) {
  // Convert to an array
  const items =  Array.from(uniqueValues);
  
  // Sort the items based on the entries
  items.sort((a, b) => {
    // Check if every item can be parsed as a number
    if (items.every(item => !isNaN(item))) {
        // Parse as numbers for numeric comparison
        return Number(a) - Number(b);
    }

    // Detect performance bucket labels (e.g. "96-100", "1-5") – sort by lower bound descending, N/A last
    const bucketRe = /^(\d+)-(\d+)$/;
    const aIsNA = a === "N/A", bIsNA = b === "N/A";
    const aMatch = bucketRe.exec(a), bMatch = bucketRe.exec(b);
    if (aMatch || bMatch || aIsNA || bIsNA) {
      if (aIsNA) return 1;
      if (bIsNA) return -1;
      if (aMatch && bMatch) return parseInt(aMatch[1]) - parseInt(bMatch[1]); // ascending: low → high
    }
    const orderA = specialOrders[a] || 0;
    const orderB = specialOrders[b] || 0;
    
    // First sort by special order
    if (orderA !== orderB) {
        return orderA - orderB;
    }
    
    // Then sort alphabetically
    return a.toLowerCase().localeCompare(b.toLowerCase());
  });

  // Create a scale for the colors based on the number of unique values
  const colorScale = d3.scaleOrdinal()
    .domain(items)
    .range(colorPalette);

  return colorScale;
};

/*
 * This section is about showing modals based on the data.
 */

/**
 * Displays a modal with detailed information about a study based on the provided study ID.
 * The modal is included in the base template, which is extended by every page.
 *
 * This function retrieves the study data entry, populates the modal with relevant information
 * (including panel-specific fields, keywords, and abstract), sets the study link, and shows the modal.
 *
 * @param {string|number} studyID - The unique identifier of the study to display information for.
 */
function showStudyModal(studyID) {
  // Set the modal parameter
  window.sessionStorage.setItem("modalID", studyID);
  window.sessionStorage.setItem("similarityThreshold", 1);

  // Find the data entry for the given ID
  const entry = getDataEntry(studyID.toString());

  // Set the header text of the modal
  $("#study-info-header").text(`Paper Info (ID: ${studyID})`);
  const infoHTML = [];

  // Add Study Summary to the infoHTML
  infoHTML.push(`
    <h5 class="study-info-panel-header">Study Summary</h5>
    <strong>Title</strong>: ${escapeHtml(titles.find(elem => elem["ID"] === entry["ID"])["Title"] || "N/A")}<br />
    <strong>Main Author</strong>: ${escapeHtml(entry["Main Author"] || "N/A")}<br />
    <strong>Authors</strong>: ${escapeHtml(entry["Authors"] || "N/A")}<br />
    <strong>Abstract</strong>: ${escapeHtml(abstracts.find(elem => elem["ID"] === entry["ID"])["Abstract"] || "N/A")}<br />
    <strong>Keywords</strong>: ${escapeHtml(entry["Keywords"] || "N/A")}
  `)

  // All the selections here are present because the modal is rendered in the base template which every page extends
  $(".panel").each((index, panel) => {
      // Skip the "Metadata" panel — its fields (Title, Main Author, Authors, Keywords) are
      // already covered by the Study Summary section above.
      if ($(panel).data("panel-value") === "Metadata") {
        return;
      }

      const heading = $(panel).find("h3")[0].innerText;

      const filters = $(panel).find(".filter-group").map((index, filter) => $(filter).data("col")).get()
        .filter(col => col !== undefined);

      const filtersHTML = filters
        .map(filter => `<strong>${escapeHtml(filter.split("_").pop())}</strong>: ${escapeHtml(entry[filter] || "N/A")}`)
        .join("<br />");

      const panelHTML = `<h5 class="study-info-panel-header">${heading}</h5>` + filtersHTML;
      
      infoHTML.push(panelHTML);
  });

  $(`#study-info-modal-body`).html(infoHTML.join("<br />"));

  // Add link to the study in the modal body
  $("#study-link-btn").attr("href", entry["Study Link"]);

  // Point the BibTeX button at this one study — the response is served as an
  // attachment, so the link downloads instead of navigating
  $("#study-bibtex-btn").attr(
    "href",
    `/export_bibtex?ids=${encodeURIComponent(studyID)}`
  );

  // Show the modal
  $(`#study-info-modal`).modal("show");
}

/**
 * Download rows as a CSV file. The header uses the short column names (the part
 * after the last underscore) and is written even when there are no rows.
 *
 * @param {Array<Object>} rows Data rows to export.
 * @param {string} filename Name of the downloaded file.
 */
function downloadCsv(rows, filename) {
  // Quote every field, so values containing commas, quotes or newlines survive
  const escapeField = (v) => `"${String(v).replace(/"/g, '""')}"`;
  const header = Object.keys(data[0]).map((column) => escapeField(column.split("_").pop())).join(",");
  const body = rows.map((row) => Object.values(row).map(escapeField).join(","));
  const blob = new Blob([[header, ...body].join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);

  // A temporary link starts the download
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.style.visibility = "hidden";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

/**
 * Wire the download buttons of filter.html (selection or full dataset, as .csv
 * or .bib). Called by the views that show them, the Tabular and Graphical View.
 */
function initDownloadButtons() {
  const selection = () => filterData(getFilters());
  $("#downloadFilteredCsv").on("click", () => downloadCsv(selection(), "filtered_data.csv"));
  $("#downloadFullCsv").on("click", () => downloadCsv(data, "full_data.csv"));
  $("#downloadFilteredBibtex").on("click", () => downloadBibtex(selection()));
  $("#downloadFullBibtex").on("click", () => downloadBibtex());
}

/**
 * Download the BibTeX entries for the given rows, or the whole collection when
 * called without arguments.
 *
 * The .bib file lives on the server, so this only hands it the IDs — unlike the
 * CSV export, which the browser can assemble from the data it already has. The
 * response carries Content-Disposition: attachment, so setting location starts
 * the download without navigating away.
 *
 * @param {Array<Object>} [rows] Data rows to export; omit for the full dataset.
 */
function downloadBibtex(rows) {
  const query = rows
    ? `?ids=${encodeURIComponent(rows.map((row) => row["ID"]).join(","))}`
    : "";
  window.location.href = `/export_bibtex${query}`;
}

/**
 * Makes an already-rendered table's headers click-to-sort, by reordering the
 * table's existing <tr> nodes.
 *
 * Appending a node that is already in the document *moves* it, so the rows are
 * never rebuilt: anything living on a cell survives a sort untouched — the
 * info-circle images, their data-id, and the delegated click handlers bound
 * further up on the container.
 *
 * Headers with no text (the info-icon and alignment columns) are skipped, and a
 * table with fewer than two body rows is left alone — that covers the
 * single-row "Selected Study" tables and the "No connected studies" message.
 *
 * Sort state lives in this closure, so it resets whenever a modal re-renders
 * its table. Sorting is applied per column rather than per comparison, which
 * keeps the comparator a total order; the sort is stable, so ties keep the
 * order the table was rendered in (sorting the similarity table by Location
 * leaves each location's studies in similarity order).
 *
 * A <td> can carry data-sort-value to sort by something other than its text.
 * Mirrors the comparison in showTableData() in tableView.mjs.
 *
 * @param {jQuery} $table The rendered <table> to make sortable.
 */
function makeTableSortable($table) {
  const $tbody = $table.children("tbody");
  if ($tbody.children("tr").length < 2) return;

  const $headers = $table.find("thead th");
  let sortIndex = null;
  let order = 1;

  $headers.each(function (index) {
    if (!$(this).text().trim()) return; // info-icon and alignment columns
    $(this)
      .addClass("sortable")
      .attr("data-sort-col", index)
      .append(`<span class="sort-arrows">▲▼</span>`);
  });

  // Bound on the table, not on the container: every modal open injects a fresh
  // table, so the old node and this handler are discarded together. Binding on
  // the (persistent) container would stack a handler per open instead.
  $table.on("click", "thead th.sortable", function () {
    const index = Number($(this).attr("data-sort-col"));
    order = sortIndex === index ? -order : 1;
    sortIndex = index;

    // Read each row's key once, before sorting, rather than inside the comparator
    const keyedRows = $tbody
      .children("tr")
      .get()
      .map((row) => {
        const $cell = $(row).children().eq(index);
        const override = $cell.attr("data-sort-value");
        return {
          row,
          key: (override !== undefined ? override : $cell.text()).trim(),
        };
      });

    // Decide numeric vs text once per column, so a column mixing numbers with
    // "N/A" cannot produce inconsistent comparisons
    const isNumeric = keyedRows.every((r) => r.key !== "" && !isNaN(r.key));
    keyedRows.sort((a, b) =>
      isNumeric
        ? (a.key - b.key) * order
        : a.key.localeCompare(b.key) * order
    );
    $tbody.append(keyedRows.map((r) => r.row));

    $headers.find(".sort-arrows").removeClass("active").html("▲▼");
    $(this)
      .find(".sort-arrows")
      .addClass("active")
      .html(order === 1 ? "▲&nbsp;&nbsp;&nbsp;" : "▼&nbsp;&nbsp;&nbsp;");
  });
}

// The columns of the study tables in the pop-ups, after the info icon
const STUDY_TABLE_COLUMNS = ["ID", "Main Author", "Year", "Location", "Input Body Part", "Gesture"];

/**
 * HTML of a table of studies as the pop-ups of the Graphical, Similarity and
 * Timeline Views show it: an info icon that opens the study (each view handles
 * its click), then the STUDY_TABLE_COLUMNS of each entry.
 *
 * @param {Array<Object>} entries Data rows, in the order to show them.
 * @param {Object} [options]
 * @param {Object} [options.lastColumn] An extra last column, {header, cell(entry, index)},
 *   where cell returns the whole <td> as raw HTML, so escape data in it. A table with a
 *   last column gets fixed column widths (base.css), so the Selected Study table, given
 *   an empty last column, lines up with the network table below it.
 * @param {string} [options.className] Extra classes for the <table>.
 * @returns {string} The table in a .table-responsive wrapper.
 */
function studyTableHTML(entries, { lastColumn = null, className = "" } = {}) {
  const headers = ["", ...STUDY_TABLE_COLUMNS, ...(lastColumn ? [lastColumn.header] : [])];
  const rows = entries.map((entry, index) => {
    const id = escapeHtml(entry["ID"]);
    const cells = STUDY_TABLE_COLUMNS.map((column) => `<td>${escapeHtml(entry[column])}</td>`).join("");
    return `<tr><td><img class="info-circle" role="button" tabindex="0" src="${infoCirclePath}" alt="Details of study ${id}" title="Details of study ${id}" data-id="${id}"></td>${cells}${lastColumn ? lastColumn.cell(entry, index) : ""}</tr>`;
  });
  const classes = ["table", "table-striped", "study-table", lastColumn ? "with-last-column" : "", className].filter(Boolean).join(" ");
  return `
    <div class="table-responsive">
      <table class="${classes}">
        <thead><tr>${headers.map((header) => `<th>${escapeHtml(header)}</th>`).join("")}</tr></thead>
        <tbody>${rows.join("")}</tbody>
      </table>
    </div>`;
}

export  {data, initDownloadButtons, makeTableSortable, studyTableHTML, infoCirclePath, defaultColor, getDeviceModelLabels, getOtherGroupedLabels, updateFilters, getFilters, convertToID, filterData, getDataEntry, showStudyModal, sortNodesByCategory, cleanDataString, specialOrders, defaultColors, performanceColumns, getPerformanceBucket, _dmCol, _dmOptions, _dmKeywords, _otCols, _otRareValues, _tokenSearchCols, escapeHtml, GESTURE_COUNT_COL, GESTURE_BUCKET_ORDER, getGestureBucket};