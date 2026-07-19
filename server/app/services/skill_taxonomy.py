"""Enhanced Skill Taxonomy with Database Support and Configurable Weights.

This module provides:
1. Dynamic skill taxonomy from database (with fallback to static dictionary)
2. Configurable skill weights (critical=10, required=6, preferred=3, bonus=1)
3. Experience-aware matching
4. Evidence-based confidence scoring
5. Proficiency level detection
6. Technology family relationships
"""
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from functools import lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
# SKILL WEIGHT CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════

class SkillImportance(str, Enum):
    """Skill importance levels with default weights."""
    CRITICAL = "critical"  # Must-have, deal-breaker if missing
    REQUIRED = "required"  # Standard required skill
    PREFERRED = "preferred"  # Nice to have
    BONUS = "bonus"  # Extra points if present


# Configurable default weights - can be overridden per opportunity
DEFAULT_SKILL_WEIGHTS = {
    SkillImportance.CRITICAL: 10.0,
    SkillImportance.REQUIRED: 6.0,
    SkillImportance.PREFERRED: 3.0,
    SkillImportance.BONUS: 1.0,
}


class ProficiencyLevel(str, Enum):
    """Skill proficiency levels."""
    UNKNOWN = "unknown"
    BEGINNER = "beginner"  # <1 year, learning
    INTERMEDIATE = "intermediate"  # 1-3 years, productive
    ADVANCED = "advanced"  # 3-5 years, can lead projects
    EXPERT = "expert"  # 5+ years, can architect/mentor


# Proficiency score multipliers
PROFICIENCY_SCORES = {
    ProficiencyLevel.UNKNOWN: 0.5,
    ProficiencyLevel.BEGINNER: 0.6,
    ProficiencyLevel.INTERMEDIATE: 0.8,
    ProficiencyLevel.ADVANCED: 0.95,
    ProficiencyLevel.EXPERT: 1.0,
}


# Evidence source trust levels (0-1)
EVIDENCE_TRUST_SCORES = {
    "certificate": 1.0,
    "interview": 0.95,
    "github": 0.9,
    "portfolio": 0.85,
    "resume": 0.8,
    "linkedin": 0.75,
    "self_reported": 0.5,
    "inferred": 0.4,
}


# ══════════════════════════════════════════════════════════════════════════════
# DATA CLASSES
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class SkillMatch:
    """Detailed skill match result."""
    skill_name: str
    canonical_name: str
    matched: bool
    importance: SkillImportance
    weight: float
    confidence: float = 0.0
    proficiency: ProficiencyLevel = ProficiencyLevel.UNKNOWN
    years_experience: float = 0.0
    evidence_sources: list[str] = field(default_factory=list)
    evidence_count: int = 0
    weighted_score: float = 0.0
    match_reason: str = ""
    gap_reason: str = ""


@dataclass
class ExperienceMatch:
    """Experience matching result."""
    candidate_years: float
    required_min: float
    required_max: float | None
    is_match: bool
    score: float  # 0-100
    reason: str


@dataclass
class SkillMatchResult:
    """Complete skill matching result for a candidate."""
    total_score: float
    max_possible_score: float
    percentage: float
    confidence: float
    matched_skills: list[SkillMatch]
    missing_skills: list[SkillMatch]
    experience_match: ExperienceMatch | None
    ai_summary: str
    ai_recommendation: str  # strong_interview, consider, not_recommended


# ══════════════════════════════════════════════════════════════════════════════
# STATIC SKILL TAXONOMY (Fallback)
# ══════════════════════════════════════════════════════════════════════════════

