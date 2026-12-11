import smtplib
from email.message import EmailMessage
from urllib.parse import quote

from app.config import settings


def send_verification_email(to_email: str, token: str) -> None:
    """Send an email verification link using Gmail SMTP."""

    if not all([
        settings.SMTP_USERNAME,
        settings.SMTP_PASSWORD,
        settings.SMTP_FROM_EMAIL,
    ]):
        raise RuntimeError("Email SMTP configuration is incomplete.")

    verification_url = (
        f"{settings.FRONTEND_ORIGIN.rstrip('/')}"
        f"/verify-email?token={quote(token)}"
    )

    message = EmailMessage()
    message["Subject"] = "Verify your QlamAI email address"
    message["From"] = (
        f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
    )
    message["To"] = to_email

    message.set_content(
        f"""Hello,

Thank you for registering with QlamAI.

Please verify your email address by opening this link:

{verification_url}

This verification link expires in 30 minutes.

If you did not create a QlamAI account, you can ignore this email.

Regards,
QlamAI Team
"""
    )

    message.add_alternative(
        f"""
        <html>
            <body>
                <h2>Welcome to QlamAI!</h2>
                <p>Thank you for registering.</p>
                <p>Please verify your email address by clicking below:</p>
                <p>
                    <a href="{verification_url}"
                       style="background-color:#4f46e5;color:white;
                       padding:12px 20px;text-decoration:none;
                       border-radius:6px;">
                        Verify Email
                    </a>
                </p>
                <p>This link expires in 30 minutes.</p>
                <p>If you did not create an account, ignore this email.</p>
                <p>Regards,<br>QlamAI Team</p>
            </body>
        </html>
        """,
        subtype="html",
    )

    with smtplib.SMTP(
        settings.SMTP_HOST,
        settings.SMTP_PORT,
        timeout=20,
    ) as server:
        server.starttls()
        server.login(
            settings.SMTP_USERNAME,
            settings.SMTP_PASSWORD,
        )
        server.send_message(message)