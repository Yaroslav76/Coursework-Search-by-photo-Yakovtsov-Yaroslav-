"use strict";

const elements = Object.fromEntries(
  ["open", "file", "status", "result", "filename", "preview", "properties", "exif",
   "empty-exif", "gps-option", "empty-gps", "show-gps", "gps", "json", "csv",
   "palette", "palette-status", "swatches", "recognize", "recognition-status", "predictions"]
    .map(id => [id, document.getElementById(id)])
);
const gpsKeys = [["latitude", "Широта"], ["longitude", "Долгота"]];
let current = null;
let activeRequest = null;
let currentFile = null;
let recognitionRequest = null;
const scoreFormat = new Intl.NumberFormat("ru", {style: "percent", maximumFractionDigits: 1});

function showStatus(message, error = false) {
  elements.status.textContent = message;
  elements.status.classList.toggle("error", error);
  elements.status.setAttribute("role", error ? "alert" : "status");
}

function showRows(container, pairs) {
  container.replaceChildren(...pairs.map(([label, value]) => {
    const row = document.createElement("div");
    const term = document.createElement("dt");
    const definition = document.createElement("dd");
    term.textContent = label;
    definition.textContent = value;
    row.append(term, definition);
    return row;
  }));
}

function fileRows(file) {
  return [
    ["Имя файла", file.name], ["Формат", file.format],
    ["Ширина, px", file.width], ["Высота, px", file.height],
    ["Размер, байт", file.size_bytes], ["Цветовой режим", file.color_mode],
  ];
}

function showGps() {
  const visible = Boolean(current && elements["show-gps"].checked && "latitude" in current.gps);
  elements.gps.hidden = !visible;
  showRows(elements.gps, visible
    ? gpsKeys.map(([key, label]) => [label, current.gps[key].toFixed(6)])
    : []);
}

function showResult(report) {
  const {file, exif, gps, exif_present: hasExif} = report;
  elements.filename.textContent = file.name;
  elements.preview.src = "data:image/jpeg;base64," + report.preview_jpeg;
  showRows(elements.properties, fileRows(file).slice(1));
  showRows(elements.exif, exif.map(({label, value}) => [label, value]));
  elements["empty-exif"].textContent = hasExif
    ? "В EXIF нет параметров съёмки из поддерживаемого списка."
    : "В файле нет доступного EXIF.";
  elements["empty-exif"].hidden = exif.length > 0;
  elements["gps-option"].hidden = !("latitude" in gps);
  elements["empty-gps"].hidden = !elements["gps-option"].hidden;
  elements["show-gps"].checked = false;
  showGps();
  elements.result.hidden = false;
}

async function analyze(file) {
  activeRequest?.abort();
  resetRecognition();
  paletteRequest?.abort();
  elements.palette.disabled = false;
  elements.swatches.replaceChildren();
  elements["palette-status"].textContent = "";
  current = null;
  elements.result.hidden = true;
  elements.preview.removeAttribute("src");
  elements["show-gps"].checked = false;
  showGps();
  if (file.size > 24 * 1024 * 1024) {
    showStatus("Размер файла превышает 24 МиБ.", true);
    return;
  }
  const request = new AbortController();
  activeRequest = request;
  showStatus("Читаем файл…");
  try {
    const response = await fetch("/api/metadata?" + new URLSearchParams({name: file.name}), {
      method: "POST", body: file, headers: {"X-PhotoMeta": "1"}, signal: request.signal,
    });
    const payload = await response.json();
    if (request.signal.aborted) return;
    if (!response.ok) {
      showStatus(payload.error || "Не удалось обработать файл.", true);
      return;
    }
    current = payload;
    currentFile = file;
    showResult(payload);
    showStatus("Файл обработан.");
  } catch (error) {
    if (!request.signal.aborted) showStatus("Нет связи с PhotoMeta. Проверьте запуск программы.", true);
  }
}

function setRecognitionStatus(message, error = false) {
  const status = elements["recognition-status"];
  status.textContent = message;
  status.classList.toggle("error", error);
}

function resetRecognition() {
  recognitionRequest?.abort();
  currentFile = null;
  elements.recognize.disabled = false;
  elements.predictions.replaceChildren();
  elements.predictions.hidden = true;
  setRecognitionStatus("");
}

