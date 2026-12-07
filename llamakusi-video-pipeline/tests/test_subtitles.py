"""Sous-titres .srt : découpage en cues, traduction (mockée), cache, format SRT."""
import json

import pytest

from pipeline import config, subtitles
from pipeline.align import Word


def _words(sentence_list, t0=0.0, block=0, dt=0.3):
    out, t = [], t0
    for s in sentence_list:
        for tok in s.split():
            out.append(Word(text=tok, norm=tok.lower(), block=block, start=t, end=t + dt - 0.05))
            t += dt
    return out


def test_cues_split_on_sentences_and_keep_source_timings():
    w = _words(["Tu reçois une contravention.", "Tu as combien de jours ?"])
    cues = subtitles.build_cues(w)
    assert [c.text for c in cues] == ["Tu reçois une contravention.", "Tu as combien de jours ?"]
    assert cues[0].start == w[0].start and cues[1].start == w[4].start
    assert cues[0].end <= cues[1].start                                   # jamais de chevauchement
    assert cues[-1].end == pytest.approx(w[-1].end + subtitles.HOLD)


def test_long_sentence_is_cut_at_comma_then_hard_cap():
    w = _words(["Un deux trois quatre cinq six, sept huit neuf dix onze douze treize quatorze quinze seize"])
    cues = subtitles.build_cues(w)
    assert cues[0].text.endswith("six,")
    assert all(len(c.text.split()) <= subtitles.HARD_MAX_WORDS for c in cues)


def test_cue_never_crosses_a_block_boundary_and_nbsp_is_cleaned():
    w = _words(["Bonjour à tous"], block=0) + _words(["Salut\u00a0?"], t0=2.0, block=1)
    cues = subtitles.build_cues(w)
    assert [c.text for c in cues] == ["Bonjour à tous", "Salut ?"]


def test_srt_format_and_wrapping():
    cues = [subtitles.Cue("a " * 30, 3661.5, 3663.0)]
    out = subtitles.to_srt(cues, ["mot " * 20], "en")
    assert out.startswith("1\n01:01:01,500 --> 01:01:03,000\n")
    assert all(len(line) <= subtitles.MAX_CHARS_LINE + 5 for line in out.splitlines()[2:4])
    assert subtitles._wrap("你好" * 20, "zh-Hans").count("\n") == 1


def _write_translation(d, lang, texts, key_texts=None):
    key = subtitles.translation_key(key_texts or texts, lang)
    (d / f"translation.{lang}.json").write_text(json.dumps({"key": key, "texts": texts}), encoding="utf-8")


def test_translation_is_read_from_the_skill_file_and_stale_or_missing_means_none(tmp_path):
    fr = ["Salut", "Bonjour"]
    assert subtitles.translate(fr, "fr", tmp_path) == fr                         # français : jamais de fichier
    assert subtitles.translate(fr, "en", tmp_path) is None                       # pas encore traduit
    _write_translation(tmp_path, "en", ["Hi", "Hello"], key_texts=fr)
    assert subtitles.translate(fr, "en", tmp_path) == ["Hi", "Hello"]
    assert subtitles.translate(["Salut !", "Bonjour"], "en", tmp_path) is None   # texte français modifié : périmée
    _write_translation(tmp_path, "es", ["Hola"], key_texts=fr)                   # mauvais nombre de cues
    assert subtitles.translate(fr, "es", tmp_path) is None
    (tmp_path / "translation.uk.json").write_text("pas du json", encoding="utf-8")
    assert subtitles.translate(fr, "uk", tmp_path) is None


