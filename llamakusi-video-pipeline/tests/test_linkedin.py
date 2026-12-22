from datetime import datetime, timedelta, timezone

import pytest
import yaml

from pipeline import config, linkedin

pytestmark = pytest.mark.skipif(not (config.FONTS_DIR / "Inter.ttf").exists() or not list(config.MASCOT_DIR.glob("*.webp")),
                                reason="python cli.py fetch-assets")
NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)


def _week(tmp_path, monkeypatch, **article):
    monkeypatch.setattr(config, "BUILD_DIR", tmp_path / "build")

    def fake_render(slides, season, out):                        # pas de navigateur en test
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"%PDF" if out.suffix == ".pdf" else b"\x89PNG")
        return out
    monkeypatch.setattr(linkedin.linkedin_carousel, "render", fake_render)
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
    monkeypatch.setattr(linkedin.tiktok, "upload", lambda file, org: file.suffix[1:])
    link = [None]                                               # pas encore publié

    def gql(q):
        if q.startswith("query"):
            return {"post": {"dueAt": "2027-01-05T07:30:00.000Z", "externalLink": link[0]}}
        queries.append(q)
        return {"createPost": {"post": {"id": "p"}}}
    monkeypatch.setattr(linkedin.tiktok, "_gql", gql)
    assert "attend" in linkedin.send(path, now=NOW)[1][2] and len(queries) == 1
    link[0] = "https://linkedin.com/feed/update/1"
    assert [(n, ok) for n, ok, _ in linkedin.send(path, now=NOW + timedelta(days=20))] == [("carrousel", True)]
    assert 'dueAt: "2027-01-05T07:30:00.000Z"' in queries[0] and 'image: { id: "png" }' in queries[0]
    assert 'document: { id: "pdf", title: "Semaine" }' in queries[1] and link[0] in queries[1]
    assert linkedin.send(path, now=NOW) == []


def test_carousel_waits_four_days_and_skips_weekend():
    tuesday = datetime(2026, 12, 29, 7, 30, tzinfo=timezone.utc)
    at = linkedin._after(tuesday, datetime(2026, 12, 31, 8, 30, tzinfo=linkedin.PARIS))
    assert at.day == 2 and linkedin._future(at, tuesday).day == 4          # samedi 2 → lundi 4


def test_stale_week_is_skipped_and_late_post_moves_forward(tmp_path, monkeypatch):
    path = _week(tmp_path, monkeypatch)
    assert linkedin.send(path, now=NOW + timedelta(days=60)) == []
    late = linkedin._future(NOW, NOW + timedelta(days=4))
    assert late == NOW + timedelta(days=5)


def test_too_long_article_is_rejected(tmp_path, monkeypatch):
    with pytest.raises(linkedin.PublishError):
        linkedin.load(_week(tmp_path, monkeypatch, text="x" * 3001))


def test_only_a_page_is_accepted(monkeypatch):
    monkeypatch.delenv("BUFFER_LINKEDIN_CHANNEL_ID", raising=False)
    monkeypatch.setattr(linkedin.tiktok, "_gql", lambda q: {"channels": [{"id": "me", "service": "linkedin", "type": "profile"}]})
    with pytest.raises(linkedin.PublishError):
        linkedin.channel_id("org")


def test_carousel_html_follows_season_and_marks_quiz(tmp_path, monkeypatch):
    for name in ("cormorant", "inter"):
        (tmp_path / config.FONT_FILES[name]).write_bytes(b"x")
    (tmp_path / "neutre_1_transparent.webp").write_bytes(b"x")
    for mood in ("victorieux", "perplexe"):
        (tmp_path / f"{mood}_1_transparent.webp").write_bytes(b"x")
    monkeypatch.setattr(config, "FONTS_DIR", tmp_path)
    monkeypatch.setattr(config, "MASCOT_DIR", tmp_path)
    slides = [linkedin.Slide(title="Une *preuve* ?"), linkedin.Slide(title="Quiz", points=["a"], choices=["x", "y"]),
              linkedin.Slide(title="Fin")]
    page = linkedin.linkedin_carousel.build_html(slides, "fetes")
    assert page.count("<section") == 3 and "<em>preuve</em>" in page and 'class="quiz"' in page and "#1F5C45" in page


def test_cover_html_has_title_and_ticker(tmp_path, monkeypatch):
    for name in ("cormorant", "inter"):
        (tmp_path / config.FONT_FILES[name]).write_bytes(b"x")
    monkeypatch.setattr(config, "FONTS_DIR", tmp_path)
    (tmp_path / "decor.png").write_bytes(b"x")
    cover = linkedin.Cover(title="Une *preuve*", tags=["Niveau A2"])
    page = linkedin.linkedin_carousel.cover_html(cover, tmp_path / "decor.png")
    assert "<em>preuve</em>" in page and "NIVEAU A2" in page
