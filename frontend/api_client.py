import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[1] / ".env")
API_URL = os.getenv("KNOWLEDGEHUB_API_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = httpx.Timeout(120, connect=3)


class ApiError(Exception):
    pass


def role_headers(role):
    setting = f"KNOWLEDGEHUB_CLAIMS_{role.upper()}_KEY"
    key = os.getenv(setting, "").strip()
    if not key:
        raise ApiError(f"Set {setting} in .env and restart Streamlit.")
    return {"X-KnowledgeHub-Key": key}


def check_response(response):
    if response.is_success:
        return
    response.read()
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    if payload.get("status") == "needs_ingestion":
        raise ApiError("The knowledge base is empty. Run document ingestion first.")
    detail = payload.get("detail")
    if isinstance(detail, dict):
        detail = detail.get("message")
    if not detail and payload.get("errors"):
        detail = payload["errors"][0].get("message")
    if not isinstance(detail, str):
        detail = f"The API returned HTTP {response.status_code}."
    raise ApiError(detail)


def request(method, path, role=None, *, body=None, headers=None):
    credentials = role_headers(role) if role else {}
    try:
        response = httpx.request(
            method, f"{API_URL}{path}", json=body,
            headers={**credentials, **(headers or {})}, timeout=TIMEOUT, trust_env=False,
        )
    except httpx.TimeoutException as error:
        raise ApiError("The API took too long to respond. Try again.") from error
    except httpx.RequestError as error:
        raise ApiError("Start the FastAPI backend and try again.") from error
    check_response(response)
    return response.json()


def assessment_events(claim_id, role):
    try:
        with httpx.stream(
            "GET", f"{API_URL}/claims/{claim_id}/assessment-stream",
            headers=role_headers(role), timeout=TIMEOUT, trust_env=False,
        ) as response:
            check_response(response)
            for line in response.iter_lines():
                if line.startswith("data: "):
                    yield json.loads(line[6:])
    except httpx.TimeoutException as error:
        raise ApiError("The assessment took too long to respond. Try again.") from error
    except httpx.RequestError as error:
        raise ApiError("The API connection closed before the assessment finished.") from error
