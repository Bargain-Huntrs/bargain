"""Transactional email service for BargainHuntrs using Resend.

Sends welcome, password reset, and deal approval emails.
Falls back to console logging when RESEND_API_KEY is not set.
"""
import logging
from html import escape as html_escape
from typing import Optional

from app.core.config import settings

# uvicorn's logger is the one pm2 captures with useful formatting; the plain
# module logger is silent under the production uvicorn invocation, which makes
# transactional-send verification impossible exactly when it matters.
logger = logging.getLogger("uvicorn")

_BRAND = {
    "name": "BargainHuntrs",
    "tagline": "Retail price tracking and deal research.",
    "logo_url": "https://bargainhuntrs.com/icons/icon-fox-192.png",
    "site_url": "https://bargainhuntrs.com",
    "accent": "#2563eb",
    "header_bg": "#0f172a",
}


def _branded(*, preheader: str = "", heading: str = "", body: str, footer_note: str = "") -> str:
    """Table-based, inline-styled shell — safe across Gmail/Outlook/Apple Mail."""
    b = _BRAND
    pre = (
        f'<div style="display:none;max-height:0;overflow:hidden;">{preheader}</div>'
        if preheader
        else ""
    )
    head = (
        f'<h1 style="margin:0 0 16px;font-size:22px;font-weight:600;color:#0f172a;">{heading}</h1>'
        if heading
        else ""
    )
    return f"""{pre}
<!DOCTYPE html>
<html><body style="margin:0;padding:0;background-color:#f1f5f9;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background-color:#f1f5f9;">
<tr><td align="center" style="padding:32px 16px;">
  <table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;">
    <tr><td style="background-color:{b['header_bg']};border-radius:12px 12px 0 0;padding:20px 32px;">
      <table role="presentation" cellpadding="0" cellspacing="0"><tr>
        <td><img src="{b['logo_url']}" width="36" height="36" alt="{b['name']}" style="display:block;border-radius:8px;" /></td>
        <td style="padding-left:12px;font-family:Arial,sans-serif;font-size:20px;font-weight:700;color:#ffffff;letter-spacing:-0.3px;">{b['name']}</td>
      </tr></table>
    </td></tr>
    <tr><td style="background-color:#ffffff;padding:32px;font-family:Arial,sans-serif;font-size:15px;line-height:1.6;color:#1f2937;">
      {head}{body}
    </td></tr>
    <tr><td style="background-color:#ffffff;border-top:1px solid #e2e8f0;border-radius:0 0 12px 12px;padding:20px 32px;font-family:Arial,sans-serif;font-size:12px;color:#64748b;line-height:1.5;">
      {footer_note}
      <p style="margin:8px 0 0;"><a href="{b['site_url']}" style="color:{b['accent']};text-decoration:none;">{b['name']}</a> &middot; {b['tagline']}</p>
    </td></tr>
  </table>
</td></tr>
</table>
</body></html>"""


def _cta(url: str, label: str, accent: Optional[str] = None) -> str:
    color = accent or _BRAND["accent"]
    return (
        f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:24px auto;"><tr>'
        f'<td style="background-color:{color};border-radius:8px;">'
        f'<a href="{url}" style="display:inline-block;padding:14px 32px;font-family:Arial,sans-serif;'
        f'font-size:15px;font-weight:600;color:#ffffff;text-decoration:none;">{label}</a>'
        f"</td></tr></table>"
    )


def _link_fallback(url: str) -> str:
    return (
        f"<p style=\"font-size:13px;color:#64748b;\">If the button doesn't work, copy and paste this link:"
        f'<br /><a href="{url}" style="color:{_BRAND["accent"]};word-break:break-all;">{url}</a></p>'
    )


def _plain_text_html(text: str) -> str:
    """Minimal HTML companion for a plaintext-feeling transactional email."""
    return (
        '<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.55;'
        f'color:#111827;white-space:pre-wrap">{html_escape(text)}</div>'
    )

# alias — the marketplace transactional layer (order confirmation, dispatch,
# refund, payout) was written against this name; without it every one of those
# emails raised NameError inside the fire-and-forget handlers and silently
# never sent. caught by the seller-journey integration test 2026-12-31.
_text_to_html = _plain_text_html


