"""Journal du cycle `auto` : une ligne JSON par événement dans logs/auto-AAAA-MM.jsonl, et le rapport lisible du dernier run
dans logs/dernier_run.txt (réécrit à chaque run : OK ou erreurs en 1re ligne).

`start()` ouvre un run, `event()` journalise (sans effet hors run : `--dry`, tests), `finish()` clôt le run et écrit le rapport.
Lecture : `python cli.py log`. Aucun secret n'est écrit (clé masquée)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import config

LOG_DIR = config.ROOT / "logs"
REPORT = "dernier_run.txt"
_TZ = ZoneInfo("Europe/Paris")
_run = ""
_events: list[dict] = []


def _clean(text) -> str:
    text = str(text)
    if secret := config.env("BUFFER_API_KEY"):
        text = text.replace(secret, "***")
    return text


def start() -> str:
    global _run
    _run = datetime.now(_TZ).strftime("%Y%m%d-%H%M%S")
    _events.clear()
    return _run


def event(script: str, plat: str, ok: bool, detail="") -> None:
    if not _run:
        return
    ev = {"ts": datetime.now(_TZ).isoformat(timespec="seconds"), "run": _run, "script": script, "plat": plat,
          "ok": bool(ok), "detail": _clean(detail)}
    _events.append(ev)
    try:
        LOG_DIR.mkdir(exist_ok=True)
        with (LOG_DIR / f"auto-{ev['ts'][:7]}.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    except OSError:
        pass                                    # le journal ne doit jamais bloquer une publication


def finish() -> None:
    """Clôt le run : ligne de bilan, puis rapport lisible `logs/dernier_run.txt` (statut en 1re ligne)."""
    global _run
    if not _run:
        return
    failures = [e for e in _events if not e["ok"]]
    event("-", "run", not failures, f"{len(failures)} erreur(s)")
    head = f"✗ {len(failures)} ERREUR(S)" if failures else "✓ TOUT EST OK"
    lines = [f"{head} — cycle auto du {datetime.now(_TZ):%d/%m/%Y à %H:%M}", f"run {_run}", ""]
    lines += [f"{'✓' if e['ok'] else '✗'} {e['script']:<10} {e['plat']:<9} {e['detail']}" for e in _events[:-1]]
    try:
        (LOG_DIR / REPORT).write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        pass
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
