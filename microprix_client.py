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
        self.client_id = os.getenv("MICROPRIX_CLIENT_ID")
        self.client_secret = os.getenv("MICROPRIX_CLIENT_SECRET")

        self.token = None
        self.token_type = "Bearer"

        required = {
            "MICROPRIX_EMAIL": self.email,
            "MICROPRIX_PASSWORD": self.password,
            "MICROPRIX_CLIENT_ID": self.client_id,
            "MICROPRIX_CLIENT_SECRET": self.client_secret,
        }

        missing = [key for key, value in required.items() if not value]

        if missing:
            raise ValueError(
                "Missing Microprix environment variables: "
                + ", ".join(missing)
            )

    def login(self):
        response = requests.post(
            f"{self.base_url}/login",
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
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

        return True

    def list_candidates(self):
        if not self.token:
            self.login()

        response = requests.get(
            f"{self.base_url}/candidates",
            headers={
                "Accept": "application/json",
                "Authorization": f"{self.token_type} {self.token}",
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

        return candidates
