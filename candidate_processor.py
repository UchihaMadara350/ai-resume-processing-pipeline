import json

from document_processor import process_document


def process_candidates(input_file):
    with open(input_file, "r", encoding="utf-8") as file:
        payload = json.load(file)

    candidates = payload.get("candidates", [])

    results = []

    for candidate in candidates:
        candidate_id = candidate.get("candidate_id")
        document_url = candidate.get("document_url")

        if not document_url:
            results.append({
                "candidate_id": candidate_id,
                "success": False,
                "error": "No document URL provided.",
            })
            continue

        try:
            result = process_document(document_url)

            results.append({
                "candidate_id": candidate_id,
                "success": True,
                "result": result,
            })

        except Exception as error:
            results.append({
                "candidate_id": candidate_id,
                "success": False,
                "error": str(error),
            })

    return results
