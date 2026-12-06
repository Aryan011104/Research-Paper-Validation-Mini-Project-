"""Flask app for checking publication metadata by DOI."""

import os

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

from classifier import classify_category
from format_checker import DEFAULT_PROFILE_ID, SUPPORTED_PROFILES, analyze_pdf
from validator import lookup_paper_metadata, validate_paper


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = int(
    os.environ.get("MAX_UPLOAD_BYTES", 15 * 1024 * 1024)
)


@app.errorhandler(RequestEntityTooLarge)
def request_too_large(_error):
    return jsonify({
        "status": "error",
        "error": {
            "code": "file_too_large",
            "message": "The uploaded file exceeds the configured upload-size limit.",
        },
    }), 413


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


@app.post("/api/format-check")
def check_format():
    uploaded_file = request.files.get("file")
    if uploaded_file is None:
        return jsonify({
            "status": "error",
            "error": {
                "code": "missing_file",
                "message": "Upload a PDF in the 'file' field.",
            },
        }), 400

    profile_id = request.form.get("profile") or DEFAULT_PROFILE_ID
    if profile_id not in SUPPORTED_PROFILES:
        return jsonify({
            "status": "error",
            "error": {
                "code": "unsupported_profile",
                "message": "The requested IEEE format profile is not supported.",
                "supported_profiles": list(SUPPORTED_PROFILES),
            },
        }), 400

    pdf_bytes = uploaded_file.read()
    if not pdf_bytes:
        return jsonify({
            "status": "error",
            "error": {
                "code": "invalid_pdf",
                "message": "The uploaded file is empty or is not a readable PDF.",
            },
        }), 400

    if len(pdf_bytes) > app.config["MAX_CONTENT_LENGTH"]:
        return request_too_large(None)

    try:
        report = analyze_pdf(pdf_bytes, profile_id)
    except ValueError as error:
        return jsonify({
            "status": "error",
            "error": {
                "code": str(error),
                "message": {
                    "password_protected_pdf": "The PDF is password-protected.",
                    "invalid_pdf": "The uploaded file is not a readable PDF.",
                }.get(str(error), "The PDF could not be analyzed."),
            },
        }), 400

    return jsonify(report)


if __name__ == "__main__":
    app.run()
