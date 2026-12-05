import smtplib
from enum import Enum


class Delivery(Enum):
    SENT = "sent"
    REJECTED = "rejected"
    RETRY = "retry"
    UNKNOWN = "unknown"


def send_local_email(host: str, port: int, sender: str, recipient: str, message: bytes) -> Delivery:
    """Return whether SMTP gave a definitive response about this delivery."""
    smtp = smtplib.SMTP(timeout=10)
    submitting = False
    try:
        code, _ = smtp.connect(host, port)
        if code != 220:
            return Delivery.RETRY if code < 500 else Delivery.REJECTED
        submitting = True
        refused = smtp.sendmail(sender, [recipient], message)
        return Delivery.REJECTED if refused else Delivery.SENT
    except smtplib.SMTPRecipientsRefused as error:
        code, _ = error.recipients[recipient]
        return Delivery.RETRY if code < 500 else Delivery.REJECTED
    except smtplib.SMTPResponseException as error:
        return Delivery.RETRY if error.smtp_code < 500 else Delivery.REJECTED
    except smtplib.SMTPNotSupportedError:
        return Delivery.REJECTED
    except OSError, smtplib.SMTPException:
        return Delivery.UNKNOWN if submitting else Delivery.RETRY
    finally:
        smtp.close()
