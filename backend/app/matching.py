"""Deterministic eligibility, relative scoring, and grounded reasons."""

from backend.app.schemas import ProfileInput

SKILL_ALIASES = {
    "postgres": "postgresql",
    "nodejs": "node.js",
    "node js": "node.js",
    "golang": "go",
}
CITY_ALIASES = {"bangalore": "bengaluru", "gurgaon": "gurugram"}


def normalize_skill(value: str) -> str:
    text = " ".join(value.casefold().split())
    return SKILL_ALIASES.get(text, text)


def normalize_location(value: str) -> str:
    text = " ".join(value.casefold().split())
    return CITY_ALIASES.get(text, text)


def check(field: str, status: str, reason: str) -> dict:
    return {"field": field, "status": status, "reason": reason}


def eligibility(job, profile: ProfileInput) -> dict:
    checks: list[dict] = []
    countries = job.eligible_countries
    if countries is None:
        checks.append(
            check("eligible_countries", "unknown", "Eligible countries are not stated.")
        )
    elif profile.country_code in {str(code).upper() for code in countries}:
        checks.append(
            check(
                "eligible_countries",
                "compatible",
                f"The listing includes {profile.country_code} in eligible countries.",
            )
        )
    else:
        checks.append(
            check(
                "eligible_countries",
                "incompatible",
                f"The listing does not include {profile.country_code} in eligible countries.",
            )
        )

    years = job.graduation_years
    if years is None:
        checks.append(
            check(
                "graduation_years",
                "unknown",
                "Graduation-year restrictions are not stated.",
            )
        )
    elif profile.graduation_year is None:
        checks.append(
            check(
                "graduation_years",
                "unknown",
                "Your graduation year is not in your profile.",
            )
        )
    elif profile.graduation_year in years:
        checks.append(
            check(
                "graduation_years",
                "compatible",
                f"Your {profile.graduation_year} graduation year is listed as eligible.",
            )
        )
    else:
        checks.append(
            check(
                "graduation_years",
                "incompatible",
                f"The listing accepts graduation years {', '.join(str(year) for year in years)}, not {profile.graduation_year}.",
            )
        )

    hard = profile.hard_constraints
    if hard.duration and profile.max_duration_months is not None:
        months = job.duration_months
        if months is None:
            checks.append(
                check(
                    "duration_months", "unknown", "Internship duration is not stated."
                )
            )
        elif months <= profile.max_duration_months:
            checks.append(
                check(
                    "duration_months",
                    "compatible",
                    f"{months}-month duration is within your {profile.max_duration_months}-month maximum.",
                )
            )
        else:
            checks.append(
                check(
                    "duration_months",
                    "incompatible",
                    f"{months}-month duration exceeds your {profile.max_duration_months}-month maximum.",
                )
            )

    if hard.stipend and profile.min_stipend_monthly_inr is not None:
        stipend = job.stipend_monthly_inr
        if stipend is None:
            checks.append(
                check(
                    "stipend_monthly_inr", "unknown", "Monthly stipend is not stated."
                )
            )
        elif stipend >= profile.min_stipend_monthly_inr:
            checks.append(
                check(
                    "stipend_monthly_inr",
                    "compatible",
                    "Stated monthly stipend meets your minimum.",
                )
            )
        else:
            checks.append(
                check(
                    "stipend_monthly_inr",
                    "incompatible",
                    "Stated monthly stipend is below your minimum.",
                )
            )

    if hard.work_mode and profile.preferred_work_modes:
        if job.work_mode == "unknown":
            checks.append(check("work_mode", "unknown", "Work mode is not stated."))
        elif job.work_mode in profile.preferred_work_modes:
            checks.append(
                check(
                    "work_mode",
                    "compatible",
                    f"{job.work_mode.capitalize()} matches your work-mode requirement.",
                )
            )
        else:
            checks.append(
                check(
                    "work_mode",
                    "incompatible",
                    f"{job.work_mode.capitalize()} does not match your required work modes.",
                )
            )

    if hard.location and profile.preferred_locations:
        locations = {normalize_location(x) for x in profile.preferred_locations}
        job_location = normalize_location(job.location)
        if job_location in locations:
            checks.append(
                check(
                    "location",
                    "compatible",
                    f"{job.location} matches your location requirement.",
                )
            )
        elif job.work_mode == "remote" or job_location in {"remote", "unknown", ""}:
            # A remote flag alone does not prove that a named city is supported.
            checks.append(
                check(
                    "location",
                    "unknown",
                    "The listing does not confirm your required location.",
                )
            )
        else:
            checks.append(
                check(
                    "location",
                    "incompatible",
                    f"{job.location} does not match your required locations.",
                )
            )

    if job.status in {"stale", "unknown"}:
        checks.append(
            check("status", "unknown", "This listing has not been confirmed active.")
        )

    states = {item["status"] for item in checks}
    status = (
        "incompatible"
        if "incompatible" in states
        else "unknown" if "unknown" in states else "compatible"
    )
    return {"status": status, "checks": checks}


