from sqlalchemy import Column, String, DateTime, Date, Numeric, Boolean, JSON, ForeignKey, Integer, LargeBinary, Float, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship, validates
from app.db.session import Base
import uuid
from datetime import datetime


class AuthSession(Base):
    """Server-side refresh-token session for multi-device auth.

    The legacy single users.refresh_token column made every new login
    invalidate the previous device. Sessions are keyed by a hash of the
    refresh token instead — raw tokens are never stored server-side.
    """
    __tablename__ = "auth_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    refresh_token_hash = Column(String(64), nullable=False, unique=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    revoked_at = Column(DateTime)
    last_used_at = Column(DateTime)
    user_agent = Column(String(300))
    ip_address = Column(String(64))
    # Extension session metadata — nullable so pre-extension rows stay valid.
    # client_type: web|mobile|extension|unknown; generation increments on
    # every extension refresh rotation so reuse of an old token is detectable.
    client_type = Column(String(20), default="web")
    device_label = Column(String(160))
    generation = Column(Integer, default=0)


class PasswordResetToken(Base):
    """One-time password-reset token ledger.

    Reset links are bearer credentials, so the JWT alone is not enough: a link
    that remains valid for an hour must not be replayable after it is used.
    Only the token id (jti) is stored server-side — never the raw token.
    """
    __tablename__ = "password_reset_tokens"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    jti = Column(String(64), nullable=False, unique=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    used_at = Column(DateTime)
    revoked_at = Column(DateTime)


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    first_name = Column(String(100))
    last_name = Column(String(100))
    role = Column(String(50), default="customer")
    is_active = Column(Boolean, default=True)
    subscription_tier = Column(String(50), default="free")
    stripe_customer_id = Column(String(255))
    stripe_subscription_id = Column(String(255))
    refresh_token = Column(String(255))
    phone_number = Column(String(20))  # For SMS alerts (Hunter tier)
    email_verified = Column(Boolean, default=False)
    phone_verified = Column(Boolean, default=False)

    # Notification preferences
    email_deal_alerts = Column(Boolean, default=True)
    price_drop_alerts_enabled = Column(Boolean, default=True)  # master switch for watched-deal price-drop emails
    sms_deal_alerts = Column(Boolean, default=False)  # Hunter only
    discord_alerts = Column(Boolean, default=False)
    telegram_alerts = Column(Boolean, default=False)
    push_notifications = Column(Boolean, default=False)
    fcm_token = Column(String(500))  # Firebase Cloud Messaging token for web push
    weekly_digest = Column(Boolean, default=True)
    glitch_alerts = Column(Boolean, default=True)
    # User-controlled alert limits — 0/None means no personal cap or quiet
    # hours. Quiet hours are evaluated in alert_timezone (IANA name; UTC if unset).
    alert_max_per_day = Column(Integer, default=0)
    quiet_start_hour = Column(Integer)
    quiet_end_hour = Column(Integer)
    alert_timezone = Column(String(64))

    # WebAuthn / passkey fields
    credential_id = Column(String(255))
    public_key = Column(LargeBinary)
    sign_count = Column(Integer, default=0)
    aaguid = Column(String(255))
    # Niche subscriptions — users pick which categories they want alerts for.
    # Empty/None means "all niches".
    subscribed_niches = Column(ARRAY(String), default=list)
    # Gamification: Aura points for submitting deals, getting upvotes, daily login
    aura_points = Column(Integer, default=0)
    aura_tier = Column(String(20), default="hunter")  # hunter, elite, goat
    last_login_at = Column(DateTime)  # For daily login streak tracking
    login_streak = Column(Integer, default=0)  # Consecutive days logged in
    # Seller portal
    is_verified_seller = Column(Boolean, default=False)
    seller_store_name = Column(String(255))
    seller_website = Column(String(1000))

    # Referral program
    referral_code = Column(String(20), unique=True, nullable=True, index=True)
    referred_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True)
    referral_count = Column(Integer, default=0)

    # Public handle shown anywhere a user is identified to OTHER users
    # (leaderboard, community threads, feature board). Nullable — the
    # display_name property falls back to the email local-part so existing
    # rows are safe before the backfill lands.
    nickname = Column(String(60))

    # Self-service account deletion (DELETE /api/v1/auth/me) — anonymize, not
    # hard-delete: ~20 tables carry users.id FKs without cascade, so the row
    # stays tombstoned. Column added lazily via ensure_privacy_schema + 039.
    deleted_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    subscriptions = relationship("Subscription", back_populates="user", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="user", cascade="all, delete-orphan")
    watchlist_items = relationship("WatchlistItem", back_populates="user", cascade="all, delete-orphan")
    resale_listings = relationship("ResaleListing", back_populates="user", cascade="all, delete-orphan")
    submitted_deals = relationship(
        "UserSubmittedDeal",
        back_populates="user",
        cascade="all, delete-orphan",
        foreign_keys="UserSubmittedDeal.user_id",
    )
    referred_by_user = relationship("User", remote_side="User.id", foreign_keys=[referred_by])
    referral_claims = relationship("ReferralClaim", foreign_keys="ReferralClaim.referrer_id", back_populates="referrer", cascade="all, delete-orphan")

    @property
    def is_admin(self) -> bool:
        """Role-derived admin flag used by legacy admin checks.

        The canonical authorization field is users.role; do not add a
        parallel mutable boolean or admin state can drift.
        """
        return (self.role or "").lower() == "admin"

    @property
    def full_name(self) -> str:
        parts = [self.first_name, self.last_name]
        return " ".join(p for p in parts if p) or self.email

    @property
    def display_name(self) -> str:
        """Public-safe handle — NEVER returns the full email address.

        Fallback chain: nickname -> email local-part -> "Hunter".
        Use this anywhere user identity is shown to other users or
        anonymous visitors (leaderboards, threads, comments, feature
        board, winner announcements). `full_name` must only be used in
        first-party contexts (the user's own emails, admin CRM, auth).
        """
        nickname = (self.nickname or "").strip()
        if nickname:
            return nickname
        if self.email and "@" in self.email:
            local = self.email.split("@", 1)[0].strip()
            if local:
                return local[:60]
        return "Hunter"


class PushDeviceToken(Base):
    """One push registration per browser/device installation.

    The legacy users.fcm_token column can only hold one token, so enabling push
    on a phone silently disabled push on the user's browser (and vice versa).
    This ledger is the authoritative multi-device registration table; the
    legacy column is kept only as a backwards-compatible mirror during rollout.
    """
    __tablename__ = "push_device_tokens"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    token = Column(String(500), nullable=False, unique=True, index=True)
    platform = Column(String(40))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_seen_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    revoked_at = Column(DateTime)


class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    stripe_subscription_id = Column(String(255), unique=True)
    status = Column(String(50))
    tier = Column(String(50))
    current_period_end = Column(DateTime)
    cancel_at_period_end = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="subscriptions")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    type = Column(String(50), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(String)
    source_url = Column(String(500))
    potential_profit = Column(Numeric(10, 2))
    status = Column(String(50), default="pending")
    sent_at = Column(DateTime)
    is_read = Column(Boolean, default=False)
    read_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="alerts")


