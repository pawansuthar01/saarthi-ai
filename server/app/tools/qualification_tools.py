"""Qualification conversation tools for autonomous recruitment workflow.

These tools enable the AI agent to guide candidates through the application
qualification process conversationally, collecting necessary information
and documents before final application submission.
"""
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from app.db.models import (
    Application, CandidateDocument, CandidateMatch, Chat, Memory, Message,
    Opportunity, QualificationSession, RequiredDocument, User, Notification,
)
from app.tools.base import ToolContext

logger = logging.getLogger(__name__)


# ===================================================================
# Input/Output Schemas
# =============================================================================

class StartQualificationInput(BaseModel):
    """Begin qualification conversation for an opportunity"""
    opportunity_id: str


class CollectQualificationInput(BaseModel):
    """Store qualification answers from conversation"""
    opportunity_id: str
    qualification_data: dict = Field(
        default_factory=dict,
        description="Keys: availability, expected_salary, notice_period, interest_level, preferred_work_mode, etc."
    )


class RequestDocumentInput(BaseModel):
    """Request specific documents from candidate"""
    opportunity_id: str
    document_types: list[str] = Field(
        default_factory=list,
        description="Document types: resume, portfolio, certificate, cover_letter, government_id"
    )


class VerifyDocumentInput(BaseModel):
    """Verify and parse an uploaded document"""
    attachment_id: str
    opportunity_id: str
    document_type: str = "resume"


class ConfirmApplicationInput(BaseModel):
    """Final confirmation before application submission"""
    opportunity_id: str
    consent: dict = Field(
        default_factory=dict,
        description="Consent flags: share_email, share_phone, share_resume, share_portfolio, share_full_profile"
    )


class DeclineOpportunityInput(BaseModel):
    """Record candidate declining an opportunity"""
    opportunity_id: str
    reason: str = ""


class GetQualificationStatusInput(BaseModel):
    """Get current qualification status for an opportunity"""
    opportunity_id: str


# =============================================================================
# Helper Functions
# =============================================================================

def _get_or_create_session(
    db: Session, user: User, opportunity: Opportunity, chat_id: uuid.UUID | None = None
) -> QualificationSession:
    """Get existing or create new qualification session"""
    session = db.scalar(
        select(QualificationSession).where(
            QualificationSession.user_id == user.id,
            QualificationSession.opportunity_id == opportunity.id,
        )
    )
    if session:
        if chat_id and not session.chat_id:
            session.chat_id = chat_id
        return session

    # Determine required documents from opportunity
    required_docs = db.scalars(
        select(RequiredDocument).where(RequiredDocument.opportunity_id == opportunity.id)
    ).all()
    doc_types = [doc.name.lower() for doc in required_docs]

    # Always require resume if not specified
    if "resume" not in doc_types and not any("resume" in d for d in doc_types):
        doc_types.insert(0, "resume")

    session = QualificationSession(
        user_id=user.id,
        opportunity_id=opportunity.id,
        chat_id=chat_id,
        status="started",
        required_documents=doc_types,
    )
    db.add(session)
    db.flush()
    return session


def _get_match_context(db: Session, user: User, opportunity: Opportunity) -> dict:
    """Get match explanation for context"""
    match = db.scalar(
        select(CandidateMatch).where(
            CandidateMatch.user_id == user.id,
            CandidateMatch.opportunity_id == opportunity.id,
        )
    )
    if match:
        return {
            "match_score": match.match_score,
            "match_status": match.match_status,
            "explanation": match.match_explanation_json,
        }
    return {}


def _get_profile_data(user: User) -> dict:
    """Extract relevant profile data for qualification context"""
    profile = user.profile
    if not profile:
        return {}
    return {
        "name": f"{profile.first_name} {profile.last_name}".strip() or user.name or "",
        "skills": profile.skills or "",
        "education": profile.education or "",
        "experience": profile.role or "",
        "location": profile.location or "",
        "expected_salary": profile.expected_salary or "",
        "notice_period": profile.notice_period or "",
        "availability": profile.availability or "",
        "preferred_work_mode": profile.preferred_work_mode or "",
        "portfolio_url": profile.portfolio_url or "",
        "github_url": profile.github_url or "",
        "linkedin_url": profile.linkedin_url or "",
    }