def _send_email(to_email: str, subject: str, html_body: str, text_body: Optional[str] = None) -> bool:
    """Send an email via Resend. Returns True on success, False on failure."""
    if not settings.RESEND_API_KEY:
        logger.info(f"[EMAIL CONSOLE] To: {to_email} | Subject: {subject}")
        return False

    try:
        from app.services.postmaster import try_postmaster

        pm = try_postmaster("bargain.transactional", to_email, subject, html_body, text_body)
        if pm == "sent":
            logger.info(f"Email sent to {to_email} via postmaster")
            return True
        if pm == "stop":
            return False
        import resend
        resend.api_key = settings.RESEND_API_KEY

        params = {
            "from": settings.ALERT_FROM_EMAIL,
            "to": [to_email],
            "subject": subject,
            "html": html_body,
        }
        if text_body is not None:
            params["text"] = text_body
        response = resend.Emails.send(params)
        logger.info(f"Email sent to {to_email}: {response}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {e}")
        return False


def send_welcome_email(email: str, first_name: Optional[str] = None) -> bool:
    """Send the canonical team-voice welcome email to a newly registered user."""
    name = (first_name or "").strip() or "there"
    text = f"""Hi {name},

Welcome to BargainHuntrs — you now have the deal feed, the arbitrage tools, all of it.

One question from the team: what are you hunting? Flips, retail arbitrage, a
specific category?

We read every reply — and what you're hunting shapes what the feed prioritizes next.

The BargainHuntrs Team"""
    return _send_email(
        email,
        "Welcome to BargainHuntrs — one question",
        _plain_text_html(text),
        text,
    )


def _escaped_display_name(first_name: Optional[str]) -> str:
    return html_escape((first_name or "").strip()) or "there"


def send_password_reset_email(email: str, reset_token: str, first_name: Optional[str] = None) -> bool:
    """Send a password reset email with a reset link."""
    name = _escaped_display_name(first_name)
    reset_url = f"https://bargainhuntrs.com/reset-password?token={reset_token}"
    html = _branded(
        preheader="Reset your BargainHuntrs password.",
        heading=f"Reset your password, {name}",
        body=f"""
            <p>We received a request to reset your BargainHuntrs password. Click the
            button below to set a new password:</p>
            {_cta(reset_url, 'Reset Password')}
            {_link_fallback(reset_url)}
        """,
        footer_note="This link expires in 1 hour. If you didn&rsquo;t request a reset, your password stays unchanged.",
    )
    return _send_email(email, "Reset your BargainHuntrs password", html)


def send_verification_email(email: str, token: str, first_name: Optional[str] = None) -> bool:
    """Send an email-verification link (24h expiry)."""
    name = _escaped_display_name(first_name)
    verify_url = f"{settings.FRONTEND_URL}/verify-email?token={token}"
    html = _branded(
        preheader="Confirm your email to activate your account.",
        heading=f"Verify your email, {name}",
        body=f"""
            <p>Confirm this email address for your BargainHuntrs account by clicking
            the button below:</p>
            {_cta(verify_url, 'Verify Email')}
            {_link_fallback(verify_url)}
        """,
        footer_note="This link expires in 24 hours. If you didn&rsquo;t create an account, you can safely ignore this email.",
    )
    return _send_email(email, "Verify your BargainHuntrs email", html)


def send_deal_approved_email(email: str, deal_title: str, first_name: Optional[str] = None) -> bool:
    """Send an email when a user's submitted deal is approved."""
    name = _escaped_display_name(first_name)
    safe_title = html_escape(deal_title)
    subject_title = " ".join(deal_title.split())[:80]
    html = _branded(
        preheader="Your submitted deal is live!",
        heading=f"Nice find, {name}!",
        body=f"""
            <p>Your submitted deal <strong>&ldquo;{safe_title}&rdquo;</strong> has been approved
            and is now live on BargainHuntrs. The community can now vote on it.</p>
            <div style="background:#ecfdf5;border-radius:8px;padding:16px;margin:20px 0;">
                <p style="color:#059669;margin:0;font-weight:600;">+50 Aura Points awarded!</p>
            </div>
            <p>Keep submitting deals to climb the leaderboard and reach GOAT status.</p>
            {_cta('https://bargainhuntrs.com/community', 'View Your Deal', '#059669')}
        """,
        footer_note="You received this email because a deal you submitted was approved.",
    )
    return _send_email(email, f"Your deal '{subject_title}' was approved!", html)


