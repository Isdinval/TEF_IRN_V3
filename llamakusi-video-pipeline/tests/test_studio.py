from pipeline import config, lint, publish, schema


def test_studio_file_has_title_description_chapters_and_tags(tmp_path):
    script = schema.find_script(config.SCRIPTS_DIR, "long-01")
    (tmp_path / "chapters.txt").write_text("0:00 Intro\n0:30 Suite\n", encoding="utf-8")
    out = publish.studio_file(script, tmp_path).read_text(encoding="utf-8")
    assert script.title in out and "0:30 Suite" in out and "TAGS" in out and "#" in out


def _with(script, **info):
    return script.model_copy(update={"publish": schema.PublishInfo(**info),
                                     "claims": [schema.Claim(text="x", source_guide="mon-guide")]})


def test_youtube_text_answer_first_deep_link_and_3_hashtags(tmp_path):
    sc = _with(schema.find_script(config.SCRIPTS_DIR, "short-03"), answer="Réponse courte.", keyword="examen civique",
               hashtags=["A", "B", "C", "D"])
    t = publish.texts(sc, tmp_path, "youtube")
    lines = t["text"].splitlines()
    assert lines[0] == "Réponse courte."
    assert lines[1] == f"→ {publish.SITE}/examen-civique/guides/mon-guide"
    assert t["text"].splitlines()[-1] == "#A #B #Shorts"
    assert t["tags"][0] == "examen civique" and len(t["tags"]) <= 8


def test_long_youtube_text_has_chapters_links_and_footer(tmp_path):
    sc = _with(schema.find_script(config.SCRIPTS_DIR, "long-01"), description="Corps.")
    (tmp_path / "chapters.txt").write_text("0:00 Intro\n0:30 Suite\n", encoding="utf-8")
    text = publish.texts(sc, tmp_path, "youtube")["text"]
    assert "CHAPITRES\n0:00 Intro" in text and "S'ENTRAÎNER SUR LLAMAKUSI" in text and "/tef-irn/guides/mon-guide\n" in text
    assert "utm_" not in text and "?" not in text.split("CHAPITRES")[0].splitlines()[1]       # liens propres


def test_without_guide_the_link_is_the_product_home(tmp_path):
    sc = schema.find_script(config.SCRIPTS_DIR, "short-03").model_copy(update={"claims": [], "publish": schema.PublishInfo()})
    assert "→ https://llamakusi.com/examen-civique\n" in publish.texts(sc, tmp_path, "youtube")["text"]


def test_lint_flags_long_title_missing_keyword_and_short_long_description():
    sc = schema.find_script(config.SCRIPTS_DIR, "long-01").model_copy(update={"title": "Une accroche très longue qui ne contient aucun mot-clé ciblé, vraiment aucun"})
    msgs = " ".join(i.message for i in lint.lint_script(_with(sc, keyword="carte de résident", description="court")))
    assert "40 premiers caractères" in msgs and "moins de 200 mots" in msgs and "caractères (> 60" in msgs


def test_thumbnail_frame_follows_the_image_edges_and_leaves_the_inside_untouched():
    from PIL import Image
    from pipeline import thumbnail
    for sid, size, ring, inside in (("long-01", (1280, 720), 18, (640, 60)), ("short-01", (1080, 1920), 22, (540, 100))):
        img = Image.new("RGB", size, (10, 12, 11))
        thumbnail._frame(img, schema.find_script(config.SCRIPTS_DIR, sid))
        cx, cy = size[0] // 2, size[1] // 2
        for p in ((cx, ring), (cx, size[1] - 1 - ring), (ring, cy), (size[0] - 1 - ring, cy)):      # 4 côtés
            assert img.getpixel(p) != (10, 12, 11)
        assert img.getpixel(inside) == (10, 12, 11) and img.getpixel((cx, 2)) == (10, 12, 11)         # intérieur et bord intacts


def test_thumbnail_background_is_the_video_scene_of_the_same_script():
    from pipeline import thumbnail
    sc = schema.find_script(config.SCRIPTS_DIR, "short-03")
    a, b = thumbnail._video_background(270, 480, sc), thumbnail._video_background(270, 480, sc)
    other = thumbnail._video_background(270, 480, schema.find_script(config.SCRIPTS_DIR, "short-02"))
    assert a.size == (270, 480) and list(a.getdata()) == list(b.getdata()) and list(a.getdata()) != list(other.getdata())


def test_studio_file_lists_playlist_related_video_and_pinned_question(tmp_path):
    short = schema.find_script(config.SCRIPTS_DIR, "short-01")
    out = publish.studio_file(short, tmp_path).read_text(encoding="utf-8")
    assert "PLAYLIST" in out and publish.PLAYLISTS["tef"][0] in out
    assert "VIDÉO ASSOCIÉE" in out and "long-01" in out
    assert "COMMENTAIRE À ÉPINGLER" in out and publish.PINNED_QUESTION["A"] in out
    assert publish.COMMENT_LINE in publish.texts(short, tmp_path, "youtube")["text"]


def test_long_studio_file_lists_its_linked_shorts_and_no_related_means_none(tmp_path):
    out = publish.studio_file(schema.find_script(config.SCRIPTS_DIR, "long-01"), tmp_path).read_text(encoding="utf-8")
    assert "SHORTS LIÉS" in out and "short-01" in out
    other = publish.studio_file(schema.find_script(config.SCRIPTS_DIR, "short-04"), tmp_path).read_text(encoding="utf-8")
    assert "aucune (pas de vidéo liée)" in other and publish.PLAYLISTS["prefecture"][0] in other


