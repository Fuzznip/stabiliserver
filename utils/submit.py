from dotenv import load_dotenv
load_dotenv()
import os
import requests
import logging
import time
import uuid

from .trigger_dictionary import get_whitelist_data
from .backend import BACKEND_HEADERS
from utils.request_handlers.parse_response import DiscordEmbedData, DiscordEmbedField, DiscordEmbedAuthor

# Shared session for connection pooling; requests.Session is thread-safe for
# concurrent .post() calls from the worker thread pool.
_session = requests.Session()
_session.headers.update(BACKEND_HEADERS)

# Long enough to ride out a backend deploy.
RETRY_DELAYS = (2, 10, 30)

def _post_submission(payload: dict) -> requests.Response | None:
    """Send a submission, retrying while the backend is unreachable or failing.

    The request_id stays the same, so one that did arrive isn't counted twice.
    """
    what = {k: payload.get(k) for k in ("request_id", "rsn", "trigger", "source", "type")}
    for delay in (*RETRY_DELAYS, None):
        try:
            response = _session.post(os.environ.get("API") + "/events/submit", json=payload, timeout=15)
            if response.status_code == 200:
                return response
            error = f"API returned {response.status_code} - {response.text}"
            if response.status_code < 500 and response.status_code != 404:
                break
        except requests.RequestException as e:
            error = f"API request failed: {e}"
        if delay is not None:
            logging.warning(f"Retrying submission in {delay}s {what}: {error}")
            time.sleep(delay)
    logging.error(f"DROPPED submission {what}: {error}")
    return None

def write(player: str, discordId: str, trigger: str, source: str, quantity: int, totalValue: int, type: str, img_path: str | None = None, item_id: int | None = None, party: list[str] | None = None) -> list[tuple[str, DiscordEmbedData]]:
    request_id = str(uuid.uuid4())
    logging.info(f"write() called: request_id={request_id} player={player!r} trigger={trigger!r} source={source!r} quantity={quantity} type={type} item_id={item_id} party={party!r}")
    # Send to the endpoint "/events/submit"
    payload = {
        "rsn": player,
        "id": discordId,
        "trigger": trigger,
        "source": source,
        "quantity": quantity,
        "totalValue": totalValue,
        "type": type,
        "request_id": request_id,
    }
    if img_path:
        payload["img_path"] = img_path
    if item_id is not None:
        payload["item_id"] = item_id
    # None = Dink didn't send a party; [] is kept as-is so the two cases stay distinguishable.
    if party is not None:
        payload["party"] = party

    response = _post_submission(payload)
    if response is None:
        return []

    jsonData = response.json()
    returnList: list[tuple[str, DiscordEmbedData]] = []
    for notification in jsonData["notifications"]:
        embedData = DiscordEmbedData(
            title=notification.get("title", "Submission"),
            color=notification.get("color", 0x992D22),  # Default color (dark red)
            thumbnailImage=notification.get("thumbnailImage", None),
            author=DiscordEmbedAuthor(
                name=notification["author"]["name"],
                icon_url=notification["author"]["icon_url"] if "icon_url" in notification["author"] else None,
                url=notification["author"]["url"] if "url" in notification["author"] else None
            ) if "author" in notification else None,
            description=notification.get("description", None),
            fields=[
                DiscordEmbedField(
                    name=field["name"],
                    value=field["value"],
                    inline=field.get("inline", False)
                ) for field in notification.get("fields", [])
            ] if "fields" in notification else None
        )
        # Append the thread ID and embed data to the return list
        returnList.append((notification["threadId"], embedData))
    
    return returnList
