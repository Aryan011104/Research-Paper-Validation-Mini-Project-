(() => {
  "use strict";

  const form = document.getElementById("check-form");
  const doiInput = document.getElementById("doi-input");
  const checkButton = document.getElementById("check-button");
  const exampleButton = document.getElementById("example-button");
  const resultPanel = document.getElementById("result");
  const resultStatus = document.getElementById("result-status");
  const resultMessage = document.getElementById("result-message");
  const resultDetails = document.getElementById("result-details");
  const recordLink = document.getElementById("record-link");

  const statusLabels = {
    published_by_ieee: "Published by IEEE",
    other_publisher: "Published by another publisher",
    details_mismatch: "Paper details mismatch",
    unable_to_verify: "Unable to verify",
    lookup_unavailable: "Lookup temporarily unavailable",
    invalid_input: "Invalid DOI",
  };

  function showMessage(status, label, message) {
    resultPanel.hidden = false;
    resultPanel.dataset.status = status;
    resultPanel.setAttribute("aria-busy", "false");
    resultStatus.textContent = label;
    resultMessage.textContent = message;
  }

  function clearResult() {
    resultPanel.hidden = true;
    resultPanel.removeAttribute("data-status");
    resultStatus.textContent = "";
    resultMessage.textContent = "";
    resultDetails.replaceChildren();
    resultDetails.hidden = true;
    recordLink.removeAttribute("href");
    recordLink.hidden = true;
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

  function validHttpsUrl(value) {
    if (typeof value !== "string") {
      return null;
    }
    try {
      const url = new URL(value);
      if (url.protocol === "https:" && url.hostname) {
        return url.href;
      }
    } catch {
      return null;
    }
    return null;
  }

  function displayResponse(data) {
    const status = data && typeof data.status === "string" ? data.status : "unable_to_verify";
    const label = statusLabels[status] || statusLabels.unable_to_verify;
    const message = data && typeof data.message === "string"
      ? data.message
      : "The checker returned an incomplete response. Please try again.";
    showMessage(status, label, message);

    resultDetails.replaceChildren();
    addDetail("Title", data.title);
    addDetail("Authors", data.authors);
    addDetail("Publisher", data.publisher);
    addDetail("DOI", data.doi);
    addDetail("Metadata source", data.source_name);
    resultDetails.hidden = resultDetails.childElementCount === 0;

    const sourceUrl = validHttpsUrl(data.source_url);
    if (sourceUrl) {
      recordLink.href = sourceUrl;
      recordLink.hidden = false;
    } else {
      recordLink.hidden = true;
      recordLink.removeAttribute("href");
    }
  }

  exampleButton.addEventListener("click", () => {
    doiInput.value = "10.1109/5.726791";
    doiInput.focus();
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (checkButton.disabled) {
      return;
    }

    const doi = doiInput.value.trim();
    if (!doi) {
      clearResult();
      showMessage("invalid_input", statusLabels.invalid_input, "Enter a DOI or doi.org link to check.");
      doiInput.focus();
      return;
    }

    clearResult();
    resultPanel.hidden = false;
    resultPanel.dataset.status = "loading";
    resultPanel.setAttribute("aria-busy", "true");
    resultStatus.textContent = "Checking paper…";
    resultMessage.textContent = "";
    checkButton.disabled = true;
    exampleButton.disabled = true;

    try {
      const response = await fetch("/api/check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ doi }),
      });
      const data = await response.json();
      displayResponse(data);
    } catch {
      showMessage(
        "connection_error",
        "Connection problem",
        "Could not connect to the checker. Check that the Flask server is running, then edit the DOI and try again.",
      );
    } finally {
      checkButton.disabled = false;
      exampleButton.disabled = false;
    }
  });
})();
