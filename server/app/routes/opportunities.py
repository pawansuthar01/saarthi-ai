from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models import Opportunity, OpportunityCategory, OpportunitySource, RequiredDocument, OpportunityMedia, CandidateMatch, Application, ContactSharingConsent, MutualMatch, NotificationPreference, OpportunityReport, Profile
from app.db.session import get_db

from app.routes.deps import get_current_user
from app.schemas.opportunity import OpportunityOut, SourceOut, OpportunityCreate, ProviderOpportunityUpdate, dt
from app.services.ingestion.source_catalog import SOURCE_CATALOG

router = APIRouter(tags=["opportunities"])


def opportunity_to_out(row: Opportunity) -> OpportunityOut:
    documents = [document.name for document in getattr(row, "_required_documents", [])]
    media = getattr(row, "_media", [])
    banner = next((item for item in media if item.media_type == "banner"), None)
    return OpportunityOut(
        id=str(row.id),
        title=row.title or "",
        category=row.category.name if row.category else "",
        description=row.description or "",
        eligibility=row.eligibility_text or "",
        requiredDocuments=documents,
        officialApplyUrl=row.official_apply_url or "",
        officialWebsiteUrl=row.official_website_url or "",
        sourceName=row.source.name if (row.source and row.source.name) else "Custom Provider",
        sourceUrl=row.source_url or "",
        lastVerifiedAt=dt(row.last_verified_at) or "",
        deadline=dt(row.deadline),
        location=row.location,
        status=row.status or "active",
        createdAt=dt(row.created_at),
        updatedAt=dt(row.updated_at),
        meta={
            "provider": str(row.provider_name) if row.provider_name is not None else "",
            "incomeLimit": str(row.income_limit) if row.income_limit is not None else "",
            "salary": str(row.salary) if row.salary is not None else "",
            "qualification": str(row.qualification) if row.qualification is not None else "",
            "experience": str(row.experience) if row.experience is not None else "",
            "workMode": str(row.work_mode or ""),
            "details": row.details_json or {},
            "bannerAttachmentId": str(banner.attachment_id) if banner and banner.attachment_id else "",
        },
    )


@router.get("/opportunities", response_model=list[OpportunityOut])
def list_opportunities(
    q: str | None = None,
    category: str | None = None,
    limit: int = 20,
    _=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OpportunityOut]:
    stmt = select(Opportunity).where(
        Opportunity.status == "active",
        or_(Opportunity.deadline.is_(None), Opportunity.deadline >= datetime.now(timezone.utc)),
        Opportunity.verified.is_(True),
    )
    if q:
        like = f"%{q}%"
        stmt = stmt.where(Opportunity.normalized_text.ilike(like))
    if category:
        stmt = stmt.join(OpportunityCategory, Opportunity.category_id == OpportunityCategory.id).where(OpportunityCategory.slug == category)
    rows = db.scalars(stmt.order_by(Opportunity.last_verified_at.desc()).limit(max(1, min(limit, 100)))).all()
    attach_required_documents(db, rows)
    return [opportunity_to_out(row) for row in rows]


def _profile_terms(profile: Profile) -> set[str]:
    """Stable profile terms used by the personalized feed; no LLM call per refresh."""
    import re
    source = " ".join([profile.skills or "", profile.education or "", profile.location or "", profile.role or "", profile.desired_job or "", profile.opportunity_focus or "", profile.about or ""])
    return {token.lower() for token in re.findall(r"[a-zA-Z0-9+#.]{2,}", source)}


