"""Journal du cycle `auto` : écriture JSONL, secrets masqués, e-mail seulement en cas d'échec, lecture."""
import json
import time

import pytest

import cli
from pipeline import runlog


@pytest.fixture
def mails():
    return []


@pytest.fixture
def rl(tmp_path, monkeypatch, mails):
    monkeypatch.setattr(runlog, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(runlog, "_run", "")
    for k in ("SMTP_USER", "SMTP_PASSWORD", "ALERT_TO", "BUFFER_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(runlog, "send_mail", lambda subject, body: mails.append((subject, body)) or True)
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


def test_finish_mails_only_when_something_failed(rl, mails):
    rl.start()
    rl.event("short-a", "youtube", True, "https://youtu.be/X")
    rl.finish()
    assert mails == [] and lines(rl)[-1]["plat"] == "run" and lines(rl)[-1]["ok"] is True
    rl.start()
    rl.event("short-b", "tiktok", False, "limite de 10 posts")
    rl.finish()
    (subject, body), = mails
    assert "1 erreur" in subject and "short-b" in body and "limite de 10 posts" in body


def test_send_mail_uses_starttls_and_login(monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            sent.append(("connect", host, port))
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): sent.append("tls")
        def login(self, u, p): sent.append(("login", u))
        def send_message(self, msg): sent.append(("to", msg["To"], msg["Subject"]))

    monkeypatch.setenv("SMTP_USER", "me@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-pass")
    monkeypatch.delenv("ALERT_TO", raising=False)
    monkeypatch.setattr(runlog.smtplib, "SMTP", FakeSMTP)
    assert runlog.send_mail("sujet", "corps") is True
    assert sent == [("connect", "smtp.gmail.com", 587), "tls", ("login", "me@example.com"), ("to", "me@example.com", "sujet")]


def test_send_mail_skipped_when_not_configured(monkeypatch):
    monkeypatch.delenv("SMTP_USER", raising=False)
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)
    assert runlog.send_mail("s", "b") is False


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
