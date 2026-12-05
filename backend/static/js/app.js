(() => {
  "use strict";

  const state = {
    symbol: "AAPL",
    timeframe: "1d",
    chart: null,
    loading: false,
    toastTimer: null,
  };

  const el = {
    form: document.getElementById("forecast-form"),
    symbolInput: document.getElementById("symbol-input"),
    timeframeSelect: document.getElementById("timeframe-select"),
    syncButton: document.getElementById("sync-button"),
    formStatus: document.getElementById("form-status"),
    quickAssets: document.getElementById("quick-assets"),
    apiStatus: document.getElementById("api-status"),
    apiStatusText: document.getElementById("api-status-text"),
    chartTitle: document.getElementById("chart-title"),
    chartEmpty: document.getElementById("chart-empty"),
    chartCanvas: document.getElementById("price-chart"),
    historyBody: document.getElementById("history-body"),
    toast: document.getElementById("toast"),
    kpiPrice: document.getElementById("kpi-price"),
    kpiPriceMeta: document.getElementById("kpi-price-meta"),
    kpiDirection: document.getElementById("kpi-direction"),
    kpiDirectionMeta: document.getElementById("kpi-direction-meta"),
    kpiConfidence: document.getElementById("kpi-confidence"),
    kpiConfidenceMeta: document.getElementById("kpi-confidence-meta"),
    kpiMove: document.getElementById("kpi-move"),
    kpiMoveMeta: document.getElementById("kpi-move-meta"),
    kpiAccuracy: document.getElementById("kpi-accuracy"),
    kpiF1: document.getElementById("kpi-f1"),
    metricAccuracy: document.getElementById("metric-accuracy"),
    metricPrecision: document.getElementById("metric-precision"),
    metricRecall: document.getElementById("metric-recall"),
    metricF1: document.getElementById("metric-f1"),
    metricRmse: document.getElementById("metric-rmse"),
    metricMae: document.getElementById("metric-mae"),
    metricR2: document.getElementById("metric-r2"),
    metricSamples: document.getElementById("metric-samples"),
    metricTrained: document.getElementById("metric-trained"),
  };

  const priceFormatter = new Intl.NumberFormat(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
  });

  const dailyFormatter = new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    timeZone: "UTC",
  });

  const dateTimeFormatter = new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });

  const hourlyFormatter = new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });

  const timeframeLabel = (timeframe) => (timeframe === "1h" ? "Hourly" : "Daily");

  const formatPrice = (value) =>
    value === null || value === undefined || Number.isNaN(Number(value))
      ? "—"
      : priceFormatter.format(Number(value));

  const formatPercent = (value, digits = 1) =>
    value === null || value === undefined || Number.isNaN(Number(value))
      ? "—"
      : `${Number(value).toFixed(digits)}%`;

  const formatSignedPercent = (value, digits = 2) => {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
    const number = Number(value);
    return `${number > 0 ? "+" : ""}${number.toFixed(digits)}%`;
  };

  const formatShortDate = (value) => {
    if (!value) return "—";
    const datePart = String(value).slice(0, 10);
    const parts = datePart.split("-").map(Number);
    if (parts.length !== 3 || parts.some(Number.isNaN)) return "—";
    return dailyFormatter.format(new Date(Date.UTC(parts[0], parts[1] - 1, parts[2])));
  };

  const formatDateTime = (value) => {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "—" : dateTimeFormatter.format(date);
  };

  const formatChartLabel = (value) => {
    if (!value) return "";
    if (state.timeframe === "1d") return formatShortDate(value);
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "" : hourlyFormatter.format(date);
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

  function setStatus(kind, text) {
    el.apiStatus.className = `status-pill status-${kind}`;
    el.apiStatusText.textContent = text;
  }

  function setFormStatus(message, tone = "info") {
    el.formStatus.textContent = message;
    el.formStatus.dataset.tone = tone;
  }

  function showToast(message, tone = "info") {
    window.clearTimeout(state.toastTimer);
    el.toast.textContent = message;
    el.toast.className = `toast ${tone}`;
    el.toast.hidden = false;
    state.toastTimer = window.setTimeout(() => {
      el.toast.hidden = true;
    }, 5200);
  }

  function setLoading(isLoading) {
    state.loading = isLoading;
    el.syncButton.disabled = isLoading;
    el.syncButton.classList.toggle("loading", isLoading);
    el.syncButton.querySelector(".button-label").textContent = isLoading
      ? "Working…"
      : "Sync & Forecast";
  }

  function setChartTitle() {
    el.chartTitle.textContent = `${state.symbol} · ${timeframeLabel(state.timeframe)}`;
  }

  function showChartEmpty(message) {
    if (state.chart) {
      state.chart.destroy();
      state.chart = null;
    }
    el.chartEmpty.textContent = message;
    el.chartEmpty.hidden = false;
  }

  function resetMarketPanel(message = "Run a sync to load price history.") {
    setKpi(el.kpiPrice, "—");
    el.kpiPriceMeta.textContent = "No data loaded";
    showChartEmpty(message);
  }

  function resetForecastPanel() {
    setKpi(el.kpiDirection, "—");
    el.kpiDirectionMeta.textContent = "Awaiting sync";
    setKpi(el.kpiConfidence, "—");
    el.kpiConfidenceMeta.textContent = "Predicted-class probability";
    setKpi(el.kpiMove, "—");
    el.kpiMoveMeta.textContent = "Regression estimate";
    setKpi(el.kpiAccuracy, "—");
    setKpi(el.kpiF1, "—");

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

  function renderMarket(market) {
    const rows = market.data || [];
    const latest = rows[rows.length - 1];

    if (latest) {
      setKpi(el.kpiPrice, formatPrice(latest.close));
      el.kpiPriceMeta.textContent = `${market.asset.name} · ${timeframeLabel(market.timeframe)}`;
    }

    renderChart(rows);
  }

  function renderForecast(forecast) {
    const prediction = forecast.prediction;
    const metrics = forecast.model_metrics || {};
    const direction = prediction.direction === "up" ? "up" : "down";
    const confidence = Number(prediction.direction_probability) * 100;
    const probabilityUp = Number(prediction.probability_up) * 100;
    const expected = Number(prediction.predicted_pct_change_percent);

    setText(
      el.kpiDirection,
      direction === "up" ? "Up" : "Down",
      `kpi-value ${direction}`
    );
    el.kpiDirectionMeta.textContent = `Target ${formatShortDate(prediction.target_timestamp)} · P(up) ${formatPercent(probabilityUp)}`;

    setKpi(el.kpiConfidence, formatPercent(confidence));
    el.kpiConfidenceMeta.textContent = "Predicted-class probability";

    setKpi(
      el.kpiMove,
      formatSignedPercent(expected),
      expected >= 0 ? "up" : "down"
    );
    el.kpiMoveMeta.textContent = "Regression estimate · next bar";

    setKpi(el.kpiAccuracy, formatPercent(Number(metrics.accuracy) * 100));
    setKpi(el.kpiF1, formatPercent(Number(metrics.f1_score) * 100));

    setText(el.metricAccuracy, formatPercent(Number(metrics.accuracy) * 100));
    setText(el.metricPrecision, formatPercent(Number(metrics.precision) * 100));
    setText(el.metricRecall, formatPercent(Number(metrics.recall) * 100));
    setText(el.metricF1, formatPercent(Number(metrics.f1_score) * 100));
    setText(el.metricRmse, formatPercent(Number(metrics.rmse) * 100, 2));
    setText(el.metricMae, formatPercent(Number(metrics.mae) * 100, 2));
    setText(
      el.metricR2,
      metrics.r2_score === null || metrics.r2_score === undefined
        ? "—"
        : Number(metrics.r2_score).toFixed(3)
    );

    el.metricSamples.textContent = `${metrics.train_samples ?? "—"} train · ${metrics.test_samples ?? "—"} test rows`;
    el.metricTrained.textContent = metrics.trained_at
      ? `Trained ${formatDateTime(metrics.trained_at)}`
      : "—";

    renderHistory(forecast.history || []);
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
      row.appendChild(cellNode(formatShortDate(item.base_timestamp)));
      row.appendChild(cellNode(formatShortDate(item.target_timestamp)));

      const directionCell = document.createElement("td");
      const badge = document.createElement("span");
      badge.className = `badge ${item.direction}`;
      badge.textContent = item.direction;
      directionCell.appendChild(badge);
      row.appendChild(directionCell);

      row.appendChild(cellNode(formatPercent(Number(item.direction_probability) * 100)));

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
          actual === null || actual === undefined ? "" : Number(actual) >= 0 ? "percent-up" : "percent-down"
        )
      );

      row.appendChild(cellNode(formatDateTime(item.created_at)));
      el.historyBody.appendChild(row);
    }
  }

  function cellNode(text, className = "") {
    const cell = document.createElement("td");
    cell.textContent = text;
    if (className) cell.className = className;
    return cell;
  }

  function renderChart(rows) {
    if (!rows.length) {
      showChartEmpty("Run a sync to load price history.");
      return;
    }

    if (typeof Chart === "undefined") {
      showChartEmpty("Chart.js could not be loaded.");
      return;
    }

    el.chartEmpty.hidden = true;

    const labels = rows.map((row) => formatChartLabel(row.timestamp));
    const close = rows.map((row) => row.close);
    const sma20 = rows.map((row) => row.sma_20);
    const ema12 = rows.map((row) => row.ema_12);
    const upper = rows.map((row) => row.bb_upper);
    const lower = rows.map((row) => row.bb_lower);

    const context = el.chartCanvas.getContext("2d");
    const gradient = context.createLinearGradient(0, 0, 0, 390);
    gradient.addColorStop(0, "rgba(56, 189, 248, 0.26)");
    gradient.addColorStop(1, "rgba(56, 189, 248, 0)");

    if (state.chart) state.chart.destroy();

    state.chart = new Chart(context, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Close",
            data: close,
            borderColor: "#38bdf8",
            backgroundColor: gradient,
            borderWidth: 2,
            pointRadius: 0,
            pointHoverRadius: 4,
            fill: true,
            tension: 0.18,
            spanGaps: true,
          },
          {
            label: "SMA 20",
            data: sma20,
            borderColor: "#f59e0b",
            borderWidth: 1.5,
            pointRadius: 0,
            fill: false,
            tension: 0.18,
            spanGaps: true,
          },
          {
            label: "EMA 12",
            data: ema12,
            borderColor: "#a78bfa",
            borderWidth: 1.5,
            pointRadius: 0,
            fill: false,
            tension: 0.18,
            spanGaps: true,
          },
          {
            label: "Bollinger upper",
            data: upper,
            borderColor: "rgba(148, 163, 184, 0.55)",
            borderWidth: 1,
            borderDash: [5, 5],
            pointRadius: 0,
            fill: false,
            tension: 0.18,
            spanGaps: true,
          },
          {
            label: "Bollinger lower",
            data: lower,
            borderColor: "rgba(148, 163, 184, 0.55)",
            borderWidth: 1,
            borderDash: [5, 5],
            pointRadius: 0,
            fill: "-1",
            backgroundColor: "rgba(148, 163, 184, 0.06)",
            tension: 0.18,
            spanGaps: true,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 350 },
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: "rgba(2, 6, 23, 0.94)",
            borderColor: "rgba(148, 163, 184, 0.25)",
            borderWidth: 1,
            padding: 11,
            titleColor: "#e2e8f0",
            bodyColor: "#94a3b8",
            callbacks: {
              label: (item) =>
                `${item.dataset.label}: ${formatPrice(item.parsed.y)}`,
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: {
              color: "#64748b",
              maxTicksLimit: 8,
              maxRotation: 0,
              font: { size: 10 },
            },
          },
          y: {
            grid: { color: "rgba(148, 163, 184, 0.09)" },
            ticks: {
              color: "#94a3b8",
              font: { size: 10 },
              callback: (value) => formatPrice(value),
            },
          },
        },
      },
    });
  }

  async function loadAssets() {
    try {
      const payload = await api("/api/assets");
      const assets = payload.assets || [];
      el.quickAssets.replaceChildren();

      if (!assets.length) {
        const span = document.createElement("span");
        span.className = "quick-placeholder";
        span.textContent = "No tracked assets yet.";
        el.quickAssets.appendChild(span);
        return;
      }

      for (const asset of assets) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "chip";
        button.textContent = asset.symbol;
        button.title = `${asset.name} · ${asset.asset_type}`;
        if (asset.symbol === state.symbol) button.classList.add("active");
        button.addEventListener("click", () => selectAsset(asset.symbol));
        el.quickAssets.appendChild(button);
      }
    } catch {
      el.quickAssets.innerHTML = '<span class="quick-placeholder">Assets unavailable.</span>';
    }
  }

  function markActiveChip() {
    for (const chip of el.quickAssets.querySelectorAll(".chip")) {
      chip.classList.toggle("active", chip.textContent === state.symbol);
    }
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
        showToast(failure.message, "error");
      }
    } else if (failure && failure.status === 404) {
      setFormStatus(
        `No saved ${timeframe} data for ${symbol}. Run "Sync & Forecast" to download it.`,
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

    const symbol = el.symbolInput.value.trim().toUpperCase();
    if (!symbol) {
      setFormStatus("Enter a ticker symbol first.", "error");
      return;
    }

    const timeframe = el.timeframeSelect.value;
    state.symbol = symbol;
    state.timeframe = timeframe;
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
      await Promise.all([refresh({ silent: false }), loadAssets()]);
      showToast(`Forecast updated for ${symbol} (${timeframe}).`, "success");
    } catch (error) {
      setFormStatus(error.message, "error");
      showToast(error.message, "error");
    } finally {
      setLoading(false);
    }
  }

  el.form.addEventListener("submit", handleSubmit);

  el.timeframeSelect.addEventListener("change", () => {
    if (state.loading) return;
    state.timeframe = el.timeframeSelect.value;
    setChartTitle();
    refresh({ silent: true });
  });

  document.addEventListener("DOMContentLoaded", async () => {
    await checkHealth();
    await loadAssets();
    await refresh({ silent: true });
  });
})();
