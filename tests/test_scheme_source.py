from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from app.schemas.scheme_source import SchemeSource


@pytest.fixture
def source_record():
    return {
        "source_id": "SRC-MUSHROOM-001",
        "scheme_id": "RJ-MUSHROOM-001",
        "title": "Mission for Integrated Development of Horticulture Guidelines",
        "department": "Rajasthan Horticulture Department",
        "source_type": "government_guideline",
        "source_status": "historical",
        "source_url": "https://horticulture.rajasthan.gov.in/guideline.pdf",
        "publication_date": "2022-04-01",
        "effective_from": "2022-04-01",
        "effective_to": "2023-03-31",
        "retrieved_at": datetime.now(UTC),
        "reviewed_on": "2026-12-19",
        "language": "English",
        "page_reference": "Printed page 11; PDF page 18",
        "section_reference": "Mushroom production assistance",
        "evidence_note": (
            "Historical guideline. Does not establish current benefits."
        ),
    }


def test_valid_historical_source_is_accepted(source_record):
    source = SchemeSource.model_validate(source_record)

    assert source.source_id == "SRC-MUSHROOM-001"
    assert source.source_status == "historical"
    assert source.effective_to == date(2023, 3, 31)


def test_non_https_source_is_rejected(source_record):
    source_record["source_url"] = (
        "http://horticulture.rajasthan.gov.in/guideline.pdf"
    )

    with pytest.raises(ValidationError):
        SchemeSource.model_validate(source_record)


def test_invalid_effective_date_range_is_rejected(source_record):
    source_record["effective_from"] = "2023-04-01"
    source_record["effective_to"] = "2022-04-01"

    with pytest.raises(ValidationError):
        SchemeSource.model_validate(source_record)


def test_expired_source_cannot_be_marked_current(source_record):
    source_record["source_status"] = "current"

    with pytest.raises(ValidationError):
        SchemeSource.model_validate(source_record)


def test_conflicting_source_can_be_recorded(source_record):
    source_record["source_status"] = "conflicting"

    source = SchemeSource.model_validate(source_record)

    assert source.source_status == "conflicting"


def test_unknown_fields_are_rejected(source_record):
    source_record["unreviewed_claim"] = "Some unsupported claim"

    with pytest.raises(ValidationError):
        SchemeSource.model_validate(source_record)


def test_current_source_requires_review_date(source_record):
    source_record["source_status"] = "current"
    source_record["effective_to"] = None
    source_record["reviewed_on"] = None

    with pytest.raises(ValidationError):
        SchemeSource.model_validate(source_record)


def test_whitespace_only_title_is_rejected(source_record):
    source_record["title"] = "   "

    with pytest.raises(ValidationError):
        SchemeSource.model_validate(source_record)