class PriceSnapshot(Base):
    __tablename__ = "price_snapshots"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    item_id = Column(String(255), nullable=False, index=True)
    retailer = Column(String(100), nullable=False)
    price = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="USD")
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)


class WatchlistItem(Base):
    __tablename__ = "watchlist_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    item_name = Column(String(255), nullable=False)
    target_price = Column(Numeric(10, 2))
    current_price = Column(Numeric(10, 2))
    retailers = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="watchlist_items")


class ResaleListing(Base):
    """A resale pricing assistant entry.

    Tracks an item a user bought (typically via an ArbitrageDeal) to flip on
    a resale platform (eBay, etc.), and periodically compares their asking
    price against competitor pricing to suggest an adjustment — the same
    idea as a marketplace "repricer," applied to arbitrage resale rather
    than an existing seller catalog.
    """
    __tablename__ = "resale_listings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    source_deal_id = Column(UUID(as_uuid=True), ForeignKey("arbitrage_deals.id"), nullable=True)

    title = Column(String(500), nullable=False)
    search_query = Column(String(500))  # query used to find comps, defaults to title
    sell_platform = Column(String(50), default="ebay")

    buy_price = Column(Numeric(10, 2))  # what the user paid (for margin protection)
    our_price = Column(Numeric(10, 2), nullable=False)  # current asking price
    min_price = Column(Numeric(10, 2))  # floor — never suggest going below this

    competitor_price = Column(Numeric(10, 2))  # last-seen market/competitor price
    suggested_price = Column(Numeric(10, 2))  # our recommended new price
    suggestion_reason = Column(String(255))

    status = Column(String(20), default="active")  # active, sold, archived
    last_checked_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="resale_listings")


class WaitlistEntry(Base):
    __tablename__ = "waitlist_entries"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    plan = Column(String(255))
    source = Column(String(255))
    message = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)


class ArbitrageDeal(Base):
    """Detected arbitrage opportunity between buy/sell platforms."""
    __tablename__ = "arbitrage_deals"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    asin = Column(String(100), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    image_url = Column(String(1000))
    buy_url = Column(Text)
    buy_platform = Column(String(50), default="amazon")
    retailer = Column(String(100), default="amazon", index=True)  # amazon, home_depot, ace_hardware, corsair, etc.
    deal_source = Column(String(20), default="online")  # online, in_store
    buy_price = Column(Numeric(10, 2), nullable=False)
    sell_platform = Column(String(50), default="ebay")
    sell_price = Column(Numeric(10, 2), nullable=False)
    historical_avg = Column(Numeric(10, 2))
    discrepancy = Column(Numeric(5, 4))  # Percentage as decimal (0.50 = 50%)
    deal_tier = Column(String(20), default="arbitrage")  # glitch, clearance, arbitrage, watch
    net_profit = Column(Numeric(10, 2))
    roi = Column(Numeric(5, 4))  # 0.25 = 25%
    total_costs = Column(Numeric(10, 2))
    platform_fee = Column(Numeric(10, 2))
    bsr = Column(Integer)
    category = Column(String(100))
    niche = Column(String(50), nullable=True, index=True)  # electronics, tools, etc.
    is_profitable = Column(Boolean, default=False)
    score = Column(Numeric(10, 4), default=0)  # Composite deal quality score
    status = Column(String(50), default="active")  # active, alerted, expired, rejected, archived
    dead_report_count = Column(Integer, default=0)  # crowd "dead deal" reports; auto-archive at threshold
    detected_at = Column(DateTime, default=datetime.utcnow, index=True)
    alerted_at = Column(DateTime)
    archived_at = Column(DateTime, index=True)  # set when status -> archived; row deleted 90d after
    created_at = Column(DateTime, default=datetime.utcnow)

    @validates("category")
    def _clamp_category(self, key, value):
        # Merchant feed taxonomies can be much deeper than the varchar(100)
        # column. Preserve the useful prefix instead of losing the whole deal
        # to a StringDataRightTruncation error at insert/update time.
        if isinstance(value, str) and len(value) > 100:
            return value[:100].rstrip("> ")
        return value


class SavedDeal(Base):
    """A deal the user bookmarked for later — the 'clip' feature.

    Synced server-side so saved deals follow the account across devices.
    The deal's own status column tells the UI whether it's still live —
    expired/archived deals render as such instead of silently vanishing
    (or worse, looking buyable).
    """
    __tablename__ = "saved_deals"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("arbitrage_deals.id"), nullable=False, index=True)
    saved_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (UniqueConstraint("user_id", "deal_id", name="uq_saved_deals_user_deal"),)


class DealWatch(Base):
    """A user watching a deal for price drops — the retention loop.

    target_price NULL means "alert on any drop"; otherwise only when the
    new price lands at or below the target.
    """
    __tablename__ = "deal_watches"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("arbitrage_deals.id"), nullable=False, index=True)
    target_price = Column(Numeric(10, 2))
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (UniqueConstraint("user_id", "deal_id", name="uq_deal_watches_user_deal"),)


class PriceDropNotification(Base):
    """One detected price drop for one watcher — the email queue.

    Detection writes rows with status 'pending' at ingestion time; the flush
    loop batches a user's pending rows into one email (max one alert email
    per user per day) and marks them sent. Status: pending|sent|failed.
    """
    __tablename__ = "price_drop_notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("arbitrage_deals.id"), nullable=False, index=True)
    watch_id = Column(UUID(as_uuid=True), ForeignKey("deal_watches.id", ondelete="SET NULL"), nullable=True)
    old_price = Column(Numeric(10, 2), nullable=False)
    new_price = Column(Numeric(10, 2), nullable=False)
    status = Column(String(20), default="pending", index=True)  # pending|sent|failed
    attempts = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    sent_at = Column(DateTime)


class StoreWatch(Base):
    """A user watching a retailer/store for newly ingested deals.

    ``retailer`` is always the canonical retailer key produced by
    ``canonicalize_retailer`` (``best_buy``, ``home_depot``…), never the
    hyphenated public URL slug or a network-specific campaign label.
    """
    __tablename__ = "store_watches"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    retailer = Column(String(100), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (UniqueConstraint("user_id", "retailer", name="uq_store_watches_user_retailer"),)


class StoreMatchNotification(Base):
    """One newly ingested retailer deal queued for one store watcher.

    Rows are written at deal-ingest time and flushed by the same batched
    watch-digest machinery as price drops — never one email per deal.
    Status: pending|sent|failed.
    """
    __tablename__ = "store_match_notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("arbitrage_deals.id"), nullable=False, index=True)
    watch_id = Column(UUID(as_uuid=True), ForeignKey("store_watches.id", ondelete="SET NULL"), nullable=True)
    retailer = Column(String(100), nullable=False, index=True)
    status = Column(String(20), default="pending", index=True)  # pending|sent|failed
    attempts = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    sent_at = Column(DateTime)

    __table_args__ = (UniqueConstraint("user_id", "deal_id", name="uq_store_match_user_deal"),)


class ScanRun(Base):
    """Track scan runs for monitoring and deduplication."""
    __tablename__ = "scan_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scan_type = Column(String(50), default="amazon_ebay")  # amazon_ebay, walmart_ebay, etc.
    products_scanned = Column(Integer, default=0)
    deals_found = Column(Integer, default=0)
    deals_alerted = Column(Integer, default=0)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)
    status = Column(String(50), default="running")  # running, completed, failed
    error = Column(String)


