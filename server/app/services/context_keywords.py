import re
from collections import Counter

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.models import Chat, Memory, Message, Profile, User


STOPWORDS = {
    "about",
    "after",
    "also",
    "and",
    "are",
    "can",
    "chahiye",
    "find",
    "for",
    "from",
    "hai",
    "hain",
    "help",
    "job",
    "kya",
    "liye",
    "main",
    "mere",
    "need",
    "opportunity",
    "please",
    "scheme",
    "search",
    "the",
    "this",
    "user",
    "with",
}


class ContextKeywordExtractor:
    def build_for_user(self, db: Session, user: User, explicit_text: str | None = None, limit: int = 6) -> list[str]:
        texts: list[str] = []
        if explicit_text:
            texts.append(explicit_text)

        profile: Profile | None = user.profile
        if profile:
            texts.extend(
                [
                    profile.education,
                    profile.skills,
                    profile.desired_job,
                    profile.location,
                    profile.income_range,
                    profile.family_context,
                    profile.opportunity_focus,
                    profile.about,
                ]
            )

        memories = db.scalars(
            select(Memory).where(Memory.user_id == user.id).order_by(desc(Memory.confidence)).limit(20)
        ).all()
        texts.extend(memory.value for memory in memories)

        recent_messages = db.scalars(
            select(Message)
            .join(Chat, Message.chat_id == Chat.id)
            .where(Chat.user_id == user.id)
            .order_by(desc(Message.created_at))
            .limit(12)
        ).all()
        texts.extend(message.content for message in recent_messages if message.sender == "user")

        return self.extract(texts, limit=limit)

    def extract(self, texts: list[str], limit: int = 6) -> list[str]:
        weighted_terms: Counter[str] = Counter()
        joined = "\n".join(text for text in texts if text)
        lowered = joined.lower()

        priority_patterns = [
            (r"\bbca\b", "bca", 8),
            (r"\bmca\b", "mca", 8),
            (r"\bbtech\b|\bb\.tech\b", "btech", 8),
            (r"\bstudent\b", "student", 7),
            (r"\bscholarship\b", "scholarship", 7),
            (r"\bfarmer\b|\bkisan\b", "farmer", 7),
            (r"\brajasthan\b", "rajasthan", 6),
            (r"\bincome\b", "income", 5),
            (r"\bskill\b|\bskills\b", "skill", 5),
            (r"\binternship\b", "internship", 5),
            (r"\bgrant\b", "grant", 5),
            (r"\bpension\b", "pension", 5),
            (r"\binsurance\b", "insurance", 5),
        ]
        for pattern, term, weight in priority_patterns:
            if re.search(pattern, lowered):
                weighted_terms[term] += weight

        for token in re.findall(r"[a-zA-Z][a-zA-Z0-9.+-]{2,}", lowered):
            normalized = token.strip(".+-")
            if not normalized or normalized in STOPWORDS:
                continue
            weighted_terms[normalized] += 1

        return [term for term, _ in weighted_terms.most_common(limit)]


context_keyword_extractor = ContextKeywordExtractor()
