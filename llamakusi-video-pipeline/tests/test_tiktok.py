"""TikTok via Buffer : corps de requête, doublons, découverte du canal (HTTP simulé, aucun réseau)."""
import json
import shutil
import subprocess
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


def test_dry_shows_caption_schedule_and_ai_label_without_network(short):
    s, bdir = short
    out = tiktok.send(s, bdir, AT, dry=True)
    assert "customScheduled" in out and "needsApproval: false" in out and "isAiGenerated: false" in out and "#LlamaKusi" in out


def test_send_uploads_posts_and_records_id_once(short, monkeypatch):
    s, bdir = short
    sent = []
    monkeypatch.setattr(tiktok, "organization", lambda: "ORG")
    monkeypatch.setattr(tiktok, "with_cover_frame", lambda bdir: bdir / "out.mp4")
    monkeypatch.setattr(tiktok, "upload", lambda path, org: "ASSET1")
    monkeypatch.setattr(tiktok, "channel_id", lambda org: "CH1")
    monkeypatch.setattr(tiktok, "_gql", lambda q: sent.append(q) or {"createPost": {"post": {"id": "P1", "dueAt": "x"}}})
    assert "P1" in tiktok.send(s, bdir, AT)
    assert 'video: { id: "ASSET1", metadata: { thumbnailOffset: 0 } }' in sent[0] and 'channelId: "CH1"' in sent[0]
    assert json.loads((bdir / "published.json").read_text())["tiktok"].startswith("buffer post P1")
    assert "déjà programmé" in tiktok.send(s, bdir, AT) and len(sent) == 1


def test_buffer_refusal_is_reported_and_nothing_recorded(short, monkeypatch):
    s, bdir = short
    monkeypatch.setattr(tiktok, "organization", lambda: "ORG")
    monkeypatch.setattr(tiktok, "upload", lambda path, org: "A")
    monkeypatch.setattr(tiktok, "channel_id", lambda org: "CH1")
    monkeypatch.setattr(tiktok, "_gql", lambda q: {"createPost": {"message": "limite atteinte"}})
    with pytest.raises(tiktok.PublishError, match="limite atteinte"):
        tiktok.send(s, bdir, AT)
    assert not (bdir / "published.json").exists()


def test_upload_sends_tus_headers_then_polls_until_ready(monkeypatch, tmp_path):
    video = tmp_path / "out.mp4"
    video.write_bytes(b"video")
    monkeypatch.setenv("BUFFER_API_KEY", "k")
    monkeypatch.setattr(tiktok.time, "sleep", lambda s: None)
    calls = []

    class R:
        def json(self):
            return {"id": "A1", "status": "processing"}

    monkeypatch.setattr(tiktok, "_http", lambda method, url, **kw: calls.append((url, kw["headers"])) or R())
    monkeypatch.setattr(tiktok, "_gql", lambda q: {"assets": {"edges": [{"node": {"id": "A1", "status": "ready"}}]}})
    assert tiktok.upload(video, "ORG") == "A1"
    url, h = calls[0]
    assert url == tiktok.UPLOAD and h["Upload-Length"] == "5" and h["Tus-Resumable"] == "1.0.0"
    assert h["Upload-Metadata"].startswith("filename ") and ",organizationId " in h["Upload-Metadata"]


def test_channel_id_picks_the_single_tiktok_channel(monkeypatch):
    monkeypatch.delenv("BUFFER_CHANNEL_ID", raising=False)
    monkeypatch.setattr(tiktok, "_gql", lambda q: {"channels": [{"id": "A", "name": "a", "service": "instagram"},
                                                                 {"id": "T", "name": "t", "service": "tiktok"}]})
    assert tiktok.channel_id("ORG") == "T"


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg absent")
def test_cover_becomes_the_first_frame_of_the_tiktok_copy(short):
    s, bdir = short
    run = lambda *a: subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)
    run("-f", "lavfi", "-i", "color=c=blue:s=270x480:d=1:r=30", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "1",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(bdir / "out.mp4"))
    assert tiktok.with_cover_frame(bdir) == bdir / "out.mp4"           # sans couverture : vidéo d'origine
    run("-f", "lavfi", "-i", "color=c=red:s=270x480:d=1", "-frames:v", "1", str(bdir / "tiktok_cover.jpg"))
    out = tiktok.with_cover_frame(bdir)
    px = lambda t: subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", str(out), "-frames:v", "1", "-vf", "scale=1:1,format=rgb24",
                                   "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    assert px(0)[0] > 150 and px(0.5)[0] < 100                          # rouge à l'image 0, bleu ensuite
