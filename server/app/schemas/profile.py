from datetime import datetime
from pydantic import BaseModel


class UserProfile(BaseModel):
    id: str
    name: str
    firstName: str
    lastName: str
    phone: str
    email: str = ""
    avatar: str = ""
    role: str = ""
    desiredJob: str = ""
    skills: str = ""
    about: str = ""
    language: str = "English"
    themePreference: str = "light"
    department: str = ""
    opportunityFocus: str = ""
    joinedAt: str = ""
    accountType: str = "seeker"
    isAdmin: bool = False

    # Seeker fields
    education: str = ""
    location: str = ""
    incomeRange: str = ""
    familyContext: str = ""

    # Provider fields
    organizationName: str = ""
    organizationType: str = ""
    website: str = ""
    providerRole: str = ""
    providerLocation: str = ""
    opportunityTypes: list[str] = []


class ProfileUpdate(BaseModel):
    firstName: str | None = None
    lastName: str | None = None
    name: str | None = None
    avatar: str | None = None
    role: str | None = None
    desiredJob: str | None = None
    skills: str | None = None
    about: str | None = None
    language: str | None = None
    themePreference: str | None = None
    department: str | None = None
    opportunityFocus: str | None = None
    education: str | None = None
    location: str | None = None
    incomeRange: str | None = None
    familyContext: str | None = None
    accountType: str | None = None

    # Provider fields
    organizationName: str | None = None
    organizationType: str | None = None
    website: str | None = None
    providerRole: str | None = None
    providerLocation: str | None = None
    opportunityTypes: list[str] | None = None


def joined_at(value: datetime | None) -> str:
    if not value:
        return ""
    return value.strftime("%B %Y")
