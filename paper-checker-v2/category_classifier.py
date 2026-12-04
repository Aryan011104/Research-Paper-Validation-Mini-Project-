"""Explainable keyword-based classification of research-paper topics."""

import re
from html.parser import HTMLParser


CATEGORY_DEFINITIONS = {
    "Computer Vision and Image Processing": {
        "specific": (
            ("object detection", 6),
            ("image segmentation", 6),
            ("semantic segmentation", 6),
            ("instance segmentation", 6),
            ("image processing", 5),
            ("computer vision", 5),
            ("image classification", 5),
            ("visual recognition", 5),
            ("face recognition", 5),
            ("image restoration", 5),
        ),
        "broad": (("image", 1), ("visual", 1)),
    },
    "Natural Language Processing": {
        "specific": (
            ("machine translation", 6),
            ("natural language processing", 6),
            ("named entity recognition", 6),
            ("sentiment analysis", 5),
            ("text classification", 5),
            ("question answering", 5),
            ("language generation", 5),
            ("speech recognition", 5),
            ("text summarization", 5),
        ),
        "broad": (("language", 1), ("text", 1)),
    },
    "Artificial Intelligence and Machine Learning": {
        "specific": (
            ("machine learning", 6),
            ("deep learning", 6),
            ("reinforcement learning", 6),
            ("supervised learning", 6),
            ("unsupervised learning", 6),
            ("artificial intelligence", 5),
            ("neural network", 5),
            ("neural networks", 5),
            ("transfer learning", 5),
            ("generative adversarial network", 5),
        ),
        "broad": (("learning", 1), ("model", 1)),
    },
    "Cybersecurity": {
        "specific": (
            ("intrusion detection", 6),
            ("cybersecurity", 6),
            ("cyber security", 6),
            ("network security", 5),
            ("malware detection", 5),
            ("security vulnerability", 5),
            ("penetration testing", 5),
            ("cryptographic protocol", 5),
            ("access control", 4),
        ),
        "broad": (("security", 1), ("privacy", 1)),
    },
    "Computer Networks and Communications": {
        "specific": (
            ("wireless sensor network", 6),
            ("computer network", 5),
            ("wireless network", 5),
            ("network routing", 5),
            ("communication protocol", 5),
            ("wireless communication", 5),
            ("mobile ad hoc network", 5),
            ("5g network", 5),
            ("data communication", 4),
        ),
        "broad": (("network", 1), ("communication", 1)),
    },
    "Internet of Things and Embedded Systems": {
        "specific": (
            ("internet of things", 6),
            ("embedded system", 6),
            ("iot", 5),
            ("wireless sensor node", 5),
            ("sensor node", 5),
            ("edge computing", 5),
            ("internet of things device", 5),
            ("real time embedded", 5),
        ),
        "broad": (("embedded", 1), ("system", 1)),
    },
    "Robotics and Control": {
        "specific": (
            ("robot navigation", 6),
            ("robotics", 5),
            ("robotic", 5),
            ("autonomous robot", 5),
            ("path planning", 5),
            ("motion planning", 5),
            ("robot control", 5),
            ("manipulator control", 5),
            ("control system", 4),
        ),
        "broad": (("control", 1), ("autonomous", 1)),
    },
    "Software Engineering": {
        "specific": (
            ("software engineering", 6),
            ("software testing", 6),
            ("program analysis", 5),
            ("software maintenance", 5),
            ("code review", 5),
            ("bug localization", 5),
            ("continuous integration", 5),
            ("software architecture", 5),
            ("requirements engineering", 5),
        ),
        "broad": (("software", 1), ("program", 1)),
    },
    "Power and Energy Systems": {
        "specific": (
            ("power system", 6),
            ("smart grid", 6),
            ("renewable energy", 6),
            ("energy storage", 5),
            ("photovoltaic", 5),
            ("wind power", 5),
            ("power generation", 5),
            ("electric vehicle charging", 5),
        ),
        "broad": (("energy", 1), ("power", 1), ("system", 1)),
    },
    "Biomedical and Health Informatics": {
        "specific": (
            ("health informatics", 6),
            ("medical imaging", 6),
            ("clinical decision support", 6),
            ("electronic health record", 6),
            ("patient monitoring", 5),
            ("disease diagnosis", 5),
            ("biomedical", 5),
            ("drug discovery", 5),
            ("clinical data", 4),
        ),
        "broad": (("health", 1), ("medical", 1), ("patient", 1)),
    },
}

_CATEGORY_THRESHOLD = 4


class _MarkupTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def _strip_markup(value):
    extractor = _MarkupTextExtractor()
    extractor.feed(value)
    extractor.close()
    return " ".join(" ".join(extractor.parts).split())


def _normalize(value):
    return " ".join(re.sub(r"[\W_]+", " ", value.casefold()).split())


def _contains_phrase(normalized_text, normalized_phrase):
    return (" " + normalized_phrase + " ") in (" " + normalized_text + " ")


def classify_research_topic(title=None, abstract=None, subject_terms=None):
    """Return a category estimate and the keyword evidence supporting it."""
    fields = {}
    if isinstance(title, str) and title.strip():
        fields["title"] = title.strip()
    if isinstance(abstract, str) and abstract.strip():
        fields["abstract"] = _strip_markup(abstract)
    if isinstance(subject_terms, (list, tuple)):
        subject_text = " ".join(
            term.strip() for term in subject_terms if isinstance(term, str) and term.strip()
        )
        if subject_text:
            fields["subject_terms"] = subject_text

    normalized_fields = {name: _normalize(value) for name, value in fields.items()}
    scores = {}
    matched_by_category = {}
    evidence_by_category = {}

    for category, definition in CATEGORY_DEFINITIONS.items():
        score = 0
        matched = []
        evidence_fields = []
        has_specific_evidence = False

        for strength in ("specific", "broad"):
            for phrase, weight in definition[strength]:
                normalized_phrase = _normalize(phrase)
                phrase_fields = [
                    name for name, text in normalized_fields.items()
                    if text and _contains_phrase(text, normalized_phrase)
                ]
                if not phrase_fields:
                    continue
                score += weight
                matched.append(phrase)
                for name in phrase_fields:
                    if name not in evidence_fields:
                        evidence_fields.append(name)
                if strength == "specific":
                    has_specific_evidence = True

        if has_specific_evidence and score >= _CATEGORY_THRESHOLD:
            scores[category] = score
            matched_by_category[category] = matched
            evidence_by_category[category] = evidence_fields

    if not scores:
        return {
            "status": "insufficient_evidence",
            "category": None,
            "candidate_categories": [],
            "matched_terms": [],
            "evidence_fields": [],
            "message": (
                "There is not enough topic-specific evidence to estimate a supported "
                "research topic."
            ),
        }

    best_score = max(scores.values())
    candidates = [category for category, score in scores.items() if score == best_score]
    matched_terms = []
    evidence_fields = []
    for candidate in candidates:
        for term in matched_by_category[candidate]:
            if term not in matched_terms:
                matched_terms.append(term)
        for field in evidence_by_category[candidate]:
            if field not in evidence_fields:
                evidence_fields.append(field)

    if len(candidates) > 1:
        return {
            "status": "ambiguous",
            "category": None,
            "candidate_categories": candidates,
            "matched_terms": matched_terms,
            "evidence_fields": evidence_fields,
            "message": "The paper has equally strong evidence for multiple research topics.",
        }

    category = candidates[0]
    return {
        "status": "classified",
        "category": category,
        "candidate_categories": candidates,
        "matched_terms": matched_terms,
        "evidence_fields": evidence_fields,
        "message": "Estimated research topic: " + category + ".",
    }
