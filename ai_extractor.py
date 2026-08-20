import json

from config import client, MODEL, gemini_client, GEMINI_MODEL


def ask_openrouter(prompt):
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        response_format={"type": "json_object"},
        max_tokens=7000,
        timeout=60.0,
    )

    content = response.choices[0].message.content

    if not content:
        raise ValueError("OpenRouter returned no content")

    return content


def ask_gemini(prompt):
    last_error = None

    for attempt in range(2):
        try:
            response = gemini_client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                },
            )

            content = response.text

            if not content:
                raise ValueError("Gemini returned no content")

            return content

        except Exception as error:
            last_error = error

            if attempt == 0:
                print("Gemini temporary failure. Retrying...")
                continue

    raise last_error


def build_resume_prompt(resume_text):
    return f"""
You are a professional resume parser.

Extract ONLY information explicitly present in the resume.

Rules:
- Never invent, guess, or assume information.
- Missing single values must be null.
- Missing lists must be [].
- Keep separate jobs, education records, and projects.
- Preserve dates as written.
- Do not calculate years of experience.
- Do not invent skills or technologies.
- Skills listed in the Skills section belong in skills.
- Preserve skill groupings when provided.
- Do not unnecessarily split phrases into separate skills.
- Keep each project separate.
- Keep each employment record separate.
- Return valid JSON only.
- Do not include explanations outside JSON.

Return exactly this structure:

{{
    "personal_information": {{
        "name": null,
        "professional_title": null,
        "phone": null,
        "email": null,
        "location": null,
        "linkedin": null,
        "github": null,
        "portfolio": null
    }},
    "summary": null,
    "skills": [
        {{
            "name": null,
            "category": null,
            "notes": null
        }}
    ],
    "additional_technologies": [
        {{
            "name": null,
            "context": null,
            "notes": null
        }}
    ],
    "experience": [
        {{
            "job_title": null,
            "company": null,
            "location": null,
            "start_date": null,
            "end_date": null,
            "description": null
        }}
    ],
    "education": [
        {{
            "degree": null,
            "institution": null,
            "location": null,
            "start_date": null,
            "end_date": null,
            "grade": null,
            "field_of_study": null
        }}
    ],
    "projects": [
        {{
            "name": null,
            "url": null,
            "technologies": [],
            "description": null
        }}
    ],
    "certifications": [],
    "languages": [],
    "hobbies_and_interests": [],
    "achievements": [],
    "awards": [],
    "volunteering": [],
    "professional_memberships": [],
    "publications": [],
    "additional_information": []
}}

RESUME TEXT:

{resume_text}
"""


def extract_resume_data(resume_text):
    prompt = build_resume_prompt(resume_text)

    errors = []

    # Provider 1: OpenRouter
    try:
        print(f"Trying OpenRouter: {MODEL}")
        result = ask_openrouter(prompt)

        try:
            data = json.loads(result)
            print("OpenRouter succeeded.")
            return data
        except json.JSONDecodeError as error:
            errors.append(f"OpenRouter invalid JSON: {error}")

    except Exception as error:
        errors.append(f"OpenRouter failed: {error}")

    # Provider 2: Gemini
    try:
        print(f"Trying Gemini: {GEMINI_MODEL}")
        result = ask_gemini(prompt)

        try:
            data = json.loads(result)
            print("Gemini succeeded.")
            return data
        except json.JSONDecodeError as error:
            errors.append(f"Gemini invalid JSON: {error}")

    except Exception as error:
        errors.append(f"Gemini failed: {error}")

    raise ValueError(
        "All AI providers failed.\n" + "\n".join(errors)
    )
