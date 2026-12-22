"""Buffer API Integration for Multi-Platform Auto-Posting.

Posts deals directly to Buffer, which posts them to:
  - X (@bargain4huntrs)
  - Instagram (@bargainhuntrs)
  - Facebook (Bargain Huntrs)

Runs 24/7 on the Render server — no computer, browser, or Make.com needed.

Env vars:
  BUFFER_API_KEY      — Buffer API access token
  BUFFER_CHANNEL_ID   — Buffer channel ID for X account (primary)
  BUFFER_IG_CHANNEL_ID — Buffer channel ID for Instagram
  BUFFER_FB_CHANNEL_ID — Buffer channel ID for Facebook
"""
import asyncio
import logging
import random
from datetime import datetime
from typing import Optional

import httpx

from app.core.config import settings
from app.services.utm_service import add_utm_parameters

logger = logging.getLogger(__name__)

BUFFER_API_URL = "https://api.buffer.com/graphql"

FALLBACK_IMAGE_URL = getattr(settings, "FALLBACK_IMAGE_URL", "") or \
    "https://www.bargainhuntrs.com/og-image.png"

# Facebook's crawlers are frequently blocked by retailer CDNs (Amazon, Walmart,
# etc.), causing "Missing or invalid image file" errors. For Facebook, always
# use the branded fallback image instead of retailer deal images.
FACEBOOK_FALLBACK_IMAGE_URL = getattr(settings, "FACEBOOK_FALLBACK_IMAGE_URL", "") or \
    FALLBACK_IMAGE_URL


async def _verify_image_url(url: str) -> bool:
    """Verify that an image URL is reachable and returns an image.

    Tries a lightweight HEAD request first, then falls back to a ranged GET
    with a browser user-agent so retailer CDNs (Amazon, Walmart, etc.) don't
    block us. Accepts the URL if the Content-Type is image/* or the path ends
    with a known image extension and the request succeeds.
    """
    if not url:
        return False

    IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".svg"}
    clean_path = httpx.URL(url).path.split("?")[0].split("#")[0].lower()
    has_image_ext = any(clean_path.endswith(ext) for ext in IMAGE_EXTENSIONS)

    headers = {
        "User-Agent": getattr(
            settings, "USER_AGENT", "Mozilla/5.0 (compatible; BargainHuntrs/1.0)"
        ),
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
        "Range": "bytes=0-0",
    }

    try:
        async with httpx.AsyncClient(
            timeout=10.0, follow_redirects=True, headers=headers
        ) as client:
            # HEAD first to avoid any download if the server supports it
            resp = await client.head(url)
            if resp.status_code in (200, 206):
                content_type = resp.headers.get("content-type", "").lower()
                if content_type.startswith("image/"):
                    return True
                if not content_type and has_image_ext:
                    return True

            # Some hosts reject HEAD; use a ranged GET so we only pull 1 byte
            async with client.stream("GET", url) as stream:
                if stream.status_code in (200, 206):
                    content_type = stream.headers.get("content-type", "").lower()
                    if content_type.startswith("image/"):
                        return True
                    if not content_type and has_image_ext:
                        return True

            return False
    except Exception as e:
        logger.warning(f"Image verification error for {url}: {e}")
        return False


async def get_buffer_queue_count(api_key: str, org_id: str, channel_ids: list[str]) -> int:
    """Query Buffer's GraphQL API for the number of queued/scheduled posts."""
    counts = await get_buffer_queue_counts_per_channel(api_key, org_id, channel_ids)
    return sum(counts.values())


