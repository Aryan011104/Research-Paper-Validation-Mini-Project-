"""Flask app for checking publication metadata by DOI."""

from flask import Flask, jsonify, render_template, request

from classifier import classify_category
from validator import lookup_paper_metadata, validate_paper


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


@app.post("/api/category")
def check_category():
    if request.is_json:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            payload = {}
    else:
        payload = request.form

    metadata = lookup_paper_metadata(payload.get("doi"))
    if metadata["status"] != "ok":
        http_status = 400 if metadata["status"] == "invalid_input" else (
            503 if metadata["status"] == "lookup_unavailable" else 200
        )
        return jsonify({
            "status": metadata["status"],
            "category": None,
            "message": metadata["message"],
        }), http_status

    result = classify_category(metadata["title"], metadata["abstract"])
    return jsonify(result)


if __name__ == "__main__":
    app.run()
