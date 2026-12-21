"""Mode --retro : états par bloc, répétition de la musique, sprites, découpage des listes ffmpeg (sans Node ni librosa)."""
import json

import numpy as np
from PIL import Image

from pathlib import Path

from pipeline import assemble, config, retro


def test_states_follow_script_blocks_and_map_heureux_to_neutre():
    tl = {"blocks": [{"start": 0.0, "mascot": "perplexe"}, {"start": 3.6667, "mascot": "reflechit"},
                     {"start": 15.0333, "mascot": "victorieux"}, {"start": 18.8333, "mascot": "heureux"}]}
    st = retro.states_from_timeline(tl, 30)
    assert [s["name"] for s in st] == ["perplexe", "reflechit", "victorieux", "neutre"]
    assert [s["f0"] for s in st] == [0, 110, 451, 565]


def test_tile_features_loops_the_track_and_keeps_bar_index_in_1_to_8():
    feat = {"frames": 10, "framesPerBeat": 19.5, "bands": [[i] * 16 for i in range(10)], "bass": list(range(10)),
            "mid": [0] * 10, "high": [0] * 10, "beatAge": list(range(10)), "barAge": [0] * 10, "barIdx": list(range(1, 11))}
    out = retro.tile_features(feat, 25)
    assert out["frames"] == 25 and out["bass"][10] == 0 and out["bass"][24] == 4          # le morceau reprend au début
    assert set(out["barIdx"]) <= set(range(1, 9)) and out["barIdx"][8] == 1


def test_build_sprites_makes_five_variants_per_pose(tmp_path):
    src = tmp_path / "poses"
    src.mkdir()
    for mood in ("neutre", "perplexe"):
        im = Image.new("RGBA", (120, 200), (0, 0, 0, 0))
        px = np.array(im)
        px[20:180, 30:90] = (230, 200, 160, 255)
        px[100:140, 40:80] = (200, 40, 40, 255)
        Image.fromarray(px).save(src / f"{mood}_1_transparent.webp")
    sizes = retro.build_sprites(src, tmp_path / "out", rows=100, ncolors=16)
    assert sorted(k.rsplit("-", 1)[1] for k in sizes) == sorted(["n", "i", "c", "s", "w"] * 2)
    w, h = sizes["neutre-1-n"]
    assert h == 102                                                                        # 100 lignes + 1 px de marge de chaque côté
    assert sizes["neutre-1-c"][1] < h < sizes["neutre-1-s"][1]                             # écrasé < normal < étiré
    white = np.array(Image.open(tmp_path / "out" / "neutre-1-w.png"))
    assert (white[white[..., 3] > 0][:, :3] == 255).all()                                  # silhouette blanche pour le flash
    assert json.loads((tmp_path / "out" / "sizes.json").read_text()) == sizes


def test_concat_list_splits_long_still_images_into_one_second_slices(tmp_path):
    (tmp_path / "layers").mkdir()
    dst = tmp_path / "track.txt"
    assemble._concat_list([{"start": 0.0, "end": 11.4, "png": "layers/a.png"}], "layers/blank.png", 11.4, tmp_path, dst)
    lines = dst.read_text().splitlines()
    durations = [float(x.split()[1]) for x in lines if x.startswith("duration")]
    assert len(durations) == 11 and max(durations) <= 1.1 and abs(sum(durations) - 11.4) < 1e-3   # sinon ffmpeg bufferise tout d'un coup


def test_day_theme_only_for_serious_pillars_in_retro(monkeypatch):
    monkeypatch.setattr(config, "RETRO", True)
    assert config.retro_day("B") and config.retro_day("C")
    assert not config.retro_day("A") and not config.retro_day("D")
    assert config.retro_day("B", "long")                                      # Long comme Short
    monkeypatch.setattr(config, "RETRO", False)
    assert not config.retro_day("B")


