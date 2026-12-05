import smtplib

import httpx
import pytest

from newscrawler_local.delivery import outbox, smtp
from newscrawler_local.models import AppError
from newscrawler_local.pipeline import run_pipeline
from newscrawler_local.repository import Repository
from newscrawler_local.runtime.deadline import Deadline
from newscrawler_local.settings import SMTPSettings

pytestmark = pytest.mark.integration


class FakeSMTP:
    failure = None

    def __init__(self, *args, **kwargs):
        self.sock = None

    def ehlo(self):
        pass

    def starttls(self, **kwargs):
        pass

    def login(self, *args):
        pass

    def mail(self, *args):
        return 250, b"ok"

    def rcpt(self, *args):
        return 250, b"ok"

    def data(self, *args):
        if self.failure:
            raise self.failure
        return 250, b"accepted"

    def close(self):
        pass


@pytest.mark.parametrize(
    "failure,expected",
    [
        (None, "sent"),
        (smtplib.SMTPDataError(550, b"rejected"), "failed"),
        (smtplib.SMTPServerDisconnected("lost reply"), "unknown"),
    ],
)
def test_smtp_acceptance_states_are_persisted(app, server, monkeypatch, failure, expected):
    settings, config = app
    settings.smtp = SMTPSettings(
        enabled=True,
        host="mail.test",
        sender="sender@example.com",
        recipients=["reader@example.com"],
    )
    monkeypatch.setattr(outbox, "send_delivery", lambda *args: None)
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    FakeSMTP.failure = failure
    monkeypatch.setattr(smtp.smtplib, "SMTP", FakeSMTP)
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        delivery = repo.one("SELECT * FROM deliveries")
        if failure:
            with pytest.raises(AppError):
                smtp.send_delivery(repo, delivery, Deadline(30))
        else:
            smtp.send_delivery(repo, delivery, Deadline(30))
        assert repo.one("SELECT status FROM deliveries")["status"] == expected
        assert repo.one("SELECT attempts FROM deliveries")["attempts"] == 1
        if expected == "unknown":
            repo.recover()
            assert repo.one("SELECT status FROM deliveries")["status"] == "unknown"
    assert result.newsletter["render_status"] == "rendered"


def test_targeted_retry_does_not_send_other_pending_recipients(app, server, monkeypatch):
    settings, config = app
    settings.smtp = SMTPSettings(
        enabled=True,
        host="mail.test",
        sender="sender@example.com",
        recipients=["one@example.com", "two@example.com"],
    )
    monkeypatch.setattr(outbox, "send_delivery", lambda *args: None)
    run_pipeline(settings, config, transport=httpx.MockTransport(server))
    sent = []

    def capture(repo, delivery, deadline):
        sent.append(delivery["id"])
        repo.delivery_state(delivery["id"], "sent")

    monkeypatch.setattr(outbox, "send_delivery", capture)
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        jobs = repo.rows("SELECT id FROM deliveries ORDER BY recipient")
        errors, _ = outbox.flush(
            repo,
            settings.output_path(config),
            list(settings.output.formats),
            Deadline(30),
            smtp=True,
            delivery_id=jobs[0]["id"],
        )
        assert not errors and sent == [jobs[0]["id"]]
        assert (
            repo.one("SELECT status FROM deliveries WHERE id=?", (jobs[1]["id"],))["status"]
            == "pending"
        )


def test_abandoned_sending_is_recovered_as_unknown(app, server, monkeypatch):
    settings, config = app
    settings.smtp = SMTPSettings(
        enabled=True, host="mail.test", sender="sender@example.com", recipients=["one@example.com"]
    )
    monkeypatch.setattr(outbox, "send_delivery", lambda *args: None)
    run_pipeline(settings, config, transport=httpx.MockTransport(server))
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        delivery = repo.one("SELECT id FROM deliveries")
        repo.delivery_state(delivery["id"], "sending")
        repo.recover()
        assert repo.one("SELECT status FROM deliveries")["status"] == "unknown"
