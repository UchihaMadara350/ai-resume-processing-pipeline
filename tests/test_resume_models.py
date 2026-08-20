import json
import re
import time
from pathlib import Path

from pdf_extractor import extract_text_from_pdf
from ai_extractor import build_resume_prompt
from config import client


PDF_PATH = "input_resumes/Preetinder_Singh_Resume_8_26.pdf"

MODELS = [
    "nvidia/nemotron-3-super-120b-a12b:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "liquid/lfm-2.5-2.6b:free",
    "dots-studio/dots-3-note-preview:free",
]

OUTPUT_DIR = Path("data")
OUTPUT_DIR.mkdir(exist_ok=True)


def safe_filename(model):
    return re.sub(r"[^a-zA-Z0-9_-]", "_", model)


resume_text = extract_text_from_pdf(PDF_PATH)
prompt = build_resume_prompt(resume_text)


for model in MODELS:
    print("\n" + "=" * 70)
    print("TESTING:", model)
    print("=" * 70)

    start = time.perf_counter()

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            response_format={"type": "json_object"},
            max_tokens=4000,
            timeout=30.0,
        )

        elapsed = time.perf_counter() - start
        content = response.choices[0].message.content

        print("Time:", round(elapsed, 2), "seconds")
        print("Finish reason:", response.choices[0].finish_reason)
        print("Content received:", content is not None)

        if not content:
            print("REJECT: No content")
            continue

        try:
            data = json.loads(content)
        except json.JSONDecodeError as error:
            print("REJECT: Invalid JSON")
            print("Error:", error)
            continue

        output_file = OUTPUT_DIR / f"benchmark_{safe_filename(model)}.json"

        output_file.write_text(
            json.dumps(data, indent=4),
            encoding="utf-8",
        )

        personal = data.get("personal_information", {})

        name = personal.get("name")
        title = personal.get("professional_title")
        skills = len(data.get("skills", []))
        experience = len(data.get("experience", []))
        education = len(data.get("education", []))
        projects = len(data.get("projects", []))

        print("Valid JSON: Yes")
        print("Name:", name)
        print("Title:", title)
        print("Skills:", skills)
        print("Experience:", experience)
        print("Education:", education)
        print("Projects:", projects)
        print("Saved:", output_file)

    except Exception as error:
        elapsed = time.perf_counter() - start

        print("REJECT")
        print("Time:", round(elapsed, 2), "seconds")
        print("Error:", error)