async def get_buffer_queue_counts_per_channel(
    api_key: str, org_id: str, channel_ids: list[str]
) -> dict[str, int]:
    """Query Buffer's GraphQL API for queued post counts per channel.

    Returns a dict mapping channel_id → scheduled post count.
    Queries each channel separately because Buffer's API caps results at 10
    total when querying multiple channels at once.
    """
    if not org_id or not channel_ids:
        return {}

    query = """
    query QueueCount($input: PostsInput!) {
      posts(input: $input) {
        edges { node { id } }
      }
    }
    """

    counts: dict[str, int] = {}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            for cid in channel_ids:
                variables = {
                    "input": {
                        "organizationId": org_id,
                        "filter": {
                            "status": "scheduled",
                            "channelIds": [cid],
                        },
                    }
                }
                resp = await client.post(
                    BUFFER_API_URL,
                    json={"query": query, "variables": variables},
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    if data.get("errors"):
                        logger.warning(
                            f"Buffer queue query error for {cid}: "
                            f"{data['errors'][0].get('message', 'Unknown')}"
                        )
                        counts[cid] = 0
                    else:
                        edges = data.get("data", {}).get("posts", {}).get("edges", [])
                        counts[cid] = len(edges)
                else:
                    logger.warning(
                        f"Buffer queue API returned HTTP {resp.status_code} for {cid}"
                    )
                    counts[cid] = 0
    except Exception as e:
        logger.warning(f"Failed to query Buffer queue counts: {e}")
        return {cid: 0 for cid in channel_ids}

    return counts


async def get_disconnected_channel_ids(api_key: str, org_id: str, channel_ids: list[str]) -> set[str]:
    """Ask Buffer which channels are ACTUALLY disconnected.

    Buffer exposes `isDisconnected` on the channels query — this is the
    authoritative signal. (The old heuristic — "3+ posts still scheduled
    after 24h" — false-positives whenever the posting schedule drains
    slower than the queue fills, which is the normal steady state here:
    every queued post is >24h old before its slot arrives, so all channels
    looked 'disconnected' while posts were publishing fine.)
    Fails OPEN (empty set) if the query errors — a genuinely disconnected
    channel will error at createPost time anyway, and Buffer's error
    message is more accurate than a guess.
    """
    if not org_id or not channel_ids:
        return set()

    query = """
    query ChannelStatus($input: ChannelsInput!) {
      channels(input: $input) {
        id
        isDisconnected
      }
    }
    """
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                BUFFER_API_URL,
                json={"query": query, "variables": {"input": {"organizationId": org_id}}},
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
            )
            if resp.status_code != 200:
                logger.warning(f"Buffer channels query HTTP {resp.status_code} — assuming connected")
                return set()
            data = resp.json()
            if data.get("errors"):
                logger.warning(f"Buffer channels query error: {data['errors'][0].get('message')} — assuming connected")
                return set()
            status_map = {
                ch.get("id"): bool(ch.get("isDisconnected"))
                for ch in data.get("data", {}).get("channels", []) or []
            }
            disconnected = {cid for cid in channel_ids if status_map.get(cid) is True}
            if disconnected:
                logger.warning(f"Buffer reports disconnected channels: {disconnected}")
            return disconnected
    except Exception as e:
        logger.warning(f"Failed to query channel disconnected status: {e} — assuming connected")
        return set()


async def get_stuck_channel_ids(api_key: str, org_id: str, channel_ids: list[str]) -> set[str]:
    """Detect channels with overdue posts (dueAt in the past, still scheduled).

    These channels are likely disconnected and can't publish. Posting to them
    just fills the queue with posts that never drain. Posts merely created
    >24h ago are NOT stuck — Buffer queues legitimately hold ~10 days of
    future-dated posts, so age alone false-positives on every healthy channel.
    Queries each channel separately (Buffer API caps multi-channel results at 10).
    """
    if not org_id or not channel_ids:
        return set()

    query = """
    query StuckPosts($input: PostsInput!) {
      posts(input: $input) {
        edges { node { id createdAt dueAt } }
      }
    }
    """

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)

    stuck: dict[str, int] = {}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            for cid in channel_ids:
                variables = {
                    "input": {
                        "organizationId": org_id,
                        "filter": {
                            "status": "scheduled",
                            "channelIds": [cid],
                        },
                    }
                }
                resp = await client.post(
                    BUFFER_API_URL,
                    json={"query": query, "variables": variables},
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                )
                if resp.status_code != 200:
                    continue
                data = resp.json()
                if data.get("errors"):
                    continue
                edges = data.get("data", {}).get("posts", {}).get("edges", [])
                for edge in edges:
                    node = edge.get("node", {})
                    due = node.get("dueAt", "")
                    if not due:
                        continue
                    try:
                        due_dt = datetime.fromisoformat(due.replace("Z", "+00:00"))
                        if due_dt < now:
                            stuck[cid] = stuck.get(cid, 0) + 1
                    except (ValueError, TypeError):
                        pass
    except Exception as e:
        logger.warning(f"Failed to query stuck posts: {e}")

    # A channel is "stuck" if it has 3+ posts past their due time
    stuck_channels = {cid for cid, count in stuck.items() if count >= 3}
    if stuck_channels:
        logger.warning(
            f"Buffer channels with stuck posts (likely disconnected): {stuck_channels}"
        )
    return stuck_channels

