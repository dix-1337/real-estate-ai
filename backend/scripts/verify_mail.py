import json
import os
import smtplib
import time
from email.message import EmailMessage
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4


def main() -> None:
    smtp_port = int(os.environ.get("REA_SMTP_PORT", "1025"))
    ui_port = int(os.environ.get("REA_MAILPIT_PORT", "8025"))
    subject = f"Real Estate AI SMTP smoke {uuid4().hex}"
    recipient = "smoke-recipient@example.invalid"
    body = "Synthetic FND-08 smoke message."
    message = EmailMessage()
    message["From"] = "smoke-sender@example.invalid"
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP("127.0.0.1", smtp_port, timeout=5) as smtp:
        if smtp.send_message(message):
            raise RuntimeError("Mailpit refused the recipient")

    opener = build_opener(ProxyHandler({}))
    base_url = f"http://127.0.0.1:{ui_port}/api/v1"
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        with opener.open(f"{base_url}/messages", timeout=2) as response:
            messages = json.load(response)["messages"]
        for captured in messages:
            if captured["Subject"] == subject:
                with opener.open(f"{base_url}/message/{captured['ID']}", timeout=2) as response:
                    details = json.load(response)
                if details["To"][0]["Address"] != recipient or details["Text"].strip() != body:
                    raise RuntimeError("Mailpit captured an unexpected recipient or body")
                print("Mailpit captured the SMTP message with the expected recipient and body")
                return
        time.sleep(0.1)
    raise RuntimeError("Mailpit did not capture the SMTP message")


if __name__ == "__main__":
    main()