def _check_existing_data(db: Session, user: User, fields: list[str]) -> dict[str, str]:
    """Check profile and memory for existing data to avoid repeated questions"""
    existing = {}
    profile = user.profile

    # Check profile fields
    profile_map = {
        "expected_salary": profile.expected_salary if profile else "",
        "notice_period": profile.notice_period if profile else "",
        "availability": profile.availability if profile else "",
        "preferred_work_mode": profile.preferred_work_mode if profile else "",
    }

    for field in fields:
        if field in profile_map and profile_map[field]:
            existing[field] = profile_map[field]

    # Check memory for any fields not in profile
    remaining = [f for f in fields if f not in existing]
    if remaining:
        memories = db.scalars(
            select(Memory).where(
                Memory.user_id == user.id,
                Memory.scope == "global",
                Memory.key.in_(remaining),
            )
        ).all()
        for mem in memories:
            existing[mem.key] = mem.value

    return existing


# =============================================================================
# Tool Implementations
# =============================================================================

def start_qualification(
    db: Session, user: User, payload: StartQualificationInput, tool_context: ToolContext
) -> dict:
    """Begin qualification conversation for an opportunity.

    Returns what information is needed and what's already available.
    """
    try:
        opportunity_id = uuid.UUID(payload.opportunity_id)
        opportunity = db.get(Opportunity, opportunity_id)
        if not opportunity:
            return {"error": "opportunity_not_found", "message": "Opportunity not found"}

        # Check if already applied
        existing_app = db.scalar(
            select(Application).where(
                Application.opportunity_id == opportunity_id,
                Application.user_id == user.id,
                Application.status.in_(["applied", "reviewing", "shortlisted", "interview", "selected"]),
            )
        )
        if existing_app:
            return {
                "error": "already_applied",
                "message": "You have already applied to this opportunity",
                "application_status": existing_app.status,
            }

        # Get or create qualification session
        chat_id = tool_context.context.get("current_chat", {}).get("id")
        session = _get_or_create_session(
            db, user, opportunity, uuid.UUID(chat_id) if chat_id else None
        )

        # Get existing profile data
        profile_data = _get_profile_data(user)

        # Check what qualification data we already have
        qualification_fields = ["expected_salary", "notice_period", "availability", "preferred_work_mode"]
        existing_data = _check_existing_data(db, user, qualification_fields)

        # Determine what's still needed
        missing_fields = [f for f in qualification_fields if not existing_data.get(f)]

        # Check document status
        collected_docs = db.scalars(
            select(CandidateDocument).where(
                CandidateDocument.user_id == user.id,
                CandidateDocument.document_type.in_(session.required_documents),
                CandidateDocument.verified == True,
            )
        ).all()
        collected_types = [doc.document_type for doc in collected_docs]
        missing_docs = [d for d in session.required_documents if d not in collected_types]

        # Update session
        session.qualification_data_json = {**session.qualification_data_json, **existing_data}
        session.collected_documents = collected_types
        session.status = "collecting"
        db.commit()

        # Get match context
        match_context = _get_match_context(db, user, opportunity)

        return {
            "session_id": str(session.id),
            "opportunity": {
                "id": str(opportunity.id),
                "title": opportunity.title,
                "company": opportunity.provider_name or "Company",
                "location": opportunity.location,
                "salary": opportunity.salary,
                "work_mode": opportunity.work_mode,
            },
            "match": match_context,
            "profile_data": profile_data,
            "existing_qualification_data": existing_data,
            "missing_fields": missing_fields,
            "required_documents": session.required_documents,
            "collected_documents": collected_types,
            "missing_documents": missing_docs,
            "ready_to_submit": not missing_fields and not missing_docs,
            "next_steps": _determine_next_steps(missing_fields, missing_docs),
        }

    except Exception as exc:
        db.rollback()
        return {"error": "qualification_start_failed", "message": str(exc)}


def _determine_next_steps(missing_fields: list[str], missing_docs: list[str]) -> list[str]:
    """Determine conversation next steps"""
    steps = []

    # Priority: Ask for most important missing info first
    field_priority = ["availability", "expected_salary", "notice_period", "preferred_work_mode"]
    for field in field_priority:
        if field in missing_fields:
            friendly_name = field.replace("_", " ").title()
            steps.append(f"Ask about {friendly_name}")
            break  # One at a time

    if missing_docs:
        if "resume" in missing_docs:
            steps.append("Request resume upload")
        elif missing_docs:
            steps.append(f"Request {missing_docs[0]} upload")

    if not steps:
        steps.append("Ready to confirm and submit application")

    return steps


