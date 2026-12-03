from dotenv import load_dotenv
load_dotenv()
import os
import requests
import logging
import uuid

from .trigger_dictionary import get_whitelist_data
from .backend import BACKEND_HEADERS
from utils.request_handlers.parse_response import DiscordEmbedData, DiscordEmbedField, DiscordEmbedAuthor

# Shared session for connection pooling; requests.Session is thread-safe for
# concurrent .post() calls from the worker thread pool.
_session = requests.Session()
_session.headers.update(BACKEND_HEADERS)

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

    try:
        response = _session.post(
            os.environ.get("API") + "/events/submit",
            json=payload,
            timeout=15
        )
    except requests.RequestException as e:
        logging.error(
            f"DROPPED submission request_id={request_id} player={player!r} trigger={trigger!r} "
            f"source={source!r} type={type}: API request failed: {e}"
        )
        return []

    if response.status_code != 200:
        logging.error(
            f"DROPPED submission request_id={request_id} player={player!r} trigger={trigger!r} "
            f"source={source!r} type={type}: API returned {response.status_code} - {response.text}"
        )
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