async function recognize() {
  if (!currentFile || elements.recognize.disabled) return;
  const request = new AbortController();
  recognitionRequest = request;
  elements.recognize.disabled = true;
  elements.predictions.hidden = true;
  setRecognitionStatus("Модель анализирует изображение…");

  try {
    const response = await fetch("/api/recognize", {
      method: "POST", body: currentFile, headers: {"X-PhotoMeta": "1"}, signal: request.signal,
    });
    const payload = await response.json();
    if (request.signal.aborted) return;
    if (!response.ok) {
      setRecognitionStatus(payload.error || "Не удалось распознать изображение.", true);
      return;
    }
    showRows(elements.predictions, payload.predictions.map(({label, score}) =>
      [label, scoreFormat.format(score)]
    ));
    elements.predictions.hidden = false;
    setRecognitionStatus("Варианты и оценки модели");
  } catch (error) {
    if (!request.signal.aborted) setRecognitionStatus("Не удалось связаться с PhotoMeta.", true);
  } finally {
    if (!request.signal.aborted) elements.recognize.disabled = false;
  }
}

function csvCell(value) {
  const formula = typeof value === "string" && /^\s*[=+@-]/.test(value);
  const text = formula ? "'" + value : String(value);
  return '"' + text.replaceAll('"', '""') + '"';
}

function exportResult(format) {
  if (!current) return;
  const {file, exif, exif_present: exifPresent, gps} = current;
  const includeGps = elements["show-gps"].checked && "latitude" in gps;
  const report = {file, exif_present: exifPresent, exif};
  if (includeGps) report.gps = gps;

  let body;
  if (format === "json") {
    body = JSON.stringify(report, null, 2) + "\n";
  } else {
    const rows = [
      ["group", "field", "value"],
      ...Object.entries(file).map(([key, value]) => ["file", key, value]),
      ["file", "exif_present", exifPresent],
      ...exif.map(({key, value}) => ["exif", key, value]),
    ];
    if (includeGps) rows.push(...Object.entries(gps).map(([key, value]) => ["gps", key, value]));
    body = "\uFEFF" + rows.map(row => row.map(csvCell).join(",")).join("\r\n") + "\r\n";
  }
  const url = URL.createObjectURL(new Blob([body], {
    type: format === "json" ? "application/json" : "text/csv;charset=utf-8",
  }));
  const link = document.createElement("a");
  const stem = file.name.replace(/\.[^.]+$/, "") || "photo";
  link.download = stem + ".metadata." + format;
  link.href = url;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  showStatus("Отчёт " + format.toUpperCase() + " передан браузеру для скачивания.");
}

elements.open.addEventListener("click", () => elements.file.click());
elements.file.addEventListener("change", () => {
  const file = elements.file.files[0];
  elements.file.value = "";
  if (file) analyze(file);
});
elements["show-gps"].addEventListener("change", showGps);
elements.json.addEventListener("click", () => exportResult("json"));
elements.csv.addEventListener("click", () => exportResult("csv"));

elements.recognize.addEventListener("click", recognize);

let paletteRequest;
elements.palette.addEventListener("click", async () => {
  if (!current || elements.palette.disabled) return;
  const request = new AbortController();
  paletteRequest = request;
  elements.palette.disabled = true;
  const status = elements["palette-status"];
  status.textContent = "Выбираем оттенки…";
  try {
    await elements.preview.decode();
    if (request.signal.aborted) return;
    const sample = document.createElement("canvas");
    sample.width = sample.height = 96;
    const ctx = sample.getContext("2d");
    ctx.drawImage(elements.preview, 0, 0, 96, 96);
    const rgba = ctx.getImageData(0, 0, 96, 96).data;
    const rgb = new Uint8Array(96 * 96 * 3);
    for (let i = 0; i < 96 * 96; i++) rgb.set(rgba.subarray(i * 4, i * 4 + 3), i * 3);
    const response = await fetch("/api/palette", {method: "POST", body: rgb,
      headers: {"X-PhotoMeta": "1"}, signal: request.signal});
    const result = await response.json();
    if (request.signal.aborted) return;
    if (!response.ok) throw new Error(result.error);
    elements.swatches.replaceChildren(...result.colors.map(color => {
      const item = document.createElement("span");
      const chip = document.createElement("canvas");
      chip.width = chip.height = 28;
      const brush = chip.getContext("2d");
      brush.fillStyle = color;
      brush.fillRect(0, 0, 28, 28);
      item.append(chip, color);
      return item;
    }));
    status.textContent = "";
  } catch (error) {
    if (!request.signal.aborted) status.textContent = error.message;
  } finally {
    if (!request.signal.aborted) elements.palette.disabled = false;
  }
});
