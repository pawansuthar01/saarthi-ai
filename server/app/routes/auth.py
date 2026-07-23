from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.db.models import Profile, User
from app.db.session import get_db
from app.schemas.auth import AuthUser, SendOtpRequest, SendOtpResponse, VerifyOtpRequest, VerifyOtpResponse
from app.services.otp_service import otp_service
from app.routes.deps import is_admin_user


router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/send-otp", response_model=SendOtpResponse)
def send_otp(payload: SendOtpRequest, db: Session = Depends(get_db)) -> SendOtpResponse:
    otp_service.send(db, payload.phone)
    return SendOtpResponse(success=True, message="OTP sent successfully")


@router.post("/verify-otp", response_model=VerifyOtpResponse)
def verify_otp(payload: VerifyOtpRequest, db: Session = Depends(get_db)) -> VerifyOtpResponse:
    phone = otp_service.verify(db, payload.phone, payload.otp)
    user = db.scalar(select(User).where(User.phone == phone))
    is_new_user = user is None
    if user is None:
        user = User(phone=phone)
        db.add(user)
        db.flush()
        db.add(Profile(user_id=user.id))
        db.commit()
        db.refresh(user)
    else:
        if user.is_onboarded and (not user.profile or not user.profile.account_type or user.profile.account_type not in {"seeker", "provider"}):
            user.is_onboarded = False
            db.commit()
            db.refresh(user)

    token = create_access_token(user.id, user.phone)
    is_admin = is_admin_user(user)
    return VerifyOtpResponse(
        success=True,
        token=token,
        user=AuthUser(
            id=str(user.id),
            phone=user.phone,
            name=user.name,
            isNewUser=False if is_admin else is_new_user or not user.is_onboarded,
            isAdmin=is_admin,
        ),
    )
