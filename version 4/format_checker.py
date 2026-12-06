"""Local PDF analysis for the supported IEEE conference template profile."""

from collections import defaultdict
from statistics import median

import pymupdf as fitz


IEEE_CONFERENCE_SOURCE = "https://www.ieee.org/conferences/publishing/templates.html"
DEFAULT_PROFILE_ID = "ieee_conference_proceedings_us_letter"
PAGE_SIZE_TOLERANCE_PT = 1.0
MIN_LAYOUT_LINES = 8
MIN_LINES_PER_COLUMN = 3


SUPPORTED_PROFILES = {
    DEFAULT_PROFILE_ID: {
        "id": DEFAULT_PROFILE_ID,
        "name": (
            "IEEE Conference Proceedings — General Template "
            "(US Letter, submission draft)"
        ),
        "scope": (
            "General IEEE conference proceedings template; not tailored to a "
            "specific conference. Use the venue's author kit if it differs."
        ),
        "paper_size": "US Letter portrait (612 x 792 pt)",
        "stage": "Author-prepared submission draft; not a production proof.",
        "source_url": IEEE_CONFERENCE_SOURCE,
        "rules": [
            {
                "rule_id": "page_size",
                "description": "Every page uses US Letter portrait dimensions.",
                "source": IEEE_CONFERENCE_SOURCE,
                "applicability": "Every page in this US Letter profile.",
                "mandatory": True,
                "expected": {"width_pt": 612, "height_pt": 792},
                "measurement_tolerance_pt": PAGE_SIZE_TOLERANCE_PT,
            },
            {
                "rule_id": "two_column_layout",
                "description": "Readable body text uses the template's two-column layout.",
                "source": IEEE_CONFERENCE_SOURCE,
                "applicability": (
                    "Pages with enough extractable body text for reliable "
                    "column detection; wide title/content lines are excluded."
                ),
                "mandatory": True,
                "expected": "Two body-text columns",
                "measurement_tolerance": (
                    "At least 8 eligible text lines and at least 3 lines per "
                    "detected column, with a normalized column-center gap "
                    "of at least 0.18 page widths."
                ),
            },
        ],
    },
}


UNCHECKED_RULES = [
    {
        "rule_id": "body_font_size",
        "reason": (
            "The consulted general IEEE conference template guidance does not "
            "specify a verified numeric body-font threshold for this profile."
        ),
        "source": IEEE_CONFERENCE_SOURCE,
        "applicability": "Requires the selected conference's actual template.",
    },
    {
        "rule_id": "page_margins",
        "reason": (
            "No numeric margin limits are asserted without a verified "
            "profile-specific source value."
        ),
        "source": IEEE_CONFERENCE_SOURCE,
        "applicability": "Requires the selected conference's actual template.",
    },
    {
        "rule_id": "required_sections",
        "reason": "Required section names vary by conference and submission.",
        "source": IEEE_CONFERENCE_SOURCE,
        "applicability": "Requires venue-specific author instructions.",
    },
    {
        "rule_id": "reference_format",
        "reason": "Reference style and formatting can vary by venue.",
        "source": IEEE_CONFERENCE_SOURCE,
        "applicability": "Requires venue-specific author instructions.",
    },
]


def _page_lines(page):
    """Return extractable text lines and image area without retaining text."""
    page_width = page.rect.width
    page_height = page.rect.height
    lines = []
    image_rectangles = []
    character_count = 0

    for block in page.get_text("dict")["blocks"]:
        if block.get("type") == 1:
            image_rectangles.append(fitz.Rect(block["bbox"]))
            continue
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            text = "".join(span.get("text", "") for span in spans).strip()
            if not text:
                continue
            character_count += len(text)
            lines.append({
                "bbox": fitz.Rect(line["bbox"]),
                "text_length": len(text),
            })

    image_area = sum(rect.get_area() for rect in image_rectangles)
    page_area = page_width * page_height
    image_coverage = min(image_area / page_area, 1.0) if page_area else 0
    return lines, character_count, image_coverage


