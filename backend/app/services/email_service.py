"""
TrendifyAI — Email OTP Service
Sends OTP verification emails via Gmail SMTP.
Falls back to console logging if SMTP is not configured.

► Committee: Open this file to change email sending logic or email templates.
"""

import smtplib
from email.message import EmailMessage
from app.config import SMTP_HOST, SMTP_PORT, SMTP_TLS, SMTP_USER, SMTP_PASS, SMTP_FROM_NAME, SMTP_FROM_EMAIL, OTP_EXPIRES_MIN


def send_otp_email(to_email: str, to_name: str, otp: str, purpose: str = "email_verify") -> None:
    """
    Send an OTP email. If SMTP is not configured, prints OTP to console (dev mode).

    purpose: 'email_verify' | 'password_reset' | 'password_change'
    """
    subject_map = {
        "email_verify": "Verify Your TrendifyAI Account",
        "password_reset": "Password Reset — TrendifyAI",
        "password_change": "Password Change Verification — TrendifyAI",
    }
    subject = subject_map.get(purpose, "Your TrendifyAI OTP")

    body = f"""Hi {to_name or 'there'},

Your one-time verification code for TrendifyAI is:

    {otp}

This code expires in {OTP_EXPIRES_MIN} minutes. Do not share it with anyone.

If you did not request this, please ignore this email.

Thanks,
The TrendifyAI Team
"""

    if not SMTP_HOST or not SMTP_USER or not SMTP_PASS:
        print(f"[DEV MODE] OTP for {to_email}: {otp}")
        return

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{SMTP_FROM_NAME} <{SMTP_FROM_EMAIL}>"
    msg["To"] = f"{to_name} <{to_email}>" if to_name else to_email
    msg.set_content(body)

    try:
        server = smtplib.SMTP(SMTP_HOST, SMTP_PORT)
        if SMTP_TLS:
            server.starttls()
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)
        server.quit()
        print(f"OTP email sent to {to_email}")
    except Exception as e:
        print(f"FAILED TO SEND EMAIL: {e}")
        print(f"[DEV FALLBACK] OTP for {to_email}: {otp}")
