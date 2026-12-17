
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CitizenProfile(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(
        default="Citizen",
        min_length=1,
        max_length=80
    )

    state: str | None = Field(
        default=None,
        min_length=2,
        max_length=60
    )

    occupation: str | None = Field(
        default=None,
        min_length=2,
        max_length=80
    )

    age: int | None = Field(
        default=None,
        ge=0,
        le=120
    )

    annual_income_inr: int | None = Field(
        default=None,
        ge=0,
        le=100_000_000
    )

    land_holding_acres: float | None = Field(
        default=None,
        ge=0,
        le=100_000
    )

    preferred_language: Literal["Hindi", "English"] = "English"

    consent: bool = False

    additional_context: str | None = Field(
        default=None,
        max_length=1000
    )


class CitizenProfileUpdates(BaseModel):
    """Only fields explicitly supplied by a citizen can be updated."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=80,
    )
    state: str | None = Field(
        default=None,
        min_length=2,
        max_length=60,
    )
    occupation: str | None = Field(
        default=None,
        min_length=2,
        max_length=80,
    )
    age: int | None = Field(
        default=None,
        ge=0,
        le=120,
    )
    annual_income_inr: int | None = Field(
        default=None,
        ge=0,
        le=100_000_000,
    )
    land_holding_acres: float | None = Field(
        default=None,
        ge=0,
        le=100_000,
    )
    preferred_language: Literal["Hindi", "English"] | None = None
    additional_context: str | None = Field(
        default=None,
        max_length=1000,
    )


class ContinueAssistRequest(BaseModel):
    """Authenticated request to continue an existing assistance case."""

    model_config = ConfigDict(extra="forbid")

    access_token: str = Field(min_length=20, max_length=200)
    consent: bool
    updates: CitizenProfileUpdates = Field(
        default_factory=CitizenProfileUpdates
    )

    @model_validator(mode="after")
    def require_consent(self):
        if not self.consent:
            raise ValueError(
                "Please provide consent before continuing."
            )
        return self


# Backward-compatible aliases.
CitizenProfileContinuation = ContinueAssistRequest
CitizenProfileContinuationRequest = ContinueAssistRequest