def collect_qualification(
    db: Session, user: User, payload: CollectQualificationInput, tool_context: ToolContext
) -> dict:
    """Store qualification answers from conversation.

    Updates both the qualification session and the user profile.
    """
    try:
        opportunity_id = uuid.UUID(payload.opportunity_id)
        opportunity = db.get(Opportunity, opportunity_id)
        if not opportunity:
            return {"error": "opportunity_not_found"}

        session = db.scalar(
            select(QualificationSession).where(
                QualificationSession.user_id == user.id,
                QualificationSession.opportunity_id == opportunity_id,
            )
        )
        if not session:
            return {"error": "no_qualification_session", "message": "Please start qualification first"}

        # Update session with new data
        updated_data = {**session.qualification_data_json, **payload.qualification_data}
        session.qualification_data_json = updated_data

        # Update profile with durable fields
        profile = user.profile
        if profile:
            profile_fields = {
                "expected_salary", "notice_period", "availability", "preferred_work_mode"
            }
            for field, value in payload.qualification_data.items():
                if field in profile_fields and value:
                    setattr(profile, field, str(value))

        # Track interest level
        if "interest_level" in payload.qualification_data:
            session.interest_level = payload.qualification_data["interest_level"]

        # Check completeness
        required_fields = ["availability"]  # Minimum required
        collected_fields = [f for f in required_fields if updated_data.get(f)]

        # Check documents
        missing_docs = [d for d in session.required_documents if d not in session.collected_documents]

        ready = len(collected_fields) == len(required_fields) and not missing_docs
        if ready:
            session.status = "ready_to_submit"

        db.commit()

        return {
            "collected_data": updated_data,
            "missing_fields": [f for f in required_fields if f not in collected_fields],
            "missing_documents": missing_docs,
            "ready_to_submit": ready,
            "status": session.status,
        }

    except Exception as exc:
        db.rollback()
        return {"error": "collect_qualification_failed", "message": str(exc)}


def request_document(
    db: Session, user: User, payload: RequestDocumentInput, tool_context: ToolContext
) -> dict:
    """Request specific documents from candidate.

    Returns instructions for document upload.
    """
    try:
        opportunity_id = uuid.UUID(payload.opportunity_id)
        opportunity = db.get(Opportunity, opportunity_id)
        if not opportunity:
            return {"error": "opportunity_not_found"}

        session = db.scalar(
            select(QualificationSession).where(
                QualificationSession.user_id == user.id,
                QualificationSession.opportunity_id == opportunity_id,
            )
        )
        if not session:
            # Create session if not exists
            session = _get_or_create_session(db, user, opportunity)

        # Update required documents if new types requested
        current_required = set(session.required_documents)
        new_required = current_required.union(set(payload.document_types))
        session.required_documents = list(new_required)

        session.status = "documents_pending"
        db.commit()

        # Check what's already collected
        collected_docs = db.scalars(
            select(CandidateDocument).where(
                CandidateDocument.user_id == user.id,
                CandidateDocument.document_type.in_(payload.document_types),
            )
        ).all()
        collected_types = [doc.document_type for doc in collected_docs]
        still_needed = [d for d in payload.document_types if d not in collected_types]

        doc_instructions = {
            "resume": "Upload your resume (PDF or Word document)",
            "portfolio": "Share your portfolio link or upload portfolio document",
            "certificate": "Upload relevant certifications",
            "cover_letter": "Write or upload a cover letter",
            "government_id": "Upload government-issued ID for verification",
        }

        return {
            "requested_documents": payload.document_types,
            "already_collected": collected_types,
            "still_needed": still_needed,
            "instructions": {d: doc_instructions.get(d, f"Upload {d}") for d in still_needed},
            "upload_hint": "You can upload files directly in this chat",
        }

    except Exception as exc:
        db.rollback()
        return {"error": "request_document_failed", "message": str(exc)}