def _feed_match(profile: Profile, opportunity: Opportunity, cached: CandidateMatch | None) -> dict:
    """Use persisted provider matches when present; otherwise rank verified records deterministically."""
    if cached:
        explanation = cached.match_explanation_json or {}
        reasons = (explanation.get("matched_required") or []) + (explanation.get("matched_preferred") or [])
        return {"score": cached.match_score, "status": cached.match_status, "reasons": reasons, "explanation": explanation.get("reason", "Matched against your profile and opportunity requirements.")}
    profile_terms = _profile_terms(profile)
    text = " ".join([opportunity.title or "", opportunity.description or "", opportunity.eligibility_text or "", opportunity.qualification or "", opportunity.experience or "", opportunity.location or "", opportunity.work_mode or ""]).lower()
    opportunity_terms = {term for term in profile_terms if term in text}
    # Simple, auditable eligibility guards for records with explicit requirements.
    education_mismatch = bool(opportunity.qualification and profile.education and not any(term in opportunity.qualification.lower() for term in _profile_terms(profile) if term in {"bca", "btech", "b.sc", "ba", "diploma", "12th", "10th", "graduate", "undergraduate"}))
    freshness = min(20, len(opportunity_terms) * 8)
    score = min(100, 35 + freshness + (20 if profile.desired_job and profile.desired_job.lower() in text else 0) + (10 if profile.location and profile.location.lower() in text else 0)) if opportunity_terms else 0
    reasons = sorted(opportunity_terms)[:5]
    if education_mismatch:
        return {"score": score, "status": "Not Eligible", "reasons": reasons, "explanation": "Your current education profile does not meet this opportunity's stated qualification."}
    status = "Strong Match" if score >= 75 else "Eligible Match" if score >= 50 else "Not Eligible"
    return {"score": score, "status": status, "reasons": reasons, "explanation": f"Matches your profile through: {', '.join(reasons)}." if reasons else ""}


@router.get("/seeker/opportunity-feed")
def seeker_opportunity_feed(
    q: str | None = None, category: str | None = None, work_mode: str | None = None,
    location: str | None = None, include_near: bool = False, explore: bool = False,
    offset: int = 0, limit: int = 20, user=Depends(get_current_user), db: Session = Depends(get_db),
):
    """Paginated recommendation feed. It never falls back to an unranked marketplace."""
    profile = user.profile
    if not profile or profile.account_type != "seeker":
        raise HTTPException(status_code=403, detail="This personalized feed is available to seeker accounts only")
    stmt = select(Opportunity).where(
        Opportunity.status.in_(["active", "provider_published"]),
        Opportunity.verified.is_(True),
        or_(Opportunity.deadline.is_(None), Opportunity.deadline >= datetime.now(timezone.utc)),
        # A user's provider postings are never recommendations in their seeker feed.
        or_(Opportunity.user_id.is_(None), Opportunity.user_id != user.id),
    )
    if category:
        stmt = stmt.join(OpportunityCategory).where(OpportunityCategory.slug == category)
    if work_mode:
        stmt = stmt.where(Opportunity.work_mode.ilike(f"%{work_mode}%"))
    if location:
        stmt = stmt.where(Opportunity.location.ilike(f"%{location}%"))
    if q:
        stmt = stmt.where(Opportunity.normalized_text.ilike(f"%{q}%"))
    opportunities = db.scalars(stmt).all()
    seeker_actions = {
        application.opportunity_id: application.status
        for application in db.scalars(select(Application).where(Application.user_id == user.id)).all()
    }
    excluded = {opportunity_id for opportunity_id, status in seeker_actions.items() if status == "not_interested"}
    cached = {match.opportunity_id: match for match in db.scalars(select(CandidateMatch).where(CandidateMatch.user_id == user.id)).all()}
    feed = []
    for opportunity in opportunities:
        if opportunity.id in excluded:
            continue
        match = _feed_match(profile, opportunity, cached.get(opportunity.id))
        allowed = match["status"] in {"Strong Match", "Eligible Match"} or (include_near and match["status"] == "Near Match")
        if not allowed and not explore:
            continue
        item = opportunity_to_out(opportunity).model_dump()
        source_name = opportunity.source.name if opportunity.source and opportunity.source.name else "Saarthi"
        internal = bool(opportunity.user_id)
        item.update({
            "match_score": round(match["score"]), "match_status": match["status"] if allowed else "Outside your current profile",
            "why_matched": match["explanation"], "matched_reasons": match["reasons"], "outside_profile": not allowed,
            "source": source_name, "apply_mode": "internal" if internal else "external",
            "apply_url": opportunity.official_apply_url or opportunity.official_website_url or opportunity.source_url,
            "seeker_status": seeker_actions.get(opportunity.id),
        })
        feed.append(item)
    feed.sort(key=lambda item: item["match_score"], reverse=True)
    total = len(feed)
    page_size = max(1, min(limit, 20))
    return {"items": feed[offset:offset + page_size], "total": total, "offset": offset, "limit": page_size, "has_more": offset + page_size < total}


