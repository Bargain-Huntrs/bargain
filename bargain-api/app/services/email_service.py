"""Transactional email service for BargainHuntrs using Resend.

Sends welcome, password reset, and deal approval emails.
Falls back to console logging when RESEND_API_KEY is not set.
"""
import logging
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

_BRAND = {
    "name": "BargainHuntrs",
    "tagline": "Retail price tracking and deal research.",
    "logo_url": "https://bargainhuntrs.com/logo-light-256.png",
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


def _send_email(to_email: str, subject: str, html_body: str) -> bool:
    """Send an email via Resend. Returns True on success, False on failure."""
    if not settings.RESEND_API_KEY:
        logger.info(f"[EMAIL CONSOLE] To: {to_email} | Subject: {subject}")
        return False

    try:
        import resend
        resend.api_key = settings.RESEND_API_KEY

        params = {
            "from": settings.ALERT_FROM_EMAIL,
            "to": [to_email],
            "subject": subject,
            "html": html_body,
        }
        response = resend.Emails.send(params)
        logger.info(f"Email sent to {to_email}: {response}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {e}")
        return False


def send_welcome_email(email: str, first_name: Optional[str] = None) -> bool:
    """Send a welcome email to a newly registered user."""
    name = first_name or "there"
    html = _branded(
        preheader="You're in — start finding hidden deals.",
        heading=f"Welcome, {name}",
        body=f"""
            <p>You&apos;re in. BargainHuntrs checks major retail and affiliate deal feeds
            on a recurring schedule for extreme markdowns, clearance deals, and resale
            opportunities when marketplace comparison data is available.</p>
            <div style="background:#f8fafc;border-radius:8px;padding:16px 20px;margin:20px 0;">
                <p style="margin:0 0 8px;font-weight:600;color:#0f172a;">What you can do right now:</p>
                <ul style="margin:0;padding-left:20px;line-height:1.8;">
                    <li>Browse live deals on the deal feed</li>
                    <li>Set up a watchlist for products you&apos;re tracking</li>
                    <li>Submit deals you&apos;ve found and earn Aura points</li>
                    <li>Get email alerts for new deals when they are enabled on your account</li>
                </ul>
            </div>
            {_cta('https://bargainhuntrs.com/deals', 'Start Hunting Deals')}
            <p style="font-size:14px;color:#64748b;">Want earlier extreme-drop access and priority deal alerts?
            Upgrade to Hunter for additional alert features. Always confirm the live merchant price before buying; comparison and profit figures are estimates to verify, not guarantees.</p>
        """,
        footer_note="You received this email because you signed up at bargainhuntrs.com.",
    )
    return _send_email(email, "Welcome to BargainHuntrs — Start finding deals today", html)


def send_password_reset_email(email: str, reset_token: str, first_name: Optional[str] = None) -> bool:
    """Send a password reset email with a reset link."""
    name = first_name or "there"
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
    name = first_name or "there"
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
    name = first_name or "there"
    html = _branded(
        preheader="Your submitted deal is live!",
        heading=f"Nice find, {name}!",
        body=f"""
            <p>Your submitted deal <strong>&ldquo;{deal_title}&rdquo;</strong> has been approved
            and is now live on BargainHuntrs. The community can now vote on it.</p>
            <div style="background:#ecfdf5;border-radius:8px;padding:16px;margin:20px 0;">
                <p style="color:#059669;margin:0;font-weight:600;">+50 Aura Points awarded!</p>
            </div>
            <p>Keep submitting deals to climb the leaderboard and reach GOAT status.</p>
            {_cta('https://bargainhuntrs.com/community', 'View Your Deal', '#059669')}
        """,
        footer_note="You received this email because a deal you submitted was approved.",
    )
    return _send_email(email, f"Your deal '{deal_title}' was approved!", html)
