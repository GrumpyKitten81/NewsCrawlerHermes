"""SMTP adapter distinguishes rejection before DATA from ambiguous acceptance."""

import json
import os
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from email.policy import SMTP
from email.utils import format_datetime

from newscrawler_local.delivery.renderer import html, markdown
from newscrawler_local.models import AppError, Record
from newscrawler_local.repository import Repository
from newscrawler_local.runtime.deadline import Deadline
from newscrawler_local.settings import SMTPSettings


def send_delivery(repo: Repository, delivery: Record, deadline: Deadline) -> None:
    settings = SMTPSettings.model_validate_json(delivery["smtp_json"])
    newsletter = repo.newsletter(delivery["newsletter_id"])
    if not newsletter or newsletter["status"] != "rendered":
        raise AppError(
            "Newsletter ist noch nicht erfolgreich exportiert.", category="delivery", code=40
        )
    snapshot = json.loads(newsletter["snapshot_json"])
    message = EmailMessage(policy=SMTP)
    message["From"] = settings.sender
    message["To"] = delivery["recipient"]
    message["Subject"] = "NewsCrawler Hermes · Digest · " + snapshot["created_at"]
    message["Message-ID"] = delivery["message_id"]
    message["Date"] = format_datetime(datetime.fromisoformat(snapshot["created_at"]))
    message.set_content(markdown(snapshot))
    message.add_alternative(html(snapshot), subtype="html")
    password = os.environ.get(settings.password_env, "")
    if settings.username and not password:
        raise AppError("SMTP-Passwort fehlt.", category="configuration", code=2)
    connection: smtplib.SMTP | None = None
    data_started = False
    try:
        timeout = min(settings.timeout_seconds, deadline.remaining())
        context = ssl.create_default_context()
        connection = (
            smtplib.SMTP_SSL(settings.host, settings.port, timeout=timeout, context=context)
            if settings.tls == "tls"
            else smtplib.SMTP(settings.host, settings.port, timeout=timeout)
        )
        connection.ehlo()
        if settings.tls == "starttls":
            connection.starttls(context=context)
            connection.ehlo()
        if settings.username:
            connection.login(settings.username, password)
        # Persist immediately before the operation that may be accepted remotely.
        repo.delivery_state(delivery["id"], "sending")
        if connection.sock:
            connection.sock.settimeout(min(settings.timeout_seconds, deadline.remaining()))
        code, _ = connection.mail(settings.sender)
        if code != 250:
            raise smtplib.SMTPSenderRefused(code, b"Sender rejected", settings.sender)
        code, _ = connection.rcpt(delivery["recipient"])
        if code not in {250, 251}:
            raise smtplib.SMTPRecipientsRefused(
                {delivery["recipient"]: (code, b"Recipient rejected")}
            )
        data_started = True
        code, _ = connection.data(message.as_bytes())
        if code != 250:
            raise smtplib.SMTPDataError(code, b"Message rejected")
        repo.delivery_state(delivery["id"], "sent")
    except (TimeoutError, smtplib.SMTPException, OSError) as exc:
        # Explicit server rejection is known failure; a lost DATA reply is ambiguous.
        unknown = data_started and not isinstance(exc, smtplib.SMTPDataError)
        repo.delivery_state(
            delivery["id"],
            "unknown" if unknown else "failed",
            "smtp_acceptance_unknown" if unknown else "smtp_failed",
        )
        raise AppError(
            "SMTP-Annahme unklar; vor erneutem Versand klären."
            if unknown
            else "SMTP-Zustellung fehlgeschlagen.",
            category="delivery_unknown" if unknown else "delivery",
            code=40,
        ) from exc
    finally:
        if connection:
            # QUIT failure after an accepted DATA must never change sent back to unknown.
            connection.close()
