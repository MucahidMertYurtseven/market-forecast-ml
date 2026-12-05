(() => {
  "use strict";

  const PREFS_KEY = "bist100-forecast-prefs";
  const DEFAULT_PREFS = {
    chartType: "candles",
    sma20: true,
    ema12: true,
    sma50: false,
    bollinger: false,
    rsi: true,
    macd: false,
  };

  const state = {
    symbol: "XU100.IS",
    timeframe: "1d",
    universe: [],
    rows: [],
    prefs: loadPrefs(),
    charts: { price: null, rsi: null, macd: null },
    loading: false,
  };

  const el = {
    form: document.getElementById("forecast-form"),
    symbolInput: document.getElementById("symbol-input"),
    universeList: document.getElementById("universe-list"),
    syncButton: document.getElementById("sync-button"),
    formStatus: document.getElementById("form-status"),
    quickAssets: document.getElementById("quick-assets"),
    apiStatus: document.getElementById("api-status"),
    apiStatusText: document.getElementById("api-status-text"),
    chartTitle: document.getElementById("chart-title"),
    chartEmpty: document.getElementById("chart-empty"),
    priceChart: document.getElementById("price-chart"),
    rsiChart: document.getElementById("rsi-chart"),
    macdChart: document.getElementById("macd-chart"),
    rsiBlock: document.getElementById("rsi-block"),
    macdBlock: document.getElementById("macd-block"),
    priceRange: document.getElementById("price-range"),
    historyBody: document.getElementById("history-body"),
    kpiPrice: document.getElementById("kpi-price"),
    kpiPriceMeta: document.getElementById("kpi-price-meta"),
    kpiDirection: document.getElementById("kpi-direction"),
    kpiDirectionMeta: document.getElementById("kpi-direction-meta"),
    kpiConfidence: document.getElementById("kpi-confidence"),
    kpiConfidenceMeta: document.getElementById("kpi-confidence-meta"),
    kpiMove: document.getElementById("kpi-move"),
    kpiMoveMeta: document.getElementById("kpi-move-meta"),
    kpiAccuracy: document.getElementById("kpi-accuracy"),
    kpiAccuracyMeta: document.getElementById("kpi-accuracy-meta"),
    metricAccuracy: document.getElementById("metric-accuracy"),
    metricPrecision: document.getElementById("metric-precision"),
    metricRecall: document.getElementById("metric-recall"),
    metricF1: document.getElementById("metric-f1"),
    metricRmse: document.getElementById("metric-rmse"),
    metricMae: document.getElementById("metric-mae"),
    metricR2: document.getElementById("metric-r2"),
    metricSamples: document.getElementById("metric-samples"),
    metricTrained: document.getElementById("metric-trained"),
    indicatorRsi: document.getElementById("indicator-rsi"),
    indicatorMacd: document.getElementById("indicator-macd"),
    indicatorSignal: document.getElementById("indicator-signal"),
    indicatorHist: document.getElementById("indicator-hist"),
    indicatorAsof: document.getElementById("indicator-asof"),
    indicatorSource: document.getElementById("indicator-source"),
    rsiMarker: document.getElementById("rsi-marker"),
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

  const UP_COLOR = "#13724d";
  const DOWN_COLOR = "#b42318";
  const ACCENT = "#1d4ed8";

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

  const isNumber = (value) =>
    value !== null && value !== undefined && !Number.isNaN(Number(value));

  const formatPrice = (value) => (isNumber(value) ? priceFormatter.format(Number(value)) : "—");

  const formatIndicator = (value) =>
    isNumber(value) ? indicatorFormatter.format(Number(value)) : "—";

  const formatPercent = (value, digits = 1) =>
    isNumber(value) ? `${Number(value).toFixed(digits)}%` : "—";

  const formatSignedPercent = (value, digits = 2) => {
    if (!isNumber(value)) return "—";
    const number = Number(value);
    return `${number > 0 ? "+" : ""}${number.toFixed(digits)}%`;
  };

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
    for (const button of document.querySelectorAll("[data-overlay]")) {
      button.setAttribute(
        "aria-pressed",
        String(Boolean(state.prefs[button.dataset.overlay]))
      );
    }
    el.rsiBlock.hidden = !state.prefs.rsi;
    el.macdBlock.hidden = !state.prefs.macd;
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

  /* ------------------------------ Rendering ------------------------------ */

  function resetMarketPanel(message = "Run a sync to load price history.") {
    state.rows = [];
    destroyCharts();
    setKpi(el.kpiPrice, "—");
    el.kpiPriceMeta.textContent = "No data loaded";
    el.priceRange.textContent = "—";
    el.chartEmpty.hidden = false;
    el.chartEmpty.textContent = message;
    resetIndicators();
  }

  function resetForecastPanel() {
    setKpi(el.kpiDirection, "—");
    el.kpiDirectionMeta.textContent = "Awaiting sync";
    setKpi(el.kpiConfidence, "—");
    el.kpiConfidenceMeta.textContent = "Predicted-class probability";
    setKpi(el.kpiMove, "—");
    el.kpiMoveMeta.textContent = "Regressor estimate";
    setKpi(el.kpiAccuracy, "—");
    el.kpiAccuracyMeta.textContent = "Classification holdout";

    for (const node of [
      el.metricAccuracy,
      el.metricPrecision,
      el.metricRecall,
      el.metricF1,
      el.metricRmse,
      el.metricMae,
      el.metricR2,
    ]) {
      setText(node, "—");
    }
    el.metricSamples.textContent = "No model run yet";
    el.metricTrained.textContent = "—";

    el.historyBody.replaceChildren();
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 7;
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
    el.rsiMarker.hidden = true;
    el.rsiMarker.style.left = "0%";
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

    if (isNumber(rsi)) {
      const position = Math.max(0, Math.min(100, Number(rsi)));
      el.rsiMarker.hidden = false;
      el.rsiMarker.style.left = `${position}%`;
    } else {
      el.rsiMarker.hidden = true;
    }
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
    el.kpiPriceMeta.textContent = `${market.asset.name} · ${timeframeLabel(market.timeframe)} · ${rows.length} bars`;
    el.priceRange.textContent = `Close ${formatPrice(latest.close)} · ${formatShortDate(latest.timestamp)}`;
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
    const expected = Number(prediction.predicted_pct_change_percent);
    const label = prediction.direction_label
      || (Number(prediction.direction_probability) <= 0.52
        ? "neutral"
        : prediction.direction === "up" ? "up" : "down");
    const labelText = label === "up" ? "Up" : label === "down" ? "Down" : "Neutral";

    setKpi(el.kpiDirection, labelText, directionTone(label));
    el.kpiDirectionMeta.textContent =
      `Target ${formatTarget(prediction.target_timestamp)} · P(up) ${formatPercent(probabilityUp)}`;

    setKpi(el.kpiConfidence, formatPercent(confidence));
    el.kpiConfidenceMeta.textContent = "Neutral at or below 52%";

    setKpi(
      el.kpiMove,
      formatSignedPercent(expected),
      expected >= 0 ? "up" : "down"
    );
    el.kpiMoveMeta.textContent = "Regressor estimate · next bar";

    setKpi(el.kpiAccuracy, formatPctOrDash(metrics.accuracy));
    el.kpiAccuracyMeta.textContent = "Classification holdout";

    setText(el.metricAccuracy, formatPctOrDash(metrics.accuracy));
    setText(el.metricPrecision, formatPctOrDash(metrics.precision));
    setText(el.metricRecall, formatPctOrDash(metrics.recall));
    setText(el.metricF1, formatPctOrDash(metrics.f1_score));
    setText(el.metricRmse, isNumber(metrics.rmse) ? formatPercent(Number(metrics.rmse) * 100, 2) : "—");
    setText(el.metricMae, isNumber(metrics.mae) ? formatPercent(Number(metrics.mae) * 100, 2) : "—");
    setText(
      el.metricR2,
      isNumber(metrics.r2_score) ? Number(metrics.r2_score).toFixed(3) : "—"
    );

    el.metricSamples.textContent =
      `${metrics.train_samples ?? "—"} train · ${metrics.test_samples ?? "—"} test rows`;
    el.metricTrained.textContent = metrics.trained_at
      ? `Trained ${formatDateTime(metrics.trained_at)}`
      : "—";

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
      cell.colSpan = 7;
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

      const predicted = Number(item.predicted_pct_change_percent);
      row.appendChild(
        cellNode(
          formatSignedPercent(predicted),
          predicted >= 0 ? "percent-up" : "percent-down"
        )
      );

      const actual = item.actual_pct_change_percent;
      row.appendChild(
        cellNode(
          actual === null || actual === undefined ? "—" : formatSignedPercent(Number(actual)),
          actual === null || actual === undefined
            ? ""
            : Number(actual) >= 0 ? "percent-up" : "percent-down"
        )
      );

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
    backgroundColor: "#ffffff",
    titleColor: "#18212c",
    bodyColor: "#5b6776",
    borderColor: "#e2e5ea",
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

  function baseOptions(extra = {}) {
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
          border: { color: "#e2e5ea" },
          ticks: {
            color: "#7c8795",
            maxTicksLimit: 8,
            maxRotation: 0,
            autoSkip: true,
            font: { size: 10 },
          },
        },
        y: {
          grid: { color: "#eef0f3" },
          border: { display: false },
          ticks: {
            color: "#7c8795",
            font: { size: 10 },
            callback: (value) => formatPrice(value),
          },
        },
      },
      ...extra,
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

  function overlayDataset(label, data, colour, options = {}) {
    return {
      label,
      data,
      borderColor: colour,
      borderWidth: options.borderWidth ?? 1.4,
      borderDash: options.borderDash,
      pointRadius: 0,
      pointHoverRadius: 3,
      fill: false,
      tension: 0.16,
      spanGaps: true,
      hidden: Boolean(options.hidden),
      order: options.order ?? 1,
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

    const datasets = [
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
        order: 3,
      },
      overlayDataset(
        "SMA 20",
        rows.map((row) => row.sma_20),
        "#d97706",
        { hidden: !state.prefs.sma20, order: 2 }
      ),
      overlayDataset(
        "EMA 12",
        rows.map((row) => row.ema_12),
        "#7c3aed",
        { hidden: !state.prefs.ema12, order: 2 }
      ),
      overlayDataset(
        "SMA 50",
        rows.map((row) => row.sma_50),
        "#0f766e",
        { hidden: !state.prefs.sma50, order: 2 }
      ),
      overlayDataset(
        "Bollinger upper",
        rows.map((row) => row.bb_upper),
        "#9aa4b1",
        { hidden: !state.prefs.bollinger, borderDash: [4, 4], order: 1 }
      ),
      overlayDataset(
        "Bollinger lower",
        rows.map((row) => row.bb_lower),
        "#9aa4b1",
        { hidden: !state.prefs.bollinger, borderDash: [4, 4], order: 1 }
      ),
    ];

    state.charts.price = new Chart(el.priceChart.getContext("2d"), {
      type: "line",
      data: { labels, datasets },
      options: baseOptions(),
      plugins: [candlePlugin(rows)],
    });
  }

  function renderRsiChart() {
    if (state.charts.rsi) {
      state.charts.rsi.destroy();
      state.charts.rsi = null;
    }
    if (!state.rows.length || !state.prefs.rsi) return;

    const rows = state.rows;
    const labels = rows.map((row) => formatChartLabel(row.timestamp));
    const thresholds = rows.map(() => 70);
    const lowerThresholds = rows.map(() => 30);

    state.charts.rsi = new Chart(el.rsiChart.getContext("2d"), {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "RSI",
            data: rows.map((row) => row.rsi_14),
            borderColor: ACCENT,
            borderWidth: 1.5,
            pointRadius: 0,
            pointHoverRadius: 3,
            fill: false,
            tension: 0.16,
            spanGaps: true,
            order: 3,
          },
          {
            label: "70",
            data: thresholds,
            borderColor: "#cbd2dc",
            borderWidth: 1,
            borderDash: [4, 4],
            pointRadius: 0,
            fill: false,
            order: 1,
          },
          {
            label: "30",
            data: lowerThresholds,
            borderColor: "#cbd2dc",
            borderWidth: 1,
            borderDash: [4, 4],
            pointRadius: 0,
            fill: false,
            order: 1,
          },
        ],
      },
      options: baseOptions({
        scales: {
          x: {
            grid: { display: false },
            border: { color: "#e2e5ea" },
            ticks: {
              color: "#7c8795",
              maxTicksLimit: 8,
              maxRotation: 0,
              autoSkip: true,
              font: { size: 10 },
            },
          },
          y: {
            min: 0,
            max: 100,
            grid: { color: "#eef0f3" },
            border: { display: false },
            ticks: {
              color: "#7c8795",
              stepSize: 25,
              font: { size: 10 },
              callback: (value) => `${value}`,
            },
          },
        },
      }),
    });
  }

  function renderMacdChart() {
    if (state.charts.macd) {
      state.charts.macd.destroy();
      state.charts.macd = null;
    }
    if (!state.rows.length || !state.prefs.macd) return;

    const rows = state.rows;
    const labels = rows.map((row) => formatChartLabel(row.timestamp));
    const histogram = rows.map((row) => row.macd_hist);
    const histogramColours = histogram.map((value) =>
      Number(value) >= 0 ? "rgba(19, 114, 77, 0.35)" : "rgba(180, 35, 24, 0.35)"
    );

    state.charts.macd = new Chart(el.macdChart.getContext("2d"), {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            type: "bar",
            label: "Histogram",
            data: histogram,
            backgroundColor: histogramColours,
            borderWidth: 0,
            barPercentage: 0.7,
            categoryPercentage: 0.8,
            order: 2,
          },
          {
            type: "line",
            label: "MACD",
            data: rows.map((row) => row.macd),
            borderColor: ACCENT,
            borderWidth: 1.4,
            pointRadius: 0,
            pointHoverRadius: 3,
            fill: false,
            tension: 0.16,
            spanGaps: true,
            order: 1,
          },
          {
            type: "line",
            label: "Signal",
            data: rows.map((row) => row.macd_signal),
            borderColor: "#d97706",
            borderWidth: 1.2,
            borderDash: [4, 3],
            pointRadius: 0,
            pointHoverRadius: 3,
            fill: false,
            tension: 0.16,
            spanGaps: true,
            order: 1,
          },
        ],
      },
      options: baseOptions(),
    });
  }

  function renderCharts() {
    if (!state.rows.length) {
      destroyCharts();
      return;
    }
    syncToggleState();
    renderPriceChart();
    renderRsiChart();
    renderMacdChart();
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

      renderQuickPicks();
    } catch {
      el.quickAssets.innerHTML = '<span class="quick-placeholder">Universe unavailable.</span>';
    }
  }

  function renderQuickPicks() {
    const picks = state.universe
      .filter((asset) => asset.quick_pick)
      .sort((a, b) => (a.quick_pick_order ?? 0) - (b.quick_pick_order ?? 0));

    el.quickAssets.replaceChildren();
    if (!picks.length) {
      const span = document.createElement("span");
      span.className = "quick-placeholder";
      span.textContent = "No quick picks configured.";
      el.quickAssets.appendChild(span);
      return;
    }

    for (const asset of picks) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "chip";
      button.textContent = asset.symbol;
      button.title = `${asset.name} · ${asset.asset_type}`;
      button.dataset.symbol = asset.symbol;
      if (asset.symbol === state.symbol) button.classList.add("active");
      button.addEventListener("click", () => selectAsset(asset.symbol));
      el.quickAssets.appendChild(button);
    }
  }

  function markActiveChip() {
    for (const chip of el.quickAssets.querySelectorAll(".chip")) {
      chip.classList.toggle("active", chip.dataset.symbol === state.symbol);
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
    markActiveChip();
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
    markActiveChip();
    setChartTitle();
    setLoading(true);
    setFormStatus(`Syncing ${symbol} (${timeframe}) and training Random Forest models…`, "working");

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

  for (const button of document.querySelectorAll("[data-overlay]")) {
    button.addEventListener("click", () => {
      const key = button.dataset.overlay;
      state.prefs[key] = !state.prefs[key];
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
