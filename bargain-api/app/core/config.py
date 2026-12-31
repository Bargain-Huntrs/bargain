from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
from typing import List, Optional


class Settings(BaseSettings):
    # Database (Render provides DATABASE_URL automatically)
    DATABASE_URL: str = "sqlite:///./bargain.db"

    # SQL query logging — set to True only for local debugging. In production
    # this floods logs at ~500/sec and causes Render to drop log messages.
    SQL_ECHO: bool = False

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def convert_to_psycopg2(cls, v: str) -> str:
        """Convert Render's default postgresql:// URL to psycopg2 driver format.

        The codebase uses synchronous SQLAlchemy (create_engine/Session), so we
        normalize to the psycopg2 driver rather than asyncpg.
        """
        if v.startswith("postgresql+asyncpg://"):
            return v.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
        if v.startswith("postgresql://") and not v.startswith("postgresql+psycopg2://"):
            return v.replace("postgresql://", "postgresql+psycopg2://", 1)
        return v
    
    # API
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str = ""  # Must be set via env var — no insecure default
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # CORS — explicit origins only, never wildcard with credentials
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:3030",
        "https://www.bargainhuntrs.com",
        "https://bargainhuntrs.com",
        "https://bargain-web.bargain4huntrs.workers.dev",
        "https://bargain-mhi3.onrender.com",
        "https://bargain-web.onrender.com",
    ]
    
    # Stripe
    STRIPE_API_KEY: str = ""
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    CAMPAIGN_POSTAL_ADDRESS: str = ""  # CAN-SPAM footer — owner supplies the real mailing address
    STRIPE_MARKETPLACE_WEBHOOK_SECRET: str = ""  # dedicated endpoint secret — falls back to the shared one
    STRIPE_PRICE_FREE: str = ""
    STRIPE_PRICE_HUNTER: str = ""
    STRIPE_PRICE_PRO: str = ""
    STRIPE_PRICE_AGENCY: str = ""

    # Marketplace economics (vision 2026-12-30)
    # One flat commission rate — simplicity is the marketing. Frozen per-order
    # at purchase time so rate changes never rewrite live deals.
    MARKETPLACE_COMMISSION_RATE: float = 0.10
    # Flat honest shipping v1 — pass-through to the seller who ships (no hidden markup)
    MARKETPLACE_FLAT_SHIPPING: float = 4.99
    # Returns engine: below this item price, refunds are returnless ("keep it") —
    # return shipping costs more than the item is worth (Amazon/Walmart economics)
    MARKETPLACE_RETURNLESS_THRESHOLD: float = 25.0
    # Returns window in days — the trust weapon, mandatory for every seller
    MARKETPLACE_RETURN_WINDOW_DAYS: int = 30
    # Buyer-confirm-or-timeout: days after dispatch before delivery is assumed
    MARKETPLACE_DELIVERY_TIMEOUT_DAYS: int = 7
    # fraud firewall: payout NEVER releases at the moment of delivery confirmation.
    # confirm-delivery is unauthenticated by design (guest checkout — the order id
    # IS the buyer's credential), which means the seller knows it too: without a
    # hold, a seller could self-confirm their own orders the second they mark
    # dispatched and drain payout before any real delivery happens. 48h of
    # dispute window is the cost of that open design — buyers who never click
    # anything are exactly as protected as buyers who do.
    MARKETPLACE_PAYOUT_HOLD_HOURS: int = 48
    # Flat-fee boost pricing — vision v1 simple
    MARKETPLACE_BOOST_PRICE: float = 5.0
    MARKETPLACE_BOOST_HOURS: int = 72
    FRONTEND_URL: str = "https://bargainhuntrs.com"

    # WebAuthn (passkeys)
    WEB_AUTHN_RP_ID: str = "localhost"
    WEB_AUTHN_RP_NAME: str = "BargainHuntrs"
    WEB_AUTHN_ORIGIN: str = "http://localhost:3030"
    
    # Resend (Email)
    RESEND_API_KEY: str = ""
    ALERT_FROM_EMAIL: str = "alerts@bargainhuntrs.com"
    # ops inbox — application/exception notifications the human gate needs.
    # empty = silent (never crash on a missing ops wire, but never pretend either)
    ADMIN_OPS_EMAIL: str = ""
    # CAN-SPAM physical mailing address rendered in commercial email footers.
    # Empty = not yet supplied by the owner — footer notes the gap is pending.
    MAILING_ADDRESS: str = ""

    # Internal service-to-service key — lets the trusted web worker fetch
    # reset internals (_resetToken/_emailSent) for the Resend fallback path.
    # Never exposed to normal clients.
    INTERNAL_API_KEY: str = ""

    # Scheduled Scanning
    AUTO_SCAN: bool = True
    SCAN_INTERVAL_MINUTES: int = 60

    # Keep-alive self-ping — Render free tier idles out after ~15 min with no
    # inbound traffic, and cold starts (~50-90s) make health checks time out
    # (curl 000). Ping our own public URL on an interval so the service stays
    # warm. Only runs when the RENDER env var is present (auto-set by Render),
    # so local dev and tests never hit prod. Set SELF_PING_URL="" to disable.
    SELF_PING_URL: str = "https://api.bargainhuntrs.com/health"
    SELF_PING_INTERVAL_MINUTES: int = 10

    # Deal posting (X / social media)
    MAX_DEALS_PER_CYCLE: int = 5          # Max deals posted per scrape cycle
    POST_INTERVAL_MINUTES: int = 90       # How often the deal scrape + posting loop runs
    MIN_DEAL_SCORE_TO_POST: float = 15.0  # Minimum deal score required to post

    # Coupon Scraping
    COUPON_AUTO_SCRAPE: bool = True
    COUPON_SCRAPE_INTERVAL_HOURS: int = 6

    # Real-estate listing refresh
    PROPERTY_AUTO_REFRESH: bool = True
    PROPERTY_REFRESH_INTERVAL_HOURS: int = 24

    # Dropship group-buy integrity gates. The seeded catalog is illustrative
    # deal-sheet data, not a verified supplier offer; real-money commits stay
    # disabled until procurement, fulfillment, title, tax, and counsel review
    # are complete. Demo rows may be shown only when explicitly labeled.
    DROPSHIP_DEMO_MODE: bool = False
    DROPSHIP_PURCHASES_ENABLED: bool = False

    # ─── Notification Channels ────────────────────────────────────────────

    # Discord
    DISCORD_WEBHOOK_URL: str = ""

    # Telegram
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHANNEL_ID: str = ""  # e.g. @bargainhuntrs_deals or -1001234567890

    # X.com (Twitter)
    TWITTER_API_KEY: str = ""
    TWITTER_API_SECRET: str = ""
    TWITTER_ACCESS_TOKEN: str = ""
    TWITTER_ACCESS_TOKEN_SECRET: str = ""

    # Facebook
    FACEBOOK_PAGE_ACCESS_TOKEN: str = ""
    FACEBOOK_PAGE_ID: str = ""

    # Instagram (via Meta Graph API — requires linked IG Business account)
    INSTAGRAM_BUSINESS_ACCOUNT_ID: str = ""  # IG business account ID from Graph API

    # Telnyx (SMS deal alerts — Hunter tier)
    TELNYX_API_KEY: str = ""
    TELNYX_FROM_NUMBER: str = ""
    TELNYX_MESSAGING_PROFILE_ID: str = ""
    TELNYX_PUBLIC_KEY: str = ""
    TELNYX_VERIFY_PROFILE_ID: str = ""

    # Firebase Cloud Messaging (push notifications)
    FIREBASE_PROJECT_ID: str = ""
    FIREBASE_CLIENT_EMAIL: str = ""
    FIREBASE_PRIVATE_KEY: str = ""

    # Notification settings
    NOTIFY_MIN_PROFIT: float = 5.0  # Only notify on deals with >= $5 net profit
    NOTIFY_GLITCH_IMMEDIATE: bool = True  # Send glitch alerts immediately to all channels

    # Price Monitoring
    USER_AGENT: str = "Mozilla/5.0 (compatible; BargainHuntrs/1.0; +https://bargainhuntrs.com)"

    # Scraper settings
    SCRAPER_RATE_LIMIT_SECONDS: float = 2.0  # Delay between requests to same domain
    SCRAPER_MAX_RETRIES: int = 3
    SCRAPER_PROXY_URL: str = ""  # Optional proxy for scraping (http://user:pass@host:port)

    # Keepa API (Amazon price history)
    KEEPA_API_KEY: str = ""

    # Reseller extension (Lens) — sold-comps vendor + quota policy
    COMPSAPI_KEY: str = ""
    COMPSAPI_BASE_URL: str = "https://api.compsapi.com"
    COMPS_CACHE_TTL_HOURS: int = 24
    COMPS_NEGATIVE_TTL_HOURS: int = 4
    # quota governor — the free tier died mid-December because scans bypassed
    # the shared cache and burned upstream directly. Monthly caps (UTC month);
    # tune after checking the vendor dashboard — defaults are deliberately
    # conservative. Interactive consumers (extension/marketplace, a human is
    # waiting) share everything the scan class doesn't use.
    # verified upstream 2026-12-31: free tier is 100 req/month total (owner
    # decision pending on the $29 paid plan — the NEEDS_HUMAN entry is right
    # that 100/month cannot carry a production platform; until then the
    # governor's job is making every single call count). 95 leaves measurement
    # headroom; scans get a strict minority so humans always win.
    COMPS_MONTHLY_TOTAL_CAP: int = 95
    COMPS_MONTHLY_SCAN_CAP: int = 25
    EXTENSION_ANALYZE_RATE_PER_MIN: int = 10


    # eBay API (Browse API for sold listings)
    EBAY_CLIENT_ID: str = ""
    EBAY_CLIENT_SECRET: str = ""

    # Affiliate IDs
    AMAZON_ASSOCIATES_TAG: str = ""  # e.g. "bargainhuntrs-20"
    EBAY_PARTNER_NETWORK_ID: str = ""  # eBay Partner Network campaign ID
    WALMART_AFFILIATE_ID: str = ""  # Walmart affiliate ID
    TARGET_AFFILIATE_ID: str = ""  # Target affiliate ID
    BESTBUY_AFFILIATE_ID: str = ""  # Best Buy affiliate ID
    RAKUTEN_AFFILIATE_ID: str = ""  # Rakuten/Legacy affiliate ID

    # Impact (affiliate network for real promo codes)
    IMPACT_ACCOUNT_SID: str = ""  # Impact Account SID (username for API auth)
    IMPACT_AUTH_TOKEN: str = ""  # Impact Auth Token (password for API auth)
    IMPACT_PROGRAM_IDS: str = ""  # Comma-separated Impact program IDs to fetch coupons from

    # X (Twitter) API credentials for auto-posting deals
    X_CONSUMER_KEY: str = ""
    X_CONSUMER_SECRET: str = ""
    X_ACCESS_TOKEN: str = ""
    X_ACCESS_TOKEN_SECRET: str = ""

    # X (Twitter) API v2 — engagement automation (likes, replies, follows)
    X_BEARER_TOKEN: str = ""        # App-only bearer token for search endpoints
    # X_ACCESS_TOKEN reused above for posting replies / likes / follows (user context)
    X_USER_ID: str = ""             # Our @bargain4huntrs X user ID
    ENGAGEMENT_ENABLED: bool = False  # Off by default; enable when tokens are set
    ENGAGEMENT_MAX_LIKES: int = 15
    ENGAGEMENT_MAX_REPLIES: int = 5
    ENGAGEMENT_MAX_FOLLOWS: int = 5

    # Make.com webhook URL for X auto-posting via Buffer
    # Create a scenario: Webhook → Buffer → X
    # Set this to the webhook URL from Make.com
    MAKE_WEBHOOK_URL: str = ""

    # Buffer API for direct X posting (preferred over Make.com)
    BUFFER_API_KEY: str = ""
    BUFFER_CHANNEL_ID: str = ""        # X/Twitter
    BUFFER_IG_CHANNEL_ID: str = ""     # Instagram
    BUFFER_FB_CHANNEL_ID: str = ""     # Facebook
    BUFFER_ORG_ID: str = ""
    BUFFER_MAX_QUEUE: int = 10         # Buffer free plan limit for scheduled posts

    # Buffer daily publishing schedule (comma-separated HH:MM values)
    BUFFER_POST_TIMES: str = "09:00,13:00,17:00"
    BUFFER_POST_TIMEZONE: str = "America/New_York"
    BUFFER_POSTS_PER_WINDOW: int = 1

    # ─── Direct Social Posting (bypass Buffer) ───────────────────────
    # X/Twitter direct API v2 (free tier: 1,500 posts/month)
    # Get credentials: https://developer.x.com/en/portal/dashboard
    X_API_KEY: str = ""
    X_API_SECRET: str = ""
    X_ACCESS_TOKEN: str = ""
    X_ACCESS_TOKEN_SECRET: str = ""
    X_BEARER_TOKEN: str = ""
    # OAuth 2.0 (preferred — no need for Consumer Key/Secret)
    X_OAUTH2_ACCESS_TOKEN: str = ""
    X_OAUTH2_REFRESH_TOKEN: str = ""
    X_CLIENT_ID: str = ""
    X_DIRECT_ENABLED: str = ""  # Set to "true" to enable direct X posting (requires X API credits)

    # Reddit API (free, instant approval)
    # Get credentials: https://www.reddit.com/prefs/apps (create "script" app)
    REDDIT_CLIENT_ID: str = ""
    REDDIT_CLIENT_SECRET: str = ""
    REDDIT_USERNAME: str = ""
    REDDIT_PASSWORD: str = ""
    REDDIT_USER_AGENT: str = "bargainhuntrs/1.0"
    REDDIT_SUBREDDITS: str = "deals,buildapcsales,DealsReddit"

    # Discord webhooks (comma-separated for multiple channels)
    # Setup: Discord server → Channel Settings → Integrations → Webhooks
    DISCORD_WEBHOOK_URL: str = ""
    # Optional: Cloudflare Worker proxy URL to bypass Discord's IP ban on Render
    # Deploy the worker from cloudflare-worker/discord-proxy.js
    DISCORD_PROXY_URL: str = ""

    # Pinterest API v5 (free, instant approval)
    # Get credentials: https://developers.pinterest.com/
    PINTEREST_ACCESS_TOKEN: str = ""
    PINTEREST_BOARD_ID: str = ""
    PINTEREST_REFRESH_TOKEN: str = ""
    PINTEREST_APP_ID: str = ""
    PINTEREST_APP_SECRET: str = ""

    # Fallback image used when a deal has no/invalid image URL
    FALLBACK_IMAGE_URL: str = "https://www.bargainhuntrs.com/logos/profile-icon-dark.png"

    # Impact.com Affiliate API
    IMPACT_ACCOUNT_SID: str = ""
    IMPACT_AUTH_TOKEN: str = ""

    # Affiliate Network Credentials
    # Rakuten Advertising (https://pubhelp.rakutenadvertising.com)
    RAKUTEN_WEBSERVICES_TOKEN: str = ""
    RAKUTEN_SECURITY_TOKEN: str = ""
    # Rakuten Developer Portal OAuth app — required for api.linksynergy.com
    # (the legacy webservices token no longer authenticates the coupon feed).
    # scope = the publisher Site ID (SID), e.g. 4758601.
    RAKUTEN_CLIENT_ID: str = ""
    RAKUTEN_CLIENT_SECRET: str = ""
    RAKUTEN_SITE_ID: str = ""

    # Awin (https://ui.awin.com/publisher-signup/en)
    AWIN_API_TOKEN: str = ""
    AWIN_PUBLISHER_ID: str = ""
    # Comma-separated ISO Alpha-2 country codes — fetch_awin_promotions keeps
    # only promos whose advertiser primaryRegion is in this list (the feed is
    # EU/IT-heavy but bargainhuntrs.com is a US site).
    AWIN_REGIONS: str = "US"
    # Pages of 200 scanned per promo type per fetch — the promotions endpoint
    # ignores advertiser filters, so joined promos are found by paginating.
    AWIN_PROMO_MAX_PAGES: str = "25"

    # CJ Affiliate (https://signup.cj.com)
    CJ_ACCESS_TOKEN: str = ""
    CJ_WEBSITE_ID: str = ""

    # Skimlinks (https://signup.skimlinks.com/en)
    SKIMLINKS_PRODUCT_KEY: str = ""
    SKIMLINKS_CLIENT_ID: str = ""
    SKIMLINKS_CLIENT_SECRET: str = ""

    # ─── AI / LLM (OpenAI-compatible) ─────────────────────────────────────
    # Powers the deal copilot, AI deal verdicts, arbitrage advice, and
    # listing description generation. Any OpenAI-compatible endpoint works
    # (OpenAI, Groq, Together, a local vLLM/Ollama server, ...). When
    # AI_API_KEY is empty every AI endpoint returns 503 and callers degrade
    # gracefully — the key is never logged.
    AI_BASE_URL: str = "https://api.openai.com/v1"
    AI_API_KEY: str = ""
    AI_MODEL: str = "gpt-4o-mini"
    AI_TIMEOUT_SECONDS: float = 30.0

    # Niche categories for deal scanning
    NICHES: List[str] = [
        "electronics",
        "tools_home_improvement",
        "outdoor_garden",
        "toys_games",
        "kitchen_dining",
        "sports_fitness",
        "beauty_personal_care",
        "baby_nursery",
        "pet_supplies",
        "video_games",
    ]

    # Render sets PORT automatically; Railway vars kept for backward compat.
    # Local default 4040; oracle: si-gateway 4030, LIVE bargain-api 4035, Reid 4011.
    PORT: int = 4040
    RAILWAY_ENVIRONMENT: Optional[str] = None  # legacy, no longer used on Render
    RAILWAY_PROJECT_NAME: Optional[str] = None  # legacy, no longer used on Render
    RAILWAY_SERVICE_NAME: Optional[str] = None  # legacy, no longer used on Render
    
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")


settings = Settings()
