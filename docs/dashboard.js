let allPublications = [];
let currentSort = { field: "citation_count", ascending: false };
let citationChart = null;
let selectedDois = new Set();
let authorFilter = "";
let keywordFilter = "";

const activeFilters = {
  instruments: new Set(),
  disciplines: new Set(),
  types: new Set(),
  launch_period: new Set(),
};

// Toggle to re-enable the publication-count line on the chart.
const SHOW_PUBLICATION_COUNT_LINE = false;

// --- helpers ---

function getFirstAuthorLastName(pub) {
  if (!pub.authors || pub.authors.length === 0) return "";
  return pub.authors[0].split(",")[0].trim();
}

function getFieldAsArray(pub, fieldName) {
  const value = pub[fieldName];
  if (Array.isArray(value)) return value;
  if (value) return [value];
  return [];
}

function computeHIndex(citationCounts) {
  const sorted = citationCounts.slice().sort((a, b) => b - a);
  let h = 0;
  for (let i = 0; i < sorted.length; i++) {
    if (sorted[i] >= i + 1) {
      h = i + 1;
    } else {
      break;
    }
  }
  return h;
}

// --- sorting ---

function sortPublications(pubs, field, ascending) {
  const sorted = pubs.slice().sort((a, b) => {
    let valA, valB;
    if (field === "first_author") {
      valA = getFirstAuthorLastName(a).toLowerCase();
      valB = getFirstAuthorLastName(b).toLowerCase();
    } else {
      valA = a[field];
      valB = b[field];
    }

    if (typeof valA === "string") {
      return ascending ? valA.localeCompare(valB) : valB.localeCompare(valA);
    } else {
      return ascending ? valA - valB : valB - valA;
    }
  });
  return sorted;
}

// --- filtering ---

function pubMatchesCategoryFilter(pub, fieldName, selectedSet) {
  if (selectedSet.size === 0) return true;
  const pubValues = getFieldAsArray(pub, fieldName);
  for (const value of selectedSet) {
    if (pubValues.includes(value)) return true;
  }
  return false;
}

function pubMatchesAuthorFilter(pub, authorQuery) {
  if (!authorQuery) return true;
  const query = authorQuery.toLowerCase();
  return (pub.authors || []).some(a => a.toLowerCase().includes(query));
}

function pubMatchesKeywordFilter(pub, keywordQuery) {
  if (!keywordQuery) return true;
  const query = keywordQuery.toLowerCase();

  const authorsText = (pub.authors || []).join(" ").toLowerCase();
  const titleText = (pub.title || "").toLowerCase();
  const abstractText = (pub.abstract || "").toLowerCase();

  return authorsText.includes(query) ||
         titleText.includes(query) ||
         abstractText.includes(query);
}

function applyFilters(pubs) {
  return pubs.filter(pub =>
    pubMatchesCategoryFilter(pub, "instruments", activeFilters.instruments) &&
    pubMatchesCategoryFilter(pub, "disciplines", activeFilters.disciplines) &&
    pubMatchesCategoryFilter(pub, "types", activeFilters.types) &&
    pubMatchesCategoryFilter(pub, "launch_period", activeFilters.launch_period) &&
    pubMatchesAuthorFilter(pub, authorFilter) &&
    pubMatchesKeywordFilter(pub, keywordFilter)
  );
}

// --- table rendering ---

