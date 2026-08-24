REQUIRED_TOP_LEVEL_FIELDS = {
    "personal_information",
    "summary",
    "skills",
    "additional_technologies",
    "experience",
    "education",
    "projects",
    "certifications",
    "languages",
    "hobbies_and_interests",
    "achievements",
    "awards",
    "volunteering",
    "professional_memberships",
    "publications",
    "additional_information",
}


def validate_resume_result(data):
    if not isinstance(data, dict):
        raise ValueError("AI result must be a JSON object.")

    missing = REQUIRED_TOP_LEVEL_FIELDS - set(data.keys())

    if missing:
        raise ValueError(
            "AI result is missing required fields: "
            + ", ".join(sorted(missing))
        )

    if not isinstance(data["personal_information"], dict):
        raise ValueError(
            "personal_information must be an object."
        )

    for field in (
        "skills",
        "additional_technologies",
        "experience",
        "education",
        "projects",
        "certifications",
        "languages",
        "hobbies_and_interests",
        "achievements",
        "awards",
        "volunteering",
        "professional_memberships",
        "publications",
        "additional_information",
    ):
        if not isinstance(data[field], list):
            raise ValueError(
                f"{field} must be a list."
            )

    return True
