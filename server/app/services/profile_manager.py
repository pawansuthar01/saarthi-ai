from sqlalchemy.orm import Session

from app.db.models import Profile, User, ProviderProfile
from app.schemas.profile import ProfileUpdate, UserProfile, joined_at
from app.routes.deps import is_admin_user


def ensure_profile(db: Session, user: User) -> Profile:
    if user.profile:
        return user.profile

    profile = Profile(user_id=user.id, first_name=user.name or "", last_name="")
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def ensure_provider_profile(db: Session, user: User) -> ProviderProfile:
    if user.provider_profile:
        return user.provider_profile

    provider = ProviderProfile(user_id=user.id)
    db.add(provider)
    db.commit()
    db.refresh(provider)
    return provider


def profile_to_schema(user: User, profile: Profile) -> UserProfile:
    first = profile.first_name or (user.name or "").split(" ")[0] if (profile.first_name or user.name) else ""
    last = profile.last_name or " ".join((user.name or "").split(" ")[1:])
    name = f"{first} {last}".strip() or user.name or "User"
    
    provider = user.provider_profile

    return UserProfile(
        id=str(user.id),
        name=name,
        firstName=first,
        lastName=last,
        phone=user.phone,
        avatar=profile.avatar or "",
        role=profile.role or "",
        desiredJob=profile.desired_job or "",
        skills=profile.skills or "",
        about=profile.about or "",
        language=profile.language or "English",
        themePreference=profile.theme_preference or "light",
        department=profile.department or "",
        opportunityFocus=profile.opportunity_focus or "",
        joinedAt=joined_at(user.created_at),
        accountType=profile.account_type or "seeker",
        isAdmin=is_admin_user(user),
        
        # Seeker fields
        education=profile.education or "",
        location=profile.location or "",
        incomeRange=profile.income_range or "",
        familyContext=profile.family_context or "",
        
        # Provider fields
        organizationName=provider.organization_name if provider else "",
        organizationType=provider.organization_type if provider else "",
        website=provider.website if provider else "",
        providerRole=provider.role if provider else "",
        providerLocation=provider.location if provider else "",
        opportunityTypes=provider.opportunity_types if provider else []
    )


def update_profile(db: Session, user: User, data: ProfileUpdate, mark_onboarded: bool = False) -> UserProfile:
    profile = ensure_profile(db, user)
    payload = data.model_dump(exclude_unset=True)

    if "firstName" in payload:
        profile.first_name = payload["firstName"] or ""
    if "lastName" in payload:
        profile.last_name = payload["lastName"] or ""
    if "name" in payload and payload["name"] and not (profile.first_name or profile.last_name):
        pieces = payload["name"].split(" ", 1)
        profile.first_name = pieces[0]
        profile.last_name = pieces[1] if len(pieces) > 1 else ""
    if "avatar" in payload:
        profile.avatar = payload["avatar"] or ""
    if "role" in payload:
        profile.role = payload["role"] or ""
    if "desiredJob" in payload:
        profile.desired_job = payload["desiredJob"] or ""
    if "skills" in payload:
        profile.skills = payload["skills"] or ""
    if "about" in payload:
        profile.about = payload["about"] or ""
    if "language" in payload:
        profile.language = payload["language"] or "English"
    if "themePreference" in payload:
        profile.theme_preference = payload["themePreference"] or "light"
    if "department" in payload:
        profile.department = payload["department"] or ""
    if "opportunityFocus" in payload:
        profile.opportunity_focus = payload["opportunityFocus"] or ""
    if "education" in payload:
        profile.education = payload["education"] or ""
    if "location" in payload:
        profile.location = payload["location"] or ""
    if "incomeRange" in payload:
        profile.income_range = payload["incomeRange"] or ""
    if "familyContext" in payload:
        profile.family_context = payload["familyContext"] or ""
    if "accountType" in payload:
        profile.account_type = payload["accountType"] or "seeker"
        if profile.account_type == "provider":
            ensure_provider_profile(db, user)

    # Provider specific fields
    if any(k in payload for k in ["organizationName", "organizationType", "website", "providerRole", "providerLocation", "opportunityTypes"]):
        provider = ensure_provider_profile(db, user)
        if "organizationName" in payload:
            provider.organization_name = payload["organizationName"] or ""
        if "organizationType" in payload:
            provider.organization_type = payload["organizationType"] or ""
        if "website" in payload:
            provider.website = payload["website"] or ""
        if "providerRole" in payload:
            provider.role = payload["providerRole"] or ""
        if "providerLocation" in payload:
            provider.location = payload["providerLocation"] or ""
        if "opportunityTypes" in payload:
            provider.opportunity_types = payload["opportunityTypes"] or []
        db.add(provider)

    user.name = f"{profile.first_name} {profile.last_name}".strip() or user.name
    if mark_onboarded:
        user.is_onboarded = True

    db.commit()
    db.refresh(user)
    db.refresh(profile)
    # Keep live recommendations current after meaningful seeker facts change.
    # This is best-effort: a matching/notification outage must never roll back a
    # successfully saved profile.
    matching_fields = {"skills", "about", "education", "location", "role", "desiredJob", "opportunityFocus", "incomeRange", "accountType"}
    if profile.account_type == "seeker" and matching_fields.intersection(payload):
        try:
            from app.services.matching_engine import matching_engine
            matching_engine.rematch_seeker(db, user.id)
        except Exception:
            db.rollback()
    return profile_to_schema(user, profile)
