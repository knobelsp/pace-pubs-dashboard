let allPublications = [];
let currentSort = { field: "citation_count", ascending: false };
let citationChart = null;

const activeFilters = {
  instruments: new Set(),
  disciplines: new Set(),
  types: new Set(),
  launch_period: new Set(),
};
let authorFilter = "";

function getFirstAuthorLastName(pub) {
  if (!pub.authors || pub.authors.length === 0) return "";
  return pub.authors[0].split(",")[0].trim();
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

function getFieldAsArray(pub, fieldName) {
  const value = pub[fieldName];
  if (Array.isArray(value)) return value;
  if (value) return [value];
  return [];
}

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

function applyFilters(pubs) {
  return pubs.filter(pub =>
    pubMatchesCategoryFilter(pub, "instruments", activeFilters.instruments) &&
    pubMatchesCategoryFilter(pub, "disciplines", activeFilters.disciplines) &&
    pubMatchesCategoryFilter(pub, "types", activeFilters.types) &&
    pubMatchesCategoryFilter(pub, "launch_period", activeFilters.launch_period) &&
    pubMatchesAuthorFilter(pub, authorFilter)
  );
}

// --- rendering ---

function renderTable(pubs) {
  const tbody = document.getElementById("pub-table-body");
  tbody.innerHTML = "";

  pubs.forEach(pub => {
    const row = document.createElement("tr");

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
}

function updateSummaryStats(pubs) {
  document.getElementById("stat-total").textContent = pubs.length;
  const hIndex = computeHIndex(pubs.map(p => p.citation_count));
  document.getElementById("stat-hindex").textContent = hIndex;
}

function buildYearlyAggregates(pubs) {
  if (pubs.length === 0) return { years: [], citationTotals: [], pubCounts: [] };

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

  const pubCounts = years.map(year =>
    pubs.filter(p => p.year === year).length
  );

  return { years, citationTotals, pubCounts };
}

function updateChart(pubs) {
  const { years, citationTotals, pubCounts } = buildYearlyAggregates(pubs);

  const chartData = {
    labels: years,
    datasets: [
      {
        type: "bar",
        label: "Total citations",
        data: citationTotals,
        backgroundColor: "rgba(42, 111, 219, 0.6)",
        yAxisID: "y-citations",
      },
      {
        type: "line",
        label: "Publications",
        data: pubCounts,
        borderColor: "rgba(219, 90, 42, 1)",
        backgroundColor: "rgba(219, 90, 42, 1)",
        yAxisID: "y-pubcount",
        tension: 0.2,
      },
    ],
  };

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    scales: {
      "y-citations": {
        type: "linear",
        position: "left",
        beginAtZero: true,
        title: { display: true, text: "Total citations" },
      },
      "y-pubcount": {
        type: "linear",
        position: "right",
        beginAtZero: true,
        title: { display: true, text: "Publications" },
        grid: { drawOnChartArea: false },
        ticks: { precision: 0 },
      },
    },
  };

  if (citationChart) {
    citationChart.data = chartData;
    citationChart.options = chartOptions;
    citationChart.update();
  } else {
    const ctx = document.getElementById("citation-chart").getContext("2d");
    citationChart = new Chart(ctx, {
      data: chartData,
      options: chartOptions,
    });
  }
}

function refreshDisplay() {
  const filtered = applyFilters(allPublications);
  const sorted = sortPublications(filtered, currentSort.field, currentSort.ascending);
  renderTable(sorted);
  updateSummaryStats(filtered);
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
    document.querySelectorAll(".filter-button.active").forEach(btn =>
      btn.classList.remove("active")
    );
    refreshDisplay();
  });
}

// --- initial load ---

fetch("data.json")
  .then(response => response.json())
  .then(data => {
    allPublications = data.publications;

    buildCategoryButtons("filter-instruments",
      collectUniqueValues(allPublications, "instruments"), activeFilters.instruments);
    buildCategoryButtons("filter-disciplines",
      collectUniqueValues(allPublications, "disciplines"), activeFilters.disciplines);
    buildCategoryButtons("filter-types",
      collectUniqueValues(allPublications, "types"), activeFilters.types);
    buildCategoryButtons("filter-launch",
      collectUniqueValues(allPublications, "launch_period"), activeFilters.launch_period);

    setupAuthorFilter(allPublications);
    setupSortHeaders();
    setupClearAllFilters();
    refreshDisplay();
  })
  .catch(err => {
    console.error("Failed to load data.json:", err);
    document.getElementById("pub-table-body").innerHTML =
      "<tr><td colspan='5'>Failed to load publication data.</td></tr>";
  });