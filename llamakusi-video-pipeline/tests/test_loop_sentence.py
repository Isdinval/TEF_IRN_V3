"""Phrase de boucle : fin du dernier bloc + début du hook = une seule phrase (`loop_sentence`)."""

def test_loop_sentence_must_equal_end_plus_hook_start():
    from pipeline import config, lint, schema
    s = schema.find_script(config.SCRIPTS_DIR, "short-25")
    assert not [i for i in lint.lint_script(s) if i.level == "error" and "loop_sentence" in i.message]
    s.loop_sentence = "Et ce plan en trois blocs ton texte part dans tous les sens ?"
    errs = [i.message for i in lint.lint_script(s) if i.level == "error" and "loop_sentence" in i.message]
    assert errs and "Et dis-moi, est-ce que Ton texte" in errs[0]


def test_missing_loop_sentence_is_a_warning_and_reading_is_shown():
    from pipeline import config, lint, schema
    s = schema.find_script(config.SCRIPTS_DIR, "short-25")
    s.loop_sentence = None
    issues = lint.lint_script(s)
    assert any(i.level == "warn" and "loop_sentence" in i.message for i in issues)
    assert any(i.level == "todo" and "Et dis-moi, est-ce que Ton texte" in i.message for i in issues)
