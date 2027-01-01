from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.core.config import settings

# Synchronous engine (psycopg2 driver). The config normalizes DATABASE_URL to
# postgresql+psycopg2:// for Render Postgres, and falls back to sqlite for
# local development.
#
# SQL echo is controlled by SQL_ECHO env var (default False). Setting it to
# True floods logs with every SQL query (~500/sec in production), which causes
# Render's log rate limit to drop important scheduler/error messages.
# pool_pre_ping is the flap killer: Supabase idles connections out, and without
# a pre-checkout test the pool fills with zombies — every downstream query then
# stalls 30s on a dead socket, which is exactly the DOWN/RECOVERED flap pattern
# the watchdog kept firing on. recycle retires connections before the server
# drops them. pool sized for the scheduler fleet: ~15 loops each holding a
# session per iteration plus web traffic.
# 2027-01-01 incident: Supabase session-mode pooler hard-caps at 15 clients
# (EMAXCONNSESSION). The old math (10+20=30 from this process alone) meant one
# bursty homepage — dozens of concurrent per-card like/comment fetches — could
# monopolize the server and starve everything, and hung requests never even
# make it back to fastapi's CORS middleware. Correct posture is backpressure:
# pool sized under the server cap so excess load queues at pool_timeout
# instead of hard-rejecting the whole database. Long-term: transaction-mode
# pooler (6543) lifts the ceiling entirely — needs a careful migration pass.
# 2027-01-01 incident part 2: even correctly-sized pools die to zombie
# transactions. The social endpoints are `async def` calling SYNC sqlalchemy,
# so every query blocks the event loop; under a burst the loop jams, request
# coroutines never finish, get_db's finally/close never runs, and the
# connections rot in "idle in transaction" holding finished COUNT queries —
# pg_stat_activity showed all 8 slots zombied for 6+ minutes. Two guards:
#   1. DATABASE_URL now targets the transaction-mode pooler (6543), which
#      releases the server connection at transaction end and multiplexes
#      hundreds of clients over the 15 backend slots (session mode capped
#      hard at 15 clients total — one bursty homepage could monopolize it).
#   2. idle_in_transaction_session_timeout as the self-healing kill switch:
#      any transaction idle for 45s is terminated server-side, so even a
#      future leak path degrades to slow requests instead of a dead pool.
_connect_args = {}
if settings.DATABASE_URL.startswith("postgresql"):
    _connect_args["options"] = "-c idle_in_transaction_session_timeout=45000 -c statement_timeout=60000"
