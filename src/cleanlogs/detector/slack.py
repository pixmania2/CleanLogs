import logging
import os

import httpx

log = logging.getLogger(__name__)


async def notify_slack(http: httpx.AsyncClient, text: str) -> None:
    """Post to Slack when SLACK_WEBHOOK_URL is set. A failure must not stop detection."""
    url = os.getenv("SLACK_WEBHOOK_URL")
    if not url:
        return
    try:
        response = await http.post(url, json={"text": text})
    except httpx.HTTPError as error:
        log.error("Could not reach Slack: %s", type(error).__name__)
        return
    if response.is_error:
        log.error("Slack rejected the alert with status %s", response.status_code)
