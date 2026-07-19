from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.models import User
from app.db.session import get_db
from app.routes.deps import get_current_user
from app.schemas.profile import ProfileUpdate, UserProfile
from app.services.profile_manager import ensure_profile, profile_to_schema, update_profile


router = APIRouter(tags=["profile"])


@router.get("/profile", response_model=UserProfile)
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserProfile:
    profile = ensure_profile(db, user)
    if user.is_onboarded and (not profile.account_type or profile.account_type not in {"seeker", "provider"}):
        user.is_onboarded = False
        db.commit()
        db.refresh(user)
    return profile_to_schema(user, profile)


@router.put("/profile", response_model=UserProfile)
def put_profile(payload: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserProfile:
    return update_profile(db, user, payload)


@router.patch("/profile/onboarding", response_model=UserProfile)
def save_onboarding_step(payload: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserProfile:
    return update_profile(db, user, payload)


@router.post("/profile/onboarding", response_model=UserProfile)
def complete_onboarding(payload: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserProfile:
    return update_profile(db, user, payload, mark_onboarded=True)

