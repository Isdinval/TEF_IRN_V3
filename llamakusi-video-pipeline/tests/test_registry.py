"""Registre Supabase des vidéos YouTube : 1er commentaire (échus seulement), sous-titres suivis, synchronisation."""
import argparse
from datetime import datetime, timedelta, timezone

import pytest

import cli
from pipeline import config, publish, schema, video_registry as registry

T0 = datetime(2026, 12, 18, 18, 0, tzinfo=timezone.utc)          # créneau de publication (19h00 Paris)
TEXT = schema.find_script(config.SCRIPTS_DIR, "short-03").publish.first_comment


class Resp:
    def __init__(self, data=None, headers=None):
        self._data, self.headers = data or {}, headers or {}

    def json(self):
        return self._data


@pytest.fixture
def clock(monkeypatch):
    c = {"t": T0 + timedelta(minutes=30)}
    monkeypatch.setattr(registry, "now", lambda: c["t"])
    monkeypatch.setattr(publish.time, "sleep", lambda s: None)
    monkeypatch.setattr(publish, "_youtube_headers", lambda: {})
    return c


@pytest.fixture
def yt(monkeypatch, clock):
    """YouTube simulé : `state` pilote les réponses, `calls` liste les appels (méthode, chemin)."""
    state = {"public": {"V3", "V4"}, "threads": [], "get_error": None, "post_error": None}
    calls = []

    def fake(method, url, **kw):
        path = url.split("?")[0].replace(publish.YT_API, "")
        calls.append((method, path, kw.get("json")))
        if "/channels" in url:
            return Resp({"items": [{"id": "ME"}]})
        if "/videos" in url:
            ids = url.split("id=")[1].split(",")
            return Resp({"items": [{"id": v, "status": {"privacyStatus": "public" if v in state["public"] else "private"},
                                    "snippet": {"publishedAt": "2026-12-18T18:00:00Z"}} for v in ids]})
        if method == "GET":
            if state["get_error"]:
                raise publish.PublishError(state["get_error"])
            return Resp({"items": state["threads"]})
        if state["post_error"]:
            raise publish.PublishError(state["post_error"])
        return Resp({"id": "C1"})

    monkeypatch.setattr(publish, "_http", fake)
    state["calls"] = calls
    return state


def posts(yt):
    return [c for c in yt["calls"] if c[0] == "POST" and c[1].endswith("/commentThreads")]


def seed(sid="short-03", vid="V3", publish_at=T0):
    registry.register(sid, vid, "titre", publish_at)


# ---------- le but : ne plus interroger YouTube pour rien ----------

def test_nothing_due_means_zero_youtube_calls(yt, fake_db):
    seed()
    registry.mark_posted("short-03", "C0", 1)
    seed("short-04", "V4", T0 + timedelta(days=1))                       # programmée demain
    assert publish.youtube_comments(post=True) == [] and yt["calls"] == []


def test_state_view_reads_the_registry_only(yt):
    seed()
    registry.mark_posted("short-03", "C0", 1)
    seed("short-04", "V4", T0 + timedelta(days=1))
    out = publish.youtube_comments()
    assert yt["calls"] == [] and len(out) == 1 and "short-04" in out[0] and "en attente : publication prévue" in out[0]
    assert any("déjà commenté" in x for x in publish.youtube_comments(["short-03"]))


def test_due_video_is_posted_once_with_the_script_text_then_never_again(yt, fake_db):
    seed()
    out = publish.youtube_comments(post=True)
    assert "✓ posté" in out[0] and len(posts(yt)) == 1
    assert posts(yt)[0][2]["snippet"]["topLevelComment"]["snippet"]["textOriginal"] == TEXT
    row = fake_db.videos["short-03"]
    assert row["comment_status"] == "posted" and row["comment_id"] == "C1" and row["comment_attempts"] == 1 and row["public_at"]
    n = len(yt["calls"])
    assert publish.youtube_comments(post=True) == [] and len(yt["calls"]) == n          # rejeu : plus rien


def test_grace_period_after_the_slot_is_respected_and_the_claim_survives_a_later_clock(yt, clock, fake_db):
    seed()                                                                             # écrit à T0+30 min
    clock["t"] = T0 + timedelta(minutes=5)
    assert publish.youtube_comments(post=True) == [] and yt["calls"] == []
    clock["t"] = T0 + timedelta(minutes=11)                                            # `updated_at` ≠ heure du passage : la réservation doit passer
    assert "✓ posté" in publish.youtube_comments(post=True)[0] and fake_db.videos["short-03"]["public_at"]


