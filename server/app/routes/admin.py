from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.db.models import AgentRun, Chat, Message, Opportunity, Profile, User
from app.db.session import get_db
from app.routes.deps import get_current_admin


router = APIRouter(prefix="/admin", tags=["admin"])


def _iso(value) -> str | None:
    return value.isoformat() if value else None


def _get_user(db: Session, user_id: UUID) -> User:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _user_summary(db: Session, user: User) -> dict:
    chat_count = db.scalar(select(func.count(Chat.id)).where(Chat.user_id == user.id)) or 0
    message_count = db.scalar(select(func.count(Message.id)).where(Message.user_id == user.id)) or 0
    last_active = db.scalar(select(func.max(Message.created_at)).where(Message.user_id == user.id))
    return {
        "id": str(user.id),
        "name": user.name or "User",
        "phone": user.phone,
        "role": user.role,
        "accountType": user.profile.account_type if user.profile else "seeker",
        "isOnboarded": user.is_onboarded,
        "chatCount": chat_count,
        "messageCount": message_count,
        "joinedAt": _iso(user.created_at),
        "lastActiveAt": _iso(last_active),
    }


@router.get("/overview")
def overview(
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> dict:
    user_count = db.scalar(select(func.count(User.id))) or 0
    chat_count = db.scalar(select(func.count(Chat.id))) or 0
    message_count = db.scalar(select(func.count(Message.id))) or 0
    opportunity_count = db.scalar(select(func.count(Opportunity.id))) or 0
    active_opportunities = db.scalar(
        select(func.count(Opportunity.id)).where(
            Opportunity.status.in_(["active", "provider_published"])
        )
    ) or 0
    top_users = db.execute(
        select(
            User.id,
            User.phone,
            User.name,
            Profile.account_type,
            func.count(Message.id).label("message_count"),
            func.count(func.distinct(Chat.id)).label("chat_count"),
            func.max(Message.created_at).label("last_active_at"),
        )
        .outerjoin(Profile, Profile.user_id == User.id)
        .outerjoin(Chat, Chat.user_id == User.id)
        .outerjoin(Message, Message.chat_id == Chat.id)
        .group_by(User.id, Profile.account_type)
        .order_by(desc("message_count"))
        .limit(8)
    ).all()
    return {
        "totals": {
            "users": user_count,
            "chats": chat_count,
            "messages": message_count,
            "opportunities": opportunity_count,
            "activeOpportunities": active_opportunities,
        },
        "topUsers": [
            {
                "id": str(row.id),
                "name": row.name or "User",
                "phone": row.phone,
                "accountType": row.account_type or "seeker",
                "messageCount": row.message_count or 0,
                "chatCount": row.chat_count or 0,
                "lastActiveAt": _iso(row.last_active_at),
            }
            for row in top_users
        ],
    }


@router.get("/users")
def users(
    q: str = "",
    limit: int = Query(50, ge=1, le=100),
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[dict]:
    statement = (
        select(
            User.id,
            User.name,
            User.phone,
            User.is_onboarded,
            User.created_at,
            Profile.account_type,
            func.count(func.distinct(Chat.id)).label("chat_count"),
            func.count(Message.id).label("message_count"),
            func.max(Message.created_at).label("last_active_at"),
        )
        .outerjoin(Profile, Profile.user_id == User.id)
        .outerjoin(Chat, Chat.user_id == User.id)
        .outerjoin(Message, Message.chat_id == Chat.id)
    )
    if q.strip():
        pattern = f"%{q.strip()}%"
        statement = statement.where(User.phone.ilike(pattern) | User.name.ilike(pattern))
    rows = db.execute(
        statement.group_by(User.id, Profile.account_type)
        .order_by(User.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": str(row.id),
            "name": row.name or "User",
            "phone": row.phone,
            "accountType": row.account_type or "seeker",
            "isOnboarded": row.is_onboarded,
            "chatCount": row.chat_count or 0,
            "messageCount": row.message_count or 0,
            "joinedAt": _iso(row.created_at),
            "lastActiveAt": _iso(row.last_active_at),
        }
        for row in rows
    ]


@router.get("/users/{user_id}/chats")
def user_chats(
    user_id: UUID,
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[dict]:
    _get_user(db, user_id)
    chats = db.scalars(
        select(Chat).where(Chat.user_id == user_id).order_by(Chat.updated_at.desc()).limit(100)
    ).all()
    return [
        {
            "id": str(chat.id),
            "title": chat.title,
            "description": chat.summary or "",
            "updatedAt": _iso(chat.updated_at),
            "messageCount": db.scalar(
                select(func.count(Message.id)).where(Message.chat_id == chat.id)
            ) or 0,
        }
        for chat in chats
    ]


@router.get("/users/{user_id}")
def user_detail(
    user_id: UUID,
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> dict:
    return _user_summary(db, _get_user(db, user_id))


@router.get("/users/{user_id}/profile")
def user_profile(
    user_id: UUID,
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> dict:
    user = _get_user(db, user_id)
    profile = user.profile
    provider = user.provider_profile
    if not profile:
        return {"userId": str(user.id), "accountType": "seeker"}
    return {
        "userId": str(user.id),
        "name": user.name or "User",
        "phone": user.phone,
        "accountType": profile.account_type,
        "firstName": profile.first_name,
        "lastName": profile.last_name,
        "language": profile.language,
        "role": profile.role,
        "desiredJob": profile.desired_job,
        "skills": profile.skills,
        "education": profile.education,
        "location": profile.location,
        "about": profile.about,
        "department": profile.department,
        "opportunityFocus": profile.opportunity_focus,
        "yearsOfExperience": profile.years_of_experience,
        "preferredWorkMode": profile.preferred_work_mode,
        "availability": profile.availability,
        "portfolioUrl": profile.portfolio_url,
        "githubUrl": profile.github_url,
        "linkedinUrl": profile.linkedin_url,
        "organizationName": provider.organization_name if provider else "",
        "organizationType": provider.organization_type if provider else "",
        "website": provider.website if provider else "",
        "updatedAt": _iso(profile.updated_at),
    }


@router.get("/users/{user_id}/chats/{chat_id}")
def user_chat(
    user_id: UUID,
    chat_id: UUID,
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> dict:
    _get_user(db, user_id)
    chat = db.scalar(select(Chat).where(Chat.id == chat_id, Chat.user_id == user_id))
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    messages = db.scalars(
        select(Message).where(Message.chat_id == chat.id).order_by(Message.created_at)
    ).all()
    return {
        "id": str(chat.id),
        "userId": str(user_id),
        "title": chat.title,
        "description": chat.summary or "",
        "intent": chat.intent or "",
        "createdAt": _iso(chat.created_at),
        "updatedAt": _iso(chat.updated_at),
        "messages": [
            {
                "id": str(message.id),
                "sender": message.sender,
                "content": message.content,
                "createdAt": _iso(message.created_at),
                "modelProvider": message.model_provider,
                "modelName": message.model_name,
            }
            for message in messages
        ],
    }


@router.get("/logs")
def logs(
    status: str = "",
    limit: int = Query(100, ge=1, le=250),
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[dict]:
    statement = select(AgentRun, User).join(User, User.id == AgentRun.user_id)
    if status.strip():
        statement = statement.where(AgentRun.status == status.strip())
    rows = db.execute(statement.order_by(AgentRun.created_at.desc()).limit(limit)).all()
    return [
        {
            "id": str(run.id),
            "userId": str(run.user_id),
            "userName": user.name or user.phone,
            "chatId": str(run.chat_id),
            "status": run.status,
            "intent": run.intent,
            "confidence": run.confidence,
            "error": run.error,
            "startedAt": _iso(run.started_at),
            "completedAt": _iso(run.completed_at),
        }
        for run, user in rows
    ]


@router.get("/opportunities")
def opportunities(
    q: str = "",
    limit: int = Query(100, ge=1, le=200),
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[dict]:
    statement = select(Opportunity)
    if q.strip():
        pattern = f"%{q.strip()}%"
        statement = statement.where(
            Opportunity.title.ilike(pattern) | Opportunity.provider_name.ilike(pattern)
        )
    rows = db.scalars(statement.order_by(Opportunity.updated_at.desc()).limit(limit)).all()
    return [
        {
            "id": str(item.id),
            "title": item.title,
            "provider": item.provider_name or "Saarthi",
            "status": item.status,
            "verified": item.verified,
            "location": item.location,
            "deadline": _iso(item.deadline),
            "updatedAt": _iso(item.updated_at),
        }
        for item in rows
    ]
