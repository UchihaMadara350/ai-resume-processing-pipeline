from pathlib import Path

from pdf_extractor import extract_text_from_pdf
from ai_extractor import extract_resume_data
from excel_exporter import export_resume_to_excel
from json_exporter import export_resume_to_json


INPUT_DIR = Path("input_resumes")
OUTPUT_DIR = Path("output")


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    pdf_files = list(INPUT_DIR.glob("*.pdf"))

    if not pdf_files:
        print("No PDF files found in input_resumes/")
        return

    for pdf_path in pdf_files:
        print(f"\nProcessing: {pdf_path.name}")

        try:
            try:
                text = extract_text_from_pdf(pdf_path)
            except Exception as error:
                print(f"Skipped: PDF could not be read: {error}")
                continue

            if not text.strip():
                print("Skipped: no extractable text found")
                continue

            print("Sending resume to AI...")

            data = extract_resume_data(text)

            excel_path = OUTPUT_DIR / f"{pdf_path.stem}.xlsx"
            json_path = OUTPUT_DIR / f"{pdf_path.stem}.json"

            export_resume_to_excel(data, excel_path)
            export_resume_to_json(data, json_path)

            print(f"Excel: {excel_path}")
            print(f"JSON:  {json_path}")
            print("Done!")

        except Exception as error:
            print(f"Failed: {error}")


if __name__ == "__main__":
    main()
