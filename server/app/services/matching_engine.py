"""Deterministic candidate matching.  AI may explain these results, never calculate them.

Uses semantic skill matching for intelligent comparison:
- Case/whice/punctuation insensitive
- Abbreviation and alias aware (React = ReactJS = react.js)
- Technology family expansion (MERN = React + Node + MongoDB + Express)
- Resume/portfolio skill extraction
"""
import logging
import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CandidateMatch, Opportunity, OpportunityMatchingRule, OpportunityRequirement, OpportunitySkill, Profile, User
from app.services.skill_taxonomy import (
    build_skill_haystack,
    find_skill_in_text,
    get_skill_match_explanation,
    match_profile_skill,
    skills_match,
)

logger = logging.getLogger(__name__)


def _terms(value: str) -> set[str]:
    return {term.strip().lower() for term in re.split(r"[,;/|\n]", value or "") if term.strip()}


def _contains(value: str, expected: str) -> bool:
    return bool(expected and expected.lower() in (value or "").lower())


def _normalize_salary(value: str) -> tuple[float | None, float | None]:
    """Extract salary range from string for comparison.

    Returns (min_salary, max_salary) in thousands, or (None, None) if unparseable.
    """
    if not value:
        return None, None

    # Clean the string
    clean = value.lower().replace(",", "").replace("₹", "").replace("$", "").replace("inr", "").strip()

    # Try to find numbers
    numbers = re.findall(r"(\d+(?:\.\d+)?)\s*(?:k|lpa|lac|lakh)?", clean)
    if not numbers:
        return None, None

    values = []
    for num in numbers:
        val = float(num)
        # Detect if it's in lakhs/LPA or thousands
        if "lpa" in clean or "lac" in clean or "lakh" in clean or val < 100:
            val = val * 100  # Convert lakhs to thousands
        values.append(val)

    if len(values) >= 2:
        return min(values), max(values)
    return values[0], values[0]


def _salary_compatible(candidate_expected: str, opportunity_salary: str) -> tuple[bool, str]:
    """Check if candidate's expected salary is compatible with opportunity.

    Returns (is_compatible, reason).
    """
    if not candidate_expected or not opportunity_salary:
        return True, "No salary constraints specified"

    cand_min, cand_max = _normalize_salary(candidate_expected)
    opp_min, opp_max = _normalize_salary(opportunity_salary)

    if cand_min is None or opp_max is None:
        return True, "Unable to compare salaries"

    # Allow 20% flexibility
    if cand_min <= opp_max * 1.2:
        return True, "Salary expectations align"

    return False, f"Expected salary ({candidate_expected}) exceeds opportunity range ({opportunity_salary})"


def _parse_experience_years(value: str) -> float | None:
    """Parse years of experience from string.

    Handles formats like "5", "5 years", "5+", "3-5 years", "fresher", "entry level".
    """
    if not value:
        return None

    value = value.lower().strip()

    # Handle special cases
    if any(term in value for term in ["fresher", "entry", "junior", "graduate"]):
        return 0.0
    if any(term in value for term in ["senior", "lead"]):
        # If explicitly senior/lead but no number, assume 5+
        numbers = re.findall(r"(\d+(?:\.\d+)?)", value)
        if not numbers:
            return 5.0

    # Extract numbers
    numbers = re.findall(r"(\d+(?:\.\d+)?)", value)
    if not numbers:
        return None

    values = [float(n) for n in numbers]

    # For ranges like "3-5 years", use the higher value
    return max(values)


def _experience_compatible(candidate_years: str, required_min: float | None, required_max: float | None) -> tuple[float, str]:
    """Check if candidate's experience meets opportunity requirements.

    Returns (score 0-100, reason).
    """
    candidate_exp = _parse_experience_years(candidate_years)

    if candidate_exp is None:
        return 50.0, "No experience info provided"

    if required_min is None and required_max is None:
        return 100.0, "No experience requirements"

    # Check if meets minimum
    if required_min is not None and candidate_exp < required_min:
        gap = required_min - candidate_exp
        if gap <= 1:
            return 70.0, f"Slightly below minimum ({candidate_exp:.0f} years, needs {required_min:.0f}+)"
        return 30.0, f"Below minimum experience ({candidate_exp:.0f} years, needs {required_min:.0f}+)"

    # Check if within maximum (if specified)
    if required_max is not None and candidate_exp > required_max:
        gap = candidate_exp - required_max
        if gap <= 2:
            return 80.0, f"Slightly above range ({candidate_exp:.0f} years, max {required_max:.0f})"
        return 60.0, f"Overqualified ({candidate_exp:.0f} years, max {required_max:.0f})"

    return 100.0, f"Experience matches ({candidate_exp:.0f} years)"


