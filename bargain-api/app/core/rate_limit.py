"""Light in-memory rate limiting — per-process, resets on restart.

Shared by public/unauthenticated endpoints (auth, report-dead, newsletter,
waitlist) and community posting. Enough to blunt spam and brute force
without adding Redis for a first pass. Extracted from community.py's
private limiter so every router shares one implementation.

Usage::

    rate_limit_or_429("auth-login", request_ip(request))
"""

import time
from typing import Optional

from fastapi import HTTPException, Request, status

_RATE_LIMIT_STATE: dict[str, list[float]] = {}

# kind -> (max hits, window seconds). Limits are per-key (usually per-IP)
# and sized so normal use never trips them — they exist to stop abuse:
# credential stuffing, email-bombing arbitrary addresses, dead-report
# griefing, and community spam.
_RATE_LIMITS: dict[str, tuple[int, int]] = {
    # Community posting (moved from community.py — same values)
    "thread": (5, 3600),
    "comment": (30, 3600),
    # Crowd deal moderation — dedup makes repeat reports meaningless, this
    # caps raw write volume per IP on top of that.
    "report-dead": (20, 3600),
    # Credential brute force / stuffing — matches the @Throttle(5/min)
    # reference posture in reid-api, with headroom for shared IPs (NAT).
    "auth-login": (10, 300),
    "auth-register": (10, 3600),
    # Phone-verify endpoints spend real SMS money on every send — cap per-IP
    # AND per-destination to blunt SMS-pumping abuse. Confirm is generous on
    # IP (shared NATs) because Telnyx caps per-verification attempts itself.
    "auth-phone-send": (10, 3600),
    "auth-phone-send-num": (3, 3600),
    "auth-phone-confirm": (20, 3600),
    # Unauthenticated endpoints that trigger an outbound email — an open
    # relay to bomb arbitrary inboxes without this.
    "forgot-password": (5, 3600),
    "newsletter-subscribe": (5, 3600),
    "waitlist-join": (5, 3600),
    "feedback-form": (5, 3600),
    # Public click tracking is unauthenticated and writes one row per hit.
    # Keep normal browsing frictionless while preventing raw analytics spam.
    "affiliate-click-public": (60, 300),
    # Community submissions/votes write rows and affect ranking/reputation.
    "community-deal-submit": (5, 3600),
    "thread-vote": (60, 3600),
    "thread-report": (20, 3600),
    # Crowd coupon votes/submissions affect public trust signals and queues.
    "coupon-feedback": (30, 3600),
    "coupon-submit": (10, 3600),
    # Authenticated manual coupon refreshes fan out to third-party feeds and
    # upsert global rows. They are useful occasionally but must not become a
    # scrape-amplification vector.
    "coupon-scrape": (10, 3600),
    # Watchlist add/refresh trigger server-side retailer scrapes. Keep normal
    # use frictionless but prevent authenticated scrape amplification.
    "watchlist-add": (30, 3600),
    "watchlist-refresh": (30, 3600),
    # Watching/unwatching deals for price-drop emails — writes one row.
    "price-alert-watch": (60, 3600),
    # Authenticated AI endpoints spend upstream LLM tokens and may fan out to
    # resale-comps scraping. Keep generous normal-use headroom, but prevent a
    # single account from turning the API into a free/costly LLM proxy.
    "ai-copilot": (20, 3600),
    "ai-deal-verdict": (60, 3600),
    "ai-pool-read": (30, 3600),
    "ai-arbitrage-advice": (20, 3600),
    "ai-describe": (20, 3600),
    # Reseller extension — pairing is a bearer-credential exchange and must
    # resist brute force; analyze burns real upstream comp money per user.
    "extension-pair": (20, 3600),
    # pair/claim is POLLED by the extension while the user completes the
    # connect page — per-IP as primary key is incompatible with that (and
    # the IP key can be shared behind the tunnel), so the primary limit is
    # per pairing token (unguessable bearer, natural key) and the per-IP
    # limit below only consumes budget on UNKNOWN tokens (brute force),
    # never on legitimate polling of a real token.
    "extension-pair-claim": (30, 3600),
    "extension-pair-claim-token": (90, 3600),
    "extension-refresh": (60, 3600),
    "extension-analyze": (10, 60),
    "extension-correct": (10, 3600),
    # demand capture is cheap but write-shaped — generous per-user budget,
    # tight enough that a scripted account can't flood the demand signal
    "extension-product-request": (60, 3600),
    # marketplace ingestion — write-shaped, per-user budgets sized so a real
    # seller listing a batch is never blocked but a scripted account can't
    # flood the feed
    "marketplace-create": (60, 3600),
    "marketplace-photo": (120, 3600),
    "marketplace-si-draft": (30, 3600),
    "marketplace-partner-apply": (5, 3600),
    "marketplace-import": (30, 3600),
    "feed-comment": (30, 3600),
    "lens-query": (40, 3600),
    "dm-send": (60, 3600),
}


def rate_limit_or_429(
    kind: str,
    key: str,
    detail: str = "Too many requests — please try again later",
) -> None:
    """Record a hit for `kind:key`; raise HTTP 429 once over the limit."""
    max_hits, window = _RATE_LIMITS[kind]
    now = time.time()
    bucket = _RATE_LIMIT_STATE.setdefault(f"{kind}:{key}", [])
    bucket[:] = [t for t in bucket if now - t < window]
    if len(bucket) >= max_hits:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
        )
    bucket.append(now)


def request_ip(request: Optional[Request]) -> str:
    """Best-effort client IP — prefers the first X-Forwarded-For entry.

    Why the first entry is safe to trust on the production path: every
    request to api.bargainhuntrs.com passes through the api-guard
    Cloudflare Worker, which DELETES any client-supplied
    x-forwarded-for/x-real-ip/forwarded headers and re-sets XFF to the
    real cf-connecting-ip before proxying. Cloudflare/cloudflared append
    downstream hops AFTER that entry, so index 0 is the worker-attested
    client address. A client hitting the tunnel hostname directly could
    still spoof leading XFF entries — which is why per-IP keys must only
    ever be a loose backstop, never the primary constraint for
    availability-sensitive endpoints (see extension pair/claim)."""
    if request is None:
        return "anon"
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "anon"
