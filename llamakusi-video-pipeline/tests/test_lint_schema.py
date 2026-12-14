import pytest
from pydantic import ValidationError

from pipeline import config, lint, schema


def test_all_repo_scripts_validate():
    scripts = schema.load_all(config.SCRIPTS_DIR)
    assert {s.id for s in scripts} >= {"short-01", "short-02", "short-03", "short-04", "short-05"}


def test_hook_formulas_rotate():
    scripts = schema.load_all(config.SCRIPTS_DIR)
    errors = [i for i in lint.lint_all(scripts) if i.level == "error"]
    assert errors == []


def test_short_requires_four_blocks():
    with pytest.raises(ValidationError):
        schema.VideoScript.model_validate({
            "id": "x", "pillar": "A", "product": "both", "title": "t", "hook_formula": "stakes",
            "blocks": [{"id": "hook", "voice": "a"}]})


def test_spoken_cta_is_an_error():
    s = schema.find_script(config.SCRIPTS_DIR, "short-03")
    s.blocks[3].voice = "Abonne-toi et clique sur le lien en bio."
    assert any(i.level == "error" and "CTA parlé" in i.message for i in lint.lint_script(s))


def test_publish_blocks_unverified_claims_and_draft_cards():
    s = schema.find_script(config.SCRIPTS_DIR, "short-03")
    msgs = [i.message for i in lint.lint_script(s, publish=True) if i.level == "error"]
    assert any("claim" in m for m in msgs)
    assert any("draft" in m for m in msgs)
    assert any("approved" in m for m in msgs)


def test_publish_requires_claims_from_a_published_guide(monkeypatch):
    calls = []

    def fake(slugs):
        calls.append(slugs)
        return {"guide-publie"}

    monkeypatch.setattr(lint.supabase_source, "published_guide_slugs", fake)
    s = schema.find_script(config.SCRIPTS_DIR, "short-03")
    s.claims = [schema.Claim(text="ok", source_guide="guide-publie"),
                schema.Claim(text="absent", source_guide="guide-brouillon"),
                schema.Claim(text="sans guide")]
    msgs = [i.message for i in lint.lint_all([s], publish=True) if i.level == "error" and "claim" in i.message]
    assert len(msgs) == 2
    assert any("guide-brouillon" in m and "non publié" in m for m in msgs)
    assert any("sans guide source" in m for m in msgs)
    assert calls == [{"guide-publie", "guide-brouillon"}]           # un seul appel Supabase pour le lot


def test_publish_fails_closed_when_supabase_is_unreachable(monkeypatch):
    def boom(slugs):
        raise RuntimeError("réseau")

    monkeypatch.setattr(lint.supabase_source, "published_guide_slugs", boom)
    s = schema.find_script(config.SCRIPTS_DIR, "short-03")
    s.claims = [schema.Claim(text="x", source_guide="guide-publie")]
    msgs = [i.message for i in lint.lint_script(s, publish=True) if i.level == "error"]
    assert any("non vérifiables" in m for m in msgs)
    assert any("non publié" in m for m in msgs)


def test_same_hook_formula_twice_in_a_row_is_flagged():
    a = schema.find_script(config.SCRIPTS_DIR, "short-01")
    b = schema.find_script(config.SCRIPTS_DIR, "short-02")
    b.hook_formula = a.hook_formula
    assert any("même formule" in i.message for i in lint.lint_all([a, b]))


def test_compare_cards_are_implemented_for_shorts_2_and_5():
    for sid in ("short-02", "short-05"):
        s = schema.find_script(config.SCRIPTS_DIR, sid)
        assert s.blocks[0].card.kind == "compare" and s.blocks[0].card.data["rows"]
        assert not any("compare" in i.message and i.level == "todo" and "placeholder" in i.message
                       for i in lint.lint_script(s))


def test_trailer_is_exempt_from_long_format_rules_and_has_no_issue():
    from pipeline import config, lint, schema
    sc = schema.find_script(config.SCRIPTS_DIR, "trailer-01")
    assert sc.format == "long" and sc.publish.playlist == "start"
    assert [i for i in lint.lint_script(sc) if i.level in ("error", "warn")] == []


def test_compare_title_too_wide_is_an_error():
    s = schema.find_script(config.SCRIPTS_DIR, "short-11")
    s.blocks[0].card.data["left"]["title"] = "Réflexe courant"
    assert any(i.level == "error" and "déborde" in i.message for i in lint.lint_script(s))


def test_long_block_without_card_is_an_error():
    s = schema.find_script(config.SCRIPTS_DIR, "long-04")
    s.blocks[3].card_from = None
    assert any(i.level == "error" and "aucune carte" in i.message for i in lint.lint_script(s))


def test_oral_register_flags_written_hook():
    s = schema.find_script(config.SCRIPTS_DIR, "short-24")
    s.blocks[0].voice = "Dossier ANEF, attestation d'examen civique : 3 mots à connaître."
    msgs = [i.message for i in lint.lint_script(s) if i.level == "warn" and i.message.startswith("oral")]
    assert any("« : »" in m for m in msgs) and any("hook" in m for m in msgs)


def test_oral_register_accepts_spoken_hook():
    s = schema.find_script(config.SCRIPTS_DIR, "short-24")
    s.blocks[0].voice = "Ton dossier ANEF te demande une attestation d'examen civique ? Retiens ces trois mots."
    assert not [i for i in lint.lint_script(s) if i.message.startswith("oral (bloc 'hook')")
                or i.message.startswith("oral (hook)")]


def _fc(script, text):
    return script.model_copy(update={"publish": script.publish.model_copy(update={"first_comment": text})})


def test_first_comment_duplicate_is_an_error_and_url_is_refused():
    a, b = schema.load_all(config.SCRIPTS_DIR)[:2]
    dup = [i for i in lint.lint_all([_fc(a, "Quelle est ta question ?"), _fc(b, "quelle est ta  question")]) if "identique" in i.message]
    assert [i.script_id for i in dup] == [b.id]
    url = lint.lint_script(_fc(a, "Lis https://llamakusi.com ?"), publish=True, published_guides=set())
    assert any(i.level == "error" and "lien" in i.message for i in url)
    assert any(i.level == "warn" and "absent" in i.message for i in lint.lint_script(_fc(a, None), publish=True, published_guides=set()))
