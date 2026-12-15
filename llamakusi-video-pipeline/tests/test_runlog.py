"""Journal du cycle `auto` : écriture JSONL, clé masquée, rapport du jour (statut en 1re ligne), lecture."""
import json
import time

import pytest

import cli
from pipeline import runlog


@pytest.fixture
def rl(tmp_path, monkeypatch):
    monkeypatch.setattr(runlog, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(runlog, "_run", "")
    monkeypatch.delenv("BUFFER_API_KEY", raising=False)
    return runlog


def lines(rl):
    return [json.loads(l) for p in sorted(rl.LOG_DIR.glob("auto-*.jsonl")) for l in p.read_text(encoding="utf-8").splitlines()]


def test_event_is_one_json_line_and_masks_secrets(rl, monkeypatch):
    monkeypatch.setenv("BUFFER_API_KEY", "sekret123")
    rl.start()
    rl.event("short-38", "tiktok", False, "401 Bearer sekret123 refusé")
    (ev,) = lines(rl)
    assert ev["script"] == "short-38" and ev["plat"] == "tiktok" and ev["ok"] is False
    assert "sekret123" not in json.dumps(ev) and "***" in ev["detail"]


def test_no_event_outside_a_run(rl):
    rl.event("short-38", "youtube", True, "x")
    assert not rl.LOG_DIR.exists()


def test_finish_writes_a_daily_report_with_the_status_first(rl):
    report = rl.LOG_DIR / "dernier_run.txt"
    rl.start()
    rl.event("short-a", "youtube", True, "https://youtu.be/X")
    rl.finish()
    first, *rest = report.read_text(encoding="utf-8").splitlines()
    assert first.startswith("✓ TOUT EST OK") and any("short-a" in l and "youtu.be/X" in l for l in rest)
    assert lines(rl)[-1]["plat"] == "run" and lines(rl)[-1]["ok"] is True
    rl.start()
    rl.event("short-b", "tiktok", False, "limite de 10 posts")
    rl.finish()
    first, *rest = report.read_text(encoding="utf-8").splitlines()               # réécrit : plus trace du run précédent
    assert first.startswith("✗ 1 ERREUR(S)") and any("✗ short-b" in l and "limite de 10 posts" in l for l in rest)
    assert not any("short-a" in l for l in rest)


def test_log_command_shows_last_run_and_errors_only(rl, capsys):
    rl.start(); rl.event("short-a", "youtube", True, "ok"); rl.finish()
    time.sleep(1.1)                               # l'id d'un run est à la seconde
    rl.start(); rl.event("short-b", "tiktok", False, "boom"); rl.event("short-c", "youtube", True, "ok2"); rl.finish()
    cli.cmd_log(cli.argparse.Namespace(since=None, errors=False))
    out = capsys.readouterr().out
    assert "short-b" in out and "short-c" in out and "short-a" not in out
    cli.cmd_log(cli.argparse.Namespace(since=7, errors=True))
    out = capsys.readouterr().out
    assert "boom" in out and "ok2" not in out
