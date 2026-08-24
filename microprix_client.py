import os

import requests
from dotenv import load_dotenv


load_dotenv()


class MicroprixClient:
    def __init__(self):
        self.base_url = (
            os.getenv("MICROPRIX_API_URL")
            or "https://microprixs.com/microapi"
        ).rstrip("/")

        self.email = os.getenv("MICROPRIX_EMAIL")
        self.password = os.getenv("MICROPRIX_PASSWORD")

        self.token = None
        self.token_type = "Bearer"

        if not self.email:
            raise ValueError("MICROPRIX_EMAIL is not set.")

        if not self.password:
            raise ValueError("MICROPRIX_PASSWORD is not set.")

    def login(self):
        response = requests.post(
            f"{self.base_url}/login",
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            json={
                "email": self.email,
                "password": self.password,
            },
            timeout=20,
        )

        response.raise_for_status()

        data = response.json()
        response_data = data.get("data", {})

        if not isinstance(response_data, dict):
            response_data = {}

        token = (
            response_data.get("token")
            or response_data.get("access_token")
            or data.get("token")
            or data.get("access_token")
        )

        if not token:
            raise ValueError("Login succeeded but no bearer token was found.")

        self.token = token
        self.token_type = (
            response_data.get("token_type")
            or data.get("token_type")
            or "Bearer"
        )

    def _headers(self):
        if not self.token:
            self.login()

        return {
            "Accept": "application/json",
            "Authorization": f"{self.token_type} {self.token}",
        }

    def list_candidates_page(self, page=1, per_page=10):
        response = requests.get(
            f"{self.base_url}/candidates",
            headers=self._headers(),
            params={
                "page": page,
                "per_page": min(per_page, 10),
            },
            timeout=20,
        )

        response.raise_for_status()

        payload = response.json()

        if not isinstance(payload, dict):
            raise ValueError("Unexpected candidates response format.")

        candidates = payload.get("data", [])

        if not isinstance(candidates, list):
            raise ValueError("Candidates data is not a list.")

        return payload

    def list_all_candidates(self, per_page=10):
        all_candidates = []
        page = 1

        while True:
            payload = self.list_candidates_page(
                page=page,
                per_page=per_page,
            )

            batch = payload.get("data", [])
            all_candidates.extend(batch)

            # Laravel pagination metadata, when present.
            meta = payload.get("meta", {})
            last_page = meta.get("last_page") if isinstance(meta, dict) else None

            if last_page is not None:
                if page >= int(last_page):
                    break
            elif len(batch) < per_page:
                break
            else:
                page += 1
                continue

            page += 1

        return all_candidates