engine = create_engine(
    settings.DATABASE_URL,
    echo=settings.SQL_ECHO,
    pool_size=4,
    max_overflow=4,
    pool_pre_ping=True,
    pool_recycle=1800,
    pool_timeout=30,
    connect_args=_connect_args,
)
SessionLocal = sessionmaker(engine, expire_on_commit=False)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_privacy_schema(db) -> None:
    """Email-privacy schema patch — runs at app startup (idempotent).

    Render boots with `alembic upgrade head`, but this is belt-and-suspenders
    for any env where migrations don't run, and it also performs the data
    backfill/sanitization (alembic 036+ chains were in flux when this
    shipped, so this startup patch is the authoritative path until a
    migration lands):

      1. users.nickname column (public handle; backfilled from email local-part)
      1b. users.deleted_at column (self-service account deletion tombstone)
      2. scrub stored author_name values that contain an email address in the
         public-facing tables (deal_threads, deal_thread_comments,
         feature_requests). Linked rows are recomputed from the author's
         nickname/local-part; anonymous rows keep the local-part or fall back
         to 'Hunter'.
    """
    from sqlalchemy import text

    dialect = db.bind.dialect.name if db.bind is not None else ""
    is_pg = dialect == "postgresql"

    # ── 1. users.nickname column ──────────────────────────────────────────
    try:
        if is_pg:
            db.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS nickname VARCHAR(60)"))
        else:
            # sqlite has no IF NOT EXISTS for columns — duplicate-column
            # errors are swallowed below.
            db.execute(text("ALTER TABLE users ADD COLUMN nickname VARCHAR(60)"))
        db.commit()
    except Exception:
        db.rollback()

    # ── 2. backfill nickname from email local-part ────────────────────────
    try:
        if is_pg:
            db.execute(text(
                """UPDATE users
                   SET nickname = LEFT(BTRIM(split_part(email, '@', 1)), 60)
                   WHERE (nickname IS NULL OR BTRIM(nickname) = '')
                     AND email LIKE '%@%'"""
            ))
        else:
            db.execute(text(
                """UPDATE users
                   SET nickname = SUBSTR(email, 1, INSTR(email, '@') - 1)
                   WHERE (nickname IS NULL OR TRIM(nickname) = '')
                     AND email LIKE '%@%'"""
            ))
        db.commit()
    except Exception:
        db.rollback()

    # ── 1b. users.deleted_at column ───────────────────────────────────────
    try:
        if is_pg:
            db.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMP"))
        else:
            db.execute(text("ALTER TABLE users ADD COLUMN deleted_at TIMESTAMP"))
        db.commit()
    except Exception:
        db.rollback()

    # ── 3. scrub emails already stored in public author_name fields ───────
    # Postgres-only: sqlite rows are local-dev fixtures, skip silently.
    if not is_pg:
        return

    linked_scrub = [
        # (table, user-link column)
        ("deal_threads", "author_user_id"),
        ("deal_thread_comments", "user_id"),
        ("feature_requests", "user_id"),
    ]
    for table, link_col in linked_scrub:
        try:
            # Rows linked to a user: recompute from the user's public handle.
            db.execute(text(
                f"""UPDATE {table} t
                    SET author_name = COALESCE(
                        NULLIF(BTRIM(u.nickname), ''),
                        LEFT(BTRIM(split_part(u.email, '@', 1)), 60),
                        'Hunter'
                    )
                    FROM users u
                    WHERE t.{link_col} = u.id
                      AND (t.author_name LIKE '%@%' OR t.author_name IS NULL OR BTRIM(t.author_name) = '')"""
            ))
            # Anonymous rows that ARE an email: keep the local-part.
            db.execute(text(
                f"""UPDATE {table}
                    SET author_name = LEFT(BTRIM(split_part(author_name, '@', 1)), 60)
                    WHERE {link_col} IS NULL
                      AND author_name ~ '^\\S+@\\S+$'"""
            ))
            # Anonymous rows embedding an email among other text: strip it.
            db.execute(text(
                f"""UPDATE {table}
                    SET author_name = COALESCE(
                        NULLIF(BTRIM(regexp_replace(author_name, '\\S+@\\S+', '', 'g')), ''),
                        'Hunter'
                    )
                    WHERE {link_col} IS NULL
                      AND author_name LIKE '%@%'"""
            ))
            db.commit()
        except Exception:
            # Table may not exist yet on this env — lazy CREATE TABLE in the
            # routers will make it (and new rows are already sanitized).
            db.rollback()


def ensure_auth_session_schema(db) -> None:
    """Create the refresh-session table in environments that skip alembic.

    Production historically ran behind the migration ledger, and several
    routers already use idempotent lazy DDL for small additive tables. This
    table is additive and safe to create at startup; alembic revision 040
    keeps fresh/migrated environments in sync.
    """
    try:
        from app.db.models import AuthSession
        AuthSession.__table__.create(bind=db.get_bind(), checkfirst=True)
        db.commit()
    except Exception:
        db.rollback()


def ensure_password_reset_schema(db) -> None:
    """Create the one-time reset-token ledger where migrations are behind."""
    try:
        from app.db.models import PasswordResetToken
        PasswordResetToken.__table__.create(bind=db.get_bind(), checkfirst=True)
        db.commit()
    except Exception:
        db.rollback()


