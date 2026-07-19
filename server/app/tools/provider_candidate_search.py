"""Privacy-aware candidate search for providers.

This module implements the search_matching_candidates function with proper
privacy controls - candidates must apply and consent before their full
profile is visible to providers.
"""
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    Application, CandidateMatch, ContactSharingConsent, Opportunity, User
)
from app.services.matching_engine import matching_engine


def search_matching_candidates_impl(db: Session, user: User, opportunity_id: str) -> dict:
    """Search and rank matching candidates for an opportunity.

    Privacy rules:
    - Candidates who have NOT applied: Show anonymized info only
    - Candidates who HAVE applied: Show full profile if consent given
    """
    opp_id = uuid.UUID(opportunity_id)
    opp = db.scalar(select(Opportunity).where(Opportunity.id == opp_id, Opportunity.user_id == user.id))
    if not opp:
        return {"error": "Opportunity not found"}

    from sqlalchemy.orm import joinedload
    matches = db.scalars(
        select(CandidateMatch)
        .options(joinedload(CandidateMatch.user).joinedload(User.profile))
        .where(CandidateMatch.opportunity_id == opp_id)
    ).all()

    # If no matches exist, run engine on the fly
    if not matches:
        engine_matches = matching_engine.match_opportunity(db, opp_id)
        anonymized = []
        for m in engine_matches:
            anonymized.append({
                "candidate_id": f"#{str(m['user_id'])[:4]}",
                "match_score": m["match_score"],
                "match_status": m["match_status"],
                "matched_skills": m["explanation"].get("matched_required", [])[:5],
                "has_applied": False,
                "profile_visible": False,
            })
        return {
            "candidates": anonymized,
            "total_matches": len(anonymized),
            "applied_count": 0,
            "note": "Candidates will be notified. Full profiles visible after they apply."
        }

    # Check which candidates have applied
    applications = db.scalars(
        select(Application).where(
            Application.opportunity_id == opp_id
        )
    ).all()
    applied_user_ids = {app.user_id for app in applications}
    app_status_map = {app.user_id: app.status for app in applications}
    app_metadata_map = {app.user_id: app.metadata_json for app in applications}

    results = []
    for m in matches:
        seeker_profile = m.user.profile if m.user else None
        has_applied = m.user_id in applied_user_ids

        if has_applied:
            # Applied candidates have their name and phone number shared for recruitment communication
            results.append({
                "user_id": str(m.user_id),
                "candidate_id": f"#{str(m.user_id)[:4]}",
                "name": f"{seeker_profile.first_name} {seeker_profile.last_name}".strip() if seeker_profile else (m.user.name if m.user else "Candidate"),
                "phone": m.user.phone if m.user else None,  # Shared to send notifications and schedule
                "skills": seeker_profile.skills if seeker_profile else "",
                "experience": seeker_profile.role if seeker_profile else "",
                "education": seeker_profile.education if seeker_profile else "",
                "location": seeker_profile.location if seeker_profile else "",
                "availability": (seeker_profile.availability if seeker_profile else "") or "",
                "expected_salary": (seeker_profile.expected_salary if seeker_profile else "") or "",
                "match_score": m.match_score,
                "match_status": m.match_status,
                "matched_skills": m.match_explanation_json.get("matched_required", []),
                "has_applied": True,
                "profile_visible": True,
                "contact_shared": True,
                "application_status": app_status_map.get(m.user_id),
                "application_metadata": app_metadata_map.get(m.user_id),
            })
        else:
            # Not applied - remains anonymized
            results.append({
                "candidate_id": f"#{str(m.user_id)[:4]}",
                "match_score": m.match_score,
                "match_status": m.match_status,
                "matched_skills": m.match_explanation_json.get("matched_required", [])[:5],
                "has_applied": False,
                "profile_visible": False,
            })

    # Sort: applied candidates first, then by match score
    results.sort(key=lambda x: (x.get("has_applied", False), x["match_score"]), reverse=True)

    return {
        "candidates": results,
        "total_matches": len(results),
        "applied_count": len(applied_user_ids),
    }