class CandidateMatchingEngine:
    """Rules-first score: required conditions determine eligibility; preferences only rank."""

    def _matches_skill_semantic(self, profile: Profile, skill_name: str) -> tuple[bool, str]:
        """Check if a profile matches a skill using semantic matching.

        Returns (matches, source) where source indicates detection method.
        """
        return match_profile_skill(profile, skill_name)

    def _calculate_weighted_skill_score(
        self,
        profile: Profile,
        skills_with_weights: list[tuple[str, float]],
    ) -> tuple[float, list[str], list[str], dict[str, str]]:
        """Calculate weighted skill score with match tracking.

        Returns (weighted_score, matched_skills, missing_skills, skill_sources).
        """
        if not skills_with_weights:
            return 100.0, [], [], {}

        matched_skills = []
        missing_skills = []
        skill_sources: dict[str, str] = {}
        weighted_matched = 0.0
        total_weight = sum(w for _, w in skills_with_weights)

        for skill_name, weight in skills_with_weights:
            matched, source = self._matches_skill_semantic(profile, skill_name)
            if matched:
                matched_skills.append(skill_name)
                skill_sources[skill_name] = source
                weighted_matched += weight
            else:
                missing_skills.append(skill_name)

        score = round(100 * weighted_matched / total_weight, 2) if total_weight > 0 else 100.0
        return score, matched_skills, missing_skills, skill_sources

    def _matches_requirement(self, profile: Profile, requirement: OpportunityRequirement) -> bool:
        """Check if a profile meets a requirement.

        For skill-type requirements, uses semantic matching.
        For other types, uses text-based matching.
        """
        value = requirement.value or requirement.name
        req_type = requirement.requirement_type.lower()

        # Use semantic matching for skill requirements
        if req_type == "skill":
            matched, _ = self._matches_skill_semantic(profile, value)
            return matched

        # Text-based matching for other requirement types
        haystacks = {
            "education": f"{profile.education} {profile.about}",
            "experience": f"{profile.about} {profile.role} {profile.years_of_experience}",
            "location": f"{profile.location} {profile.preferred_work_mode}",
            "availability": f"{profile.about} {profile.opportunity_focus} {profile.availability}",
            "work_authorization": f"{profile.about} {profile.location} {profile.work_authorization}",
            "certification": f"{profile.certifications} {profile.about}",
            "language": f"{profile.languages_spoken} {profile.language}",
        }
        return _contains(haystacks.get(req_type, f"{profile.about} {profile.education} {profile.location}"), value)

    def _calculate_profile_completeness(self, profile: Profile) -> float:
        """Calculate profile completeness score (0-100)."""
        fields = [
            profile.skills,
            profile.education,
            profile.role,
            profile.location,
            profile.about,
            profile.desired_job,
            # Extended fields
            profile.portfolio_url,
            profile.github_url,
            profile.linkedin_url,
            profile.expected_salary,
            profile.availability,
            profile.certifications,
            profile.projects,
            profile.years_of_experience,
        ]
        filled = sum(bool(str(value or "").strip()) for value in fields)
        return round(100 * filled / len(fields), 2)

    def _calculate_availability_score(self, profile: Profile, opportunity: Opportunity) -> tuple[float, str]:
        """Check availability compatibility.

        Returns (score 0-100, reason).
        """
        candidate_avail = (profile.availability or "").lower()
        candidate_notice = (profile.notice_period or "").lower()

        if not candidate_avail and not candidate_notice:
            return 50.0, "No availability info provided"

        # Check for immediate availability keywords
        immediate_keywords = ["immediate", "now", "available", "asap", "today", "ready"]
        if any(kw in candidate_avail for kw in immediate_keywords):
            return 100.0, "Immediately available"

        # Check notice period
        if candidate_notice:
            if any(term in candidate_notice for term in ["0", "no notice", "immediate"]):
                return 100.0, "No notice period required"
            if any(term in candidate_notice for term in ["1 week", "1-week", "one week"]):
                return 90.0, "1 week notice period"
            if any(term in candidate_notice for term in ["2 week", "2-week", "two week"]):
                return 80.0, "2 weeks notice period"
            if any(term in candidate_notice for term in ["1 month", "30 day"]):
                return 70.0, "1 month notice period"
            if any(term in candidate_notice for term in ["2 month", "60 day"]):
                return 50.0, "2 months notice period"
            if any(term in candidate_notice for term in ["3 month", "90 day"]):
                return 30.0, "3 months notice period"

        return 50.0, "Standard availability"

    def _calculate_work_mode_score(self, profile: Profile, opportunity: Opportunity) -> tuple[float, str]:
        """Check work mode compatibility.

        Returns (score 0-100, reason).
        """
        opp_mode = (opportunity.work_mode or "").lower().replace("-", " ")
        opp_location = (opportunity.location or "").lower()
        candidate_pref = (profile.preferred_work_mode or "").lower()
        candidate_location = (profile.location or "").lower()
        candidate_focus = (profile.opportunity_focus or "").lower()

        # If opportunity is remote or flexible, almost always compatible
        if opp_mode in {"remote", "flexible", ""} or not opp_mode:
            return 100.0, "Remote compatible"

        # Check candidate preference
        if candidate_pref:
            if opp_mode in candidate_pref or candidate_pref in opp_mode:
                return 100.0, f"Work mode preference matches ({candidate_pref})"
            if "remote" in candidate_pref and opp_mode in {"hybrid", "on site", "onsite"}:
                return 50.0, "Candidate prefers remote but role is hybrid/onsite"

        # Check location compatibility for non-remote
        if opp_mode in {"on site", "onsite", "hybrid"}:
            if opp_location and candidate_location:
                if _contains(candidate_location, opp_location) or _contains(opp_location, candidate_location):
                    return 90.0, "Location matches"
                return 40.0, "Location may not match"

        # Check opportunity_focus field
        if candidate_focus and opp_mode in candidate_focus:
            return 80.0, "Work mode in opportunity focus"

        return 60.0, "Work mode compatibility uncertain"

    def match_opportunity(self, db: Session, opportunity_id: uuid.UUID) -> list[dict]:
        """Match candidates against an opportunity using semantic skill matching."""
        logger.info("matching_started opportunity_id=%s", opportunity_id)

        opportunity = db.get(Opportunity, opportunity_id)
        if not opportunity:
            logger.warning("matching_failed opportunity_id=%s reason=not_found", opportunity_id)
            return []

        rule = db.scalar(select(OpportunityMatchingRule).where(OpportunityMatchingRule.opportunity_id == opportunity_id))
        mode = rule.matching_mode if rule and rule.matching_mode in {"strict", "balanced", "discovery"} else "balanced"
        config = (rule.rules_json if rule else {}) or {}
        thresholds = {"strong_preferred_score": 70, "near_max_missing_required": 2, **config.get("thresholds", {})}
        requirements = db.scalars(select(OpportunityRequirement).where(OpportunityRequirement.opportunity_id == opportunity_id)).all()
        skills = db.scalars(select(OpportunitySkill).where(OpportunitySkill.opportunity_id == opportunity_id)).all()

        # Extract skill names with weights for semantic matching
        required_skills_with_weights = [(skill.name, skill.weight or 1.0) for skill in skills if skill.is_required]
        preferred_skills_with_weights = [(skill.name, skill.weight or 1.0) for skill in skills if not skill.is_required]

        # Extract experience requirements from opportunity
        opp_exp_min = getattr(opportunity, 'experience_min', None)
        opp_exp_max = getattr(opportunity, 'experience_max', None)

        # Build requirement checkers for non-skill requirements
        required_reqs = [(req.name, lambda p, r=req: self._matches_requirement(p, r)) for req in requirements if req.is_required]
        preferred_reqs = [(req.name, lambda p, r=req: self._matches_requirement(p, r)) for req in requirements if not req.is_required]

        seekers = db.scalars(select(User).join(Profile).where(User.is_onboarded.is_(True), Profile.account_type == "seeker")).all()
        logger.info("matching_candidates opportunity_id=%s candidate_count=%d", opportunity_id, len(seekers))

        existing_matches_list = db.scalars(
            select(CandidateMatch).where(CandidateMatch.opportunity_id == opportunity_id)
        ).all()
        existing_matches = {m.user_id: m for m in existing_matches_list}

        results: list[dict] = []
        for seeker in seekers:
            profile = seeker.profile

            # Calculate weighted skill scores
            required_skill_score, matched_req_skills, missing_req_skills, req_skill_sources = self._calculate_weighted_skill_score(
                profile, required_skills_with_weights
            )
            preferred_skill_score, matched_pref_skills, missing_pref_skills, pref_skill_sources = self._calculate_weighted_skill_score(
                profile, preferred_skills_with_weights
            )

            # Merge skill sources
            skill_sources = {**req_skill_sources, **pref_skill_sources}

            # Check non-skill requirements
            matched_req_reqs = [name for name, test in required_reqs if test(profile)]
            missing_req_reqs = [name for name, test in required_reqs if not test(profile)]
            matched_pref_reqs = [name for name, test in preferred_reqs if test(profile)]
            missing_pref_reqs = [name for name, test in preferred_reqs if not test(profile)]

            # Combine skill and non-skill requirements
            matched_required = [f"Skill: {s}" for s in matched_req_skills] + matched_req_reqs
            missing_required = [f"Skill: {s}" for s in missing_req_skills] + missing_req_reqs
            matched_preferred = [f"Skill: {s}" for s in matched_pref_skills] + matched_pref_reqs
            missing_preferred = [f"Skill: {s}" for s in missing_pref_skills] + missing_pref_reqs

            # Calculate requirement scores
            req_req_score = 100.0 if not required_reqs else round(100 * len(matched_req_reqs) / len(required_reqs), 2)
            pref_req_score = 100.0 if not preferred_reqs else round(100 * len(matched_pref_reqs) / len(preferred_reqs), 2)

            # Combined required score: skills (weighted) + other requirements (unweighted)
            skill_weight_in_required = 0.7  # Skills are 70% of required score
            req_weight_in_required = 0.3    # Other requirements are 30%
            if not required_skills_with_weights and not required_reqs:
                required_score = 100.0
            elif not required_skills_with_weights:
                required_score = req_req_score
            elif not required_reqs:
                required_score = required_skill_score
            else:
                required_score = round(
                    required_skill_score * skill_weight_in_required +
                    req_req_score * req_weight_in_required,
                    2
                )

            # Similar for preferred
            if not preferred_skills_with_weights and not preferred_reqs:
                preferred_score = 100.0
            elif not preferred_skills_with_weights:
                preferred_score = pref_req_score
            elif not preferred_reqs:
                preferred_score = preferred_skill_score
            else:
                preferred_score = round(
                    preferred_skill_score * skill_weight_in_required +
                    pref_req_score * req_weight_in_required,
                    2
                )

            # Enhanced scoring with additional factors
            completeness = self._calculate_profile_completeness(profile)
            availability_score, availability_reason = self._calculate_availability_score(profile, opportunity)
            work_mode_score, work_mode_reason = self._calculate_work_mode_score(profile, opportunity)

            # Experience compatibility
            experience_score, experience_reason = _experience_compatible(
                profile.years_of_experience or "",
                opp_exp_min,
                opp_exp_max
            )

            # Salary compatibility check
            salary_compatible, salary_reason = _salary_compatible(profile.expected_salary, opportunity.salary)

            # Fixed, auditable weighting with enhanced factors
            # Required: 55%, Preferred: 12%, Experience: 10%, Completeness: 6%, Availability: 7%, Work Mode: 5%, Salary: 5%
            score = round(
                required_score * 0.55 +
                preferred_score * 0.12 +
                experience_score * 0.10 +
                completeness * 0.06 +
                availability_score * 0.07 +
                work_mode_score * 0.05 +
                (100.0 if salary_compatible else 30.0) * 0.05,
                2
            )

            # Calculate confidence based on data quality
            confidence_factors = []
            if profile.skills:
                confidence_factors.append(0.3)
            if profile.resume_text or getattr(profile, 'resume_attachment_id', None):
                confidence_factors.append(0.25)
            if profile.years_of_experience:
                confidence_factors.append(0.15)
            if profile.portfolio_url or profile.github_url:
                confidence_factors.append(0.15)
            if profile.certifications:
                confidence_factors.append(0.15)
            confidence = round(sum(confidence_factors) * 100, 1) if confidence_factors else 30.0

            eligible = not missing_required
            if eligible:
                status = "Strong Match" if preferred_score >= float(thresholds["strong_preferred_score"]) else "Eligible Match"
            elif mode == "discovery" and len(missing_required) <= int(thresholds["near_max_missing_required"]):
                status = "Near Match"
            else:
                status = "Not Eligible"

            explanation = {
                "algorithm": {
                    "required_weight": 0.55,
                    "preferred_weight": 0.12,
                    "experience_weight": 0.10,
                    "profile_completeness_weight": 0.06,
                    "availability_weight": 0.07,
                    "work_mode_weight": 0.05,
                    "salary_weight": 0.05,
                    "matching_mode": mode,
                },
                "scores": {
                    "required_score": required_score,
                    "required_skill_score": required_skill_score,
                    "preferred_score": preferred_score,
                    "preferred_skill_score": preferred_skill_score,
                    "experience_score": experience_score,
                    "profile_completeness": completeness,
                    "availability_score": availability_score,
                    "work_mode_score": work_mode_score,
                    "salary_compatible": salary_compatible,
                    "confidence": confidence,
                },
                "matched_required": matched_required,
                "missing_required": missing_required,
                "matched_preferred": matched_preferred,
                "missing_preferred": missing_preferred,
                "skill_weights": {s: w for s, w in required_skills_with_weights + preferred_skills_with_weights},
                "experience": {
                    "score": experience_score,
                    "reason": experience_reason,
                    "candidate_years": profile.years_of_experience or "",
                    "opportunity_min": opp_exp_min,
                    "opportunity_max": opp_exp_max,
                },
                "availability": {
                    "score": availability_score,
                    "reason": availability_reason,
                    "notice_period": profile.notice_period or "",
                    "availability": profile.availability or "",
                },
                "work_mode": {
                    "score": work_mode_score,
                    "reason": work_mode_reason,
                    "candidate_preference": profile.preferred_work_mode or "",
                    "opportunity_mode": opportunity.work_mode or "",
                },
                "salary": {
                    "compatible": salary_compatible,
                    "reason": salary_reason,
                    "candidate_expected": profile.expected_salary or "",
                    "opportunity_range": opportunity.salary or "",
                },
                "skill_sources": skill_sources,
                "confidence": confidence,
                "reason": f"Meets {len(matched_required)} of {len(matched_required) + len(missing_required)} required and {len(matched_preferred)} of {len(matched_preferred) + len(missing_preferred)} preferred conditions.",
            }

            # Log match creation
            logger.debug(
                "match_created opportunity_id=%s user_id=%s score=%.2f status=%s",
                opportunity_id, seeker.id, score, status
            )

            match = existing_matches.get(seeker.id)
            if match:
                match.match_score, match.match_status, match.match_explanation_json = score, status, explanation
            else:
                db.add(CandidateMatch(opportunity_id=opportunity_id, user_id=seeker.id, match_score=score, match_status=status, match_explanation_json=explanation))
            results.append({
                "user_id": str(seeker.id),
                "name": f"{profile.first_name} {profile.last_name}".strip() or seeker.name or "Candidate",
                "match_score": score,
                "match_status": status,
                "explanation": explanation,
            })

        db.commit()

        # Log matching completion with summary
        strong_count = len([r for r in results if r["match_status"] == "Strong Match"])
        eligible_count = len([r for r in results if r["match_status"] == "Eligible Match"])
        logger.info(
            "matching_finished opportunity_id=%s total=%d strong=%d eligible=%d",
            opportunity_id, len(results), strong_count, eligible_count
        )

        return sorted(results, key=lambda item: item["match_score"], reverse=True)

    def rematch_seeker(self, db: Session, seeker_id: uuid.UUID) -> list[dict]:
        """Re-evaluate active provider opportunities after a meaningful profile update.
        Notifications are emitted only for a newly strong/eligible result.
        """
        from app.services.notification_service import notification_service
        seeker = db.get(User, seeker_id)
        if not seeker or not seeker.profile or seeker.profile.account_type != "seeker":
            return []
        opportunities = db.scalars(
            select(Opportunity).where(
                Opportunity.status.in_(["active", "provider_published"]),
                Opportunity.verified.is_(True),
            )
        ).all()
        new_matches: list[dict] = []
        for opportunity in opportunities:
            previous = db.scalar(select(CandidateMatch).where(CandidateMatch.opportunity_id == opportunity.id, CandidateMatch.user_id == seeker_id))
            previous_status = previous.match_status if previous else None
            result = next((item for item in self.match_opportunity(db, opportunity.id) if item["user_id"] == str(seeker_id)), None)
            if result and result["match_status"] in {"Strong Match", "Eligible Match"} and previous_status not in {"Strong Match", "Eligible Match"}:
                notification_service.queue_opportunity_match(db, seeker, opportunity, result)
                new_matches.append({"opportunity_id": str(opportunity.id), **result})
        db.commit()
        return new_matches


matching_engine = CandidateMatchingEngine()
