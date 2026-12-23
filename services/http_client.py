"""Bounded retries for read-only API calls. Never log requests or payloads."""
import logging
import threading
import time
from email.utils import parsedate_to_datetime

import requests

from services import settings

log = logging.getLogger("biosearch.http")
_lock = threading.Lock()
_next = {}
RETRYABLE = {408, 429, 500, 502, 503, 504}


class ServiceError(RuntimeError):
    """A safe message for the user."""


def _pace(service):
    # Process-local budget. Leave room for a separate worker on the same Mac.
    with _lock:
        delay = _next.get(service, 0) - time.monotonic()
        if delay > 30:
            raise ServiceError(f"{service} requested a longer pause. Please try later.")
        if delay > 0:
            time.sleep(delay)
        _next[service] = time.monotonic() + (0.7 if service == "PubMed" else 0.2)


def _retry_after(value):
    if not value:
        return 0
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        try:
            return max(0, parsedate_to_datetime(value).timestamp() - time.time())
        except (TypeError, ValueError, OverflowError, OSError):
            return 0


def request(service, send, url, **kwargs):
    for attempt in range(1, settings.ATTEMPTS + 1):
        _pace(service)
        wait = 0
        try:
            response = send(url, timeout=(5, settings.TIMEOUT), allow_redirects=False, **kwargs)
            if response.status_code in RETRYABLE:
                reason = response.status_code
                wait = _retry_after(response.headers.get("Retry-After"))
            else:
                if response.is_redirect is True:
                    raise ServiceError(f"{service} returned an unexpected redirect.")
                response.raise_for_status()
                return response
        except requests.exceptions.SSLError:
            raise ServiceError(f"{service} connection verification failed.") from None
        except (requests.Timeout, requests.ConnectionError) as error:
            reason = type(error).__name__
        except requests.RequestException as error:
            log.warning("%s rejected request: %s", service, type(error).__name__)
            raise ServiceError(f"{service} request failed. Check the query and settings.") from None

        log.warning("%s attempt %d/%d: %s", service, attempt, settings.ATTEMPTS, reason)
        if wait:
            with _lock:
                _next[service] = max(_next[service], time.monotonic() + min(wait, 86400))
        if wait > 30 or attempt == settings.ATTEMPTS:
            raise ServiceError(f"{service} temporarily unavailable. Please try again later.")
        time.sleep(max(2 ** (attempt - 1), wait))
