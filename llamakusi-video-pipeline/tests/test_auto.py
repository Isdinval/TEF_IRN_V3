"""`cli.py auto` : cycle sans intervention (build, publication, archivage et git simulés, aucun réseau)."""
import json
from datetime import date

import pytest

import cli
from pipeline import config, lint, schema
from pipeline import publish as publish_mod
from pipeline import runlog


@pytest.fixture
def auto(tmp_path, monkeypatch):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    monkeypatch.setattr(config, "SCRIPTS_DIR", scripts)
    monkeypatch.setattr(config, "BUILD_DIR", tmp_path / "build")
    monkeypatch.setattr(publish_mod, "_youtube_ids", lambda: {})
    log = {"build": [], "publish": [], "git": []}
    monkeypatch.setattr(runlog, "LOG_DIR", tmp_path / "logs")

    def add(sid, status="approved"):
        (scripts / f"{sid}.yaml").write_text("x", encoding="utf-8")
        return schema.VideoScript.model_construct(id=sid, status=status, title=f"Titre {sid}", format="short")

    def setup(*items):
        monkeypatch.setattr(schema, "load_all", lambda d: list(items))
        return items

    def build(ns):
        log["build"].append(ns.id)
        if ns.id == "short-bad":
            return 1
        (config.build_dir(next(s for s in items if s.id == ns.id)) / "out.mp4").write_bytes(b"v")
        return 0

    items = ()
    monkeypatch.setattr(cli, "cmd_build", build)
    monkeypatch.setattr(cli, "cmd_approve", lambda ns: 0)
    monkeypatch.setattr(cli, "_git", lambda *a: log["git"].append(a) or (1 if a[:2] == ("diff", "--cached") else 0))
    monkeypatch.setattr(lint, "lint_all", lambda scripts, publish=False: [])
    monkeypatch.setattr(publish_mod, "check_publishable", lambda *a: None)
    monkeypatch.setattr(publish_mod, "publish", lambda s, bdir, p, at=None, **k: log["publish"].append((s.id, at)) or {"youtube": "https://youtu.be/X"})

    class Ctx:
        def make(self, *specs):
            nonlocal items
            items = tuple(add(*sp) if isinstance(sp, tuple) else add(sp) for sp in specs)
            for s in items:
                config.build_dir(s).mkdir(parents=True, exist_ok=True)
            setup(*items)
            return items
    ctx = Ctx()
    ctx.log, ctx.scripts = log, scripts
    return ctx


def run(*extra, limit=4):
    args = cli.argparse.Namespace(dry=False, start=date(2026, 12, 15), platforms="youtube", no_git=False, limit=limit)
    for k in extra:
        setattr(args, k, True)
    return cli.cmd_auto(args)


def test_auto_builds_publishes_at_the_next_slots_archives_and_pushes(auto):
    auto.make("short-a", "short-b")
    assert run() == 0
    assert auto.log["build"] == ["short-a", "short-b"]
    assert [(i, at.strftime("%d/%m %H:%M")) for i, at in auto.log["publish"]] == [("short-a", "15/12 19:30"), ("short-b", "16/12 12:30")]
    assert (auto.scripts / "OLD" / "short-a.yaml").exists() and not (auto.scripts / "short-a.yaml").exists()
    assert ("push",) in auto.log["git"] and any(a[0] == "commit" for a in auto.log["git"])


def test_auto_skips_a_failing_script_and_keeps_going(auto):
    auto.make("short-bad", "short-b")
    assert run() == 1
    assert [i for i, _ in auto.log["publish"]] == ["short-b"]
    assert (auto.scripts / "short-bad.yaml").exists()                      # reste à sa place, réessayé au cycle suivant


def test_auto_ignores_already_published_scripts(auto, monkeypatch):
    auto.make("short-a", "short-b")
    monkeypatch.setattr(publish_mod, "_youtube_ids", lambda: {"short-a": "V"})
    assert run() == 0
    assert [i for i, _ in auto.log["publish"]] == ["short-b"]


def test_auto_dry_touches_nothing(auto):
    auto.make("short-a")
    assert run("dry") == 0
    assert not auto.log["build"] and not auto.log["publish"] and not auto.log["git"]


