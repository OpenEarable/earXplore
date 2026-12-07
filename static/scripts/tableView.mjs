import { data, showStudyModal, filterData, escapeHtml, downloadBibtex } from "./dataUtility.mjs";

$(document).ready(function () {
  const table = $("#table");
  // Build the column ordering from the toggle menu checkboxes, which reflect data[0].keys() order.
  // This includes ALL columns (including excluded sidebar ones like performance metrics),
  // so toggled-on columns always appear in the correct relative position.
  const categories = ["INFO", "ID"];
  $("#columnToggles .column-filter").each(function () {
    categories.push($(this).attr("id"));
  });
  categories.push("Study Link", "Authors");
  const infoCirclePath = table.data("info-circle-path");
  
  // The column the table is sorted by. categoryOrder below holds the direction
  // per column, but without remembering which column is active, every re-render
  // that is not a header click would fall back to the data's own order (Year, then ID).
  let activeSortCategory = window.sessionStorage.getItem("sortCategory") || null;

  let categoryOrder =
    JSON.parse(window.sessionStorage.getItem("sortByCategory")) || null;
  if (!categoryOrder) {
    categoryOrder = {};
    // Initialize categoryOrder with default values
    categories.forEach((category) => {
      categoryOrder[category] = "asc"; // Default sorting order is ascending
    });
    window.sessionStorage.setItem(
      "sortByCategory",
      JSON.stringify(categoryOrder)
    );
  }
  
  function showTableData(filters, sortCategory = activeSortCategory) {
    const activeData = filterData(filters);
    const categoryFilters = filters.categoryFilters.sort(
      (a, b) => categories.indexOf(a) - categories.indexOf(b)
    );
  
    // If a sort category is provided, use it to sort the active data
    if (sortCategory) {
      const order = categoryOrder[sortCategory] === "asc" ? 1 : -1;
      activeData.sort((a, b) => {
        const valA = a[sortCategory],
          valB = b[sortCategory];
        if (typeof valA === "number" && typeof valB === "number") {
          return (valA - valB) * order;
        }
        return String(valA).localeCompare(String(valB)) * order;
      });
    }
  
    // Clear the table before appending new data
    table.empty();
    $("#literature-info").hide();
    $("#missing-category-filters").hide();
    $("#missing-value-filters").hide();
  
    // If no categories are selected, show the missing category filters message
    if (activeData.length === 0) {
      $("#missing-value-filters").show();
      return;
    }
  
    // If there is only the info column selected, show the info message and return
    if (categoryFilters.length === 1 && categoryFilters[0] === "INFO") {
      $("#missing-category-filters").show();
      return;
    }
  
    // If other columns are selected, show the table and filter the columns based on the selected categories
    table.append(`
      <thead>
        <tr>
        ${categoryFilters
          .map((category) => {
            if (category === "INFO") {
              return "<th></th>";
            }
            const shortCategory = category.split("_").pop();
            const isActiveSorted = sortCategory === category;
            const sortDirection = isActiveSorted ? categoryOrder[category] : null;
            const arrowClass = isActiveSorted ? "active" : "";
  
            let arrowsHtml;
            if (isActiveSorted) {
              arrowsHtml =
                sortDirection === "asc"
                  ? `<span class="sort-arrows active">▲&nbsp;&nbsp;&nbsp;</span>`
                  : `<span class="sort-arrows active">▼&nbsp;&nbsp;&nbsp;</span>`;
            } else {
              arrowsHtml = `<span class="sort-arrows">▲▼</span>`;
            }
  
            const displayText =
              shortCategory.length > 30
                ? shortCategory.slice(0, 30) + "..."
                : shortCategory;
  
            return `<th data-category="${category}" class="left-cell sortable">${displayText}${arrowsHtml}</th>`;
          })
          .join("\n")}
        </tr>
      </thead>`);
  
    // Fill the table body with the active data
    const tbody = `
      <tbody>
        ${activeData
          .map((entry) => {
            return `
            <tr>
              ${categoryFilters
                .map((category) => {
                  const id = entry["ID"];
                  const link = entry["Study Link"];
  
                  if (category === "INFO") {
                    return `<td class="centered-cell"><img class="info-circle" src="${infoCirclePath}" alt="Information about this row" title="Information about the study with ID: ${escapeHtml(id)}" data-id="${escapeHtml(id)}"></td>`;
                  } else if (category === "Study Link") {
                    return `<td class="left-cell"><a href="${escapeHtml(link)}" target="_blank"><button class="btn-link">Link!</button></a></td>`;
                  } else {
                    return `<td class="left-cell">${escapeHtml(entry[category])}</td>`;
                  }
                })
                .join("\n")}
            </tr>
          `;
          })
          .join("\n")}
      </tbody>
    `;
  
    table.append(tbody);
    table.show();
    $("#literature-info").show();
  }
  
  function downloadCsv(data, filename) {
    // Properly quote CSV fields to handle values containing commas, quotes, or newlines
    const escapeField = (v) => `"${String(v).replace(/"/g, '""')}"`;

    // Convert data to CSV string
    const header =
      Object.keys(data[0])
        .map((column) => escapeField(column.split("_").pop()))
        .join(",") + "\n";
    const rows = data.map((row) => Object.values(row).map(escapeField).join(",")).join("\n");
    const csvContent = header + rows;
  
    // Create a Blob from the CSV string
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
  
    // Create a temporary link and trigger download
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.style.visibility = "hidden";
    document.body.appendChild(a);
    a.click();
  
    // Clean up
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }
  showTableData(JSON.parse(window.sessionStorage.getItem("filters")));

  // add event listener to each checkbox to filter the table
  $(".form-check-input").on("change", function () {
    const filters = JSON.parse(window.sessionStorage.getItem("filters"));
    showTableData(filters);
  });

  // Add event listener to each value filter to filter the table
  $(".value-filter").on("change", function () {
    const filters = JSON.parse(window.sessionStorage.getItem("filters"));
    showTableData(filters);
  });

  // Add event listener to exclusive filters button to filter the table
  $(".exclusive-filter").on("click", function () {
    const filters = JSON.parse(window.sessionStorage.getItem("filters"));
    showTableData(filters);
  });

  // Add event listener to each range slider to filter the table
  $(".range-slider").each(function () {
    this.noUiSlider.on("end", function () {
      const filters = JSON.parse(window.sessionStorage.getItem("filters"));
      showTableData(filters);
    });
  });

  // Add event listener to info circle to toggle the study modal
  $("#table").on("click", ".info-circle", function () {
    const id = $(this).data("id");
    showStudyModal(id);
  });

  // Use event delegation to handle clicks on sorting headers
  $("#table").on("click", ".sortable", function () {
    const sortCategory = $(this).data("category");
    const filters = JSON.parse(window.sessionStorage.getItem("filters"));

    // Toggle the sorting order
    categoryOrder[sortCategory] =
      categoryOrder[sortCategory] === "asc" ? "desc" : "asc";
    window.sessionStorage.setItem(
      "sortByCategory",
      JSON.stringify(categoryOrder)
    );

    // Remember the column so filter and column-toggle re-renders keep this order
    activeSortCategory = sortCategory;
    window.sessionStorage.setItem("sortCategory", sortCategory);

    // Show the table data with the new sorting order
    showTableData(filters, sortCategory);
  });

  // Add event listener to the download filtered dataset button
  $("#downloadFilteredCsv").on("click", function () {
    const filters = JSON.parse(window.sessionStorage.getItem("filters"));
    const activeData = filterData(filters);
    downloadCsv(activeData, "filtered_data.csv");
  });

  // Add event listener to the download full dataset button
  $("#downloadFullCsv").on("click", function () {
    downloadCsv(data, "full_data.csv");
  });

  // Add event listeners to the BibTeX download buttons
  $("#downloadFilteredBibtex").on("click", function () {
    const filters = JSON.parse(window.sessionStorage.getItem("filters"));
    downloadBibtex(filterData(filters));
  });

  $("#downloadFullBibtex").on("click", function () {
    downloadBibtex();
  });
});
