"""Document Parser Service for structured resume and certificate parsing.

Extracts structured data from uploaded documents using AI, with validation.
Proposes profile updates for user confirmation before applying.
"""
import json
import logging
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.provider_manager import ai_provider_manager
from app.db.models import ChatAttachment, Profile, User

logger = logging.getLogger(__name__)


# =============================================================================
# Structured Parsing Schemas
# =============================================================================

class ExperienceEntry(BaseModel):
    """Structured experience entry from resume"""
    company: str = ""
    role: str = ""
    duration: str = ""
    start_date: str = ""
    end_date: str = ""
    description: str = ""
    technologies: list[str] = Field(default_factory=list)


class EducationEntry(BaseModel):
    """Structured education entry from resume"""
    institution: str = ""
    degree: str = ""
    field: str = ""
    year: str = ""
    graduation_date: str = ""
    gpa: str = ""


class ProjectEntry(BaseModel):
    """Structured project entry from resume"""
    name: str = ""
    description: str = ""
    technologies: list[str] = Field(default_factory=list)
    url: str = ""
    role: str = ""


class CertificationEntry(BaseModel):
    """Structured certification from resume/certificate"""
    name: str = ""
    issuer: str = ""
    date: str = ""
    credential_id: str = ""
    expiry_date: str = ""
    url: str = ""


class ContactInfo(BaseModel):
    """Extracted contact information"""
    email: str = ""
    phone: str = ""
    linkedin: str = ""
    github: str = ""
    portfolio: str = ""
    location: str = ""


class ParsedResume(BaseModel):
    """Complete structured resume data"""
    name: str = ""
    summary: str = ""
    skills: list[str] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    education: list[EducationEntry] = Field(default_factory=list)
    projects: list[ProjectEntry] = Field(default_factory=list)
    certifications: list[CertificationEntry] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    contact: ContactInfo = Field(default_factory=ContactInfo)
    years_of_experience: str = ""
    parsing_confidence: float = 0.0
    raw_text_preview: str = ""


class ParsedCertificate(BaseModel):
    """Structured certificate data"""
    name: str = ""
    issuer: str = ""
    issue_date: str = ""
    expiry_date: str = ""
    credential_id: str = ""
    holder_name: str = ""
    verification_url: str = ""
    parsing_confidence: float = 0.0


class ProfileUpdateProposal(BaseModel):
    """Proposed profile update for user confirmation"""
    field: str
    current_value: str
    proposed_value: str
    source: str  # "resume", "certificate", etc.
    confidence: float


# =============================================================================
# Document Parser Service
# =============================================================================