def send_partner_approved_email(email: str, tier: str, live_cap: int, graduation_at: int, first_name: Optional[str] = None) -> bool:
    """Notify a seller their marketplace application was approved. The recruiting
    funnel dies silently without this — approval means nothing if the seller
    never learns it happened."""
    name = _escaped_display_name(first_name)
    if tier == "probation":
        terms = f"""Your shelf starts at <strong>{live_cap} live listings</strong>. Prove yourself on the small shelf
            and the cap relaxes itself — at <strong>{graduation_at} proven orders</strong> you graduate automatically.
            No asking, no waiting on anyone."""
    else:
        terms = f"""You're on the trusted tier — up to <strong>{live_cap} live listings</strong>."""
    html = _branded(
        preheader="Your shelf is open — list your first find",
        heading=f"You're approved, {name}.",
        body=f"""
            <p>Your partner application was approved by a human (they&apos;re all reviewed by humans —
            that&apos;s the quality bar that keeps the feed worth browsing).</p>
            <div style="background:#ecfdf5;border-radius:8px;padding:16px;margin:20px 0;">
                <p style="color:#059669;margin:0;">{terms}</p>
            </div>
            <p>The deal in one line: snap 4 real photos, the comps engine prices against real sold data,
            you keep <strong>90%</strong> of every sale. That&apos;s the whole fee.</p>
            {_cta('https://bargainhuntrs.com/sell/new', 'List Your First Find', '#059669')}
        """,
        footer_note="You received this email because your BargainHuntrs partner application was approved.",
    )
    return _send_email(email, "You're approved — your shelf is open", html)


def send_partner_suspended_email(email: str, reason_note: str, first_name: Optional[str] = None) -> bool:
    """Notify a seller of suspension WITH the reason and path back. Fix-before-strike
    is the differentiation — due process isn't a courtesy, it's the product."""
    name = _escaped_display_name(first_name)
    safe_note = html_escape(reason_note)
    html = _branded(
        preheader="Your seller account — what happened and what corrects it",
        heading=f"Account suspended, {name} — here&apos;s exactly why.",
        body=f"""
            <p>We don&apos;t do silent algorithmic kills. Your seller account is suspended,
            and you deserve the specifics:</p>
            <div style="background:#fef2f2;border-radius:8px;padding:16px;margin:20px 0;">
                <p style="color:#991b1b;margin:0;">{safe_note}</p>
            </div>
            <p>Correct what&apos;s described above and reply to this email — a person reads these.
            Suspension here always comes with the reason and the path back.</p>
        """,
        footer_note="You received this email because your BargainHuntrs seller account status changed.",
    )
    return _send_email(email, "Your seller account: what happened and what corrects it", html)