# ---------- états qui bougent, erreurs ----------

def test_not_yet_public_stays_pending_without_counting_an_attempt(yt, fake_db):
    seed()
    yt["public"] = set()
    out = publish.youtube_comments(post=True)
    row = fake_db.videos["short-03"]
    assert "pas encore publique" in out[0] and not posts(yt) and row["comment_status"] == "pending" and row["comment_attempts"] == 0
    yt["public"] = {"V3"}                                                              # elle passe publique : prise au passage suivant
    assert "✓ posté" in publish.youtube_comments(post=True)[0]


def test_quota_releases_the_row_and_stops_the_run(yt, fake_db):
    seed()
    seed("short-04", "V4")
    yt["post_error"] = "POST commentThreads → HTTP 403 : quotaExceeded"
    out = publish.youtube_comments(post=True)
    assert len(posts(yt)) == 1 and "reprise au prochain passage" in out[0]
    assert all(r["comment_status"] == "pending" and r["comment_attempts"] == 0 for r in fake_db.videos.values())


def test_transient_error_backs_off_then_fails_after_three_attempts_and_can_be_forced(yt, fake_db, clock):
    seed()
    yt["post_error"] = "POST commentThreads → HTTP 500 : backendError"
    publish.youtube_comments(post=True)
    row = fake_db.videos["short-03"]
    assert row["comment_status"] == "pending" and row["comment_attempts"] == 1 and row["next_retry_at"]
    assert publish.youtube_comments(post=True) == []                                   # attente de reprise : aucun appel
    for _ in range(2):
        clock["t"] += timedelta(hours=5)
        publish.youtube_comments(post=True)
    assert fake_db.videos["short-03"]["comment_status"] == "failed"
    clock["t"] += timedelta(days=1)
    assert publish.youtube_comments(post=True) == []                                   # plus de reprise automatique
    yt["post_error"] = None
    assert "✓ posté" in publish.youtube_comments(["short-03"], post=True)[0]           # reprise manuelle explicite


def test_comments_disabled_is_final(yt, fake_db):
    seed()
    yt["post_error"] = "HTTP 403 commentsDisabled"
    assert "commentaires désactivés" in publish.youtube_comments(post=True)[0]
    assert fake_db.videos["short-03"]["comment_status"] == "skipped" and publish.youtube_comments(post=True) == []


def test_missing_text_is_deferred_not_retried_every_run(yt, fake_db, monkeypatch):
    seed()
    monkeypatch.setattr(publish, "_first_comment", lambda sid: None)
    assert "texte absent" in publish.youtube_comments(post=True)[0] and not posts(yt)
    n = len(yt["calls"])
    assert publish.youtube_comments(post=True) == [] and len(yt["calls"]) == n          # reporté de 6 h


def test_limit_caps_the_number_of_posts(yt):
    seed()
    seed("short-04", "V4")
    out = publish.youtube_comments(post=True, limit=1)
    assert len(posts(yt)) == 1 and any("limite atteinte" in x for x in out)


def test_unknown_id_is_reported(yt):
    assert "inconnu du registre" in publish.youtube_comments(["short-99"], post=True)[0]


# ---------- concurrence, reprise après interruption ----------

def test_a_second_claim_on_the_same_row_is_refused(fake_db):
    seed()
    row = fake_db.videos["short-03"].copy()
    assert registry.claim_comment(row) is True and registry.claim_comment(row) is False


def test_interrupted_posting_is_not_reposted_when_the_comment_exists(yt, fake_db, clock):
    seed()
    row = fake_db.videos["short-03"]
    row["comment_status"], row["updated_at"] = "posting", registry.iso(clock["t"] - timedelta(minutes=30))
    yt["threads"] = [{"snippet": {"topLevelComment": {"snippet": {"authorChannelId": {"value": "ME"}}}}}]
    out = publish.youtube_comments(post=True)
    assert "repris après interruption" in out[0] and not posts(yt) and row["comment_status"] == "posted"


