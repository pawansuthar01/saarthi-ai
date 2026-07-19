from datetime import datetime, timezone

from app.db.models import Opportunity


class RankingEngine:
    def score(self, opportunity: Opportunity, context: dict) -> dict:
        profile = context.get("profile") or {}
        score = 40
        components: dict[str, int] = {"base_verified_record": 40}
        reasons = ["Verified opportunity record from database."]

        normalized = opportunity.normalized_text.lower()
        location = str(profile.get("location") or "").lower()
        education = str(profile.get("education") or "").lower()
        skills = str(profile.get("skills") or "").lower()
        desired_job = str(profile.get("desired_job") or "").lower()

        if location and location in normalized:
            components["location_match"] = 15
            score += 15
            reasons.append(f"Matches location signal: {profile.get('location')}.")
        if education and education in normalized:
            components["education_match"] = 15
            score += 15
            reasons.append(f"Matches education signal: {profile.get('education')}.")
        if desired_job and any(term in normalized for term in desired_job.split() if len(term) > 2):
            components["goal_match"] = 10
            score += 10
            reasons.append("Matches career/opportunity goal.")
        if skills and any(term in normalized for term in skills.replace(",", " ").split() if len(term) > 2):
            components["skills_match"] = 8
            score += 8
            reasons.append("Matches at least one skill signal.")
        if opportunity.source and opportunity.source.is_official:
            components["official_source"] = 10
            score += 10
            reasons.append("Official or trusted source.")
        if opportunity.deadline:
            days_left = (opportunity.deadline - datetime.now(timezone.utc)).days
            if days_left >= 0:
                components["deadline_active"] = 7
                score += 7
                reasons.append("Deadline is still active.")

        return {
            "score": min(score, 100),
            "components": components,
            "match_reasons": reasons,
            "missing_requirements": [],
            "risk_flags": [],
        }


ranking_engine = RankingEngine()