def _assess_columns(page, lines, character_count, image_coverage):
    """Detect two body-text columns conservatively, ignoring wide text rows."""
    if character_count < 120:
        return None, "Too little extractable text to assess body columns."
    if image_coverage >= 0.45:
        return None, "Image-heavy or mixed image/text page requires manual review."

    page_width = page.rect.width
    eligible_lines = []
    for line in lines:
        box = line["bbox"]
        if box.width >= page_width * 0.62:
            continue
        eligible_lines.append({
            "center": (box.x0 + box.x1) / 2,
            "width": box.width,
            "text_length": line["text_length"],
            "y0": box.y0,
            "y1": box.y1,
        })

    if len(eligible_lines) < MIN_LAYOUT_LINES:
        return None, "Too few eligible text lines to assess body columns."

    eligible_lines.sort(key=lambda line: line["center"])
    centers = [line["center"] for line in eligible_lines]
    split_candidates = [
        (centers[index + 1] - centers[index], index + 1)
        for index in range(len(centers) - 1)
        if index + 1 >= MIN_LINES_PER_COLUMN
        and len(centers) - index - 1 >= MIN_LINES_PER_COLUMN
    ]
    if split_candidates:
        gap, split_index = max(split_candidates)
        left_lines = eligible_lines[:split_index]
        right_lines = eligible_lines[split_index:]
        left_center = median(line["center"] for line in left_lines)
        right_center = median(line["center"] for line in right_lines)
        cluster_balance = min(len(left_lines), len(right_lines)) / len(eligible_lines)
        if (
            gap >= page_width * 0.18
            and right_center - left_center >= page_width * 0.18
            and left_center <= page_width * 0.45
            and right_center >= page_width * 0.55
            and cluster_balance >= 0.25
        ):
            return 2, None

    center_spread = centers[-1] - centers[0]
    median_center = median(centers)
    median_line_width = median(line["width"] for line in eligible_lines)
    median_line_length = median(line["text_length"] for line in eligible_lines)
    vertical_spread = max(line["y1"] for line in eligible_lines) - min(
        line["y0"] for line in eligible_lines
    )
    if (
        center_spread <= page_width * 0.18
        and (
            page_width * 0.35 <= median_center <= page_width * 0.39
            or page_width * 0.61 <= median_center <= page_width * 0.65
        )
        and median_line_width >= page_width * 0.25
        and median_line_length >= 25
        and vertical_spread >= page.rect.height * 0.2
    ):
        return 1, None

    return None, (
        "Text positions may represent centered figures, tables, equations, or "
        "other non-body content; column count requires manual review."
    )


def _page_size_observation(page):
    return {
        "width_pt": round(page.rect.width, 2),
        "height_pt": round(page.rect.height, 2),
    }