# All Buffer channel IDs — posts go to all configured channels
def _get_all_channel_ids() -> list[str]:
    """Get all configured Buffer channel IDs."""
    ids = []
    if getattr(settings, "BUFFER_CHANNEL_ID", ""):
        ids.append(settings.BUFFER_CHANNEL_ID)  # X/Twitter
    if getattr(settings, "BUFFER_IG_CHANNEL_ID", ""):
        ids.append(settings.BUFFER_IG_CHANNEL_ID)  # Instagram
    if getattr(settings, "BUFFER_FB_CHANNEL_ID", ""):
        ids.append(settings.BUFFER_FB_CHANNEL_ID)  # Facebook
    return ids


async def clear_buffer_queue(channel_ids: Optional[list[str]] = None) -> dict:
    """Delete all scheduled posts from Buffer channels.

    Used to clear clogged queues full of failed/stuck posts.
    Returns counts of deleted posts per channel.
    """
    if not is_configured():
        return {"status": "error", "error": "Buffer not configured"}

    api_key = settings.BUFFER_API_KEY
    org_id = getattr(settings, "BUFFER_ORG_ID", "")
    if not org_id:
        return {"status": "error", "error": "BUFFER_ORG_ID not set"}

    if channel_ids is None:
        channel_ids = _get_all_channel_ids()

    if not channel_ids:
        return {"status": "error", "error": "No channel IDs configured"}

    list_query = """
    query ListPosts($input: PostsInput!) {
      posts(input: $input) {
        edges { node { id } }
      }
    }
    """

    delete_mutation = """
    mutation DeletePost($input: DeletePostInput!) {
      deletePost(input: $input) {
        __typename
      }
    }
    """

    results = {}
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            for cid in channel_ids:
                # Fetch and delete all scheduled AND error posts for this channel
                # Buffer API caps results at 10 per query, so loop until empty
                total_deleted = 0
                total_found = 0
                for post_status in ("scheduled", "error"):
                    while True:
                        variables = {
                            "input": {
                                "organizationId": org_id,
                                "filter": {
                                    "status": post_status,
                                    "channelIds": [cid],
                                },
                            },
                        }
                    resp = await client.post(
                        BUFFER_API_URL,
                        json={"query": list_query, "variables": variables},
                        headers={
                            "Authorization": f"Bearer {api_key}",
                            "Content-Type": "application/json",
                        },
                    )
                    if resp.status_code != 200:
                        if total_found == 0:
                            results[cid] = {"error": f"HTTP {resp.status_code}", "deleted": 0}
                        break

                    data = resp.json()
                    if data.get("errors"):
                        if total_found == 0:
                            results[cid] = {"error": data["errors"][0].get("message", ""), "deleted": 0}
                        break

                    edges = data.get("data", {}).get("posts", {}).get("edges", [])
                    post_ids = [e["node"]["id"] for e in edges if e.get("node", {}).get("id")]

                    if not post_ids:
                        break  # No more posts to delete

                    total_found += len(post_ids)

                    for pid in post_ids:
                        try:
                            del_resp = await client.post(
                                BUFFER_API_URL,
                                json={
                                    "query": delete_mutation,
                                    "variables": {"input": {"id": pid}},
                                },
                                headers={
                                    "Authorization": f"Bearer {api_key}",
                                    "Content-Type": "application/json",
                                },
                            )
                            if del_resp.status_code == 200:
                                del_data = del_resp.json()
                                if not del_data.get("errors"):
                                    total_deleted += 1
                        except Exception:
                            pass

                results[cid] = {"deleted": total_deleted, "total_found": total_found}
                if total_deleted:
                    logger.info(f"Cleared {total_deleted}/{total_found} posts from Buffer channel {cid}")

    except Exception as e:
        logger.error(f"Failed to clear Buffer queue: {e}")
        return {"status": "error", "error": str(e), "results": results}

    total_deleted = sum(r.get("deleted", 0) for r in results.values())
    return {"status": "success", "total_deleted": total_deleted, "results": results}