def verify_document(
    db: Session, user: User, payload: VerifyDocumentInput, tool_context: ToolContext
) -> dict:
    """Verify and parse an uploaded document.

    Creates CandidateDocument record and triggers profile enrichment proposal.
    """
    from app.db.models import ChatAttachment

    try:
        attachment_id = uuid.UUID(payload.attachment_id)
        opportunity_id = uuid.UUID(payload.opportunity_id)

        # Get attachment
        attachment = db.scalar(
            select(ChatAttachment).where(
                ChatAttachment.id == attachment_id,
                ChatAttachment.user_id == user.id,
            )
        )
        if not attachment:
            return {"error": "attachment_not_found", "message": "Document attachment not found"}

        opportunity = db.get(Opportunity, opportunity_id)

        # Check if already verified
        existing = db.scalar(
            select(CandidateDocument).where(
                CandidateDocument.user_id == user.id,
                CandidateDocument.attachment_id == attachment_id,
            )
        )
        if existing and existing.verified:
            return {
                "already_verified": True,
                "document_id": str(existing.id),
                "document_type": existing.document_type,
                "extracted_data": existing.extracted_data_json,
            }

        # Create or update document record
        if existing:
            doc = existing
        else:
            doc = CandidateDocument(
                user_id=user.id,
                attachment_id=attachment_id,
                opportunity_id=opportunity_id,
                document_type=payload.document_type,
            )
            db.add(doc)
            db.flush()

        # Parse document content
        extracted_text = attachment.extracted_text or ""

        # For now, do basic extraction - later integrate with document_parser service
        extracted_data = _basic_document_extraction(extracted_text, payload.document_type)

        doc.extracted_data_json = extracted_data
        doc.verified = True
        doc.verification_status = "verified"

        # Update qualification session
        session = db.scalar(
            select(QualificationSession).where(
                QualificationSession.user_id == user.id,
                QualificationSession.opportunity_id == opportunity_id,
            )
        )
        if session:
            collected = list(session.collected_documents)
            if payload.document_type not in collected:
                collected.append(payload.document_type)
                session.collected_documents = collected

            # Check if all documents collected
            missing_docs = [d for d in session.required_documents if d not in collected]
            if not missing_docs and session.status == "documents_pending":
                session.status = "collecting"

        # Update profile resume reference if it's a resume
        if payload.document_type == "resume" and user.profile:
            user.profile.resume_attachment_id = attachment_id

        db.commit()

        # Prepare profile update proposals (for user confirmation)
        profile_updates = _propose_profile_updates(user.profile, extracted_data)

        return {
            "document_id": str(doc.id),
            "document_type": payload.document_type,
            "verified": True,
            "extracted_data": extracted_data,
            "proposed_profile_updates": profile_updates,
            "requires_confirmation": bool(profile_updates),
            "message": f"Successfully verified {payload.document_type}",
        }

    except Exception as exc:
        db.rollback()
        return {"error": "verify_document_failed", "message": str(exc)}


def _basic_document_extraction(text: str, doc_type: str) -> dict:
    """Basic document extraction - placeholder for full parser integration"""
    if not text:
        return {"raw_text": "", "parsing_status": "no_text_extracted"}

    # Simple keyword-based extraction as placeholder
    data: dict[str, Any] = {
        "raw_text_preview": text[:500] + "..." if len(text) > 500 else text,
        "parsing_status": "basic_extraction",
    }

    if doc_type == "resume":
        # Very basic skill detection
        common_skills = ["python", "javascript", "react", "node", "sql", "java", "aws", "docker", "kubernetes"]
        found_skills = [s for s in common_skills if s.lower() in text.lower()]
        data["detected_skills"] = found_skills

        # Detect education keywords
        edu_keywords = ["bachelor", "master", "phd", "b.tech", "b.sc", "m.tech", "mba", "degree"]
        has_education = any(k in text.lower() for k in edu_keywords)
        data["has_education_info"] = has_education

        # Detect experience keywords
        exp_keywords = ["years", "experience", "worked at", "senior", "junior", "lead", "manager"]
        has_experience = any(k in text.lower() for k in exp_keywords)
        data["has_experience_info"] = has_experience

    return data


def _propose_profile_updates(profile, extracted_data: dict) -> dict:
    """Propose profile updates based on extracted data - for user confirmation"""
    if not profile or not extracted_data:
        return {}

    proposals = {}

    # Propose skill updates if new skills detected
    detected_skills = extracted_data.get("detected_skills", [])
    if detected_skills:
        current_skills = set(s.strip().lower() for s in (profile.skills or "").split(",") if s.strip())
        new_skills = [s for s in detected_skills if s.lower() not in current_skills]
        if new_skills:
            proposals["skills"] = {
                "current": profile.skills or "",
                "proposed_additions": new_skills,
                "proposed_value": ", ".join(list(current_skills) + new_skills),
            }

    return proposals


