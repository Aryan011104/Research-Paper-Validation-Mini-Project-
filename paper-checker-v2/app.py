"""Flask app for checking publication metadata by DOI."""

from flask import Flask, jsonify, render_template, request

from category_classifier import classify_research_topic
from validator import lookup_paper_details, validate_paper


app = Flask(__name__)


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/api/check")
def check_publication():
    if request.is_json:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            payload = {}
    else:
        payload = request.form

    result = validate_paper(
        payload.get("doi"),
        title=payload.get("title"),
        authors=payload.get("authors"),
    )
    http_status = 400 if result["status"] == "invalid_input" else (
        503 if result["status"] == "lookup_unavailable" else 200
    )
    return jsonify(result), http_status


def _category_result(
    status,
    message,
    title=None,
    doi=None,
    category=None,
    candidate_categories=None,
    matched_terms=None,
    evidence_fields=None,
):
    return {
        "status": status,
        "title": title,
        "doi": doi,
        "category": category,
        "candidate_categories": candidate_categories or [],
        "matched_terms": matched_terms or [],
        "evidence_fields": evidence_fields or [],
        "message": message,
    }


@app.post("/api/category")
def check_paper_category():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not payload:
        result = _category_result(
            "invalid_input",
            "Provide a JSON object with either a DOI or a paper title.",
        )
        return jsonify(result), 400

    doi_present = "doi" in payload
    title_present = "title" in payload
    doi = payload.get("doi")
    title = payload.get("title")
    abstract = payload.get("abstract")

    if doi_present and not isinstance(doi, str):
        result = _category_result("invalid_input", "DOI must be text.")
        return jsonify(result), 400
    if title_present and not isinstance(title, str):
        result = _category_result("invalid_input", "Title must be text.")
        return jsonify(result), 400
    if "abstract" in payload and not isinstance(abstract, str):
        result = _category_result("invalid_input", "Abstract must be text.")
        return jsonify(result), 400
    if doi_present and title_present:
        result = _category_result(
            "invalid_input",
            "Provide either a DOI or a title, not both.",
            title=title.strip() if isinstance(title, str) and title.strip() else None,
        )
        return jsonify(result), 400

    if doi_present:
        if "abstract" in payload:
            result = _category_result(
                "invalid_input", "Abstract can only be provided with a title."
            )
            return jsonify(result), 400
        if not doi.strip():
            result = _category_result("invalid_input", "Enter a DOI.")
            return jsonify(result), 400

        metadata = lookup_paper_details(doi)
        if metadata["status"] != "ok":
            result = _category_result(
                metadata["status"],
                metadata["message"],
                doi=metadata["doi"],
            )
            http_status = {
                "invalid_input": 400,
                "paper_not_found": 404,
                "lookup_unavailable": 503,
            }[metadata["status"]]
            return jsonify(result), http_status

        paper_title = metadata["title"]
        classification = classify_research_topic(
            title=paper_title,
            abstract=metadata["abstract"],
            subject_terms=metadata["subject_terms"],
        )
        result = _category_result(
            classification["status"],
            classification["message"],
            title=paper_title,
            doi=metadata["doi"],
            category=classification["category"],
            candidate_categories=classification["candidate_categories"],
            matched_terms=classification["matched_terms"],
            evidence_fields=classification["evidence_fields"],
        )
        return jsonify(result), 200

    if not title_present or not title.strip():
        result = _category_result(
            "invalid_input", "Enter a paper title to estimate its research topic."
        )
        return jsonify(result), 400

    classification = classify_research_topic(title=title, abstract=abstract)
    result = _category_result(
        classification["status"],
        classification["message"],
        title=title.strip(),
        category=classification["category"],
        candidate_categories=classification["candidate_categories"],
        matched_terms=classification["matched_terms"],
        evidence_fields=classification["evidence_fields"],
    )
    return jsonify(result), 200


if __name__ == "__main__":
    app.run()