def is_configured() -> bool:
    """Check if Buffer API is configured."""
    return bool(getattr(settings, "BUFFER_API_KEY", "")) and \
           bool(getattr(settings, "BUFFER_CHANNEL_ID", ""))


# Hashtag sets per deal tier — randomly picked for variety
HASHTAG_SETS = {
    "clearance": [
        "#deals #clearance",
        "#DealAlert #ClearanceDeals",
        "#bargain #deals",
        "#AmazonDeals #SaveMoney",
        "#DealOfTheDay #Clearance",
    ],
    "glitch": [
        "#priceerror #deal",
        "#PriceError #GlitchDeal",
        "#PriceMistake #DealAlert",
        "#ErrorDeal #Bargain",
        "#Glitch #DealOfTheDay",
    ],
    "default": [
        "#deals #bargain",
        "#DealAlert #BargainHunt",
        "#SaveMoney #Deals",
        "#BargainHuntrs #Deals",
        "#DealOfTheDay #Bargain",
    ],
}

# Prefix variety by discount level — randomly picked for variety
PREFIX_SETS = {
    "75+": ["⚡ Price error", "🚨 Insane deal", "🔥 Glitch alert"],
    "50-74": ["🔥 Mega deal", "� Huge savings", "⚡ Big discount"],
    "25-49": ["🔥 Hot deal", "💰 Great price", "✨ Nice find"],
    "<25": ["💡 Quick deal", "📌 Saving", "✅ Deal"],
}

# Call-to-action lines — added 30% of the time for variety
CTA_LINES = [
    "Limited time",
    "While supplies last",
    "Won't last long",
]


def _pick_prefix(discount_percent: int, deal_tier: str) -> str:
    """Pick a randomized prefix based on discount level and deal tier."""
    if deal_tier == "glitch" or discount_percent >= 75:
        return random.choice(PREFIX_SETS["75+"])
    if discount_percent >= 50:
        return random.choice(PREFIX_SETS["50-74"])
    if discount_percent >= 25:
        return random.choice(PREFIX_SETS["25-49"])
    return random.choice(PREFIX_SETS["<25"])


