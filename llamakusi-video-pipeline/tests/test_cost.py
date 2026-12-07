"""Suivi du coût TTS : tarif selon la date, estimation, registre local, solde."""
import json
import wave
from datetime import date

from pipeline import config, cost


def test_prices_double_in_2027_and_env_overrides(monkeypatch):
    assert cost.prices(date(2026, 12, 31)) == (0.50, 9.00) and cost.prices(date(2027, 1, 1)) == (1.00, 18.00)
    monkeypatch.setenv("TTS_PRICE_OUT_PER_M", "5")
    assert cost.prices(date(2026, 12, 7))[1] == 5.0


def test_estimate_is_dominated_by_audio_tokens():
    usd = cost.estimate_usd(300, 22.0, date(2026, 12, 7))       # 22 s = 550 jetons audio
    assert 0.0049 < usd < 0.0052


def test_record_writes_ledger_and_note_shows_remaining(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "TTS_BUDGET_USD", "5")
    n = cost.mark()
    usd = cost.record(300, 22.0)
    assert json.loads((tmp_path / "tts_ledger.json").read_text())[0]["usd"] == round(usd, 6)
    note = cost.note(n)
    assert "[note] TTS Gemini ≈" in note and "reste ≈ 4,995" in note and "sur 5,000 $" in note


def test_note_without_calls_or_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "TTS_BUDGET_USD", "")
    assert "voix en cache, 0 $" in cost.note(cost.mark()) and "budget non défini" in cost.note(cost.mark())


def test_wav_seconds(tmp_path):
    p = tmp_path / "a.wav"
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\0\0" * 48000)
    assert cost.wav_seconds(p) == 2.0