SKILL_SYNONYMS: dict[str, list[str]] = {
    # Frontend Frameworks
    "react": ["reactjs", "react.js", "react js", "react-js"],
    "angular": ["angularjs", "angular.js", "angular js"],
    "vue": ["vuejs", "vue.js", "vue js", "vue3"],
    "svelte": ["sveltejs", "sveltekit"],
    "next.js": ["nextjs", "next js", "next"],
    "nuxt.js": ["nuxtjs", "nuxt"],
    "gatsby": ["gatsbyjs"],

    # Backend Frameworks
    "node.js": ["nodejs", "node js", "node"],
    "express": ["expressjs", "express.js"],
    "fastapi": ["fast api"],
    "django": ["django rest framework", "drf"],
    "flask": [],
    "spring boot": ["springboot", "spring"],
    "nestjs": ["nest.js", "nest"],
    "rails": ["ruby on rails", "ror"],
    "laravel": [],
    "asp.net": ["aspnet", "dotnet", ".net"],

    # Languages
    "javascript": ["js", "ecmascript", "es6"],
    "typescript": ["ts"],
    "python": ["py", "python3"],
    "java": [],
    "c#": ["csharp", "c sharp"],
    "c++": ["cpp", "cplusplus"],
    "go": ["golang"],
    "rust": [],
    "kotlin": ["kt"],
    "swift": [],
    "ruby": ["rb"],
    "php": [],
    "scala": [],

    # Databases
    "postgresql": ["postgres", "pgsql", "pg"],
    "mysql": ["my sql"],
    "mongodb": ["mongo"],
    "redis": [],
    "elasticsearch": ["elastic", "es"],
    "dynamodb": ["dynamo"],
    "firebase": ["firestore"],
    "sqlite": [],
    "sql server": ["mssql", "ms sql"],

    # Cloud & DevOps
    "aws": ["amazon web services"],
    "azure": ["microsoft azure"],
    "gcp": ["google cloud"],
    "docker": ["containerization"],
    "kubernetes": ["k8s"],
    "terraform": ["tf"],
    "jenkins": [],
    "github actions": ["gh actions"],
    "ci/cd": ["cicd", "continuous integration"],

    # APIs
    "rest api": ["rest", "restful"],
    "graphql": [],
    "grpc": [],
    "websocket": ["websockets"],

    # AI/ML
    "machine learning": ["ml"],
    "deep learning": ["dl"],
    "tensorflow": ["tf"],
    "pytorch": ["torch"],
    "scikit-learn": ["sklearn"],
    "pandas": [],
    "numpy": ["np"],
    "nlp": ["natural language processing"],
    "llm": ["large language model"],
    "openai": ["gpt", "chatgpt"],
    "langchain": [],

    # Mobile
    "react native": ["react-native", "rn"],
    "flutter": [],
    "ios": ["swift", "swiftui"],
    "android": ["kotlin", "android sdk"],

    # CSS
    "css": ["css3"],
    "sass": ["scss"],
    "tailwind": ["tailwindcss"],
    "bootstrap": [],
    "material ui": ["mui"],

    # Testing
    "jest": [],
    "cypress": [],
    "selenium": [],
    "pytest": [],
    "junit": [],

    # State Management
    "redux": ["react redux"],
    "mobx": [],
    "zustand": [],

    # ORM
    "prisma": [],
    "sequelize": [],
    "typeorm": [],
    "sqlalchemy": [],
    "mongoose": [],
}

# Technology stacks expansion
TECH_STACKS: dict[str, list[str]] = {
    "mern": ["mongodb", "express", "react", "node.js"],
    "mern stack": ["mongodb", "express", "react", "node.js"],
    "mean": ["mongodb", "express", "angular", "node.js"],
    "mean stack": ["mongodb", "express", "angular", "node.js"],
    "lamp": ["linux", "apache", "mysql", "php"],
    "t3 stack": ["next.js", "typescript", "prisma", "tailwind", "trpc"],
    "pern": ["postgresql", "express", "react", "node.js"],
    "full stack": ["frontend", "backend", "database"],
    "devops engineer": ["ci/cd", "docker", "kubernetes", "aws"],
    "data scientist": ["python", "machine learning", "pandas"],
    "ai engineer": ["llm", "python", "langchain"],
}

