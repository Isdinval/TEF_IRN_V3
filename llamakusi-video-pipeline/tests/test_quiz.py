"""Shorts Quiz (pilier G) : extrait audio CO, phrase à trous CE, lien profond."""
from pipeline import align, lint, publish, quiz_source as qs
from pipeline.schema import VideoScript


def _script(**over):
    data = {
        "id": "short-90", "format": "short", "status": "draft", "pillar": "G", "product": "tef_irn",
        "hook_formula": "in_medias_res", "title": "TEF IRN compréhension orale B1 : tu comprends ?",
        "quiz": {"kind": "co", "question_id": "q1", "scenario_id": "s1"},
        "publish": {"keyword": "TEF IRN compréhension orale"},
        "blocks": [
            {"id": "hook", "voice": "Niveau B1 : tu comprends cette annonce ?", "mascot": "perplexe",
             "card": {"kind": "question", "data": {"question": "Q ?", "choices": ["a", "b", "c", "d"], "correct": "A"}}},
            {"id": "build", "clip": "https://exemple.test/clip.mp3", "mascot": "reflechit", "card_from": "hook"},
            {"id": "payoff", "voice": "La réponse : a.", "mascot": "victorieux", "card_from": "hook", "card_state": "revealed"},
            {"id": "loop", "voice": "Tu avais compris ? Réécoute encore une fois…", "mascot": "heureux",
             "card_from": "hook", "card_state": "plain"},
        ],
    }
    data.update(over)
    return VideoScript.model_validate(data)


def test_bloc_clip_sans_voix_accepte_par_le_lint():
    errors = [i for i in lint.lint_script(_script()) if i.level == "error"]
    assert errors == []


def test_bloc_sans_voix_ni_clip_reste_une_erreur():
    s = _script()
    s.blocks[1].clip = None
    assert any("sans texte de voix" in i.message for i in lint.lint_script(s))


def test_block_spans_impose_l_intervalle_de_l_extrait():
    words = [align.Word("a", "a", 0, 0.0, 1.0), align.Word("b", "b", 2, 6.0, 7.0)]
    spans = align.block_spans(words, 3, 8.0, fixed={1: (1.35, 5.8)})
    assert spans[1] == (align.snap(1.35), align.snap(5.8))
    assert spans[0][1] == spans[1][0] and spans[1][1] == spans[2][0]


def test_lien_profond_vers_le_meme_sujet():
    assert publish.links(_script())["guide"].endswith("/tef-irn/comprehension-orale/s1")
    ce = _script(quiz={"kind": "ce", "question_id": "q", "scenario_id": "s2"})
    assert publish.links(ce)["guide"].endswith("/tef-irn/comprehension-ecrite/s2")


def test_phrase_a_trous_coupee_apres_la_lacune():
    texte = ("Intro. Il est utile de séparer les dépenses obligatoires, ___________ (3) le loyer et les factures "
             "font partie, des dépenses de loisirs. Fin.")
    sent = qs._gap_sentence(texte, 3, {})
    assert sent.count("_____") == 1 and "Intro" not in sent
    assert qs._trim_after_gap(sent, max_words=10).endswith("font partie…")


def test_autres_lacunes_de_la_phrase_remplies_par_la_bonne_reponse():
    sent = qs._gap_sentence("Il ___________ (1) ici et ___________ (2) là.", 2, {1: "vient"})
    assert sent == "Il vient ici et _____ là."


def test_formule_de_hook_differente_du_short_precedent(tmp_path):
    for n, f in ((1, "curiosity_gap"), (2, "direct_promise")):
        (tmp_path / f"short-0{n}.yaml").write_text(f"hook_formula: {f}\n", encoding="utf-8")
    assert qs._hook_formula("short-03", tmp_path) == "curiosity_gap"
    assert qs._hook_formula("short-02", tmp_path) == "direct_promise"


def _issues(script):
    from pipeline.lint import lint_script
    return [i.message for i in lint_script(script) if i.level in ("warn", "error")]


def test_lint_quiz_co_exige_extrait_en_hook():
    ok = _script()
    ok.blocks[0].clip, ok.blocks[0].voice, ok.blocks[0].overlay = "http://x/a.mp3", "", "TEF IRN · B1\nCompréhension orale"
    assert not [m for m in _issues(ok) if m.startswith("quiz")]
    ok.blocks[0].voice = "Niveau B1 : tu comprends cette annonce ?"
    assert any("extrait audio doit ouvrir" in m for m in _issues(ok))


def test_lint_quiz_badge_epreuve_et_niveau():
    s = _script()
    s.blocks[0].clip, s.blocks[0].voice, s.blocks[0].overlay = "http://x/a.mp3", "", "B1"
    assert any("badge jaune" in m for m in _issues(s))
