from datetime import datetime, timedelta, timezone

import pytest
import yaml

from pipeline import config, linkedin

pytestmark = pytest.mark.skipif(not (config.FONTS_DIR / "Inter.ttf").exists() or not list(config.MASCOT_DIR.glob("*.webp")),
                                reason="python cli.py fetch-assets")
NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)


def _week(tmp_path, monkeypatch, **article):
    monkeypatch.setattr(config, "BUILD_DIR", tmp_path / "build")
    data = {"week": "2027-S01", "sources": ["short-01"],
            "article": {"at": "2027-01-05 08:30", "text": "Texte « article »\n\nhttps://llamakusi.com", **article},
            "carousel": {"at": "2027-01-07 08:30", "text": "Post", "title": "Semaine",
                         "slides": [{"title": f"Idée {n}", "points": ["Un point court."]} for n in range(6)]}}
    path = tmp_path / "2027-S01.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


def test_send_schedules_both_posts_once(tmp_path, monkeypatch):
    path, queries = _week(tmp_path, monkeypatch), []
    monkeypatch.setattr(linkedin.tiktok, "organization", lambda: "org")
    monkeypatch.setattr(linkedin, "channel_id", lambda org: "page")
    monkeypatch.setattr(linkedin.tiktok, "upload", lambda pdf, org: "asset" if pdf.read_bytes()[:4] == b"%PDF" else "")
    monkeypatch.setattr(linkedin.tiktok, "_gql", lambda q: queries.append(q) or {"createPost": {"post": {"id": "p"}}})
    assert [(n, ok) for n, ok, _ in linkedin.send(path, now=NOW)] == [("article", True), ("carrousel", True)]
    assert 'dueAt: "2027-01-05T07:30:00.000Z"' in queries[0] and "assets" not in queries[0]
    assert 'document: { id: "asset", title: "Semaine" }' in queries[1]
    assert linkedin.send(path, now=NOW) == []


def test_stale_week_is_skipped_and_late_post_moves_forward(tmp_path, monkeypatch):
    path = _week(tmp_path, monkeypatch)
    assert linkedin.send(path, now=NOW + timedelta(days=60)) == []
    late = linkedin._future(NOW, NOW + timedelta(days=2))
    assert late == NOW + timedelta(days=3)


def test_too_long_article_is_rejected(tmp_path, monkeypatch):
    with pytest.raises(linkedin.PublishError):
        linkedin.load(_week(tmp_path, monkeypatch, text="x" * 3001))


def test_only_a_page_is_accepted(monkeypatch):
    monkeypatch.delenv("BUFFER_LINKEDIN_CHANNEL_ID", raising=False)
    monkeypatch.setattr(linkedin.tiktok, "_gql", lambda q: {"channels": [{"id": "me", "service": "linkedin", "type": "profile"}]})
    with pytest.raises(linkedin.PublishError):
        linkedin.channel_id("org")