def send_price_drop_alert_email(
    email: str,
    drops: list[dict],
    first_name: Optional[str] = None,
    store_matches: Optional[list[dict]] = None,
) -> bool:
    """Send one batched watch-digest email.

    ``drops`` items: {title, deal_id, old_price, new_price, retailer}.
    ``store_matches`` items: {title, deal_id, price, retailer}. The two
    sections share this one send so store watches extend the existing digest
    machinery instead of creating parallel per-deal mail. Plain facts only —
    no urgency/scarcity copy (owner rule).
    """
    store_matches = store_matches or []
    if not drops and not store_matches:
        return False
    name = (first_name or "").strip() or "there"
    site = _BRAND["site_url"]
    manage_url = f"{site}/watching"

    sections_html = []
    sections_text = []

    if drops:
        lines_html = []
        lines_text = []
        for d in drops[:20]:
            title = html_escape(str(d.get("title") or "Watched deal"))[:160]
            old_p = float(d.get("old_price") or 0)
            new_p = float(d.get("new_price") or 0)
            url = f"{site}/deals/{d.get('deal_id')}"
            lines_html.append(
                f'<tr><td style="padding:12px 0;border-bottom:1px solid #e2e8f0;">'
                f'<a href="{url}" style="color:#0f172a;font-weight:600;text-decoration:none;">{title}</a>'
                f'<div style="margin-top:4px;font-size:14px;color:#64748b;">'
                f'Was ${old_p:.2f} &rarr; <span style="color:#059669;font-weight:700;">now ${new_p:.2f}</span>'
                f' &middot; <a href="{url}" style="color:{_BRAND["accent"]};">view deal</a>'
                f"</div></td></tr>"
            )
            lines_text.append(f"- {d.get('title')}\n  Was ${old_p:.2f} -> now ${new_p:.2f}\n  {url}")
        sections_html.append(
            '<h2 style="margin:18px 0 4px;font-size:17px;color:#0f172a;">Price drops</h2>'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{"".join(lines_html)}</table>'
        )
        sections_text.append("Price drops:\n" + "\n\n".join(lines_text))

    if store_matches:
        lines_html = []
        lines_text = []
        for m in store_matches[:20]:
            title = html_escape(str(m.get("title") or "New deal"))[:160]
            price = float(m.get("price") or 0)
            retailer = html_escape(str(m.get("retailer") or "").replace("_", " "))[:80]
            url = f"{site}/deals/{m.get('deal_id')}"
            lines_html.append(
                f'<tr><td style="padding:12px 0;border-bottom:1px solid #e2e8f0;">'
                f'<a href="{url}" style="color:#0f172a;font-weight:600;text-decoration:none;">{title}</a>'
                f'<div style="margin-top:4px;font-size:14px;color:#64748b;">'
                f'${price:.2f} at {retailer}'
                f' &middot; <a href="{url}" style="color:{_BRAND["accent"]};">view deal</a>'
                f"</div></td></tr>"
            )
            lines_text.append(
                f"- {m.get('title')}\n  ${price:.2f} at {str(m.get('retailer') or '').replace('_', ' ')}\n  {url}"
            )
        sections_html.append(
            '<h2 style="margin:18px 0 4px;font-size:17px;color:#0f172a;">New deals at stores you watch</h2>'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{"".join(lines_html)}</table>'
        )
        sections_text.append("New deals at stores you watch:\n" + "\n\n".join(lines_text))

    drop_count = len(drops)
    store_count = len(store_matches)
    if drop_count and store_count:
        subject = f"Watch digest: {drop_count} price drop{'s' if drop_count != 1 else ''}, {store_count} new store deal{'s' if store_count != 1 else ''}"
    elif drop_count:
        subject = (
            f"Price drop: {str(drops[0].get('title') or 'watched deal')[:60]}"
            if drop_count == 1
            else f"{drop_count} price drops on your watched deals"
        )
    else:
        first_retailer = str(store_matches[0].get("retailer") or "watched store").replace("_", " ")
        subject = (
            f"New {first_retailer} deal: {str(store_matches[0].get('title') or 'new deal')[:48]}"
            if store_count == 1
            else f"{store_count} new deals at stores you watch"
        )

    address = (getattr(settings, "MAILING_ADDRESS", "") or "").strip()
    address_html = f"{html_escape(address)}<br />" if address else ""
    address_text = f"{address}\n" if address else ""

    if drop_count and store_count:
        intro = "Your watched deals and stores have new updates:"
    elif drop_count:
        intro = "A deal you are watching dropped in price:" if drop_count == 1 else "Deals you are watching dropped in price:"
    else:
        intro = "A new deal was found at a store you watch:" if store_count == 1 else "New deals were found at stores you watch:"

    body = f"""
        <p>Hi {html_escape(name)},</p>
        <p>{intro}</p>
        {''.join(sections_html)}
        <p style="font-size:13px;color:#64748b;margin-top:20px;">
          Prices come from retailer feeds and can change or go out of stock at any time —
          verify the live merchant price before buying.
        </p>
        {_cta(manage_url, 'Manage Your Alerts')}
    """
    footer = (
        f"You received this email because you watch deals or stores on BargainHuntrs.<br />"
        f'{address_html}'
        f'<a href="{manage_url}" style="color:{_BRAND["accent"]};text-decoration:underline;">Manage or turn off watch alerts</a>'
    )
    total = drop_count + store_count
    heading = (
        "Watch digest"
        if drop_count and store_count
        else "Price drop alert"
        if drop_count
        else "New store deals"
    )
    html = _branded(
        preheader=f"{'1 watch alert' if total == 1 else f'{total} watch alerts'} from BargainHuntrs",
        heading=heading,
        body=body,
        footer_note=footer,
    )
    text = (
        f"Hi {name},\n\n"
        f"{intro}\n\n"
        + "\n\n".join(sections_text)
        + f"\n\nPrices come from retailer feeds and can change or go out of stock — verify the live merchant price before buying."
        f"\n\nManage or turn off watch alerts: {manage_url}\n{address_text}"
    )
    return _send_email(email, subject, html, text)


