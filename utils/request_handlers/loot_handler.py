from models.submission import Submission
from .parse_response import DiscordEmbedData
import logging
from ..trigger_dictionary import get_whitelist_data
from ..submit import write
from ..s3_upload import upload_to_s3

# TODO: Check blacklists
def is_whitelisted(item: str, source: str) -> bool:
    """Check if an item/source combo matches the whitelist."""
    whitelistData = get_whitelist_data()
    query = (item.lower(), source.lower())
    if query in whitelistData.triggers:
        return True
    query = (item.lower(), "")
    if query in whitelistData.triggers:
        return True
    return False

# Return value in the form of a list of tuples of item names to their lists of output ids
def submit_loot(rsn, discordId, source, item, itemPrice, itemQuantity, submitType, img_path: str | None = None, party: list[str] | None = None) -> list[tuple[str, DiscordEmbedData]]:
    if is_whitelisted(item, source):
        return write(
            player=rsn,
            discordId=discordId,
            trigger=item,
            source=source,
            quantity=itemQuantity,
            totalValue=itemPrice * itemQuantity,
            type=submitType,
            img_path=img_path,
            party=party
        )

    logging.info(f"Item not whitelisted, skipping: rsn={rsn!r} item={item!r} source={source!r}")
    return []

def parse_loot(data: Submission, file: bytes = None) -> list[tuple[str, DiscordEmbedData]]:
    notifications: list[tuple[str, DiscordEmbedData]] = []

    rsn = data.playerName
    discordId = data.discordUser.id if data.discordUser else "None"
    source = data.extra.source
    items = data.extra.items
    party = data.extra.party

    img_path = None
    if file:
        if any(is_whitelisted(item.name, source) for item in items):
            img_path = upload_to_s3(file)

    for item in items:
        itemName = item.name
        itemPrice = item.priceEach
        itemQuantity = item.quantity

        # Event drops (whitelist-gated).
        for notificationData in submit_loot(rsn, discordId, source, itemName, itemPrice, itemQuantity, "LOOT", img_path, party):
            notifications.append(notificationData)

    return notifications
