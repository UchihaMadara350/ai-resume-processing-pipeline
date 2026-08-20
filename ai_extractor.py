import json

from config import client, MODEL


def ask_ai(prompt):
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        response_format={"type": "json_object"},
    )

    return response.choices[0].message.content


def build_resume_prompt(resume_text):
    return f"""
You are a resume information extraction system.

Extract only information that is explicitly present in the resume.

Rules:
- Never invent, guess, or assume missing information.
- Missing single values must be null.
- Missing lists must be [].
- Treat the supplied text as one complete resume.
- Combine information correctly across multiple pages.
- Keep separate jobs, education records, and projects.
- Preserve dates as written whenever possible.
- Do not calculate years of experience.
- Do not invent skills, technologies, institutions, grades,
  certifications, languages, hobbies, achievements, or awards.
- Skills explicitly listed in a skills section belong in "skills".
- Technologies mentioned elsewhere may go in "additional_technologies".
- Preserve skill categories when the resume provides them.
- Do not include explanations outside the JSON.
- Return valid JSON only.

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

RESUME:

{resume_text}
"""


def extract_resume_data(resume_text):
    prompt = build_resume_prompt(resume_text)

    result = ask_ai(prompt)

    return json.loads(result)
