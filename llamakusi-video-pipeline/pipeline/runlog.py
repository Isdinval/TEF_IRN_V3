"""Journal du cycle `auto` : une ligne JSON par événement dans logs/auto-AAAA-MM.jsonl, et un e-mail si un événement a échoué.

`start()` ouvre un run, `event()` journalise (sans effet hors run : `--dry`, tests), `finish()` clôt le run et prévient.
Lecture : `python cli.py log`. Aucun secret n'est écrit (clés masquées)."""
from __future__ import annotations

import json
import smtplib
from datetime import datetime, timedelta
from email.message import EmailMessage
from zoneinfo import ZoneInfo

from . import config

LOG_DIR = config.ROOT / "logs"
_TZ = ZoneInfo("Europe/Paris")
_run = ""
_failures: list[dict] = []


def _clean(text) -> str:
    text = str(text)
    for name in ("BUFFER_API_KEY", "SMTP_PASSWORD"):
        if secret := config.env(name):
            text = text.replace(secret, "***")
    return text


def start() -> str:
    global _run
    _run = datetime.now(_TZ).strftime("%Y%m%d-%H%M%S")
    _failures.clear()
    return _run


def event(script: str, plat: str, ok: bool, detail="") -> None:
    if not _run:
        return
    ev = {"ts": datetime.now(_TZ).isoformat(timespec="seconds"), "run": _run, "script": script, "plat": plat,
          "ok": bool(ok), "detail": _clean(detail)}
    if not ok:
        _failures.append(ev)
    try:
        LOG_DIR.mkdir(exist_ok=True)
        with (LOG_DIR / f"auto-{ev['ts'][:7]}.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    except OSError:
        pass                                    # le journal ne doit jamais bloquer une publication


def send_mail(subject: str, body: str) -> bool:
    user, password = config.env("SMTP_USER"), config.env("SMTP_PASSWORD")
    if not (user and password):
        print("⚠ alerte e-mail non configurée (SMTP_USER et SMTP_PASSWORD dans .env)")
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, user, config.env("ALERT_TO") or user
    msg.set_content(body)
    try:
        with smtplib.SMTP(config.env("SMTP_HOST", "smtp.gmail.com"), int(config.env("SMTP_PORT", "587")), timeout=20) as s:
            s.starttls()
            s.login(user, password)
            s.send_message(msg)
    except (OSError, smtplib.SMTPException) as exc:
        print(f"⚠ alerte e-mail non envoyée : {_clean(exc)}")
        return False
    return True


def finish() -> None:
    """Clôt le run : ligne de bilan, et un e-mail listant les échecs s'il y en a."""
    global _run
    if not _run:
        return
    failures = list(_failures)
    event("-", "run", not failures, f"{len(failures)} erreur(s)")
    if failures:
        lines = [f"{e['script']:<10} {e['plat']:<9} {e['detail']}" for e in failures]
        send_mail(f"[LlamaKusi] auto : {len(failures)} erreur(s)",
                  f"Run {_run}\n\n" + "\n".join(lines) + "\n\nDétail : python cli.py log")
    _run = ""


def read(days: int | None = None) -> list[dict]:
    """Événements du dernier run, ou ceux des `days` derniers jours."""
    events = []
    for path in sorted(LOG_DIR.glob("auto-*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                pass
    if days is not None:
        since = datetime.now(_TZ) - timedelta(days=days)
        return [e for e in events if datetime.fromisoformat(e["ts"]) >= since]
    return [e for e in events if e["run"] == events[-1]["run"]] if events else []