def confirm_application(
    db: Session, user: User, payload: ConfirmApplicationInput, tool_context: ToolContext
) -> dict:
    """Final confirmation before application submission.

    Creates the actual application with user consent.
    """
    from app.services.recruitment_workflow import recruitment_workflow
    from app.db.models import ContactSharingConsent

    try:
        opportunity_id = uuid.UUID(payload.opportunity_id)
        opportunity = db.get(Opportunity, opportunity_id)
        if not opportunity:
            return {"error": "opportunity_not_found"}

        if not opportunity.user_id:
            return {
                "error": "external_opportunity",
                "message": "This opportunity uses an external application process",
                "apply_url": opportunity.official_apply_url or opportunity.source_url,
            }

        # Get qualification session
        session = db.scalar(
            select(QualificationSession).where(
                QualificationSession.user_id == user.id,
                QualificationSession.opportunity_id == opportunity_id,
            )
        )

        # Build conversation summary
        conversation_summary = ""
        if session:
            qualification_data = session.qualification_data_json
            summary_parts = []
            if qualification_data.get("availability"):
                summary_parts.append(f"Availability: {qualification_data['availability']}")
            if qualification_data.get("expected_salary"):
                summary_parts.append(f"Expected compensation: {qualification_data['expected_salary']}")
            if qualification_data.get("notice_period"):
                summary_parts.append(f"Notice period: {qualification_data['notice_period']}")
            conversation_summary = "; ".join(summary_parts)

        # Get collected document IDs
        document_ids = []
        if session:
            docs = db.scalars(
                select(CandidateDocument).where(
                    CandidateDocument.user_id == user.id,
                    CandidateDocument.document_type.in_(session.collected_documents),
                    CandidateDocument.verified == True,
                )
            ).all()
            document_ids = [str(doc.id) for doc in docs]

        # Submit application through recruitment workflow
        application, waitlisted = recruitment_workflow.submit_application(
            db, opportunity, user,
            consent=payload.consent,
            conversation_summary=conversation_summary,
            document_ids=document_ids,
        )

        # Update qualification session
        if session:
            session.status = "submitted"
            session.completed_at = datetime.now(timezone.utc)
            session.conversation_summary = conversation_summary

        # Save contact sharing consent
        consent_record = db.scalar(
            select(ContactSharingConsent).where(
                ContactSharingConsent.user_id == user.id,
                ContactSharingConsent.opportunity_id == opportunity_id,
            )
        )
        if consent_record:
            consent_record.share_email = payload.consent.get("share_email", False)
            consent_record.share_phone = payload.consent.get("share_phone", False)
            consent_record.share_resume = payload.consent.get("share_resume", False)
            consent_record.share_portfolio = payload.consent.get("share_portfolio", False)
            consent_record.share_full_profile = payload.consent.get("share_full_profile", False)
            consent_record.granted_at = datetime.now(timezone.utc)
        else:
            consent_record = ContactSharingConsent(
                user_id=user.id,
                opportunity_id=opportunity_id,
                share_email=payload.consent.get("share_email", False),
                share_phone=payload.consent.get("share_phone", False),
                share_resume=payload.consent.get("share_resume", False),
                share_portfolio=payload.consent.get("share_portfolio", False),
                share_full_profile=payload.consent.get("share_full_profile", False),
                granted_at=datetime.now(timezone.utc),
            )
            db.add(consent_record)

        db.commit()

        return {
            "application_id": str(application.id),
            "status": application.status,
            "waitlisted": waitlisted,
            "opportunity_title": opportunity.title,
            "company": opportunity.provider_name or "Company",
            "submitted_at": datetime.now(timezone.utc).isoformat(),
            "message": "Your application has been submitted successfully!" if not waitlisted else "You've been added to the waitlist. We'll notify you when a spot opens.",
            "next_steps": [
                "The employer will review your application",
                "You'll receive updates on your application status",
                "Check your dashboard to track progress",
            ],
        }

    except Exception as exc:
        db.rollback()
        return {"error": "application_submission_failed", "message": str(exc)}