class CouponCode(Base):
    """Scraped coupon / promo code for a retailer."""
    __tablename__ = "coupon_codes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = Column(String(100), nullable=False, index=True)
    retailer = Column(String(100), nullable=False, index=True)  # amazon, walmart, target, etc.
    title = Column(String(500), nullable=False)
    description = Column(String)
    discount_type = Column(String(20), default="percentage")  # percentage, fixed, free_shipping
    discount_value = Column(Numeric(10, 2), default=0)  # percentage (e.g. 20 = 20%) or dollar amount
    min_purchase = Column(Numeric(10, 2))  # minimum order amount required
    max_discount = Column(Numeric(10, 2))  # cap on discount for percentage codes
    category = Column(String(100))  # electronics, home, etc. (nullable = any)
    product_url = Column(String(1000))  # specific product URL if applicable
    source = Column(String(100), default="scraped")  # scraped, manual, api
    source_url = Column(String(1000))  # where we scraped it from
    expires_at = Column(DateTime, index=True)
    verified = Column(Boolean, default=False)
    verified_at = Column(DateTime)
    times_used = Column(Integer, default=0)
    success_count = Column(Integer, default=0)
    fail_count = Column(Integer, default=0)
    status = Column(String(20), default="active")  # active, expired, used_up, unverified, pending
    scraped_at = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    # User-submitted coupon fields
    submitted_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    submitted_at = Column(DateTime, nullable=True)


class NotificationLog(Base):
    """Track deal notifications sent to each channel."""
    __tablename__ = "notification_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("arbitrage_deals.id"), nullable=True)
    asin = Column(String(100), index=True)  # non-Amazon pseudo-ids (impact_*, awin_*) run 24-36 chars
    channel = Column(String(50), nullable=False)  # discord, telegram, twitter, facebook, sms, email, dashboard
    recipient = Column(String(255))  # phone number, chat id, handle, email
    message = Column(String)
    status = Column(String(20), default="pending")  # pending, sent, failed
    error = Column(String)
    sent_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)


class AffiliateClick(Base):
    """Tracks outbound clicks on affiliate links for conversion/revenue analytics."""
    __tablename__ = "affiliate_clicks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("arbitrage_deals.id"), nullable=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    retailer = Column(String(50))  # amazon, ebay, walmart, etc.
    original_url = Column(Text)
    affiliate_url = Column(Text)
    asin = Column(String(100), nullable=True, index=True)  # impact_*/affiliate pseudo-ids exceed 20 chars — varchar(20) silently killed click rows on commit
    clicked_at = Column(DateTime, default=datetime.utcnow, index=True)
    converted = Column(Boolean, default=False)  # Updated later via affiliate API
    commission_earned = Column(Float, default=0.0)
    # Enriched click metadata (added in 024_add_affiliate_click_columns)
    user_agent = Column(Text, nullable=True)
    referrer = Column(Text, nullable=True)
    ip_hash = Column(String(64), nullable=True)  # SHA-256 of IP for privacy


