
import hashlib
import hmac
import json
import logging
import time

import httpx

from app.core.config import settings


logger = logging.getLogger(__name__)


def generate_webhook_signature(payload: str) -> str:
    """
    Generate an HMAC-SHA256 signature for webhook security.
    """

    signature = hmac.new(
        settings.WEBHOOK_SECRET.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    return f"sha256={signature}"


def send_webhook(
    webhook_url: str,
    event_data: dict,
    max_retries: int = 3
) -> dict:
    """
    Send a signed webhook with retry and exponential backoff.
    """

    payload = json.dumps(
        event_data,
        separators=(",", ":"),
        sort_keys=True
    )

    signature = generate_webhook_signature(payload)

    headers = {
        "Content-Type": "application/json",
        "X-RelayGrid-Signature": signature,
        "X-RelayGrid-Event": event_data.get(
            "event",
            "post.match"
        )
    }

    for attempt in range(1, max_retries + 1):

        try:
            response = httpx.post(
                webhook_url,
                content=payload,
                headers=headers,
                timeout=10.0
            )

            response.raise_for_status()

            logger.info(
                "Webhook delivered successfully to %s",
                webhook_url
            )

            return {
                "success": True,
                "status_code": response.status_code,
                "attempts": attempt,
                "message": "Webhook delivered successfully"
            }

        except httpx.HTTPError as error:

            logger.warning(
                "Webhook attempt %s/%s failed: %s",
                attempt,
                max_retries,
                error
            )

            if attempt < max_retries:
                time.sleep(2 ** (attempt - 1))

    return {
        "success": False,
        "status_code": None,
        "attempts": max_retries,
        "message": "Webhook delivery failed after retries"
    }