def decline_opportunity(
    db: Session, user: User, payload: DeclineOpportunityInput, tool_context: ToolContext
) -> dict:
    """Record candidate declining an opportunity.

    Updates qualification session and reduces recommendation priority.
    """
    try:
        opportunity_id = uuid.UUID(payload.opportunity_id)

        # Update qualification session
        session = db.scalar(
            select(QualificationSession).where(
                QualificationSession.user_id == user.id,
                QualificationSession.opportunity_id == opportunity_id,
            )
        )
        if session:
            session.status = "declined"
            session.interest_level = "declined"
            session.declined_reason = payload.reason
            session.completed_at = datetime.now(timezone.utc)

        # Save to memory to avoid re-recommendation
        existing_memory = db.scalar(
            select(Memory).where(
                Memory.user_id == user.id,
                Memory.scope == "global",
                Memory.key == "declined_opportunities",
            )
        )
        if existing_memory:
            current_list = existing_memory.value.split(",") if existing_memory.value else []
            if payload.opportunity_id not in current_list:
                current_list.append(payload.opportunity_id)
                existing_memory.value = ",".join(current_list)
        else:
            db.add(Memory(
                user_id=user.id,
                scope="global",
                key="declined_opportunities",
                value=payload.opportunity_id,
                confidence=1.0,
            ))

        db.commit()

        return {
            "declined": True,
            "opportunity_id": payload.opportunity_id,
            "message": "Got it! I won't recommend this opportunity again.",
        }

    except Exception as exc:
        db.rollback()
        return {"error": "decline_failed", "message": str(exc)}


def get_qualification_status(
    db: Session, user: User, payload: GetQualificationStatusInput, tool_context: ToolContext
) -> dict:
    """Get current qualification status and application status for an opportunity."""
    try:
        opportunity_id = uuid.UUID(payload.opportunity_id)
        opportunity = db.get(Opportunity, opportunity_id)
        if not opportunity:
            return {"error": "opportunity_not_found"}

        session = db.scalar(
            select(QualificationSession).where(
                QualificationSession.user_id == user.id,
                QualificationSession.opportunity_id == opportunity_id,
            )
        )

        # Check for existing application
        application = db.scalar(
            select(Application).where(
                Application.user_id == user.id,
                Application.opportunity_id == opportunity_id,
            )
        )

        interview_details = None
        if application and application.metadata_json:
            interview_details = application.metadata_json.get("interview")

        # Fetch notifications for this user and opportunity
        from app.db.models import Notification
        notifications = db.scalars(
            select(Notification).where(Notification.user_id == user.id)
        ).all()
        
        opp_notifications = []
        for n in notifications:
            if n.metadata_json and n.metadata_json.get("opportunity_id") == payload.opportunity_id:
                opp_notifications.append({
                    "id": str(n.id),
                    "title": n.title,
                    "content": n.content,
                    "notification_type": n.notification_type,
                    "created_at": n.created_at.isoformat() if n.created_at else None,
                    "metadata": n.metadata_json,
                })

        res = {
            "opportunity_id": payload.opportunity_id,
            "application_exists": application is not None,
            "application_status": application.status if application else None,
            "interview_details": interview_details,
            "notifications": opp_notifications,
        }

        if session:
            res.update({
                "has_session": True,
                "session_id": str(session.id),
                "status": session.status,
                "qualification_data": session.qualification_data_json,
                "required_documents": session.required_documents,
                "collected_documents": session.collected_documents,
                "missing_documents": [d for d in session.required_documents if d not in session.collected_documents],
                "interest_level": session.interest_level,
                "ready_to_submit": session.status == "ready_to_submit",
            })
        else:
            res.update({
                "has_session": False,
                "message": "No qualification session found for this opportunity",
            })

        return res

    except Exception as exc:
        return {"error": "get_status_failed", "message": str(exc)}


class GetMyNotificationsInput(BaseModel):
    opportunity_id: str = Field(default="", description="Optional Opportunity ID to filter notifications")


def get_my_notifications(db: Session, user: User, payload: GetMyNotificationsInput, tool_context: ToolContext) -> dict:
    """Get notifications sent to the current seeker user."""
    try:
        from app.db.models import Notification
        stmt = select(Notification).where(Notification.user_id == user.id)
        notifications = db.scalars(stmt.order_by(Notification.created_at.desc())).all()
        
        results = []
        for n in notifications:
            opp_id = n.metadata_json.get("opportunity_id") if n.metadata_json else None
            
            # Filter by opportunity_id if provided
            if payload.opportunity_id and opp_id != payload.opportunity_id:
                continue
                
            results.append({
                "id": str(n.id),
                "title": n.title,
                "content": n.content,
                "channel": n.channel,
                "status": n.status,
                "read": n.read,
                "notification_type": n.notification_type,
                "opportunity_id": opp_id,
                "created_at": n.created_at.isoformat() if n.created_at else None,
                "metadata": n.metadata_json,
            })
            
        return {"notifications": results, "total_count": len(results)}
    except Exception as exc:
        return {"error": "get_notifications_failed", "message": str(exc)}


