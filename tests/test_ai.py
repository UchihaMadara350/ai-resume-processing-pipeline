from pdf_extractor import extract_text_from_pdf
from ai_extractor import extract_resume_data


pdf_path = "input_resumes/Preetinder_Singh_Resume_8_26.pdf"

print("Reading PDF...")
resume_text = extract_text_from_pdf(pdf_path)

print("Sending resume to AI...")
data = extract_resume_data(resume_text)

print("\nAI extraction successful!")
print("Name:", data["personal_information"]["name"])
print("Title:", data["personal_information"]["professional_title"])
print("Skills:", len(data["skills"]))
print("Experience records:", len(data["experience"]))
print("Education records:", len(data["education"]))
print("Projects:", len(data["projects"]))
