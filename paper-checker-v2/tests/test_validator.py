import pytest
import requests

import validator
from app import app


def crossref_record(doi="10.1109/5.726791", publisher="IEEE", title="A Research Paper"):
    return {
        "message": {
            "DOI": doi,
            "title": [title],
            "author": [
                {"given": "Jane", "family": "Doe"},
                {"given": "A.", "family": "Researcher"},
            ],
            "publisher": publisher,
        }
    }


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self.payload = payload

    def json(self):
        return self.payload


@pytest.fixture
def client():
    app.config.update(TESTING=True)
    return app.test_client()


def mock_response(monkeypatch, response):
    def fake_get(url, **kwargs):
        assert url == validator.CROSSREF_API + "/10.1109%2F5.726791"
        assert kwargs["timeout"] > 0
        return response

    monkeypatch.setattr(validator.requests, "get", fake_get)


def test_ieee_publisher(monkeypatch):
    mock_response(monkeypatch, FakeResponse(payload=crossref_record()))

    result = validator.validate_paper("10.1109/5.726791")

    assert result["status"] == "published_by_ieee"
    assert result["message"].startswith("Published by IEEE.")
    assert "This DOI belongs to an IEEE publication." in result["message"]
    assert result["publisher"] == "IEEE"
    assert result["source_name"] == "Crossref"
    assert result["source_url"] == "https://doi.org/10.1109/5.726791"
    assert result["title"] == "A Research Paper"
    assert result["authors"] == ["Jane Doe", "A. Researcher"]
    assert result["details_checked"] == "doi_record"
    assert "does not certify" in result["message"]


def test_other_publisher(monkeypatch):
    mock_response(monkeypatch, FakeResponse(payload=crossref_record(publisher="ACM")))

    result = validator.validate_paper("10.1109/5.726791")

    assert result["status"] == "other_publisher"
    assert "ACM" in result["message"]


def test_wrong_title_mismatches_ieee_doi(monkeypatch):
    mock_response(monkeypatch, FakeResponse(payload=crossref_record()))

    result = validator.validate_paper("10.1109/5.726791", title="A different paper")

    assert result["status"] == "details_mismatch"
    assert result["details_checked"] == "doi_record_and_user_details"


def test_unrecognized_label_containing_ieee_is_ambiguous(monkeypatch):
    label = "Example Publishing with IEEE"
    mock_response(monkeypatch, FakeResponse(payload=crossref_record(publisher=label)))

    result = validator.validate_paper("10.1109/5.726791")

    assert result["status"] == "unable_to_verify"
    assert result["publisher"] == label


def test_missing_publisher(monkeypatch):
    record = crossref_record()
    del record["message"]["publisher"]
    mock_response(monkeypatch, FakeResponse(payload=record))

    result = validator.validate_paper("10.1109/5.726791")

    assert result["status"] == "unable_to_verify"
    assert result["source_url"] == "https://doi.org/10.1109/5.726791"


def test_wrong_details_are_reported_even_when_publisher_is_missing(monkeypatch):
    record = crossref_record()
    del record["message"]["publisher"]
    mock_response(monkeypatch, FakeResponse(payload=record))

    result = validator.validate_paper("10.1109/5.726791", title="A different paper")

    assert result["status"] == "details_mismatch"


def test_unknown_doi(monkeypatch):
    mock_response(monkeypatch, FakeResponse(status_code=404))

    assert validator.validate_paper("10.1109/5.726791")["status"] == "unable_to_verify"


def test_invalid_input_does_not_lookup(monkeypatch):
    def fail_if_called(*args, **kwargs):
        pytest.fail("Crossref should not be called for invalid DOI input")

    monkeypatch.setattr(validator.requests, "get", fail_if_called)

    result = validator.validate_paper("not-a-doi")

    assert result["status"] == "invalid_input"


def test_timeout_is_temporarily_unavailable(monkeypatch):
    def timeout(*args, **kwargs):
        raise requests.Timeout()

    monkeypatch.setattr(validator.requests, "get", timeout)

    assert validator.validate_paper("10.1109/5.726791")["status"] == "lookup_unavailable"


def test_rate_limit_is_temporarily_unavailable(monkeypatch):
    mock_response(monkeypatch, FakeResponse(status_code=429))

    assert validator.validate_paper("10.1109/5.726791")["status"] == "lookup_unavailable"


def test_doi_link_whitespace_and_title_punctuation(monkeypatch):
    mock_response(monkeypatch, FakeResponse(payload=crossref_record(title="A Research: Paper!")))

    result = validator.validate_paper(
        "  https://doi.org/10.1109/5.726791.  ",
        title="a research paper",
        authors=["J. Doe", "A Researcher"],
    )

    assert result["status"] == "published_by_ieee"
    assert result["doi"] == "10.1109/5.726791"
    assert result["details_checked"] == "doi_record_and_user_details"


def test_json_submission(client, monkeypatch):
    mock_response(monkeypatch, FakeResponse(payload=crossref_record()))

    response = client.post("/api/check", json={"doi": "10.1109/5.726791"})

    assert response.status_code == 200
    assert response.get_json()["status"] == "published_by_ieee"


