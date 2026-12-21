import asyncio
import smtplib
from email.message import EmailMessage

from app.config import settings


def _send_email(to_email: str, subject: str, body: str):
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.SMTP_FROM_EMAIL
    message["To"] = to_email
    message.set_content(body)

    with smtplib.SMTP(
        settings.SMTP_HOST,
        settings.SMTP_PORT,
        timeout=15,
    ) as server:
        if settings.SMTP_USE_TLS:
            server.starttls()

        server.login(
            settings.SMTP_USERNAME,
            settings.SMTP_PASSWORD,
        )
        server.send_message(message)


async def send_email(to_email: str, subject: str, body: str):
    await asyncio.to_thread(
        _send_email,
        to_email,
        subject,
        body,
    )


async def send_verification_otp_email(email: str, otp: str):
    body = f"""
Hello,

Your email verification OTP is:

{otp}

This OTP expires in {settings.VERIFICATION_TOKEN_EXPIRE_MINUTES} minutes.
Do not share this code with anyone.

If you did not create this account, you can ignore this email.
"""

    await send_email(
        email,
        "Your email verification OTP",
        body,
    )


async def send_verification_email(email: str, otp: str):
    """Wrapper sending verification OTP email."""
    await send_verification_otp_email(email, otp)


async def send_password_reset_otp_email(email: str, otp: str):
    body = f"""
Hello,

Your password reset OTP is:

{otp}

This OTP expires in {settings.RESET_TOKEN_EXPIRE_MINUTES} minutes.
Do not share this code with anyone.

If you did not request a password reset, you can ignore this email.
"""

    await send_email(
        email,
        "Your password reset OTP",
        body,
    )


async def send_password_reset_email(email: str, otp: str):
    """Wrapper sending password reset OTP email."""
    await send_password_reset_otp_email(email, otp)
