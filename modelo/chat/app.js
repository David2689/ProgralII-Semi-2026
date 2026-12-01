(() => {
  const API_BASE =
    window.location.protocol === "file:" ? "http://127.0.0.1:8000" : "";

  const form = document.getElementById("converterForm");
  const celsiusInput = document.getElementById("celsiusInput");
  const convertBtn = document.getElementById("convertBtn");
  const btnSpinner = document.getElementById("btnSpinner");
  const btnLabel = document.getElementById("btnLabel");
  const serverStatusBadge = document.getElementById("serverStatusBadge");
  const errorAlert = document.getElementById("errorAlert");
  const resultCard = document.getElementById("resultCard");
  const fahrenheitOutput = document.getElementById("fahrenheitOutput");
  const celsiusEcho = document.getElementById("celsiusEcho");
  const exactFormulaOutput = document.getElementById("exactFormulaOutput");
  const diffOutput = document.getElementById("diffOutput");
  const tempBadge = document.getElementById("tempBadge");
  const presetButtons = document.querySelectorAll(".preset-btn");
  const clearHistoryBtn = document.getElementById("clearHistoryBtn");
  const emptyHistoryText = document.getElementById("emptyHistoryText");
  const historyWrapper = document.getElementById("historyWrapper");
  const historyBody = document.getElementById("historyBody");

  const historyItems = [];
  const MAX_HISTORY = 8;

  function setLoading(isLoading) {
    convertBtn.disabled = isLoading;
    btnSpinner.classList.toggle("d-none", !isLoading);
    btnLabel.textContent = isLoading ? "Consultando..." : "Convertir";
  }

  function showError(message) {
    errorAlert.textContent = message;
    errorAlert.classList.remove("d-none");
  }

  function clearError() {
    errorAlert.textContent = "";
    errorAlert.classList.add("d-none");
  }

  function getTemperatureMeta(celsius) {
    if (celsius <= 5) {
      return {
        panelClass: "temp-cold",
        badgeClass: "text-bg-primary",
        label: "Frío",
      };
    }
    if (celsius <= 22) {
      return {
        panelClass: "temp-mild",
        badgeClass: "text-bg-success",
        label: "Templado",
      };
    }
    if (celsius <= 35) {
      return {
        panelClass: "temp-warm",
        badgeClass: "text-bg-warning",
        label: "Cálido",
      };
    }
    return {
      panelClass: "temp-hot",
      badgeClass: "text-bg-danger",
      label: "Caliente",
    };
  }

  function formatNumber(value, decimals = 2) {
    return Number(value).toLocaleString("es-MX", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
  }

  function renderResult(data) {
    const meta = getTemperatureMeta(data.celsius);

    resultCard.classList.remove(
      "d-none",
      "temp-cold",
      "temp-mild",
      "temp-warm",
      "temp-hot"
    );
    resultCard.classList.add(meta.panelClass);

    tempBadge.className = `badge rounded-pill ${meta.badgeClass}`;
    tempBadge.textContent = meta.label;

    fahrenheitOutput.textContent = `${formatNumber(data.fahrenheit, 4)} °F`;
    celsiusEcho.textContent = `= ${formatNumber(data.celsius, 2)} °C`;
    exactFormulaOutput.textContent = `${formatNumber(data.exact_fahrenheit, 4)} °F`;

    const diff = Math.abs(data.fahrenheit - data.exact_fahrenheit);
    diffOutput.textContent = `${formatNumber(diff, 4)} °F`;
  }

  function renderHistory() {
    historyBody.innerHTML = "";

    if (historyItems.length === 0) {
      emptyHistoryText.classList.remove("d-none");
      historyWrapper.classList.add("d-none");
      clearHistoryBtn.classList.add("d-none");
      return;
    }

    emptyHistoryText.classList.add("d-none");
    historyWrapper.classList.remove("d-none");
    clearHistoryBtn.classList.remove("d-none");

    for (const item of historyItems) {
      const row = document.createElement("tr");

      const celsiusCell = document.createElement("td");
      celsiusCell.textContent = `${formatNumber(item.celsius, 2)} °C`;

      const predictedCell = document.createElement("td");
      predictedCell.className = "fw-semibold";
      predictedCell.textContent = `${formatNumber(item.fahrenheit, 4)} °F`;

      const exactCell = document.createElement("td");
      exactCell.className = "text-muted";
      exactCell.textContent = `${formatNumber(item.exact_fahrenheit, 4)} °F`;

      const timeCell = document.createElement("td");
      timeCell.className = "text-end text-muted";
      timeCell.textContent = item.timestamp;

      row.append(celsiusCell, predictedCell, exactCell, timeCell);
      historyBody.appendChild(row);
    }
  }

  function addToHistory(data) {
    const timestamp = new Date().toLocaleTimeString("es-MX", {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });

    historyItems.unshift({
      celsius: data.celsius,
      fahrenheit: data.fahrenheit,
      exact_fahrenheit: data.exact_fahrenheit,
      timestamp,
    });

    if (historyItems.length > MAX_HISTORY) {
      historyItems.pop();
    }

    renderHistory();
  }

  async function checkServerHealth() {
    try {
      const response = await fetch(`${API_BASE}/api/health`);
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const data = await response.json();
      if (data.loaded) {
        serverStatusBadge.className = "badge rounded-pill text-bg-success";
        serverStatusBadge.textContent = "API Conectada";
      } else {
        serverStatusBadge.className = "badge rounded-pill text-bg-warning";
        serverStatusBadge.textContent = "Modelo sin cargar";
      }
    } catch {
      serverStatusBadge.className = "badge rounded-pill text-bg-danger";
      serverStatusBadge.textContent = "API Desconectada";
    }
  }

  async function convertTemperature(celsiusValue) {
    clearError();
    setLoading(true);

    try {
      const response = await fetch(`${API_BASE}/api/convert`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ celsius: celsiusValue }),
      });

      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.error || `Error del servidor (${response.status})`);
      }

      renderResult(payload);
      addToHistory(payload);
      serverStatusBadge.className = "badge rounded-pill text-bg-success";
      serverStatusBadge.textContent = "API Conectada";
    } catch (error) {
      if (error instanceof TypeError) {
        serverStatusBadge.className = "badge rounded-pill text-bg-danger";
        serverStatusBadge.textContent = "API Desconectada";
        showError(
          "No se pudo conectar con el servidor Python. Asegúrate de iniciar server.py."
        );
      } else {
        showError(error.message || "Ocurrió un error al procesar la conversión.");
      }
    } finally {
      setLoading(false);
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const rawValue = celsiusInput.value.trim();
    const parsed = Number(rawValue);

    if (rawValue === "" || !Number.isFinite(parsed)) {
      showError("Por favor ingresa un número válido en grados Celsius.");
      celsiusInput.focus();
      return;
    }

    convertTemperature(parsed);
  });

  presetButtons.forEach((button) => {
    button.addEventListener("click", () => {
      const presetValue = Number(button.dataset.value);
      celsiusInput.value = String(presetValue);
      convertTemperature(presetValue);
    });
  });

  clearHistoryBtn.addEventListener("click", () => {
    historyItems.length = 0;
    renderHistory();
  });

  checkServerHealth();
})();
