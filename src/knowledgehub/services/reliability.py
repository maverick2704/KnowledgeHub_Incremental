from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from time import sleep

import httpx
import httpx2
from google.genai import types
from google.genai.errors import APIError


MAX_RETRIES = 2
GEMINI_TIMEOUT_MS = 15000
DATABASE_TIMEOUT_SECONDS = 5
TRANSIENT_CODES = {408, 429, 500, 502, 503, 504}
TRANSIENT_ERRORS = (
    TimeoutError, httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError,
    httpx2.TimeoutException, httpx2.NetworkError, httpx2.RemoteProtocolError, APIError,
)
database_pool = ThreadPoolExecutor(max_workers=4)


class GeminiUnavailable(Exception):
    pass


class DatabaseTimeout(Exception):
    pass


def gemini_http_options():
    return types.HttpOptions(
        timeout=GEMINI_TIMEOUT_MS,
        retry_options=types.HttpRetryOptions(attempts=1),
    )


def call_gemini(operation, **kwargs):
    for attempt in range(MAX_RETRIES + 1):
        try:
            return operation(**kwargs)
        except TRANSIENT_ERRORS as error:
            if isinstance(error, APIError) and error.code not in TRANSIENT_CODES:
                raise
            if attempt == MAX_RETRIES:
                raise GeminiUnavailable("Gemini is temporarily unavailable.") from error
            sleep(0.25 * (2 ** attempt))


def read_database(operation, **kwargs):
    """Limit the caller's wait for a local Chroma read."""
    result = database_pool.submit(operation, **kwargs)
    try:
        return result.result(timeout=DATABASE_TIMEOUT_SECONDS)
    except FutureTimeout as error:
        result.cancel()
        raise DatabaseTimeout("The local knowledge base did not respond in time.") from error