def _format_deal_tweet(
    title: str,
    deal_price: float,
    original_price: Optional[float],
    discount_percent: int,
    retailer: str,
    deal_url: str,
    deal_tier: str = "clearance",
    utm_source: str = "twitter",
) -> str:
    """Format a deal into a tweet (max 280 characters) with varied formatting."""
    retailer_names = {
        "amazon": "Amazon",
        "ebay": "eBay",
        "walmart": "Walmart",
        "home_depot": "Home Depot",
        "target": "Target",
        "best_buy": "Best Buy",
        "newegg": "Newegg",
        "costco": "Costco",
        "lowes": "Lowe's",
        "ace_hardware": "Ace Hardware",
        "corsair": "Corsair",
        "overstock": "Overstock",
        "bhphoto": "B&H Photo",
        "ador": "ADOR",
        "eufy": "Eufy",
        "belkin": "Belkin",
        "lenovo": "Lenovo",
        "woot": "Woot",
    }
    retailer_name = retailer_names.get(retailer, retailer.replace("_", " ").title())

    # Randomized prefix based on discount level / tier
    prefix = _pick_prefix(discount_percent, deal_tier)

    # Randomized hashtags per tier
    tier_key = deal_tier if deal_tier in HASHTAG_SETS else "default"
    hashtags = random.choice(HASHTAG_SETS[tier_key])

    max_title_len = 80
    short_title = title[:max_title_len].strip()
    if len(title) > max_title_len:
        short_title += "…"

    if original_price and original_price > deal_price:
        savings = original_price - deal_price
        price_line = f"${deal_price:.0f} (was ${original_price:.0f}) at {retailer_name}\nSave ${savings:.0f}"
    else:
        price_line = f"${deal_price:.0f} at {retailer_name}"

    # Random CTA ~30% of the time
    cta = f" — {random.choice(CTA_LINES)}" if random.random() < 0.3 else ""

    # Tag outgoing deal link with UTM parameters for the target platform
    campaign = f"deal_alert_{datetime.utcnow().strftime('%Y-%m-%d')}"
    deal_url = add_utm_parameters(deal_url, utm_source, "social", campaign)

    tweet = f"{prefix}\n{short_title}\n{price_line}{cta}\n\n{deal_url}\n\n{hashtags}"

    if len(tweet) > 280:
        excess = len(tweet) - 280
        short_title = title[: max(20, max_title_len - excess - 1)].strip() + "…"
        tweet = f"{prefix}\n{short_title}\n{price_line}{cta}\n\n{deal_url}\n\n{hashtags}"
        if len(tweet) > 280:
            tweet = f"{prefix}\n{short_title}\n{price_line}{cta}\n\n{deal_url}"

    return tweet


async def _cull_stalest_queued_post(api_key: str, org_id: str, channel_id: str) -> Optional[str]:
    """Delete the stalest queued post (earliest dueAt) on a full channel.

    Returns the deleted post id, or None on failure. Used to free a slot
    when shareNext is rejected because the queue is at its plan cap.
    """
    query = """
    query Stalest($input: PostsInput!) {
      posts(input: $input) {
        edges { node { id dueAt } }
      }
    }
    """
    delete_mutation = """
    mutation DeletePost($input: DeletePostInput!) {
      deletePost(input: $input) {
        __typename
        ... on PostActionSuccess { post { id } }
        ... on MutationError { message }
      }
    }
    """
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                BUFFER_API_URL,
                json={
                    "query": query,
                    "variables": {
                        "input": {
                            "organizationId": org_id,
                            "filter": {"status": "scheduled", "channelIds": [channel_id]},
                        }
                    },
                },
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            )
            edges = (resp.json().get("data") or {}).get("posts", {}).get("edges", [])
            if not edges:
                return None
            stalest = min(
                (e["node"] for e in edges if e["node"].get("dueAt")),
                key=lambda n: n["dueAt"],
                default=None,
            )
            if not stalest:
                return None
            dresp = await client.post(
                BUFFER_API_URL,
                json={"query": delete_mutation, "variables": {"input": {"id": stalest["id"]}}},
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            )
            dresult = (dresp.json().get("data") or {}).get("deletePost", {})
            if dresult.get("__typename") == "PostActionSuccess":
                logger.info(f"Culled stale queued post {stalest['id']} on channel {channel_id[:8]}")
                return stalest["id"]
            logger.warning(f"Queue cull failed on {channel_id[:8]}: {dresult.get('message')}")
    except Exception as e:
        logger.warning(f"Queue cull error on {channel_id[:8]}: {e}")
    return None