# Skill categories with default weights
SKILL_CATEGORIES: dict[str, dict] = {
    "frontend": {"skills": ["react", "angular", "vue", "next.js", "css"], "weight": 1.0},
    "backend": {"skills": ["node.js", "python", "java", "go", "express", "fastapi"], "weight": 1.0},
    "database": {"skills": ["postgresql", "mongodb", "mysql", "redis"], "weight": 1.0},
    "devops": {"skills": ["docker", "kubernetes", "aws", "ci/cd", "terraform"], "weight": 1.0},
    "mobile": {"skills": ["react native", "flutter", "ios", "android"], "weight": 1.0},
    "ai_ml": {"skills": ["machine learning", "tensorflow", "pytorch", "llm"], "weight": 1.2},
}


# ══════════════════════════════════════════════════════════════════════════════
# SKILL NORMALIZATION
# ══════════════════════════════════════════════════════════════════════════════

def _normalize(text: str) -> str:
    """Normalize skill string for comparison."""
    if not text:
        return ""
    normalized = re.sub(r"[^\w\s#+]", " ", text.lower())
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


@lru_cache(maxsize=2048)
def get_canonical_skill(skill: str) -> str:
    """Get canonical skill name from any variant."""
    normalized = _normalize(skill)

    # Direct match
    if normalized in SKILL_SYNONYMS:
        return normalized

    # Check synonyms
    for canonical, synonyms in SKILL_SYNONYMS.items():
        if normalized == _normalize(canonical):
            return canonical
        for syn in synonyms:
            if normalized == _normalize(syn):
                return canonical

    return skill.strip()


def expand_skill(skill: str) -> list[str]:
    """Expand tech stacks into component skills."""
    normalized = _normalize(skill)

    for stack, components in TECH_STACKS.items():
        if normalized == _normalize(stack):
            return components

    canonical = get_canonical_skill(skill)
    return [canonical] if canonical else [skill.strip()]


def skills_match(skill1: str, skill2: str) -> bool:
    """Check if two skills are equivalent."""
    n1 = _normalize(skill1)
    n2 = _normalize(skill2)

    if n1 == n2:
        return True

    c1 = get_canonical_skill(skill1)
    c2 = get_canonical_skill(skill2)

    return c1 == c2


# ══════════════════════════════════════════════════════════════════════════════
# EXPERIENCE PARSING
# ══════════════════════════════════════════════════════════════════════════════

def parse_years_experience(text: str) -> float:
    """Parse years of experience from text like '5+ years', '3-5 years', '2 yrs'."""
    if not text:
        return 0.0

    text = text.lower().strip()

    # Patterns: "5+ years", "5 years", "5-7 years", "5 yrs", "5y"
    patterns = [
        r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?|y)\b",  # 5+ years, 5 years
        r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*(?:years?|yrs?|y)?\b",  # 5-7 years
        r"(\d+(?:\.\d+)?)\s*to\s*(\d+(?:\.\d+)?)\s*(?:years?|yrs?|y)?\b",  # 5 to 7 years
    ]

    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            groups = match.groups()
            if len(groups) == 2 and groups[1]:
                # Range: take average
                return (float(groups[0]) + float(groups[1])) / 2
            return float(groups[0])

    # Try extracting just numbers
    numbers = re.findall(r"(\d+(?:\.\d+)?)", text)
    if numbers:
        return float(numbers[0])

    return 0.0


def infer_proficiency_from_years(years: float) -> ProficiencyLevel:
    """Infer proficiency level from years of experience."""
    if years <= 0:
        return ProficiencyLevel.UNKNOWN
    elif years < 1:
        return ProficiencyLevel.BEGINNER
    elif years < 3:
        return ProficiencyLevel.INTERMEDIATE
    elif years < 5:
        return ProficiencyLevel.ADVANCED
    else:
        return ProficiencyLevel.EXPERT