class UserSubmittedDeal(Base):
    """Deal submitted by a community member (user-submitted content)."""
    __tablename__ = "user_submitted_deals"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    url = Column(String(1000), nullable=False)
    image_url = Column(String(1000))
    retailer = Column(String(100), nullable=False)
    original_price = Column(Numeric(10, 2))
    sale_price = Column(Numeric(10, 2))
    discount_percent = Column(Float)  # calculated or user-provided
    category = Column(String(100))
    description = Column(Text)
    # Moderation: pending → approved/rejected
    status = Column(String(20), default="pending", index=True)  # pending, approved, rejected
    rejection_reason = Column(String(500))
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime)
    # Voting
    upvotes = Column(Integer, default=0)
    downvotes = Column(Integer, default=0)
    score = Column(Integer, default=0)  # upvotes - downvotes
    # When approved, link to the ArbitrageDeal created from it
    promoted_deal_id = Column(UUID(as_uuid=True), ForeignKey("arbitrage_deals.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    user = relationship("User", back_populates="submitted_deals", foreign_keys=[user_id])


class DealVote(Base):
    """Vote on a user-submitted deal (upvote or downvote)."""
    __tablename__ = "deal_votes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("user_submitted_deals.id"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    vote = Column(Integer, nullable=False)  # 1 = upvote, -1 = downvote
    created_at = Column(DateTime, default=datetime.utcnow)

    # Ensure one vote per user per deal
    __table_args__ = (
        UniqueConstraint("deal_id", "user_id", name="uq_deal_vote_user"),
    )


class VoucherWinner(Base):
    """Monthly $100 voucher draw winner, weighted by Aura points."""
    __tablename__ = "voucher_winners"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    month = Column(String(7), nullable=False, index=True)  # YYYY-MM format
    prize_amount = Column(Numeric(10, 2), default=100)
    aura_points_at_draw = Column(Integer)  # User's Aura when they won
    drawn_at = Column(DateTime, default=datetime.utcnow)
    paid_at = Column(DateTime)
    status = Column(String(20), default="pending")  # pending, paid, cancelled


class SellerSubmission(Base):
    """Coupon code or price drop submitted by a verified seller."""
    __tablename__ = "seller_submissions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    seller_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    submission_type = Column(String(20), nullable=False)  # coupon_code, price_drop
    # Common fields
    title = Column(String(500), nullable=False)
    url = Column(String(1000), nullable=False)
    retailer = Column(String(100), nullable=False)
    image_url = Column(String(1000))
    category = Column(String(100))
    description = Column(Text)
    # Coupon-specific
    coupon_code = Column(String(100))
    discount_type = Column(String(20))  # percentage, fixed, free_shipping
    discount_value = Column(Numeric(10, 2))
    expires_at = Column(DateTime)
    # Price drop-specific
    original_price = Column(Numeric(10, 2))
    sale_price = Column(Numeric(10, 2))
    # Moderation
    status = Column(String(20), default="pending", index=True)  # pending, approved, rejected
    # Showcase rows — seeded demo inventory so the seller portal never renders
    # empty. Surfaced by GET /seller/showcase and labeled "Demo" in the UI.
    is_demo = Column(Boolean, default=False, index=True)
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime)
    # When approved, link to created deal/coupon
    promoted_deal_id = Column(UUID(as_uuid=True), ForeignKey("arbitrage_deals.id"), nullable=True)
    promoted_coupon_id = Column(UUID(as_uuid=True), ForeignKey("coupon_codes.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class MarketplaceItem(Base):
    """The marketplace atomic unit — a partner-listed item sold through the
    feed-first marketplace (vision doc 2026-12-30). Partners hold inventory
    and ship; we are the sales channel + merchant-facing layer.

    Two inventory types: one_of_one (the reseller soul — scarcity as a
    conversion weapon) and commodity (multi-seller, buy-box when density
    exists in v2). Pricing is comps-validated at listing time — the oracle
    is public on the listing (radical transparency as trust)."""
    __tablename__ = "marketplace_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    seller_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)

    inventory_type = Column(String(20), nullable=False, default="one_of_one")  # one_of_one, commodity
    title = Column(String(500), nullable=False)
    description = Column(Text)
    category = Column(String(100), index=True)
    condition = Column(String(40))  # new, like_new, good, fair, for_parts
    photos = Column(JSON, default=list)  # up to 4 — the 4-photo standard; no stock-only unique finds
    video_url = Column(String(500))  # optional motion — the TikTok-native card
    voiceover_url = Column(String(500))  # the seller's own voice describing the find
    # commodity variants — [{"label": "Blue / Large", "attrs": {"color": "blue", "size": "L"},
    # "price": 29.99, "quantity": 5, "sku": "optional"}]. owner directive 2026-12-31: listed
    # variants. one-of-one items never carry variants; commodity items can.
    variants = Column(JSON, default=list)
    quantity = Column(Integer, default=1, nullable=False)

    price = Column(Numeric(10, 2), nullable=False)
    # comps oracle — the transparency weapon, shown publicly on the listing
    comps_median = Column(Numeric(10, 2))
    comps_p25 = Column(Numeric(10, 2))
    comps_p75 = Column(Numeric(10, 2))
    comps_count = Column(Integer)
    comps_checked_at = Column(DateTime)
    comps_query = Column(String(500))

    # lifecycle: draft → pending_review → live → sold / delisted.
    # fix-before-strike per vision: policy issues notify + correction window,
    # never silent removal.
    status = Column(String(20), default="draft", index=True)
    status_note = Column(String(500))  # correction instructions when flagged

    # economics snapshot at listing time — commission machinery lands with
    # the order pipeline; the rate is frozen per item so a later rate change
    # never rewrites live deals under a seller
    commission_rate = Column(Numeric(4, 3))  # e.g. 0.10 — owner sets the number
    boosted_until = Column(DateTime)  # flat-fee boost promotion, v1 simple

    # auction machinery — the anti-TikTok LIVE format: persistent feed-native
    # auctions where every bid carries the comp overlay. TikTok auctions die
    # with the stream; ours ARE the marketplace. sale_format: buy_now (default)
    # or auction. one-of-one finds are natural auction inventory — scarcity
    # with transparent comps is the anti-hype positioning.
    sale_format = Column(String(12), default="buy_now", nullable=False)  # buy_now, auction
    auction_start_bid = Column(Numeric(10, 2))
    auction_duration_hours = Column(Integer)  # seller-set at listing; end computed at publish
    auction_end_at = Column(DateTime, index=True)
    drop_at = Column(DateTime, index=True)  # scheduled drop — visible as teaser, buyable at zero
    auction_extended_count = Column(Integer, default=0)  # anti-snipe extensions applied

    # supplier linkage — house-sourced commodity inventory (CJ dropshipping).
    # Frozen at listing time: the margin truth survives even if the supplier's
    # price moves later. v1 fulfillment is concierge-manual (an operator places
    # the CJ order per sale) — premature automation is the portfolio disease.
    supplier = Column(String(40))            # e.g. "cj_dropshipping"
    supplier_pid = Column(String(80))        # CJ product id
    supplier_vid = Column(String(80))        # CJ variant id — variant level or nothing
    supplier_cost = Column(Numeric(10, 2))   # frozen cost per unit at listing time
    supplier_freight = Column(Numeric(10, 2))  # frozen freight estimate at listing time
    # normalized demand titles this item fulfills (from the selection pipeline's
    # term linkage) — the demand-loop trigger: publishing notifies requesters.
    fulfills_demands = Column(JSON, default=list)

    sold_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    seller = relationship("User", foreign_keys=[seller_id])


class ProductRequestNotification(Base):
    """Dedup log for demand-fulfillment emails — one per user per item, ever.
    Insert-if-absent at publish time; the email sends only when the row is
    genuinely new, so re-publish/delist cycles can't spam a requester."""
    __tablename__ = "product_request_notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    item_id = Column(UUID(as_uuid=True), ForeignKey("marketplace_items.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("user_id", "item_id", name="uq_product_request_notification_user_item"),
    )


class MarketplaceBid(Base):
    """One bid on an auction-format marketplace item. Bids are public by
    design — transparency is the brand (the anti-TikTok: no hype-vacuum
    bidding). The winning bid at close creates the order unpaid; the winner
    has 48h to pay before the sweep cancels and returns the item to draft."""
    __tablename__ = "marketplace_bids"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    item_id = Column(UUID(as_uuid=True), ForeignKey("marketplace_items.id"), nullable=False, index=True)
    bidder_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    amount = Column(Numeric(10, 2), nullable=False)
    # active -> outbid | won | lost | cancelled — denormalized for cheap queries
    state = Column(String(12), default="active", nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    item = relationship("MarketplaceItem", foreign_keys=[item_id])
    bidder = relationship("User", foreign_keys=[bidder_id])


class SellerPayoutAccount(Base):
    """Stripe Connect state for a marketplace partner — the money rail.

    Partners onboard via Stripe Express (stripe_connect.py handles link
    generation). Payouts release after delivery confirmation per vision §7:
    new-partner throttle, delivery-confirmation window, never instant."""
    __tablename__ = "seller_payout_accounts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, unique=True, index=True)
    stripe_account_id = Column(String(64), index=True)  # acct_... once created
    onboarding_complete = Column(Boolean, default=False)
    payouts_enabled = Column(Boolean, default=False)
    # trust machinery — vision §7. throttle lifts after proven orders.
    proven_orders = Column(Integer, default=0)
    throttled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", foreign_keys=[user_id])


class MarketplaceOrder(Base):
    """The marketplace order — buyer pays platform (merchant-of-record layer),
    partner ships, payout releases after delivery confirmation.

    State machine: created -> paid -> dispatched -> delivered -> payout_released
    Branches: cancelled (pre-dispatch), refunded, returned.
    SLA watchdog reads dispatch_deadline — 2 business days per vision §4
    (TikTok-grade SLA as our own standard even off-TikTok)."""
    __tablename__ = "marketplace_orders"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    item_id = Column(UUID(as_uuid=True), ForeignKey("marketplace_items.id"), nullable=False, index=True)
    seller_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    buyer_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True)  # nullable — guest checkout

    # buyer identity for fulfillment — PII used for shipping only, never marketing (legal review #7)
    buyer_email = Column(String(320), nullable=False)
    shipping_address = Column(JSON, nullable=False)  # name/line1/line2/city/state/zip — Stripe-collected

    quantity = Column(Integer, default=1, nullable=False)
    variant_label = Column(String(120))  # buyer's selected variant — frozen on the order like the price

    # economics snapshot — frozen at order time so later rate changes
    # never rewrite live deals (same doctrine as commission_rate on items)
    item_price = Column(Numeric(10, 2), nullable=False)
    shipping_price = Column(Numeric(10, 2), nullable=False, default=0)
    total_price = Column(Numeric(10, 2), nullable=False)
    commission_rate = Column(Numeric(4, 3), nullable=False)
    commission_amount = Column(Numeric(10, 2), nullable=False)
    seller_payout_amount = Column(Numeric(10, 2), nullable=False)  # item+shipping minus commission

    # stripe
    stripe_checkout_session_id = Column(String(120), index=True)
    stripe_payment_intent_id = Column(String(120), index=True)
    stripe_transfer_id = Column(String(120))  # payout transfer to connect account

    # state machine + SLA
    status = Column(String(24), default="created", index=True)
    # created, paid, dispatched, delivered, payout_released, cancelled, refund_pending, refunded, returned
    paid_at = Column(DateTime)
    dispatch_deadline = Column(DateTime, index=True)  # paid + 2 business days — SLA watchdog reads this
    dispatched_at = Column(DateTime)
    delivered_at = Column(DateTime)
    payout_released_at = Column(DateTime)

    # fulfillment
    carrier = Column(String(60))
    tracking_number = Column(String(120))
    origin = Column(String(16), default="buy_now")  # buy_now, auction — drives the 48h unpaid sweep for auction wins
    payment_deadline = Column(DateTime)  # auction wins: winner's 48h pay window — sweep cancels past it
    fulfillment_tier = Column(String(20), default="standard")  # standard, prime_same_day (vision §11 — Atlanta zones)
    prime_delivery_id = Column(String(80))  # Prime delivery-request id when courier-dispatched

    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    item = relationship("MarketplaceItem", foreign_keys=[item_id])


class MarketplaceReturn(Base):
    """The returns engine — vision §5. 30-day any-reason, every seller,
    no exceptions. Returnless refund under the keep-it threshold (shipping
    costs more than the item is worth — Amazon/Walmart economics). Over
    threshold: human-review queue per portfolio rule (nothing auto-fails
    silently to a customer). Refund in hours, not weeks — the service crown."""
    __tablename__ = "marketplace_returns"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id = Column(UUID(as_uuid=True), ForeignKey("marketplace_orders.id"), nullable=False, index=True)
    reason = Column(String(500))
    # structured evidence chain — reason code + buyer photo evidence of item
    # condition at return-request time. works under ANY returns policy ruling:
    # the evidence machinery is policy-neutral; who-pays allocation reads it.
    reason_code = Column(String(32), index=True)
    # not_as_described, damaged, wrong_item, defective, changed_mind, other
    photo_urls = Column(JSON)  # [{url}] buyer-uploaded evidence of condition
    # cost allocation decided at resolution time (or auto by reason_code later):
    return_shipping_paid_by = Column(String(16))  # buyer, seller, platform, None=undecided
    resolution = Column(String(24))  # returnless_refund, return_label, denied
    status = Column(String(24), default="requested", index=True)
    # requested, approved_returnless, label_sent, item_in_transit, received, refunded, denied
    returnless = Column(Boolean, default=False)
    refund_amount = Column(Numeric(10, 2))
    stripe_refund_id = Column(String(120))
    # abuse scoring — serial returners flagged (vision §4 row 7). evidence-based
    buyer_abuse_flag = Column(Boolean, default=False)
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime)
    requested_at = Column(DateTime, default=datetime.utcnow, index=True)
    resolved_at = Column(DateTime)

    order = relationship("MarketplaceOrder", foreign_keys=[order_id])


class MarketplaceBoostPayment(Base):
    """Flat-fee boost — vision §8 v1 simple: fixed price, fixed window,
    Sponsored-labeled in the feed. No auction machinery."""
    __tablename__ = "marketplace_boost_payments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    item_id = Column(UUID(as_uuid=True), ForeignKey("marketplace_items.id"), nullable=False, index=True)
    seller_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    amount = Column(Numeric(10, 2), nullable=False)
    stripe_checkout_session_id = Column(String(120), index=True)
    status = Column(String(20), default="created")  # created, paid, failed
    boost_hours = Column(Integer, default=72)  # flat window — 3 days for v1
    created_at = Column(DateTime, default=datetime.utcnow)
    paid_at = Column(DateTime)


class MarketplacePartner(Base):
    """Partner vetting + throttle state (vision §7). First cohort hand-picked;
    everyone starts in probation with velocity caps and graduates to trusted
    on proven orders — delivered, undisputed. Fix-before-strike: suspension
    carries the reason and correction instructions, never a silent kill."""
    __tablename__ = "marketplace_partners"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, unique=True, index=True)

    status = Column(String(20), default="pending", index=True)  # pending, approved, suspended
    tier = Column(String(20), default="probation")  # probation, trusted
    proven_orders = Column(Integer, default=0, nullable=False)
    dispute_count = Column(Integer, default=0, nullable=False)

    # fix-before-strike paper trail — the difference from Amazon's algorithmic
    # kills is that every state change carries a human-readable reason
    status_note = Column(String(500))
    agreement_version = Column(String(40))
    agreement_accepted_at = Column(DateTime)
    correction_deadline = Column(DateTime)

    applied_at = Column(DateTime, default=datetime.utcnow)
    approved_at = Column(DateTime)
    approved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    suspended_at = Column(DateTime)

    # courier pickup address — Prime same-day integration. null until the
    # seller opts into courier pickup; without it, orders fall back to the
    # standard carrier tier silently (spec: docs/PRIME_SAMEDAY_INTEGRATION.md)
    pickup_street = Column(String(200))
    pickup_city = Column(String(100))
    pickup_state = Column(String(50))
    pickup_zip = Column(String(20))
    pickup_instructions = Column(String(300))  # gate codes, "ring twice", etc.

    user = relationship("User", foreign_keys=[user_id])