def test_home_page_loads_frontend_assets(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"IEEE Paper Checker" in response.data
    assert b"Enter a DOI to check whether IEEE published the paper." in response.data
    assert b"/static/style.css" in response.data
    assert b"/static/app.js" in response.data


def test_example_doi_uses_real_checker_route(client, monkeypatch):
    mock_response(monkeypatch, FakeResponse(payload=crossref_record()))

    response = client.post("/api/check", json={"doi": "10.1109/5.726791"})

    assert response.status_code == 200
    assert response.get_json()["status"] == "published_by_ieee"
    assert response.get_json()["doi"] == "10.1109/5.726791"


def test_unable_to_verify_response_keeps_available_title(client, monkeypatch):
    mock_response(
        monkeypatch,
        FakeResponse(payload=crossref_record(publisher="Example Publisher with IEEE")),
    )

    response = client.post("/api/check", json={"doi": "10.1109/5.726791"})
    result = response.get_json()

    assert response.status_code == 200
    assert result["status"] == "unable_to_verify"
    assert result["title"] == "A Research Paper"
    assert "publisher label is ambiguous" in result["message"]


def test_form_submission(client, monkeypatch):
    mock_response(monkeypatch, FakeResponse(payload=crossref_record()))

    response = client.post(
        "/api/check",
        data={"doi": "10.1109/5.726791", "title": "A Research Paper"},
    )

    assert response.status_code == 200
    result = response.get_json()
    assert result["status"] == "published_by_ieee"
    assert result["details_checked"] == "doi_record_and_user_details"


def test_invalid_api_input_returns_400(client):
    response = client.post("/api/check", json={"doi": "invalid"})

    assert response.status_code == 400
    assert response.get_json()["status"] == "invalid_input"


def test_lookup_failure_returns_503(client, monkeypatch):
    monkeypatch.setattr(
        validator.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(status_code=503),
    )

    response = client.post("/api/check", json={"doi": "10.1109/5.726791"})

    assert response.status_code == 503
    assert response.get_json()["status"] == "lookup_unavailable"


def test_category_title_only_classifies_specific_phrase(client):
    response = client.post(
        "/api/category",
        json={"title": "Real-Time Object Detection"},
    )
    result = response.get_json()

    assert response.status_code == 200
    assert result["status"] == "classified"
    assert result["category"] == "Computer Vision and Image Processing"
    assert result["matched_terms"] == ["object detection"]
    assert result["evidence_fields"] == ["title"]


def test_category_classifies_markup_stripped_abstract(client):
    response = client.post(
        "/api/category",
        json={
            "title": "A study of network events",
            "abstract": "<jats:p>Intrusion detection for connected devices.</jats:p>",
        },
    )
    result = response.get_json()

    assert response.status_code == 200
    assert result["status"] == "classified"
    assert result["category"] == "Cybersecurity"
    assert result["matched_terms"] == ["intrusion detection"]
    assert result["evidence_fields"] == ["abstract"]


def test_category_broad_words_alone_are_insufficient(client):
    response = client.post(
        "/api/category",
        json={"title": "Learning models for a system"},
    )
    result = response.get_json()

    assert response.status_code == 200
    assert result["status"] == "insufficient_evidence"
    assert result["category"] is None


def test_category_doi_uses_title_when_abstract_is_missing(client, monkeypatch):
    mock_response(
        monkeypatch,
        FakeResponse(
            payload={
                "message": {
                    "DOI": "10.1109/5.726791",
                    "title": ["Real-Time Object Detection"],
                }
            }
        ),
    )

    response = client.post("/api/category", json={"doi": "10.1109/5.726791"})
    result = response.get_json()

    assert response.status_code == 200
    assert result["status"] == "classified"
    assert result["title"] == "Real-Time Object Detection"
    assert result["doi"] == "10.1109/5.726791"
    assert result["category"] == "Computer Vision and Image Processing"
    assert result["evidence_fields"] == ["title"]


def test_category_equal_topic_evidence_is_ambiguous(client):
    response = client.post(
        "/api/category",
        json={"title": "Machine Translation and Semantic Segmentation"},
    )
    result = response.get_json()

    assert response.status_code == 200
    assert result["status"] == "ambiguous"
    assert result["category"] is None
    assert result["candidate_categories"] == [
        "Computer Vision and Image Processing",
        "Natural Language Processing",
    ]


def test_category_unrelated_title_has_insufficient_evidence(client):
    response = client.post(
        "/api/category",
        json={"title": "A history of ancient poetry"},
    )
    result = response.get_json()

    assert response.status_code == 200
    assert result["status"] == "insufficient_evidence"
    assert result["category"] is None
    assert result["candidate_categories"] == []


def test_category_lookup_timeout_is_unavailable(client, monkeypatch):
    def timeout(*args, **kwargs):
        raise requests.Timeout()

    monkeypatch.setattr(validator.requests, "get", timeout)

    response = client.post("/api/category", json={"doi": "10.1109/5.726791"})
    result = response.get_json()

    assert response.status_code == 503
    assert result["status"] == "lookup_unavailable"
    assert result["category"] is None
    assert result["matched_terms"] == []


def test_category_doi_not_found_is_distinct(client, monkeypatch):
    mock_response(monkeypatch, FakeResponse(status_code=404))

    response = client.post("/api/category", json={"doi": "10.1109/5.726791"})

    assert response.status_code == 404
    assert response.get_json()["status"] == "paper_not_found"


@pytest.mark.parametrize(
    "payload",
    [{}, {"title": 42}, {"doi": ["10.1109/5.726791"]}, {"abstract": "machine learning"}],
)
def test_category_rejects_empty_or_invalid_input(client, payload):
    response = client.post("/api/category", json=payload)

    assert response.status_code == 400
    assert response.get_json()["status"] == "invalid_input"
    assert set(response.get_json()) == {
        "status",
        "title",
        "doi",
        "category",
        "candidate_categories",
        "matched_terms",
        "evidence_fields",
        "message",
    }


def test_existing_ieee_check_route_still_works(client, monkeypatch):
    mock_response(monkeypatch, FakeResponse(payload=crossref_record()))

    response = client.post("/api/check", json={"doi": "10.1109/5.726791"})

    assert response.status_code == 200
    assert response.get_json()["status"] == "published_by_ieee"
