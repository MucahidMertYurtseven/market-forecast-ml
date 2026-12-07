(() => {
  "use strict";

  const BOOKMARK_SVG =
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4h10a1 1 0 0 1 1 1v15l-6-4-6 4V5a1 1 0 0 1 1-1z"></path></svg>';

  const state = {
    symbol: "XU100.IS",
    universe: [],
    rows: [],
    watchlist: [],
    loading: false,
  };

  const el = {
    form: document.getElementById("forecast-form"),
    symbolInput: document.getElementById("symbol-input"),
    symbolOptions: document.getElementById("symbol-options"),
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
    kpiF1: document.getElementById("kpi-f1"),
    kpiF1Meta: document.getElementById("kpi-f1-meta"),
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

  const displaySymbol = (symbol) => String(symbol || "").replace(/\.IS$/i, "");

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
    el.chartTitle.textContent = displaySymbol(state.symbol);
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
      ? `Remove ${displaySymbol(state.symbol)} from watchlist`
      : `Add ${displaySymbol(state.symbol)} to watchlist`;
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
      select.textContent = displaySymbol(asset.symbol);
      select.title = `${asset.name} · ${asset.asset_type}`;
      select.dataset.symbol = asset.symbol;
      if (asset.symbol === state.symbol) select.classList.add("active");
      select.addEventListener("click", () => selectAsset(asset.symbol));

      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "watch-remove";
      remove.textContent = "×";
      remove.title = `Remove ${displaySymbol(asset.symbol)} from watchlist`;
      remove.setAttribute("aria-label", `Remove ${displaySymbol(asset.symbol)} from watchlist`);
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
    const symbol = displaySymbol(button.dataset.symbol);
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
      symbol.textContent = displaySymbol(asset.symbol);

      const name = document.createElement("span");
      name.className = "stock-name";
      name.textContent = asset.name;

      select.append(symbol, name);
      select.addEventListener("click", () => selectAsset(asset.symbol));

      row.append(select, bookmarkButton(asset));
      el.stockList.appendChild(row);
    }
  }

  function renderSymbolOptions() {
    el.symbolOptions.replaceChildren();
    for (const asset of state.universe) {
      const option = document.createElement("option");
      option.value = displaySymbol(asset.symbol);
      option.label = asset.name;
      el.symbolOptions.appendChild(option);
    }
  }

  function markActive() {
    for (const node of document.querySelectorAll(".watch-select, .stock-select")) {
      node.classList.toggle("active", node.dataset.symbol === state.symbol);
    }
    updateActiveBookmark();
  }

  /* ------------------------------ Rendering ------------------------------ */

  function resetMarketPanel(message = "Run a sync to load price history.") {
    state.rows = [];
    el.priceChart.removeAttribute("src");
    el.priceChart.hidden = true;
    setKpi(el.kpiPrice, "—");
    el.kpiPriceMeta.textContent = "No data loaded";
    el.chartEmpty.hidden = false;
    el.chartEmpty.textContent = message;
  }

  function resetForecastPanel() {
    setKpi(el.kpiDirection, "—");
    el.kpiDirectionMeta.textContent = "Awaiting sync";
    setKpi(el.kpiConfidence, "—");
    el.kpiConfidenceMeta.textContent = "";
    setKpi(el.kpiF1, "—");
    el.kpiF1Meta.textContent = "";

    el.historyBody.replaceChildren();
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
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
    el.kpiPriceMeta.textContent = formatShortDate(latest.timestamp);
    el.chartEmpty.hidden = true;
    el.priceChart.hidden = false;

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
    el.kpiConfidenceMeta.textContent = "";

    setKpi(el.kpiF1, formatPctOrDash(metrics.f1_score));
    el.kpiF1Meta.textContent = "";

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
      cell.colSpan = 6;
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

      const actualCell = cellNode(formatPrice(item.actual_close));
      if (item.result === "correct") {
        actualCell.className = "actual-close correct";
        actualCell.textContent = `${formatPrice(item.actual_close)} ✓`;
        actualCell.title = `Model was correct · ${formatPctOrDash(item.actual_pct_change)}`;
      } else if (item.result === "wrong") {
        actualCell.className = "actual-close wrong";
        actualCell.textContent = `${formatPrice(item.actual_close)} ✗`;
        actualCell.title = `Model was wrong · ${formatPctOrDash(item.actual_pct_change)}`;
      } else if (item.result === "neutral") {
        actualCell.className = `actual-close ${item.actual_direction || "pending"}`;
        actualCell.title =
          `Neutral forecast · realized move ${formatPctOrDash(item.actual_pct_change)}`;
      } else {
        actualCell.className = "actual-close pending";
        actualCell.title = "Waiting for the next trading day";
      }
      row.appendChild(actualCell);
      el.historyBody.appendChild(row);
    }
  }

  /* -------------------------------- Chart -------------------------------- */

  function renderChart() {
    if (!state.rows.length) return;
    el.priceChart.src =
      `/api/chart/${encodeURIComponent(state.symbol)}?v=${Date.now()}`;
  }

  /* ------------------------------- Data flow ------------------------------ */

  async function loadUniverse() {
    try {
      const payload = await api("/api/universe");
      state.universe = payload.assets || [];
      renderSymbolOptions();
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

    const bare = upper.replace(/\.IS$/, "");
    const exact = state.universe.find(
      (asset) => displaySymbol(asset.symbol).toUpperCase() === bare
    );
    if (exact) return exact.symbol;

    const lower = value.toLowerCase();
    const named = state.universe.find((asset) => asset.name.toLowerCase().includes(lower));
    if (named) return named.symbol;

    return upper;
  }

  function selectAsset(symbol) {
    state.symbol = symbol;
    el.symbolInput.value = displaySymbol(symbol);
    const browse = document.querySelector(".browse-panel");
    if (browse) browse.open = false;
    markActive();
    setChartTitle();
    setFormStatus(`Showing saved data for ${displaySymbol(symbol)}. Sync to refresh.`, "info");
    refresh({ silent: true });
  }

  async function refresh({ silent = false } = {}) {
    const symbol = state.symbol;
    setChartTitle();

    const [marketResult, forecastResult] = await Promise.allSettled([
      api(`/api/market-data/${encodeURIComponent(symbol)}?limit=365`),
      api(`/api/predictions/${encodeURIComponent(symbol)}`),
    ]);

    // The user may have selected another symbol while these requests were running.
    if (symbol !== state.symbol) return;

    if (marketResult.status === "fulfilled") {
      renderMarket(marketResult.value);
    } else {
      resetMarketPanel(`No saved data for ${displaySymbol(symbol)}. Run a sync to create it.`);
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
        `No saved data for ${displaySymbol(symbol)}. Use "Sync & forecast" to download it.`,
        "info"
      );
    }
  }

  async function syncSymbol(symbol) {
    if (state.loading) return false;

    setLoading(true);
    setFormStatus(
      `Syncing ${displaySymbol(symbol)} and training the Random Forest classifier…`,
      "working"
    );

    try {
      const result = await api("/api/sync", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ symbol }),
      });

      const rows = result.sync?.rows_upserted ?? 0;

      // The user may have switched to another symbol while this sync was running.
      if (state.symbol === symbol) {
        setFormStatus(
          `Synced ${rows} bar${rows === 1 ? "" : "s"} and trained the daily model for ${displaySymbol(symbol)}.`,
          "success"
        );
        await refresh({ silent: false });
      }
      return true;
    } catch (error) {
      if (state.symbol === symbol) {
        setFormStatus(error.message, "error");
      }
      return false;
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (state.loading) return;

    const symbol = resolveSymbolInput(el.symbolInput.value);
    if (!symbol) {
      setFormStatus("Enter a BIST100 symbol or company name first.", "error");
      return;
    }

    state.symbol = symbol;
    el.symbolInput.value = displaySymbol(symbol);
    markActive();
    setChartTitle();
    await syncSymbol(symbol);
  }

  el.form.addEventListener("submit", handleSubmit);
  el.stockFilter.addEventListener("input", renderStockList);
  el.activeBookmark.addEventListener("click", () => toggleFavorite(state.symbol));

  document.addEventListener("DOMContentLoaded", async () => {
    await loadUniverse();
    await loadWatchlist();
    updateActiveBookmark();
    await refresh({ silent: true });
  });
})();
