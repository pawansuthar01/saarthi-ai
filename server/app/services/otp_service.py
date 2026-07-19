import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import OtpChallenge
from app.services.whatsapp_client import whatsapp_client


class OtpService:
    def send(self, db: Session, phone: str) -> None:
        phone = self._normalize_phone(phone)
        settings = get_settings()
        otp = "123456" if settings.otp_dev_mode else f"{secrets.randbelow(1_000_000):06d}"
        now = datetime.now(timezone.utc)

        challenge = OtpChallenge(
            phone=phone,
            otp_hash=self._hash(phone, otp),
            expires_at=now + timedelta(minutes=settings.otp_expires_minutes),
        )
        db.add(challenge)
        db.commit()

        try:
            whatsapp_client.send_otp(phone, otp)
        except Exception:
            challenge.consumed_at = now
            db.commit()
            raise HTTPException(status_code=503, detail="OTP delivery failed")

    def verify(self, db: Session, phone: str, otp: str) -> str:
        phone = self._normalize_phone(phone)
        otp = otp.strip()
        if len(otp) != 6 or not otp.isdigit():
            raise HTTPException(status_code=400, detail="Enter a valid 6 digit OTP")

        now = datetime.now(timezone.utc)
        challenge = db.scalar(
            select(OtpChallenge)
            .where(
                OtpChallenge.phone == phone,
                OtpChallenge.consumed_at.is_(None),
                OtpChallenge.expires_at > now,
            )
            .order_by(desc(OtpChallenge.created_at))
            .limit(1)
        )
        if not challenge:
            raise HTTPException(status_code=400, detail="OTP expired or not found")

        if challenge.attempts >= 5:
            challenge.consumed_at = now
            db.commit()
            raise HTTPException(status_code=429, detail="Too many OTP attempts")

        challenge.attempts += 1
        if not hmac.compare_digest(challenge.otp_hash, self._hash(phone, otp)):
            db.commit()
            raise HTTPException(status_code=400, detail="Invalid OTP")

        challenge.consumed_at = now
        db.commit()
        return phone

    def _hash(self, phone: str, otp: str) -> str:
        settings = get_settings()
        payload = f"{phone}:{otp}".encode("utf-8")
        return hmac.new(settings.jwt_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()

    def _normalize_phone(self, phone: str) -> str:
        digits = "".join(char for char in phone if char.isdigit())
        if len(digits) == 10:
            digits = "91" + digits
        if len(digits) < 11 or len(digits) > 15:
            raise HTTPException(status_code=400, detail="Enter phone number with country code")
        return digits


otp_service = OtpService()