async def _post_to_channel(api_key: str, channel_id: str, text: str, image_url: Optional[str] = None, service: str = "twitter", share_mode: str = "addToQueue") -> dict:
    """Post to a single Buffer channel via GraphQL API."""
    mutation = """
    mutation CreatePost($input: CreatePostInput!) {
      createPost(input: $input) {
        __typename
        ... on PostActionSuccess {
          post {
            id
            status
          }
        }
        ... on MutationError {
          message
        }
      }
    }
    """

    input_data = {
        "channelId": channel_id,
        "text": text,
        "schedulingType": "automatic",
        "mode": share_mode,
        "assets": [],
    }

    # Instagram and Facebook require metadata with post type
    metadata = {}
    if service == "instagram":
        metadata["instagram"] = {"type": "post", "shouldShareToFeed": True}
    elif service == "facebook":
        metadata["facebook"] = {"type": "post"}

    # Instagram requires at least one image
    # Facebook works better with an image too
    # X/Twitter also gets images for better engagement
    # Verify the image URL before sending to Buffer.
    # If the deal image fails verification, skip the image entirely for X
    # (text-only post) and skip the channel for Instagram/Facebook (they
    # require images). Do NOT fall back to a branding image — only post
    # real product images.
    #
    # Facebook's crawlers are frequently blocked by retailer CDNs (Amazon,
    # Walmart, etc.), so skip Facebook if we can't verify the image.
    if service == "facebook":
        # Facebook often can't fetch retailer CDN images — skip FB entirely
        # rather than posting with a branding image
        if image_url and await _verify_image_url(image_url):
            img_to_use = image_url
        else:
            logger.info(f"Skipping Facebook — no verifiable product image")
            return {"status": "skipped", "error": "No verifiable product image for Facebook", "channel_id": channel_id, "service": service}
    else:
        img_to_use = image_url
        if img_to_use:
            if not await _verify_image_url(img_to_use):
                logger.warning(
                    f"Image verification failed for {service}, posting without image"
                )
                img_to_use = None
        else:
            img_to_use = None

    # Instagram requires an image — skip if none
    if service == "instagram" and not img_to_use:
        logger.info(f"Skipping Instagram — no verifiable product image")
        return {"status": "skipped", "error": "No verifiable product image for Instagram", "channel_id": channel_id, "service": service}

    if img_to_use:
        input_data["assets"] = [{"image": {"url": img_to_use}}]

    if metadata:
        input_data["metadata"] = metadata

    variables = {"input": input_data}

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                BUFFER_API_URL,
                json={"query": mutation, "variables": variables},
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
            )

            if resp.status_code == 200:
                data = resp.json()

                if data.get("errors"):
                    error_msg = data["errors"][0].get("message", "Unknown error")
                    logger.error(f"Buffer GraphQL error ({service}): {error_msg}")
                    return {"status": "error", "error": error_msg, "channel_id": channel_id, "service": service}

                result = data.get("data", {}).get("createPost", {})

                if result.get("__typename") == "PostActionSuccess":
                    post = result.get("post", {})
                    logger.info(f"Buffer post created: {post.get('id')} ({service})")
                    return {
                        "status": "success",
                        "post_id": post.get("id"),
                        "channel_id": channel_id,
                        "service": service,
                    }
                else:
                    error_msg = result.get("message", "Unknown error")
                    logger.error(f"Buffer API error ({service}): {error_msg}")
                    return {"status": "error", "error": error_msg, "channel_id": channel_id, "service": service}
            else:
                logger.error(f"Buffer API HTTP error ({service}): {resp.status_code} {resp.text[:200]}")
                return {"status": "error", "error": f"HTTP {resp.status_code}", "channel_id": channel_id, "service": service}

    except Exception as e:
        logger.error(f"Failed to post to Buffer ({service}): {e}")
        return {"status": "error", "error": str(e), "channel_id": channel_id, "service": service}


def _retag_utm_source(text: str, service: str) -> str:
    """Point utm_source at the actual Buffer channel.

    Buffer posts one text to X/IG/FB; swap the twitter tag for the real
    service so Instagram/Facebook clicks aren't attributed to Twitter.
    """
    if service == "twitter":
        return text
    return text.replace("utm_source=twitter", f"utm_source={service}")


