(() => {
  "use strict";

  const PREFS_KEY = "bist100-forecast-prefs";
  const WATCHLIST_KEY = "bist100-watchlist";
  const DEFAULT_PREFS = {
    chartType: "candles",
  };

  const state = {
    symbol: "XU100.IS",
    timeframe: "1d",
    universe: [],
    rows: [],
    prefs: loadPrefs(),
    watchlist: loadWatchlist(),
    charts: { price: null },
    loading: false,
  };

  const el = {
    form: document.getElementById("forecast-form"),
    symbolInput: document.getElementById("symbol-input"),
    universeList: document.getElementById("universe-list"),
    syncButton: document.getElementById("sync-button"),
    formStatus: document.getElementById("form-status"),
    apiStatus: document.getElementById("api-status"),
    apiStatusText: document.getElementById("api-status-text"),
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
    indicatorRsi: document.getElementById("indicator-rsi"),
    indicatorMacd: document.getElementById("indicator-macd"),
    indicatorSignal: document.getElementById("indicator-signal"),
    indicatorHist: document.getElementById("indicator-hist"),
    indicatorAsof: document.getElementById("indicator-asof"),
    indicatorSource: document.getElementById("indicator-source"),
  };

  const priceFormatter = new Intl.NumberFormat("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
  });

  const indicatorFormatter = new Intl.NumberFormat("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 3,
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

  const hourlyFormatter = new Intl.DateTimeFormat("en-GB", {
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "UTC",
  });

  const UP_COLOR = "#26a69a";
  const DOWN_COLOR = "#ef5350";
  const ACCENT = "#e6e8eb";
  const BOOKMARK_SVG =
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4h10a1 1 0 0 1 1 1v15l-6-4-6 4V5a1 1 0 0 1 1-1z"></path></svg>';

  const timeframeLabel = (timeframe) => (timeframe === "1h" ? "Hourly" : "Daily");

  function loadPrefs() {
    try {
      const stored = JSON.parse(window.localStorage.getItem(PREFS_KEY) || "{}");
      return { ...DEFAULT_PREFS, ...stored };
    } catch {
      return { ...DEFAULT_PREFS };
    }
  }

  function savePrefs() {
    try {
      window.localStorage.setItem(PREFS_KEY, JSON.stringify(state.prefs));
    } catch {
      /* Storage may be unavailable; preferences then last for the session. */
    }
  }

  function loadWatchlist() {
    try {
      const stored = JSON.parse(window.localStorage.getItem(WATCHLIST_KEY) || "[]");
      if (!Array.isArray(stored)) return [];
      return [...new Set(stored.filter((symbol) => typeof symbol === "string"))];
    } catch {
      return [];
    }
  }

  function saveWatchlist() {
    try {
      window.localStorage.setItem(WATCHLIST_KEY, JSON.stringify(state.watchlist));
    } catch {
      /* Storage may be unavailable; the watchlist then lasts for the session. */
    }
  }

  const isNumber = (value) =>
    value !== null && value !== undefined && !Number.isNaN(Number(value));

  const formatPrice = (value) => (isNumber(value) ? priceFormatter.format(Number(value)) : "—");

  const formatIndicator = (value) =>
    isNumber(value) ? indicatorFormatter.format(Number(value)) : "—";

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
    if (Number.isNaN(date.getTime())) return "—";
    return state.timeframe === "1h" ? dateTimeFormatter.format(date) : dailyFormatter.format(date);
  };

  const formatChartLabel = (value) => {
    if (!value) return "";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "";
    return state.timeframe === "1h" ? hourlyFormatter.format(date) : dailyFormatter.format(date);
  };

  const setText = (node, text, className = null) => {
    if (!node) return;
    node.textContent = text;
    if (className !== null) node.className = className;
  };

  const setKpi = (node, text, tone = "") => {
    if (!node) return;
    node.textContent = text;
    node.className = `kpi-value${tone ? ` ${tone}` : ""}`;
  };

  function setStatus(kind, text) {
    el.apiStatus.className = `status-pill status-${kind}`;
    el.apiStatusText.textContent = text;
  }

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
    el.chartTitle.textContent = `${state.symbol} · ${timeframeLabel(state.timeframe)}`;
  }

  function syncToggleState() {
    for (const button of document.querySelectorAll("[data-chart-type]")) {
      button.setAttribute(
        "aria-pressed",
        String(state.prefs.chartType === button.dataset.chartType)
      );
    }
  }

  async function api(path, options = {}) {
    const response = await fetch(path, { credentials: "same-origin", ...options });
    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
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

  function toggleFavorite(symbol) {
    if (isFavorite(symbol)) {
      state.watchlist = state.watchlist.filter((item) => item !== symbol);
    } else {
      state.watchlist = [...state.watchlist, symbol];
    }
    saveWatchlist();
    renderWatchlist();
    renderStockList();
  }

  function renderWatchlist() {
    const assets = state.universe.filter((asset) => isFavorite(asset.symbol));
    el.watchlistChips.replaceChildren();
    el.watchlistCount.textContent = `${assets.length} saved`;

    if (!assets.length) {
      const span = document.createElement("span");
      span.className = "placeholder";
      span.textContent = "Bookmark stocks from the list below to build your watchlist.";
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
  }

  /* ------------------------------ Rendering ------------------------------ */

  function resetMarketPanel(message = "Run a sync to load price history.") {
    state.rows = [];
    destroyCharts();
    setKpi(el.kpiPrice, "—");
    el.kpiPriceMeta.textContent = "No data loaded";
    el.chartEmpty.hidden = false;
    el.chartEmpty.textContent = message;
    resetIndicators();
  }

  function resetForecastPanel() {
    setKpi(el.kpiDirection, "—");
    el.kpiDirectionMeta.textContent = "Awaiting sync";
    setKpi(el.kpiConfidence, "—");
    el.kpiConfidenceMeta.textContent = "Neutral at or below 55%";
    setKpi(el.kpiAccuracy, "—");
    el.kpiAccuracyMeta.textContent = "Classifier holdout";

    el.historyBody.replaceChildren();
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.className = "table-empty";
    cell.textContent = "No predictions yet.";
    row.appendChild(cell);
    el.historyBody.appendChild(row);
  }

  function resetIndicators() {
    setText(el.indicatorRsi, "—");
    setText(el.indicatorMacd, "—");
    setText(el.indicatorSignal, "—");
    setText(el.indicatorHist, "—");
    setText(el.indicatorAsof, "—");
    el.indicatorSource.textContent = "No saved bars";
  }

  function updateIndicators(indicators, latestRow) {
    const rsi = indicators.rsi_14 ?? latestRow?.rsi_14;
    const macd = indicators.macd ?? latestRow?.macd;
    const signal = indicators.macd_signal ?? latestRow?.macd_signal;
    const hist = indicators.macd_hist ?? latestRow?.macd_hist;
    const asOf = indicators.as_of ?? latestRow?.timestamp;

    setText(el.indicatorRsi, formatIndicator(rsi));
    setText(el.indicatorMacd, formatIndicator(macd));
    setText(el.indicatorSignal, formatIndicator(signal));
    setText(el.indicatorHist, formatIndicator(hist));
    setText(el.indicatorAsof, formatTarget(asOf));
    el.indicatorSource.textContent = `${state.symbol} · ${timeframeLabel(state.timeframe)}`;
  }

  function renderMarket(market) {
    const rows = market.data || [];
    if (!rows.length) {
      resetMarketPanel("No saved bars for this symbol and timeframe.");
      return;
    }

    state.rows = rows;
    const latest = rows[rows.length - 1];

    setKpi(el.kpiPrice, formatPrice(latest.close));
    el.kpiPriceMeta.textContent = `${market.asset.name} · ${timeframeLabel(market.timeframe)} · ${formatShortDate(latest.timestamp)}`;
    el.chartEmpty.hidden = true;

    updateIndicators(market.latest_indicators || {}, latest);
    renderCharts();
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
    el.kpiAccuracyMeta.textContent = "Classifier holdout";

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

  /* -------------------------------- Charts -------------------------------- */

  function destroyCharts() {
    for (const key of Object.keys(state.charts)) {
      if (state.charts[key]) {
        state.charts[key].destroy();
        state.charts[key] = null;
      }
    }
  }

  const tooltipOptions = {
    backgroundColor: "#1b1f27",
    titleColor: "#d7dae0",
    bodyColor: "#8b909c",
    borderColor: "#323844",
    borderWidth: 1,
    padding: 10,
    displayColors: false,
    callbacks: {
      label: (item) => {
        const value = item.parsed?.y;
        return `${item.dataset.label}: ${formatPrice(value)}`;
      },
    },
  };

  function baseOptions() {
    return {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 220 },
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: tooltipOptions,
      },
      scales: {
        x: {
          grid: { display: false },
          border: { color: "#323844" },
          ticks: {
            color: "#787b86",
            maxTicksLimit: 8,
            maxRotation: 0,
            autoSkip: true,
            font: { size: 10 },
          },
        },
        y: {
          grid: { color: "#1c2028" },
          border: { display: false },
          ticks: {
            color: "#787b86",
            font: { size: 10 },
            callback: (value) => formatPrice(value),
          },
        },
      },
    };
  }

  function candlePlugin(rows) {
    return {
      id: "bistCandleRenderer",
      afterDatasetsDraw(chart) {
        if (state.prefs.chartType !== "candles") return;
        const { ctx, chartArea } = chart;
        if (!chartArea || !rows.length) return;

        const xScale = chart.scales.x;
        const yScale = chart.scales.y;
        const spacing = chartArea.width / Math.max(1, rows.length - 1);
        const bodyWidth = Math.max(1.5, Math.min(10, spacing * 0.62));

        ctx.save();
        for (let index = 0; index < rows.length; index += 1) {
          const row = rows[index];
          const open = Number(row.open);
          const close = Number(row.close);
          const high = Number(row.high);
          const low = Number(row.low);
          if (![open, close, high, low].every(Number.isFinite)) continue;

          const x = xScale.getPixelForValue(index);
          const yHigh = yScale.getPixelForValue(high);
          const yLow = yScale.getPixelForValue(low);
          const yOpen = yScale.getPixelForValue(open);
          const yClose = yScale.getPixelForValue(close);
          const isUp = close >= open;
          const colour = isUp ? UP_COLOR : DOWN_COLOR;

          ctx.strokeStyle = colour;
          ctx.fillStyle = colour;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(x, yHigh);
          ctx.lineTo(x, yLow);
          ctx.stroke();

          const bodyTop = Math.min(yOpen, yClose);
          const bodyHeight = Math.max(1, Math.abs(yClose - yOpen));
          ctx.fillRect(x - bodyWidth / 2, bodyTop, bodyWidth, bodyHeight);
        }
        ctx.restore();
      },
    };
  }

  function renderPriceChart() {
    if (state.charts.price) {
      state.charts.price.destroy();
      state.charts.price = null;
    }
    if (!state.rows.length) return;

    const rows = state.rows;
    const labels = rows.map((row) => formatChartLabel(row.timestamp));
    const closes = rows.map((row) => row.close);
    const lineMode = state.prefs.chartType === "line";

    state.charts.price = new Chart(el.priceChart.getContext("2d"), {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Close",
            data: closes,
            borderColor: lineMode ? ACCENT : "rgba(0,0,0,0)",
            backgroundColor: "rgba(0,0,0,0)",
            borderWidth: lineMode ? 2 : 0,
            pointRadius: 0,
            pointHoverRadius: lineMode ? 3 : 0,
            fill: false,
            tension: 0.16,
            spanGaps: true,
            order: 1,
          },
        ],
      },
      options: baseOptions(),
      plugins: [candlePlugin(rows)],
    });
  }

  function renderCharts() {
    if (!state.rows.length) {
      destroyCharts();
      return;
    }
    syncToggleState();
    renderPriceChart();
  }

  /* -------------------------------- Data flow ------------------------------- */

  async function loadUniverse() {
    try {
      const payload = await api("/api/universe");
      state.universe = payload.assets || [];

      el.universeList.replaceChildren();
      for (const asset of state.universe) {
        const option = document.createElement("option");
        option.value = asset.symbol;
        option.label = `${asset.name} · ${asset.asset_type}`;
        el.universeList.appendChild(option);
      }

      renderWatchlist();
      renderStockList();
    } catch {
      el.stockList.innerHTML = '<span class="placeholder">Universe unavailable.</span>';
    }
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
    markActive();
    setChartTitle();
    setFormStatus(`Showing saved data for ${symbol}. Sync to refresh.`, "info");
    refresh({ silent: true });
  }

  async function refresh({ silent = false } = {}) {
    const symbol = state.symbol;
    const timeframe = state.timeframe;
    setChartTitle();

    const [marketResult, forecastResult] = await Promise.allSettled([
      api(`/api/market-data/${encodeURIComponent(symbol)}?timeframe=${timeframe}&limit=365`),
      api(`/api/predictions/${encodeURIComponent(symbol)}?timeframe=${timeframe}`),
    ]);

    if (marketResult.status === "fulfilled") {
      renderMarket(marketResult.value);
    } else {
      resetMarketPanel(`No saved ${timeframe} data for ${symbol}. Run a sync to create it.`);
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
        `No saved ${timeframe} data for ${symbol}. Use "Sync & forecast" to download it.`,
        "info"
      );
    }
  }

  async function checkHealth() {
    try {
      const health = await api("/api/health");
      if (health.status === "ok") {
        setStatus("online", "API · Database connected");
      } else {
        setStatus("degraded", "API · Database unavailable");
      }
    } catch {
      setStatus("offline", "API offline");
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

    const timeframe = document.querySelector('input[name="timeframe"]:checked')?.value || "1d";
    state.symbol = symbol;
    state.timeframe = timeframe;
    el.symbolInput.value = symbol;
    markActive();
    setChartTitle();
    setLoading(true);
    setFormStatus(`Syncing ${symbol} (${timeframe}) and training the Random Forest classifier…`, "working");

    try {
      const result = await api("/api/sync", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ symbol, timeframe }),
      });

      const rows = result.sync?.rows_upserted ?? 0;
      setFormStatus(
        `Synced ${rows} bar${rows === 1 ? "" : "s"} and trained the ${timeframe} model for ${symbol}.`,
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

  for (const input of document.querySelectorAll('input[name="timeframe"]')) {
    input.addEventListener("change", () => {
      if (state.loading) return;
      state.timeframe = input.value;
      setChartTitle();
      refresh({ silent: true });
    });
  }

  for (const button of document.querySelectorAll("[data-chart-type]")) {
    button.addEventListener("click", () => {
      state.prefs.chartType = button.dataset.chartType;
      savePrefs();
      syncToggleState();
      renderCharts();
    });
  }

  document.addEventListener("DOMContentLoaded", async () => {
    syncToggleState();
    await checkHealth();
    await loadUniverse();
    await refresh({ silent: true });
  });
})();