class DocumentParser:
    """Parses uploaded documents into structured data using AI."""

    RESUME_PARSE_PROMPT = """You are a resume parser. Extract structured information from the following resume text.

Return a JSON object with these fields:
- name: Full name of the candidate
- summary: Professional summary/objective (1-2 sentences)
- skills: Array of technical and soft skills (extract all mentioned skills)
- experience: Array of work experiences, each with:
  - company: Company name
  - role: Job title
  - duration: Duration string (e.g., "2 years", "Jan 2020 - Present")
  - start_date: Start date if available
  - end_date: End date if available, or "Present"
  - description: Brief description of responsibilities
  - technologies: Technologies/tools used in this role
- education: Array of education entries, each with:
  - institution: School/university name
  - degree: Degree type (B.Tech, MBA, etc.)
  - field: Field of study
  - year: Graduation year
- projects: Array of notable projects, each with:
  - name: Project name
  - description: Brief description
  - technologies: Technologies used
  - url: Project URL if mentioned
- certifications: Array of certifications, each with:
  - name: Certification name
  - issuer: Issuing organization
  - date: Date obtained
  - credential_id: Credential ID if mentioned
- languages: Array of spoken languages
- contact: Object with:
  - email: Email address
  - phone: Phone number
  - linkedin: LinkedIn URL
  - github: GitHub URL
  - portfolio: Portfolio URL
  - location: Location/city
- years_of_experience: Total years of experience as a string (e.g., "5 years")

Be thorough but accurate. Only include information that is clearly stated in the resume.
If information is not available, use empty strings or empty arrays.

Resume text:
{resume_text}

Return ONLY the JSON object, no additional text."""

    CERTIFICATE_PARSE_PROMPT = """You are a certificate parser. Extract structured information from the following certificate text.

Return a JSON object with these fields:
- name: Name of the certification/credential
- issuer: Issuing organization
- issue_date: Date issued
- expiry_date: Expiration date if applicable
- credential_id: Credential/certificate ID
- holder_name: Name of the certificate holder
- verification_url: URL to verify the certificate if mentioned

Certificate text:
{certificate_text}

Return ONLY the JSON object, no additional text."""

    async def parse_resume(self, attachment: ChatAttachment) -> ParsedResume:
        """Parse resume attachment into structured data."""
        try:
            # Get extracted text from attachment
            text = attachment.extracted_text or ""
            if not text or len(text.strip()) < 50:
                return ParsedResume(
                    parsing_confidence=0.0,
                    raw_text_preview="[No text extracted from document]"
                )

            # Use AI to parse
            prompt = self.RESUME_PARSE_PROMPT.format(resume_text=text[:15000])

            result = await ai_provider_manager.generate_json(
                prompt,
                purpose="resume_parser",
                timeout_seconds=30,
            )

            if not result or not result.data:
                return ParsedResume(
                    parsing_confidence=0.3,
                    raw_text_preview=text[:500]
                )

            data = result.data

            # Build structured result
            parsed = ParsedResume(
                name=data.get("name", ""),
                summary=data.get("summary", ""),
                skills=data.get("skills", []),
                years_of_experience=data.get("years_of_experience", ""),
                languages=data.get("languages", []),
                parsing_confidence=0.85,
                raw_text_preview=text[:500],
            )

            # Parse experience
            for exp in data.get("experience", []):
                parsed.experience.append(ExperienceEntry(
                    company=exp.get("company", ""),
                    role=exp.get("role", ""),
                    duration=exp.get("duration", ""),
                    start_date=exp.get("start_date", ""),
                    end_date=exp.get("end_date", ""),
                    description=exp.get("description", ""),
                    technologies=exp.get("technologies", []),
                ))

            # Parse education
            for edu in data.get("education", []):
                parsed.education.append(EducationEntry(
                    institution=edu.get("institution", ""),
                    degree=edu.get("degree", ""),
                    field=edu.get("field", ""),
                    year=edu.get("year", ""),
                    graduation_date=edu.get("graduation_date", ""),
                    gpa=edu.get("gpa", ""),
                ))

            # Parse projects
            for proj in data.get("projects", []):
                parsed.projects.append(ProjectEntry(
                    name=proj.get("name", ""),
                    description=proj.get("description", ""),
                    technologies=proj.get("technologies", []),
                    url=proj.get("url", ""),
                    role=proj.get("role", ""),
                ))

            # Parse certifications
            for cert in data.get("certifications", []):
                parsed.certifications.append(CertificationEntry(
                    name=cert.get("name", ""),
                    issuer=cert.get("issuer", ""),
                    date=cert.get("date", ""),
                    credential_id=cert.get("credential_id", ""),
                ))

            # Parse contact
            contact_data = data.get("contact", {})
            parsed.contact = ContactInfo(
                email=contact_data.get("email", ""),
                phone=contact_data.get("phone", ""),
                linkedin=contact_data.get("linkedin", ""),
                github=contact_data.get("github", ""),
                portfolio=contact_data.get("portfolio", ""),
                location=contact_data.get("location", ""),
            )

            logger.info("Resume parsed successfully: %d skills, %d experiences",
                       len(parsed.skills), len(parsed.experience))
            return parsed

        except Exception as exc:
            logger.error("Resume parsing failed: %s", exc, exc_info=True)
            return ParsedResume(
                parsing_confidence=0.0,
                raw_text_preview=attachment.extracted_text[:500] if attachment.extracted_text else ""
            )

    async def parse_certificate(self, attachment: ChatAttachment) -> ParsedCertificate:
        """Parse certificate attachment into structured data."""
        try:
            text = attachment.extracted_text or ""
            if not text or len(text.strip()) < 20:
                return ParsedCertificate(parsing_confidence=0.0)

            prompt = self.CERTIFICATE_PARSE_PROMPT.format(certificate_text=text[:5000])

            result = await ai_provider_manager.generate_json(
                prompt,
                purpose="certificate_parser",
                timeout_seconds=20,
            )

            if not result or not result.data:
                return ParsedCertificate(parsing_confidence=0.3)

            data = result.data
            return ParsedCertificate(
                name=data.get("name", ""),
                issuer=data.get("issuer", ""),
                issue_date=data.get("issue_date", ""),
                expiry_date=data.get("expiry_date", ""),
                credential_id=data.get("credential_id", ""),
                holder_name=data.get("holder_name", ""),
                verification_url=data.get("verification_url", ""),
                parsing_confidence=0.8,
            )

        except Exception as exc:
            logger.error("Certificate parsing failed: %s", exc, exc_info=True)
            return ParsedCertificate(parsing_confidence=0.0)

    def propose_profile_updates(
        self, parsed_data: ParsedResume, current_profile: Profile | None
    ) -> list[ProfileUpdateProposal]:
        """Compare parsed data with existing profile and propose updates.

        Returns list of proposed updates for user confirmation.
        """
        proposals: list[ProfileUpdateProposal] = []

        if not current_profile:
            return proposals

        # Propose skills update
        if parsed_data.skills:
            current_skills = set(
                s.strip().lower() for s in (current_profile.skills or "").split(",") if s.strip()
            )
            new_skills = [s for s in parsed_data.skills if s.lower() not in current_skills]

            if new_skills:
                merged_skills = list(current_skills) + new_skills
                proposals.append(ProfileUpdateProposal(
                    field="skills",
                    current_value=current_profile.skills or "",
                    proposed_value=", ".join(merged_skills),
                    source="resume",
                    confidence=parsed_data.parsing_confidence,
                ))

        # Propose education update
        if parsed_data.education:
            latest_edu = parsed_data.education[0]  # Assume first is most recent
            education_str = f"{latest_edu.degree} in {latest_edu.field} from {latest_edu.institution}".strip()
            education_str = education_str.replace(" in  from ", " from ").replace(" in  ", " ").strip()

            if education_str and education_str != (current_profile.education or ""):
                proposals.append(ProfileUpdateProposal(
                    field="education",
                    current_value=current_profile.education or "",
                    proposed_value=education_str,
                    source="resume",
                    confidence=parsed_data.parsing_confidence,
                ))

        # Propose role/experience update
        if parsed_data.experience:
            latest_exp = parsed_data.experience[0]  # Assume first is most recent
            role_str = f"{latest_exp.role} at {latest_exp.company}".strip()

            if role_str and role_str != (current_profile.role or ""):
                proposals.append(ProfileUpdateProposal(
                    field="role",
                    current_value=current_profile.role or "",
                    proposed_value=role_str,
                    source="resume",
                    confidence=parsed_data.parsing_confidence,
                ))

        # Propose years of experience
        if parsed_data.years_of_experience and not current_profile.years_of_experience:
            proposals.append(ProfileUpdateProposal(
                field="years_of_experience",
                current_value=current_profile.years_of_experience or "",
                proposed_value=parsed_data.years_of_experience,
                source="resume",
                confidence=parsed_data.parsing_confidence,
            ))

        # Propose location update
        if parsed_data.contact.location and not current_profile.location:
            proposals.append(ProfileUpdateProposal(
                field="location",
                current_value=current_profile.location or "",
                proposed_value=parsed_data.contact.location,
                source="resume",
                confidence=parsed_data.parsing_confidence * 0.9,  # Slightly lower confidence
            ))

        # Propose LinkedIn URL
        if parsed_data.contact.linkedin and not current_profile.linkedin_url:
            proposals.append(ProfileUpdateProposal(
                field="linkedin_url",
                current_value=current_profile.linkedin_url or "",
                proposed_value=parsed_data.contact.linkedin,
                source="resume",
                confidence=parsed_data.parsing_confidence,
            ))

        # Propose GitHub URL
        if parsed_data.contact.github and not current_profile.github_url:
            proposals.append(ProfileUpdateProposal(
                field="github_url",
                current_value=current_profile.github_url or "",
                proposed_value=parsed_data.contact.github,
                source="resume",
                confidence=parsed_data.parsing_confidence,
            ))

        # Propose portfolio URL
        if parsed_data.contact.portfolio and not current_profile.portfolio_url:
            proposals.append(ProfileUpdateProposal(
                field="portfolio_url",
                current_value=current_profile.portfolio_url or "",
                proposed_value=parsed_data.contact.portfolio,
                source="resume",
                confidence=parsed_data.parsing_confidence,
            ))

        # Propose certifications
        if parsed_data.certifications:
            cert_names = [c.name for c in parsed_data.certifications if c.name]
            if cert_names:
                cert_str = ", ".join(cert_names)
                current_certs = current_profile.certifications or ""
                if cert_str != current_certs:
                    merged_certs = f"{current_certs}, {cert_str}".strip(", ") if current_certs else cert_str
                    proposals.append(ProfileUpdateProposal(
                        field="certifications",
                        current_value=current_certs,
                        proposed_value=merged_certs,
                        source="resume",
                        confidence=parsed_data.parsing_confidence,
                    ))

        # Propose projects
        if parsed_data.projects:
            project_names = [p.name for p in parsed_data.projects if p.name]
            if project_names:
                projects_str = ", ".join(project_names[:5])  # Limit to 5
                current_projects = current_profile.projects or ""
                if projects_str != current_projects:
                    proposals.append(ProfileUpdateProposal(
                        field="projects",
                        current_value=current_projects,
                        proposed_value=projects_str if not current_projects else f"{current_projects}, {projects_str}",
                        source="resume",
                        confidence=parsed_data.parsing_confidence * 0.9,
                    ))

        # Propose languages
        if parsed_data.languages:
            langs_str = ", ".join(parsed_data.languages)
            if langs_str and langs_str != (current_profile.languages_spoken or ""):
                proposals.append(ProfileUpdateProposal(
                    field="languages_spoken",
                    current_value=current_profile.languages_spoken or "",
                    proposed_value=langs_str,
                    source="resume",
                    confidence=parsed_data.parsing_confidence,
                ))

        return proposals

    def apply_confirmed_updates(
        self,
        db: Session,
        user: User,
        confirmed_fields: list[str],
        parsed_data: ParsedResume,
    ) -> Profile:
        """Apply only user-confirmed updates to profile.

        Args:
            db: Database session
            user: User to update
            confirmed_fields: List of field names user confirmed to update
            parsed_data: The parsed resume data

        Returns:
            Updated profile
        """
        profile = user.profile
        if not profile:
            return profile

        proposals = self.propose_profile_updates(parsed_data, profile)
        confirmed_proposals = {p.field: p for p in proposals if p.field in confirmed_fields}

        for field, proposal in confirmed_proposals.items():
            if hasattr(profile, field):
                setattr(profile, field, proposal.proposed_value)
                logger.info("Profile updated: field=%s, user=%s", field, user.id)

        db.commit()
        db.refresh(profile)
        return profile


# Singleton instance
document_parser = DocumentParser()
