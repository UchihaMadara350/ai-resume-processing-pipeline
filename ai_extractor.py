import json

from config import client, MODEL, gemini_client, GEMINI_MODEL
from model_router import AIRouter, ProviderState


def ask_gemini(prompt):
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


def ask_openrouter(prompt):
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt,
            }
        ],
        response_format={"type": "json_object"},
        max_tokens=7000,
        timeout=30.0,
    )

    content = response.choices[0].message.content

    if not content:
        raise ValueError("OpenRouter returned no content")

    return content


AI_ROUTER = AIRouter(
    providers=[
        ProviderState(
            name=f"Gemini ({GEMINI_MODEL})",
            call=ask_gemini,
            priority=10,
        ),
        ProviderState(
            name=f"OpenRouter ({MODEL})",
            call=ask_openrouter,
            priority=20,
        ),
    ]
)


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

    result = AI_ROUTER.generate(prompt)

    try:
        data = json.loads(result)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"AI returned invalid JSON: {error}"
        )

    return data
