"""Send through the user's own Gmail (app password). SAFE_MODE rewrites every
recipient to TEST_RECIPIENT and prefixes [TEST], so no founder is ever emailed.
Without SMTP credentials the message is written to data/outbox/*.eml instead."""
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from app import config

OPT_OUT = "If you would rather not hear from me, reply \"no\" and I will not write again."


def build_message(subject: str, body: str, sender_name: str, founder_email: str, founder_name: str) -> tuple[EmailMessage, str]:
    if config.SAFE_MODE:
        to = config.TEST_RECIPIENT or "you@localhost"  # never the founder
        subject = "[TEST] " + subject
        body = (
            body.rstrip()
            + "\n\n--\n" + OPT_OUT
            + f"\n\n[SAFE_MODE] This test went to you. In real mode it would go to {founder_name}"
            + f" <{founder_email or 'no email on file'}>."
        )
    else:
        to = founder_email
        body = body.rstrip() + "\n\n--\n" + OPT_OUT
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((sender_name or "", config.SMTP_USER or "warmline@localhost"))
    msg["To"] = to
    msg["Message-ID"] = make_msgid(domain="warmline.local")
    msg.set_content(body)
    return msg, to


def send(subject: str, body: str, sender_name: str, founder_email: str, founder_name: str) -> dict:
    """Returns {ok, mode, to, detail}. mode is smtp or eml."""
    if not config.SAFE_MODE and not founder_email:
        return {"ok": False, "mode": "none", "to": "", "detail": "No email on file for this founder."}
    msg, to = build_message(subject, body, sender_name, founder_email, founder_name)

    if config.SMTP_USER and config.SMTP_PASSWORD:
        try:
            ctx = ssl.create_default_context()
            if config.SMTP_PORT == 465:
                with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, context=ctx, timeout=20) as s:
                    s.login(config.SMTP_USER, config.SMTP_PASSWORD)
                    s.send_message(msg)
            else:
                with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as s:
                    s.starttls(context=ctx)
                    s.login(config.SMTP_USER, config.SMTP_PASSWORD)
                    s.send_message(msg)
            return {"ok": True, "mode": "smtp", "to": to, "detail": f"Sent via {config.SMTP_HOST}"}
        except Exception as e:  # noqa: BLE001
            path = _write_eml(msg)
            return {"ok": False, "mode": "eml", "to": to, "detail": f"SMTP failed ({e}). Saved {path.name} instead."}
    path = _write_eml(msg)
    return {"ok": True, "mode": "eml", "to": to, "detail": f"No SMTP credentials; saved to data/outbox/{path.name}"}


def _write_eml(msg: EmailMessage):
    config.OUTBOX_DIR.mkdir(parents=True, exist_ok=True)
    path = config.OUTBOX_DIR / f"{datetime.now():%Y%m%d-%H%M%S}.eml"
    path.write_bytes(bytes(msg))
    return path
