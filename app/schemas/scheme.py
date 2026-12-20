
from datetime import date
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, model_validator

TRUSTED_GOVERNMENT_DOMAIN_SUFFIXES = (
    "gov.in",
    "nic.in",
)


def is_trusted_government_url(url: str) -> bool:
    """Check HTTPS and an approved Indian government domain suffix.

    This is a structural domain check, not proof of authenticity.
    """
    try:
        parsed = urlsplit(url)
        hostname = (parsed.hostname or "").lower().rstrip(".")
    except ValueError:
        return False

    if parsed.scheme != "https" or not hostname:
        return False

    return any(
        hostname == suffix or hostname.endswith(f".{suffix}")
        for suffix in TRUSTED_GOVERNMENT_DOMAIN_SUFFIXES
    )


class SchemeDocument(BaseModel):
    """Structured document requirement with provenance."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    requirement_status: Literal[
        "required",
        "optional",
        "conditional",
        "unverified",
    ] = "unverified"
    condition: str | None = None
    source_url: str | None = None
    evidence_note: str = (
        "Document requirement not independently verified."
    )

    @model_validator(mode="after")
    def validate_requirement(self):
        if (
            self.requirement_status == "conditional"
            and not self.condition
        ):
            raise ValueError(
                "Conditional documents require a condition."
            )
        return self

class PublicationApproval(BaseModel):
    """Explicit authorization to publish an official scheme."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["pending", "approved", "blocked"]

    approved_by: str | None = None
    approved_on: date | None = None
    approval_reference: str | None = None
    reconciliation_evidence: str | None = None

    @model_validator(mode="after")
    def validate_approval(self):
        if self.status == "approved":
            required_fields = {
                "approved_by": self.approved_by,
                "approved_on": self.approved_on,
                "approval_reference": self.approval_reference,
                "reconciliation_evidence": (
                    self.reconciliation_evidence
                ),
            }

            missing = [
                name for name, value in required_fields.items()
                if not value or (
                    isinstance(value, str) and not value.strip()
                )
            ]

            if missing:
                raise ValueError(
                    "Approved publication requires: "
                    + ", ".join(missing)
                )

            if (
                self.approved_on is not None
                and self.approved_on > date.today()
            ):
                raise ValueError(
                    "Approval date cannot be in the future."
                )

        return self

class SchemeRecord(BaseModel):
    """Standardized and source-aware scheme record."""

    model_config = ConfigDict(extra="forbid")

    # Identity
    scheme_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    description: str = ""
    publication_approval: PublicationApproval | None = None
    # Geographic and beneficiary coverage
    state: str = Field(min_length=1)
    occupation: list[str] = Field(min_length=1)

    # Eligibility criteria
    age_min: int | None = Field(default=None, ge=0)
    age_max: int | None = Field(default=None, ge=0)
    income_max_inr: float | None = Field(default=None, ge=0)
    land_max_acres: float | None = Field(default=None, ge=0)

    # Benefits and application information
    benefit_description: str | None = None
    benefit_amount_inr: float | None = Field(default=None, ge=0)
    benefit_frequency: str | None = None
    exclusions: list[str] = Field(default_factory=list)
    application_process: list[str] = Field(default_factory=list)
    application_url: str | None = None

    # Document requirements
    documents: list[SchemeDocument | str] = Field(
        default_factory=list
    )

    # Source and verification metadata
    source_type: Literal["synthetic_demo", "official"]
    source_name: str = Field(min_length=1)
    source_url: str = ""
    source_checked_on: str

    verification_status: Literal[
        "not_applicable",
        "unverified",
        "verified",
    ]

    verification_method: Literal[
        "not_verified",
        "manual_review",
        "trusted_api",
    ] = "not_verified"

    verification_evidence: str | None = None

    department: str | None = None
    evidence_note: str = Field(min_length=1)
    is_demo: bool

    @model_validator(mode="after")
    def validate_scheme(self):
        # Validate age range.
        if (
            self.age_min is not None
            and self.age_max is not None
            and self.age_min > self.age_max
        ):
            raise ValueError(
                "age_min cannot be greater than age_max."
            )

        # Synthetic records must never claim official verification.
        if self.source_type == "synthetic_demo":
            if self.is_demo is not True:
                raise ValueError(
                    "Synthetic records must have is_demo=true."
                )

            if self.verification_status != "not_applicable":
                raise ValueError(
                    "Synthetic records must use "
                    "verification_status='not_applicable'."
                )

            if self.verification_method != "not_verified":
                raise ValueError(
                    "Synthetic records cannot have a verification method."
                )

            if self.verification_evidence is not None:
                raise ValueError(
                    "Synthetic records cannot claim verification evidence."
                )

            if self.publication_approval is not None:
                raise ValueError(
                    "Synthetic records cannot have publication approval."
                )

        # Official records must satisfy provenance requirements.
        if self.source_type == "official":
            if (
                self.publication_approval is not None
                and self.publication_approval.status == "approved"
                and self.verification_status != "verified"
            ):
                raise ValueError(
                    "Publication approval requires verified scheme metadata."
                )

            if self.is_demo is not False:
                raise ValueError(
                    "Official records must have is_demo=false."
                )

            if self.verification_status == "not_applicable":
                raise ValueError(
                    "Official records cannot use "
                    "verification_status='not_applicable'."
                )

            if self.verification_status == "unverified":
                if self.verification_method != "not_verified":
                    raise ValueError(
                        "Unverified records must use "
                        "verification_method='not_verified'."
                    )

                if self.verification_evidence is not None:
                    raise ValueError(
                        "Unverified records cannot claim verification evidence."
                    )

            if self.verification_status == "verified":
                if not is_trusted_government_url(self.source_url):
                    raise ValueError(
                        "Verified records require HTTPS on an approved "
                        "government domain ending in gov.in or nic.in."
                    )

                if not self.department:
                    raise ValueError(
                        "Verified official records require a department."
                    )

                if self.verification_method == "not_verified":
                    raise ValueError(
                        "Verified records require a verification method."
                    )

                if not self.verification_evidence or not (
                    self.verification_evidence.strip()
                ):
                    raise ValueError(
                        "Verified records require verification evidence."
                    )

                try:
                    checked_date = date.fromisoformat(
                        self.source_checked_on
                    )
                except (TypeError, ValueError):
                    raise ValueError(
                        "Verified records require source_checked_on "
                        "in YYYY-MM-DD format."
                    )

                if checked_date > date.today():
                    raise ValueError(
                        "source_checked_on cannot be in the future."
                    )

        return self
