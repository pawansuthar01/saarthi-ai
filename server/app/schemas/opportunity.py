from datetime import datetime

from typing import Any
from pydantic import BaseModel, Field


class OpportunityOut(BaseModel):
    id: str
    title: str
    category: str
    description: str
    eligibility: str
    requiredDocuments: list[str]
    officialApplyUrl: str
    officialWebsiteUrl: str
    sourceName: str
    sourceUrl: str
    lastVerifiedAt: str
    deadline: str | None = None
    location: str | None = None
    status: str = "active"
    meta: dict[str, Any] = Field(default_factory=dict)
    createdAt: str | None = None
    updatedAt: str | None = None


class OpportunityCreate(BaseModel):
    title: str
    category: str
    description: str
    eligibility: str = ""
    requiredDocuments: list[str] = []
    officialApplyUrl: str = ""
    officialWebsiteUrl: str = ""
    deadline: str | None = None
    location: str = ""
    salary: str = ""
    experience: str = ""
    qualification: str = ""


class ProviderOpportunityUpdate(BaseModel):
    """Provider-owned listing fields that can be changed from the management UI."""
    title: str | None = None
    description: str | None = None
    eligibility: str | None = None
    officialApplyUrl: str | None = None
    officialWebsiteUrl: str | None = None
    location: str | None = None
    salary: str | None = None
    experience: str | None = None
    qualification: str | None = None
    work_mode: str | None = None
    details: dict[str, Any] | None = None
    status: str | None = Field(default=None, pattern="^(draft|provider_published|paused|closed|inactive)$")


class SourceOut(BaseModel):
    id: str
    name: str
    type: str
    baseUrl: str
    isOfficial: bool
    trustLevel: int
    lastIngestedAt: str | None = None


def dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None
