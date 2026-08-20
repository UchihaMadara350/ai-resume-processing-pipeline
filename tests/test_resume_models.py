import json
import time

from pdf_extractor import extract_text_from_pdf
from ai_extractor import build_resume_prompt
from config import client


PDF_PATH = "input_resumes/Preetinder_Singh_Resume_8_26.pdf"

MODELS = [
    "nvidia/nemotron-3-nano-30b-a3b:free",
    "nvidia/nemotron-nano-9b-v2:free",
]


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
            timeout=60.0,
        )

        elapsed = time.perf_counter() - start
        content = response.choices[0].message.content

        print("Time:", round(elapsed, 2), "seconds")
        print("Finish reason:", response.choices[0].finish_reason)
        print("Content received:", content is not None)

        if content:
            data = json.loads(content)

            personal = data.get("personal_information", {})

            print("Name:", personal.get("name"))
            print("Title:", personal.get("professional_title"))
            print("Skills:", len(data.get("skills", [])))
            print("Experience:", len(data.get("experience", [])))
            print("Education:", len(data.get("education", [])))
            print("Projects:", len(data.get("projects", [])))

    except Exception as error:
        elapsed = time.perf_counter() - start

        print("FAILED")
        print("Time:", round(elapsed, 2), "seconds")
        print("Error:", error)
