from datetime import date, datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
    model_validator,
)

SourceStatus = Literal[
    "under_review",
    "historical",
    "current",
    "conflicting",
    "expired",
]

SourceType = Literal[
    "government_portal",
    "government_guideline",
    "government_notification",
    "government_circular",
]

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


def is_https_url(url: str) -> bool:
    """Check that a source uses HTTPS."""
    try:
        parsed = urlsplit(url)
        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
        )
    except ValueError:
        return False


class SchemeSource(BaseModel):
    """Evidence record for an individual scheme source."""

    model_config = ConfigDict(extra="forbid")

    source_id: NonEmptyText
    scheme_id: NonEmptyText

    title: NonEmptyText
    department: NonEmptyText

    source_type: SourceType
    source_status: SourceStatus

    source_url: NonEmptyText

    publication_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None

    retrieved_at: datetime
    reviewed_on: date | None = None

    language: str = "Hindi"

    page_reference: str | None = None
    section_reference: str | None = None

    evidence_note: NonEmptyText

    @model_validator(mode="after")
    def validate_source(self) -> "SchemeSource":
        if not is_https_url(self.source_url):
            raise ValueError(
                "Scheme sources must use a valid HTTPS URL."
            )

        if (
            self.effective_from is not None
            and self.effective_to is not None
            and self.effective_from > self.effective_to
        ):
            raise ValueError(
                "effective_from cannot be later than effective_to."
            )

        if (
            self.source_status == "current"
            and self.effective_to is not None
            and self.effective_to < date.today()
        ):
            raise ValueError(
                "An expired source cannot have current status."
            )
        if (
            self.source_status == "current"
            and self.reviewed_on is None
        ):
            raise ValueError(
                "Current source evidence requires a review date."
            )
        return self
