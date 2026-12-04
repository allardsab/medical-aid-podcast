"""Send temporary Medical Aid workflow notifications by Gmail SMTP."""
from datetime import date, datetime
from email.message import EmailMessage
import os
import smtplib
import ssl
import sys
from zoneinfo import ZoneInfo


def main():
    if datetime.now(ZoneInfo("Europe/Brussels")).date() > date(2026, 12, 31):
        return
    password = os.environ.get("MEDICAL_AID_MAIL_PASSWORD")
    if not password:
        print("::warning::Email notification skipped. MEDICAL_AID_MAIL_PASSWORD is missing.")
        return

    address = "h.christiaens@gmail.com"
    event = sys.argv[1]
    workflow = os.environ["GITHUB_WORKFLOW"]
    url = f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    message = EmailMessage()
    message["From"] = address
    message["To"] = address
    message["Subject"] = f"Medical Aid · {event}"
    message.set_content(f"{workflow}\n{event}\n\nGitHub Actions-run: {url}\n")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15, context=ssl.create_default_context()) as server:
        server.login(address, password.replace(" ", ""))
        server.send_message(message)
    print("SMTP accepted the notification.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, smtplib.SMTPException) as exc:
        print(f"::warning::Email delivery failed ({type(exc).__name__}).")
