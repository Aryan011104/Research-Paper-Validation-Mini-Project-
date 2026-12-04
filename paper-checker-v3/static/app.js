(() => {
  "use strict";

  const form = document.getElementById("check-form");
  const doiInput = document.getElementById("doi-input");
  const exampleButton = document.getElementById("example-button");
  const resultPanel = document.getElementById("result");
  const categoryResult = document.getElementById("category-result");
  const categoryValue = document.getElementById("category-value");
  const categoryMessage = document.getElementById("category-message");
  const verificationResult = document.getElementById("verification-result");
  const verificationValue = document.getElementById("verification-value");
  const verificationMessage = document.getElementById("verification-message");
  const resultDetails = document.getElementById("result-details");
  const recordLink = document.getElementById("record-link");
  let currentSearch = 0;

  const statusLabels = {
    published_by_ieee: "Published by IEEE",
    other_publisher: "Published by another publisher",
    details_mismatch: "Paper details mismatch",
    unable_to_verify: "Unable to verify",
    lookup_unavailable: "Unable to verify",
    invalid_input: "Invalid DOI",
  };

  function clearResult() {
    resultDetails.replaceChildren();
    resultDetails.hidden = true;
    recordLink.removeAttribute("href");
    recordLink.hidden = true;
    categoryMessage.textContent = "";
    categoryMessage.hidden = true;
    verificationMessage.textContent = "";
    verificationMessage.hidden = true;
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

  async function postJson(endpoint, doi) {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ doi }),
    });
    const data = await response.json();
    if (!data || typeof data !== "object") {
      throw new Error("The checker returned an invalid response.");
    }
    return data;
  }

  function showCategory(data) {
    const status = typeof data.status === "string" ? data.status : "";
    categoryResult.dataset.status = status || "error";
    if (status === "classified" || status === "undetermined") {
      categoryValue.textContent = typeof data.category === "string"
        ? data.category
        : "Category undetermined";
    } else {
      categoryValue.textContent = "Category unavailable";
    }

    const categoryMessages = [];
    if (typeof data.message === "string" && data.message) {
      categoryMessages.push(data.message);
    }
    if (Array.isArray(data.candidates)) {
      const candidates = data.candidates.filter((candidate) => typeof candidate === "string");
      if (candidates.length > 0) {
        categoryMessages.push("Candidate categories: " + candidates.join(", ") + ".");
      }
    }
    if (categoryMessages.length > 0) {
      categoryMessage.textContent = categoryMessages.join(" ");
      categoryMessage.hidden = false;
    }
  }

  function showCategoryFailure() {
    categoryResult.dataset.status = "error";
    categoryValue.textContent = "Category unavailable";
    categoryMessage.textContent = "Could not load the research category.";
    categoryMessage.hidden = false;
  }

  function showVerification(data) {
    const status = typeof data.status === "string" ? data.status : "unable_to_verify";
    verificationResult.dataset.status = status;
    verificationValue.textContent = statusLabels[status] || statusLabels.unable_to_verify;
    if (typeof data.message === "string" && data.message) {
      verificationMessage.textContent = data.message;
      verificationMessage.hidden = false;
    }

    addDetail("Title", data.title);
    addDetail("Publisher", data.publisher);
    resultDetails.hidden = resultDetails.childElementCount === 0;

    const sourceUrl = validHttpsUrl(data.source_url);
    if (sourceUrl) {
      recordLink.href = sourceUrl;
      recordLink.hidden = false;
    }
  }

  function showVerificationFailure() {
    verificationResult.dataset.status = "connection_error";
    verificationValue.textContent = "Unable to verify";
    verificationMessage.textContent = "Could not load the publication verification.";
    verificationMessage.hidden = false;
  }

  exampleButton.addEventListener("click", () => {
    doiInput.value = "10.1109/5.726791";
    doiInput.focus();
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const doi = doiInput.value.trim();
    const searchId = ++currentSearch;

    clearResult();
    resultPanel.hidden = false;
    resultPanel.setAttribute("aria-busy", "true");
    categoryResult.dataset.status = "loading";
    categoryValue.textContent = "Determining category…";
    verificationResult.dataset.status = "loading";
    verificationValue.textContent = "Checking publication…";

    const categoryRequest = postJson("/api/category", doi)
      .then((data) => {
        if (searchId === currentSearch) {
          showCategory(data);
        }
      })
      .catch(() => {
        if (searchId === currentSearch) {
          showCategoryFailure();
        }
      });
    const verificationRequest = postJson("/api/check", doi)
      .then((data) => {
        if (searchId === currentSearch) {
          showVerification(data);
        }
      })
      .catch(() => {
        if (searchId === currentSearch) {
          showVerificationFailure();
        }
      });

    await Promise.all([categoryRequest, verificationRequest]);
    if (searchId === currentSearch) {
      resultPanel.setAttribute("aria-busy", "false");
    }
  });
})();
