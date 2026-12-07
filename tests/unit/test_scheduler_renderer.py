from datetime import UTC, datetime

import pytest

from newscrawler_local.delivery.renderer import html, markdown
from newscrawler_local.runtime.scheduler import latest_slot


def test_dst_gap_skipped_and_fold_runs_once():
    now = datetime(2026, 3, 29, 4, tzinfo=UTC)
    since = datetime(2026, 3, 29, 0, tzinfo=UTC)
    assert latest_slot(now, since, ["02:30"], "Europe/Madrid") is None
    now = datetime(2026, 10, 25, 3, tzinfo=UTC)
    since = datetime(2026, 10, 25, 0, tzinfo=UTC)
    slot = latest_slot(now, since, ["02:30"], "Europe/Madrid")
    assert slot == datetime(2026, 10, 25, 0, 30, tzinfo=UTC)
    assert latest_slot(now, slot, ["02:30"], "Europe/Madrid") is None


def test_only_latest_slot_after_long_downtime():
    now = datetime(2026, 12, 5, 20, tzinfo=UTC)
    since = datetime(2026, 11, 1, tzinfo=UTC)
    assert latest_slot(now, since, ["09:00", "12:00", "18:00"], "Europe/Madrid") == datetime(
        2026, 12, 5, 17, tzinfo=UTC
    )


def test_html_escapes_titles_and_removes_active_content():
    snapshot = {
        "id": "newsletter-" + "a" * 32,
        "created_at": "2026-12-05T00:00:00+00:00",
        "items": [
            {
                "title": "<script>bad()</script>",
                "url": "https://example.com/a",
                "source_name": "Source",
                "lang": "de",
                "published_at": None,
                "content": (
                    "<script>alert(1)</script><img "
                    'src="https://tracker.test/x"><strong>Good</strong>'
                ),
            }
        ],
        "diagnostics": [],
    }
    output = html(snapshot)
    assert "<script>" not in output and "<img" not in output and "tracker.test" not in output
    assert "<strong>Good</strong>" in output
    assert "&lt;script&gt;" in output
    assert "alert(1)" not in output
    assert "tracker.test" not in markdown(snapshot)
    snapshot["items"][0]["url"] = "javascript:bad()"
    with pytest.raises(ValueError):
        html(snapshot)


def test_atomic_exports_use_lf_bytes_on_all_platforms(tmp_path):
    from newscrawler_local.delivery.renderer import atomic_write

    destination = tmp_path / "digest.txt"
    atomic_write(destination, "First line\nSecond line: café\n")
    assert destination.read_bytes() == "First line\nSecond line: café\n".encode()
