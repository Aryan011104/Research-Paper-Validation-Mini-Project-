from io import BytesIO

import pymupdf as fitz
import pytest

from app import app
from format_checker import DEFAULT_PROFILE_ID


@pytest.fixture
def client():
    original_limit = app.config.get("MAX_CONTENT_LENGTH")
    app.config.update(TESTING=True, MAX_CONTENT_LENGTH=15 * 1024 * 1024)
    yield app.test_client()
    app.config["MAX_CONTENT_LENGTH"] = original_limit


def make_pdf(
    page_sizes=((612, 792),),
    *,
    title_and_columns=False,
    image_only=False,
    single_column=False,
):
    document = fitz.open()
    for width, height in page_sizes:
        page = document.new_page(width=width, height=height)
        if image_only:
            page.draw_rect(fitz.Rect(20, 20, width - 20, height - 20), color=(0, 0, 0))
            continue
        if title_and_columns:
            page.insert_text((120, 55), "A Full Width Research Title", fontsize=18)
        if single_column:
            for index in range(12):
                page.insert_text(
                    (130, 120 + index * 24),
                    "Centered body text line for layout analysis",
                    fontsize=10,
                )
        else:
            for index in range(12):
                y = 130 + index * 24
                page.insert_text((55, y), "Left column body text line", fontsize=10)
                page.insert_text((325, y), "Right column body text line", fontsize=10)
    return document.tobytes()


def post_pdf(client, pdf_bytes, **data):
    return client.post(
        "/api/format-check",
        data={
            "file": (BytesIO(pdf_bytes), "paper.pdf"),
            **data,
        },
        content_type="multipart/form-data",
    )


def test_matching_page_size_passes_automated_checks(client):
    response = post_pdf(client, make_pdf())

    assert response.status_code == 200
    report = response.get_json()
    assert report["status"] == "passed_automated_checks"
    assert report["profile"]["id"] == DEFAULT_PROFILE_ID
    assert report["source_url"].startswith("https://www.ieee.org/")
    page_size = next(item for item in report["findings"] if item["rule_id"] == "page_size")
    assert page_size["status"] == "passed"
    assert page_size["observed"]["page_dimensions"][0] == {
        "page": 1,
        "width_pt": 612,
        "height_pt": 792,
    }


def test_wrong_size_on_page_two_only_reports_page_two(client):
    response = post_pdf(client, make_pdf(((612, 792), (595, 842))))

    report = response.get_json()
    page_size = next(item for item in report["findings"] if item["rule_id"] == "page_size")
    assert report["status"] == "format_issues_found"
    assert page_size["pages"] == [2]
    assert page_size["observed"]["page_dimensions"][1]["page"] == 2
    assert page_size["observed"]["page_dimensions"][1]["width_pt"] == 595


def test_full_width_title_does_not_hide_two_column_body(client):
    response = post_pdf(client, make_pdf(title_and_columns=True))

    report = response.get_json()
    columns = next(
        item for item in report["findings"] if item["rule_id"] == "two_column_layout"
    )
    assert report["status"] == "passed_automated_checks"
    assert columns["status"] == "passed"
    assert columns["pages"] == [1]


def test_reliably_detected_single_column_is_a_format_issue(client):
    response = post_pdf(client, make_pdf(single_column=True))

    report = response.get_json()
    columns = next(
        item for item in report["findings"] if item["rule_id"] == "two_column_layout"
    )
    assert report["status"] == "format_issues_found"
    assert columns["status"] == "fail"
    assert columns["pages"] == [1]


def test_centered_short_rows_are_not_mistaken_for_a_single_body_column(client):
    document = fitz.open()
    page = document.new_page(width=612, height=792)
    for index in range(12):
        page.insert_text((220, 120 + index * 24), "row 1 value 42", fontsize=10)

    report = post_pdf(client, document.tobytes()).get_json()
    columns = next(
        item for item in report["findings"] if item["rule_id"] == "two_column_layout"
    )

    assert report["status"] == "manual_review_needed"
    assert columns["status"] == "unassessed"


def test_image_only_page_requires_manual_review(client):
    response = post_pdf(client, make_pdf(image_only=True))

    report = response.get_json()
    columns = next(
        item for item in report["findings"] if item["rule_id"] == "two_column_layout"
    )
    assert report["status"] == "manual_review_needed"
    assert columns["status"] == "unassessed"
    assert any(
        item["rule_id"] == "two_column_layout" and item["mandatory"]
        for item in report["unchecked_items"]
    )


def test_invalid_upload_returns_json_error(client):
    response = post_pdf(client, b"not a PDF")

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "invalid_pdf"


def test_missing_file_returns_json_error(client):
    response = client.post("/api/format-check", data={}, content_type="multipart/form-data")

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "missing_file"


def test_unsupported_profile_returns_json_error(client):
    response = post_pdf(client, make_pdf(), profile="unknown")

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "unsupported_profile"


def test_password_protected_pdf_returns_clear_error(client):
    document = fitz.open()
    document.new_page()
    encrypted_pdf = document.tobytes(
        encryption=fitz.PDF_ENCRYPT_AES_256,
        user_pw="secret",
        owner_pw="owner",
    )

    response = post_pdf(client, encrypted_pdf)

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "password_protected_pdf"


def test_oversized_upload_returns_json_error(client):
    app.config["MAX_CONTENT_LENGTH"] = 100

    response = post_pdf(client, make_pdf())

    assert response.status_code == 413
    assert response.get_json()["error"]["code"] == "file_too_large"