def match_experience(candidate_years: float, required_text: str) -> ExperienceMatch:
    """Match candidate experience against requirement."""
    if not required_text:
        return ExperienceMatch(
            candidate_years=candidate_years,
            required_min=0,
            required_max=None,
            is_match=True,
            score=100.0,
            reason="No experience requirement specified"
        )

    text = required_text.lower()

    # Parse range
    range_match = re.search(r"(\d+)\s*[-to]+\s*(\d+)", text)
    if range_match:
        req_min = float(range_match.group(1))
        req_max = float(range_match.group(2))
    else:
        req_min = parse_years_experience(text)
        req_max = None

    # Calculate match
    if req_max:
        # Range requirement
        if candidate_years >= req_min and candidate_years <= req_max + 2:
            score = 100.0
            reason = f"Experience {candidate_years}y within range {req_min}-{req_max}y"
            is_match = True
        elif candidate_years >= req_min:
            score = 90.0
            reason = f"Experience {candidate_years}y exceeds range (overqualified)"
            is_match = True
        elif candidate_years >= req_min * 0.7:
            score = 60.0
            reason = f"Experience {candidate_years}y slightly below {req_min}y minimum"
            is_match = False
        else:
            score = 30.0
            reason = f"Experience {candidate_years}y below {req_min}y minimum"
            is_match = False
    else:
        # Minimum requirement
        if candidate_years >= req_min:
            score = 100.0
            reason = f"Experience {candidate_years}y meets {req_min}y requirement"
            is_match = True
        elif candidate_years >= req_min * 0.7:
            score = 60.0
            reason = f"Experience {candidate_years}y close to {req_min}y requirement"
            is_match = False
        else:
            score = max(20, candidate_years / req_min * 100) if req_min > 0 else 50
            reason = f"Experience {candidate_years}y below {req_min}y requirement"
            is_match = False

    return ExperienceMatch(
        candidate_years=candidate_years,
        required_min=req_min,
        required_max=req_max,
        is_match=is_match,
        score=score,
        reason=reason
    )


# ══════════════════════════════════════════════════════════════════════════════
# CONFIDENCE SCORING
# ══════════════════════════════════════════════════════════════════════════════

def calculate_skill_confidence(
    evidence_sources: list[str],
    proficiency: ProficiencyLevel = ProficiencyLevel.UNKNOWN,
    verified: bool = False
) -> float:
    """Calculate confidence score for a skill based on evidence."""
    if not evidence_sources:
        return 0.3  # Minimum confidence

    # Get trust scores for each source
    trust_scores = [EVIDENCE_TRUST_SCORES.get(src.lower(), 0.5) for src in evidence_sources]

    # Combined confidence: higher with more diverse sources
    base_confidence = max(trust_scores)  # Start with highest
    diversity_bonus = min(0.2, len(set(evidence_sources)) * 0.05)  # Bonus for diversity
    proficiency_factor = PROFICIENCY_SCORES.get(proficiency, 0.5)

    confidence = base_confidence + diversity_bonus
    confidence = confidence * 0.8 + proficiency_factor * 0.2  # Weight towards evidence

    if verified:
        confidence = min(1.0, confidence * 1.1)

    return min(1.0, confidence)


# ══════════════════════════════════════════════════════════════════════════════
# MAIN SKILL MATCHING ENGINE
# ══════════════════════════════════════════════════════════════════════════════