def test_related_can_be_a_short_but_must_exist_and_not_be_itself_and_playlist_key_must_exist(tmp_path):
    import pytest
    short = schema.find_script(config.SCRIPTS_DIR, "short-02")
    out = publish.studio_file(short.model_copy(update={"publish": schema.PublishInfo(related="short-03")}), tmp_path).read_text(encoding="utf-8")
    assert "short-03 (Short)" in out and "https://youtu.be/4R6KNe3rvms" in out                 # cible Short + URL du fichier d'ids
    for bad in ("short-02", "short-999"):
        with pytest.raises((ValueError, FileNotFoundError)):
            publish.studio_file(short.model_copy(update={"publish": schema.PublishInfo(related=bad)}), tmp_path)
    with pytest.raises(ValueError):
        publish.studio_file(short.model_copy(update={"publish": schema.PublishInfo(playlist="nope")}), tmp_path)


def test_related_long_shows_url_and_unpublished_target_asks_to_fill_it(tmp_path):
    short = schema.find_script(config.SCRIPTS_DIR, "short-02")
    out = publish.studio_file(short.model_copy(update={"publish": schema.PublishInfo(related="long-01")}), tmp_path).read_text(encoding="utf-8")
    assert "long-01 (long)" in out and "https://youtu.be/Ip0helH6KG4" in out
    assert "à renseigner après publication" in publish._related_section(schema.find_script(config.SCRIPTS_DIR, "short-23"))   # long-05 pas encore publié


def test_studio_file_short_has_tiktok_caption_and_long_has_none(tmp_path):
    sc = _with(schema.find_script(config.SCRIPTS_DIR, "short-03"), answer="Réponse courte.", hashtags=["A", "B", "C", "D", "E", "F"])
    out = publish.studio_file(sc, tmp_path).read_text(encoding="utf-8")
    cap = publish.tiktok_caption(sc)
    assert cap.splitlines() == ["Réponse courte.", "", publish.TIKTOK_CTA, "#A #B #C #D #E"]       # 5 hashtags max, réponse en tête
    tt = out.split("=== TIKTOK ===")[1].split("=== INSTAGRAM ===")[0]
    assert tt.index("DESCRIPTION") < tt.index("HASHTAGS (5/5)\n#A #B #C #D #E") < tt.index("DATE DE PROGRAMMATION")
    assert "Réponse courte.\n\n" + publish.TIKTOK_CTA in tt and "tiktok_cover.jpg" in tt and "IA" in tt
    assert "http" not in cap and "utm_" not in cap                                                  # lien non cliquable : renvoi vers la bio
    assert "TIKTOK" not in publish.studio_file(schema.find_script(config.SCRIPTS_DIR, "long-01"), tmp_path).read_text(encoding="utf-8")


def test_studio_file_short_has_instagram_section_and_long_has_none(tmp_path):
    sc = _with(schema.find_script(config.SCRIPTS_DIR, "short-03"), answer="Réponse courte.", hashtags=["A", "B"])
    out = publish.studio_file(sc, tmp_path).read_text(encoding="utf-8")
    cap = publish.tiktok_caption(sc)
    ig = out.split("=== INSTAGRAM ===")[1]
    assert "Réponse courte." in ig and "HASHTAGS (2/5)\n#A #B" in ig and "tiktok_cover.jpg" in ig
    assert out.index("=== TIKTOK ===") < out.index("=== INSTAGRAM ===")
    assert "INSTAGRAM" not in publish.studio_file(schema.find_script(config.SCRIPTS_DIR, "long-01"), tmp_path).read_text(encoding="utf-8")


def test_tiktok_caption_defaults_to_title_and_product_hashtags():
    sc = schema.find_script(config.SCRIPTS_DIR, "short-03").model_copy(update={"publish": schema.PublishInfo()})
    cap = publish.tiktok_caption(sc)
    assert cap.startswith(sc.title) and cap.splitlines()[-1] == " ".join("#" + t for t in publish.DEFAULT_HASHTAGS[sc.product][:5])


def test_studio_file_youtube_section_order(tmp_path):
    sc = _with(schema.find_script(config.SCRIPTS_DIR, "short-03"), answer="Réponse courte.", hashtags=["A", "B", "C"])
    out = publish.studio_file(sc, tmp_path, publish_slot="29/11/2026 (dimanche) à 11h00").read_text(encoding="utf-8")
    order = ["=== YOUTUBE ===", "\nTITRE (", "\nHASHTAGS (3/3", "\nDESCRIPTION (", "\nPLAYLIST (", "\nDATE DE PROGRAMMATION\n29/11/2026",
             "\nVIDÉO ASSOCIÉE", "\nTAGS (", "\nCOMMENTAIRE À ÉPINGLER", "=== TIKTOK ===", "=== INSTAGRAM ==="]
    pos = [out.index(k) for k in order]
    assert pos == sorted(pos)


def test_studio_file_lists_the_subtitle_tracks_with_their_status(tmp_path):
    short = schema.find_script(config.SCRIPTS_DIR, "short-01")
    (tmp_path / "subs.fr.srt").write_text("x", encoding="utf-8")
    out = publish.studio_file(short, tmp_path).read_text(encoding="utf-8")
    assert "SOUS-TITRES (3 pistes" in out and "fr — subs.fr.srt" in out
    assert "es — à générer (python cli.py subs short-01)" in out and out.index("SOUS-TITRES") < out.index("\nTAGS (")


def test_lot_order_puts_the_long_first_then_shorts_in_order():
    import cli
    from types import SimpleNamespace as S
    lot = [S(id="short-25", format="short"), S(id="long-06", format="long"), S(id="short-26", format="short")]
    assert [s.id for s in cli._lot_order(lot)] == ["long-06", "short-25", "short-26"]