def send_bolo_match_email(email: str, matches: list[dict], first_name: Optional[str] = None) -> bool:
    """Send one batched BOLO-match email for a user's lookout items.

    ``matches`` items: {item_title, title, deal_id, price, retailer}.
    Plain facts only — no urgency/scarcity copy (owner rule).
    """
    if not matches:
        return False
    name = (first_name or "").strip() or "there"
    site = _BRAND["site_url"]
    manage_url = f"{site}/dashboard"

    lines_html = []
    lines_text = []
    for m in matches[:20]:
        title = html_escape(str(m.get("title") or "New deal"))[:160]
        item_title = html_escape(str(m.get("item_title") or ""))[:120]
        price = float(m.get("price") or 0)
        retailer = html_escape(str(m.get("retailer") or ""))[:60]
        url = f"{site}/deals/{m.get('deal_id')}"
        label = f'BOLO &ldquo;{item_title}&rdquo; matched' if item_title else "BOLO matched"
        lines_html.append(
            f'<tr><td style="padding:12px 0;border-bottom:1px solid #e2e8f0;">'
            f'<a href="{url}" style="color:#0f172a;font-weight:600;text-decoration:none;">{title}</a>'
            f'<div style="margin-top:4px;font-size:14px;color:#64748b;">'
            f'{label} &middot; ${price:.2f} at {retailer}'
            f' &middot; <a href="{url}" style="color:{_BRAND["accent"]};">view deal</a>'
            f"</div></td></tr>"
        )
        lines_text.append(
            f"- {m.get('title')}\n  BOLO \"{m.get('item_title') or ''}\" matched — ${price:.2f} at {m.get('retailer') or ''}\n  {url}"
        )

    count = len(matches)
    subject = (
        f"BOLO hit: {str(matches[0].get('title') or 'new deal')[:60]}"
        if count == 1
        else f"{count} new deals matched your BOLO list"
    )

    address = (getattr(settings, "MAILING_ADDRESS", "") or "").strip()
    address_html = f"{html_escape(address)}<br />" if address else ""
    address_text = f"{address}\n" if address else ""

    body = f"""
        <p>Hi {html_escape(name)},</p>
        <p>{'A new deal matches an item on your' if count == 1 else 'New deals match items on your'} BOLO (be-on-lookout) list:</p>
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
          {''.join(lines_html)}
        </table>
        <p style="font-size:13px;color:#64748b;margin-top:20px;">
          Prices come from retailer feeds and can change or go out of stock at any time —
          verify the live merchant price before buying.
        </p>
        {_cta(manage_url, 'View Your BOLO List')}
    """
    footer = (
        f"You received this email because a new deal matched your BOLO list on BargainHuntrs.<br />"
        f'{address_html}'
        f'<a href="{manage_url}" style="color:{_BRAND["accent"]};text-decoration:underline;">Manage your BOLO items</a>'
    )
    html = _branded(
        preheader=f"{'1 new deal matched' if count == 1 else f'{count} new deals matched'} your BOLO list",
        heading="BOLO match",
        body=body,
        footer_note=footer,
    )
    text = (
        f"Hi {name},\n\n"
        f"{'A new deal matches an item on your' if count == 1 else 'New deals match items on your'} BOLO list:\n\n"
        + "\n\n".join(lines_text)
        + f"\n\nPrices come from retailer feeds and can change or go out of stock — verify the live merchant price before buying."
        f"\n\nManage your BOLO items: {manage_url}\n{address_text}"
    )
    return _send_email(email, subject, html, text)


# ─── Marketplace transactional (vision 2026-12-30) ─────────────────────────
# Team voice always — never the owner's name (portfolio FINAL invariant).
# Buyer PII is used for fulfillment/transactional only, never marketing
# (legal review #7) — these are all transactional by construction.