function renderTable(pubs) {
  const tbody = document.getElementById("pub-table-body");
  tbody.innerHTML = "";

  pubs.forEach(pub => {
    const row = document.createElement("tr");

    const checkCell = document.createElement("td");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = selectedDois.has(pub.doi);
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) {
        selectedDois.add(pub.doi);
      } else {
        selectedDois.delete(pub.doi);
      }
      updateSelectionCount();
    });
    checkCell.appendChild(checkbox);
    row.appendChild(checkCell);

    const citCell = document.createElement("td");
    citCell.textContent = pub.citation_count;
    row.appendChild(citCell);

    const yearCell = document.createElement("td");
    yearCell.textContent = pub.year;
    row.appendChild(yearCell);

    const authorCell = document.createElement("td");
    authorCell.textContent = getFirstAuthorLastName(pub) +
      (pub.authors.length > 1 ? " et al." : "");
    row.appendChild(authorCell);

    const titleCell = document.createElement("td");
    const titleLink = document.createElement("a");
    titleLink.href = pub.url;
    titleLink.target = "_blank";
    titleLink.textContent = pub.title;
    titleCell.appendChild(titleLink);
    row.appendChild(titleCell);

    const journalCell = document.createElement("td");
    journalCell.textContent = pub.journal;
    row.appendChild(journalCell);

    tbody.appendChild(row);
  });

  updateSelectionCount();
}

function updateSelectionCount() {
  document.getElementById("selection-count").textContent =
    `${selectedDois.size} selected`;
}

// --- chart (includes total count and h-index in the title) ---

function buildYearlyAggregates(pubs) {
  if (pubs.length === 0) return { years: [], citationTotals: [], cumulativeCitations: [], pubCounts: [] };

  const minYear = Math.min(...pubs.map(p => p.year));
  const maxYear = Math.max(...pubs.map(p => p.year));

  const years = [];
  for (let y = minYear; y <= maxYear; y++) {
    years.push(y);
  }

  const citationTotals = years.map(year =>
    pubs.filter(p => p.year === year)
        .reduce((sum, p) => sum + p.citation_count, 0)
  );

  const cumulativeCitations = [];
  let runningTotal = 0;
  citationTotals.forEach(yearTotal => {
    runningTotal += yearTotal;
    cumulativeCitations.push(runningTotal);
  });

  const pubCounts = years.map(year =>
    pubs.filter(p => p.year === year).length
  );

  return { years, citationTotals, cumulativeCitations, pubCounts };
}

function updateChart(pubs) {
  const { years, cumulativeCitations, pubCounts } = buildYearlyAggregates(pubs);
  const hIndex = computeHIndex(pubs.map(p => p.citation_count));

  const datasets = [
    {
      type: "bar",
      label: "Cumulative citations",
      data: cumulativeCitations,
      backgroundColor: "rgba(42, 111, 219, 0.6)",
      yAxisID: "y-citations",
    },
  ];

  if (SHOW_PUBLICATION_COUNT_LINE) {
    datasets.push({
      type: "line",
      label: "Publications",
      data: pubCounts,
      borderColor: "rgba(219, 90, 42, 1)",
      backgroundColor: "rgba(219, 90, 42, 1)",
      yAxisID: "y-pubcount",
      tension: 0.2,
    });
  }

  const chartData = { labels: years, datasets: datasets };

  const scales = {
    "y-citations": {
      type: "linear",
      position: "left",
      beginAtZero: true,
      title: { display: true, text: "Cumulative citations" },
    },
  };

  if (SHOW_PUBLICATION_COUNT_LINE) {
    scales["y-pubcount"] = {
      type: "linear",
      position: "right",
      beginAtZero: true,
      title: { display: true, text: "Publications" },
      grid: { drawOnChartArea: false },
      ticks: { precision: 0 },
    };
  }

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      title: {
        display: true,
        text: `${pubs.length} publications | h-index: ${hIndex}`,
        font: { size: 14 },
      },
    },
    scales: scales,
  };

  if (citationChart) {
    citationChart.data = chartData;
    citationChart.options = chartOptions;
    citationChart.update();
  } else {
    const ctx = document.getElementById("citation-chart").getContext("2d");
    citationChart = new Chart(ctx, { data: chartData, options: chartOptions });
  }
}

// --- master refresh ---

function refreshDisplay() {
  const filtered = applyFilters(allPublications);
  const sorted = sortPublications(filtered, currentSort.field, currentSort.ascending);
  renderTable(sorted);
  updateChart(filtered);
}

// --- filter panel setup ---

function collectUniqueValues(pubs, fieldName) {
  const values = new Set();
  pubs.forEach(pub => getFieldAsArray(pub, fieldName).forEach(v => values.add(v)));
  return Array.from(values).sort();
}