def test_thumbnail_follows_video_theme():
    from pipeline import thumbnail
    from pipeline.schema import load_script
    config.RETRO = True
    try:
        day = load_script(Path("scripts/short-13.yaml"))      # pilier B → jour
        night = load_script(Path("scripts/short-16.yaml"))    # pilier G → nuit
        assert thumbnail._day(day) and not thumbnail._day(night)
    finally:
        config.RETRO = False


def test_chapter_title_is_dark_on_day_theme():
    from pipeline import layers
    config.use_profile("long")
    try:
        def ink_px(img):
            a = np.array(img)
            return int(((a[..., 3] > 200) & (a[..., :3].sum(-1) < 200)).sum())
        assert ink_px(layers.render_chapter(1, "Titre", True)) > 0
        assert ink_px(layers.render_chapter(1, "Titre", False)) == 0
    finally:
        config.use_profile("short")


def test_season_fetes_window_auto_and_forced(monkeypatch):
    import datetime
    monkeypatch.setattr(config, "SEASON", "auto")
    day = datetime.date
    assert config.retro_season(day(2026, 12, 14)) == "standard" and config.retro_season(day(2026, 12, 15)) == "fetes"
    assert config.retro_season(day(2026, 12, 31)) == "fetes" and config.retro_season(day(2027, 1, 31)) == "fetes"   # à cheval sur 2 années
    assert config.retro_season(day(2027, 2, 15)) == "standard" and config.retro_season(day(2026, 9, 1)) == "standard"
    monkeypatch.setattr(config, "SEASON", "standard")
    assert config.retro_season(day(2026, 12, 25)) == "standard"
    monkeypatch.setattr(config, "SEASON", "fetes")
    assert config.retro_season(day(2026, 9, 1)) == "fetes"


def test_season_is_passed_to_remotion_props():
    src = (Path(__file__).parent.parent / "pipeline" / "retro.py").read_text(encoding="utf-8")
    assert src.count('"season": config.retro_season()') == 2                  # vidéo ET miniature/couverture (même fond)


def test_season_calendar_windows(monkeypatch):
    import datetime
    monkeypatch.setattr(config, "SEASON", "auto")
    d = datetime.date
    cases = {(2026, 12, 14): "standard", (2026, 12, 15): "fetes", (2027, 1, 31): "fetes", (2027, 2, 1): "valentin", (2027, 2, 14): "valentin",
             (2027, 2, 15): "standard", (2027, 3, 7): "standard", (2027, 3, 8): "paques", (2027, 4, 5): "paques", (2027, 4, 6): "standard",
             (2027, 6, 8): "musique", (2027, 6, 21): "musique", (2027, 6, 22): "standard", (2027, 7, 1): "nationale", (2027, 7, 14): "nationale",
             (2027, 7, 15): "standard", (2027, 10, 15): "halloween", (2027, 11, 2): "halloween", (2027, 11, 3): "standard"}
    for (y, m, dd), want in cases.items():
        assert config.retro_season(d(y, m, dd)) == want, (y, m, dd)


def test_season_standard_share_is_at_least_half():
    import datetime
    monkey = config.SEASON
    config.SEASON = "auto"
    try:
        days = [datetime.date(2027, 1, 1) + datetime.timedelta(days=i) for i in range(365)]
        std = sum(config.retro_season(d) == "standard" for d in days)
        assert std / 365 >= 0.5
    finally:
        config.SEASON = monkey


def test_every_season_with_decor_is_wired_in_retro():
    # chaque thème dessiné doit être branché (drapeau, fond, îlot) ; un thème sans décor retombe sur la ville standard
    src = (Path(__file__).parent.parent / "retro" / "src" / "Retro.tsx").read_text(encoding="utf-8")
    for name, draw in (("fetes", "drawFetes"), ("valentin", "drawValentin"), ("paques", "drawPaques"), ("musique", "drawMusique"), ("nationale", "drawNationale"), ("halloween", "drawHalloween")):
        assert f"props.season === '{name}'" in src and f"const {draw} =" in src and f"? {draw}" in src, name
