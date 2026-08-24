from pathlib import Path

from docx import Document

from pdf_extractor import extract_text_from_pdf


def extract_text_from_docx(docx_path):
    document = Document(docx_path)

    parts = []

    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            parts.append(paragraph.text)

    for table in document.tables:
        for row in table.rows:
            values = []

            for cell in row.cells:
                text = cell.text.strip()

                if text:
                    values.append(text)

            if values:
                parts.append(" | ".join(values))

    return "\n".join(parts)


def extract_text(file_path, file_type):
    path = Path(file_path)

    if file_type == "pdf":
        return extract_text_from_pdf(path)

    if file_type == "docx":
        return extract_text_from_docx(path)

    raise ValueError(
        f"Unsupported document type: {file_type}"
    )
