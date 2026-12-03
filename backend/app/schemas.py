"""Validated inputs for the offline matching demo."""

from typing import Literal
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
    model_validator,
)

Role = Literal["backend", "frontend", "data", "ai", "software", "qa"]
WorkMode = Literal["onsite", "remote", "hybrid"]


class HardConstraints(BaseModel):
    model_config = ConfigDict(extra="forbid")
    duration: StrictBool = False
    stipend: StrictBool = False
    location: StrictBool = False
    work_mode: StrictBool = False


class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skills: list[str] = Field(default_factory=list, max_length=30)
    graduation_year: int | None = Field(default=None, ge=2020, le=2040)
    country_code: str = Field(default="IN", pattern=r"^[A-Z]{2}$")
    preferred_roles: list[Role] = Field(default_factory=list, max_length=6)
    preferred_locations: list[str] = Field(default_factory=list, max_length=20)
    preferred_work_modes: list[WorkMode] = Field(default_factory=list, max_length=3)
    max_duration_months: int | None = Field(default=None, ge=1, le=24)
    min_stipend_monthly_inr: int | None = Field(default=None, ge=0, le=1000000)
    hard_constraints: HardConstraints = Field(default_factory=HardConstraints)

    @field_validator("country_code", mode="before")
    @classmethod
    def country_upper(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("skills", "preferred_locations")
    @classmethod
    def clean_strings(cls, values):
        cleaned = []
        seen = set()
        for value in values:
            if not isinstance(value, str):
                raise ValueError("Entries must be text")
            text = value.strip()
            if not text or len(text) > 80:
                raise ValueError("Entries must be 1 to 80 characters")
            key = text.casefold()
            if key not in seen:
                seen.add(key)
                cleaned.append(text)
        return cleaned

    @field_validator("preferred_roles", "preferred_work_modes")
    @classmethod
    def deduplicate_choices(cls, values):
        return list(dict.fromkeys(values))

    @model_validator(mode="after")
    def hard_constraints_have_values(self):
        required = {
            "duration": self.max_duration_months,
            "stipend": self.min_stipend_monthly_inr,
            "location": self.preferred_locations,
            "work_mode": self.preferred_work_modes,
        }
        for field, value in required.items():
            if getattr(self.hard_constraints, field) and not value and value != 0:
                raise ValueError(f"A hard {field} constraint needs a value")
        return self