def send_demand_fulfilled_email(email: str, item_title: str, item_id: str,
                                price: float, quantity_wanted: int = 1,
                                first_name: Optional[str] = None) -> bool:
    """The demand loop closing: a user asked for this product through the Lens
    (or the request panel), the selection pipeline validated it, and it just
    listed. Plain facts — no urgency copy (owner rule)."""
    name = (first_name or "").strip() or "there"
    qty_line = ""
    if quantity_wanted and quantity_wanted > 1:
        qty_line = f"\nYou asked for {quantity_wanted} units — multi-quantity checkout is supported on this one."
    text = f"""Hi {name},

You asked for this one — and it's here.

{item_title}
Price: ${price:.2f} — comps-validated against real sold listings, as always.{qty_line}

View it:
https://www.bargainhuntrs.com/marketplace/item/{item_id}

You're getting this because you tapped "request this product" on a retail
page. One email per product, ever — no drip, no sequence.

The BargainHuntrs Team"""
    return _send_email(email, f"You asked for this — {item_title[:50]}", _text_to_html(text), text)


def send_order_confirmation_buyer(email: str, order_id: str, item_title: str, total: float) -> bool:
    text = f"""Hi,

Your order is in — thanks for buying from a BargainHuntrs seller.

{item_title}
Total: ${total:.2f}

What happens now: the seller packs and ships within 2 business days, always
with tracking. You'll get another email the moment it's on the way.

Track your order anytime:
https://www.bargainhuntrs.com/marketplace/order/{order_id}

Every purchase is covered by 30-day returns, any reason — and a human answers
if anything goes sideways.

The BargainHuntrs Team"""
    return _send_email(email, f"Order confirmed — {item_title[:60]}", _text_to_html(text), text)


def send_new_order_seller(email: str, order_id: str, item_title: str, payout: float, deadline: str) -> bool:
    text = f"""Hi,

Your find sold!

{item_title}
Your payout after the flat 10%: ${payout:.2f}

Now the important part: ship by {deadline}. The 2-business-day dispatch
standard is what makes buyers trust this marketplace — it's the whole platform.

Enter the carrier and tracking number in your dashboard:
https://www.bargainhuntrs.com/sell/listings

The BargainHuntrs Team"""
    return _send_email(email, f"You sold something — ship it by {deadline}", _text_to_html(text), text)


def send_dispatch_buyer(email: str, order_id: str, item_title: str, carrier: str, tracking: str) -> bool:
    text = f"""Hi,

It's on the way!

{item_title}
Carrier: {carrier}
Tracking: {tracking}

When it arrives, confirming delivery takes one tap and releases the seller's
payout:
https://www.bargainhuntrs.com/marketplace/order/{order_id}

Anything wrong when it shows up? 30-day returns, any reason — same link.

The BargainHuntrs Team"""
    return _send_email(email, f"Shipped — {item_title[:60]}", _text_to_html(text), text)


def send_refund_buyer(email: str, item_title: str, amount: float, returnless: bool) -> bool:
    keep_line = "\nNo need to ship anything back — keep or donate the item.\n" if returnless else ""
    text = f"""Hi,

Your refund for {item_title} is issued: ${amount:.2f}.
It lands back on your card within a few days depending on your bank.
{keep_line}
Sorry this one didn't work out — the feed has new finds daily.

The BargainHuntrs Team"""
    return _send_email(email, f"Refund issued — ${amount:.2f}", _text_to_html(text), text)


def send_payout_released_seller(email: str, item_title: str, amount: float) -> bool:
    text = f"""Hi,

Payout released: ${amount:.2f} for {item_title}.
It's moving to your connected bank account now.

That's the whole deal — you hunted it, you shipped it, you kept 90%.

The BargainHuntrs Team"""
    return _send_email(email, f"Payout released — ${amount:.2f}", _text_to_html(text), text)


def send_order_auto_completed_buyer(email: str, order_id: str, item_title: str) -> bool:
    text = f"""Hi,

Your order for {item_title} has been marked delivered — the delivery window
closed with no issues reported, so the order is complete and the seller's
payout is released.

If something IS wrong, you are still fully covered: 30-day returns, any
reason, from right here:
https://www.bargainhuntrs.com/orders

The BargainHuntrs Team"""
    return _send_email(email, f"Order complete — {item_title[:60]}", _text_to_html(text), text)