def test_auto_stops_at_the_daily_limit(auto):
    auto.make("short-a", "short-b", "short-c")
    assert run(limit=2) == 0
    assert [i for i, _ in auto.log["publish"]] == ["short-a", "short-b"]
    assert (auto.scripts / "short-c.yaml").exists() and "short-c" not in auto.log["build"]


def test_auto_stops_everything_when_the_api_quota_is_hit(auto, monkeypatch):
    auto.make("short-a", "short-b", "short-c")
    monkeypatch.setattr(publish_mod, "publish",
                        lambda s, bdir, p, at=None, **k: auto.log["publish"].append(s.id) or {"youtube": "✗ HTTP 403 quotaExceeded"})
    assert run() == 1
    assert auto.log["publish"] == ["short-a"] and auto.log["build"] == ["short-a"]      # ni build ni envoi des suivants
    assert (auto.scripts / "short-a.yaml").exists()                                  # réessayé au run suivant


def test_auto_records_slot_and_pending_captions_then_retries_them(auto, monkeypatch):
    (a,) = auto.make("short-a")
    note = "https://youtu.be/X ⚠ quota API atteint : relancer demain `python cli.py captions short-a`"
    monkeypatch.setattr(publish_mod, "publish", lambda s, bdir, p, at=None, **k: {"youtube": note})
    assert run() == 0                                                                 # publiée malgré les sous-titres manquants
    state = config.build_dir(a) / "published.json"
    assert '"captions_todo": true' in state.read_text(encoding="utf-8") and '"slot_date": "2026-12-15"' in state.read_text(encoding="utf-8")
    assert cli._next_free_day() == max(date.today(), date(2026, 12, 15)) + cli.timedelta(days=1)
    seen = []
    monkeypatch.setattr(cli, "cmd_captions", lambda ns: seen.append(ns.id) or 0)
    cli._auto_captions()
    assert seen == ["short-a"] and '"captions_todo": false' in state.read_text(encoding="utf-8")


def test_next_free_day_follows_the_last_scheduled_slot(auto):
    (a,) = auto.make("short-a")
    cli._state_note(config.build_dir(a), slot_date="2999-01-01")
    assert cli._next_free_day() == date(2999, 1, 2)


def test_auto_schedules_tiktok_at_the_youtube_slot_and_failure_never_blocks_youtube(auto, monkeypatch):
    monkeypatch.setenv("BUFFER_API_KEY", "k")
    sent = []

    def send(s, bdir, at, dry=False, force=False):
        sent.append((s.id, at))
        if s.id == "short-b":
            raise cli.tiktok_mod.PublishError("limite de 10 posts programmés")
        return "buffer post P"

    monkeypatch.setattr(cli.tiktok_mod, "send", send)
    auto.make("short-a", "short-b")
    assert run() == 0                                                  # l'échec TikTok ne fait pas échouer le cycle
    assert [i for i, _ in auto.log["publish"]] == ["short-a", "short-b"]
    assert [(i, at.strftime("%d/%m %H:%M")) for i, at in sent] == [("short-a", "15/12 19:30"), ("short-b", "16/12 12:30")]
    note = lambda sid: json.loads((config.build_dir(next(s for s in schema.load_all(None) if s.id == sid)) / "published.json").read_text())
    assert note("short-a")["tiktok_todo"] is False and note("short-b")["tiktok_todo"].startswith("2026-12-16T12:30")


def test_auto_retries_a_failed_tiktok_while_the_slot_is_in_the_future_and_drops_it_after(auto, monkeypatch):
    monkeypatch.setenv("BUFFER_API_KEY", "k")
    calls = []
    monkeypatch.setattr(cli.tiktok_mod, "send", lambda s, bdir, at, **k: calls.append(s.id) or "ok")
    (a, b) = auto.make("short-a", "short-b")
    cli._state_note(config.build_dir(a), tiktok_todo="2999-01-01T10:00:00+01:00")
    cli._state_note(config.build_dir(b), tiktok_todo="2000-01-01T10:00:00+01:00")
    monkeypatch.setattr(schema, "find_script", lambda d, sid: next(s for s in (a, b) if s.id == sid))
    cli._auto_tiktok()
    assert calls == ["short-a"]
    state = lambda s: json.loads((config.build_dir(s) / "published.json").read_text())["tiktok_todo"]
    assert state(a) is False and state(b) is False