def analyze_pdf(pdf_bytes, profile_id=DEFAULT_PROFILE_ID):
    """Return a formatting report; document text is never persisted or logged."""
    if profile_id not in SUPPORTED_PROFILES:
        raise ValueError("unsupported_profile")

    try:
        document = fitz.open(stream=pdf_bytes, filetype="pdf")
    except (fitz.FileDataError, fitz.EmptyFileError, ValueError):
        raise ValueError("invalid_pdf") from None

    try:
        if document.needs_pass:
            raise ValueError("password_protected_pdf")
        if document.page_count == 0:
            raise ValueError("invalid_pdf")

        profile = SUPPORTED_PROFILES[profile_id]
        page_sizes = []
        mismatched_pages = []
        layout_results = defaultdict(list)
        unchecked = [
            dict(item, pages=list(range(1, document.page_count + 1)))
            for item in UNCHECKED_RULES
        ]

        for page_number, page in enumerate(document, start=1):
            observed_size = _page_size_observation(page)
            page_sizes.append({"page": page_number, **observed_size})
            if (
                abs(observed_size["width_pt"] - 612) > PAGE_SIZE_TOLERANCE_PT
                or abs(observed_size["height_pt"] - 792) > PAGE_SIZE_TOLERANCE_PT
            ):
                mismatched_pages.append(page_number)

            lines, character_count, image_coverage = _page_lines(page)
            column_count, reason = _assess_columns(
                page, lines, character_count, image_coverage
            )
            if column_count is None:
                layout_results["unassessed"].append(
                    {
                        "page": page_number,
                        "observed": "Not assessed",
                        "reason": reason,
                    }
                )
                unchecked.append({
                    "rule_id": "two_column_layout",
                    "pages": [page_number],
                    "reason": reason,
                    "mandatory": True,
                    "source": IEEE_CONFERENCE_SOURCE,
                })
            elif column_count == 2:
                layout_results["passed"].append({
                    "page": page_number,
                    "observed": "Two body-text columns",
                })
            else:
                layout_results["fail"].append({
                    "page": page_number,
                    "observed": "One body-text column",
                })

        if mismatched_pages:
            findings = [{
                "rule_id": "page_size",
                "status": "fail",
                "severity": "error",
                "pages": mismatched_pages,
                "expected": "US Letter portrait: 612 x 792 pt (tolerance ±1 pt).",
                "observed": {
                    "page_dimensions": page_sizes,
                    "affected_pages": mismatched_pages,
                },
                "suggested_fix": (
                    "Set the affected pages to US Letter portrait using the "
                    "selected conference template."
                ),
            }]
        else:
            findings = [{
                "rule_id": "page_size",
                "status": "passed",
                "severity": "info",
                "pages": list(range(1, document.page_count + 1)),
                "expected": "US Letter portrait: 612 x 792 pt (tolerance ±1 pt).",
                "observed": {"page_dimensions": page_sizes},
                "suggested_fix": None,
            }]

        for result_status, entries in layout_results.items():
            if result_status == "passed":
                findings.append({
                    "rule_id": "two_column_layout",
                    "status": "passed",
                    "severity": "info",
                    "pages": [entry["page"] for entry in entries],
                    "expected": "Two body-text columns.",
                    "observed": [entry["observed"] for entry in entries],
                    "suggested_fix": None,
                })
            elif result_status == "fail":
                findings.append({
                    "rule_id": "two_column_layout",
                    "status": "fail",
                    "severity": "error",
                    "pages": [entry["page"] for entry in entries],
                    "expected": "Two body-text columns.",
                    "observed": [entry["observed"] for entry in entries],
                    "suggested_fix": (
                        "Apply the two-column body layout from the selected "
                        "conference template."
                    ),
                })
            else:
                findings.append({
                    "rule_id": "two_column_layout",
                    "status": "unassessed",
                    "severity": "manual_review",
                    "pages": [entry["page"] for entry in entries],
                    "expected": "Two body-text columns.",
                    "observed": [entry["observed"] for entry in entries],
                    "suggested_fix": (
                        "Verify the page layout manually against the selected "
                        "conference template."
                    ),
                })

        mandatory_failure = bool(mismatched_pages or layout_results["fail"])
        mandatory_unassessed = bool(layout_results["unassessed"])
        if mandatory_failure:
            status = "format_issues_found"
        elif mandatory_unassessed:
            status = "manual_review_needed"
        else:
            status = "passed_automated_checks"

        return {
            "status": status,
            "profile": {
                key: value
                for key, value in profile.items()
                if key != "rules"
            },
            "source_url": profile["source_url"],
            "page_count": document.page_count,
            "rules": profile["rules"],
            "findings": findings,
            "unchecked_items": unchecked,
            "human_review_required": [
                "Body font size and page margins are outside the verified automated scope.",
                "Venue-specific content, references, anonymity, and submission requirements need human review.",
            ],
        }
    finally:
        document.close()