def send_ship_default_cancel_buyer(email: str, item_title: str, amount: float) -> bool:
    text = f"""Hi,

We're cancelling your order for {item_title} and refunding you in full:
${amount:.2f} lands back on your card within a few days depending on your bank.

Why: the seller didn't ship within the dispatch window — that's a hard rule
here, and when it breaks, you never wait wondering. Full refund, automatically,
no need to ask.

Sorry this one fell through — the feed has new finds daily.

The BargainHuntrs Team"""
    return _send_email(email, f"Order cancelled + full refund — ${amount:.2f}", _text_to_html(text), text)


def send_ship_default_notice_seller(email: str, item_title: str) -> bool:
    text = f"""Hi,

Your sale of {item_title} was cancelled and the buyer fully refunded — the
dispatch deadline passed without tracking, and unshipped orders can't sit
open on this marketplace.

This counts against your ship-on-time rate, which is part of your seller
standing. Sellers who keep missing the window don't stay on the platform —
the 2-business-day standard is the whole trust machine.

If this was a one-off, your next sale is a fresh chance to be early.

The BargainHuntrs Team"""
    return _send_email(email, f"Sale cancelled — dispatch deadline missed", _text_to_html(text), text)

def send_new_message_notice(email: str, sender_label: str, preview: str) -> bool:
    text = f"""Hi,

{sender_label} sent you a message on BargainHuntrs:

"{preview}"

Read and reply:
https://www.bargainhuntrs.com/messages

The BargainHuntrs Team"""
    return _send_email(email, "New message on BargainHuntrs", _text_to_html(text), text)

def send_ops_notice(subject: str, lines: list[str]) -> bool:
    """Internal ops notification — plain, fast, never branded marketing voice."""
    import os
    # cron/spawned contexts don't inherit the app process env — fall back to
    # pydantic settings, which reads .env directly. (caught 2027-01-01: the
    # selection-scan ops hook would have been silently dead in cron forever.)
    to = (os.environ.get("ADMIN_OPS_EMAIL") or getattr(settings, "ADMIN_OPS_EMAIL", "")).strip()
    if not to:
        return False
    text = "\n".join(lines) + "\n\n— the machine"
    return _send_email(to, subject, _text_to_html(text), text)


def send_partner_application_ops(email: str) -> bool:
    return send_ops_notice(
        f"Seller application: {email}",
        ["A seller just applied.", "", f"email: {email}", "",
         "approve or decline:", "https://www.bargainhuntrs.com/admin/sellers"])

def send_return_approved_buyer(email: str, item_title: str, shipping_paid_by: str, note: str = None) -> bool:
    ship_line = {
        "seller": "Return shipping is on the seller — this one was their miss, not yours.",
        "platform": "Return shipping is covered — on us this time.",
    }.get(shipping_paid_by, "Return shipping is on you for this one — the item itself refunds in full when it arrives.")
    note_line = f"\nNote from the review team: {note}\n" if note else ""
    text = f"""Hi,

Your return for {item_title} is approved.

What happens now: pack the item and send it back — reply to this email if you
need the return address confirmed. {ship_line}
{note_line}
The moment it arrives, your refund processes — hours, not weeks.

The BargainHuntrs Team"""
    return _send_email(email, f"Return approved — {item_title[:50]}", _text_to_html(text), text)


def send_return_denied_buyer(email: str, item_title: str, note: str) -> bool:
    text = f"""Hi,

After a human review, your return request for {item_title} was declined.

Why: {note}

If this reads wrong — or you have evidence we didn't see — reply to this
email. A person answers, and decisions get re-opened when the facts ask for it.

The BargainHuntrs Team"""
    return _send_email(email, f"Return request update — {item_title[:50]}", _text_to_html(text), text)


def send_return_requested_ops(buyer_email: str, item_title: str, reason_code: str, amount: float) -> bool:
    return send_ops_notice(
        f"Return needs review: {item_title[:50]}",
        ["A return is waiting in the review queue.", "",
         f"item: {item_title}", f"buyer: {buyer_email}",
         f"reason: {reason_code}", f"amount: ${amount:.2f}", "",
         "review it:", "https://www.bargainhuntrs.com/admin/returns"])