class RespondToInterviewInput(BaseModel):
    opportunity_id: str = Field(description="Opportunity ID")
    response_text: str = Field(description="Candidate's message or response about the interview (e.g. format preference, link request, confirmation)")
    confirmed: bool = Field(default=True, description="Whether candidate confirmed their attendance")


def respond_to_interview(db: Session, user: User, payload: RespondToInterviewInput, tool_context: ToolContext) -> dict:
    """Record candidate's response to an interview invite and notify the provider/recruiter."""
    try:
        opp_id = uuid.UUID(payload.opportunity_id)
        opp = db.get(Opportunity, opp_id)
        if not opp:
            return {"error": "opportunity_not_found"}

        app = db.scalar(select(Application).where(Application.opportunity_id == opp_id, Application.user_id == user.id))
        if not app:
            return {"error": "application_not_found", "message": "No active application found for this opportunity"}

        # Update metadata with candidate response
        if not app.metadata_json:
            app.metadata_json = {}
        if "interview" not in app.metadata_json:
            app.metadata_json["interview"] = {}
            
        app.metadata_json["interview"].update({
            "candidate_response": payload.response_text,
            "candidate_responded_at": datetime.now(timezone.utc).isoformat(),
            "candidate_confirmed": payload.confirmed,
        })
        
        # If candidate responded, keep/ensure status is updated to show they responded
        app.status = "interview_scheduled"
        
        # 1. Create in-app notification for the provider (recruiter)
        seeker_name = "Candidate"
        if user.profile:
            seeker_name = f"{user.profile.first_name} {user.profile.last_name}".strip() or user.name or "Candidate"
            
        provider_id = opp.user_id
        if provider_id:
            db.add(Notification(
                user_id=provider_id,
                title=f"Interview Response: {seeker_name}",
                content=f"Candidate {seeker_name} responded to the interview for {opp.title}:\n\n\"{payload.response_text}\"",
                channel="in_app",
                status="sent",
                notification_type="candidate_interview_response",
                metadata_json={
                    "opportunity_id": str(opp_id),
                    "application_id": str(app.id),
                    "seeker_id": str(user.id),
                    "response_text": payload.response_text,
                    "confirmed": payload.confirmed,
                }
            ))

            # 2. Queue and deliver WhatsApp notification to the provider if enabled
            from app.db.models import NotificationPreference, NotificationDelivery
            whatsapp_pref = db.scalar(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == provider_id,
                    NotificationPreference.channel == "whatsapp",
                    NotificationPreference.enabled.is_(True)
                )
            )
            
            provider = db.get(User, provider_id)
            whatsapp_queued = False
            if whatsapp_pref and provider and provider.phone:
                whatsapp_message = f"""New Candidate Response!
                
Candidate: {seeker_name}
Opportunity: {opp.title}
Response: {payload.response_text}"""

                # Delete any existing response delivery to avoid uq_delivery_user_opp_type constraint
                db.execute(
                    delete(NotificationDelivery).where(
                        NotificationDelivery.user_id == provider_id,
                        NotificationDelivery.opportunity_id == opp_id,
                        NotificationDelivery.notification_type == "candidate_interview_response"
                    )
                )

                delivery = NotificationDelivery(
                    user_id=provider_id,
                    opportunity_id=opp_id,
                    channel="whatsapp",
                    notification_type="candidate_interview_response",
                    status="pending",
                    payload_json={"message": whatsapp_message}
                )
                db.add(delivery)
                whatsapp_queued = True

            db.commit()

            # Deliver immediately
            if whatsapp_queued:
                try:
                    from app.services.notification_service import notification_service
                    notification_service.deliver_pending(db)
                except Exception as e:
                    logger.error("Immediate provider WhatsApp delivery failed: %s", e)
        else:
            db.commit()

        return {
            "status": "success",
            "message": "Interview response sent to recruiter successfully",
            "candidate_response": payload.response_text,
        }

    except Exception as exc:
        db.rollback()
        return {"error": "response_submission_failed", "message": str(exc)}
