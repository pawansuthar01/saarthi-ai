"""Create or promote an administrator account."""

import argparse
from sqlalchemy import select

from app.db.models import Profile, User
from app.db.session import SessionLocal


def normalize_phone(value: str) -> str:
    digits = "".join(character for character in value if character.isdigit())
    if len(digits) == 10:
        digits = f"91{digits}"
    if len(digits) < 11 or len(digits) > 15:
        raise ValueError("Enter a valid phone number with country code")
    return digits


def seed_admin(phone: str) -> User:
    normalized_phone = normalize_phone(phone)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.phone == normalized_phone))
        if user is None:
            user = User(phone=normalized_phone, name="Admin", role="admin")
            db.add(user)
            db.flush()
            db.add(Profile(user_id=user.id, account_type="seeker"))
            action = "created"
        else:
            user.role = "admin"
            if user.profile is None:
                db.add(Profile(user_id=user.id, account_type="seeker"))
            action = "promoted"
        db.commit()
        db.refresh(user)
        print(f"Admin {action}: {user.phone} ({user.id})")
        return user


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create or promote an admin user")
    parser.add_argument("--phone", required=True, help="Admin login phone number")
    arguments = parser.parse_args()
    seed_admin(arguments.phone)
