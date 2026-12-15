"""TikTok via Buffer : corps de requête, doublons, découverte du canal (HTTP simulé, aucun réseau)."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from pipeline import config, schema, tiktok

AT = datetime.now(timezone.utc) + timedelta(days=3)


@pytest.fixture
def short(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "BUILD_DIR", tmp_path / "build")
    s = schema.find_script(config.SCRIPTS_DIR, "short-01").model_copy(update={"publish": schema.PublishInfo()})
    bdir = config.build_dir(s)
    bdir.mkdir(parents=True)
    (bdir / "out.mp4").write_bytes(b"video")
    return s, bdir


def test_dry_shows_caption_schedule_and_video_without_network(short):
    s, bdir = short
    out = tiktok.send(s, bdir, AT, dry=True)
    assert "customScheduled" in out and "automatic" in out and "#LlamaKusi" in out and ".mp4" in out


def test_send_hosts_files_posts_and_records_id_once(short, monkeypatch):
    s, bdir = short
    (bdir / "tiktok_cover.jpg").write_bytes(b"img")
    sent = []
    monkeypatch.setattr(tiktok, "host", lambda path, name: f"https://cdn/{name}")
    monkeypatch.setattr(tiktok, "channel_id", lambda: "CH1")
    monkeypatch.setattr(tiktok, "_gql", lambda q: sent.append(q) or {"createPost": {"post": {"id": "P1", "dueAt": "x"}}})
    assert "P1" in tiktok.send(s, bdir, AT)
    assert 'url: "https://cdn/short-01.mp4"' in sent[0] and 'thumbnailUrl: "https://cdn/short-01.jpg"' in sent[0]
    assert json.loads((bdir / "published.json").read_text())["tiktok"].startswith("buffer post P1")
    assert "déjà programmé" in tiktok.send(s, bdir, AT) and len(sent) == 1


def test_buffer_refusal_is_reported_and_nothing_recorded(short, monkeypatch):
    s, bdir = short
    monkeypatch.setattr(tiktok, "host", lambda path, name: "https://cdn/v.mp4")
    monkeypatch.setattr(tiktok, "channel_id", lambda: "CH1")
    monkeypatch.setattr(tiktok, "_gql", lambda q: {"createPost": {"message": "limite atteinte"}})
    with pytest.raises(tiktok.PublishError, match="limite atteinte"):
        tiktok.send(s, bdir, AT)
    assert not (bdir / "published.json").exists()


def test_channel_id_picks_the_single_tiktok_channel(monkeypatch):
    monkeypatch.delenv("BUFFER_CHANNEL_ID", raising=False)
    answers = iter([{"account": {"organizations": [{"id": "O", "name": "n"}]}},
                    {"channels": [{"id": "A", "name": "a", "service": "instagram"}, {"id": "T", "name": "t", "service": "tiktok"}]}])
    monkeypatch.setattr(tiktok, "_gql", lambda q: next(answers))
    assert tiktok.channel_id() == "T"
