(() => {
  "use strict";

  const MAX_SUGGESTIONS = 8;
  const ACCENT = "#f4f4f5";
  const BOOKMARK_SVG =
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4h10a1 1 0 0 1 1 1v15l-6-4-6 4V5a1 1 0 0 1 1-1z"></path></svg>';

  const state = {
    symbol: "XU100.IS",
    universe: [],
    rows: [],
    watchlist: [],
    chart: null,
    loading: false,
    suggestionIndex: -1,
  };

  const el = {
    form: document.getElementById("forecast-form"),
    symbolSearch: document.getElementById("symbol-search"),
    symbolInput: document.getElementById("symbol-input"),
    suggestions: document.getElementById("symbol-suggestions"),
    activeBookmark: document.getElementById("active-bookmark"),
    activeBookmarkLabel: document.getElementById("active-bookmark-label"),
    syncButton: document.getElementById("sync-button"),
    formStatus: document.getElementById("form-status"),
    watchlistChips: document.getElementById("watchlist-chips"),
    watchlistCount: document.getElementById("watchlist-count"),
    stockFilter: document.getElementById("stock-filter"),
    stockList: document.getElementById("stock-list"),
    chartTitle: document.getElementById("chart-title"),
    chartEmpty: document.getElementById("chart-empty"),
    priceChart: document.getElementById("price-chart"),
    historyBody: document.getElementById("history-body"),
    kpiPrice: document.getElementById("kpi-price"),
    kpiPriceMeta: document.getElementById("kpi-price-meta"),
    kpiDirection: document.getElementById("kpi-direction"),
    kpiDirectionMeta: document.getElementById("kpi-direction-meta"),
    kpiConfidence: document.getElementById("kpi-confidence"),
    kpiConfidenceMeta: document.getElementById("kpi-confidence-meta"),
    kpiAccuracy: document.getElementById("kpi-accuracy"),
    kpiAccuracyMeta: document.getElementById("kpi-accuracy-meta"),
  };

  const priceFormatter = new Intl.NumberFormat("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
  });

  const dailyFormatter = new Intl.DateTimeFormat("en-GB", {
    year: "numeric",
    month: "short",
    day: "2-digit",
    timeZone: "UTC",
  });

  const axisFormatter = new Intl.DateTimeFormat("en-GB", {
    month: "short",
    day: "2-digit",
    timeZone: "UTC",
  });

  const dateTimeFormatter = new Intl.DateTimeFormat("en-GB", {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "UTC",
  });

  const isNumber = (value) =>
    value !== null && value !== undefined && !Number.isNaN(Number(value));

  const formatPrice = (value) => (isNumber(value) ? priceFormatter.format(Number(value)) : "—");

  const formatPercent = (value, digits = 1) =>
    isNumber(value) ? `${Number(value).toFixed(digits)}%` : "—";

  const formatPctOrDash = (value) =>
    isNumber(value) ? formatPercent(Number(value) * 100) : "—";

  const formatShortDate = (value) => {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "—" : dailyFormatter.format(date);
  };

  const formatDateTime = (value) => {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "—" : dateTimeFormatter.format(date);
  };

  const formatTarget = (value) => {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "—" : dailyFormatter.format(date);
  };

  const formatAxisLabel = (value) => {
    if (!value) return "";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "" : axisFormatter.format(date);
  };

  const setKpi = (node, text, tone = "") => {
    if (!node) return;
    node.textContent = text;
    node.className = `metric-value${tone ? ` ${tone}` : ""}`;
  };

  function setFormStatus(message, tone = "info") {
    el.formStatus.textContent = message;
    el.formStatus.dataset.tone = tone;
  }

  function setLoading(isLoading) {
    state.loading = isLoading;
    el.syncButton.disabled = isLoading;
    el.syncButton.classList.toggle("loading", isLoading);
    el.syncButton.querySelector(".button-label").textContent = isLoading
      ? "Working…"
      : "Sync & forecast";
  }

  function setChartTitle() {
    el.chartTitle.textContent = state.symbol;
  }

  async function api(path, options = {}) {
    const response = await fetch(path, { credentials: "same-origin", ...options });
    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }

    if (response.status === 401) {
      const next = encodeURIComponent(window.location.pathname);
      window.location.assign(`/login?next=${next}`);
      throw new Error("Login required.");
    }

    if (!response.ok) {
      const message = payload?.error?.message || `Request failed with status ${response.status}.`;
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return payload;
  }

  /* ------------------------------ Watchlist ------------------------------ */

  const isFavorite = (symbol) => state.watchlist.includes(symbol);

  function updateActiveBookmark() {
    const active = isFavorite(state.symbol);
    el.activeBookmark.classList.toggle("active", active);
    el.activeBookmark.setAttribute("aria-pressed", String(active));
    el.activeBookmarkLabel.textContent = active ? "Saved" : "Save";
    el.activeBookmark.title = active
      ? `Remove ${state.symbol} from watchlist`
      : `Add ${state.symbol} to watchlist`;
  }

  async function toggleFavorite(symbol) {
    const active = isFavorite(symbol);
    try {
      const payload = await api(
        active ? `/api/watchlist/${encodeURIComponent(symbol)}` : "/api/watchlist",
        active
          ? { method: "DELETE" }
          : {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ symbol }),
            }
      );
      state.watchlist = Array.isArray(payload?.symbols) ? payload.symbols : [];
      renderWatchlist();
      renderStockList();
    } catch (error) {
      setFormStatus(error.message, "error");
    }
    updateActiveBookmark();
  }

  function renderWatchlist() {
    const assets = state.universe.filter((asset) => isFavorite(asset.symbol));
    el.watchlistChips.replaceChildren();
    el.watchlistCount.textContent = `${assets.length} saved`;

    if (!assets.length) {
      const span = document.createElement("span");
      span.className = "placeholder";
      span.textContent = "Save a stock with the bookmark button to build your watchlist.";
      el.watchlistChips.appendChild(span);
      return;
    }

    for (const asset of assets) {
      const item = document.createElement("div");
      item.className = "watch-item";

      const select = document.createElement("button");
      select.type = "button";
      select.className = "watch-select";
      select.textContent = asset.symbol;
      select.title = `${asset.name} · ${asset.asset_type}`;
      select.dataset.symbol = asset.symbol;
      if (asset.symbol === state.symbol) select.classList.add("active");
      select.addEventListener("click", () => selectAsset(asset.symbol));

      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "watch-remove";
      remove.textContent = "×";
      remove.title = `Remove ${asset.symbol} from watchlist`;
      remove.setAttribute("aria-label", `Remove ${asset.symbol} from watchlist`);
      remove.addEventListener("click", () => toggleFavorite(asset.symbol));

      item.append(select, remove);
      el.watchlistChips.appendChild(item);
    }
  }

  function bookmarkButton(asset) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "bookmark-button";
    button.innerHTML = BOOKMARK_SVG;
    button.dataset.symbol = asset.symbol;
    setBookmarkState(button, isFavorite(asset.symbol));
    button.addEventListener("click", () => toggleFavorite(asset.symbol));
    return button;
  }

  function setBookmarkState(button, active) {
    const symbol = button.dataset.symbol;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
    button.title = active ? `Remove ${symbol} from watchlist` : `Add ${symbol} to watchlist`;
    button.setAttribute(
      "aria-label",
      active ? `Remove ${symbol} from watchlist` : `Add ${symbol} to watchlist`
    );
  }

  function renderStockList() {
    const query = el.stockFilter.value.trim().toLowerCase();
    const assets = state.universe.filter((asset) => {
      if (!query) return true;
      return (
        asset.symbol.toLowerCase().includes(query) ||
        asset.name.toLowerCase().includes(query)
      );
    });

    el.stockList.replaceChildren();

    if (!state.universe.length) {
      const span = document.createElement("span");
      span.className = "placeholder";
      span.textContent = "Universe unavailable.";
      el.stockList.appendChild(span);
      return;
    }

    if (!assets.length) {
      const span = document.createElement("span");
      span.className = "placeholder";
      span.textContent = "No stocks match this filter.";
      el.stockList.appendChild(span);
      return;
    }

    for (const asset of assets) {
      const row = document.createElement("div");
      row.className = "stock-row";
      row.setAttribute("role", "listitem");

      const select = document.createElement("button");
      select.type = "button";
      select.className = "stock-select";
      select.dataset.symbol = asset.symbol;
      if (asset.symbol === state.symbol) select.classList.add("active");

      const symbol = document.createElement("span");
      symbol.className = "stock-symbol";
      symbol.textContent = asset.symbol;

      const name = document.createElement("span");
      name.className = "stock-name";
      name.textContent = asset.name;

      select.append(symbol, name);
      select.addEventListener("click", () => selectAsset(asset.symbol));

      row.append(select, bookmarkButton(asset));
      el.stockList.appendChild(row);
    }
  }

  function markActive() {
    for (const node of document.querySelectorAll(".watch-select, .stock-select")) {
      node.classList.toggle("active", node.dataset.symbol === state.symbol);
    }
    updateActiveBookmark();
  }

  /* ---------------------------- Autocomplete ----------------------------- */

  function matchingAssets(query) {
    const value = query.trim().toLowerCase();
    if (!value) return [];

    const starts = [];
    const contains = [];
    for (const asset of state.universe) {
      const symbol = asset.symbol.toLowerCase();
      const name = asset.name.toLowerCase();
      if (symbol.startsWith(value)) {
        starts.push(asset);
      } else if (symbol.includes(value) || name.includes(value)) {
        contains.push(asset);
      }
    }
    return [...starts, ...contains].slice(0, MAX_SUGGESTIONS);
  }

  function hideSuggestions() {
    el.suggestions.hidden = true;
    el.suggestions.replaceChildren();
    el.symbolInput.setAttribute("aria-expanded", "false");
    el.symbolInput.removeAttribute("aria-activedescendant");
    state.suggestionIndex = -1;
  }

  function renderSuggestions() {
    const query = el.symbolInput.value;
    if (!query.trim()) {
      hideSuggestions();
      return;
    }

    const assets = matchingAssets(query);
    el.suggestions.replaceChildren();
    state.suggestionIndex = -1;
    el.symbolInput.removeAttribute("aria-activedescendant");

    if (!assets.length) {
      const empty = document.createElement("div");
      empty.className = "suggestion-empty";
      empty.textContent = "No BIST100 stocks match that search.";
      el.suggestions.appendChild(empty);
    } else {
      assets.forEach((asset, index) => {
        const option = document.createElement("button");
        option.type = "button";
        option.className = "suggestion";
        option.id = `suggestion-${index}`;
        option.dataset.symbol = asset.symbol;
        option.setAttribute("role", "option");
        option.setAttribute("aria-selected", "false");

        const symbol = document.createElement("span");
        symbol.className = "suggestion-symbol";
        symbol.textContent = asset.symbol;

        const name = document.createElement("span");
        name.className = "suggestion-name";
        name.textContent = asset.name;

        option.append(symbol, name);
        option.addEventListener("mousedown", (event) => event.preventDefault());
        option.addEventListener("click", () => chooseSuggestion(asset.symbol));
        el.suggestions.appendChild(option);
      });
    }

    el.suggestions.hidden = false;
    el.symbolInput.setAttribute("aria-expanded", "true");
  }

  function moveSuggestion(delta) {
    const options = [...el.suggestions.querySelectorAll(".suggestion")];
    if (!options.length) return;

    const start =
      state.suggestionIndex < 0
        ? delta > 0 ? 0 : options.length - 1
        : state.suggestionIndex + delta;
    const next = (start + options.length) % options.length;
    state.suggestionIndex = next;

    options.forEach((option, index) => {
      const active = index === next;
      option.classList.toggle("active", active);
      option.setAttribute("aria-selected", String(active));
    });

    const active = options[next];
    el.symbolInput.setAttribute("aria-activedescendant", active.id);
    active.scrollIntoView({ block: "nearest" });
  }

  function chooseSuggestion(symbol) {
    hideSuggestions();
    selectAsset(symbol);
  }

  function handleSymbolKeydown(event) {
    const open = !el.suggestions.hidden;

    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (!open) renderSuggestions();
      if (!el.suggestions.hidden) moveSuggestion(1);
      return;
    }

    if (event.key === "ArrowUp") {
      if (!open) return;
      event.preventDefault();
      moveSuggestion(-1);
      return;
    }

    if (event.key === "Escape") {
      if (open) {
        event.preventDefault();
        hideSuggestions();
      }
      return;
    }

    if (event.key === "Tab") {
      hideSuggestions();
      return;
    }

    if (event.key === "Enter" && open) {
      const options = [...el.suggestions.querySelectorAll(".suggestion")];
      if (state.suggestionIndex >= 0 && options[state.suggestionIndex]) {
        event.preventDefault();
        chooseSuggestion(options[state.suggestionIndex].dataset.symbol);
      } else if (options.length === 1) {
        event.preventDefault();
        chooseSuggestion(options[0].dataset.symbol);
      } else {
        hideSuggestions();
      }
    }
  }

  /* ------------------------------ Rendering ------------------------------ */

  function resetMarketPanel(message = "Run a sync to load price history.") {
    state.rows = [];
    destroyChart();
    setKpi(el.kpiPrice, "—");
    el.kpiPriceMeta.textContent = "No data loaded";
    el.chartEmpty.hidden = false;
    el.chartEmpty.textContent = message;
  }

  function resetForecastPanel() {
    setKpi(el.kpiDirection, "—");
    el.kpiDirectionMeta.textContent = "Awaiting sync";
    setKpi(el.kpiConfidence, "—");
    el.kpiConfidenceMeta.textContent = "Neutral at or below 55%";
    setKpi(el.kpiAccuracy, "—");
    el.kpiAccuracyMeta.textContent = "Test accuracy";

    el.historyBody.replaceChildren();
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.className = "table-empty";
    cell.textContent = "No predictions yet.";
    row.appendChild(cell);
    el.historyBody.appendChild(row);
  }

  function renderMarket(market) {
    const rows = market.data || [];
    if (!rows.length) {
      resetMarketPanel("No saved bars for this symbol.");
      return;
    }

    state.rows = rows;
    const latest = rows[rows.length - 1];

    setKpi(el.kpiPrice, formatPrice(latest.close));
    el.kpiPriceMeta.textContent = `${market.asset.name} · ${formatShortDate(latest.timestamp)}`;
    el.chartEmpty.hidden = true;

    renderChart();
  }

  function directionTone(label) {
    return label === "up" ? "up" : label === "down" ? "down" : "neutral";
  }

  function renderForecast(forecast) {
    const prediction = forecast.prediction;
    const metrics = forecast.model_metrics || {};
    const confidence = Number(prediction.direction_probability) * 100;
    const probabilityUp = Number(prediction.probability_up) * 100;
    const label = prediction.direction_label
      || (Number(prediction.direction_probability) <= 0.55
        ? "neutral"
        : prediction.direction === "up" ? "up" : "down");
    const labelText = label === "up" ? "Up" : label === "down" ? "Down" : "Neutral";

    setKpi(el.kpiDirection, labelText, directionTone(label));
    el.kpiDirectionMeta.textContent =
      `Target ${formatTarget(prediction.target_timestamp)} · P(up) ${formatPercent(probabilityUp)}`;

    setKpi(el.kpiConfidence, formatPercent(confidence));
    el.kpiConfidenceMeta.textContent = "Neutral at or below 55%";

    setKpi(el.kpiAccuracy, formatPctOrDash(metrics.accuracy));
    el.kpiAccuracyMeta.textContent = "Test accuracy";

    renderHistory(forecast.history || []);
  }

  function cellNode(text, className = "") {
    const cell = document.createElement("td");
    cell.textContent = text;
    if (className) cell.className = className;
    return cell;
  }

  function renderHistory(history) {
    el.historyBody.replaceChildren();

    if (!history.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 5;
      cell.className = "table-empty";
      cell.textContent = "No predictions yet.";
      row.appendChild(cell);
      el.historyBody.appendChild(row);
      return;
    }

    for (const item of history) {
      const row = document.createElement("tr");
      row.appendChild(cellNode(formatTarget(item.base_timestamp)));
      row.appendChild(cellNode(formatTarget(item.target_timestamp)));

      const label = item.direction_label || item.direction || "neutral";
      const directionCell = document.createElement("td");
      const badge = document.createElement("span");
      badge.className = `badge ${label}`;
      badge.textContent = label === "up" ? "Up" : label === "down" ? "Down" : "Neutral";
      directionCell.appendChild(badge);
      row.appendChild(directionCell);

      row.appendChild(cellNode(formatPctOrDash(item.direction_probability)));
      row.appendChild(cellNode(formatDateTime(item.created_at)));
      el.historyBody.appendChild(row);
    }
  }

  /* -------------------------------- Chart -------------------------------- */

  function destroyChart() {
    if (state.chart) {
      state.chart.destroy();
      state.chart = null;
    }
  }

  function chartGradient(context) {
    const { ctx, chartArea } = context.chart;
    if (!chartArea) return "rgba(244, 244, 245, 0.08)";

    const gradient = ctx.createLinearGradient(0, chartArea.top, 0, chartArea.bottom);
    gradient.addColorStop(0, "rgba(244, 244, 245, 0.22)");
    gradient.addColorStop(0.55, "rgba(244, 244, 245, 0.06)");
    gradient.addColorStop(1, "rgba(244, 244, 245, 0)");
    return gradient;
  }

  function chartOptions() {
    const compact = window.innerWidth < 640;

    return {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 280 },
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: "#141418",
          titleColor: "#f4f4f5",
          bodyColor: "#a1a1aa",
          borderColor: "#2c2c32",
          borderWidth: 1,
          padding: 12,
          cornerRadius: 10,
          displayColors: false,
          callbacks: {
            title: (items) => {
              const row = state.rows[items[0]?.dataIndex];
              return row ? formatTarget(row.timestamp) : "";
            },
            label: (item) => `Close · ${formatPrice(item.parsed.y)}`,
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          border: { color: "#1f1f23" },
          ticks: {
            color: "#52525b",
            maxTicksLimit: compact ? 4 : 7,
            maxRotation: 0,
            autoSkip: true,
            font: { size: compact ? 9 : 10 },
          },
        },
        y: {
          grid: { color: "rgba(244, 244, 245, 0.05)" },
          border: { display: false },
          ticks: {
            color: "#52525b",
            maxTicksLimit: compact ? 4 : 5,
            font: { size: compact ? 9 : 10 },
            callback: (value) => formatPrice(value),
          },
        },
      },
    };
  }

  function renderChart() {
    destroyChart();
    if (!state.rows.length) return;

    const labels = state.rows.map((row) => formatAxisLabel(row.timestamp));
    const closes = state.rows.map((row) => row.close);

    state.chart = new Chart(el.priceChart.getContext("2d"), {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Close",
            data: closes,
            borderColor: ACCENT,
            backgroundColor: chartGradient,
            borderWidth: 1.8,
            fill: true,
            tension: 0.3,
            pointRadius: 0,
            pointHoverRadius: 4,
            pointHoverBackgroundColor: "#000000",
            pointHoverBorderColor: ACCENT,
            pointHoverBorderWidth: 2,
            spanGaps: true,
          },
        ],
      },
      options: chartOptions(),
    });
  }

  /* ------------------------------- Data flow ------------------------------ */

  async function loadUniverse() {
    try {
      const payload = await api("/api/universe");
      state.universe = payload.assets || [];
      renderWatchlist();
      renderStockList();
    } catch {
      el.stockList.innerHTML = '<span class="placeholder">Universe unavailable.</span>';
    }
  }

  async function loadWatchlist() {
    try {
      const payload = await api("/api/watchlist");
      state.watchlist = Array.isArray(payload?.symbols) ? payload.symbols : [];
    } catch {
      state.watchlist = [];
    }
    renderWatchlist();
    renderStockList();
    updateActiveBookmark();
  }

  function resolveSymbolInput(raw) {
    const value = raw.trim();
    if (!value) return "";

    const upper = value.toUpperCase();
    if (state.universe.some((asset) => asset.symbol === upper)) return upper;

    const lower = value.toLowerCase();
    const named = state.universe.find((asset) => asset.name.toLowerCase().includes(lower));
    if (named) return named.symbol;

    return upper;
  }

  function selectAsset(symbol) {
    if (state.loading) return;
    state.symbol = symbol;
    el.symbolInput.value = symbol;
    hideSuggestions();
    const browse = document.querySelector(".browse-panel");
    if (browse) browse.open = false;
    markActive();
    setChartTitle();
    setFormStatus(`Showing saved data for ${symbol}. Sync to refresh.`, "info");
    refresh({ silent: true });
  }

  async function refresh({ silent = false } = {}) {
    const symbol = state.symbol;
    setChartTitle();

    const [marketResult, forecastResult] = await Promise.allSettled([
      api(`/api/market-data/${encodeURIComponent(symbol)}?limit=365`),
      api(`/api/predictions/${encodeURIComponent(symbol)}`),
    ]);

    if (marketResult.status === "fulfilled") {
      renderMarket(marketResult.value);
    } else {
      resetMarketPanel(`No saved data for ${symbol}. Run a sync to create it.`);
    }

    if (forecastResult.status === "fulfilled") {
      renderForecast(forecastResult.value);
    } else {
      resetForecastPanel();
    }

    const failure =
      marketResult.status === "rejected"
        ? marketResult.reason
        : forecastResult.status === "rejected"
          ? forecastResult.reason
          : null;

    if (failure && failure.status !== 404) {
      if (!silent) {
        setFormStatus(failure.message, "error");
      }
    } else if (failure && failure.status === 404) {
      setFormStatus(
        `No saved data for ${symbol}. Use "Sync & forecast" to download it.`,
        "info"
      );
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (state.loading) return;

    hideSuggestions();
    const symbol = resolveSymbolInput(el.symbolInput.value);
    if (!symbol) {
      setFormStatus("Enter a BIST100 symbol or company name first.", "error");
      return;
    }

    state.symbol = symbol;
    el.symbolInput.value = symbol;
    markActive();
    setChartTitle();
    setLoading(true);
    setFormStatus(`Syncing ${symbol} and training the Random Forest classifier…`, "working");

    try {
      const result = await api("/api/sync", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ symbol }),
      });

      const rows = result.sync?.rows_upserted ?? 0;
      setFormStatus(
        `Synced ${rows} bar${rows === 1 ? "" : "s"} and trained the daily model for ${symbol}.`,
        "success"
      );
      await refresh({ silent: false });
    } catch (error) {
      setFormStatus(error.message, "error");
    } finally {
      setLoading(false);
    }
  }

  el.form.addEventListener("submit", handleSubmit);
  el.stockFilter.addEventListener("input", renderStockList);
  el.activeBookmark.addEventListener("click", () => toggleFavorite(state.symbol));

  el.symbolInput.addEventListener("input", renderSuggestions);
  el.symbolInput.addEventListener("focus", () => {
    const value = el.symbolInput.value.trim();
    if (value && value.toUpperCase() !== state.symbol) renderSuggestions();
  });
  el.symbolInput.addEventListener("keydown", handleSymbolKeydown);

  document.addEventListener("click", (event) => {
    if (!el.symbolSearch.contains(event.target)) hideSuggestions();
  });

  document.addEventListener("DOMContentLoaded", async () => {
    await loadUniverse();
    await loadWatchlist();
    updateActiveBookmark();
    await refresh({ silent: true });
  });
})();
