import smtplib
from email.message import EmailMessage
import app.config as settings

def send_email_otp(to_email: str, to_name: str, otp: str) -> None:
    """Send OTP email using SMTP. If SMTP is not configured, prints OTP (DEV mode)."""
    if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASS:
        print(f"[DEV MODE] OTP for {to_email}: {otp}")
        return

    msg = EmailMessage()
    msg["Subject"] = f"{settings.APP_NAME} — Email Verification OTP"
    from_email = settings.SMTP_FROM_EMAIL or settings.SMTP_USER
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{from_email}>"
    msg["To"] = f"{to_name} <{to_email}>" if to_name else to_email

    msg.set_content(
        f"""Hi {to_name or ''},

Your OTP for verifying your {settings.APP_NAME} account is: {otp}

This code expires in {settings.OTP_EXPIRES_MIN} minutes.

If you did not request this, ignore this email.

Thanks,
{settings.APP_NAME} Team
"""
    )

    try:
        server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT)
        if settings.SMTP_TLS:
            server.starttls()
        server.login(settings.SMTP_USER, settings.SMTP_PASS)
        server.send_message(msg)
        server.quit()
    except Exception as e:
        print(f"FAILED TO SEND EMAIL: {e}")
        # Build the error message to show in the frontend if needed, or just log it.
        # For now, we print to console so the user sees why it failed.
        print(f"[DEV FALLBACK] OTP for {to_email}: {otp}")