def ensure_push_device_schema(db) -> None:
    """Create/backfill multi-device push registrations where migrations lag."""
    try:
        from app.db.models import PushDeviceToken
        PushDeviceToken.__table__.create(bind=db.get_bind(), checkfirst=True)
        db.commit()
    except Exception:
        db.rollback()
        return

    try:
        dialect = db.bind.dialect.name if db.bind is not None else ""
        if dialect == "postgresql":
            from sqlalchemy import text
            db.execute(text(
                """INSERT INTO push_device_tokens (id, user_id, token, platform, created_at, last_seen_at)
                   SELECT gen_random_uuid(), id, fcm_token, 'legacy', NOW(), NOW()
                   FROM users
                   WHERE fcm_token IS NOT NULL AND BTRIM(fcm_token) <> ''
                   ON CONFLICT (token) DO NOTHING"""
            ))
            db.commit()
    except Exception:
        db.rollback()



def ensure_webauthn_schema(db) -> None:
    """Create per-device passkey + ceremony-challenge tables idempotently.

    Oracle production boots behind the alembic ledger; this follows the same
    lazy-DDL pattern as auth sessions and push devices. Alembic revision 046
    keeps migrated environments in sync.
    """
    try:
        from app.db.models import WebAuthnCredential, WebAuthnChallenge
        WebAuthnCredential.__table__.create(bind=db.get_bind(), checkfirst=True)
        WebAuthnChallenge.__table__.create(bind=db.get_bind(), checkfirst=True)
        db.commit()
    except Exception:
        db.rollback()


def ensure_price_drop_schema(db) -> None:
    """Price-drop alert tables + user toggle — idempotent lazy DDL.

    Production's alembic ledger lags the chain, so this startup hook is the
    authoritative apply path (same pattern as ensure_privacy_schema);
    alembic revision 044 documents the schema for migrated environments.
    """
    try:
        from app.db.models import DealWatch, PriceDropNotification
        DealWatch.__table__.create(bind=db.get_bind(), checkfirst=True)
        PriceDropNotification.__table__.create(bind=db.get_bind(), checkfirst=True)
        db.commit()
    except Exception:
        db.rollback()

    try:
        dialect = db.bind.dialect.name if db.bind is not None else ""
        from sqlalchemy import text
        if dialect == "postgresql":
            db.execute(text(
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
                "price_drop_alerts_enabled BOOLEAN NOT NULL DEFAULT true"
            ))
        else:
            try:
                db.execute(text(
                    "ALTER TABLE users ADD COLUMN price_drop_alerts_enabled BOOLEAN NOT NULL DEFAULT 1"
                ))
            except Exception:
                pass  # sqlite duplicate column
        db.commit()
    except Exception:
        db.rollback()


def ensure_store_watch_schema(db) -> None:
    """Store-watch tables — idempotent lazy DDL.

    Production's alembic ledger lags the chain, so this startup hook is the
    authoritative apply path (same pattern as ensure_price_drop_schema);
    alembic revision 049 documents the schema for migrated environments.
    """
    try:
        from app.db.models import StoreMatchNotification, StoreWatch
        StoreWatch.__table__.create(bind=db.get_bind(), checkfirst=True)
        StoreMatchNotification.__table__.create(bind=db.get_bind(), checkfirst=True)
        db.commit()
    except Exception:
        db.rollback()


def ensure_alert_indexes(db) -> None:
    """Composite index for the hot alert queries.

    Every per-user alert check (rate-limit count, ASIN dedupe, list views,
    unread badge) filters on user_id and reads recent rows — without this
    index each call seq-scans the whole alerts table. Alembic 042 keeps
    migrated environments in sync.
    """
    try:
        from sqlalchemy import text

        db.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_alerts_user_created "
                "ON alerts (user_id, created_at)"
            )
        )
        db.commit()
    except Exception:
        db.rollback()


