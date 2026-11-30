"""
Job Authenticity and Fraud Verification Engine.

Evaluates company identity, application URL, recruiter domain, and fraud indicators.
A score is a prioritization signal, never proof of authenticity.
"""
from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import urlparse

from app.models import Job

PERSONAL_EMAIL_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "yahoo.in",
    "hotmail.com",
    "outlook.com",
    "rediffmail.com",
    "protonmail.com",
}

SUSPICIOUS_URL_SHORTENERS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "goo.gl",
    "rb.gy",
}

FRAUD_PHRASES = [
    ("pay registration fee", "Requests a registration fee"),
    ("registration fee", "Mentions registration fee"),
    ("processing fee", "Mentions processing fee"),
    ("security deposit", "Requests a security deposit"),
    ("send money", "Requests money transfer"),
    ("wire transfer", "Requests wire transfer"),
    ("whatsapp only", "Restricts communication to WhatsApp only"),
    ("telegram only", "Restricts communication to Telegram only"),
    ("guaranteed income", "Promises guaranteed income"),
    ("no experience required earn", "Unrealistic no-experience earning claim"),
    ("send your bank details", "Requests bank details upfront"),
    ("aadhaar", "Requests Aadhaar/ID details in job description"),
    ("pan card", "Requests PAN card details in job description"),
]

TRUSTED_ATS_DOMAINS = (
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "workday.com",
    "myworkdayjobs.com",
    "smartrecruiters.com",
)


class VerificationService:
    """Evidence-backed job verification engine."""

    async def verify_job(self, job: Job) -> dict:
        now = datetime.now(timezone.utc)
        evidence_facts: list[dict] = []
        warning_flags: list[dict] = []
        missing_evidence: list[str] = []

        # Expiration check
        if job.expires_at and job.expires_at < now:
            return {
                "score": 0,
                "status": "EXPIRED",
                "evidence": {"facts": [{"check": "expiry", "detail": "Listing has passed expires_at"}]},
                "warning_flags": [{"type": "expired", "detail": "Job listing is expired"}],
                "missing_evidence": [],
                "verification_method": "rule_based_v1",
            }

        score = 50  # Neutral baseline; evidence raises or lowers score

        # 1. URL & HTTPS checks
        app_url = job.application_url or job.original_url or ""
        if app_url:
            parsed = urlparse(app_url)
            host = parsed.netloc.lower()
            if parsed.scheme == "https":
                score += 15
                evidence_facts.append({"check": "https", "detail": f"Uses HTTPS ({host})"})
            else:
                score -= 20
                warning_flags.append({"type": "insecure_url", "detail": f"Non-HTTPS URL: {app_url}"})

            if any(short in host for short in SUSPICIOUS_URL_SHORTENERS):
                score -= 20
                warning_flags.append({"type": "url_shortener", "detail": f"Uses URL shortener: {host}"})

            if any(ats in host for ats in TRUSTED_ATS_DOMAINS):
                score += 15
                evidence_facts.append({"check": "trusted_ats", "detail": f"Hosted on known ATS domain ({host})"})
        else:
            missing_evidence.append("missing_application_url")

        # 2. Company website & domain consistency
        if job.company_website:
            comp_host = urlparse(job.company_website).netloc.lower().lstrip("www.")
            evidence_facts.append({"check": "company_website", "detail": f"Company website recorded: {comp_host}"})
            if app_url and comp_host and comp_host in urlparse(app_url).netloc.lower():
                score += 15
                evidence_facts.append({"check": "domain_match", "detail": "Application URL matches company domain"})
        else:
            missing_evidence.append("missing_company_website")

        # 3. Recruiter email domain check
        recruiter_info = job.recruiter_info or {}
        recruiter_email = recruiter_info.get("email") if isinstance(recruiter_info, dict) else None
        if recruiter_email and "@" in recruiter_email:
            domain = recruiter_email.split("@", 1)[1].lower()
            if domain in PERSONAL_EMAIL_DOMAINS:
                score -= 15
                warning_flags.append({
                    "type": "personal_email_recruiter",
                    "detail": f"Recruiter uses personal email domain ({domain})",
                })
            else:
                score += 10
                evidence_facts.append({"check": "corporate_recruiter_email", "detail": f"Corporate email domain: {domain}"})
        else:
            missing_evidence.append("missing_recruiter_email")

        # 4. Fraud phrase scan in description
        desc_lower = (job.description or "").lower()
        if not desc_lower:
            missing_evidence.append("missing_description")
        else:
            for phrase, message in FRAUD_PHRASES:
                if phrase in desc_lower:
                    score -= 25
                    warning_flags.append({"type": "fraud_indicator", "detail": message, "matched_phrase": phrase})

        # 5. Salary sanity check (INR annual)
        if job.max_salary and float(job.max_salary) > 50_000_000:
            score -= 15
            warning_flags.append({"type": "unrealistic_salary", "detail": f"Unusually high salary: {job.max_salary}"})

        # Clamp score 0..100
        score = max(0, min(100, score))

        # Status classification
        if any(f["type"] == "fraud_indicator" for f in warning_flags) and score < 40:
            status = "SUSPICIOUS"
        elif score >= 80 and not warning_flags:
            status = "VERIFIED"
        elif score >= 65 and len(warning_flags) == 0:
            status = "LIKELY_LEGITIMATE"
        elif score >= 40:
            status = "NEEDS_REVIEW"
        else:
            status = "SUSPICIOUS"

        return {
            "score": score,
            "status": status,
            "evidence": {
                "facts": evidence_facts,
                "disclaimer": "Verification score is a prioritization signal based on available evidence, not a guarantee of authenticity.",
            },
            "warning_flags": warning_flags,
            "missing_evidence": missing_evidence,
            "verification_method": "rule_based_v1",
        }