def test_interrupted_posting_without_comment_is_reposted(yt, fake_db, clock):
    seed()
    row = fake_db.videos["short-03"]
    row["comment_status"], row["updated_at"] = "posting", registry.iso(clock["t"] - timedelta(minutes=30))
    assert "✓ posté" in publish.youtube_comments(post=True)[0] and len(posts(yt)) == 1


def test_a_recent_posting_row_belongs_to_another_run(yt, fake_db, clock):
    seed()
    fake_db.videos["short-03"].update(comment_status="posting", updated_at=registry.iso(clock["t"] - timedelta(minutes=2)))
    assert publish.youtube_comments(post=True) == [] and yt["calls"] == []


def test_registry_down_posts_nothing(yt, monkeypatch):
    def down(*a, **k):
        raise registry.RegistryError("HTTP 503")
    monkeypatch.setattr(registry, "_rest", down)
    with pytest.raises(publish.PublishError, match="registre Supabase"):
        publish.youtube_comments(post=True)
    assert yt["calls"] == []


# ---------- enregistrement, republication ----------

def test_republishing_resets_comment_and_captions(fake_db):
    seed()
    registry.mark_posted("short-03", "C0", 1)
    registry.mark_caption("short-03", "ar", "done")
    registry.register("short-03", "NEW", "titre", T0)
    row = fake_db.videos["short-03"]
    assert row["youtube_id"] == "NEW" and row["comment_status"] == "pending" and not fake_db.captions and row["url"].endswith("/NEW")
    registry.register("short-03", "NEW", "titre")                                       # même id : rien n'est remis à zéro
    registry.mark_posted("short-03", "C2", 1)
    registry.register("short-03", "NEW", "titre")
    assert fake_db.videos["short-03"]["comment_status"] == "posted"


def test_upload_registers_the_video_with_its_real_slot(fake_db, tmp_path, monkeypatch):
    short = schema.find_script(config.SCRIPTS_DIR, "short-01").model_copy(update={"publish": schema.PublishInfo()})
    bdir = tmp_path / "b"
    bdir.mkdir()
    (bdir / "out.mp4").write_bytes(b"v")
    monkeypatch.setattr(publish, "_youtube_headers", lambda: {})
    monkeypatch.setattr(publish, "_wait_processed", lambda *a, **k: None)
    monkeypatch.setattr(publish, "_add_to_playlist", lambda *a, **k: None)
    monkeypatch.setattr(publish, "_record_youtube_id", lambda *a: None)
    monkeypatch.setattr(publish, "_send_captions", lambda *a, **k: [])

    def fake(method, url, **kw):
        return Resp(headers={"Location": "https://upload/s"}) if "uploadType" in url and method == "POST" else \
            Resp({"id": "abc", "status": {"publishAt": "x"}})

    monkeypatch.setattr(publish, "_http", fake)
    publish._send_youtube(short, tmp_path, bdir / "out.mp4", {"title": "T", "text": "d", "tags": [], "publish_at": "2026-12-19T11:30:00Z"})
    row = fake_db.videos["short-01"]
    assert row["youtube_id"] == "abc" and row["publish_at"] == "2026-12-19T11:30:00Z" and row["comment_status"] == "pending"


# ---------- sous-titres ----------

def _subs(script, tmp_path):
    bdir = tmp_path / "b"
    bdir.mkdir(exist_ok=True)
    for lang in publish.sub_langs(script):
        (bdir / f"subs.{lang}.srt").write_text(f"1\n00:00:00,000 --> 00:00:01,000\n[{lang}]\n", encoding="utf-8")
    return bdir


def _caption_http(monkeypatch):
    calls = []

    def fake(method, url, **kw):
        calls.append((method, url.split("?")[0]))
        if method == "GET":
            return Resp({"items": [{"snippet": {"language": "fr"}}]})
        return Resp({"id": "T1"}, headers={"Location": "https://upload/c"})

    monkeypatch.setattr(publish, "_http", fake)
    return calls


def test_captions_of_a_fresh_upload_skip_captions_list_and_are_tracked(fake_db, tmp_path, monkeypatch):
    short = schema.find_script(config.SCRIPTS_DIR, "short-01").model_copy(update={"publish": schema.PublishInfo()})
    calls = _caption_http(monkeypatch)
    registry.register(short.id, "abc", "t")
    assert publish._send_captions(short, _subs(short, tmp_path), "abc", {}, fresh=True) == []
    assert not any(m == "GET" for m, _ in calls)
    assert {l for (_, l), r in fake_db.captions.items() if r["status"] == "done"} == set(publish.sub_langs(short))


