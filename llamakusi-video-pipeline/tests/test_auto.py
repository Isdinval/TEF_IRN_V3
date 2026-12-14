"""`cli.py auto` : cycle sans intervention (build, publication, archivage et git simulés, aucun réseau)."""
from datetime import date

import pytest

import cli
from pipeline import config, lint, schema
from pipeline import publish as publish_mod


@pytest.fixture
def auto(tmp_path, monkeypatch):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    monkeypatch.setattr(config, "SCRIPTS_DIR", scripts)
    monkeypatch.setattr(config, "BUILD_DIR", tmp_path / "build")
    monkeypatch.setattr(publish_mod, "_youtube_ids", lambda: {})
    log = {"build": [], "publish": [], "git": []}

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


def run(*extra):
    args = cli.argparse.Namespace(dry=False, start=date(2026, 12, 15), platforms="youtube", no_git=False)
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