@router.get("/opportunities/my", response_model=list[OpportunityOut])
def list_my_opportunities(
    offset: int = 0,
    limit: int = 20,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OpportunityOut]:
    stmt = select(Opportunity).where(Opportunity.user_id == user.id)
    safe_limit = max(1, min(limit, 20))
    safe_offset = max(0, offset)
    rows = db.scalars(stmt.order_by(Opportunity.created_at.desc()).offset(safe_offset).limit(safe_limit)).all()
    attach_required_documents(db, rows)
    return [opportunity_to_out(row) for row in rows]


@router.get("/opportunities/{opportunity_id}", response_model=OpportunityOut)
def get_opportunity(opportunity_id: UUID, _=Depends(get_current_user), db: Session = Depends(get_db)) -> OpportunityOut:
    row = db.get(Opportunity, opportunity_id)
    if not row:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    attach_required_documents(db, [row])
    return opportunity_to_out(row)


@router.patch("/opportunities/{opportunity_id}/provider", response_model=OpportunityOut)
def update_provider_opportunity(
    opportunity_id: UUID,
    payload: ProviderOpportunityUpdate,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OpportunityOut:
    from app.tools.provider_tools import _validate_listing_values
    values = payload.model_dump(exclude_none=True)
    canonical_values = {
        {"eligibility": "eligibility_text", "officialApplyUrl": "official_apply_url", "officialWebsiteUrl": "official_website_url"}.get(key, key): value
        for key, value in values.items()
    }
    validation_error = _validate_listing_values(canonical_values)
    if validation_error:
        raise HTTPException(status_code=422, detail=validation_error)
    row = db.scalar(select(Opportunity).where(Opportunity.id == opportunity_id, Opportunity.user_id == user.id))
    if not row:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    if row.status == "inactive":
        raise HTTPException(status_code=409, detail="Deleted opportunities are read-only")
    mapping = {"eligibility": "eligibility_text", "officialApplyUrl": "official_apply_url", "officialWebsiteUrl": "official_website_url"}
    for key, value in values.items():
        if key == "details":
            row.details_json = {**(row.details_json or {}), **(value or {})}
        else:
            setattr(row, mapping.get(key, key), value)
    row.normalized_text = " ".join(filter(None, [row.title, row.description, row.eligibility_text, row.location, row.salary, row.experience, row.qualification])).lower()
    if row.status == "provider_published":
        row.verified = True
        row.manually_verified = True
        row.verification_method = "provider_post"
    db.commit()
    db.refresh(row)
    attach_required_documents(db, [row])
    return opportunity_to_out(row)


@router.delete("/opportunities/{opportunity_id}/provider")
def delete_provider_opportunity(
    opportunity_id: UUID,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    row = db.scalar(select(Opportunity).where(Opportunity.id == opportunity_id, Opportunity.user_id == user.id))
    if not row:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    row.status = "inactive"
    db.commit()
    return {"id": str(opportunity_id), "status": "inactive", "deleted": True}


def attach_required_documents(db: Session, rows: list[Opportunity]) -> None:
    if not rows:
        return
    opportunity_ids = [row.id for row in rows]
    documents = db.scalars(select(RequiredDocument).where(RequiredDocument.opportunity_id.in_(opportunity_ids))).all()
    grouped: dict[str, list[RequiredDocument]] = {}
    for document in documents:
        grouped.setdefault(str(document.opportunity_id), []).append(document)
    for row in rows:
        row._required_documents = grouped.get(str(row.id), [])
    media = db.scalars(select(OpportunityMedia).where(OpportunityMedia.opportunity_id.in_(opportunity_ids))).all()
    media_grouped: dict[str, list[OpportunityMedia]] = {}
    for item in media:
        media_grouped.setdefault(str(item.opportunity_id), []).append(item)
    for row in rows:
        row._media = media_grouped.get(str(row.id), [])


@router.get("/sources", response_model=list[SourceOut])
def list_sources(_=Depends(get_current_user), db: Session = Depends(get_db)) -> list[SourceOut]:
    sources = db.scalars(select(OpportunitySource).order_by(OpportunitySource.name)).all()
    return [
        SourceOut(
            id=str(source.id),
            name=source.name,
            type=source.source_type,
            baseUrl=source.base_url,
            isOfficial=source.is_official,
            trustLevel=source.trust_level,
            lastIngestedAt=dt(source.last_ingested_at),
        )
        for source in sources
    ]


@router.get("/sources/catalog")
def source_catalog(_=Depends(get_current_user)) -> list[dict]:
    """Integration readiness and policy for every supported source."""
    return [source.public() for source in SOURCE_CATALOG]


@router.post("/opportunities", response_model=OpportunityOut)
def create_custom_opportunity(
    payload: OpportunityCreate,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OpportunityOut:
    from app.tools.provider_tools import _validate_listing_values
    validation_error = _validate_listing_values({
        "title": payload.title, "category": payload.category, "description": payload.description,
        "location": payload.location, "salary": payload.salary, "experience": payload.experience,
        "qualification": payload.qualification, "eligibility_text": payload.eligibility,
        "official_apply_url": payload.officialApplyUrl, "official_website_url": payload.officialWebsiteUrl,
    }, creating=True)
    if validation_error:
        raise HTTPException(status_code=422, detail=validation_error)
    from app.opportunities.category_registry import ensure_category, resolve_type
    opportunity_type = resolve_type(payload.category)
    if not opportunity_type:
        raise HTTPException(status_code=422, detail="Choose a configured opportunity type or Custom Opportunity.")
    category = ensure_category(db, opportunity_type)

    source = db.scalar(
        select(OpportunitySource).where(OpportunitySource.name == "Custom Provider")
    )
    if not source:
        source = OpportunitySource(
            name="Custom Provider",
            source_type="provider",
            base_url="",
            is_official=True,
            trust_level=100
        )
        db.add(source)
        db.flush()

    deadline_dt = None
    if payload.deadline:
        try:
            deadline_dt = datetime.fromisoformat(payload.deadline.replace("Z", "+00:00"))
        except Exception:
            pass

    opportunity = Opportunity(
        title=payload.title,
        description=payload.description,
        category_id=category.id,
        source_id=source.id,
        user_id=user.id,
        provider_name=user.name or "Provider",
        eligibility_text=payload.eligibility,
        official_apply_url=payload.officialApplyUrl,
        official_website_url=payload.officialWebsiteUrl,
        source_url=payload.officialApplyUrl or f"custom://{user.id}/{payload.title[:30]}",
        deadline=deadline_dt,
        location=payload.location,
        salary=payload.salary,
        experience=payload.experience,
        qualification=payload.qualification,
        normalized_text=f"{payload.title} {payload.description} {payload.eligibility} {payload.location}".lower(),
        verified=True,
        manually_verified=True,
        verification_method="provider_post"
    )
    db.add(opportunity)
    db.flush()

    for doc_name in payload.requiredDocuments:
        doc = RequiredDocument(opportunity_id=opportunity.id, name=doc_name)
        db.add(doc)

    db.commit()
    db.refresh(opportunity)
    
    opportunity._required_documents = db.scalars(
        select(RequiredDocument).where(RequiredDocument.opportunity_id == opportunity.id)
    ).all()
    
    return opportunity_to_out(opportunity)





@router.get("/opportunities/{opportunity_id}/candidates")
def get_opportunity_candidates(
    opportunity_id: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    import uuid as _uuid
    opp = db.scalar(select(Opportunity).where(Opportunity.id == _uuid.UUID(opportunity_id), Opportunity.user_id == user.id))
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")

    from app.tools.provider_candidate_search import search_matching_candidates_impl
    result = search_matching_candidates_impl(db, user, opportunity_id)
    candidates = result.get("candidates", [])
    candidates.sort(key=lambda x: (x.get("has_applied", False), x.get("match_score", 0)), reverse=True)
    return {"candidates": candidates, "total": len(candidates)}


@router.get("/opportunities/{opportunity_id}/applications")
def get_opportunity_applications(
    opportunity_id: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    import uuid
    opp = db.scalar(select(Opportunity).where(Opportunity.id == uuid.UUID(opportunity_id), Opportunity.user_id == user.id))
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")

    apps = db.scalars(select(Application).where(
        Application.opportunity_id == opp.id,
        Application.status.in_(["applied", "interested", "reviewing", "shortlisted", "interview", "selected", "rejected"])
    )).all()
    results = []
    for app in apps:
        profile = app.user.profile
        consent = db.scalar(select(ContactSharingConsent).where(ContactSharingConsent.user_id == app.user_id, ContactSharingConsent.opportunity_id == opp.id))
        
        # Email is not inferred from a phone number.  Only real, expressly
        # authorized contact/profile fields are returned to the provider.
        email = None
        phone = app.user.phone
        
        share_email = consent.share_email if consent else False
        share_phone = consent.share_phone if consent else False
        share_resume = consent.share_resume if consent else False
        share_portfolio = consent.share_portfolio if consent else False
        share_github = consent.share_github if consent else False

        is_full_profile_authorized = bool(consent and consent.share_full_profile and not consent.revoked_at)
        display_name = f"{profile.first_name} {profile.last_name}".strip() if is_full_profile_authorized else f"Candidate #{str(app.user_id)[:4]}"

        results.append({
            "application_id": str(app.id),
            "user_id": str(app.user_id),
            "name": display_name,
            "skills": profile.skills if is_full_profile_authorized else "Authorized matching summary only",
            "experience": profile.role if is_full_profile_authorized else "Authorized matching summary only",
            "education": profile.education if is_full_profile_authorized else "Authorized matching summary only",
            "status": app.status,
            "email": email if share_email and email else "Hidden (Not shared)",
            "phone": phone if share_phone else "Hidden (Request Consent)",
            "resume": profile.about if share_resume else "Hidden (Request Consent)",
            "portfolio": profile.about if share_portfolio else "Hidden (Request Consent)",
            "github": "Shared" if share_github else "Hidden (Request Consent)",
            "match_explanation": (app.metadata_json or {}).get("match_explanation", {}),
            "match_score": (app.metadata_json or {}).get("match_score"),
            "application_time": (app.metadata_json or {}).get("submitted_at"),
            "availability": (app.metadata_json or {}).get("qualification", {}).get("availability"),
            "expected_compensation": (app.metadata_json or {}).get("qualification", {}).get("expected_compensation"),
        })
    return results


@router.post("/applications/{application_id}/status")
def update_app_status(
    application_id: str,
    payload: dict,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    import uuid
    app = db.scalar(select(Application).join(Opportunity).where(Application.id == uuid.UUID(application_id), Opportunity.user_id == user.id))
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    previous_status = app.status
    status = payload.get("status", "applied")
    if status not in {"interested", "shortlisted", "interview", "rejected", "selected"}:
        raise HTTPException(status_code=400, detail="Invalid provider application status")
    app.status = status
    
    # Check for Mutual Match:
    # Seeker must be "applied" or "interested"
    # AND Provider status must be "interested" or "shortlisted"
    if status in ["shortlisted", "interested"] and previous_status in ["applied", "interested", "shortlisted", "interview"]:
        existing_mm = db.scalar(
            select(MutualMatch).where(
                MutualMatch.opportunity_id == app.opportunity_id,
                MutualMatch.user_id == app.user_id
            )
        )
        if existing_mm:
            existing_mm.provider_interested = True
            existing_mm.seeker_interested = True
            existing_mm.matched_at = datetime.now(timezone.utc)
        else:
            new_mm = MutualMatch(
                opportunity_id=app.opportunity_id,
                user_id=app.user_id,
                provider_interested=True,
                seeker_interested=True,
                matched_at=datetime.now(timezone.utc)
            )
            db.add(new_mm)

    db.commit()
    return {"status": status, "message": "Application status updated"}


@router.post("/opportunities/{opportunity_id}/seeker-action")
def seeker_opportunity_action(
    opportunity_id: UUID,
    payload: dict,
    user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = user.profile
    if not profile or profile.account_type != "seeker":
        raise HTTPException(status_code=403, detail="Seeker actions are available only in Opportunity Seeker mode")

    action = payload.get("action") # "apply", "interested", "save", "unsave", "not_interested"
    consent_data = payload.get("consent", {}) # all permissions default to false

    if action not in ["apply", "interested", "save", "unsave", "not_interested", "withdraw", "qualify"]:
        raise HTTPException(status_code=400, detail="Invalid action")

    opp = db.get(Opportunity, opportunity_id)
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    if opp.user_id == user.id:
        raise HTTPException(status_code=403, detail="Your own provider opportunity cannot be managed from the seeker feed")
    if action == "apply" and not opp.user_id:
        raise HTTPException(status_code=409, detail="This opportunity uses an external application flow")

    app = db.scalar(
        select(Application).where(
            Application.opportunity_id == opportunity_id,
            Application.user_id == user.id
        )
    )
    
    if action == "unsave":
        if app and app.status == "saved":
            db.delete(app)
            db.commit()
        return {"action": action, "status": "not_saved", "opportunity_id": str(opportunity_id), "saved": False}

    if action == "qualify":
        from app.services.recruitment_workflow import recruitment_workflow
        app = recruitment_workflow.candidate_interest(db, opp, user)
        qualification = payload.get("qualification") or {}
        app.metadata_json = {**(app.metadata_json or {}), "qualification": qualification, "qualification_updated_at": datetime.now(timezone.utc).isoformat(), "document_ids": payload.get("document_ids") or (app.metadata_json or {}).get("document_ids", [])}
        required = [item.name for item in db.scalars(select(RequiredDocument).where(RequiredDocument.opportunity_id == opp.id)).all()]
        db.commit()
        return {"action": "qualify", "status": app.status, "opportunity_id": str(opportunity_id), "required_documents": required, "ready_for_confirmation": True}

    if action == "save" and app and app.status in {"applied", "interested", "reviewing", "shortlisted", "interview", "selected", "rejected"}:
        raise HTTPException(status_code=409, detail="An active application cannot be replaced with a saved state")
    if action == "not_interested" and app and app.status in {"applied", "interested", "reviewing", "shortlisted", "interview", "selected", "rejected"}:
        raise HTTPException(status_code=409, detail="An active application cannot be hidden from recommendations")
    if action == "withdraw":
        if not app or app.status not in {"applied", "reviewing", "shortlisted", "interview", "interview_scheduled", "selected", "offer_sent"}:
            raise HTTPException(status_code=409, detail="There is no active application to withdraw")
        app.status = "withdrawn"
        from app.services.recruitment_workflow import recruitment_workflow
        promoted = recruitment_workflow.promote_waitlist(db, opp.id)
        db.commit()
        return {"action": "withdraw", "status": "withdrawn", "opportunity_id": str(opportunity_id), "waitlist_promoted": str(promoted.id) if promoted else None}

    status_mapping = {
        "apply": "applied",
        "interested": "interested",
        "save": "saved",
        "not_interested": "not_interested"
    }
    
    app_status = status_mapping[action]
    
    waitlisted = False
    if action == "apply":
        # The workflow is the sole application writer: it enforces capacity,
        # preserves the deterministic match explanation and notifies provider.
        from app.services.recruitment_workflow import recruitment_workflow
        app, waitlisted = recruitment_workflow.submit_application(db, opp, user, consent=consent_data)
        app_status = app.status
    elif app:
        app.status = app_status
    else:
        app = Application(opportunity_id=opportunity_id, user_id=user.id, status=app_status)
        db.add(app)
    
    if action in ["apply", "interested"]:
        consent = db.scalar(
            select(ContactSharingConsent).where(
                ContactSharingConsent.opportunity_id == opportunity_id,
                ContactSharingConsent.user_id == user.id
            )
        )
        if consent:
            consent.share_email = consent_data.get("share_email", False)
            consent.share_phone = consent_data.get("share_phone", False)
            consent.share_portfolio = consent_data.get("share_portfolio", False)
            consent.share_github = consent_data.get("share_github", False)
            consent.share_resume = consent_data.get("share_resume", False)
            consent.share_full_profile = consent_data.get("share_full_profile", False)
            consent.granted_at = datetime.now(timezone.utc)
            consent.revoked_at = None
        else:
            consent = ContactSharingConsent(
                opportunity_id=opportunity_id,
                user_id=user.id,
                share_email=consent_data.get("share_email", False),
                share_phone=consent_data.get("share_phone", False),
                share_portfolio=consent_data.get("share_portfolio", False),
                share_github=consent_data.get("share_github", False),
                share_resume=consent_data.get("share_resume", False),
                share_full_profile=consent_data.get("share_full_profile", False),
                granted_at=datetime.now(timezone.utc)
            )
            db.add(consent)

        # Provider sees this in the dashboard; no provider notification channel
        # is sent in the WhatsApp-only MVP.

    db.commit()
    return {
        "action": action,
        "status": app_status,
        "waitlisted": waitlisted,
        "opportunity_id": str(opportunity_id),
        "saved": app_status == "saved",
        "applied": app_status == "applied",
        "hidden": app_status == "not_interested",
    }


@router.get("/seeker/saved")
def get_saved_opportunities(user=Depends(get_current_user), db: Session = Depends(get_db)):
    profile = user.profile
    if not profile or profile.account_type != "seeker":
        raise HTTPException(status_code=403, detail="Saved opportunities are available only in Opportunity Seeker mode")

    saved = db.scalars(
        select(Application).where(Application.user_id == user.id, Application.status == "saved").order_by(Application.updated_at.desc())
    ).all()
    matches = {match.opportunity_id: match for match in db.scalars(select(CandidateMatch).where(CandidateMatch.user_id == user.id)).all()}
    items = []
    for application in saved:
        opportunity = application.opportunity
        if not opportunity or opportunity.status not in {"active", "provider_published"}:
            continue
        item = opportunity_to_out(opportunity).model_dump()
        match = _feed_match(profile, opportunity, matches.get(opportunity.id))
        item.update({
            "saved_at": dt(application.updated_at) or dt(application.created_at),
            "match_score": round(match["score"]),
            "match_status": match["status"],
            "why_matched": match["explanation"],
            "matched_reasons": match["reasons"],
            "source": opportunity.source.name if opportunity.source and opportunity.source.name else "Saarthi",
            "apply_mode": "internal" if opportunity.user_id else "external",
            "apply_url": opportunity.official_apply_url or opportunity.official_website_url or opportunity.source_url,
        })
        items.append(item)
    return {"items": items}


@router.post("/opportunities/{opportunity_id}/report")
def report_opportunity(opportunity_id: UUID, payload: dict, user=Depends(get_current_user), db: Session = Depends(get_db)):
    profile = user.profile
    if not profile or profile.account_type != "seeker":
        raise HTTPException(status_code=403, detail="Reports are available only in Opportunity Seeker mode")
    if not db.get(Opportunity, opportunity_id):
        raise HTTPException(status_code=404, detail="Opportunity not found")
    reason = str(payload.get("reason") or "other")[:120]
    details = str(payload.get("details") or "")[:2000]
    report = db.scalar(select(OpportunityReport).where(OpportunityReport.opportunity_id == opportunity_id, OpportunityReport.user_id == user.id))
    if report:
        report.reason, report.details = reason, details
    else:
        db.add(OpportunityReport(opportunity_id=opportunity_id, user_id=user.id, reason=reason, details=details))
    db.commit()
    return {"opportunity_id": str(opportunity_id), "reported": True}


@router.post("/opportunities/{opportunity_id}/contact-consent/revoke")
def revoke_contact_sharing_consent(opportunity_id: UUID, user=Depends(get_current_user), db: Session = Depends(get_db)):
    consent = db.scalar(select(ContactSharingConsent).where(ContactSharingConsent.opportunity_id == opportunity_id, ContactSharingConsent.user_id == user.id))
    if not consent:
        raise HTTPException(status_code=404, detail="No sharing consent found")
    consent.share_email = consent.share_phone = consent.share_portfolio = consent.share_github = consent.share_resume = consent.share_full_profile = False
    consent.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Contact-sharing consent revoked"}


@router.get("/seeker/matches")
def get_seeker_matches(
    user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    matches = db.scalars(
        select(CandidateMatch).where(
            CandidateMatch.user_id == user.id,
            CandidateMatch.match_status.in_(["Strong Match", "Eligible Match", "Near Match"])
        )
    ).all()
    
    results = []
    for m in matches:
        opp = m.opportunity
        results.append({
            "opportunity_id": str(opp.id),
            "title": opp.title,
            "provider_name": opp.provider_name or "Saarthi Recruiter",
            "location": opp.location,
            "salary": opp.salary,
            "match_score": m.match_score,
            "match_status": m.match_status,
            "explanation": m.match_explanation_json
        })
    results.sort(key=lambda x: x["match_score"], reverse=True)
    return results


@router.get("/seeker/dashboard")
def get_seeker_dashboard(
    user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    apps = db.scalars(
        select(Application).where(Application.user_id == user.id)
    ).all()
    
    applied = []
    saved = []
    mutual = []
    
    for app in apps:
        opp = app.opportunity
        item = {
            "opportunity_id": str(opp.id),
            "title": opp.title,
            "provider_name": opp.provider_name or "Saarthi Recruiter",
            "location": opp.location,
            "status": app.status,
            "applied_at": app.created_at.isoformat() if app.created_at else None
        }
        if app.status in ["applied", "interested", "reviewing", "shortlisted", "interview", "selected", "rejected"]:
            applied.append(item)
        elif app.status == "saved":
            saved.append(item)
            
    mms = db.scalars(
        select(MutualMatch).where(MutualMatch.user_id == user.id)
    ).all()
    for mm in mms:
        opp = mm.opportunity
        mutual.append({
            "opportunity_id": str(opp.id),
            "title": opp.title,
            "provider_name": opp.provider_name or "Saarthi Recruiter",
            "location": opp.location,
            "matched_at": mm.matched_at.isoformat() if mm.matched_at else None
        })
        
    return {
        "applied": applied,
        "saved": saved,
        "mutual": mutual
    }


@router.get("/provider/dashboard")
def get_provider_dashboard(user=Depends(get_current_user), db: Session = Depends(get_db)):
    """Aggregate dashboard counts without exposing private candidate data."""
    opportunities = db.scalars(select(Opportunity).where(Opportunity.user_id == user.id)).all()
    result = []
    for opportunity in opportunities:
        matches = db.scalars(select(CandidateMatch).where(CandidateMatch.opportunity_id == opportunity.id)).all()
        applications = db.scalars(select(Application).where(Application.opportunity_id == opportunity.id)).all()
        mutual = db.scalar(select(func.count(MutualMatch.id)).where(MutualMatch.opportunity_id == opportunity.id)) or 0
        statuses = [application.status for application in applications]
        result.append({"opportunity_id": str(opportunity.id), "title": opportunity.title,
            "potential_ai_matches": len(matches), "strong_matches": sum(match.match_status == "Strong Match" for match in matches),
            "eligible_matches": sum(match.match_status == "Eligible Match" for match in matches),
            "interested_seekers": sum(status == "interested" for status in statuses), "applicants": sum(status == "applied" for status in statuses),
            "mutual_matches": mutual, "shortlisted": sum(status == "shortlisted" for status in statuses),
            "interview": sum(status == "interview" for status in statuses), "selected": sum(status == "selected" for status in statuses), "rejected": sum(status == "rejected" for status in statuses)})
    return result


@router.get("/seeker/preferences")
def get_seeker_preferences(
    user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    prefs = db.scalars(
        select(NotificationPreference).where(NotificationPreference.user_id == user.id)
    ).all()
    
    res = {p.channel: p.enabled for p in prefs}
    whatsapp = next((p for p in prefs if p.channel == "whatsapp"), None)
    return {"whatsapp": {"enabled": bool(whatsapp and whatsapp.enabled), "match_preference": whatsapp.match_preference if whatsapp else "strong_and_eligible"}}


@router.post("/seeker/preferences")
def update_seeker_preferences(
    payload: dict,
    user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    whatsapp = payload.get("whatsapp", payload) if isinstance(payload, dict) else {}
    if not isinstance(whatsapp, dict):
        whatsapp = {"enabled": bool(whatsapp)}
    enabled = bool(whatsapp.get("enabled", False))
    match_preference = whatsapp.get("match_preference", "strong_and_eligible")
    if match_preference not in {"strong_only", "strong_and_eligible"}:
        raise HTTPException(status_code=400, detail="Invalid WhatsApp match preference")
    channel = "whatsapp"
    pref = db.scalar(select(NotificationPreference).where(NotificationPreference.user_id == user.id, NotificationPreference.channel == channel))
    if pref:
        pref.enabled = enabled
        pref.match_preference = match_preference
    else:
        db.add(NotificationPreference(user_id=user.id, channel=channel, enabled=enabled, match_preference=match_preference))
    db.commit()
    return {"message": "Preferences updated successfully"}
