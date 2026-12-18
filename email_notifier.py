import smtplib
from email.mime.text import MIMEText

def send_real_alert_email(sender_email: str, app_password: str, to_email: str, subject: str, body: str):
    """Sends a real email alert via Gmail SMTP when configured; fails gracefully if blank."""
    if not (sender_email and app_password and to_email):
        return False, "SMTP credentials not configured (SNS/DynamoDB log recorded)"
    try:
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = subject
        msg["From"] = sender_email
        msg["To"] = to_email
        with smtplib.SMTP_SSL("https://gmail.com", 465, timeout=6) as server:
            server.login(sender_email.strip(), app_password.replace(" ", "").strip())
            server.send_message(msg)
        return True, f"Real email delivered to {to_email}"
    except Exception as exc:
        return False, f"Email skipped ({exc})"
