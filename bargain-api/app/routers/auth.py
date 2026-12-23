import hashlib
import logging
import random
import re
import secrets
import string
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import bcrypt
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session
from uuid import UUID

from app.core.config import settings
from app.core.rate_limit import rate_limit_or_429, request_ip
from app.db.session import get_db
from app.db.models import (
    User,
    ReferralClaim,
    Alert,
    DealClaim,
    DealThread,
    DealThreadComment,
    DealThreadVote,
    DealVote,
    DealWatch,
    DropshipChannelVote,
    DropshipSaved,
    DropshipWatch,
    FeatureRequest,
    FeatureRequestVote,
    NewsletterSubscriber,
    NotificationLog,
    ResaleListing,
    SavedDeal,
    Subscription,
    UserListItem,
    WatchlistItem,
    WebAuthnChallenge,
    WebAuthnCredential,
    AuthSession,
    PasswordResetToken,
    PriceDropNotification,
    StoreMatchNotification,
    StoreWatch,
)
from app.services.niche_service import get_all_niches, get_niche
from app.services.email_service import send_welcome_email, send_password_reset_email, send_verification_email
from app.services.telnyx_verify import (
    TelnyxVerifyError,
    check_sms_verification,
    configured as telnyx_verify_configured,
    send_sms_verification,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

PHONE_ERROR = "Enter a valid phone number — US numbers work with or without +1 (e.g. 5551234567)"


def normalize_phone(v: str | None) -> str | None:
    """Lenient phone input → E.164. Accepts a leading-+ international number
    directly, or a bare/formatted US/Canada number (10 digits, or 11 starting
    with 1) and prepends +1. Returns None for empty input, raises ValueError
    for anything unparseable."""
    if v is None:
        return None
    v = v.strip()
    if not v:
        return None
    digits = re.sub(r"\D", "", v)
    if v.startswith("+"):
        e164 = "+" + digits
    elif len(digits) == 11 and digits[0] == "1" and digits[1] in "23456789":
        e164 = "+" + digits
    elif len(digits) == 10 and digits[0] in "23456789":
        e164 = "+1" + digits
    else:
        raise ValueError(PHONE_ERROR)
    if not re.fullmatch(r"\+[1-9]\d{6,14}", e164):
        raise ValueError(PHONE_ERROR)
    return e164
security = HTTPBearer(auto_error=False)

ACCESS_TOKEN_EXPIRE_SECONDS = 60 * 60  # 1 hour (was 30 days — too long)
REFRESH_TOKEN_EXPIRE_DAYS = 14  # 14 days (was 60)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    firstName: str | None = None
    lastName: str | None = None
    phoneNumber: str | None = None
    phoneIdToken: str | None = None  # Firebase ID token proving phone ownership (legacy path)
    phoneProof: str | None = None    # server-signed proof from /auth/phone/confirm (Telnyx Verify)
    referralCode: str | None = None

    @field_validator("firstName", "lastName")
    @classmethod
    def validate_name(cls, v):
        # Names are optional at signup (conversion friction) — collected
        # progressively in settings. Empty string normalizes to None.
        if v is None:
            return v
        v = v.strip()
        if not v:
            return None
        if len(v) > 100:
            raise ValueError("Names must be at most 100 characters")
        return v

    @field_validator("phoneNumber")
    @classmethod
    def validate_phone(cls, v):
        return normalize_phone(v)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if len(v) > 128:
            raise ValueError("Password must be at most 128 characters")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one number")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenRequest(BaseModel):
    token: str


class UpdateNichePreferences(BaseModel):
    subscribed_niches: list[str] = []


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash.

    Returns False for missing/empty hashes or any malformed hash, so legacy
    rows (plain text, null, or other schemes) never crash the login route.
    """
    if not hashed_password or not isinstance(hashed_password, str):
        return False
    hashed_password = hashed_password.strip()
    if not hashed_password.startswith(("$2a$", "$2b$", "$2y$", "$2x$")):
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def _generate_referral_code(length: int = 8) -> str:
    """Generate a short, unique alphanumeric referral code."""
    alphabet = string.ascii_uppercase + string.digits
    return "".join(random.choices(alphabet, k=length))


def _compute_aura_tier(points: int) -> str:
    """Compute Aura tier from total points."""
    from app.routers.community import AURA_TIERS
    for threshold, tier in AURA_TIERS:
        if points >= threshold:
            return tier
    return "hunter"


def _user_payload(user: User) -> dict:
    """Consistent auth user shape for register/login/refresh-profile clients.

    Missing keys here used to make mobile/web render a brand-new paid session
    as free-tier until the next /me refresh.
    """
    return {
        "id": str(user.id),
        "email": user.email,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "nickname": user.nickname,
        "role": user.role,
        "subscriptionTier": user.subscription_tier,
        "subscribedNiches": user.subscribed_niches or [],
        "phoneNumber": user.phone_number,
        "emailVerified": user.email_verified,
        "phoneVerified": user.phone_verified,
        "referralCode": user.referral_code,
        "createdAt": user.created_at.isoformat() if user.created_at else None,
    }


# Aura rewards for successful referrals
AURA_REFERRER_BONUS = 100
AURA_REFEREE_BONUS = 50


def _login_streak_transition(last_login, current_streak: int, now: datetime) -> tuple[int, int]:
    """Return (new_streak, aura_bonus) for a successful password login.

    Streaks are calendar-day based. Same-day repeat logins preserve the
    existing streak without awarding another bonus; exactly-one-day gaps
    increment it; longer gaps restart it.
    """
    if isinstance(last_login, datetime):
        if last_login.tzinfo:
            last_login = last_login.replace(tzinfo=None)
        now_naive = now.replace(tzinfo=None) if now.tzinfo else now
        days_since = (now_naive.date() - last_login.date()).days
        if days_since == 0:
            return current_streak, 0
        if days_since == 1:
            streak = current_streak + 1
            return streak, min(5 * streak, 50)
    return 1, 5


def apply_login_streak(user: User, now: datetime | None = None) -> int:
    """Apply the daily-login streak/Aura transition to any successful login.

    Password and passkey authentication must have identical gamification
    semantics; otherwise a user who switches to passkeys silently stops
    earning the daily streak the product advertises.
    """
    now = now or datetime.now(timezone.utc)
    last_login = user.last_login_at
    if isinstance(last_login, str):
        try:
            last_login = datetime.fromisoformat(last_login)
        except Exception:
            last_login = None
    user.login_streak, aura_bonus = _login_streak_transition(
        last_login,
        user.login_streak or 0,
        now,
    )
    if aura_bonus > 0:
        user.aura_points = (user.aura_points or 0) + aura_bonus
        from app.routers.community import _compute_aura_tier
        user.aura_tier = _compute_aura_tier(user.aura_points)
    user.last_login_at = now.replace(tzinfo=None)
    return aura_bonus


def create_access_token(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(seconds=ACCESS_TOKEN_EXPIRE_SECONDS)
    to_encode = {"sub": str(user_id), "exp": expire}
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    # jti makes every login a distinct refresh token, so web/mobile/desktop
    # can hold independent sessions instead of overwriting one shared token.
    to_encode = {"sub": str(user_id), "type": "refresh", "jti": secrets.token_urlsafe(16), "exp": expire}
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def _hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _refresh_expiry() -> datetime:
    return datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)


def create_auth_session(db: Session, user: User, request: Request | None = None) -> str:
    """Mint a refresh token and persist only its hash as a device session."""
    token = create_refresh_token(str(user.id))
    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=_hash_refresh_token(token),
        expires_at=_refresh_expiry(),
        user_agent=(request.headers.get("user-agent")[:300] if request else None),
        ip_address=(request.client.host if request and request.client else None),
    )
    db.add(session)
    return token


def reject_extension_client(credentials) -> None:
    """Guard for sensitive account endpoints — extension-scoped tokens (minted
    via the Lens pairing flow) must not delete accounts, change profile
    identity/phone, or manage sessions. The extension is a high-churn browser
    surface, so its bearer tokens are deliberately limited-scope."""
    if credentials is None:
        return
    try:
        payload = jwt.decode(credentials.credentials, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return  # get_current_user will reject properly
    if payload.get("client") == "extension":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Extension-scoped sessions cannot manage account security",
        )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token")

    try:
        payload = jwt.decode(credentials.credentials, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None or payload.get("type") == "refresh":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user = db.query(User).filter(User.id == UUID(user_id)).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


@router.post("/register")
async def register(
    request: Request,
    body: RegisterRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    rate_limit_or_429("auth-register", request_ip(request))
    existing = db.query(User).filter(User.email == body.email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User with this email already exists")

    # Store a phone number only when Firebase proves ownership. Registration
    # historically accepted any well-formed number, which polluted accounts
    # with uncontrolled PII and created collisions with later verified owners.
    phone_number = None
    phone_verified = False
    if body.phoneProof or body.phoneIdToken:
        if body.phoneProof:
            verified_phone = _verify_phone_proof_token(body.phoneProof)
        else:
            verified_phone = _verify_firebase_phone_token(body.phoneIdToken)
        if not verified_phone:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Phone verification failed — please verify your number again")
        if body.phoneNumber and verified_phone != body.phoneNumber:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verified phone number doesn't match the number entered")
        phone_number = verified_phone
        phone_verified = True
        # Reject if another account already owns this verified number
        if db.query(User).filter(User.phone_number == phone_number, User.phone_verified == True).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That phone number is already linked to another account")

    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        first_name=body.firstName,
        last_name=body.lastName,
        phone_number=phone_number,
        phone_verified=phone_verified,
        email_verified=False,
    )
    db.add(user)
    db.flush()  # Get user.id before commit

    # Generate a unique referral code for the new user
    for _ in range(20):
        code = _generate_referral_code()
        if not db.query(User).filter(User.referral_code == code).first():
            user.referral_code = code
            break
    if not user.referral_code:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Unable to generate referral code")

    # Process optional referral code used during signup. The referral is a
    # bonus and must never block account creation: an unknown/invalid code
    # (typo, or a circulated `?ref=GARBAGE` link) is skipped, not fatal —
    # the user can still claim a valid code afterwards via /referrals/claim.
    if body.referralCode:
        ref_code = body.referralCode.strip().upper()
        referrer = None
        if ref_code and ref_code != user.referral_code:
            referrer = db.query(User).filter(
                func.upper(User.referral_code) == ref_code,
                User.is_active == True,
            ).first()
        if not referrer:
            logger.warning("signup referral code %r not applied for %s", ref_code, user.email)
        else:
            user.referred_by = referrer.id
            user.aura_points = (user.aura_points or 0) + AURA_REFEREE_BONUS
            user.aura_tier = _compute_aura_tier(user.aura_points)

            referrer.referral_count = (referrer.referral_count or 0) + 1
            referrer.aura_points = (referrer.aura_points or 0) + AURA_REFERRER_BONUS
            referrer.aura_tier = _compute_aura_tier(referrer.aura_points)

            claim = ReferralClaim(
                referrer_id=referrer.id,
                referee_id=user.id,
                referral_code=referrer.referral_code,
                points_awarded=AURA_REFERRER_BONUS,
            )
            db.add(claim)

    # Product deal digest subscription. The address is only proven after the
    # email verification link is clicked, so keep the marketing row pending
    # until verify-email activates it. If the address previously unsubscribed,
    # do not recreate or reactivate it here.
    subscriber = db.query(NewsletterSubscriber).filter(NewsletterSubscriber.email == user.email).first()
    if not subscriber:
        db.add(NewsletterSubscriber(
            email=user.email,
            name=user.first_name,
            source="account_signup_pending",
            is_active=False,
        ))

    db.commit()
    db.refresh(user)

    access_token = create_access_token(str(user.id))
    refresh_token = create_auth_session(db, user, request)
    db.commit()

    # Send welcome + verification emails after the response. These are sync
    # Resend API calls and were measured at 40s+ end-to-end on production —
    # long enough for the mobile client's timeout to fire even though the
    # account had already been created. BackgroundTasks runs sync callables
    # in Starlette's threadpool, so auth latency is no longer coupled to the
    # email provider.
    background_tasks.add_task(send_welcome_email, user.email, user.first_name)
    background_tasks.add_task(
        send_verification_email,
        user.email,
        _make_email_verify_token(user.id),
        user.first_name,
    )

    return {
        "accessToken": access_token,
        "refreshToken": refresh_token,
        "expiresIn": ACCESS_TOKEN_EXPIRE_SECONDS,
        "user": _user_payload(user),
    }


def _make_email_verify_token(user_id) -> str:
    return jwt.encode(
        {"sub": str(user_id), "type": "email_verify", "exp": datetime.now(timezone.utc) + timedelta(hours=24)},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )


def _make_phone_proof_token(phone: str) -> str:
    """Short-lived signed claim that `phone` passed Telnyx Verify. The client
    attaches it to register/verify-phone so phone ownership is proven
    server-side — never trust a bare phoneNumber the client typed."""
    return jwt.encode(
        {"phone": phone, "type": "phone_verify", "exp": datetime.now(timezone.utc) + timedelta(minutes=10)},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )


def _verify_phone_proof_token(token: str) -> str | None:
    try:
        decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        if decoded.get("type") != "phone_verify":
            return None
        return decoded.get("phone")
    except JWTError:
        return None


def _verify_firebase_phone_token(id_token: str) -> str | None:
    """Verify a Firebase ID token and return its verified E.164 phone number, or None."""
    try:
        from app.services.firebase_service import _init_firebase
        app = _init_firebase()
        if not app:
            return None
        from firebase_admin import auth as fb_auth
        decoded = fb_auth.verify_id_token(id_token, app=app)
        return decoded.get("phone_number") or (decoded.get("firebase", {}).get("identities", {}).get("phone", [None])[0])
    except Exception:
        return None


class VerifyEmailRequest(BaseModel):
    token: str


@router.post("/verify-email")
async def verify_email(body: VerifyEmailRequest, db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(body.token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        if payload.get("type") != "email_verify":
            raise HTTPException(status_code=400, detail="Invalid verification link")
        user_id = payload.get("sub")
    except JWTError:
        raise HTTPException(status_code=400, detail="Verification link is invalid or expired — request a new one")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=400, detail="Account not found")

    user.email_verified = True

    # The account-signup digest row is marketing email, so it stays pending
    # until this proof of mailbox ownership. A pre-existing unsubscribe row is
    # intentionally untouched.
    subscriber = db.query(NewsletterSubscriber).filter(NewsletterSubscriber.email == user.email).first()
    if subscriber and subscriber.source == "account_signup_pending" and not subscriber.is_active:
        subscriber.is_active = True
        subscriber.source = "account_signup"
        subscriber.unsubscribed_at = None
        if subscriber.subscribed_at is None:
            subscriber.subscribed_at = datetime.utcnow()

    db.commit()
    return {"success": True, "message": "Email verified"}


@router.post("/resend-verification")
async def resend_verification(current_user: User = Depends(get_current_user)):
    if current_user.email_verified:
        return {"success": True, "message": "Email already verified"}
    send_verification_email(current_user.email, _make_email_verify_token(current_user.id), current_user.first_name)
    return {"success": True, "message": "Verification email sent"}


class VerifyPhoneRequest(BaseModel):
    idToken: str | None = None      # legacy Firebase Phone Auth path
    phoneProof: str | None = None   # server-signed proof from /auth/phone/confirm


class PhoneSendRequest(BaseModel):
    phoneNumber: str


class PhoneConfirmRequest(BaseModel):
    phoneNumber: str
    code: str


@router.post("/phone/send")
async def phone_send(request: Request, body: PhoneSendRequest):
    """Start a Telnyx Verify SMS verification for an E.164 phone number.

    Public by necessity (signup hasn't authenticated yet) — guarded by per-IP
    and per-destination rate limits since every send spends real SMS money.
    """
    rate_limit_or_429("auth-phone-send", request_ip(request))
    try:
        phone = normalize_phone(body.phoneNumber)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    rate_limit_or_429("auth-phone-send-num", phone, "Too many codes sent to this number — try again later")
    if not telnyx_verify_configured():
        raise HTTPException(status_code=503, detail="SMS verification is temporarily unavailable")
    try:
        verification_id = await send_sms_verification(phone)
    except TelnyxVerifyError as e:
        logger.warning("phone/send failed for %s: %s", phone, e.detail)
        raise HTTPException(
            status_code=502 if e.retryable else 400,
            detail=e.detail if not e.retryable else "Couldn't send SMS — try again later",
        )
    logger.info("phone/send: verification %s issued for %s", verification_id, phone)
    return {"success": True}


@router.post("/phone/confirm")
async def phone_confirm(request: Request, body: PhoneConfirmRequest):
    """Check the code Telnyx texted; on success return a short-lived signed
    phone proof the client attaches to register/verify-phone."""
    rate_limit_or_429("auth-phone-confirm", request_ip(request))
    code = body.code.strip()
    try:
        phone = normalize_phone(body.phoneNumber)
    except ValueError:
        raise HTTPException(status_code=400, detail="Wrong or expired code — request a new one")
    if not re.match(r"^\d{4,8}$", code):
        raise HTTPException(status_code=400, detail="Wrong or expired code — request a new one")
    try:
        result = await check_sms_verification(phone, code)
    except TelnyxVerifyError as e:
        logger.warning("phone/confirm upstream error for %s: %s", phone, e.detail)
        raise HTTPException(
            status_code=502 if e.retryable else 400,
            detail="Verification provider error — try again" if e.retryable else "Wrong or expired code — request a new one",
        )
    if result != "accepted":
        logger.warning("phone/confirm rejected for %s: telnyx=%s", phone, result)
        raise HTTPException(status_code=400, detail="Wrong or expired code — request a new one")
    logger.info("phone/confirm accepted for %s", phone)
    return {"success": True, "phoneProof": _make_phone_proof_token(phone)}


@router.post("/verify-phone")
async def verify_phone(
    body: VerifyPhoneRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Verify a phone number via a server-signed phone proof (Telnyx Verify)
    or a legacy Firebase Phone Auth ID token."""
    phone = None
    if body.phoneProof:
        phone = _verify_phone_proof_token(body.phoneProof)
    elif body.idToken:
        phone = _verify_firebase_phone_token(body.idToken)
    if not phone:
        raise HTTPException(status_code=400, detail="Phone verification failed — try again")

    conflict = db.query(User).filter(
        User.phone_number == phone,
        User.phone_verified == True,
        User.id != current_user.id,
    ).first()
    if conflict:
        raise HTTPException(status_code=409, detail="That phone number is already linked to another account")

    current_user.phone_number = phone
    current_user.phone_verified = True
    db.commit()
    return {"success": True, "phoneNumber": phone, "phoneVerified": True}


@router.post("/login")
async def login(request: Request, body: LoginRequest, db: Session = Depends(get_db)):
    rate_limit_or_429("auth-login", request_ip(request))
    user = db.query(User).filter(User.email == body.email).first()
    if user is None or not user.is_active or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    access_token = create_access_token(str(user.id))
    refresh_token = create_auth_session(db, user, request)

    # Daily login streak + Aura bonus. Compare calendar dates, not elapsed
    # 24-hour windows — a user who logs in at 11pm and again at 1am the next
    # day still logged in on consecutive days.
    aura_bonus = apply_login_streak(user)
    db.commit()

    return {
        "accessToken": access_token,
        "refreshToken": refresh_token,
        "expiresIn": ACCESS_TOKEN_EXPIRE_SECONDS,
        "user": _user_payload(user),
        "auraBonus": aura_bonus,
        "loginStreak": user.login_streak,
    }


@router.get("/profile")
async def profile(current_user: User = Depends(get_current_user)):
    return {"success": True, **_user_payload(current_user)}


@router.get("/me")
async def me(current_user: User = Depends(get_current_user)):
    """Alias for /profile that the frontend calls as /api/v1/auth/me."""
    return {"success": True, **_user_payload(current_user)}


class UpdateMeRequest(BaseModel):
    firstName: str | None = None
    lastName: str | None = None
    nickname: str | None = None

    @field_validator("firstName", "lastName")
    @classmethod
    def validate_name(cls, v):
        if v is None:
            return v
        v = v.strip()
        if not v or len(v) > 100:
            raise ValueError("Names must be 1-100 characters")
        return v

    @field_validator("nickname")
    @classmethod
    def validate_nickname(cls, v):
        if v is None:
            return v
        v = v.strip()
        if not v:
            return None  # clearing falls back to email local-part
        if len(v) > 60:
            raise ValueError("Nickname must be at most 60 characters")
        if "@" in v:
            raise ValueError("Nickname cannot contain @")
        return v


@router.put("/me")
async def update_me(
    body: UpdateMeRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reject_extension_client(credentials)
    """Update profile fields (first/last name, public nickname)."""
    if body.firstName is not None:
        current_user.first_name = body.firstName
    if body.lastName is not None:
        current_user.last_name = body.lastName
    if body.nickname is not None:
        current_user.nickname = body.nickname or None
    db.commit()
    return {
        "success": True,
        "firstName": current_user.first_name,
        "lastName": current_user.last_name,
        "nickname": current_user.nickname,
    }


@router.get("/me/niches")
async def get_my_niches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get the current user's niche subscriptions and all available niches."""
    available = [
        {
            "key": n.key,
            "name": n.display_name,
            "emoji": n.emoji,
            "description": n.description,
            "typical_margin": n.typical_margin,
        }
        for n in get_all_niches()
    ]
    return {
        "subscribed_niches": current_user.subscribed_niches or [],
        "available_niches": available,
    }


@router.put("/me/niches")
async def update_my_niches(
    body: UpdateNichePreferences,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update the current user's niche subscriptions.

    Send an empty list to subscribe to all niches (no filter).
    Only valid niche keys are accepted; unknown keys are rejected.
    """
    valid_keys = {n.key for n in get_all_niches()}
    invalid = [k for k in body.subscribed_niches if k not in valid_keys]
    if invalid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown niche(s): {', '.join(invalid)}",
        )

    current_user.subscribed_niches = list(body.subscribed_niches)
    db.commit()
    db.refresh(current_user)

    return {
        "success": True,
        "subscribed_niches": current_user.subscribed_niches or [],
    }


class UpdatePhone(BaseModel):
    phone_number: str


@router.put("/me/phone")
async def update_phone(
    body: UpdatePhone,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reject_extension_client(credentials)
    """Update the current user's phone number for SMS alerts.

    Only Hunter tier users receive SMS alerts. Bare US numbers are
    normalized to E.164 (+1 prefix) automatically.
    """
    try:
        phone = normalize_phone(body.phone_number)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if phone != current_user.phone_number:
        current_user.phone_verified = False
    current_user.phone_number = phone
    db.commit()
    db.refresh(current_user)

    return {
        "success": True,
        "phoneNumber": current_user.phone_number,
    }


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if len(v) > 128:
            raise ValueError("Password must be at most 128 characters")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one number")
        return v


def _issue_password_reset_token(db: Session, user: User) -> str:
    """Mint a one-time reset JWT and persist its jti server-side."""
    jti = secrets.token_urlsafe(18)
    expires_at = datetime.utcnow() + timedelta(hours=1)
    db.add(PasswordResetToken(
        user_id=user.id,
        jti=jti,
        expires_at=expires_at,
    ))
    return jwt.encode(
        {
            "sub": str(user.id),
            "type": "password_reset",
            "jti": jti,
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )


@router.post("/forgot-password")
async def forgot_password(
    body: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Request a password reset link. Always returns success (don't leak if email exists).

    When called with the internal service key (x-internal-key header, used by
    the trusted web worker), the response includes `_resetToken`/`_emailSent`
    so the worker can send a Resend fallback email if the backend send failed.
    Normal clients never receive those fields.
    """
    internal_key = request.headers.get("x-internal-key", "")
    is_internal = bool(settings.INTERNAL_API_KEY) and internal_key == settings.INTERNAL_API_KEY

    # Reset emails to arbitrary addresses = email-bomb vector, so throttle
    # per IP. Trusted-worker calls (which already proxy real end users and
    # arrive from shared egress IPs) are exempt.
    if is_internal:
        trusted_client_ip = request.headers.get("x-bargain-client-ip", "").strip()
        rate_limit_or_429("forgot-password", trusted_client_ip or "trusted-worker-unknown")
    else:
        rate_limit_or_429("forgot-password", request_ip(request))

    result: dict = {"success": True, "message": "If an account exists with that email, a reset link has been sent."}

    user = db.query(User).filter(User.email == body.email).first()
    if user:
        # Generate a short-lived one-time reset token (1 hour)
        reset_token = _issue_password_reset_token(db, user)
        db.commit()  # persist the one-time jti even if the mail provider fails
        email_sent = send_password_reset_email(user.email, reset_token, user.first_name)

        if is_internal:
            result["_resetToken"] = reset_token
            result["_emailSent"] = email_sent
            result["_sendTo"] = user.email
            result["_firstName"] = user.first_name

    return result


@router.post("/reset-password")
async def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)):
    """Reset password using a valid reset token."""
    try:
        payload = jwt.decode(body.token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        if payload.get("type") != "password_reset":
            raise HTTPException(status_code=400, detail="Invalid reset token")
        user_id = payload.get("sub")
    except JWTError:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")

    jti = payload.get("jti")
    if not jti:
        raise HTTPException(status_code=400, detail="Invalid reset token")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    now = datetime.utcnow()
    reset_row = db.query(PasswordResetToken).filter(PasswordResetToken.jti == jti).first()
    if (
        reset_row is None
        or reset_row.user_id != user.id
        or reset_row.used_at is not None
        or reset_row.revoked_at is not None
        or reset_row.expires_at <= now
    ):
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")

    user.hashed_password = hash_password(body.new_password)
    reset_row.used_at = now
    # A password reset invalidates every other outstanding reset link and all
    # existing refresh sessions. The token just consumed is single-use even if
    # the link remains inside its nominal one-hour JWT lifetime.
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.id != reset_row.id,
        PasswordResetToken.used_at.is_(None),
        PasswordResetToken.revoked_at.is_(None),
    ).update({PasswordResetToken.revoked_at: now}, synchronize_session=False)
    user.refresh_token = None
    db.query(AuthSession).filter(
        AuthSession.user_id == user.id,
        AuthSession.revoked_at.is_(None),
    ).update({AuthSession.revoked_at: now}, synchronize_session=False)
    db.commit()

    return {"success": True, "message": "Password reset successfully."}


@router.post("/refresh")
async def refresh(body: TokenRequest, request: Request, db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(body.token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        user_id = payload.get("sub")
        user_uuid = UUID(user_id)
    except (JWTError, ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user = db.query(User).filter(User.id == user_uuid).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    now = datetime.utcnow()
    token_hash = _hash_refresh_token(body.token)
    session = db.query(AuthSession).filter(
        AuthSession.user_id == user.id,
        AuthSession.refresh_token_hash == token_hash,
    ).first()

    # Transition path for sessions minted before auth_sessions existed: the
    # legacy column held one raw refresh token per user. Adopt that token into
    # a hashed session row once, without extending its original JWT lifetime.
    if session is None and user.refresh_token == body.token:
        exp = payload.get("exp")
        try:
            expires_at = datetime.utcfromtimestamp(exp) if exp else _refresh_expiry()
        except (TypeError, ValueError, OSError):
            expires_at = _refresh_expiry()
        session = AuthSession(
            user_id=user.id,
            refresh_token_hash=token_hash,
            expires_at=expires_at,
            user_agent=(request.headers.get("user-agent")[:300] if request else None),
            ip_address=(request.client.host if request and request.client else None),
        )
        db.add(session)
        user.refresh_token = None
        db.flush()

    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    session.last_used_at = now
    db.commit()

    access_token = create_access_token(str(user.id))
    # The refresh token is intentionally not rotated yet; returning it keeps
    # older clients tolerant if they choose to persist the echoed value.
    return {"accessToken": access_token, "refreshToken": body.token, "expiresIn": ACCESS_TOKEN_EXPIRE_SECONDS}


@router.post("/logout")
async def logout(body: TokenRequest, db: Session = Depends(get_db)):
    """Revoke one refresh-token session. The token itself is the capability."""
    token_hash = _hash_refresh_token(body.token)
    now = datetime.utcnow()
    db.query(AuthSession).filter(
        AuthSession.refresh_token_hash == token_hash,
        AuthSession.revoked_at.is_(None),
    ).update({AuthSession.revoked_at: now}, synchronize_session=False)
    # Legacy transition rows are single-use and should not be adoptable again.
    legacy_user = db.query(User).filter(User.refresh_token == body.token).first()
    if legacy_user is not None:
        legacy_user.refresh_token = None
    db.commit()
    return {"success": True}


@router.delete("/me")
async def delete_me(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reject_extension_client(credentials)
    """Self-service account deletion (Apple App Store 5.1.1(v) / GDPR erasure).

    Anonymizes the user row instead of hard-deleting it — ~20 tables carry
    users.id FKs without cascade (community threads, referral claims, pool
    commits, voucher wins, CRM notes), so a raw DELETE would either throw on
    a constraint or orphan shared/financial records. Matches the portfolio
    convention (dexana-api users.deleteById, prime-api users.remove):

      - PII scrubbed: email tombstoned to deleted-<id>@…invalid — which also
        frees the address for re-registration — name/phone/passkeys cleared
      - Sessions revoked: is_active=False kills get_current_user + login;
        refresh_token=None kills /refresh; passkey creds deleted
      - Alert/marketing flags off + FCM cleared so schedulers stop sending
        to the dead address
      - Personal data rows hard-deleted (watchlist, saved deals, alerts,
        lists, resale, claims ledger, votes, dropship saves/watches)
      - Community content kept (threads/comments/submissions persist, like
        every forum) with public attribution scrubbed to 'Deleted user'
      - Financial records kept under the anonymized id: subscriptions,
        referral claims, voucher wins, pool commits (Stripe is the source
        of truth; open auth-holds expire on their own ~7d)
      - Stripe subscription cancelled at period end (best-effort) so a paid
        user isn't billed after deleting
    """
    uid = current_user.id
    old_email = current_user.email
    old_phone = current_user.phone_number

    # Best-effort Stripe cancel-at-period-end — never block deletion on a
    # billing call; an unconfigured/failing Stripe must not trap the account.
    if current_user.stripe_subscription_id:
        try:
            from app.services import stripe_service
            stripe_service.cancel_subscription(current_user.stripe_subscription_id)
            for sub in db.query(Subscription).filter(Subscription.user_id == uid):
                sub.cancel_at_period_end = True
        except Exception:
            db.rollback()

    voter_key = f"user:{uid}"

    # Best-effort purge/scrub. Prod tables for some features are lazily
    # created and may not exist on every environment (e.g. webauthn_* on
    # prod today) — a missing table must NOT block the account tombstone,
    # so each statement commits independently and failures roll back and
    # continue. Same idiom as ensure_privacy_schema().
    def _sweep(fn) -> None:
        try:
            fn()
            db.commit()
        except Exception:
            db.rollback()

    # Personal rows — safe to hard-delete (no inbound FKs, no shared value).
    # Watch-notification rows go before the watches they reference; both are
    # user-personal alert state, not community/financial records.
    for model in (
        PriceDropNotification,
        StoreMatchNotification,
        DealWatch,
        StoreWatch,
        WatchlistItem,
        SavedDeal,
        Alert,
        UserListItem,
        ResaleListing,
        DealClaim,
        DealVote,
        DropshipSaved,
        DropshipWatch,
        DropshipChannelVote,
        WebAuthnCredential,
    ):
        _sweep(
            lambda m=model: db.query(m).filter(m.user_id == uid).delete(synchronize_session=False)
        )

    _sweep(lambda: db.query(DealThreadVote).filter(DealThreadVote.voter_id == voter_key).delete(synchronize_session=False))
    _sweep(lambda: db.query(FeatureRequestVote).filter(FeatureRequestVote.voter_id == voter_key).delete(synchronize_session=False))
    _sweep(lambda: db.query(WebAuthnChallenge).filter(
        WebAuthnChallenge.key.in_([f"reg:{uid}", f"auth:{old_email}"])
    ).delete(synchronize_session=False))

    # Raw-identifier PII stored outside the users table.
    _sweep(lambda: db.query(NewsletterSubscriber).filter(NewsletterSubscriber.email == old_email).delete(synchronize_session=False))
    recipients = [r for r in (old_email, old_phone) if r]
    if recipients:
        _sweep(lambda: db.query(NotificationLog).filter(NotificationLog.recipient.in_(recipients)).update(
            {NotificationLog.recipient: None}, synchronize_session=False
        ))

    # Community content survives; public attribution scrubbed.
    _sweep(lambda: db.query(DealThread).filter(DealThread.author_user_id == uid).update(
        {DealThread.author_name: "Deleted user", DealThread.author_email: None},
        synchronize_session=False,
    ))
    _sweep(lambda: db.query(DealThreadComment).filter(DealThreadComment.user_id == uid).update(
        {DealThreadComment.author_name: "Deleted user"}, synchronize_session=False
    ))
    _sweep(lambda: db.query(FeatureRequest).filter(FeatureRequest.user_id == uid).update(
        {FeatureRequest.author_name: "Deleted user", FeatureRequest.author_email: None},
        synchronize_session=False,
    ))

    _sweep(lambda: db.query(AuthSession).filter(
        AuthSession.user_id == uid,
        AuthSession.revoked_at.is_(None),
    ).update({AuthSession.revoked_at: datetime.utcnow()}, synchronize_session=False))

    # Tombstone the user row.
    current_user.email = f"deleted-{uid}@deleted.bargainhuntrs.invalid"
    # Not a bcrypt hash — verify_password() returns False, so login is dead.
    current_user.hashed_password = f"!deleted-{uid}"
    current_user.first_name = "Deleted"
    current_user.last_name = "User"
    current_user.nickname = "Deleted user"
    current_user.phone_number = None
    current_user.phone_verified = False
    current_user.email_verified = False
    current_user.is_active = False
    current_user.refresh_token = None
    current_user.fcm_token = None
    current_user.email_deal_alerts = False
    current_user.sms_deal_alerts = False
    current_user.discord_alerts = False
    current_user.telegram_alerts = False
    current_user.push_notifications = False
    current_user.weekly_digest = False
    current_user.glitch_alerts = False
    current_user.subscribed_niches = []
    current_user.credential_id = None
    current_user.public_key = None
    current_user.sign_count = 0
    current_user.aaguid = None
    current_user.referral_code = None
    current_user.is_verified_seller = False
    current_user.seller_store_name = None
    current_user.seller_website = None
    current_user.deleted_at = datetime.now(timezone.utc)
    db.commit()

    return {"success": True, "message": "Account deleted"}