class ReferralClaim(Base):
    """Record of a user sign-up that came through another user's referral code."""
    __tablename__ = "referral_claims"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    referrer_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    referee_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, unique=True, index=True)
    referral_code = Column(String(20), nullable=False)
    points_awarded = Column(Integer, default=0)
    claimed_at = Column(DateTime, default=datetime.utcnow)

    referrer = relationship("User", foreign_keys=[referrer_id], back_populates="referral_claims")
    referee = relationship("User", foreign_keys=[referee_id])


class NewsletterSubscriber(Base):
    """Email newsletter subscriber for the daily/weekly deal digest."""
    __tablename__ = "newsletter_subscribers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=True)
    subscribed_at = Column(DateTime, default=datetime.utcnow)
    unsubscribed_at = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)
    source = Column(String(255), nullable=True)


class Property(Base):
    """Distressed / off-market investment property aggregated from public sources.

    Phase 1 real-estate expansion: populated by property_aggregator from
    HUD Home Store (bank REO) and later HomePath/HomeSteps/auction feeds.
    """
    __tablename__ = "properties"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(50), nullable=False, index=True)  # hud_homestore, homepath, ...
    source_id = Column(String(100), nullable=False)  # e.g. HUD case number
    address = Column(String(300), nullable=False)
    city = Column(String(120), index=True)
    state = Column(String(2), index=True)
    zip = Column(String(10), index=True)
    county = Column(String(120))
    address_hash = Column(String(64), index=True)  # normalized address dedup key
    list_price = Column(Numeric(12, 2))
    bedrooms = Column(Numeric(4, 1))
    bathrooms = Column(Numeric(4, 1))
    sqft = Column(Integer)
    year_built = Column(Integer)
    property_type = Column(String(100))
    status = Column(String(50))  # New Listing, Extended, Under Contract, ...
    listing_period = Column(String(50))
    fha_financing = Column(String(50))
    eligible_bidders = Column(String(150))
    list_date = Column(Date)
    bid_open_date = Column(Date)
    period_deadline = Column(Date)
    latitude = Column(Float)
    longitude = Column(Float)
    image_url = Column(String(1000))
    detail_url = Column(String(1000), nullable=False)
    is_active = Column(Boolean, default=True, index=True)
    first_seen_at = Column(DateTime, default=datetime.utcnow)
    last_seen_at = Column(DateTime, default=datetime.utcnow, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("source", "source_id", name="uq_properties_source_source_id"),
    )


