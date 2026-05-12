const form = document.querySelector("#convertForm");
const fileInput = document.querySelector("#imageInput");
const dropZone = document.querySelector("#dropZone");
const fileCount = document.querySelector("#fileCount");
const fileList = document.querySelector("#fileList");
const clearFiles = document.querySelector("#clearFiles");
const qualityInput = document.querySelector("#qualityInput");
const qualityValue = document.querySelector("#qualityValue");
const convertButton = document.querySelector("#convertButton");
const selectionSummary = document.querySelector("#selectionSummary");
const estimateSummary = document.querySelector("#estimateSummary");
const resultPanel = document.querySelector("#resultPanel");
const resultMessage = document.querySelector("#resultMessage");
const downloadLink = document.querySelector("#downloadLink");
const messagePanel = document.querySelector("#messagePanel");
const readyLabel = document.querySelector("#readyLabel");

const MAX_LIST_ITEMS = 5;
const SUPPORTED_EXTENSIONS = new Set(["jpg", "jpeg", "png", "webp"]);
let previousDownloadUrl = "";

function selectedPresets() {
  return [...form.querySelectorAll('input[name="presets"]:checked')];
}

function updateState() {
  const files = [...fileInput.files];
  const presets = selectedPresets();
  const total = files.length * presets.length;

  fileCount.textContent = files.length === 0 ? "未選択" : `${files.length}枚を選択中`;
  clearFiles.disabled = files.length === 0;
  convertButton.disabled = files.length === 0 || presets.length === 0;

  fileList.replaceChildren(
    ...files.slice(0, MAX_LIST_ITEMS).map((file) => {
      const item = document.createElement("li");
      item.textContent = `${file.name} (${formatBytes(file.size)})`;
      return item;
    })
  );

  if (files.length > MAX_LIST_ITEMS) {
    const extra = document.createElement("li");
    extra.textContent = `ほか ${files.length - MAX_LIST_ITEMS}枚`;
    fileList.append(extra);
  }

  if (files.length === 0 || presets.length === 0) {
    selectionSummary.textContent = "画像とプリセットを選択してください";
    estimateSummary.textContent = "変換後はZIPでダウンロードできます";
  } else {
    const categories = [...new Set(presets.map((preset) => preset.dataset.category.replace(/^\d+\.\s*/, "")))];
    selectionSummary.textContent = `${files.length}枚 x ${presets.length}種類 = ${total}ファイル`;
    estimateSummary.textContent = `形式 ${form.elements.format.value.toUpperCase()} / 品質 ${qualityInput.value} / ${categories.join("・")}`;
  }
}

function formatBytes(bytes) {
  if (bytes < 1024 * 1024) {
    return `${Math.max(1, Math.round(bytes / 1024))}KB`;
  }
  return `${(bytes / 1024 / 1024).toFixed(1)}MB`;
}

function isSupportedFile(file) {
  const extension = file.name.split(".").pop().toLowerCase();
  return SUPPORTED_EXTENSIONS.has(extension);
}

function setBusy(isBusy) {
  convertButton.disabled = isBusy || fileInput.files.length === 0 || selectedPresets().length === 0;
  convertButton.classList.toggle("is-loading", isBusy);
  readyLabel.textContent = isBusy ? "変換中" : "準備完了";
}

function showMessage(message, isError = false) {
  messagePanel.hidden = !message;
  messagePanel.textContent = message || "";
  messagePanel.classList.toggle("is-error", isError);
}

function filenameFromResponse(response) {
  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^";]+)"?/i);
  return match ? match[1] : "sns_exports.zip";
}

fileInput.addEventListener("change", () => {
  resultPanel.hidden = true;
  showMessage("");
  updateState();
});

clearFiles.addEventListener("click", () => {
  fileInput.value = "";
  resultPanel.hidden = true;
  showMessage("");
  updateState();
});

qualityInput.addEventListener("input", () => {
  qualityValue.textContent = qualityInput.value;
  updateState();
});

form.addEventListener("change", (event) => {
  if (event.target.name === "presets" || event.target.name === "format") {
    updateState();
  }
});

["dragenter", "dragover"].forEach((eventName) => {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.add("is-dragging");
  });
});

["dragleave", "drop"].forEach((eventName) => {
  dropZone.addEventListener(eventName, () => {
    dropZone.classList.remove("is-dragging");
  });
});

dropZone.addEventListener("drop", (event) => {
  event.preventDefault();
  const droppedFiles = [...event.dataTransfer.files];
  const files = droppedFiles.filter(isSupportedFile);
  if (files.length === 0) {
    showMessage("JPG / PNG / WebP の画像をドロップしてください。", true);
    return;
  }

  if (files.length !== droppedFiles.length) {
    showMessage("未対応形式は除外しました。対応形式は JPG / PNG / WebP です。", true);
  }

  const dataTransfer = new DataTransfer();
  files.forEach((file) => dataTransfer.items.add(file));
  fileInput.files = dataTransfer.files;
  resultPanel.hidden = true;
  if (files.length === droppedFiles.length) {
    showMessage("");
  }
  updateState();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  setBusy(true);
  showMessage("");
  resultPanel.hidden = true;

  try {
    const response = await fetch(form.action, {
      method: "POST",
      body: new FormData(form),
    });

    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.error || "変換に失敗しました。");
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const filename = filenameFromResponse(response);

    if (previousDownloadUrl) {
      URL.revokeObjectURL(previousDownloadUrl);
    }
    previousDownloadUrl = url;

    downloadLink.href = url;
    downloadLink.download = filename;
    resultMessage.textContent = `${filename} を保存できます。`;
    resultPanel.hidden = false;
    downloadLink.click();
  } catch (error) {
    showMessage(error.message, true);
  } finally {
    setBusy(false);
    updateState();
  }
});

updateState();
