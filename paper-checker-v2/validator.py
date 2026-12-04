"""Look up Crossref publication metadata and evaluate a paper's publisher."""

import re
from urllib.parse import quote

import requests


CROSSREF_API = "https://api.crossref.org/works"
LOOKUP_TIMEOUT_SECONDS = 8
DOI_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$", re.IGNORECASE)
DISCLAIMER = (
    " This checks publication metadata only; it does not certify the research, "
    "approve its findings, or authenticate a PDF."
)


def _empty_result(status, message, doi=None, details_checked="doi_record"):
    return {
        "status": status,
        "message": message + DISCLAIMER,
        "doi": doi,
        "title": None,
        "authors": [],
        "publisher": None,
        "source_name": "Crossref",
        "source_url": None,
        "details_checked": details_checked,
    }


def normalize_doi(value):
    """Remove common DOI prefixes and citation-ending punctuation."""
    doi = value.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if doi.casefold().startswith(prefix):
            doi = doi[len(prefix):].strip()
            break

    doi = doi.rstrip(".,;")
    if doi.count("(") < doi.count(")"):
        doi = doi.rstrip(")")
    return doi


def _normalise_text(value):
    return " ".join(re.sub(r"[^\w\s]", " ", value.casefold()).split())


def _display_author(author):
    if isinstance(author, str):
        return author.strip()
    if not isinstance(author, dict):
        return ""
    if author.get("name"):
        return str(author["name"]).strip()
    given = str(author.get("given", "")).strip()
    family = str(author.get("family", "")).strip()
    return " ".join(part for part in (given, family) if part)


def _author_names(authors):
    if not isinstance(authors, list):
        return []
    return [name for name in (_display_author(item) for item in authors) if name]


def _split_supplied_authors(authors):
    if authors is None:
        return None
    if isinstance(authors, str):
        value = authors.strip()
        if not value:
            return None
        # Semicolons avoid splitting common "Family, Given" names.
        if ";" in value:
            parts = value.split(";")
        elif "\n" in value:
            parts = value.splitlines()
        else:
            parts = re.split(r"\s+(?:and|&)\s+", value, flags=re.IGNORECASE)
        names = [part.strip() for part in parts if part.strip()]
        return names or None
    if isinstance(authors, list) and all(isinstance(item, str) for item in authors):
        names = [item.strip() for item in authors if item.strip()]
        return names or None
    raise ValueError("Authors must be text or a list of names.")


def _author_match(supplied, registered):
    """Return True for compatible names, False for a mismatch, else None."""
    supplied_tokens = _normalise_text(supplied).split()
    registered_tokens = _normalise_text(registered).split()
    if not supplied_tokens or not registered_tokens:
        return None

    if supplied_tokens == registered_tokens:
        return True

    # Treat the final token as the family name. Given-name initials may match
    # their full form, while different family names are a clear mismatch.
    if supplied_tokens[-1] != registered_tokens[-1]:
        return False
    supplied_given = supplied_tokens[:-1]
    registered_given = registered_tokens[:-1]
    if not supplied_given or not registered_given:
        return None
    if len(supplied_given) != len(registered_given):
        return None
    for supplied_part, registered_part in zip(supplied_given, registered_given):
        if supplied_part == registered_part:
            continue
        if len(supplied_part) == 1 and registered_part.startswith(supplied_part):
            continue
        if len(registered_part) == 1 and supplied_part.startswith(registered_part):
            continue
        return False
    return True


def _compare_authors(supplied, registered):
    if not registered:
        return None
    if len(supplied) != len(registered):
        return False
    results = [_author_match(left, right) for left, right in zip(supplied, registered)]
    if False in results:
        return False
    if None in results:
        return None
    return True


def _is_ieee_publisher(publisher):
    normalized = _normalise_text(publisher)
    return normalized in {
        "ieee",
        "institute of electrical and electronics engineers",
        "institute of electrical and electronics engineers ieee",
    }


def _publisher_is_ambiguous(publisher):
    normalized = publisher.casefold()
    if "ieee" in normalized:
        return True
    return bool(re.search(r"\s+and\s+|[;&/|]", normalized))


def _doi_url(doi):
    return "https://doi.org/" + quote(doi, safe="/")


def lookup_paper_details(doi):
    """Fetch Crossref metadata for research-topic classification."""
    if not isinstance(doi, str) or not doi.strip():
        return {
            "status": "invalid_input",
            "message": "Enter a DOI in the form 10.xxxx/example.",
            "doi": None,
            "title": None,
            "abstract": None,
            "subject_terms": [],
        }

    normalized_doi = normalize_doi(doi)
    if not DOI_PATTERN.fullmatch(normalized_doi):
        return {
            "status": "invalid_input",
            "message": "Enter a DOI in the form 10.xxxx/example.",
            "doi": normalized_doi,
            "title": None,
            "abstract": None,
            "subject_terms": [],
        }

    try:
        response = requests.get(
            CROSSREF_API + "/" + quote(normalized_doi, safe=""),
            timeout=LOOKUP_TIMEOUT_SECONDS,
            headers={"User-Agent": "ResearchPaperValidation/1.0 (college project)"},
        )
    except requests.RequestException:
        return {
            "status": "lookup_unavailable",
            "message": "Crossref could not be reached. Please try again later.",
            "doi": normalized_doi,
            "title": None,
            "abstract": None,
            "subject_terms": [],
        }

    if response.status_code == 404:
        return {
            "status": "paper_not_found",
            "message": "Crossref has no record for this DOI.",
            "doi": normalized_doi,
            "title": None,
            "abstract": None,
            "subject_terms": [],
        }
    if response.status_code != 200:
        return {
            "status": "lookup_unavailable",
            "message": "Crossref is temporarily unavailable. Please try again later.",
            "doi": normalized_doi,
            "title": None,
            "abstract": None,
            "subject_terms": [],
        }

    try:
        record = response.json()["message"]
    except (ValueError, KeyError, TypeError):
        record = None

    if not isinstance(record, dict):
        return {
            "status": "lookup_unavailable",
            "message": "Crossref returned an unreadable response. Please try again later.",
            "doi": normalized_doi,
            "title": None,
            "abstract": None,
            "subject_terms": [],
        }

    record_doi = record.get("DOI")
    if not isinstance(record_doi, str) or record_doi.strip().casefold() != normalized_doi.casefold():
        return {
            "status": "lookup_unavailable",
            "message": "Crossref returned a record that does not match the requested DOI.",
            "doi": normalized_doi,
            "title": None,
            "abstract": None,
            "subject_terms": [],
        }

    title_values = record.get("title")
    title = (
        title_values[0].strip()
        if isinstance(title_values, list)
        and title_values
        and isinstance(title_values[0], str)
        else None
    )
    abstract = record.get("abstract")
    subjects = record.get("subject")
    return {
        "status": "ok",
        "message": "Paper metadata retrieved from Crossref.",
        "doi": record_doi,
        "title": title,
        "abstract": abstract if isinstance(abstract, str) else None,
        "subject_terms": (
            [subject.strip() for subject in subjects if isinstance(subject, str) and subject.strip()]
            if isinstance(subjects, list)
            else []
        ),
    }