async def post_to_buffer(tweet_text: str, image_url: Optional[str] = None) -> dict:
    """Post to all configured Buffer channels (X, Instagram, Facebook).

    Buffer will post to each platform automatically.
    Skips channels that are disconnected (detected via stuck posts) to
    prevent them from filling the queue with posts that never publish.
    """
    if not is_configured():
        return {"status": "error", "error": "BUFFER_API_KEY or BUFFER_CHANNEL_ID not set"}

    api_key = settings.BUFFER_API_KEY
    org_id = getattr(settings, "BUFFER_ORG_ID", "")

    # Build channel list with service types
    channels = []
    if getattr(settings, "BUFFER_CHANNEL_ID", ""):
        channels.append((settings.BUFFER_CHANNEL_ID, "twitter"))
    if getattr(settings, "BUFFER_IG_CHANNEL_ID", ""):
        channels.append((settings.BUFFER_IG_CHANNEL_ID, "instagram"))
    if getattr(settings, "BUFFER_FB_CHANNEL_ID", ""):
        channels.append((settings.BUFFER_FB_CHANNEL_ID, "facebook"))

    if not channels:
        return {"status": "error", "error": "No Buffer channels configured"}

    max_queue = getattr(settings, "BUFFER_MAX_QUEUE", 10)
    channel_ids = [cid for cid, _ in channels]

    # Skip channels Buffer itself reports as disconnected (authoritative).
    # The old stuck-post heuristic (3+ posts scheduled >24h) is kept as an
    # informational log only — it fires whenever the queue drains slower
    # than it fills, which is normal and NOT a disconnection.
    stuck_channels = await get_stuck_channel_ids(api_key, org_id, channel_ids)
    if stuck_channels:
        logger.info(
            f"Buffer channels with deep queues (posts waiting >24h for a "
            f"schedule slot — informational only): {stuck_channels}"
        )
    disconnected_channels = await get_disconnected_channel_ids(api_key, org_id, channel_ids)
    if disconnected_channels:
        logger.warning(
            f"Skipping Buffer-disconnected channels: {disconnected_channels}. "
            f"Re-authenticate them in Buffer dashboard."
        )
        channels = [(cid, svc) for cid, svc in channels if cid not in disconnected_channels]
        if not channels:
            return {
                "status": "error",
                "error": "All Buffer channels are disconnected. Re-authenticate in Buffer dashboard.",
                "skipped_channels": list(disconnected_channels),
            }

    # Check queue limit per-channel (not total) so one stuck channel
    # doesn't block healthy channels
    active_channel_ids = [cid for cid, _ in channels]
    per_channel_counts = await get_buffer_queue_counts_per_channel(
        api_key, org_id, active_channel_ids
    )

    # Channels at the queue limit don't get skipped — fresh deals take the
    # priority lane (shareNext = publish at the channel's next slot, ahead of
    # the stale backlog). Queues drain ~1-2/day while scraping queues more,
    # so addToQueue behind a saturated queue means deals publish days stale;
    # price errors are often dead by then. If shareNext is itself rejected
    # for queue depth, cull the stalest queued post and retry once.
    at_limit_channels = {
        cid for cid in active_channel_ids
        if per_channel_counts.get(cid, 0) >= max_queue
    }
    priority_results: list = []
    if at_limit_channels:
        logger.info(
            f"Buffer queues at limit ({at_limit_channels}) — posting via shareNext priority lane"
        )
        normal_channels = [(cid, svc) for cid, svc in channels if cid not in at_limit_channels]
        for cid, svc in [c for c in channels if c[0] in at_limit_channels]:
            result = await _post_to_channel(
                api_key, cid, _retag_utm_source(tweet_text, svc), image_url, svc,
                share_mode="shareNext",
            )
            if result.get("status") == "error":
                culled = await _cull_stalest_queued_post(api_key, org_id, cid)
                if culled:
                    result = await _post_to_channel(
                        api_key, cid, _retag_utm_source(tweet_text, svc), image_url, svc,
                        share_mode="shareNext",
                    )
            priority_results.append(result)
        channels = normal_channels
        if not channels:
            successes = [r for r in priority_results if isinstance(r, dict) and r.get("status") == "success"]
            failures = [r for r in priority_results if isinstance(r, dict) and r.get("status") == "error"]
            if successes:
                return {
                    "status": "success",
                    "post_id": successes[0].get("post_id"),
                    "channels_posted": len(successes),
                    "channels_failed": len(failures),
                    "skipped_channels": list(disconnected_channels),
                    "priority_lane": True,
                    "results": priority_results,
                }
            total = sum(per_channel_counts.values())
            return {
                "status": "queue_full",
                "queue_count": total,
                "max_queue": max_queue,
                "error": "Buffer queue full for all active channels and priority lane rejected",
                "skipped_channels": list(disconnected_channels | at_limit_channels),
                "results": priority_results,
            }

    # Post to all healthy channels concurrently. Buffer shares one text
    # across channels, so retag utm_source per channel for accurate
    # attribution (the deal URL is the only link in the text).
    tasks = [
        _post_to_channel(api_key, cid, _retag_utm_source(tweet_text, svc), image_url, svc)
        for cid, svc in channels
    ]
    results = priority_results + list(await asyncio.gather(*tasks, return_exceptions=True))

    successes = [r for r in results if isinstance(r, dict) and r.get("status") == "success"]
    failures = [r for r in results if isinstance(r, dict) and r.get("status") == "error"]

    lane_failed = {
        r["channel_id"] for r in priority_results
        if isinstance(r, dict) and r.get("status") == "error" and r.get("channel_id")
    }

    if successes:
        return {
            "status": "success",
            "post_id": successes[0].get("post_id"),
            "channels_posted": len(successes),
            "channels_failed": len(failures),
            "skipped_channels": list(disconnected_channels | lane_failed),
            "results": results,
        }
    else:
        return {
            "status": "error",
            "error": "; ".join(f.get("error", "?") for f in failures) or "All channels failed",
            "skipped_channels": list(disconnected_channels | lane_failed | at_limit_channels),
            "results": results,
        }