def ensure_bolo_schema(db) -> None:
    """BOLO match-notification queue — idempotent lazy DDL.

    Production's alembic ledger lags the chain, so this startup hook is the
    authoritative apply path (same pattern as ensure_price_drop_schema);
    alembic revision 048 documents the schema for migrated environments.
    """
    try:
        from app.db.models import BoloMatchNotification
        BoloMatchNotification.__table__.create(bind=db.get_bind(), checkfirst=True)
        db.commit()
    except Exception:
        db.rollback()


def ensure_marketplace_schema(db) -> None:
    """marketplace_items — the feed-first marketplace atomic unit (vision doc
    2026-12-30). Same idempotent lazy-DDL pattern as the extension schema."""
    try:
        from app.db.models import MarketplaceItem, MarketplacePartner
        MarketplacePartner.__table__.create(bind=db.get_bind(), checkfirst=True)
        MarketplaceItem.__table__.create(bind=db.get_bind(), checkfirst=True)
        db.commit()
    except Exception:
        db.rollback()

    # courier pickup-address columns + prime delivery linkage — idempotent
    # ADD COLUMN pattern, same as the users-table alters above
    try:
        dialect = db.bind.dialect.name if db.bind is not None else ""
        from sqlalchemy import text
        if dialect == "postgresql":
            for stmt in [
                "ALTER TABLE marketplace_partners ADD COLUMN IF NOT EXISTS pickup_street VARCHAR(200)",
                "ALTER TABLE marketplace_partners ADD COLUMN IF NOT EXISTS pickup_city VARCHAR(100)",
                "ALTER TABLE marketplace_partners ADD COLUMN IF NOT EXISTS pickup_state VARCHAR(50)",
                "ALTER TABLE marketplace_partners ADD COLUMN IF NOT EXISTS pickup_zip VARCHAR(20)",
                "ALTER TABLE marketplace_partners ADD COLUMN IF NOT EXISTS pickup_instructions VARCHAR(300)",
                "ALTER TABLE marketplace_orders ADD COLUMN IF NOT EXISTS prime_delivery_id VARCHAR(80)",
                "ALTER TABLE marketplace_orders ADD COLUMN IF NOT EXISTS variant_label VARCHAR(120)",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS variants JSON",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS video_url VARCHAR(500)",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS voiceover_url VARCHAR(500)",
                "ALTER TABLE product_requests ADD COLUMN IF NOT EXISTS quantity_wanted INTEGER NOT NULL DEFAULT 1",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS supplier VARCHAR(40)",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS supplier_pid VARCHAR(80)",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS supplier_vid VARCHAR(80)",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS supplier_cost NUMERIC(10,2)",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS supplier_freight NUMERIC(10,2)",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS fulfills_demands JSON",
            ]:
                db.execute(text(stmt))
        db.commit()
    except Exception:
        db.rollback()


def ensure_marketplace_orders_schema(db) -> None:
    """Marketplace money-path tables — orders, returns, payout accounts,
    boost payments. Same idempotent lazy-DDL pattern as the marketplace spine."""
    try:
        from app.db.models import (
            SellerPayoutAccount, MarketplaceOrder, MarketplaceReturn, MarketplaceBoostPayment,
            ProductRequestNotification,
        )
        SellerPayoutAccount.__table__.create(bind=db.get_bind(), checkfirst=True)
        MarketplaceOrder.__table__.create(bind=db.get_bind(), checkfirst=True)
        MarketplaceReturn.__table__.create(bind=db.get_bind(), checkfirst=True)
        MarketplaceBoostPayment.__table__.create(bind=db.get_bind(), checkfirst=True)
        ProductRequestNotification.__table__.create(bind=db.get_bind(), checkfirst=True)
        db.commit()
        # evidence-chain columns — idempotent ADD COLUMN pattern (postgres only)
        from sqlalchemy import text as sql_text
        dialect = db.bind.dialect.name if db.bind is not None else ""
        if dialect == "postgresql":
            for stmt in [
                "ALTER TABLE marketplace_returns ADD COLUMN IF NOT EXISTS reason_code VARCHAR(32)",
                "ALTER TABLE marketplace_returns ADD COLUMN IF NOT EXISTS photo_urls JSON",
                "ALTER TABLE marketplace_returns ADD COLUMN IF NOT EXISTS return_shipping_paid_by VARCHAR(16)",
            ]:
                db.execute(sql_text(stmt))
            db.commit()
    except Exception:
        db.rollback()