def test_auto_logs_every_step_and_writes_an_ok_report(auto):
    auto.make("short-a")
    assert run() == 0
    events = runlog.read()
    assert [(e["script"], e["plat"], e["ok"]) for e in events] == [("short-a", "youtube", True), ("-", "run", True)]
    assert "https://youtu.be/X" in events[0]["detail"] and "15/12 19:30" in events[0]["detail"]
    assert (runlog.LOG_DIR / "dernier_run.txt").read_text(encoding="utf-8").startswith("✓ TOUT EST OK")


def test_auto_failure_is_logged_and_flagged_in_the_report(auto):
    auto.make("short-bad", "short-b")
    assert run() == 1
    bad = [e for e in runlog.read() if not e["ok"]]
    assert [(e["script"], e["plat"]) for e in bad] == [("short-bad", "auto"), ("-", "run")] and "build en échec" in bad[0]["detail"]
    report = (runlog.LOG_DIR / "dernier_run.txt").read_text(encoding="utf-8")
    assert report.startswith("✗ 1 ERREUR(S)") and "short-bad" in report and "build en échec" in report


def test_auto_crash_is_logged_reported_and_reraised(auto, monkeypatch):
    auto.make("short-a")
    monkeypatch.setattr(cli, "_auto_captions", lambda: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        run()
    assert [e["plat"] for e in runlog.read() if not e["ok"]] == ["crash", "run"]
    assert (runlog.LOG_DIR / "dernier_run.txt").read_text(encoding="utf-8").startswith("✗ 1 ERREUR(S)")


def test_build_moves_to_old_only_after_youtube_and_tiktok(auto, monkeypatch):
    monkeypatch.setenv("BUFFER_API_KEY", "k")
    fail = {"short-b"}

    def send(s, bdir, at, **k):
        if s.id in fail:
            raise cli.tiktok_mod.PublishError("limite")
        cli._state_note(bdir, tiktok="buffer post P")
        return "buffer post P"

    def publish(s, bdir, p, at=None, **k):
        cli._state_note(bdir, youtube="https://youtu.be/X")
        return {"youtube": "https://youtu.be/X"}

    monkeypatch.setattr(cli.tiktok_mod, "send", send)
    monkeypatch.setattr(publish_mod, "publish", publish)
    (a, b) = auto.make("short-a", "short-b")
    assert run() == 0
    assert config.build_dir(a).parent.name == "OLD" and config.build_dir(b).parent.name == "build"
    assert len(cli._state_files()) == 2                         # les créneaux rangés dans OLD comptent toujours

    fail.clear()                                                # TikTok repris au run suivant → rangé à son tour
    cli._state_note(config.build_dir(b), tiktok_todo="2999-01-01T10:00:00+01:00")
    monkeypatch.setattr(schema, "find_script", lambda d, sid: b)
    cli._auto_tiktok()
    assert config.build_dir(b).parent.name == "OLD"


def test_muse_zip_holds_the_build_the_script_and_the_mascot(auto, tmp_path, monkeypatch):
    mascot = tmp_path / "mascot"
    mascot.mkdir()
    (mascot / "neutre_1_transparent.webp").write_bytes(b"m")
    monkeypatch.setattr(config, "MASCOT_DIR", mascot)
    (s,) = auto.make("short-a")
    bdir = config.build_dir(s)
    (bdir / "layers").mkdir()
    for name in ("out.mp4", "words.json", "published.json", "layers/blank.png"):
        (bdir / name).write_bytes(b"x")
    names = set(cli.zipfile.ZipFile(cli._muse_zip(s, bdir)).namelist())
    d = f"build/{bdir.name}"
    assert names == {f"{d}/out.mp4", f"{d}/words.json", f"{d}/layers/blank.png",
                     "scripts/short-a.yaml", "assets/mascot/neutre_1_transparent.webp"}
