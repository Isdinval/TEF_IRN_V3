"""Publication : textes, garde-fous, flux YouTube / Facebook / Instagram (HTTP simulé, aucun réseau)."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from pipeline import config, publish, schema


AT = datetime.now(timezone.utc) + timedelta(days=3)       # mise en ligne programmée, dans le futur


class Resp:
    ok, status_code, text = True, 200, ""

    def __init__(self, data=None, headers=None):
        self._data, self.headers = data or {}, headers or {}

    def json(self):
        return self._data


@pytest.fixture
def short():
    return schema.find_script(config.SCRIPTS_DIR, "short-01").model_copy(update={"publish": schema.PublishInfo()})   # défauts, indépendants du script


@pytest.fixture
def long():
    return schema.find_script(config.SCRIPTS_DIR, "long-01")


@pytest.fixture
def env(monkeypatch, tmp_path):
    for k, v in {"YOUTUBE_CLIENT_ID": "id", "YOUTUBE_CLIENT_SECRET": "s", "FACEBOOK_PAGE_ID": "P",
                 "FACEBOOK_PAGE_TOKEN": "T", "INSTAGRAM_USER_ID": "U"}.items():
        monkeypatch.setenv(k, v)
    token = tmp_path / "yt.json"
    token.write_text(json.dumps({"refresh_token": "r"}))
    monkeypatch.setattr(publish, "YT_TOKEN_FILE", token)
    monkeypatch.setattr(config, "BUILD_DIR", tmp_path / "build")


def built(script, tmp_path):
    bdir = config.build_dir(script)
    bdir.mkdir(parents=True)
    (bdir / "out.mp4").write_bytes(b"video")
    return bdir


def test_texts_youtube_short_adds_shorts_tag_and_default_hashtags(short, tmp_path):
    t = publish.texts(short, tmp_path, "youtube")
    assert "#Shorts" in t["text"] and "#LlamaKusi" in t["text"] and t["title"] == short.title


def test_texts_instagram_caption_falls_back_to_title_without_shorts_tag(short, tmp_path):
    t = publish.texts(short, tmp_path, "instagram")
    assert t["text"].startswith(short.title) and "#Shorts" not in t["text"]
    assert publish.SITE in t["text"]


def test_texts_long_youtube_gets_chapters_only_on_youtube(long, tmp_path):
    (tmp_path / "chapters.txt").write_text("0:00 Intro\n1:00 Suite")
    assert "0:00 Intro" in publish.texts(long, tmp_path, "youtube")["text"]
    assert "0:00 Intro" not in publish.texts(long, tmp_path, "facebook")["text"]


def test_check_requires_confirmation_video_credentials_and_short_for_instagram(short, long, env, tmp_path, monkeypatch):
    with pytest.raises(SystemExit) as e:
        publish.check_publishable(short, ["youtube"], confirm_public=False)
    assert "--confirm-public" in str(e.value) and "out.mp4 absent" in str(e.value) and "--at" in str(e.value)
    built(short, tmp_path)
    with pytest.raises(SystemExit, match="dans le futur"):
        publish.check_publishable(short, ["youtube"], True, AT - timedelta(days=9))
    publish.check_publishable(short, list(publish.PLATFORMS), confirm_public=True, at=AT)      # tout est en règle
    built(long, tmp_path)
    with pytest.raises(SystemExit, match="Reels verticaux"):
        publish.check_publishable(long, ["instagram"], confirm_public=True)
    monkeypatch.delenv("FACEBOOK_PAGE_TOKEN")
    with pytest.raises(SystemExit, match="facebook : réglage manquant — FACEBOOK_PAGE_TOKEN"):
        publish.check_publishable(short, ["facebook"], confirm_public=True)


def test_dry_run_prints_texts_and_sends_nothing(short, tmp_path, monkeypatch):
    monkeypatch.setattr(publish, "_http", lambda *a, **k: pytest.fail("aucun appel réseau en --dry"))
    out = publish.publish(short, tmp_path, ["youtube", "facebook"], dry=True)
    assert out["youtube"].startswith("[dry]") and not (tmp_path / "published.json").exists()


def test_youtube_uploads_scheduled_then_skips_duplicate_unless_forced(short, env, tmp_path, monkeypatch):
    bdir, calls = built(short, tmp_path), []

    def fake(method, url, **kw):
        calls.append((method, url.split("?")[0], kw.get("json")))
        if url == publish.YT_TOKEN:
            return Resp({"access_token": "A"})
        if "videos?uploadType" in url:
            return Resp(headers={"Location": "https://upload/session"})
        return Resp({"id": "abc", "status": {"privacyStatus": "private", "publishAt": "x"}})

    monkeypatch.setattr(publish, "_http", fake)
    out = publish.publish(short, bdir, ["youtube"], at=AT)
    assert out["youtube"].startswith("https://youtu.be/abc")
    body = next(c[2] for c in calls if c[2] and "snippet" in c[2] and "title" in c[2]["snippet"])
    assert body["status"]["containsPaidProductPlacement"] is False and body["status"]["containsSyntheticMedia"] is False
    assert body["status"]["privacyStatus"] == "private" and body["status"]["publishAt"].endswith("Z") and body["snippet"]["categoryId"] == "27"
    assert json.loads((bdir / "published.json").read_text())["youtube"].startswith("https://youtu.be/abc")
    n = len(calls)
    assert "déjà publié" in publish.publish(short, bdir, ["youtube"])["youtube"] and len(calls) == n
    assert publish.publish(short, bdir, ["youtube"], force=True, at=AT)["youtube"].startswith("https://youtu.be/abc")


def test_youtube_adds_thumbnail_and_playlist_for_a_short(short, env, tmp_path, monkeypatch):
    bdir = built(short, tmp_path)
    (bdir / "thumbnail.jpg").write_bytes(b"jpg")
    sent = []

    def fake(method, url, **kw):
        sent.append((method, url.split("?")[0], kw.get("json")))
        if url == publish.YT_TOKEN:
            return Resp({"access_token": "A"})
        if "videos?uploadType" in url:
            return Resp(headers={"Location": "https://upload/session"})
        if "/playlists" in url:
            return Resp({"items": [{"id": "PL1", "snippet": {"title": publish.PLAYLISTS[publish.playlist_key(short)][0]}}]})
        return Resp({"id": "abc", "status": {"publishAt": "x"}})

    monkeypatch.setattr(publish, "_http", fake)
    out = publish.publish(short, bdir, ["youtube"], at=AT)["youtube"]
    assert out == "https://youtu.be/abc"
    assert any(u.endswith("/thumbnails/set") for _, u, _ in sent)
    assert next(j for _, u, j in sent if u.endswith("/playlistItems"))["snippet"]["playlistId"] == "PL1"


def test_youtube_warns_when_schedule_is_ignored_and_long_sends_thumbnail(long, env, tmp_path, monkeypatch):
    bdir = built(long, tmp_path)
    (bdir / "thumbnail.png").write_bytes(b"png")
    urls = []

    def fake(method, url, **kw):
        urls.append(url.split("?")[0])
        if url == publish.YT_TOKEN:
            return Resp({"access_token": "A"})
        if "videos?uploadType" in url:
            return Resp(headers={"Location": "https://upload/session"})
        return Resp({"id": "abc", "status": {"privacyStatus": "private"}})

    monkeypatch.setattr(publish, "_http", fake)
    out = publish.publish(long, bdir, ["youtube"], at=AT)["youtube"]
    assert "NON prise en compte" in out and f"{publish.YT_UPLOAD}/thumbnails/set" in urls


def test_facebook_short_uses_reels_flow_and_instagram_polls_until_finished(short, env, tmp_path, monkeypatch):
    bdir, posts = built(short, tmp_path), []
    statuses = iter(["IN_PROGRESS", "FINISHED"])
    monkeypatch.setattr(publish.time, "sleep", lambda s: None)

    def fake(method, url, **kw):
        posts.append((method, url.split("?")[0], (kw.get("data") or {}) if isinstance(kw.get("data"), dict) else {}))
        if url.endswith("/P/video_reels") and kw["data"]["upload_phase"] == "start":
            return Resp({"video_id": "V", "upload_url": "https://rupload.facebook.com/video-upload/V"})
        if url.endswith("/U/media"):
            return Resp({"id": "C", "uri": "https://rupload.facebook.com/ig-api-upload/C"})
        if url.endswith("/C"):
            return Resp({"status_code": next(statuses)})
        if url.endswith("/U/media_publish"):
            return Resp({"id": "M"})
        return Resp({})

    monkeypatch.setattr(publish, "_http", fake)
    out = publish.publish(short, bdir, ["facebook", "instagram"])
    assert out["facebook"].startswith("https://www.facebook.com/reel/V") and out["instagram"].startswith("instagram media M")
    finish = next(p for p in posts if p[2].get("upload_phase") == "finish")
    assert finish[2]["video_state"] == "PUBLISHED"


def test_one_platform_failing_does_not_block_the_others(short, env, tmp_path, monkeypatch):
    bdir = built(short, tmp_path)

    def fake(method, url, **kw):
        if "graph.facebook.com" in url:
            raise publish.PublishError("HTTP 400")
        return Resp({"video_id": "V"})

    monkeypatch.setattr(publish, "_http", fake)
    monkeypatch.setitem(publish.SENDERS, "youtube", lambda *a: "https://youtu.be/ok")
    out = publish.publish(short, bdir, ["facebook", "youtube"])
    assert out["facebook"].startswith("✗") and out["youtube"].startswith("https://youtu.be/ok")
    assert list(json.loads((bdir / "published.json").read_text())) == ["youtube"]


def test_default_hashtags_follow_the_product(tmp_path):
    sc = schema.find_script(config.SCRIPTS_DIR, "short-03")           # examen_civique
    text = publish.texts(sc, tmp_path, "youtube")["text"]
    assert "#ExamenCivique" in text and "#TEFIRN" not in text
    sc.publish.description = "Ma description"
    assert "Ma description" in publish.texts(sc, tmp_path, "youtube")["text"]          # ligne 1 = réponse (SEO), le corps suit


def test_pack_writes_studio_text(tmp_path, monkeypatch, capsys):
    import cli
    monkeypatch.setattr(config, "BUILD_DIR", tmp_path)
    bd = config.build_dir(schema.find_script(config.SCRIPTS_DIR, "short-03"))
    bd.mkdir()
    monkeypatch.setattr("sys.argv", ["cli.py", "pack", "short-03"])
    assert cli.main() == 0
    txt = (bd / "studio.txt").read_text(encoding="utf-8")
    assert "\nTITRE (" in txt and "TAGS (" in txt and "#ExamenCivique" in txt


def _with_subs(script, tmp_path):
    bdir = built(script, tmp_path)
    for lang in publish.sub_langs(script):
        (bdir / f"subs.{lang}.srt").write_text(f"1\n00:00:00,000 --> 00:00:01,000\n[{lang}]\n", encoding="utf-8")
    return bdir


def test_captions_are_uploaded_for_every_language_and_existing_ones_are_skipped(short, env, tmp_path, monkeypatch):
    bdir, sent = _with_subs(short, tmp_path), []

    def fake(method, url, **kw):
        sent.append((method, url.split("?")[0], kw.get("json"), kw.get("data")))
        if method == "GET":
            return Resp({"items": [{"snippet": {"language": "fr"}}]})                 # le français est déjà là
        return Resp(headers={"Location": "https://upload/captions"})

    monkeypatch.setattr(publish, "_http", fake)
    assert publish._send_captions(short, bdir, "abc", {}) == []
    langs = [j["snippet"]["language"] for m, u, j, _ in sent if m == "POST" and u.endswith("/captions")]
    assert langs == ["ar", "es"] and publish.sub_langs(short)[0] == "fr"
    assert all(j["snippet"]["videoId"] == "abc" and j["snippet"]["isDraft"] is False
               for m, u, j, _ in sent if m == "POST" and u.endswith("/captions"))
    assert sum(1 for m, *_ in sent if m == "PUT") == 2 and any(d and b"[es]" in d for *_, d in sent)


def test_captions_stop_on_quota_and_tell_how_to_resume(short, env, tmp_path, monkeypatch):
    bdir, posts = _with_subs(short, tmp_path), []

    def fake(method, url, **kw):
        if method == "GET":
            return Resp({"items": []})
        posts.append(url)
        raise publish.PublishError("POST captions → HTTP 403 : quotaExceeded")

    monkeypatch.setattr(publish, "_http", fake)
    notes = publish._send_captions(short, bdir, "abc", {})
    assert len(posts) == 1 and any("python cli.py captions" in n for n in notes)       # arrêt au 1er refus de quota


def test_captions_send_translated_langs_only_and_ask_for_the_skill_for_the_others(short, env, tmp_path, monkeypatch):
    from pipeline import subtitles
    from pipeline.align import Word
    bdir, sent = built(short, tmp_path), []
    words = [Word(text="Salut", norm="salut", block=0, start=0.0, end=0.4)]
    (bdir / "words.json").write_text(json.dumps([w.to_dict() for w in words]), encoding="utf-8")
    (bdir / "translation.ar.json").write_text(json.dumps({"key": subtitles.translation_key(["Salut"], "ar"), "texts": ["مرحبا"]}), encoding="utf-8")

    def fake(method, url, **kw):
        sent.append((method, url.split("?")[0], kw.get("json")))
        return Resp({"items": []}) if method == "GET" else Resp(headers={"Location": "https://upload/captions"})

    monkeypatch.setattr(publish, "_http", fake)
    notes = publish._send_captions(short, bdir, "abc", {})
    assert [j["snippet"]["language"] for m, u, j in sent if m == "POST"] == ["fr", "ar"]
    assert any("traductions manquantes (es)" in n and "llamakusi-sous-titres" in n for n in notes)
    assert (bdir / subtitles.REQUEST_FILE).exists()


def test_captions_are_skipped_when_build_has_no_words_and_youtube_captions_reads_the_id(short, env, tmp_path, monkeypatch):
    bdir = built(short, tmp_path)
    monkeypatch.setattr(publish, "_http", lambda *a, **k: pytest.fail("aucun appel sans pistes ni words.json"))
    assert publish._send_captions(short, bdir, "abc", {}) == []
    (bdir / "published.json").write_text(json.dumps({"youtube": "https://youtu.be/AAAAAAAAAAA  ⚠ note"}), encoding="utf-8")
    seen = []
    monkeypatch.setattr(publish, "_youtube_headers", lambda: {})
    monkeypatch.setattr(publish, "_send_captions", lambda sc, bd, vid, h: seen.append(vid) or [])
    assert publish.youtube_captions(short, bdir)[0].startswith("✓ pistes à jour") and seen == ["AAAAAAAAAAA"]


def test_record_youtube_id_appends_once_and_keeps_comments(short, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    f = tmp_path / "youtube_ids.yaml"
    f.write_text("# commentaire\nlong-01: abc\n", encoding="utf-8")
    publish._record_youtube_id(short, "XYZ123")
    publish._record_youtube_id(short, "AUTRE")                 # déjà noté : inchangé
    assert f.read_text(encoding="utf-8").startswith("# commentaire\nlong-01: abc\n")
    assert publish._youtube_ids()[short.id] == "XYZ123" and f.read_text(encoding="utf-8").count(short.id) == 1


def comment_http(monkeypatch, privacy="public", threads=None, error=None):
    """YouTube simulé pour `comment` : renvoie la liste des appels (méthode, chemin, corps)."""
    calls = []
    monkeypatch.setattr(publish.time, "sleep", lambda s: None)
    monkeypatch.setattr(publish, "_youtube_ids", lambda: {"short-03": "V3", "short-04": "V4"})

    def fake(method, url, **kw):
        calls.append((method, url.split("?")[0], kw.get("json")))
        if url == publish.YT_TOKEN:
            return Resp({"access_token": "A"})
        if "/channels?" in url:
            return Resp({"items": [{"id": "ME"}]})
        if "/videos?part=status" in url:
            return Resp({"items": [{"id": v, "status": {"privacyStatus": privacy}} for v in ("V3", "V4")]})
        if method == "GET" and error:
            raise publish.PublishError(error)
        if method == "GET":
            return Resp({"items": threads or []})
        return Resp({"id": "C"})

    monkeypatch.setattr(publish, "_http", fake)
    return calls


def _posts(calls):
    return [c for c in calls if c[0] == "POST" and c[1].endswith("/commentThreads")]


def test_comment_without_post_is_read_only(env, monkeypatch):
    calls = comment_http(monkeypatch)
    out = publish.youtube_comments(["short-03"], post=False)
    assert "à poster" in out[0] and not _posts(calls)


def test_comment_post_sends_the_script_text_once_and_skips_existing_channel_comment(env, monkeypatch):
    text = schema.find_script(config.SCRIPTS_DIR, "short-03").publish.first_comment
    calls = comment_http(monkeypatch)
    assert "✓ posté" in publish.youtube_comments(["short-03"], post=True)[0]
    assert _posts(calls)[0][2]["snippet"]["topLevelComment"]["snippet"]["textOriginal"] == text
    mine = [{"snippet": {"topLevelComment": {"snippet": {"authorChannelId": {"value": "ME"}}}}}]
    calls = comment_http(monkeypatch, threads=mine)
    assert "déjà commenté" in publish.youtube_comments(["short-03"], post=True)[0] and not _posts(calls)


def test_comment_ignores_private_videos_and_reports_disabled_comments_and_unknown_ids(env, monkeypatch):
    calls = comment_http(monkeypatch, privacy="private")
    out = publish.youtube_comments(["short-03", "short-99"], post=True)
    assert any("non publique" in x for x in out) and any("inconnu" in x for x in out) and not _posts(calls)
    comment_http(monkeypatch, error="HTTP 403 commentsDisabled")
    assert "commentaires désactivés" in publish.youtube_comments(["short-03"], post=True)[0]


def test_comment_limit_caps_the_number_of_posts(env, monkeypatch):
    calls = comment_http(monkeypatch)
    out = publish.youtube_comments(["short-03", "short-04"], post=True, limit=1)
    assert len(_posts(calls)) == 1 and "limite atteinte" in out[1]
