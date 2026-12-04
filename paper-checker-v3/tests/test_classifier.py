import pytest

from classifier import classify_category


@pytest.mark.parametrize(
    ("title", "category"),
    [
        ("Real-time object detection for autonomous systems", "Computer Vision"),
        ("A neural approach to machine translation", "Natural Language Processing"),
        ("An intrusion detection system for enterprise networks", "Cybersecurity"),
    ],
)
def test_classifies_meaningful_research_phrases(title, category):
    result = classify_category(title)

    assert result["status"] == "classified"
    assert result["category"] == category


def test_object_detection_in_abstract_classifies_as_computer_vision():
    result = classify_category(None, "<jats:p>Fast OBJECT-DETECTION methods.</jats:p>")

    assert result["category"] == "Computer Vision"


@pytest.mark.parametrize(
    ("title", "abstract", "candidates"),
    [
        ("A study of scientific progress", None, None),
        (
            "Object detection and machine translation",
            None,
            ["Computer Vision", "Natural Language Processing"],
        ),
    ],
)
def test_weak_or_conflicting_evidence_is_undetermined(title, abstract, candidates):
    result = classify_category(title, abstract)

    assert result["status"] == "undetermined"
    assert result["category"] == "Category undetermined"
    if candidates:
        assert result["candidates"] == candidates