def score_components(
    job, profile: ProfileInput, retrieval_relative: float, retrieval_component="keyword"
) -> dict:
    job_skills = {normalize_skill(x) for x in job.skills}
    user_skills = {normalize_skill(x) for x in profile.skills}
    skill_fraction = (
        len(job_skills & user_skills) / len(job_skills) if job_skills else 0.0
    )
    locations = {normalize_location(x) for x in profile.preferred_locations}
    components = {
        retrieval_component: 30.0 * retrieval_relative,
        "skills": 25.0 * skill_fraction,
        "role": 15.0 if job.role in profile.preferred_roles else 0.0,
        "location": 10.0 if normalize_location(job.location) in locations else 0.0,
        "work_mode": 10.0 if job.work_mode in profile.preferred_work_modes else 0.0,
        "duration": (
            5.0
            if profile.max_duration_months is not None
            and job.duration_months is not None
            and job.duration_months <= profile.max_duration_months
            else 0.0
        ),
        "stipend": (
            5.0
            if profile.min_stipend_monthly_inr is not None
            and job.stipend_monthly_inr is not None
            and job.stipend_monthly_inr >= profile.min_stipend_monthly_inr
            else 0.0
        ),
    }
    return {key: round(value, 2) for key, value in components.items()}


def explanations(job, profile: ProfileInput, eligibility_result: dict) -> list[dict]:
    reasons: list[dict] = []

    def add(kind: str, text: str, field: str):
        reasons.append({"kind": kind, "text": text, "evidence_field": field})

    user_skills = {normalize_skill(skill) for skill in profile.skills}
    matched = [skill for skill in job.skills if normalize_skill(skill) in user_skills]
    if matched:
        add(
            "match",
            f"Listing mentions {', '.join(matched)} from your profile.",
            "skills",
        )
    if profile.preferred_roles:
        if job.role in profile.preferred_roles:
            add("match", f"{job.role.capitalize()} matches a preferred role.", "role")
        else:
            add(
                "gap",
                f"This is a {job.role} role, outside your preferred roles.",
                "role",
            )
    locations = {normalize_location(x) for x in profile.preferred_locations}
    if locations:
        if normalize_location(job.location) in locations:
            add("match", f"{job.location} matches a preferred location.", "location")
        elif job.work_mode == "remote" or normalize_location(job.location) in {
            "remote",
            "unknown",
            "",
        }:
            add(
                "unknown",
                f"This remote listing does not confirm your {'required' if profile.hard_constraints.location else 'preferred'} city.",
                "location",
            )
        else:
            add(
                "gap",
                f"{job.location} is outside your preferred locations.",
                "location",
            )
    if profile.preferred_work_modes:
        if job.work_mode in profile.preferred_work_modes:
            add(
                "match",
                f"{job.work_mode.capitalize()} matches a preferred work mode.",
                "work_mode",
            )
        elif job.work_mode == "unknown":
            add("unknown", "Work mode is not stated.", "work_mode")
        else:
            add(
                "gap",
                f"{job.work_mode.capitalize()} is outside your preferred work modes.",
                "work_mode",
            )
    if profile.skills:
        unlisted = [
            skill for skill in job.skills if normalize_skill(skill) not in user_skills
        ]
        if unlisted:
            add(
                "gap",
                f"Listing mentions {', '.join(unlisted[:3])}; these are not listed in your profile.",
                "skills",
            )
    if profile.max_duration_months is not None:
        if job.duration_months is None:
            add("unknown", "Duration is not stated in the listing.", "duration_months")
        elif job.duration_months <= profile.max_duration_months:
            add(
                "match",
                f"{job.duration_months}-month duration is within your preferred maximum.",
                "duration_months",
            )
        else:
            add(
                "gap",
                f"{job.duration_months}-month duration exceeds your preferred maximum.",
                "duration_months",
            )
    if profile.min_stipend_monthly_inr is not None:
        if job.stipend_monthly_inr is None:
            add(
                "unknown",
                "Monthly stipend is not stated in the listing.",
                "stipend_monthly_inr",
            )
        elif job.stipend_monthly_inr >= profile.min_stipend_monthly_inr:
            add(
                "match",
                "Stated monthly stipend meets your preferred minimum.",
                "stipend_monthly_inr",
            )
        else:
            add(
                "gap",
                "Stated monthly stipend is below your preferred minimum.",
                "stipend_monthly_inr",
            )
    unknown_fields = {
        reason["evidence_field"] for reason in reasons if reason["kind"] == "unknown"
    }
    for item in eligibility_result["checks"]:
        if (
            item["status"] == "unknown"
            and item["field"] not in unknown_fields
            and item["field"]
            not in {
                "duration_months",
                "stipend_monthly_inr",
            }
        ):
            add("unknown", item["reason"], item["field"])
    return reasons


def match_job(
    job,
    profile: ProfileInput,
    retrieval_relative: float,
    saved: bool,
    eligibility_result: dict | None = None,
    retrieval_component: str = "keyword",
) -> dict:
    eligibility_result = eligibility_result or eligibility(job, profile)
    components = score_components(
        job, profile, retrieval_relative, retrieval_component=retrieval_component
    )
    return {
        "eligibility": eligibility_result,
        "ranking": {
            "score": round(sum(components.values()), 2),
            "components": components,
        },
        "reasons": explanations(job, profile, eligibility_result),
        "saved": saved,
    }
