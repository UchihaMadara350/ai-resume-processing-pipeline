import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv


load_dotenv()


class MicroprixSubmitter:
    """
    Sends our processed result back to Microprix.

    Supported modes:
        none  -> do not send anything
        json  -> send candidate_id + parsed JSON
        excel -> upload candidate_id + generated Excel file
    """

    def __init__(self, client):
        self.client = client
        self.mode = (os.getenv("MICROPRIX_POST_MODE") or "none").lower()

        self.json_field = (
            os.getenv("MICROPRIX_JSON_FIELD")
            or "parsed_data"
        )

    def submit(
        self,
        candidate_id,
        result=None,
        excel_path=None,
    ):
        if self.mode == "none":
            print("POST-BACK: disabled")
            return {
                "submitted": False,
                "mode": "none",
            }

        url = f"{self.client.base_url}/candidates"

        headers = self.client._headers()

        if self.mode == "json":
            payload = {
                "candidate_id": candidate_id,
                self.json_field: result,
            }

            response = requests.post(
                url,
                headers={
                    **headers,
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=30,
            )

            response.raise_for_status()

            return {
                "submitted": True,
                "mode": "json",
                "status_code": response.status_code,
                "response": self._safe_json(response),
            }

        if self.mode == "excel":
            if not excel_path:
                raise ValueError(
                    "Excel POST mode requires excel_path."
                )

            excel_path = Path(excel_path)

            with excel_path.open("rb") as file:
                response = requests.post(
                    url,
                    headers=headers,
                    data={
                        "candidate_id": str(candidate_id),
                    },
                    files={
                        "document": (
                            excel_path.name,
                            file,
                            (
                                "application/"
                                "vnd.openxmlformats-officedocument"
                                ".spreadsheetml.sheet"
                            ),
                        )
                    },
                    timeout=30,
                )

            response.raise_for_status()

            return {
                "submitted": True,
                "mode": "excel",
                "status_code": response.status_code,
                "response": self._safe_json(response),
            }

        raise ValueError(
            "MICROPRIX_POST_MODE must be "
            "'none', 'json', or 'excel'."
        )

    @staticmethod
    def _safe_json(response):
        try:
            return response.json()
        except (ValueError, json.JSONDecodeError):
            return {
                "text": response.text[:500]
            }