class EnhancedSkillMatcher:
    """Enhanced skill matcher with weighted scoring and confidence."""

    def __init__(self, skill_weights: dict[SkillImportance, float] | None = None):
        self.weights = skill_weights or DEFAULT_SKILL_WEIGHTS

    def match_skill(
        self,
        required_skill: str,
        candidate_skills: list[str],
        candidate_text: str,
        importance: SkillImportance = SkillImportance.REQUIRED,
        weight_override: float | None = None,
        min_years: float = 0.0,
        min_proficiency: str = "",
        skill_evidence: dict[str, dict] | None = None,
    ) -> SkillMatch:
        """Match a single skill with weighted scoring."""
        canonical = get_canonical_skill(required_skill)
        weight = weight_override or self.weights.get(importance, 1.0)

        # Check explicit skills
        matched = False
        match_source = ""
        for cand_skill in candidate_skills:
            if skills_match(required_skill, cand_skill):
                matched = True
                match_source = "explicit"
                break

        # Check in text (resume, about, projects)
        if not matched and candidate_text:
            expanded = expand_skill(required_skill)
            for exp_skill in [required_skill] + expanded:
                pattern = r'\b' + re.escape(_normalize(exp_skill)) + r'\b'
                if re.search(pattern, candidate_text.lower()):
                    matched = True
                    match_source = "inferred"
                    break

        # Get evidence if available
        evidence = skill_evidence.get(canonical, {}) if skill_evidence else {}
        evidence_sources = evidence.get("sources", [match_source] if match_source else [])
        years_exp = evidence.get("years", 0.0)
        proficiency = ProficiencyLevel(evidence.get("proficiency", "unknown"))

        if not proficiency or proficiency == ProficiencyLevel.UNKNOWN:
            proficiency = infer_proficiency_from_years(years_exp)

        # Calculate confidence
        confidence = calculate_skill_confidence(
            evidence_sources,
            proficiency,
            evidence.get("verified", False)
        )

        # Calculate weighted score
        if matched:
            proficiency_multiplier = PROFICIENCY_SCORES.get(proficiency, 0.5)
            weighted_score = weight * confidence * proficiency_multiplier
            match_reason = f"Found via {match_source}" if match_source else "Matched"

            # Check experience requirement
            if min_years > 0 and years_exp < min_years * 0.7:
                weighted_score *= 0.6
                match_reason += f" (experience gap: {years_exp}y < {min_years}y required)"
        else:
            weighted_score = 0.0
            match_reason = ""

        return SkillMatch(
            skill_name=required_skill,
            canonical_name=canonical,
            matched=matched,
            importance=importance,
            weight=weight,
            confidence=confidence if matched else 0.0,
            proficiency=proficiency,
            years_experience=years_exp,
            evidence_sources=evidence_sources,
            evidence_count=len(evidence_sources),
            weighted_score=weighted_score,
            match_reason=match_reason,
            gap_reason="" if matched else f"Missing {required_skill}"
        )

    def match_all_skills(
        self,
        required_skills: list[dict],  # [{name, importance, weight, min_years, min_proficiency}]
        candidate_skills: list[str],
        candidate_text: str,
        skill_evidence: dict[str, dict] | None = None,
    ) -> SkillMatchResult:
        """Match all required skills against candidate."""
        matched_skills = []
        missing_skills = []
        total_score = 0.0
        max_score = 0.0
        total_confidence = 0.0

        for skill_req in required_skills:
            name = skill_req.get("name", "")
            importance = SkillImportance(skill_req.get("importance", "required"))
            weight = skill_req.get("weight")
            min_years = skill_req.get("min_years", 0.0)
            min_prof = skill_req.get("min_proficiency", "")

            result = self.match_skill(
                required_skill=name,
                candidate_skills=candidate_skills,
                candidate_text=candidate_text,
                importance=importance,
                weight_override=weight,
                min_years=min_years,
                min_proficiency=min_prof,
                skill_evidence=skill_evidence,
            )

            max_score += result.weight

            if result.matched:
                matched_skills.append(result)
                total_score += result.weighted_score
                total_confidence += result.confidence
            else:
                missing_skills.append(result)

        # Calculate overall confidence
        avg_confidence = total_confidence / len(matched_skills) if matched_skills else 0.0

        # Calculate percentage
        percentage = (total_score / max_score * 100) if max_score > 0 else 0.0

        # Generate AI summary
        ai_summary = self._generate_summary(matched_skills, missing_skills, percentage)
        ai_recommendation = self._generate_recommendation(percentage, missing_skills)

        return SkillMatchResult(
            total_score=round(total_score, 2),
            max_possible_score=round(max_score, 2),
            percentage=round(percentage, 2),
            confidence=round(avg_confidence, 2),
            matched_skills=matched_skills,
            missing_skills=missing_skills,
            experience_match=None,  # Set separately
            ai_summary=ai_summary,
            ai_recommendation=ai_recommendation,
        )

    def _generate_summary(
        self,
        matched: list[SkillMatch],
        missing: list[SkillMatch],
        percentage: float
    ) -> str:
        """Generate AI summary for match."""
        if percentage >= 90:
            quality = "Excellent"
        elif percentage >= 75:
            quality = "Strong"
        elif percentage >= 60:
            quality = "Good"
        elif percentage >= 40:
            quality = "Partial"
        else:
            quality = "Limited"

        parts = [f"{quality} skill match ({percentage:.0f}%)."]

        if matched:
            high_conf = [s.skill_name for s in matched if s.confidence >= 0.8][:3]
            if high_conf:
                parts.append(f"Strong evidence for: {', '.join(high_conf)}.")

        if missing:
            critical = [s.skill_name for s in missing if s.importance == SkillImportance.CRITICAL]
            if critical:
                parts.append(f"Missing critical: {', '.join(critical)}.")

        return " ".join(parts)

    def _generate_recommendation(
        self,
        percentage: float,
        missing: list[SkillMatch]
    ) -> str:
        """Generate AI recommendation."""
        critical_missing = [s for s in missing if s.importance == SkillImportance.CRITICAL]

        if critical_missing:
            return "not_recommended"
        elif percentage >= 75:
            return "strong_interview"
        elif percentage >= 50:
            return "consider"
        else:
            return "not_recommended"


