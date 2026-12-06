(() => {
  "use strict";

  const formatForm = document.getElementById("format-form");
  const fileInput = document.getElementById("pdf-file-input");
  const dropZone = document.getElementById("pdf-drop-zone");
  const choosePdfButton = document.getElementById("choose-pdf-button");
  const formatSubmit = document.getElementById("format-submit");
  const fileName = document.getElementById("pdf-file-name");
  const uploadError = document.getElementById("pdf-upload-error");
  const formatResult = document.getElementById("format-result");
  const formatResultStatus = document.getElementById("format-result-status");
  const formatProfile = document.getElementById("format-profile");
  const formatFindings = document.getElementById("format-findings");
  const uncheckedSection = document.getElementById("format-unchecked-section");
  const uncheckedList = document.getElementById("format-unchecked");
  const humanReviewSection = document.getElementById("format-human-review-section");
  const humanReviewList = document.getElementById("format-human-review");

  const categoryForm = document.getElementById("category-form");
  const categoryDoi = document.getElementById("category-doi");
  const categoryButton = document.getElementById("category-button");
  const categoryExample = document.getElementById("category-example");
  const categoryOutput = document.getElementById("category-output");
  const categoryValue = document.getElementById("category-value");
  const categoryMessage = document.getElementById("category-message");

  const doiForm = document.getElementById("doi-form");
  const doiInput = document.getElementById("doi-input");
  const doiCheckButton = document.getElementById("doi-check-button");
  const doiExample = document.getElementById("doi-example");
  const doiOutput = document.getElementById("doi-output");
  const verificationResult = document.getElementById("verification-result");
  const verificationValue = document.getElementById("verification-value");
  const verificationMessage = document.getElementById("verification-message");
  const resultDetails = document.getElementById("result-details");
  const recordLink = document.getElementById("record-link");

  let selectedPdf = null;
  let categoryRequestId = 0;
  let doiRequestId = 0;

  const formatStatusLabels = {
    format_issues_found: "Formatting issues found",
    manual_review_needed: "Manual review needed",
    passed_automated_checks: "Passed automated checks",
  };
  const publicationStatusLabels = {
    published_by_ieee: "Published by IEEE",
    other_publisher: "Published by another publisher",
    details_mismatch: "Paper details mismatch",
    unable_to_verify: "Unable to verify",
    lookup_unavailable: "Unable to verify",
    invalid_input: "Invalid DOI",
  };

  function setText(element, value) {
    element.textContent = value === null || value === undefined ? "" : String(value);
  }

  function printable(value) {
    if (typeof value === "string") {
      return value;
    }
    if (value === null || value === undefined) {
      return "Not provided";
    }
    return JSON.stringify(value);
  }

  function appendListItem(list, heading, details) {
    const item = document.createElement("li");
    const title = document.createElement("strong");
    title.textContent = heading;
    item.append(title);
    if (details) {
      const description = document.createElement("p");
      description.textContent = details;
      item.append(description);
    }
    list.append(item);
  }

  function showUploadError(message) {
    setText(uploadError, message);
    uploadError.hidden = !message;
  }

  function selectPdf(file) {
    if (!file) {
      selectedPdf = null;
      setText(fileName, "No PDF selected.");
      formatSubmit.disabled = true;
      return;
    }
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      selectedPdf = null;
      fileInput.value = "";
      setText(fileName, "No PDF selected.");
      formatSubmit.disabled = true;
      showUploadError("Choose a file with a .pdf extension.");
      return;
    }

    selectedPdf = file;
    setText(fileName, file.name);
    formatSubmit.disabled = false;
    showUploadError("");
    formatResult.hidden = true;
  }

  async function readJson(response) {
    let data;
    try {
      data = await response.json();
    } catch {
      throw new Error("The server returned an unreadable response.");
    }
    if (!data || typeof data !== "object") {
      throw new Error("The server returned an invalid response.");
    }
    return data;
  }

  function renderFormatReport(report) {
    formatFindings.replaceChildren();
    uncheckedList.replaceChildren();
    humanReviewList.replaceChildren();

    const status = typeof report.status === "string" ? report.status : "manual_review_needed";
    formatResultStatus.textContent = formatStatusLabels[status] || "Format report";
    formatResultStatus.dataset.status = status;
    setText(
      formatProfile,
      `${report.profile?.name || "IEEE template"} · ${report.page_count ?? "?"} page(s)`,
    );

    for (const finding of Array.isArray(report.findings) ? report.findings : []) {
      const pages = Array.isArray(finding.pages) ? `Page(s) ${finding.pages.join(", ")}` : "";
      const details = [
        finding.status ? `Status: ${finding.status}` : "",
        pages,
        finding.expected ? `Expected: ${printable(finding.expected)}` : "",
        finding.observed !== undefined ? `Observed: ${printable(finding.observed)}` : "",
        finding.suggested_fix ? `Suggested fix: ${printable(finding.suggested_fix)}` : "",
      ].filter(Boolean).join(" · ");
      appendListItem(formatFindings, finding.rule_id || "Finding", details);
    }

    const unchecked = Array.isArray(report.unchecked_items) ? report.unchecked_items : [];
    for (const item of unchecked) {
      const pages = Array.isArray(item.pages) ? `Page(s) ${item.pages.join(", ")} · ` : "";
      appendListItem(uncheckedList, item.rule_id || "Unchecked item", `${pages}${item.reason || ""}`);
    }
    uncheckedSection.hidden = unchecked.length === 0;

    const humanReview = Array.isArray(report.human_review_required)
      ? report.human_review_required
      : [];
    for (const item of humanReview) {
      appendListItem(humanReviewList, item, "");
    }
    humanReviewSection.hidden = humanReview.length === 0;
    formatResult.hidden = false;
  }

  function renderFormatError(data, fallback) {
    formatFindings.replaceChildren();
    uncheckedList.replaceChildren();
    humanReviewList.replaceChildren();
    uncheckedSection.hidden = true;
    humanReviewSection.hidden = true;
    formatResultStatus.textContent = "Could not check this PDF";
    formatResultStatus.dataset.status = "error";
    formatProfile.textContent = data?.error?.message || fallback;
    formatResult.hidden = false;
  }

  choosePdfButton.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", () => selectPdf(fileInput.files[0]));

  for (const eventName of ["dragenter", "dragover"]) {
    dropZone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropZone.classList.add("is-dragging");
    });
  }
  for (const eventName of ["dragleave", "drop"]) {
    dropZone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropZone.classList.remove("is-dragging");
    });
  }
  dropZone.addEventListener("drop", (event) => {
    const file = event.dataTransfer?.files?.[0];
    if (!file) {
      return;
    }
    selectPdf(file);
  });

  formatForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!selectedPdf) {
      showUploadError("Choose a PDF before checking its format.");
      return;
    }

    showUploadError("");
    formatResult.hidden = false;
    formatResult.setAttribute("aria-busy", "true");
    formatResultStatus.textContent = "Checking PDF format…";
    formatProfile.textContent = "The PDF is being analyzed locally.";
    formatFindings.replaceChildren();
    formatSubmit.disabled = true;
    formatSubmit.textContent = "Checking…";

    const formData = new FormData();
    formData.append("file", selectedPdf);
    formData.append("profile", "ieee_conference_proceedings_us_letter");
    try {
      const response = await fetch("/api/format-check", { method: "POST", body: formData });
      const data = await readJson(response);
      if (!response.ok || data.status === "error") {
        renderFormatError(data, "The PDF could not be checked.");
      } else {
        renderFormatReport(data);
      }
    } catch (error) {
      renderFormatError(null, error.message || "The PDF could not be checked.");
    } finally {
      formatResult.setAttribute("aria-busy", "false");
      formatSubmit.disabled = !selectedPdf;
      formatSubmit.textContent = "Check format";
    }
  });

  function showCategory(data) {
    const status = typeof data.status === "string" ? data.status : "";
    categoryOutput.dataset.status = status || "error";
    categoryValue.textContent = status === "classified" || status === "undetermined"
      ? (data.category || "Category undetermined")
      : "Category unavailable";

    const messages = [];
    if (typeof data.message === "string" && data.message) {
      messages.push(data.message);
    }
    if (Array.isArray(data.candidates)) {
      const candidates = data.candidates.filter((candidate) => typeof candidate === "string");
      if (candidates.length > 0) {
        messages.push(`Candidate categories: ${candidates.join(", ")}.`);
      }
    }
    categoryMessage.textContent = messages.join(" ");
  }

  categoryExample.addEventListener("click", () => {
    categoryDoi.value = "10.1109/CVPR.2016.91";
    categoryDoi.focus();
  });

  categoryForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const requestId = ++categoryRequestId;
    const doi = categoryDoi.value.trim();
    categoryButton.disabled = true;
    categoryOutput.hidden = false;
    categoryValue.textContent = "Determining category…";
    categoryMessage.textContent = "";
    categoryOutput.setAttribute("aria-busy", "true");
    try {
      const response = await fetch("/api/category", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ doi }),
      });
      const data = await readJson(response);
      if (requestId === categoryRequestId) {
        showCategory(data);
      }
    } catch {
      if (requestId === categoryRequestId) {
        categoryOutput.dataset.status = "error";
        categoryValue.textContent = "Category unavailable";
        categoryMessage.textContent = "Could not load the research category.";
      }
    } finally {
      if (requestId === categoryRequestId) {
        categoryButton.disabled = false;
        categoryOutput.setAttribute("aria-busy", "false");
      }
    }
  });

  function validHttpsUrl(value) {
    if (typeof value !== "string") {
      return null;
    }
    try {
      const url = new URL(value);
      return url.protocol === "https:" && url.hostname ? url.href : null;
    } catch {
      return null;
    }
  }

  function addDetail(label, value) {
    if (value === null || value === undefined || value === "") {
      return;
    }
    const term = document.createElement("dt");
    const description = document.createElement("dd");
    term.textContent = label;
    description.textContent = Array.isArray(value) ? value.join(", ") : String(value);
    resultDetails.append(term, description);
  }

  function showPublication(data) {
    const status = typeof data.status === "string" ? data.status : "unable_to_verify";
    verificationResult.dataset.status = status;
    verificationValue.textContent = publicationStatusLabels[status] || publicationStatusLabels.unable_to_verify;
    verificationMessage.textContent = typeof data.message === "string" ? data.message : "";

    resultDetails.replaceChildren();
    addDetail("Title", data.title);
    addDetail("Publisher", data.publisher);
    resultDetails.hidden = resultDetails.childElementCount === 0;

    const sourceUrl = validHttpsUrl(data.source_url);
    if (sourceUrl) {
      recordLink.href = sourceUrl;
      recordLink.hidden = false;
    } else {
      recordLink.removeAttribute("href");
      recordLink.hidden = true;
    }
  }

  doiExample.addEventListener("click", () => {
    doiInput.value = "10.1109/5.726791";
    doiInput.focus();
  });

  doiForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const requestId = ++doiRequestId;
    const doi = doiInput.value.trim();
    doiCheckButton.disabled = true;
    doiOutput.hidden = false;
    verificationResult.dataset.status = "loading";
    verificationValue.textContent = "Checking publication…";
    verificationMessage.textContent = "";
    resultDetails.replaceChildren();
    resultDetails.hidden = true;
    recordLink.hidden = true;
    doiOutput.setAttribute("aria-busy", "true");
    try {
      const response = await fetch("/api/check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ doi }),
      });
      const data = await readJson(response);
      if (requestId === doiRequestId) {
        showPublication(data);
      }
    } catch {
      if (requestId === doiRequestId) {
        verificationResult.dataset.status = "connection_error";
        verificationValue.textContent = "Unable to verify";
        verificationMessage.textContent = "Could not load the publication verification.";
      }
    } finally {
      if (requestId === doiRequestId) {
        doiCheckButton.disabled = false;
        doiOutput.setAttribute("aria-busy", "false");
      }
    }
  });
})();
