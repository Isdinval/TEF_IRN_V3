"""Garde-fous contre les défauts constatés au visionnage du lot S50 (short-25, 27, 28, 29)."""
import wave

import numpy as np
import pytest

from pipeline import align, config, layers, lint, sanity, schema, textutil, timeline
from pipeline.align import Word

needs_fonts = pytest.mark.skipif(not (config.FONTS_DIR / "Montserrat.ttf").exists(),
                                 reason="polices absentes (fetch-assets)")


def W(text, block=0, start=0.0, end=0.0):
    return Word(text, textutil.normalize(text), block, start, end)


def asr(*items):
    return [{"text": t, "start": s, "end": e} for t, s, e in items]


# --- short-28 : ancre « attestation » et élision (« L'attestation ») ---------------------------
def test_anchor_matches_elided_word():
    words = [W("Le"), W("résultat"), W("arrive."), W("L'attestation"), W("reste"), W("valable.")]
    card = schema.Card(kind="terms", data={"items": [{"term": "Résultat", "definition": "d", "at": "résultat"},
                                                     {"term": "Attestation", "definition": "d", "at": "attestation"}]})
    anchors = timeline._anchor_words(card, words)
    assert [a.text for a in anchors] == ["résultat", "L'attestation"]


def _terms_script(voice_build, voice_payoff):
    return schema.VideoScript.model_validate({
        "id": "short-99", "format": "short", "status": "draft", "pillar": "E", "hook_formula": "in_medias_res", "product": "examen_civique", "title": "t",
        "blocks": [
            {"id": "hook", "voice": "Tu as passé ton examen ?", "mascot": "perplexe",
             "card": {"kind": "terms", "data": {"items": [{"term": "Résultat", "definition": "d", "at": "résultat"},
                                                          {"term": "Recours", "definition": "d", "at": "recours"}]}}},
            {"id": "build", "voice": voice_build, "mascot": "reflechit", "card_from": "hook"},
            {"id": "payoff", "voice": voice_payoff, "mascot": "victorieux", "card_from": "hook", "card_state": "revealed"},
            {"id": "loop", "voice": "Et dis-moi, est-ce que…", "mascot": "heureux", "card_from": "hook",
             "card_state": "initial"}]})


def test_lint_rejects_anchor_only_said_after_the_card_is_revealed():
    s = _terms_script("Le résultat arrive par e-mail.", "Résultat, recours : retiens-les.")
    errs = [i.message for i in lint.lint_script(s) if i.level == "error" and "ancre" in i.message]
    assert errs and "recours" in errs[0] and "APRÈS la voix" in errs[0]


def test_lint_accepts_anchor_said_while_the_card_is_plain():
    s = _terms_script("Le résultat arrive. Le recours existe.", "Résultat, recours.")
    assert not [i for i in lint.lint_script(s) if i.level == "error" and "ancre" in i.message]


# --- short-29 : l'ASR écrit les nombres en chiffres -------------------------------------------
def test_french_numbers_and_symbols():
    assert textutil.french_number_words(120) == ["cent", "vingt"]
    assert textutil.french_number_words(320) == ["trois", "cent", "vingt"]
    assert textutil.french_number_words(2026) == ["deux", "mille", "vingt", "six"]
    assert textutil.spoken_forms("150€") == ["cent", "cinquante", "euros"]
    assert textutil.spoken_forms("B2") == ["B2"]


def test_digits_from_asr_match_spoken_numbers():
    words = [W("entre"), W("cent"), W("vingt"), W("et"), W("trois"), W("cent"), W("vingt"), W("euros.")]
    a = asr(("entre", 0.0, 0.3), ("120", 0.3, 0.9), ("et", 0.9, 1.0), ("320", 1.0, 1.8), ("€", 1.8, 2.1))
    out, rep = align.align_words(words, a, 2.2)
    assert rep.coverage == 1.0 and rep.ok and not rep.interpolated
    assert out[1].start == pytest.approx(0.3) and out[7].end == pytest.approx(2.1)


# --- short-25 : sous-titres coupés alors que la voix continue -----------------------------------
def _wav(path, segs, total, sr=24000):
    t = np.arange(int(sr * total)) / sr
    x = np.zeros_like(t)
    rng = np.random.default_rng(1)
    for s, e in segs:
        m = (t >= s) & (t < e)
        x[m] = (0.6 + 0.4 * np.sin(2 * np.pi * 4 * t[m])) * (0.4 * np.sin(2 * np.pi * 180 * t[m]) +
                                                            0.1 * rng.standard_normal(m.sum()))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes((x * 20000).astype(np.int16).tobytes())


def _words(timings):
    return [W(f"w{i}", 0, a, b) for i, (a, b) in enumerate(timings)]


def test_good_timings_pass(tmp_path):
    _wav(tmp_path / "v.wav", [(0, 3.2), (3.7, 8.0)], 8.2)
    words = _words([(i * 0.29, i * 0.29 + 0.25) for i in range(11)] +
                   [(3.7 + i * 0.36, 3.7 + i * 0.36 + 0.3) for i in range(12)])
    res = sanity.verify_and_repair(words, tmp_path / "v.wav")
    assert res.ok and not res.issues and not res.repaired


def test_subtitles_stopping_while_voice_continues_are_repaired(tmp_path):
    """Symptôme short-25 : « les sens » dit à voix haute sans sous-titre, puis tous les mots d'un coup à la fin."""
    _wav(tmp_path / "v.wav", [(0, 3.2), (3.7, 8.0)], 8.2)
    words = _words([(i * 0.29, i * 0.29 + 0.25) for i in range(9)] + [(2.6, 2.9), (2.9, 3.2)] +
                   [(7.0 + i * 0.08, 7.0 + i * 0.08 + 0.07) for i in range(12)])
    res = sanity.verify_and_repair(words, tmp_path / "v.wav")
    assert res.issues and any("sans sous-titre" in i for i in res.issues)
    assert res.repaired and res.ok
    assert not sanity.check_timings(res.words, sanity.speech_intervals(tmp_path / "v.wav"))


# --- short-27 : un choix trop long ne doit jamais sortir de la carte ----------------------------
LONG_CHOICE = "Le principe de séparation entre les institutions publiques et les organisations religieuses"


@needs_fonts
def test_long_choice_wraps_on_two_lines_inside_the_card():
    config.use_profile("short")
    data = {"question": "Qu'est-ce que la laïcité ?",
            "choices": [LONG_CHOICE, "L'interdiction de toute religion", "La religion officielle", "Une religion"],
            "correct": "A"}
    layout = layers._question_layout(data)
    size, lines = layout["picked"][0]
    assert len(lines) == 2 and size >= 24
    avail = (config.CONTENT_W - 80 - 92 - 20) * layout["S"]
    assert all(layers.font("inter", size * layout["S"], 700).getlength(x) <= avail for x in lines)
    layers.render_question_card(data, "revealed", "blue")      # ne lève pas


@needs_fonts
def test_unfittable_text_raises_instead_of_being_clipped():
    config.use_profile("short")
    data = {"question": "Q ?", "choices": ["mot " * 80, "b", "c", "d"], "correct": "A"}
    with pytest.raises(layers.LayoutOverflow):
        layers.render_question_card(data, "plain", "blue")


@needs_fonts
def test_lint_reports_card_overflow_as_error():
    s = schema.find_script(config.SCRIPTS_DIR, "short-27")
    s.blocks[0].card.data["choices"][0] = "mot " * 80
    assert any(i.level == "error" and "trop long" in i.message for i in lint.lint_script(s))