def test_tracked_video_resends_only_missing_languages_without_captions_list(fake_db, tmp_path, monkeypatch):
    short = schema.find_script(config.SCRIPTS_DIR, "short-01").model_copy(update={"publish": schema.PublishInfo()})
    calls = _caption_http(monkeypatch)
    registry.register(short.id, "abc", "t")
    registry.mark_caption(short.id, "fr", "done")
    registry.mark_caption(short.id, "ar", "done")
    publish._send_captions(short, _subs(short, tmp_path), "abc", {})
    assert not any(m == "GET" for m, _ in calls)
    assert sum(1 for m, u in calls if m == "POST" and u.endswith("/captions")) == len(publish.sub_langs(short)) - 2


def test_untracked_video_asks_youtube_once_then_is_tracked(fake_db, tmp_path, monkeypatch):
    short = schema.find_script(config.SCRIPTS_DIR, "short-01").model_copy(update={"publish": schema.PublishInfo()})
    calls = _caption_http(monkeypatch)
    publish._send_captions(short, _subs(short, tmp_path), "abc", {})
    assert sum(1 for m, _ in calls if m == "GET") == 1 and fake_db.captions[(short.id, "fr")]["status"] == "done"
    n = len(calls)
    publish._send_captions(short, _subs(short, tmp_path), "abc", {})                     # 2e appel : tout est suivi, rien d'envoyé
    assert len(calls) == n


def test_caption_failure_is_recorded_and_quota_is_not(fake_db, tmp_path, monkeypatch):
    short = schema.find_script(config.SCRIPTS_DIR, "short-01").model_copy(update={"publish": schema.PublishInfo()})
    registry.register(short.id, "abc", "t")

    def fake(method, url, **kw):
        raise publish.PublishError("POST captions → HTTP 400 : invalidLanguage")

    monkeypatch.setattr(publish, "_http", fake)
    publish._send_captions(short, _subs(short, tmp_path), "abc", {}, fresh=True)
    assert fake_db.captions[(short.id, "fr")]["status"] == "failed" and fake_db.captions[(short.id, "fr")]["attempts"] == 1
    fake_db.captions.clear()
    monkeypatch.setattr(publish, "_http", lambda *a, **k: (_ for _ in ()).throw(publish.PublishError("HTTP 403 quotaExceeded")))
    publish._send_captions(short, _subs(short, tmp_path), "abc", {}, fresh=True)
    assert not fake_db.captions                                                          # le quota n'est pas un échec de piste


# ---------- synchronisation, CLI ----------

def test_sync_seeds_from_yaml_updates_slots_and_detects_existing_comments(yt, fake_db, monkeypatch):
    monkeypatch.setattr(publish, "_youtube_ids", lambda: {"short-03": "V3", "short-04": "V4"})
    yt["threads"] = [{"snippet": {"topLevelComment": {"snippet": {"authorChannelId": {"value": "ME"}}}}}]
    out = publish.youtube_sync()
    assert set(fake_db.videos) == {"short-03", "short-04"} and not posts(yt) and any("détecté" in x for x in out)
    assert all(r["comment_status"] == "posted" and r["public_at"] for r in fake_db.videos.values())
    assert publish.youtube_sync() == ["registre à jour"]


def test_cli_quiet_prints_nothing_when_there_is_nothing_to_do(capsys, monkeypatch):
    monkeypatch.setattr(publish, "youtube_comments", lambda *a, **k: [])
    ns = dict(ids=[], post=True, limit=5, sync=False, quiet=True)
    assert cli.cmd_comment(argparse.Namespace(**ns)) == 0 and capsys.readouterr().out == ""
    assert cli.cmd_comment(argparse.Namespace(**{**ns, "quiet": False})) == 0 and "rien d'échu" in capsys.readouterr().out
    monkeypatch.setattr(publish, "youtube_comments", lambda *a, **k: ["short-03     ✓ posté"])
    assert cli.cmd_comment(argparse.Namespace(**ns)) == 0 and "=====" in capsys.readouterr().out