def validate_paper(doi, title=None, authors=None):
    """Return a consistent publication-validation result for a DOI."""
    if title is not None and not isinstance(title, str):
        return _empty_result("invalid_input", "Title must be text.")
    supplied_title = title.strip() if isinstance(title, str) and title.strip() else None
    try:
        supplied_authors = _split_supplied_authors(authors)
    except ValueError:
        return _empty_result("invalid_input", "Authors must be text or a list of names.")

    details_checked = (
        "doi_record_and_user_details"
        if supplied_title is not None or supplied_authors is not None
        else "doi_record"
    )
    if not isinstance(doi, str) or not doi.strip():
        return _empty_result(
            "invalid_input", "Enter a DOI or doi.org link.", details_checked=details_checked
        )

    normalized_doi = normalize_doi(doi)
    if not DOI_PATTERN.fullmatch(normalized_doi):
        return _empty_result(
            "invalid_input",
            "Enter a DOI in the form 10.xxxx/example.",
            normalized_doi,
            details_checked,
        )

    try:
        response = requests.get(
            CROSSREF_API + "/" + quote(normalized_doi, safe=""),
            timeout=LOOKUP_TIMEOUT_SECONDS,
            headers={"User-Agent": "ResearchPaperValidation/1.0 (college project)"},
        )
    except requests.RequestException:
        return _empty_result(
            "lookup_unavailable",
            "Crossref could not be reached. Please try again later.",
            normalized_doi,
            details_checked,
        )

    if response.status_code == 404:
        return _empty_result(
            "unable_to_verify", "Crossref has no record for this DOI.", normalized_doi, details_checked
        )
    if response.status_code != 200:
        return _empty_result(
            "lookup_unavailable",
            "Crossref is temporarily unavailable. Please try again later.",
            normalized_doi,
            details_checked,
        )

    try:
        record = response.json()["message"]
    except (ValueError, KeyError, TypeError):
        return _empty_result(
            "lookup_unavailable",
            "Crossref returned an unreadable response. Please try again later.",
            normalized_doi,
            details_checked,
        )
    if not isinstance(record, dict):
        return _empty_result(
            "unable_to_verify", "Crossref returned no usable record.", normalized_doi, details_checked
        )

    record_doi = record.get("DOI")
    if not isinstance(record_doi, str) or record_doi.strip().casefold() != normalized_doi.casefold():
        return _empty_result(
            "unable_to_verify",
            "The DOI in Crossref's record does not match the requested DOI.",
            normalized_doi,
            details_checked,
        )

    registered_title_values = record.get("title")
    registered_title = (
        registered_title_values[0].strip()
        if isinstance(registered_title_values, list)
        and registered_title_values
        and isinstance(registered_title_values[0], str)
        else None
    )
    registered_authors = _author_names(record.get("author"))
    publisher = record.get("publisher")
    result_data = {
        "doi": record_doi,
        "title": registered_title,
        "authors": registered_authors,
        "publisher": publisher if isinstance(publisher, str) else None,
        "source_name": "Crossref",
        "source_url": _doi_url(record_doi),
        "details_checked": details_checked,
    }

    comparisons = []
    if supplied_title is not None:
        if registered_title is None:
            comparisons.append(None)
        else:
            comparisons.append(
                _normalise_text(supplied_title) == _normalise_text(registered_title)
            )
    if supplied_authors is not None:
        comparisons.append(_compare_authors(supplied_authors, registered_authors))

    if False in comparisons:
        status = "details_mismatch"
        message = "Paper details mismatch: the supplied title or authors differ from Crossref's record."
    elif None in comparisons:
        status = "unable_to_verify"
        message = "Unable to verify because the Crossref record lacks details needed for comparison."
    elif not isinstance(publisher, str) or not publisher.strip():
        status = "unable_to_verify"
        message = "Unable to verify because the Crossref record does not identify a publisher."
    elif _is_ieee_publisher(publisher):
        status = "published_by_ieee"
        message = "Published by IEEE. This DOI belongs to an IEEE publication."
    elif _publisher_is_ambiguous(publisher):
        status = "unable_to_verify"
        message = "Unable to verify because the publisher label is ambiguous."
    else:
        status = "other_publisher"
        message = "Published by another publisher: " + publisher + "."

    result = {
        "status": status,
        "message": message + DISCLAIMER,
        **result_data,
    }
    return result
