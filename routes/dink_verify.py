"""Flagged applicants confirm their RSN from RuneLite: their Dink sends the
`::stabverify <code>` command here, and the backend matches the code to the RSN."""
import json
import logging
import os
import re

import httpx
from fastapi import APIRouter, Request

from utils.backend import BACKEND_HEADERS

router = APIRouter()
logger = logging.getLogger(__name__)

COMMAND = re.compile(r"::stabverify\s+(\S{1,16})", re.IGNORECASE)


async def read_payload(request: Request):
    # Dink posts plain JSON, or multipart with payload_json when a screenshot is attached.
    if request.headers.get("content-type", "").startswith("multipart/"):
        form = await request.form()
        return json.loads(form.get("payload_json") or "")
    return await request.json()


@router.post("/verify-dink")
async def verify_dink(request: Request):
    try:
        data = await read_payload(request)
    except (ValueError, TypeError):
        return {}
    if not isinstance(data, dict) or data.get("type") != "CHAT":
        return {}
    extra = data.get("extra") if isinstance(data.get("extra"), dict) else {}
    message, rsn = extra.get("message"), data.get("playerName")
    match = COMMAND.fullmatch(message.strip()) if isinstance(message, str) else None
    if not match or not isinstance(rsn, str) or not rsn.strip():
        return {}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(f"{os.environ.get('API')}/verification/dink", headers=BACKEND_HEADERS,
                                         json={"rsn": rsn, "code": match.group(1)})
        logger.info(f"Dink verification for {rsn!r}: backend answered {response.status_code}")
    except httpx.HTTPError as error:
        logger.error(f"Dink verification for {rsn!r} failed to reach the backend: {error}")
    # Always 200: a Dink retry can't fix a wrong code, and the site shows the outcome.
    return {}