def test_generate_writes_translated_langs_and_a_request_for_the_missing_ones(tmp_path):
    words = _words(["Tu reçois une contravention.", "Tu as combien de jours ?"])
    (tmp_path / "words.json").write_text(json.dumps([w.to_dict() for w in words]), encoding="utf-8")
    fr = [c.text for c in subtitles.build_cues(words)]
    _write_translation(tmp_path, "ar", ["أ", "ب"], key_texts=fr)
    (tmp_path / "subs.es.srt").write_text("ancien", encoding="utf-8")            # .srt périmé d'une langue maintenant manquante
    paths, missing = subtitles.generate(tmp_path, ["ar", "es", "zh-Hans"])
    assert [p.name for p in paths] == ["subs.fr.srt", "subs.ar.srt"] and missing == ["es", "zh-Hans"]
    assert not (tmp_path / "subs.es.srt").exists()
    req = json.loads((tmp_path / subtitles.REQUEST_FILE).read_text(encoding="utf-8"))
    assert [c["fr"] for c in req["cues"]] == fr and set(req["langs"]) == {"es", "zh-Hans"}
    assert req["langs"]["es"]["key"] == subtitles.translation_key(fr, "es") and req["langs"]["zh-Hans"]["name"] == "chinois simplifié"
    _write_translation(tmp_path, "es", ["x", "y"], key_texts=fr)
    _write_translation(tmp_path, "zh-Hans", ["x", "y"], key_texts=fr)
    assert subtitles.generate(tmp_path, ["ar", "es", "zh-Hans"])[1] == []
    assert not (tmp_path / subtitles.REQUEST_FILE).exists()                      # plus rien à traduire : demande supprimée


def test_generate_dry_is_offline_and_writes_no_request(tmp_path):
    words = _words(["Tu reçois une contravention.", "Tu as combien de jours ?"])
    (tmp_path / "words.json").write_text(json.dumps([w.to_dict() for w in words]), encoding="utf-8")
    paths, missing = subtitles.generate(tmp_path, ["ar", "zh-Hans"], dry=True)
    assert [p.name for p in paths] == ["subs.fr.srt", "subs.ar.srt", "subs.zh-Hans.srt"] and missing == []
    assert "[ar] Tu reçois une contravention." in (tmp_path / "subs.ar.srt").read_text(encoding="utf-8")
    assert not list(tmp_path.glob("translation.*.json")) and not (tmp_path / subtitles.REQUEST_FILE).exists()
    with pytest.raises(FileNotFoundError):
        subtitles.generate(tmp_path / "vide", [], dry=True)


def test_default_langs_are_the_same_five_for_longs_and_shorts():
    five = ["ar", "es"]
    assert config.SUB_LANGS_SHORT == five and config.SUB_LANGS_LONG == five


from types import SimpleNamespace as _NS


def _script(voice, subs):
    return _NS(blocks=[_NS(voice=voice, clip=None, subs=subs)])


def test_script_cues_use_block_translations_with_exact_sentence_timings():
    w = _words(["Tu reçois une amende.", "Tu as combien de jours ?"])
    sc = _script("Tu reçois une amende. Tu as combien de jours ?", {"es": ["Recibes una multa.", "¿De cuántos días dispones?"]})
    cues, texts = subtitles.script_cues(sc, w, "es")
    assert texts == ["Recibes una multa.", "¿De cuántos días dispones?"]
    assert cues[0].start == w[0].start and cues[1].start == w[4].start and cues[0].end <= cues[1].start


def test_script_cues_none_when_translation_missing_or_wrong_sentence_count():
    w = _words(["Un. Deux."])
    assert subtitles.script_cues(_script("Un. Deux.", {}), w, "es") is None
    assert subtitles.script_cues(_script("Un. Deux.", {"es": ["Uno."]}), w, "es") is None


def test_script_cues_fall_back_to_proportional_timing_when_word_count_differs():
    w = _words(["a b c d"])                                   # 4 mots alignés, 3 mots dans le script
    cues, _ = subtitles.script_cues(_script("Un deux. Trois.", {"ar": ["x", "y"]}), w, "ar")
    assert cues[0].start == w[0].start and cues[1].start > cues[0].start


def test_long_translation_is_split_in_several_cues():
    long = " ".join(["palabra"] * 30)                        # 239 caractères
    cues, texts = subtitles.script_cues(_script("Une phrase.", {"es": [long]}), _words(["Une phrase."]), "es")
    assert len(texts) == 3 and all(len(t) <= 100 for t in texts) and " ".join(texts) == long


def test_generate_prefers_script_translation_and_needs_no_request_file(tmp_path):
    w = _words(["Un deux."])
    (tmp_path / "words.json").write_text(json.dumps([x.to_dict() for x in w]), encoding="utf-8")
    sc = _script("Un deux.", {"ar": ["واحد اثنان."], "es": ["Uno dos."]})
    paths, missing = subtitles.generate(tmp_path, ["ar", "es"], script=sc)
    assert missing == [] and [p.name for p in paths] == ["subs.fr.srt", "subs.ar.srt", "subs.es.srt"]
    assert not (tmp_path / subtitles.REQUEST_FILE).exists()
