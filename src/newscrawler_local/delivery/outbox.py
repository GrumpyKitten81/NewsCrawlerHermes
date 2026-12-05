"""Export and delivery recovery independently of crawling or inference."""

import json
from pathlib import Path

from newscrawler_local.delivery.renderer import render
from newscrawler_local.delivery.smtp import send_delivery
from newscrawler_local.models import AppError, Record
from newscrawler_local.repository import Repository
from newscrawler_local.runtime.deadline import Deadline


def flush(
    repo: Repository,
    output: Path,
    formats: list[str],
    deadline: Deadline,
    *,
    smtp: bool,
    delivery_id: str | None = None,
) -> tuple[list[Record], list[str]]:
    errors: list[Record] = []
    exported = []
    for newsletter in repo.rows(
        "SELECT * FROM newsletters WHERE status IN ('ready','error') ORDER BY created_at,rowid"
    ):
        deadline.remaining()
        try:
            paths = render(json.loads(newsletter["snapshot_json"]), output, formats)
            repo.rendered(newsletter["id"], paths)
            exported.append(str(newsletter["id"]))
        except (OSError, ValueError, AppError):
            repo.rendered(newsletter["id"], None, "export_failed")
            errors.append(
                {
                    "category": "export",
                    "newsletter_id": newsletter["id"],
                    "message": "Newsletter-Export fehlgeschlagen.",
                }
            )
    if smtp:
        # Unknown and failed jobs require an explicit retry; never silently resend.
        sql = (
            "SELECT d.* FROM deliveries d JOIN newsletters n ON n.id=d.newsletter_id "
            "WHERE d.status='pending' AND n.status='rendered'"
        )
        parameters = (delivery_id,) if delivery_id else ()
        if delivery_id:
            sql += " AND d.id=?"
        sql += " ORDER BY d.rowid"
        for delivery in repo.rows(sql, parameters):
            try:
                send_delivery(repo, delivery, deadline)
            except AppError as exc:
                errors.append(
                    {
                        "category": exc.category,
                        "code": exc.code,
                        "delivery_id": delivery["id"],
                        "message": str(exc),
                    }
                )
    return errors, exported
