from pathlib import Path
import tempfile

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import FileResponse

from pdf_extractor import extract_text_from_pdf
from ai_extractor import extract_resume_data
from excel_exporter import export_resume_to_excel
from json_exporter import export_resume_to_json


app = FastAPI(
    title="Resume Parser API",
    version="1.0.0",
)


OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)


@app.get("/")
def root():
    return {
        "service": "Resume Parser API",
        "status": "running",
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/parse-resume")
async def parse_resume(
    file: UploadFile = File(...),
    format: str = "json",
):
    # Validate file type
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported.",
        )

    # Validate output format
    if format not in {"json", "excel"}:
        raise HTTPException(
            status_code=400,
            detail="format must be either 'json' or 'excel'.",
        )

    suffix = Path(file.filename).suffix
    temp_path = None

    try:
        # Save uploaded PDF temporarily
        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=suffix,
        ) as temp_file:
            temp_path = Path(temp_file.name)

            content = await file.read()

            if not content:
                raise HTTPException(
                    status_code=400,
                    detail="Uploaded file is empty.",
                )

            temp_file.write(content)

        # Extract text
        try:
            text = extract_text_from_pdf(temp_path)
        except Exception as error:
            raise HTTPException(
                status_code=422,
                detail=f"Could not read PDF: {error}",
            )

        if not text.strip():
            raise HTTPException(
                status_code=422,
                detail="Could not extract text from PDF.",
            )

        # AI extraction
        try:
            data = extract_resume_data(text)
        except ValueError as error:
            error_message = str(error)

            # Both providers failed / returned invalid data
            raise HTTPException(
                status_code=503,
                detail=f"AI extraction unavailable: {error_message}",
            )

        stem = Path(file.filename).stem

        # JSON response
        if format == "json":
            output_path = OUTPUT_DIR / f"{stem}.json"

            export_resume_to_json(
                data,
                output_path,
            )

            return {
                "success": True,
                "filename": file.filename,
                "format": "json",
                "data": data,
            }

        # Excel response
        output_path = OUTPUT_DIR / f"{stem}.xlsx"

        export_resume_to_excel(
            data,
            output_path,
        )

        return FileResponse(
            path=output_path,
            filename=f"{stem}.xlsx",
            media_type=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            ),
        )

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {error}",
        )

    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)
