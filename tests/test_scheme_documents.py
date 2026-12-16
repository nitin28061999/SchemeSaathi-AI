
import pytest
from pydantic import ValidationError

from app.schemas.scheme import SchemeDocument


def test_required_document_is_accepted():
    document = SchemeDocument(
        name="Identity proof",
        requirement_status="required",
        evidence_note="Example test requirement.",
    )

    assert document.name == "Identity proof"
    assert document.requirement_status == "required"


def test_optional_document_is_accepted():
    document = SchemeDocument(
        name="Bank account proof",
        requirement_status="optional",
    )

    assert document.requirement_status == "optional"


def test_conditional_document_requires_condition():
    with pytest.raises(ValidationError):
        SchemeDocument(
            name="Landholding record",
            requirement_status="conditional",
        )


def test_conditional_document_with_condition_is_accepted():
    document = SchemeDocument(
        name="Landholding record",
        requirement_status="conditional",
        condition="Only where land ownership is an eligibility criterion.",
    )

    assert document.condition is not None


def test_unverified_document_is_default():
    document = SchemeDocument(name="Identity proof")

    assert document.requirement_status == "unverified"


def test_unexpected_document_field_is_rejected():
    with pytest.raises(ValidationError):
        SchemeDocument(
            name="Identity proof",
            unknown_field="unexpected", # pyright: ignore[reportCallIssue]
        )
