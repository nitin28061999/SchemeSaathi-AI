
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.scheme import (
    SchemeRecord,
    is_trusted_government_url,
)
from app.schemas.scheme_source import SchemeSource


class VerificationDecision(BaseModel):
    """Structured result of the official-scheme publication check."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["approved", "pending", "blocked"]
    reasons: list[str]
    qualifying_source_ids: list[str]


def evaluate_scheme_publication(
    scheme: SchemeRecord,
    sources: list[SchemeSource],
    today: date | None = None,
) -> VerificationDecision:
    """Evaluate whether an official scheme is safe to publish."""

    reference_date = today or date.today()

    if scheme.source_type != "official":
        return VerificationDecision(
            status="blocked",
            reasons=[
                (
                    "Publication verification policy applies only "
                    "to official scheme records."
                )
            ],
            qualifying_source_ids=[],
        )

    linked_sources = [
        source
        for source in sources
        if source.scheme_id == scheme.scheme_id
    ]

    # An unresolved conflict blocks publication, even if another
    # linked source is marked current.
    conflicting_sources = [
        source
        for source in linked_sources
        if source.source_status == "conflicting"
    ]

    if conflicting_sources:
        return VerificationDecision(
            status="blocked",
            reasons=[
                "Unresolved conflicting source evidence exists: "
                + ", ".join(
                    source.source_id
                    for source in conflicting_sources
                )
            ],
            qualifying_source_ids=[],
        )

    approval = scheme.publication_approval

    if approval is not None and approval.status == "blocked":
        return VerificationDecision(
            status="blocked",
            reasons=["Publication approval is explicitly blocked."],
            qualifying_source_ids=[],
        )

    if scheme.verification_status != "verified":
        return VerificationDecision(
            status="pending",
            reasons=["Official scheme metadata is not verified."],
            qualifying_source_ids=[],
        )

    if approval is None or approval.status != "approved":
        return VerificationDecision(
            status="pending",
            reasons=["Explicit publication approval is missing."],
            qualifying_source_ids=[],
        )

    qualifying_sources = []

    for source in linked_sources:
        if source.source_status != "current":
            continue

        if not is_trusted_government_url(source.source_url):
            continue

        if source.reviewed_on is None:
            continue

        if source.reviewed_on > reference_date:
            continue

        if (reference_date - source.reviewed_on).days > 365:
            continue

        if source.retrieved_at.date() > reference_date:
            continue

        if (
            source.effective_from is not None
            and source.effective_from > reference_date
        ):
            continue

        if (
            source.effective_to is not None
            and source.effective_to < reference_date
        ):
            continue

        qualifying_sources.append(source)

    if not qualifying_sources:
        return VerificationDecision(
            status="pending",
            reasons=[
                (
                    "No sufficiently recent, trusted, currently "
                    "effective government source qualifies."
                )
            ],
            qualifying_source_ids=[],
        )

    return VerificationDecision(
        status="approved",
        reasons=[
            (
                "Explicit publication approval, verified metadata, "
                "and qualifying current source evidence are present."
            )
        ],
        qualifying_source_ids=[
            source.source_id
            for source in qualifying_sources
        ],
    )
