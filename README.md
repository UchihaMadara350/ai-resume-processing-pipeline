# AI Resume Parser — Extract Resume PDFs to Excel & JSON with LLMs

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

AI-powered resume parsing pipeline: drop in resume PDFs, get structured
candidate data out as Excel and JSON.

## What it does

- Extracts text from resume PDFs (PyMuPDF) and DOCX files
- Sends the text to an AI model to pull out structured fields
  (name, contact, skills, experience, education)
- Validates the extracted data before export
- Exports one Excel workbook and one JSON file per resume
- Multi-provider model routing with fallbacks (OpenRouter, Gemini,
  Groq, Mistral, NVIDIA, SambaNova) — bring your own API keys
- Optional FastAPI service (`api.py`) for submitting resumes over HTTP
- File-safety checks on incoming documents (security scanner /
  ClamAV integration)

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env   # add your own API keys
```

## Run

Put resume PDFs in `input_resumes/`, then:

```bash
python main.py
```

Results land in `output/` as `.xlsx` and `.json` files.

## Author

Built by [Rishi Bapna](https://my-portfolio-nine-eta-65.vercel.app).

---

⭐ **Star this repo if it helped you** — it helps others find free, private, no-signup tools.

## License

MIT © 2026 Rishi Bapna — see [LICENSE](LICENSE).
