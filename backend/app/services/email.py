"""Configurable SMTP Email service for Password Recovery OTP delivery.
Never logs OTP values. When SMTP_HOST and SMTP_USER (or SMTP_FROM_EMAIL) are configured,
dispatches a multipart HTML + plain-text email via SMTP/STARTTLS.
Never reports delivery success if SMTP is unconfigured or rejects the message.
"""
from email.message import EmailMessage
import smtplib
import ssl
from typing import Tuple

from app.core.config import settings


def is_email_provider_configured() -> bool:
    sender = (settings.SMTP_FROM_EMAIL or settings.SMTP_USER or "").strip()
    return bool(settings.SMTP_HOST and settings.SMTP_HOST.strip() and sender)


def send_email_otp(to_email: str, otp_code: str, purpose: str = "password_reset") -> Tuple[bool, str]:
    """Dispatch a recovery OTP email to `to_email`. Returns (delivered, mode_label)."""
    if not is_email_provider_configured():
        return False, "unconfigured"

    from_email = (settings.SMTP_FROM_EMAIL or settings.SMTP_USER).strip()
    from_header = f"{settings.SMTP_FROM_NAME} <{from_email}>"

    msg = EmailMessage()
    msg["Subject"] = "INDIAN HOMES PROPERTIES — Password Recovery OTP"
    msg["From"] = from_header
    msg["To"] = to_email

    plain_body = (
        f"Hello,\n\n"
        f"Your INDIAN HOMES PROPERTIES password recovery OTP is: {otp_code}\n"
        f"This code is valid for 5 minutes and can only be used once.\n\n"
        f"If you did not request a password reset, please ignore this email.\n\n"
        f"— INDIAN HOMES PROPERTIES Security Team"
    )
    html_body = f"""
    <div style="font-family:Segoe UI,Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:12px;background:#ffffff;">
      <h2 style="margin:0 0 12px;color:#0f2952;font-size:20px;">INDIAN HOMES PROPERTIES</h2>
      <p style="color:#334155;font-size:14px;line-height:1.6;">
        Use the one-time verification code below to reset your account password:
      </p>
      <div style="margin:20px 0;padding:16px;background:#f8fafc;border:1px solid #cbd5e1;border-radius:10px;text-align:center;">
        <span style="font-family:monospace;font-size:28px;font-weight:700;letter-spacing:6px;color:#0f2952;">{otp_code}</span>
      </div>
      <p style="color:#475569;font-size:13px;line-height:1.5;">
        This OTP expires in <strong>5 minutes</strong> and can only be used once. Do not share this code with anyone.
      </p>
      <p style="color:#94a3b8;font-size:12px;margin-top:20px;">
        If you did not request this recovery, you can safely ignore this email.
      </p>
    </div>
    """
    msg.set_content(plain_body)
    msg.add_alternative(html_body, subtype="html")

    try:
        context = ssl.create_default_context()
        if settings.SMTP_PORT == 465 and not settings.SMTP_USE_TLS:
            with smtplib.SMTP_SSL(settings.SMTP_HOST.strip(), settings.SMTP_PORT, timeout=10, context=context) as server:
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USER.strip(), settings.SMTP_PASSWORD)
                server.send_message(msg)
        else:
            with smtplib.SMTP(settings.SMTP_HOST.strip(), settings.SMTP_PORT, timeout=10) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls(context=context)
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USER.strip(), settings.SMTP_PASSWORD)
                server.send_message(msg)
        return True, "smtp"
    except Exception:
        return False, "smtp_error"