class Listing(Base):
    """Generalized auction/marketplace listing aggregated from public sources.

    Covers government surplus (GSA Auctions, GovDeals, ...) now and future
    verticals (vehicles, bullion, collectibles) via the ``category`` column.
    Listings are advertisements hosted on the source platform — we link out
    to detail_url, never broker the transaction.
    """
    __tablename__ = "listings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(50), nullable=False, index=True)  # gsa_auctions, govdeals, ...
    source_id = Column(String(120), nullable=False)  # e.g. GSA lotId or saleNumber/lotNumber
    category = Column(String(50), nullable=False, index=True)  # surplus, vehicle, bullion, ...
    title = Column(String(500), nullable=False)
    description = Column(Text)
    source_category = Column(String(150))  # category label reported by the source
    current_bid = Column(Numeric(14, 2))
    min_bid = Column(Numeric(14, 2))
    num_bids = Column(Integer)
    sale_method = Column(String(50))  # internet, sealed, live, ...
    status = Column(String(50))  # Active, Preview, Closed, ...
    start_date = Column(DateTime)
    end_date = Column(DateTime, index=True)
    city = Column(String(120), index=True)
    state = Column(String(2), index=True)
    zip = Column(String(10))
    country = Column(String(2), default="US")
    image_url = Column(String(1000))
    detail_url = Column(String(1000), nullable=False)
    is_active = Column(Boolean, default=True, index=True)
    first_seen_at = Column(DateTime, default=datetime.utcnow)
    last_seen_at = Column(DateTime, default=datetime.utcnow, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("source", "source_id", name="uq_listings_source_source_id"),
    )


class DealClaim(Base):
    """A deal the user actually bought — the haul / P&L ledger.

    Status flow: bought -> listed -> sold. ``sold_price`` is the real number;
    ``est_*`` fields are the deal's projected values at claim time, used only
    for "potential profit" display — never presented as realized.
    """
    __tablename__ = "deal_claims"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("arbitrage_deals.id"), index=True)  # null = manual entry
    title = Column(String(500), nullable=False)
    image_url = Column(String(1000))
    buy_url = Column(Text)
    buy_platform = Column(String(50))
    sell_platform = Column(String(50))
    quantity = Column(Integer, default=1, nullable=False)
    buy_price = Column(Numeric(10, 2), nullable=False)  # per unit paid
    est_sell_price = Column(Numeric(10, 2))
    est_net_profit = Column(Numeric(10, 2))
    status = Column(String(20), default="bought", nullable=False, index=True)  # bought|listed|sold
    listing_url = Column(String(1000))
    sold_price = Column(Numeric(10, 2))  # per unit actually sold for
    purchased_at = Column(DateTime, default=datetime.utcnow)
    listed_at = Column(DateTime)
    sold_at = Column(DateTime)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    deal = relationship("ArbitrageDeal")


class UserListItem(Base):
    """User-curated lists: shopping, wishlist, bolo (be-on-lookout).

    For ``bolo`` items the ingestion pipeline matches new deals against the
    title keywords and sets ``matched_deal_id`` + ``matched_at`` on a hit.
    """
    __tablename__ = "user_list_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    list_type = Column(String(20), nullable=False, index=True)  # shopping|wishlist|bolo
    title = Column(String(500), nullable=False)
    url = Column(String(1000))
    target_price = Column(Numeric(10, 2))
    notes = Column(Text)
    matched_deal_id = Column(UUID(as_uuid=True), ForeignKey("arbitrage_deals.id"))
    matched_at = Column(DateTime)
    is_active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    matched_deal = relationship("ArbitrageDeal")


class BoloMatchNotification(Base):
    """One BOLO list-item match for one user — the alert email queue.

    The BOLO matcher writes rows with status 'pending' when a new
    ``arbitrage_deals`` row matches an item's keywords; the flush loop
    batches a user's pending rows into one email and marks them sent.
    Status: pending|sent|failed. Mirrors price_drop_notifications.
    """
    __tablename__ = "bolo_match_notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("arbitrage_deals.id"), nullable=False, index=True)
    item_id = Column(UUID(as_uuid=True), ForeignKey("user_list_items.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(20), default="pending", index=True)  # pending|sent|failed
    attempts = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    sent_at = Column(DateTime)


class CrmActivity(Base):
    """Staff CRM note/task pinned to a user — support context, VIP flags,
    follow-up reminders. Admin-only; never exposed to the subject user."""
    __tablename__ = "crm_activities"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    subject_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True)
    author_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    type = Column(String(20), default="note", index=True)  # note|call|email|meeting|task|status_change
    body = Column(Text, nullable=False)
    due_at = Column(DateTime, nullable=True)
    done_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class FeatureRequest(Base):
    """Public feature-request board entry (the /roadmap page).

    Anyone can submit — signed-in users are linked via user_id, anonymous
    submitters leave author_name/author_email. Status is admin-managed:
    under_review -> planned -> in_progress -> shipped (or declined).
    """
    __tablename__ = "feature_requests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(160), nullable=False)
    body = Column(Text)
    category = Column(String(50), default="general", index=True)
    status = Column(String(20), default="under_review", index=True)  # under_review|planned|in_progress|shipped|declined
    votes = Column(Integer, default=0)  # denormalized; FeatureRequestVote is authoritative
    author_name = Column(String(120))
    author_email = Column(String(255))
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class FeatureRequestVote(Base):
    """One vote per voter per feature request.

    voter_id is 'user:<uuid>' for signed-in users or 'anon:<client-id>' for
    anonymous voters (client-generated id stored in localStorage).
    """
    __tablename__ = "feature_request_votes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id = Column(UUID(as_uuid=True), ForeignKey("feature_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    voter_id = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("request_id", "voter_id", name="uq_feature_request_vote"),
    )