# ══════════════════════════════════════════════════════════════════════════════
# SKILL EXTRACTION FROM TEXT
# ══════════════════════════════════════════════════════════════════════════════

def extract_skills_from_text(text: str) -> list[str]:
    """Extract skills mentioned in text."""
    if not text:
        return []

    found_skills: set[str] = set()
    text_lower = text.lower()

    for canonical, synonyms in SKILL_SYNONYMS.items():
        terms = [canonical] + synonyms
        for term in terms:
            normalized = _normalize(term)
            if not normalized:
                continue

            pattern = r'\b' + re.escape(normalized) + r'\b'
            if re.search(pattern, text_lower):
                found_skills.add(canonical)
                break

    # Check tech stacks
    for stack, components in TECH_STACKS.items():
        normalized = _normalize(stack)
        pattern = r'\b' + re.escape(normalized) + r'\b'
        if re.search(pattern, text_lower):
            for component in components:
                comp_canonical = get_canonical_skill(component)
                found_skills.add(comp_canonical)

    return sorted(found_skills)


def find_skill_in_text(text: str, skill: str) -> bool:
    """Check if a skill appears in text."""
    if not text or not skill:
        return False

    text_lower = text.lower()
    canonical = get_canonical_skill(skill)

    # Check skill and all synonyms
    terms = [canonical] + SKILL_SYNONYMS.get(canonical, [])

    for term in terms:
        normalized = _normalize(term)
        if not normalized:
            continue

        pattern = r'\b' + re.escape(normalized) + r'\b'
        if re.search(pattern, text_lower):
            return True

    # Also check expanded stacks
    for expanded in expand_skill(skill):
        exp_normalized = _normalize(expanded)
        if exp_normalized and re.search(r'\b' + re.escape(exp_normalized) + r'\b', text_lower):
            return True

    return False


# ══════════════════════════════════════════════════════════════════════════════
# DATABASE SKILL TAXONOMY
# ══════════════════════════════════════════════════════════════════════════════