function buildCategoryButtons(containerId, values, selectedSet) {
  const container = document.getElementById(containerId);
  container.innerHTML = "";

  values.forEach(value => {
    const button = document.createElement("button");
    button.className = "filter-button";
    button.textContent = value;
    button.addEventListener("click", () => {
      if (selectedSet.has(value)) {
        selectedSet.delete(value);
        button.classList.remove("active");
      } else {
        selectedSet.add(value);
        button.classList.add("active");
      }
      refreshDisplay();
    });
    container.appendChild(button);
  });
}

function setupAuthorFilter(pubs) {
  const datalist = document.getElementById("author-options");
  const uniqueAuthors = new Set();
  pubs.forEach(pub => (pub.authors || []).forEach(a => uniqueAuthors.add(a)));

  Array.from(uniqueAuthors).sort().forEach(author => {
    const option = document.createElement("option");
    option.value = author;
    datalist.appendChild(option);
  });

  const input = document.getElementById("author-search");
  input.addEventListener("input", () => {
    authorFilter = input.value.trim();
    refreshDisplay();
  });

  document.getElementById("author-clear").addEventListener("click", () => {
    input.value = "";
    authorFilter = "";
    refreshDisplay();
  });
}

function setupKeywordFilter() {
  const input = document.getElementById("keyword-search");
  input.addEventListener("input", () => {
    keywordFilter = input.value.trim();
    refreshDisplay();
  });

  document.getElementById("keyword-clear").addEventListener("click", () => {
    input.value = "";
    keywordFilter = "";
    refreshDisplay();
  });
}

function setupSortHeaders() {
  document.querySelectorAll("th[data-sort]").forEach(th => {
    th.addEventListener("click", () => {
      const field = th.getAttribute("data-sort");
      if (currentSort.field === field) {
        currentSort.ascending = !currentSort.ascending;
      } else {
        currentSort.field = field;
        currentSort.ascending = false;
      }
      refreshDisplay();
    });
  });
}

function setupClearAllFilters() {
  document.getElementById("clear-all-filters").addEventListener("click", () => {
    activeFilters.instruments.clear();
    activeFilters.disciplines.clear();
    activeFilters.types.clear();
    activeFilters.launch_period.clear();
    authorFilter = "";
    document.getElementById("author-search").value = "";
    keywordFilter = "";
    document.getElementById("keyword-search").value = "";
    document.querySelectorAll(".filter-button.active").forEach(btn =>
      btn.classList.remove("active")
    );
    refreshDisplay();
  });
}

function setupSelectAll() {
  const selectAllCheckbox = document.getElementById("select-all-checkbox");
  selectAllCheckbox.addEventListener("change", () => {
    const filtered = applyFilters(allPublications);
    if (selectAllCheckbox.checked) {
      filtered.forEach(pub => selectedDois.add(pub.doi));
    } else {
      filtered.forEach(pub => selectedDois.delete(pub.doi));
    }
    refreshDisplay();
  });
}

// --- export ---

function getSelectedPublications() {
  return allPublications.filter(pub => selectedDois.has(pub.doi));
}

function escapeBibtexValue(value) {
  if (!value) return "";
  return String(value).replace(/[{}]/g, "");
}

function buildBibtexEntry(pub) {
  const firstAuthorLast = getFirstAuthorLastName(pub) || "unknown";
  const citeKey = `${firstAuthorLast}${pub.year}`.replace(/\s+/g, "");
  const authorField = (pub.authors || []).join(" and ");

  return `@${pub.entrytype || "article"}{${citeKey},\n` +
    `  title = {${escapeBibtexValue(pub.title)}},\n` +
    `  author = {${escapeBibtexValue(authorField)}},\n` +
    `  year = {${pub.year}},\n` +
    `  journal = {${escapeBibtexValue(pub.journal)}},\n` +
    `  doi = {${pub.doi}},\n` +
    `  url = {${pub.url}}\n` +
    `}`;
}