class DealThread(Base):
    """Slickdeals-style community deal post — the public deal feed.

    Distinct from UserSubmittedDeal (which is a moderation queue that promotes
    into arbitrage_deals): threads publish immediately, support anonymous
    authors/voters, and carry a comment count. status: published|hidden|flagged.
    """
    __tablename__ = "deal_threads"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    author_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True)
    author_name = Column(String(120), nullable=False)
    author_email = Column(String(255))  # anonymous fallback contact; never rendered publicly
    title = Column(String(300), nullable=False)
    body = Column(Text)
    url = Column(String(1000))  # deal link — optional for discussion threads
    retailer = Column(String(100))
    price_cents = Column(Integer)          # deal price, cents
    original_price_cents = Column(Integer)  # list/was price, cents
    status = Column(String(20), default="published", index=True)  # published|hidden|flagged
    upvotes = Column(Integer, default=0)    # denormalized; DealThreadVote is authoritative
    comments_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    comments = relationship("DealThreadComment", back_populates="thread", cascade="all, delete-orphan")


class DealThreadComment(Base):
    """Comment on a community deal thread."""
    __tablename__ = "deal_thread_comments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    thread_id = Column(UUID(as_uuid=True), ForeignKey("deal_threads.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True)
    author_name = Column(String(120), nullable=False)
    body = Column(Text, nullable=False)
    status = Column(String(20), default="published", index=True)  # published|hidden
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    thread = relationship("DealThread", back_populates="comments")


class DealThreadReport(Base):
    """User report against a public community thread or one of its comments.

    Reports keep the accused content reviewable without exposing reporter
    identity publicly. status: open|action_taken|dismissed.
    """
    __tablename__ = "deal_thread_reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    thread_id = Column(UUID(as_uuid=True), ForeignKey("deal_threads.id", ondelete="CASCADE"), nullable=False, index=True)
    comment_id = Column(UUID(as_uuid=True), ForeignKey("deal_thread_comments.id", ondelete="CASCADE"), nullable=True, index=True)
    reporter_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True)
    reporter_key = Column(String(255), nullable=False)  # user:<uuid>, anon:<client-id>, or ip:<addr>
    reason = Column(String(40), nullable=False)
    details = Column(Text)
    status = Column(String(20), default="open", index=True)
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class DealThreadVote(Base):
    """One upvote per voter per thread. voter_id = 'user:<uuid>' or 'anon:<client-id>'."""
    __tablename__ = "deal_thread_votes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    thread_id = Column(UUID(as_uuid=True), ForeignKey("deal_threads.id", ondelete="CASCADE"), nullable=False, index=True)
    voter_id = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("thread_id", "voter_id", name="uq_deal_thread_vote"),
    )