def load_taxonomy_from_db(db: Session) -> dict[str, list[str]]:
    """Load skill taxonomy from database, fallback to static."""
    try:
        from app.db.models import SkillTaxonomyDB

        skills = db.scalars(select(SkillTaxonomyDB).where(SkillTaxonomyDB.is_deprecated.is_(False))).all()

        if skills:
            taxonomy = {}
            for skill in skills:
                taxonomy[skill.canonical_name.lower()] = [a.lower() for a in (skill.aliases or [])]
            return taxonomy
    except Exception as e:
        logger.warning("Could not load taxonomy from DB, using static: %s", e)

    return SKILL_SYNONYMS


def sync_static_to_db(db: Session) -> int:
    """Sync static taxonomy to database (for initial setup)."""
    from app.db.models import SkillTaxonomyDB

    count = 0
    for canonical, aliases in SKILL_SYNONYMS.items():
        existing = db.scalar(select(SkillTaxonomyDB).where(SkillTaxonomyDB.canonical_name == canonical))
        if not existing:
            # Determine category
            category = "general"
            for cat, info in SKILL_CATEGORIES.items():
                if canonical in info["skills"]:
                    category = cat
                    break

            skill = SkillTaxonomyDB(
                canonical_name=canonical,
                aliases=aliases,
                category=category,
                default_weight=1.0,
            )
            db.add(skill)
            count += 1

    db.commit()
    logger.info("Synced %d skills to database", count)
    return count


# ══════════════════════════════════════════════════════════════════════════════
# CONVENIENCE EXPORTS
# ══════════════════════════════════════════════════════════════════════════════

# Create default matcher instance
enhanced_skill_matcher = EnhancedSkillMatcher()


def match_profile_skill(profile, skill_name: str) -> tuple[bool, str]:
    """Legacy compatibility function for matching engine."""
    explicit_skills = [s.strip() for s in (profile.skills or "").split(",") if s.strip()]
    haystack = f"{profile.skills} {profile.about} {profile.projects} {profile.certifications}"

    result = enhanced_skill_matcher.match_skill(
        required_skill=skill_name,
        candidate_skills=explicit_skills,
        candidate_text=haystack,
    )

    return result.matched, result.match_reason or ("matched" if result.matched else "")


def build_skill_haystack(profile) -> str:
    """Build searchable text from profile."""
    parts = []
    for attr in ("skills", "about", "projects", "certifications", "portfolio_url", "github_url"):
        value = getattr(profile, attr, None)
        if value:
            parts.append(str(value))
    return " ".join(parts)


def get_skill_match_explanation(profile, required_skills: list[str], preferred_skills: list[str]) -> dict:
    """Generate skill match explanation."""
    explicit_skills = [s.strip() for s in (profile.skills or "").split(",") if s.strip()]
    haystack = build_skill_haystack(profile)

    # Build skill requirements
    skill_reqs = []
    for skill in required_skills:
        skill_reqs.append({"name": skill, "importance": "required"})
    for skill in preferred_skills:
        skill_reqs.append({"name": skill, "importance": "preferred"})

    result = enhanced_skill_matcher.match_all_skills(
        required_skills=skill_reqs,
        candidate_skills=explicit_skills,
        candidate_text=haystack,
    )

    return {
        "matched_required": [s.skill_name for s in result.matched_skills if s.importance in [SkillImportance.REQUIRED, SkillImportance.CRITICAL]],
        "missing_required": [s.skill_name for s in result.missing_skills if s.importance in [SkillImportance.REQUIRED, SkillImportance.CRITICAL]],
        "matched_preferred": [s.skill_name for s in result.matched_skills if s.importance == SkillImportance.PREFERRED],
        "skill_sources": {s.skill_name: s.evidence_sources[0] if s.evidence_sources else "matched" for s in result.matched_skills},
        "skill_confidence": {s.skill_name: s.confidence for s in result.matched_skills},
        "ai_summary": result.ai_summary,
        "ai_recommendation": result.ai_recommendation,
    }