def send_return_opened_seller(email: str, item_title: str, reason_code: str) -> bool:
    friendly = reason_code.replace("_", " ") if reason_code else "no reason given"
    text = f"""Hi,

A return was opened on your sale of {item_title}.

Reason given: {friendly}

What happens now: the return goes through review — if it was a not-as-described
or condition claim, expect the photos the buyer provided to decide it. If the
item comes back physically, it returns to your hands and relists.

Nothing is debited without a human looking at the evidence — that's the deal
in both directions.

The BargainHuntrs Team"""
    return _send_email(email, f"Return opened — {item_title[:50]}", _text_to_html(text), text)

def send_ship_reminder_seller(email: str, item_title: str, deadline: str) -> bool:
    text = f"""Hi,

Your sale of {item_title} is waiting on you — the dispatch deadline is {deadline}.

Unshipped orders don't sit here: past the deadline they cancel automatically,
the buyer is refunded in full, and it counts against your ship-on-time rate —
which is part of your seller standing.

Ten minutes now saves the sale: enter the carrier and tracking in your dashboard.
https://www.bargainhuntrs.com/sell/listings

The BargainHuntrs Team"""
    return _send_email(email, f"Ship by {deadline} — {item_title[:45]}", _text_to_html(text), text)


def send_delivery_checkin_buyer(email: str, order_id: str, item_title: str) -> bool:
    text = f"""Hi,

Your order of {item_title} should be in your hands by now — tracking says it's
been long enough.

If it arrived and it's right: confirming delivery takes one tap and releases
the seller's payout.
https://www.bargainhuntrs.com/marketplace/order/{order_id}

If anything's wrong: 30-day returns, any reason — same link. Don't sit on a
problem hoping it resolves itself.

The BargainHuntrs Team"""
    return _send_email(email, f"Did it arrive? — {item_title[:50]}", _text_to_html(text), text)


def send_auction_won_buyer(email: str, item_title: str, amount: float, order_id: str) -> bool:
    pay_url = f"https://bargainhuntrs.com/marketplace/order/{order_id}"
    text = f"""Hi,

You won the auction for {item_title} at ${amount:.2f} — congratulations on the find.

You have 48 hours to pay. After that the win expires and the item goes back
to the seller — the window is what makes bidding real for everyone.

Pay here: {pay_url}

The BargainHuntrs Team"""
    return _send_email(email, f"You won the auction — {item_title}", _text_to_html(text), text)


def send_auction_sold_seller(email: str, item_title: str, amount: float) -> bool:
    text = f"""Hi,

Your auction for {item_title} closed — winning bid ${amount:.2f}.

The winner has 48 hours to pay. The moment payment lands you'll see the order
in your dashboard with the ship-by clock starting then — nothing to do until then.

The BargainHuntrs Team"""
    return _send_email(email, f"Auction closed at ${amount:.2f} — {item_title}", _text_to_html(text), text)


def send_auction_no_bids_seller(email: str, item_title: str) -> bool:
    text = f"""Hi,

Your auction for {item_title} ended with no bids — the item is back in your
drafts, ready to relist whenever you are.

Worth knowing: auctions with a lower starting bid pull more early bids, and
early bids pull later ones — the anti-snipe extension means nobody waits for
the last second here, so momentum is the whole game.

The BargainHuntrs Team"""
    return _send_email(email, f"Auction ended with no bids — {item_title}", _text_to_html(text), text)


def send_auction_flake_seller(email: str, item_title: str) -> bool:
    text = f"""Hi,

The winner of your {item_title} auction never paid — the 48-hour window closed,
the order is cancelled, and the item is back in your drafts ready to relist.

Flaking costs the buyer too: their win is void and the bid record stands.
Nothing needed from you but the relist.

The BargainHuntrs Team"""
    return _send_email(email, f"Auction win expired — {item_title} is back in drafts", _text_to_html(text), text)


def send_outbid_notice(email: str, item_title: str, item_id: str, new_high: float) -> bool:
    text = f"""Hi,

You've been outbid on {item_title} — the high bid is now ${new_high:.2f}.

If you want it back, the auction is here:
https://bargainhuntrs.com/marketplace/item/{item_id}

The BargainHuntrs Team"""
    return _send_email(email, f"Outbid — {item_title} now at ${new_high:.2f}", _text_to_html(text), text)