class DropshipProduct(Base):
    """US-warehouse dropship catalog entry.

    Starter catalog is seeded in code; rows are upserted by ``source`` +
    ``supplier_sku`` so a real supplier feed (Inventory Source, Wholesale2b,
    Zendrop-style API, CSV import) can take over without a schema change.
    ``niche`` keys match niche_service.NICHES so user subscriptions drive
    curation directly.
    """
    __tablename__ = "dropship_products"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sku = Column(String(120), unique=True, nullable=False, index=True)
    title = Column(String(500), nullable=False)
    description = Column(Text)
    niche = Column(String(50), nullable=False, index=True)
    supplier = Column(String(120), nullable=False)
    warehouse_state = Column(String(2))  # US only — CA, NJ, TX, GA...
    cost = Column(Numeric(10, 2), nullable=False)
    suggested_price = Column(Numeric(10, 2), nullable=False)
    shipping_days_min = Column(Integer, default=2)
    shipping_days_max = Column(Integer, default=5)
    image_url = Column(String(1000))
    supplier_url = Column(String(1000))
    trending_score = Column(Float, default=0)  # 0-100 demand heat
    is_active = Column(Boolean, default=True, index=True)
    source = Column(String(50), default="curated")  # curated|feed|manual|supplier_import
    # Lifecycle for supplier-imported rows: draft (admin review) | active |
    # archived. Catalog rows seeded in code are 'active'; supplier imports
    # land as 'draft' + is_active=False until an admin publishes the pool.
    status = Column(String(20), default="active", index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class DropshipSaved(Base):
    """A paid user's saved dropship product — their working product list."""
    __tablename__ = "dropship_saved"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    product_id = Column(UUID(as_uuid=True), ForeignKey("dropship_products.id"), nullable=False)
    status = Column(String(20), default="saved", index=True)  # saved|listed|ordered
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    product = relationship("DropshipProduct")

    __table_args__ = (
        UniqueConstraint("user_id", "product_id", name="uq_dropship_saved_user_product"),
    )


class DropshipWatch(Base):
    """Demand vote — a hunter watching a product. Counts feed the AI
    signal that decides which products graduate into pools."""
    __tablename__ = "dropship_watches"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    product_id = Column(UUID(as_uuid=True), ForeignKey("dropship_products.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        UniqueConstraint("user_id", "product_id", name="uq_dropship_watch_user_product"),
    )


class DropshipPool(Base):
    """A group-buy event for one product.

    Hunters commit units to hit ``moq_units`` at ``unit_cost`` — the pooled
    wholesale rate. All-or-nothing: commits are reserved while open and only
    confirmed when the pool fills; an expired pool cancels every commit
    (nobody is charged). Each hunter buys and owns their units — this is a
    group purchase, not a pooled investment.
    """
    __tablename__ = "dropship_pools"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product_id = Column(UUID(as_uuid=True), ForeignKey("dropship_products.id"), nullable=False, index=True)
    moq_units = Column(Integer, nullable=False)          # units needed to unlock the rate
    unit_cost = Column(Numeric(10, 2), nullable=False)   # pooled cost basis per unit
    target_price = Column(Numeric(10, 2), nullable=False)  # AI target sell price
    min_price = Column(Numeric(10, 2))                   # sell floor of the target band
    max_units_per_hunter = Column(Integer, default=10)
    units_committed = Column(Integer, default=0)
    # draft|pending_review = imported, awaiting admin fulfillable review —
    # never shown to hunters and cannot be committed to until opened.
    status = Column(String(20), default="open", index=True)  # draft|pending_review|open|filled|expired|settled|rejected
    # Fulfillment channel the pool targets — hunters vote on which channels
    # get added; amazon_fba is v1 (hunters' own SP-API-connected accounts).
    channel = Column(String(30), default="amazon_fba", index=True)
    origin = Column(String(10), default="us")          # us | china
    freight_mode = Column(String(20), default="us_stock")  # us_stock | air | ocean
    delivery_days_max = Column(Integer, default=7)     # promised transit ceiling
    deal_notes = Column(Text)  # AI deal-sheet notes (why this product)
    opens_at = Column(DateTime, default=datetime.utcnow)
    closes_at = Column(DateTime, nullable=False)
    filled_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    product = relationship("DropshipProduct")


class DropshipPoolCommit(Base):
    """A hunter's unit reservation inside a pool.

    status: reserved (pool open, not yet filled) | confirmed (pool filled,
    units locked) | cancelled (pool expired — never charged) | shipped.
    """
    __tablename__ = "dropship_pool_commits"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pool_id = Column(UUID(as_uuid=True), ForeignKey("dropship_pools.id"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    units = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)  # locked rate at commit time
    status = Column(String(20), default="reserved", index=True)  # reserved|confirmed|cancelled|shipped
    # Stripe auth-hold (capture_method=manual): created at commit, captured
    # when the pool fills, released if it expires. None in dev/no-card flows.
    stripe_payment_intent_id = Column(String(80))
    hold_amount_cents = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    pool = relationship("DropshipPool")

    __table_args__ = (
        UniqueConstraint("pool_id", "user_id", name="uq_dropship_commit_pool_user"),
    )


class DropshipChannelVote(Base):
    """Hunter vote for which retailer channel the pool system adds next —
    amazon_fba is live; walmart_wfs / own_store are demand-gated."""
    __tablename__ = "dropship_channel_votes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    channel = Column(String(30), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        UniqueConstraint("user_id", "channel", name="uq_dropship_chvote_user_channel"),
    )


class WebAuthnCredential(Base):
    """Per-device passkey — replaces the single users.credential_id columns."""

    __tablename__ = "webauthn_credentials"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    credential_id = Column(String(255), unique=True, nullable=False, index=True)
    public_key = Column(LargeBinary, nullable=False)
    sign_count = Column(Integer, nullable=False, default=0)
    aaguid = Column(String(64), nullable=True)
    transports = Column(JSON, nullable=True)
    device_name = Column(String(120), nullable=True)
    backed_up = Column(Boolean, default=False)
    last_used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class WebAuthnChallenge(Base):
    """DB-persisted ceremony challenges (survives restarts/multi-instance)."""

    __tablename__ = "webauthn_challenges"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    key = Column(String(255), unique=True, nullable=False, index=True)  # reg:{uid} | auth:{email}
    challenge = Column(LargeBinary, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


# ─── Reseller extension (Lens) ──────────────────────────────────────────────


class ExtensionProduct(Base):
    """Canonical retail-product facts extracted client-side by the extension.

    User-independent and keyed by product_key so comp snapshots can be shared
    across every hunter looking at the same clearance SKU.
    """
    __tablename__ = "extension_products"

    product_key = Column(String(255), primary_key=True)
    retailer = Column(String(50), nullable=False, index=True)
    retailer_item_id = Column(String(120), index=True)
    upc = Column(String(32), index=True)
    gtin = Column(String(32))
    mpn = Column(String(120))
    model = Column(String(120))
    brand = Column(String(160))
    title = Column(String(600), nullable=False)
    normalized_title = Column(String(600))
    category_hints = Column(JSON)
    first_seen_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_seen_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    extractor_versions = Column(JSON)


class CompsUsage(Base):
    """One row per upstream comps provider call — the quota ledger. Snapshots
    are upserts and lose call history; this table is append-only truth for
    the monthly budget the governor enforces."""
    __tablename__ = "comps_usage"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    consumer = Column(String(30), nullable=False, index=True)  # extension | marketplace | scan
    month = Column(String(7), nullable=False, index=True)      # YYYY-MM UTC
    query_text = Column(String(600), nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class CompSnapshot(Base):
    """User-independent aggregate sold-comp stats for one normalized query.

    Comps are expensive — this cache is the architectural center of the
    extension backend. Negative rows remember "no comps" so repeated misses
    do not burn upstream quota.
    """
    __tablename__ = "comp_snapshots"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    marketplace = Column(String(30), nullable=False, default="ebay")
    query_hash = Column(String(64), nullable=False, unique=True, index=True)
    query_text = Column(String(600), nullable=False)
    source = Column(String(40), nullable=False, default="compsapi")
    stats = Column(JSON)           # median/p25/p75/count/velocity/etc.
    sample_comps = Column(JSON)    # up to 5 normalized rows for display
    negative = Column(Boolean, default=False, nullable=False)
    fetched_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)


class ProductCompLink(Base):
    """Binds a retail product to the comp snapshot that matched it, with the
    match method/confidence — user corrections override automatic matches."""
    __tablename__ = "product_comp_links"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product_key = Column(String(255), ForeignKey("extension_products.product_key"), nullable=False, index=True)
    comp_snapshot_id = Column(UUID(as_uuid=True), ForeignKey("comp_snapshots.id"), nullable=False)
    match_method = Column(String(40), nullable=False)  # upc_exact|mpn_exact|model_strong|title_fuzzy|user_corrected
    match_confidence = Column(Float, nullable=False)
    query_used = Column(String(600))
    features = Column(JSON)
    corrected_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ExtensionAnalysis(Base):
    """One user's analysis of one product — inputs plus the rendered result."""
    __tablename__ = "extension_analyses"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    product_key = Column(String(255), nullable=False, index=True)
    input = Column(JSON)
    result = Column(JSON)
    status = Column(String(20), nullable=False, default="ready")
    saved = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)


class ExtensionUsageCounter(Base):
    """Monthly per-user fresh-lookup / force-correct usage — quotas are
    enforced server-side because comp lookups cost real money upstream."""
    __tablename__ = "extension_usage_counters"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    period_start = Column(DateTime, nullable=False)
    fresh_lookups = Column(Integer, nullable=False, default=0)
    corrections = Column(Integer, nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint("user_id", "period_start", name="uq_extension_usage_user_period"),
    )


class ExtensionPairingToken(Base):
    """Short-lived single-use pairing token for the extension connect flow.

    The web page (correct origin, passkeys work) registers a hash of the
    token; the extension polls /pair/claim with the raw token and receives
    scoped credentials. Only the hash is ever stored.
    """
    __tablename__ = "extension_pairing_tokens"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    device_label = Column(String(160))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    claimed_at = Column(DateTime)


class ProductRequest(Base):
    """Demand capture — a Lens user saying "I want this product" from any
    retail page. Tier-1 demand signal per the dropship spec: a request is
    someone telling us they'll buy BEFORE we spend anything. Counts per
    normalized title feed the selection pipeline ahead of trend terms.
    """
    __tablename__ = "product_requests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    retailer = Column(String(40), nullable=False)
    title = Column(String(300), nullable=False)
    normalized_title = Column(String(300), nullable=False, index=True)
    canonical_url = Column(Text)
    price_seen = Column(Numeric(10, 2))     # what the user saw — demand-at-price evidence
    retailer_item_id = Column(String(80))
    quantity_wanted = Column(Integer, default=1, nullable=False)  # bulk RFQ — units demanded, not just intent (owner directive 2026-12-31)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        UniqueConstraint("user_id", "normalized_title", name="uq_product_request_user_title"),
    )
