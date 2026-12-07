import {
  filterData,
  sortNodesByCategory,
  getDataEntry,
  showStudyModal,
  data,
  performanceColumns,
  makeTableSortable,
  getFilters,
  studyTableHTML,
} from "./dataUtility.mjs";
import {
  createLegend,
  drawNode,
  highlightNode,
  removeHighlighting,
} from "./d3DrawingUtility.mjs";


$(document).ready(function () {
  // Load data from the backend
  const coauthorMatrix = $("#timeline-graph-container").data("coauthor");
  const citationMatrix = $("#timeline-graph-container").data("citation");
  const filterCategories = $("body").data("filter-categories");
  const excludedCategories = $(".category-dropdown-container").data(
    "excluded-categories"
  );
  // Citing order
  const citingOrder = { Cites: 0, "Cited By": 1, Coauthor: 2 };
  
  // Populate the timeline dropdown using data[0] key order so performance
  // columns appear at their natural position (not always at the bottom).
  Object.keys(data[0]).forEach((category) => {
    const isPerf = performanceColumns.has(category);
    // Always exclude non-performance excluded categories; never exclude performance columns
    if (!isPerf && excludedCategories.includes(category)) return;
    if (!filterCategories.includes(category) && !isPerf) return;
    const shortCategory = category.split("_").pop();
    $("#timelineColorCategory").append(
      `<option value="${category}">${shortCategory}</option>`
    );
  });
  
  // Set the default value for the dropdown menu
  let colorCategory = window.sessionStorage.getItem("colorCategory") || "";
  $("#timelineColorCategory").val(colorCategory);
  
  // Set the shared authors option
  let showSharedAuthors =
    window.sessionStorage.getItem("showSharedAuthors") || "true";
  $("#timeline-toggle-shared-authors").prop(
    "checked",
    showSharedAuthors === "true"
  );
  
  // Set the current citation mode
  let citationMode = window.sessionStorage.getItem("citationMode") || "both";
  $(`#timeline-mode-${citationMode}`).prop("checked", true);

  // Set the centrality option — on by default, so node sizes show at a glance
  // how connected each study is
  let showCentrality =
    window.sessionStorage.getItem("showCentrality") || "true";
  $("#timeline-toggle-centrality").prop("checked", showCentrality === "true");
  
  function showNetworkModal(id) {
    // Get the data entry for the selected ID
    const entry = getDataEntry(id);
  
    // Get links which represent a citing relationship (the source cites the target)
    const citingLinks = d3
      .selectAll(".citing")
      .filter((d) => d.sourceID === id)
      .data();
  
    // Get links which represent a cited by relationship (the source is cited by the target)
    const citedByLinks = d3
      .selectAll(".cited-by")
      .filter((d) => d.sourceID === id)
      .data();
  
    // Get the links that represent a coauthor relationship
    const coauthorLinks = d3
      .selectAll(".coauthor")
      .filter((d) => d.sourceID === id)
      .data();
  
    // Combine target IDs that appear in more than one type of link
    const targetIDs = {};
    citingLinks.forEach((link) =>
      (targetIDs[link.targetID] = targetIDs[link.targetID] || []).push("Cites")
    );
    citedByLinks.forEach((link) =>
      (targetIDs[link.targetID] = targetIDs[link.targetID] || []).push("Cited By")
    );
    coauthorLinks.forEach((link) =>
      (targetIDs[link.targetID] = targetIDs[link.targetID] || []).push("Coauthor")
    );
    const orderedIDs = Object.keys(targetIDs).sort((a, b) => {
      if (targetIDs[a].length !== targetIDs[b].length) {
        return targetIDs[b].length - targetIDs[a].length; // Sort by number of connections
      }
      return citingOrder[targetIDs[a][0]] - citingOrder[targetIDs[b][0]]; // Sort by connection type priority
    });
  
    // The selected study, with an empty last column so it lines up with the network table
    const headerHTML = `
      <h5 class="mb-3">Selected Study</h5>
      ${studyTableHTML([entry], { lastColumn: { header: "", cell: () => "<td></td>" } })}
    `;

    let connectionsHTML;
    if (orderedIDs.length === 0) {
      connectionsHTML =
        "<h5>Study Network</h5><p>No connections found with the current filter settings.</p>";
    } else {
      connectionsHTML = `
        <h5 class="mb-3">Study Network</h5>
        ${studyTableHTML(
          orderedIDs.map((targetID) => getDataEntry(targetID)),
          {
            className: "network-table",
            lastColumn: {
              header: "Connection Type",
              cell: (entry, index) => {
                const types = targetIDs[orderedIDs[index]];
                // Sorts by the number of connection types first, then alphabetically
                const sortValue = `${types.length}|${types.map((type) => CONNECTION_TYPES[type].label).join(", ")}`;
                return `<td data-sort-value="${sortValue}">${types.map(formatConnectionType).join(", ")}</td>`;
              },
            },
          }
        )}
        <p>Total connections: ${
          citingLinks.length + citedByLinks.length + coauthorLinks.length
        }</p>
      `;
    }

    // Append the generated HTML to the modal and show it
    $("#timelineConnectionsContainer").html(headerHTML);
    $("#timelineConnectionsContainer").append(connectionsHTML);

    // Make the network table sortable — not the single-row Selected Study table
    makeTableSortable($("#timelineConnectionsContainer .network-table"));

    $("#timelineConnectionsModal").modal("show");
  }
  
  // How each connection type is shown in the connections pop-up
  const CONNECTION_TYPES = {
    Cites: { label: "Cites", className: "text-primary" },
    "Cited By": { label: "Cited By", className: "text-success" },
    Coauthor: { label: "Shared Authors", className: "text-secondary" },
  };

  function formatConnectionType(type) {
    const { label, className } = CONNECTION_TYPES[type];
    return `<span class='${className}'>${label}</span>`;
  }
  
  /*
   * Preparing the data for the timeline graph.
   * The graph will be rendered using the coauthor and citation matrices.
   */
  function generateTimelineData() {
    // Get the currently active nodes based on the selected category and filters
    const activeNodes = filterData(
      getFilters()
    ).map((item) => item["ID"].toString());
  
    // Order the nodes by the selected category
    const { sortedNodes, colorScale } = sortNodesByCategory(
      activeNodes,
      colorCategory
    );
  
    // Append the year to each node
    const nodes = sortedNodes.map((node) => {
      return {
        id: node,
        year: getDataEntry(node, "Year"),
      };
    });
  
    const years = {};
    nodes.forEach((node) => {
      if (!years[node.year]) {
        years[node.year] = [node.id];
      } else {
        years[node.year].push(node.id);
      }
    });
    const maxYears = Math.max(
      ...Object.keys(years).map((year) => years[year].length)
    );
  
    // Create links for co-authors and citations
    const links = { coauthorLinks: [], citingLinks: [], citedByLinks: [] };
    for (const node of sortedNodes) {
      for (const other of sortedNodes) {
        // Populate the links for co-authors
        if (coauthorMatrix[node]?.[other]) {
          links.coauthorLinks.push({
            sourceID: node,
            targetID: other,
          });
        }
  
        // Populate the links for citations
        if (citationMatrix[node]?.[other]) {
          links.citingLinks.push({
            sourceID: node,
            targetID: other,
          });
        }
  
        if (citationMatrix[other]?.[node]) {
          links.citedByLinks.push({
            sourceID: node,
            targetID: other,
          });
        }
      }
    }
  
    return {
      nodes,
      years,
      links,
      maxYears,
      colorScale,
    };
  }
  
  function drawTimelineGraph() {
    const headerHeight = $("header").outerHeight(true) || 0;
    const timelineControlsHeight = $(".timeline-controls").outerHeight(true) || 0;
    const visualizationWarningHeight =
      window.innerWidth <= 750
        ? $("#visualization-warning").outerHeight(true) || 0
        : 0;
  
    // Clear the previous graph
    $("#timeline-graph-container").empty();
    $("#timeline-graph-container").height(
      `min(1000px, calc(90vh - ${
        headerHeight + timelineControlsHeight + visualizationWarningHeight
      }px))`
    );
    $("#legend").empty();
  
    const { nodes, years, links, maxYears, colorScale } = generateTimelineData();
    const { coauthorLinks, citingLinks, citedByLinks } = links;
  
    // If there are no nodes, do not draw the graph
    if (nodes.length === 0) {
      $("#timeline-graph-container").append(
        "<p class='m-2 p-0'>No studies available for the selected sidebar filters. Please select some of the criteria from the sidebar at the right.</p>"
      );
      return;
    }
  
    // Set up layout dimensions for the graph
    let margin =
      window.innerWidth <= 750
        ? { top: 5, right: 20, bottom: 30, left: 20 }
        : { top: 20, right: 50, bottom: 20, left: 50 };
    const containerWidth = $("#timeline-graph-container").width();
    const innerWidth = containerWidth - margin.left - margin.right;
  
    // Base node radius
    const nodeRadius = Math.min(12, innerWidth / 100);

    // Which link sets the current settings put on screen. Hoisted so that the
    // centrality count here and the link drawing further down cannot drift
    // apart — node sizes have to match the lines actually drawn.
    const drawCoauthors = showSharedAuthors === "true";
    const drawCiting = citationMode === "both" || citationMode === "cites";
    const drawCitedBy = citationMode === "both" || citationMode === "cited-by";

    // Centrality: distinct connected studies per node. The link arrays hold
    // both directions of every connection, so one pass over the links leaving
    // each node gives the full count, and the Set collapses a pair joined by
    // both a citation and shared authorship into a single connection.
    const neighbours = new Map(nodes.map((node) => [node.id, new Set()]));
    [
      ...(drawCoauthors ? coauthorLinks : []),
      ...(drawCiting ? citingLinks : []),
      ...(drawCitedBy ? citedByLinks : []),
    ].forEach((link) => neighbours.get(link.sourceID)?.add(link.targetID));

    const degreeOf = (id) => neighbours.get(id)?.size ?? 0;
    const maxDegree = Math.max(0, ...nodes.map((node) => degreeOf(node.id)));

    // Square root rather than linear because the degree distribution is skewed:
    // linear would push most nodes below their current size, while sqrt keeps
    // the median study at roughly today's radius. Falls back to the uniform
    // radius when centrality is off, and when no link type is enabled at all
    // (shared authors off plus citation mode "none"), where every degree is 0
    // and a [0, 0] domain would be meaningless.
    const radiusScale =
      showCentrality === "true" && maxDegree > 0
        ? d3
            .scaleSqrt()
            .domain([0, maxDegree])
            .range([nodeRadius * 0.5, nodeRadius * 1.5])
        : () => nodeRadius;
    const radiusFor = (id) => radiusScale(degreeOf(id));
  
    // Calculate height based on max years count
    const height = $("#timeline-graph-container").height();
    const innerHeight = height - margin.top - margin.bottom;
    const axisHeight = innerHeight;

    // No room to draw, e.g. while the window is minimised; the next resize redraws
    if (innerWidth <= 0 || innerHeight <= 0) return;

    // get the current font size
    const responsiveFontSize = getComputedStyle(document.body)
      .getPropertyValue("--resp-font-ticks-bg")
      .trim();
  
    // Create the svg container for the timeline graph with responsive viewBox
    const svg = d3
      .select("#timeline-graph-container")
      .append("svg")
      .attr("width", containerWidth)
      .attr("height", height)
      .attr("viewBox", `${margin.left} ${margin.top} ${innerWidth} ${height}`)
      .attr("preserveAspectRatio", "xMidYMid meet");
  
    // Create an x scale for the years
    const xScale = d3
      .scalePoint()
      .domain(Object.keys(years).map(Number))
      .range([0, innerWidth]);
  
    // Create a y scale for the nodes
    const yScale = d3
      .scaleLinear()
      .domain([0, maxYears])
      .range([axisHeight - margin.bottom, 0]);
  
    // Append group element to svg for zooming
    const g = svg
      .append("g")
      .attr("transform", `translate (${margin.left}, ${margin.top})`);
  
    // Create an x axis for the years
    const xAxis = d3
      .axisBottom(xScale)
      .tickFormat(d3.format("d"))
      .tickSize(window.innerWidth <= 750 ? 0 : 5); // Set tickSize to 0 as we'll draw our own ticks
  
    // Draw just the x axis line
    g.append("g")
      .attr("class", "x-axis")
      .attr("transform", `translate(0, ${axisHeight})`)
      .call(xAxis)
      .call((g) => {
        // Keep only the domain line and remove default ticks when screen is small
        if (window.innerWidth <= 750) {
          g.select(".domain").attr("stroke", "#000");
          g.selectAll(".tick").remove();
  
          // Add custom alternating ticks
          const yearValues = Object.keys(years)
            .map(Number)
            .sort((a, b) => a - b);
  
          g.selectAll(".custom-tick")
            .data(yearValues)
            .join("g")
            .attr("class", "custom-tick")
            .attr("transform", (d) => `translate(${xScale(d)}, 0)`)
            .each(function (d, i) {
              const isAbove = i % 2 === 0; // Alternates based on index
              const tick = d3.select(this);
  
              const tickSize = 5;
              const textOffset = 8;
  
              // Add tick line
              tick
                .append("line")
                .attr("class", "tick-line")
                .attr("y1", 1)
                .attr("y2", isAbove ? -tickSize : tickSize);
  
              // Add year text
              tick
                .append("text")
                .attr("class", "tick-text")
                .attr("text-anchor", "middle")
                .attr("dy", isAbove ? -textOffset : textOffset + tickSize)
                .style("font-size", responsiveFontSize)
                .text(d);
            });
        }
      });
  
    // Create a link group for the links
    const linkGroup = g.append("g").attr("class", "links");
  
    // Create a node group for the nodes
    const nodeGroup = g.append("g").attr("class", "nodes");
  
    // Draw the nodes on the timeline
    nodeGroup
      .selectAll(".node")
      .data(nodes.map((node) => node.id))
      .join("g")
      .attr("class", "node")
      .attr("transform", (d) => {
        const year = nodes.find((node) => node.id === d).year;
        return `translate(${xScale(year)}, ${yScale(years[year].indexOf(d))})`;
      })
      // Recorded even when centrality is off, where it is simply nodeRadius, so
      // that the hover reset in removeHighlighting() has one code path
      .attr("data-radius", (d) => radiusFor(d))
      .each(function (d) {
        drawNode(
          d3.select(this),
          colorCategory,
          d3.arc().innerRadius(0).outerRadius(radiusFor(d)),
          colorScale
        );
      })
      .on("click", function (event, d) {
        showNetworkModal(d);
      })
      .on("mouseover", function (event, d) {
        // Show the tooltip next to the node
        nodeTooltip.style("visibility", "visible");
        nodeTooltip.style("left", `${event.pageX + 15}px`);
        nodeTooltip.style("top", `${event.pageY}px`);
  
        // Populate the tooltip with the node data
        const entry = getDataEntry(d);
        nodeTooltip.html(`
          <strong>Study ${entry["ID"]}</strong>
          <p>${entry["Main Author"]} (${entry["Year"]})</p>
          <p>Location: ${entry["Location"]}</p>
          `);
  
        // Highlight the node and its connections
        highlightNode(
          d,
          nodeRadius,
          citationMode === "cited-by" || citationMode === "cites"
        );
      })
      .on("mouseout", function (event, d) {
        // Hide the tooltip when the mouse leaves the node
        nodeTooltip.style("visibility", "hidden");
        removeHighlighting(nodeRadius);
      });
  
    const nodeTooltip = d3
      .select("#timeline-graph-container")
      .append("div")
      .attr("class", "node-tooltip")
      .style("visibility", "hidden");
  
    // Draw the links between the nodes
    if (drawCoauthors) {
      linkGroup
        .selectAll(".link .coauthor")
        .data(coauthorLinks)
        .join("path")
        .attr("class", "coauthor link")
        .attr("d", (d) => drawLink(d));
    }
  
    if (drawCiting) {
      linkGroup
        .selectAll(".link .citing")
        .data(citingLinks)
        .join("path")
        .attr("class", "citing link")
        .attr("d", (d) => drawLink(d));
    }
  
    if (drawCitedBy) {
      linkGroup
        .selectAll(".link .cited-by")
        .data(citedByLinks)
        .join("path")
        .attr("class", "cited-by link")
        .attr("d", (d) => drawLink(d));
    }
  
    function drawLink(d) {
      const sourceNode = nodes.find((node) => node.id === d.sourceID);
      const targetNode = nodes.find((node) => node.id === d.targetID);
      const sourceX = xScale(sourceNode.year);
      const targetX = xScale(targetNode.year);
      const sourceY = yScale(years[sourceNode.year].indexOf(sourceNode.id));
      const targetY = yScale(years[targetNode.year].indexOf(targetNode.id));
  
      if (sourceX === targetX) {
        // If the souce and target are in the same year, draw an arc
        const midY = (sourceY + targetY) / 2;
        return `M ${sourceX},${sourceY} Q ${Math.min(
          sourceX + xScale.step(),
          $("#timeline-graph-container").width() - margin.right / 2
        )},${midY} ${targetX},${targetY}`;
      } else {
        // For different years, create a bezier curve
        const dx = targetX - sourceX;
        const controlOffset = Math.min(Math.abs(dx) * 0.4, 100); // Limit control point offset
  
        // Calculate control points - higher curves for connections between distant years
        const controlX1 = sourceX + Math.sign(dx) * controlOffset;
        const controlY1 = sourceY - 40; // Curve upward
        const controlX2 = targetX - Math.sign(dx) * controlOffset;
        const controlY2 = targetY - 40; // Curve upward
  
        // If the source and target are in different years, draw a bezier curve
        return `M ${sourceX},${sourceY} C ${controlX1},${controlY1} ${controlX2},${controlY2} ${targetX},${targetY}`;
      }
    }
  
    // Add hover title to links
    linkGroup
      .selectAll(".citing")
      .append("title")
      .text((d) => `[${d.sourceID}] cites [${d.targetID}]`);
  
    linkGroup
      .selectAll(".cited-by")
      .append("title")
      .text((d) => `[${d.sourceID}] is cited by [${d.targetID}]`);
  
    linkGroup
      .selectAll(".coauthor")
      .append("title")
      .text((d) => `[${d.sourceID}] shares authors with [${d.targetID}]`);
  
    // Create a legend for the colors
    createLegend(
      nodes.map((node) => node.id),
      colorScale,
      colorCategory,
      $("#legend")
    );
  }
  drawTimelineGraph();

  $("#timeline-toggle-shared-authors").on("click", function () {
    showSharedAuthors = $(this).is(":checked").toString();
    window.sessionStorage.setItem("showSharedAuthors", showSharedAuthors);
    drawTimelineGraph();
  });

  $("#timeline-toggle-centrality").on("click", function () {
    showCentrality = $(this).is(":checked").toString();
    window.sessionStorage.setItem("showCentrality", showCentrality);
    drawTimelineGraph();
  });

  $("input[name='citation-mode']").on("click", function () {
    citationMode = $(this).val();
    window.sessionStorage.setItem("citationMode", citationMode);
    drawTimelineGraph();
  });

  // Set the coloring strategy to the session storage
  $("#timelineColorCategory").on("change", function () {
    colorCategory = $(this).val();
    window.sessionStorage.setItem("colorCategory", colorCategory);
    drawTimelineGraph();
  });

  window.addEventListener("resize", function () {
    drawTimelineGraph();
  });

  $(".value-filter").on("change", function () {
    drawTimelineGraph();
  });

  $(".exclusive-filter").on("click", function () {
    drawTimelineGraph();
  });

  $(".range-slider").each(function () {
    this.noUiSlider.on("end", function () {
      drawTimelineGraph();
    });
  });

  // An info icon in the connections pop-up opens the study on top of it
  $("#timelineConnectionsContainer").on("click", ".info-circle", function () {
    showStudyModal($(this).data("id"));
  });
});