async def post_deal_to_x(
    title: str,
    deal_price: float,
    original_price: Optional[float],
    discount_percent: int,
    retailer: str,
    deal_url: str,
    deal_tier: str = "clearance",
    image_url: Optional[str] = None,
    deal_id: Optional[str] = None,
) -> dict:
    """Format a deal as a post and send it to all social platforms via Buffer.

    Posts to X (@bargain4huntrs), Instagram (@bargainhuntrs), and
    Facebook (Bargain Huntrs) simultaneously.
    Uses a short redirect link when deal_id is provided to keep posts clean.
    """
    # Rehost the retailer image through our own proxy so FB/IG crawlers
    # (blocked by retailer CDNs) can fetch it — enables crossposting.
    if deal_id:
        from app.routers.media import proxied_image_url
        image_url = proxied_image_url(image_url, deal_id)

    # Use short link if we have a deal_id, otherwise use full affiliate URL
    if deal_id:
        from app.services.utm_service import public_deal_url
        # Add UTM params to the branded short link
        campaign = f"deal_alert_{datetime.utcnow().strftime('%Y-%m-%d')}"
        deal_url = add_utm_parameters(public_deal_url(deal_id), "twitter", "social", campaign)
    else:
        # Ensure deal URL has affiliate tag
        try:
            from app.services.affiliate_service import add_affiliate_tag
            deal_url = add_affiliate_tag(deal_url, retailer)
        except Exception:
            pass

    tweet_text = _format_deal_tweet(
        title=title,
        deal_price=deal_price,
        original_price=original_price,
        discount_percent=discount_percent,
        retailer=retailer,
        deal_url=deal_url,
        deal_tier=deal_tier,
    )

    result = await post_to_buffer(tweet_text, image_url=image_url)

    if result.get("status") == "success":
        return {
            "status": "success",
            "post_id": result.get("post_id"),
            "channels_posted": result.get("channels_posted", 0),
            "channels_failed": result.get("channels_failed", 0),
            "tweet_text": tweet_text,
        }
    else:
        return {
            "status": "error",
            "error": result.get("error"),
            "tweet_text": tweet_text,
        }
