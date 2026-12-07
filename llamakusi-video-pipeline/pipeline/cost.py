"""Coût estimé du TTS Gemini et suivi d'un budget (local, approximatif).

Tarif Google (doc « Text-to-Speech pricing », modèle Gemini 3.8 Flash TTS) : texte en entrée 0,50 $ / 1 M de jetons et audio en sortie
9,00 $ / 1 M de jetons jusqu'au 31/12/2026 ; 1,00 $ et 18,00 $ à partir du 01/01/2027. Un jeton audio = 1/25 s d'audio.
Surchargeables : TTS_PRICE_IN_PER_M, TTS_PRICE_OUT_PER_M (.env).

⚠ Google ne donne pas le solde d'un crédit par l'API : le « reste » = TTS_BUDGET_USD (solde de départ, .env) − les dépenses notées
dans `tts_ledger.json` (créé à la racine de la pipeline, non versionné) depuis le début du suivi. ASR et autres modèles : non comptés.
"""
from __future__ import annotations

import json
import math
import wave
from datetime import date
from pathlib import Path

from . import config

_session: list[float] = []          # coûts (USD) des appels de ce processus


def _ledger() -> Path:
    return config.ROOT / "tts_ledger.json"


def prices(today: date | None = None) -> tuple[float, float]:
    """(entrée texte, sortie audio) en $ par million de jetons."""
    today = today or date.today()
    default_in, default_out = (0.50, 9.00) if today < date(2027, 1, 1) else (1.00, 18.00)
    return (float(config.env("TTS_PRICE_IN_PER_M", "") or default_in), float(config.env("TTS_PRICE_OUT_PER_M", "") or default_out))


def estimate_usd(chars: int, seconds: float, today: date | None = None) -> float:
    p_in, p_out = prices(today)
    return math.ceil(chars / 3.5) * p_in / 1e6 + seconds * 25 * p_out / 1e6


def wav_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def spent() -> float:
    try:
        return float(sum(e["usd"] for e in json.loads(_ledger().read_text(encoding="utf-8"))))
    except (OSError, ValueError, KeyError, TypeError):
        return 0.0


def record(chars: int, seconds: float) -> float:
    """Note un appel TTS réussi (ne lève jamais d'exception : le suivi ne doit pas casser un build)."""
    usd = estimate_usd(chars, seconds)
    _session.append(usd)
    try:
        path = _ledger()
        entries = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        entries.append({"date": date.today().isoformat(), "chars": chars, "seconds": round(seconds, 1), "usd": round(usd, 6)})
        path.write_text(json.dumps(entries, indent=1), encoding="utf-8")
    except (OSError, ValueError):
        pass
    return usd


def mark() -> int:
    return len(_session)


def _fmt(x: float) -> str:
    return f"{x:.4f}".replace(".", ",") if x < 1 else f"{x:.3f}".replace(".", ",")


def _budget() -> float | None:
    try:
        return float(config.TTS_BUDGET_USD.replace(",", ".")) if config.TTS_BUDGET_USD.strip() else None
    except ValueError:
        return None


def _tail() -> str:
    budget = _budget()
    if budget is None:
        return "budget non défini (TTS_BUDGET_USD dans .env)"
    return f"reste ≈ {_fmt(max(budget - spent(), 0))} $ sur {_fmt(budget)} $"


def note(since: int = 0) -> str:
    """Ligne [note] : coût des appels depuis `mark()`, puis solde. Appels en cache = 0 $."""
    calls = _session[since:]
    if not calls:
        return f"[note] TTS Gemini : voix en cache, 0 $ · {_tail()}"
    return f"[note] TTS Gemini ≈ {_fmt(sum(calls))} $ ({len(calls)} appel{'s' if len(calls) > 1 else ''}) · {_tail()}"


def preview(chars: int, seconds: float) -> str:
    return f"[note] TTS estimé ≈ {_fmt(estimate_usd(chars, seconds))} $ pour ~{seconds:.0f} s d'audio · {_tail()}"
