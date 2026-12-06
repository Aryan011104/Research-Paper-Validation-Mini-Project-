"""Classify paper topics using explicit research phrases in Crossref metadata."""

import html
import re


CATEGORY_PHRASES = {
    "Computer Vision": (
        "object detection",
        "computer vision",
        "image segmentation",
        "image classification",
        "object tracking",
        "visual recognition",
        "image retrieval",
        "face recognition",
    ),
    "Natural Language Processing": (
        "machine translation",
        "natural language processing",
        "sentiment analysis",
        "text classification",
        "named entity recognition",
        "question answering",
        "language understanding",
    ),
    "Cybersecurity": (
        "intrusion detection",
        "cybersecurity",
        "cyber security",
        "malware detection",
        "phishing detection",
        "network security",
        "vulnerability detection",
        "ransomware",
    ),
}


def _normalize_metadata(value):
    if not isinstance(value, str):
        return ""
    text = html.unescape(re.sub(r"<[^>]*>", " ", value)).casefold()
    return " ".join(re.sub(r"[^\w]+", " ", text).split())


def classify_category(title=None, abstract=None):
    """Return a category only when metadata contains one clear topic signal."""
    metadata = " " + _normalize_metadata(title) + " " + _normalize_metadata(abstract) + " "
    matches = [
        category
        for category, phrases in CATEGORY_PHRASES.items()
        if any(" " + phrase + " " in metadata for phrase in phrases)
    ]

    if len(matches) == 1:
        category = matches[0]
        return {
            "status": "classified",
            "category": category,
            "message": "Category estimated from the paper's title and abstract.",
        }

    if len(matches) > 1:
        return {
            "status": "undetermined",
            "category": "Category undetermined",
            "message": "The paper metadata contains conflicting research-topic signals.",
            "candidates": matches,
        }

    return {
        "status": "undetermined",
        "category": "Category undetermined",
        "message": "The paper metadata does not contain a strong research-topic phrase.",
    }