function buildRisEntry(pub) {
  const lines = [];
  lines.push(`TY  - ${pub.entrytype === "article" ? "JOUR" : "CONF"}`);
  (pub.authors || []).forEach(author => lines.push(`AU  - ${author}`));
  lines.push(`TI  - ${pub.title}`);
  lines.push(`PY  - ${pub.year}`);
  lines.push(`JO  - ${pub.journal}`);
  lines.push(`DO  - ${pub.doi}`);
  lines.push(`UR  - ${pub.url}`);
  lines.push(`ER  - `);
  return lines.join("\n");
}

function formatAuthorsHarvard(authors) {
  const formatted = (authors || []).map(author => {
    const parts = author.split(",");
    const last = parts[0].trim();
    const firstNames = (parts[1] || "").trim();
    const initials = firstNames.split(/\s+/)
      .filter(n => n.length > 0)
      .map(n => n[0].toUpperCase() + ".")
      .join(" ");
    return initials ? `${last}, ${initials}` : last;
  });

  if (formatted.length === 0) return "";
  if (formatted.length === 1) return formatted[0];
  if (formatted.length <= 6) {
    return formatted.slice(0, -1).join(", ") + " and " + formatted[formatted.length - 1];
  }
  return formatted.slice(0, 6).join(", ") + " et al.";
}

function buildHarvardCitation(pub) {
  const authorStr = formatAuthorsHarvard(pub.authors);
  const doiUrl = pub.doi.startsWith("http") ? pub.doi : `https://doi.org/${pub.doi}`;
  return `${authorStr} (${pub.year}) '${pub.title}', ${pub.journal}. doi: ${doiUrl}`;
}

function downloadTextFile(filename, content) {
  const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

function setupExportButtons() {
  document.getElementById("export-bibtex").addEventListener("click", () => {
    const pubs = getSelectedPublications();
    if (pubs.length === 0) { alert("No publications selected."); return; }
    const content = pubs.map(buildBibtexEntry).join("\n\n");
    downloadTextFile("pace_publications.bib", content);
  });

  document.getElementById("export-ris").addEventListener("click", () => {
    const pubs = getSelectedPublications();
    if (pubs.length === 0) { alert("No publications selected."); return; }
    const content = pubs.map(buildRisEntry).join("\n\n");
    downloadTextFile("pace_publications.ris", content);
  });

  document.getElementById("export-citations").addEventListener("click", () => {
    const pubs = getSelectedPublications();
    if (pubs.length === 0) { alert("No publications selected."); return; }
    const sorted = pubs.slice().sort((a, b) =>
      formatAuthorsHarvard(a.authors).localeCompare(formatAuthorsHarvard(b.authors))
    );
    const content = sorted.map(buildHarvardCitation).join("\n\n");
    downloadTextFile("pace_citations.txt", content);
  });
}

// --- initial load ---


  fetch("data.json")
  .then(response => response.json())
  .then(data => {
    allPublications = data.publications;

    const formattedDate = (data.generated_date || "").replace(/-/g, "/");
    document.getElementById("last-updated").textContent =
      formattedDate ? `Last updated ${formattedDate}` : "";

    buildCategoryButtons("filter-instruments",
      collectUniqueValues(allPublications, "instruments"), activeFilters.instruments);
    buildCategoryButtons("filter-disciplines",
      collectUniqueValues(allPublications, "disciplines"), activeFilters.disciplines);
    buildCategoryButtons("filter-types",
      collectUniqueValues(allPublications, "types"), activeFilters.types);
    buildCategoryButtons("filter-launch",
      collectUniqueValues(allPublications, "launch_period"), activeFilters.launch_period);

    setupAuthorFilter(allPublications);
    setupKeywordFilter();
    setupSortHeaders();
    setupClearAllFilters();
    setupSelectAll();
    setupExportButtons();
    refreshDisplay();
  })
  .catch(err => {
    console.error("Failed to load data.json:", err);
    document.getElementById("pub-table-body").innerHTML =
      "<tr><td colspan='6'>Failed to load publication data.</td></tr>";
  });