def ensure_auction_schema(db) -> None:
    """Auction machinery — marketplace_bids table + auction columns on items
    and the order-origin column. Same idempotent lazy-DDL pattern."""
    try:
        from app.db.models import MarketplaceBid
        MarketplaceBid.__table__.create(bind=db.get_bind(), checkfirst=True)
        db.commit()
        from sqlalchemy import text as sql_text
        dialect = db.bind.dialect.name if db.bind is not None else ""
        if dialect == "postgresql":
            for stmt in [
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS sale_format VARCHAR(12) NOT NULL DEFAULT 'buy_now'",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS auction_start_bid NUMERIC(10,2)",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS auction_duration_hours INTEGER",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS auction_end_at TIMESTAMP",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS auction_extended_count INTEGER DEFAULT 0",
                "ALTER TABLE marketplace_items ADD COLUMN IF NOT EXISTS drop_at TIMESTAMP",
                "ALTER TABLE marketplace_orders ADD COLUMN IF NOT EXISTS origin VARCHAR(16) DEFAULT 'buy_now'",
                "ALTER TABLE marketplace_orders ADD COLUMN IF NOT EXISTS payment_deadline TIMESTAMP",
            ]:
                db.execute(sql_text(stmt))
            db.commit()
    except Exception:
        db.rollback()


def ensure_extension_schema(db) -> None:
    """Reseller-extension tables + auth_sessions metadata columns — idempotent
    lazy DDL, same pattern as ensure_price_drop_schema (production's alembic
    ledger lags the chain, so the startup hook is the authoritative apply
    path; alembic revision 047 documents it for migrated environments)."""
    try:
        from app.db.models import (
            ExtensionProduct, CompSnapshot, CompsUsage, ProductCompLink,
            ExtensionAnalysis, ExtensionUsageCounter, ExtensionPairingToken,
        )
        # creation order matters — links reference products/snapshots
        ExtensionProduct.__table__.create(bind=db.get_bind(), checkfirst=True)
        CompSnapshot.__table__.create(bind=db.get_bind(), checkfirst=True)
        CompsUsage.__table__.create(bind=db.get_bind(), checkfirst=True)
        ProductCompLink.__table__.create(bind=db.get_bind(), checkfirst=True)
        ExtensionAnalysis.__table__.create(bind=db.get_bind(), checkfirst=True)
        ExtensionUsageCounter.__table__.create(bind=db.get_bind(), checkfirst=True)
        ExtensionPairingToken.__table__.create(bind=db.get_bind(), checkfirst=True)
        from app.db.models import ProductRequest
        ProductRequest.__table__.create(bind=db.get_bind(), checkfirst=True)
        db.commit()
    except Exception:
        db.rollback()

    try:
        dialect = db.bind.dialect.name if db.bind is not None else ""
        from sqlalchemy import text
        cols = [
            ("client_type", "VARCHAR(20)"),
            ("device_label", "VARCHAR(160)"),
            ("generation", "INTEGER"),
        ]
        for name, coltype in cols:
            if dialect == "postgresql":
                db.execute(text(
                    f"ALTER TABLE auth_sessions ADD COLUMN IF NOT EXISTS {name} {coltype}"
                ))
            else:
                try:
                    db.execute(text(f"ALTER TABLE auth_sessions ADD COLUMN {name} {coltype}"))
                except Exception:
                    pass  # sqlite duplicate column
        db.commit()
    except Exception:
        db.rollback()
