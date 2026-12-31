#!/usr/bin/env python3
"""CLI du pipeline vidéo LlamaKusi.

  python cli.py fetch-assets                 # polices + mascotte (une fois)
  python cli.py lint [--publish] [ids…]      # GATE 1 : contrôle des scripts
  python cli.py approve                      # GATE 1 : approuve les drafts déjà propres en lint --publish
  python cli.py approve short-01 --force     # force un id précis malgré des erreurs restantes (relecture manuelle d'abord)
  python cli.py build short-03 --dry         # rendu complet SANS API (voix muette, timings estimés)
  python cli.py build short-03               # TTS → ASR → alignement → rendu
  python cli.py studio --all                 # studio.txt (titre, description, tags) pour YouTube Studio
  python cli.py week                         # TOUTES les vidéos de la semaine (scripts `approved` pas encore générés)
  python cli.py preview short-03             # planche contact des blocs
  python cli.py fetch-question contravention # cherche de vraies questions civiques
  python cli.py subs short-03 [--langs ar,en] # .srt (fr + traductions Gemini) depuis build/<id>/words.json
  python cli.py publish short-03 --dry       # aperçu des textes ; puis --confirm-public = publication PUBLIQUE (YouTube, Facebook, Instagram)
  python cli.py publish-auth youtube         # une fois : autorisation OAuth YouTube
  python cli.py captions short-03            # envoie les pistes .srt d'une vidéo déjà publiée (reprise après quota)
  python cli.py auto [--dry]                 # cycle SANS intervention : pull, approve (lint), build, publication YouTube programmée, push
  python cli.py linkedin [2026-S52] [--dry]                 # article + carrousel LinkedIn (page) via Buffer ; fait aussi par `auto`
  python cli.py tiktok short-03 --at "JJ/MM HH:MM" [--dry]  # programme le Short sur TikTok (API Buffer) ; --schema : schéma Buffer
  python cli.py comment [--post] [ids…]      # 1er commentaire (registre Supabase) : état sans option, --post poste les vidéos échues
  python cli.py comment --sync               # aligne le registre sur YouTube (mise en service, puis à la demande)
  python cli.py list                         # état de tous les scripts
  python cli.py quiz co <uuid-question>        # Short Quiz (pilier G) depuis une question CO/CE de la base
  python cli.py new short-06 --pillar D      # crée un squelette de script à remplir
Documentation complète : DOCUMENTATION.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from dataclasses import asdict
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

from pipeline import (align, assemble, assets, audio, background, config, cost, lint, retro, schema, subtitles,
                      supabase_source, timeline, tts, voice as voice_mod)
from pipeline import chapters as chapters_mod
from pipeline import thumbnail as thumbnail_mod
from pipeline import publish as publish_mod
from pipeline import runlog
from pipeline import tiktok as tiktok_mod
from pipeline import linkedin as linkedin_mod

STAGES = ["tts", "asr", "align", "timeline", "render"]


def _sha(*parts: str) -> str:
    return hashlib.sha1("\x1f".join(parts).encode("utf-8")).hexdigest()


def cmd_fetch_assets(args) -> int:
    assets.fetch_assets()
    return 0


def cmd_lint(args) -> int:
    scripts = schema.load_all(config.SCRIPTS_DIR)
    if args.ids:
        scripts = [s for s in scripts if s.id in args.ids]
    issues = lint.lint_all(scripts, publish=args.publish)
    icons = {"error": "✗", "warn": "!", "todo": "·"}
    for i in issues:
        if args.quiet and i.level == "todo":
            continue
        print(f"  {icons[i.level]} [{i.script_id}] {i.message}")
    errors = sum(1 for i in issues if i.level == "error")
    print(f"\n{len(scripts)} script(s) · {errors} erreur(s) · "
          f"{sum(1 for i in issues if i.level == 'warn')} avertissement(s)")
    return 1 if errors else 0


def _write_status(script_id: str, status: str) -> bool:
    """Édite `status:` dans scripts/<id>.yaml en place (seule la valeur change, commentaires/mise en page gardés)."""
    path = config.SCRIPTS_DIR / f"{script_id}.yaml"
    text = path.read_text(encoding="utf-8")
    new_text = re.sub(r"(?m)^status:\s*\S+", f"status: {status}", text, count=1)
    if new_text == text:
        return False
    path.write_text(new_text, encoding="utf-8")
    return True


def cmd_approve(args) -> int:
    """GATE 1 : passe des scripts `draft` en `status: approved`. Reste une validation humaine, pas une formalité —
    par défaut (sans ids), seuls les drafts qui ne lèvent plus AUCUNE erreur `lint --publish` (hors le statut
    lui-même) sont approuvés : ça ne couvre que la relecture déjà automatisable (claims sourcées, cartes non
    `draft`…), pas le visionnage réel. Des ids explicites + --force forcent l'approbation malgré des erreurs
    restantes — à ne faire qu'après avoir vraiment relu/regardé le script, jamais pour « gagner du temps »."""
    scripts = schema.load_all(config.SCRIPTS_DIR)
    if args.ids:
        unknown = set(args.ids) - {s.id for s in scripts}
        if unknown:
            print(f"✗ id(s) introuvable(s) : {', '.join(sorted(unknown))}")
            return 1
        targets = [s for s in scripts if s.id in args.ids]
    else:
        targets = [s for s in scripts if s.status == "draft"]
    already = [s.id for s in targets if s.status == "approved"]
    targets = [s for s in targets if s.status != "approved"]
    if not targets:
        print("✗ aucun script draft à approuver" if not already else "· déjà tous approved")
        return 1 if not already else 0

    issues_by_id: dict[str, list] = {}
    for issue in lint.lint_all(targets, publish=True):
        issues_by_id.setdefault(issue.script_id, []).append(issue)

    approved, skipped = [], []
    for s in targets:
        blocking = [i for i in issues_by_id.get(s.id, [])
                    if i.level == "error" and "status !=" not in i.message]
        if blocking and not args.force:
            skipped.append((s.id, blocking))
            continue
        if _write_status(s.id, "approved"):
            approved.append(s.id)
        else:
            skipped.append((s.id, [lint.Issue("error", s.id, "champ `status:` introuvable dans le fichier")]))

    for sid in approved:
        print(f"✓ {sid} → approved")
    for sid in already:
        print(f"· {sid} déjà approved")
    for sid, issues in skipped:
        detail = " ; ".join(i.message for i in issues[:2]) + ("…" if len(issues) > 2 else "")
        print(f"✗ {sid} ignoré ({len(issues)} erreur(s) restante(s)) : {detail}")
    if skipped and not args.force:
        print("  (python cli.py approve <id> --force pour forcer malgré ces erreurs — après relecture manuelle réelle, pas avant)")
    return 0 if approved or (already and not skipped) else 1


def cmd_fetch_question(args) -> int:
    rows = supabase_source.fetch_questions(search=args.search, limit=args.limit)
    for r in rows:
        try:
            data = supabase_source.to_card_data(r)
            print(f"- {r['id']}  [{r['theme']}]\n    {data['question']}")
            for letter, c in zip("ABCD", data["choices"]):
                print(f"      {'→' if letter == data['correct'] else ' '} {letter}. {c}")
        except ValueError as exc:
            print(f"- {r['id']} : {exc}")
    print(f"\n{len(rows)} résultat(s). Copier l'id dans scripts/<id>.yaml → card.data.question_id")
    return 0


def _dry_synth(text: str, out: Path) -> None:
    """Voix factice (--dry) : bip léger de la durée estimée (pas de silence pur : trim_silence le viderait)."""
    n = max(0.8, len(text.split()) / config.SPEECH_WPS)
    audio.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=220:duration={n:.2f}",
               "-af", "volume=0.1", "-ar", "48000", "-ac", "1", str(out)])


def cmd_quiz(args) -> int:
    """Crée le script d'un Short Quiz (pilier G) depuis une question CO/CE de la base."""
    from pipeline import quiz_source
    sid = args.id or quiz_source.next_id(config.SCRIPTS_DIR)
    data = (quiz_source.build_co(args.question_id, sid) if args.kind == "co" else quiz_source.build_ce(args.question_id, sid))
    path = quiz_source.write(data, config.SCRIPTS_DIR)
    print(f"✓ {path} (status: draft) → relire, `python cli.py lint {sid}`, puis `approve` et `build`")
    return 0


def cmd_build(args) -> int:
    script = schema.find_script(config.SCRIPTS_DIR, args.id)
    config.use_profile(script.format)          # 1080×1920 (short) ou 1920×1080 (long)
    if getattr(args, "retro", False):
        config.RETRO = True                    # vidéo ET miniatures (thumbnail, couverture TikTok) sur le fond retro
    for i in lint.lint_script(script, publish=False):
        if i.level == "error":
            print(f"✗ lint : {i.message}")
            return 1
    bdir = config.build_dir(script)
    bdir.mkdir(parents=True, exist_ok=True)
    until = STAGES.index(args.until)
    cost_mark = cost.mark()

    if args.placeholder_mascots:
        assets.make_placeholder_mascots()
    if not args.dry:
        supabase_source.resolve_cards(script)

    words = align.flatten_script(script)
    voice = bdir / "voice.wav"

    has_clip = any(b.clip for b in script.blocks)
    if args.dry and not has_clip:
        dur = align.estimate_duration(words)
        audio.make_silence(voice, dur)
        words = align.proportional_timings(words, dur)
        print(f"[dry] voix muette de {dur:.1f}s, timings proportionnels")
    elif script.format == "long" or has_clip:
        # Vidéo longue ou Quiz (extrait audio) : TTS + ASR PAR SEGMENT (cache par segment), voix concaténée.
        # --dry : voix remplacée par un bip léger (cache séparé, jamais mélangé aux vrais segments TTS).
        _, dur, report, _segs = voice_mod.build_voice(
            script, words, bdir, use_asr=not args.dry and not args.proportional and until >= STAGES.index("asr"),
            force=args.force, synth=_dry_synth if args.dry else None,
            sdir_name="voice_segments_dry" if args.dry else "voice_segments")
        print(f"[voix] durée totale : {dur:.2f}s")
        if not args.dry:
            print(cost.note(cost_mark))
        if until < STAGES.index("align"):
            return 0
        if not args.proportional:
            (bdir / "align_report.json").write_text(
                json.dumps(asdict(report), ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"[align] couverture {report.coverage:.0%} · interpolés : {len(report.interpolated) or '-'} "
                  f"· faibles : {len(report.weak) or '-'}")
            if not report.ok:
                print("✗ alignement insuffisant (<90 %) : voir build/<id>/voice_segments.json puis écouter le segment fautif")
                return 2
    else:
        text = tts.spoken_text(script)
        meta_path = bdir / "voice.meta.json"
        meta = {"sha": _sha(text, config.TTS_MODEL, config.TTS_VOICE, config.TTS_STYLE)}
        raw = bdir / "voice_raw.wav"
        cached = meta_path.exists() and json.loads(meta_path.read_text()) == meta and raw.exists()
        if args.force or not cached:
            print(f"[tts] {config.TTS_MODEL} / {config.TTS_VOICE} — {len(text.split())} mots")
            print(cost.preview(len(text), align.estimate_duration(words)))
            tts.synthesize(text, raw)
            meta_path.write_text(json.dumps(meta))
            (bdir / "words_asr.json").unlink(missing_ok=True)
            voice.unlink(missing_ok=True)
        if not voice.exists():
            audio.trim_silence(raw, voice)
        dur = audio.probe_duration(voice)
        print(f"[tts] durée voix : {dur:.2f}s")
        print(cost.note(cost_mark))
        if until < STAGES.index("asr"):
            return 0

        if args.proportional:
            words = align.proportional_timings(words, dur)
            print("[asr] ignoré (--proportional) : timings estimés")
        else:
            asr_path = bdir / "words_asr.json"
            if args.force or not asr_path.exists():
                from pipeline import asr
                asr_path.write_text(json.dumps(asr.transcribe_words(voice), ensure_ascii=False, indent=1))
            asr_words = json.loads(asr_path.read_text())
            if until < STAGES.index("align"):
                return 0
            words, report = align.align_words(words, asr_words, dur)
            (bdir / "align_report.json").write_text(
                json.dumps(asdict(report), ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"[align] couverture {report.coverage:.0%} · interpolés : {report.interpolated or '-'} "
                  f"· faibles : {report.weak or '-'}")
            if report.asr_fixed:
                print(f"[align] timestamps ASR aberrants corrigés : {report.asr_fixed}")
            if not report.ok:
                print("✗ alignement insuffisant (<90 %) : écouter voice.wav, ou relancer avec --proportional")
                return 2

    (bdir / "words.json").write_text(
        json.dumps([w.to_dict() for w in words], ensure_ascii=False, indent=1), encoding="utf-8")
    if until < STAGES.index("timeline"):
        return 0

    tl = timeline.build_timeline(script, words, dur, bdir)
    print(f"[timeline] {tl['duration']:.2f}s · " + " · ".join(
        f"{k}:{len(v)}" for k, v in tl["tracks"].items()))
    chs = chapters_mod.extract(script, tl["blocks"], tl["duration"])
    if chs:
        (bdir / "chapters.txt").write_text(chapters_mod.to_text(chs), encoding="utf-8")
        print(f"[chapitres] {len(chs)} → {bdir / 'chapters.txt'} (à coller dans la description YouTube)")
        for msg in chapters_mod.problems(chs, script.blocks[0].id):
            print(f"  ⚠ {msg}")
    if until < STAGES.index("render"):
        return 0

    music = config.find_music()
    print(f"[music] {music if music else 'aucune'}")
    bg, bg_loop, bg_period = None, False, None
    custom = args.background or script.background
    if args.no_bg:
        pass
    elif config.RETRO:
        if not music:
            raise SystemExit("--retro cale le décor sur la musique : ajoute assets/music/bed.mp3 (ou MUSIC_FILE dans .env)")
        bg = retro.render(bdir, tl, music, "day" if config.retro_day(script.pillar) else "night")
        tl["tracks"]["mascot"] = []            # la mascotte animée est déjà dans le fond
        config.FINAL_FX = False                # grain + bloom effaceraient la netteté du pixel art
    elif custom:
        src = config.resolve_background(custom)
        print(f"[fond] vidéo personnalisée : {src}")
        bg, bg_loop = background.from_file(src, bdir, tl["duration"])
    elif (default := config.resolve_default_background(script.format, script.id)):
        print(f"[fond] boucle par défaut ({script.format}) : {default.name}")
        bg, bg_dur = background.prepare_loop(default)
        bg_loop = True
        bg_period = bg_dur if script.format == "short" else None   # Short : raccord exact fin → début
    else:
        print("  [fond] généré : constellation géométrique (BG_USE_LOOPS=1 : boucles de assets/backgrounds/ ; BG_STYLE=halo : anciens halos)")
        print("[fond] génération du fond animé (~2 min la première fois, puis en cache)…")
        bg = background.generate(bdir, script.accent, tl["duration"], seed=script.id, voice=bdir / "voice.wav",
                                 scenes=[b["start"] for b in tl["blocks"]])
        bg_loop = background.is_loop(tl["duration"])
    out = bdir / ("out.dry.mp4" if args.dry else "out.mp4")
    assemble.render(bdir, tl, out, music,
                    preset="veryfast" if args.dry else "medium", background=bg,
                    loop_background=bg_loop, bg_period=bg_period)
    print(f"✓ {out}")
    print(f"✓ {thumbnail_mod.save(script, bdir)} (miniature)")
    print(f"✓ {publish_mod.studio_file(script, bdir, publish_slot=getattr(args, 'publish_slot', None))} "
          f"(titre, description, tags pour YouTube Studio)")
    if not args.dry:
        print(f"✓ {_muse_zip(script, bdir)} (zip pour Muse)")
    if not args.no_preview:
        _social_previews(out, script.format, bdir, tl["duration"])
    print("  Garde-fou : regarder la vidéo EN ENTIER sur téléphone avant d'en générer une autre.")
    return 0


def _muse_zip(script, bdir: Path) -> Path:
    """build/<dossier>/<id>.zip : le build complet, le script et les poses de la mascotte, à envoyer à Muse."""
    out = bdir / f"{script.id}.zip"
    yaml = config.SCRIPTS_DIR / f"{script.id}.yaml"
    if not yaml.exists():
        yaml = config.SCRIPTS_DIR / "OLD" / f"{script.id}.yaml"
    files = [(p, f"build/{bdir.name}/{p.relative_to(bdir).as_posix()}") for p in sorted(bdir.rglob("*"))
             if p.is_file() and p.suffix != ".zip" and p.name not in ("published.json", "out.dry.mp4")]
    files += [(yaml, f"scripts/{script.id}.yaml")] if yaml.exists() else []
    files += [(p, f"assets/mascot/{p.name}") for p in sorted(config.MASCOT_DIR.glob("*.webp"))]
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path, name in files:
            z.write(path, name)
    return out


def _social_previews(video: Path, fmt: str, bdir: Path, duration: float) -> None:
    """UNE image d'aperçu (pas de vidéo en plus) : une image de la vidéo à ~40 % avec la maquette de chaque réseau
    (short : YouTube, TikTok, Instagram ; long : YouTube). L'ouvre sous Windows."""
    import ui_preview
    plats = ui_preview.PLATFORMS if fmt == "short" else ("youtube",)
    frame, out = bdir / "preview_frame.png", bdir / "preview_reseaux.png"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{duration * 0.4:.2f}", "-i", str(video),
                    "-frames:v", "1", str(frame)], check=True)
    ui_preview.contact_sheet(frame, plats, out, height=960 if fmt == "short" else 540)
    print(f"✓ {out}")
    if hasattr(os, "startfile"):
        os.startfile(out)


_JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_WEEKEND_HOUR = "11h00"   # créneau unique week-end : best practice 2026, pic plutôt en matinée/début d'après-midi
                          # le week-end (audience qui se lève plus tard), pas le soir comme en semaine


def _lot_order(scripts: list) -> list:
    """Ordre de publication voulu : le(s) Long d'abord (hub : son URL sert de « vidéo associée » aux Shorts du lot),
    puis les Shorts dans leur ordre existant — PAS l'ordre alphabétique des fichiers."""
    return [s for s in scripts if s.format == "long"] + [s for s in scripts if s.format != "long"]


def _parse_start(text: str) -> date:
    """`--start` : JJ/MM, JJ/MM/AAAA ou AAAA-MM-JJ. Sans année, l'année en cours (suivante si la date est passée)."""
    t = text.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
        return date.fromisoformat(t)
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", t)
    if not m:
        raise argparse.ArgumentTypeError(f"date « {text} » invalide : attendu JJ/MM, JJ/MM/AAAA ou AAAA-MM-JJ")
    day, month, year = int(m[1]), int(m[2]), m[3]
    today = date.today()
    try:
        d = date(int(year) if year else today.year, month, day)
        if not year and d < today:
            d = date(today.year + 1, month, day)
    except ValueError:
        raise argparse.ArgumentTypeError(f"date « {text} » invalide")
    return d


def _parse_at(text: str) -> datetime:
    """`--at` : « JJ/MM[/AAAA] HH:MM » ou « AAAA-MM-JJ HH:MM », heure de Paris."""
    d, _, hm = text.strip().partition(" ")
    m = re.fullmatch(r"(\d{1,2})[:h](\d{2})", hm.strip())
    if not m:
        raise argparse.ArgumentTypeError(f"date « {text} » invalide : attendu « JJ/MM HH:MM »")
    return datetime.combine(_parse_start(d), time(int(m[1]), int(m[2])), tzinfo=ZoneInfo("Europe/Paris"))


def _publish_slot(position: int, start: date | None = None) -> str:
    """Date + heure de publication prévue pour le n-ième script du lot (1-based) : `start` + (n-1) jours si
    `--start` est donné, sinon aujourd'hui + n jours ; 12h30/19h30 en semaine selon la parité de n, créneau
    week-end fixe le samedi/dimanche."""
    d = start + timedelta(days=position - 1) if start else date.today() + timedelta(days=position)
    weekday = d.weekday()   # 0 = lundi … 5 = samedi, 6 = dimanche
    heure = _WEEKEND_HOUR if weekday >= 5 else ("19h30" if position % 2 else "12h30")
    return f"{d.strftime('%d/%m/%Y')} ({_JOURS[weekday]}) à {heure}"


def week_selection(scripts, ids, force=False) -> list:
    """Ids donnés → ces scripts ; sinon les scripts `approved` sans out.mp4 (tous les `approved` avec --force)."""
    if ids:
        return [s for s in scripts if s.id in ids]
    return [s for s in scripts if s.status == "approved"
            and (force or not (config.build_dir(s) / "out.mp4").exists())]


def cmd_week(args) -> int:
    """UNE commande pour le lot hebdo : lint de tout le lot (avant tout appel payant), puis build de chaque vidéo."""
    scripts = _lot_order(week_selection(schema.load_all(config.SCRIPTS_DIR), args.ids, args.force))
    if not scripts:
        print("✗ aucun script `approved` à générer (donner des ids, ou passer les scripts validés en `status: approved`)")
        return 1
    ids = [s.id for s in scripts]
    ordre = " (long d'abord, puis Shorts)" if any(s.format == "long" for s in scripts) else ""
    print(f"Lot{ordre} : {' · '.join(ids)}")
    if lint.has_errors(lint.lint_all(scripts, publish=False)):
        print("✗ lint en erreur : corriger d'abord (python cli.py lint " + " ".join(ids) + ")")
        return 1
    failed = []
    for n, sid in enumerate(ids, 1):
        slot = _publish_slot(n, args.start)
        print(f"\n=== [{n}/{len(ids)}] {sid} — publication prévue {slot} ===")
        ns = argparse.Namespace(id=sid, until="render", dry=args.dry, proportional=False, force=args.force,
                                no_bg=False, background=None, placeholder_mascots=False, no_preview=True,
                                publish_slot=slot)
        try:
            rc = cmd_build(ns)
        except Exception as exc:                 # un échec n'arrête pas le reste du lot
            print(f"✗ {exc}")
            rc = 1
        if rc:
            failed.append(sid)
    print("\n" + (cost.note(0) if not args.dry else "[note] --dry : aucun appel TTS, 0 $"))
    print(f"{len(ids) - len(failed)}/{len(ids)} vidéo(s) générée(s)" + (f" · échec : {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


def _git(*a: str) -> int:
    return subprocess.run(["git", *a], cwd=config.ROOT).returncode


def _slot_datetime(slot: str) -> datetime:
    """« 29/11/2026 (dimanche) à 11h00 » (sortie de `_publish_slot`) → datetime Paris."""
    m = re.match(r"(\d{2}/\d{2}/\d{4}) .* à (\d{1,2}h\d{2})", slot)
    return _parse_at(f"{m[1]} {m[2]}")


def _state_note(bdir: Path, **kv) -> None:
    """Ajoute des clés à build/<id>/published.json (créneau programmé, sous-titres à reprendre)."""
    p = bdir / "published.json"
    st = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    p.write_text(json.dumps({**st, **kv}, ensure_ascii=False, indent=2), encoding="utf-8")


def _state_files() -> list[Path]:
    """Les published.json de build/ et de build/OLD/ (vidéos déjà rangées)."""
    return sorted([*config.BUILD_DIR.glob("*/published.json"), *config.BUILD_DIR.glob("OLD/*/published.json")])


def _archive_build(s, bdir: Path) -> None:
    """Déplace le build dans build/OLD une fois la vidéo envoyée sur YouTube ET, pour un Short, sur TikTok."""
    p = bdir / "published.json"
    state = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    if bdir.parent.name == "OLD" or not state.get("youtube") or (s.format == "short" and not state.get("tiktok")):
        return
    try:
        (config.BUILD_DIR / "OLD").mkdir(exist_ok=True)
        bdir.replace(config.BUILD_DIR / "OLD" / bdir.name)
    except OSError as exc:                                  # Windows : fichier ouvert → reste dans build/
        print(f"  ⚠ {bdir.name} non déplacé dans build/OLD ({exc})")


def _next_free_day() -> date:
    """Demain, ou le lendemain du dernier créneau déjà programmé par `auto` : deux runs ne partagent jamais un jour."""
    days = [date.today()]
    for p in _state_files():
        if d := json.loads(p.read_text(encoding="utf-8")).get("slot_date"):
            days.append(date.fromisoformat(d))
    return max(days) + timedelta(days=1)


def _auto_captions() -> None:
    """Reprend les sous-titres que le quota API avait bloqués (clé `captions_todo` de published.json)."""
    for p in _state_files():
        if json.loads(p.read_text(encoding="utf-8")).get("captions_todo"):
            sid = p.parent.name.split("_")[0]
            print(f"· reprise des sous-titres de {sid}")
            try:
                if cmd_captions(argparse.Namespace(id=sid)):
                    runlog.event(sid, "captions", False, "reprise en échec (voir auto_log.txt)")
                else:
                    _state_note(p.parent, captions_todo=False)
                    runlog.event(sid, "captions", True, "sous-titres envoyés")
            except (Exception, SystemExit) as exc:
                print(f"✗ sous-titres {sid} : {exc}")
                runlog.event(sid, "captions", False, exc)


def _auto_tiktok_send(s, bdir: Path, at: datetime) -> None:
    """Programme le Short sur TikTok (API Buffer) au même créneau que YouTube. Un échec (limite de 10 posts programmés,
    réseau…) ne bloque jamais YouTube : le créneau est noté et repris au run suivant tant qu'il est dans le futur."""
    if s.format != "short" or not config.env("BUFFER_API_KEY"):
        return
    try:
        result = tiktok_mod.send(s, bdir, at)
        print(f"  tiktok : {result}")
        _state_note(bdir, tiktok_todo=False)
        runlog.event(s.id, "tiktok", True, result)
    except (tiktok_mod.PublishError, OSError) as exc:
        print(f"  ⚠ tiktok non programmé ({exc}) : reprise au run suivant")
        runlog.event(s.id, "tiktok", False, f"{exc} (reprise au run suivant)")
        _state_note(bdir, tiktok_todo=at.isoformat())


def _auto_tiktok() -> None:
    """Reprend les envois TikTok en échec (clé `tiktok_todo` de published.json) ; abandonne si le créneau est passé."""
    for p in _state_files():
        todo = json.loads(p.read_text(encoding="utf-8")).get("tiktok_todo")
        if not todo:
            continue
        sid, at = p.parent.name.split("_")[0], datetime.fromisoformat(todo)
        if at <= datetime.now(at.tzinfo):
            print(f"· TikTok {sid} : créneau passé, abandon")
            runlog.event(sid, "tiktok", False, "créneau passé, abandon")
            _state_note(p.parent, tiktok_todo=False)
            continue
        print(f"· reprise de TikTok {sid}")
        s = schema.find_script(config.SCRIPTS_DIR, sid)
        _auto_tiktok_send(s, p.parent, at)
        _archive_build(s, p.parent)


def _linkedin(ids: list[str], dry: bool) -> int:
    """Programme les posts LinkedIn des semaines de linkedin/*.yaml (ou des semaines données) pas encore envoyés."""
    failed = 0
    for path in sorted(linkedin_mod.LINKEDIN_DIR.glob("*.yaml")):
        if ids and path.stem not in ids:
            continue
        try:
            results = linkedin_mod.send(path, dry=dry)
        except linkedin_mod.PublishError as exc:
            results = [("yaml", False, str(exc))]
        for name, ok, detail in results:
            print(f"  linkedin {path.stem} {name} : {'' if ok else '✗ '}{detail}")
            if not dry:
                runlog.event(path.stem, "linkedin", ok, f"{name} : {detail}")
            failed += not ok
    return 1 if failed else 0


def cmd_linkedin(args) -> int:
    return _linkedin(args.weeks, args.dry)


def cmd_auto(args) -> int:
    """`auto` journalisé : logs/auto-AAAA-MM.jsonl (historique, `python cli.py log`) et logs/dernier_run.txt (rapport du jour)."""
    if args.dry:
        return _auto_run(args)
    runlog.start()
    try:
        return _auto_run(args)
    except Exception as exc:                                      # plantage imprévu : tracé et signalé, puis relancé
        runlog.event("-", "crash", False, f"{type(exc).__name__}: {exc}")
        raise
    finally:
        runlog.finish()


def _auto_run(args) -> int:
    """Cycle SANS intervention (tâche planifiée quotidienne) : git pull, reprise des sous-titres bloqués, approbation des
    drafts qui passent `lint --publish`, build, publication YouTube programmée sur les créneaux habituels, archivage dans
    scripts/OLD, commit + push. Un script en erreur (lint, build, envoi) est sauté : les autres continuent. S'arrête au
    quota API ou à `--limit` publications : le run suivant reprend à la suite. `--dry` : plan seul."""
    platforms = [x.strip() for x in args.platforms.split(",") if x.strip()]
    if not args.dry and not args.no_git and _git("pull", "--rebase", "--autostash"):
        print("✗ git pull impossible : cycle arrêté")
        runlog.event("-", "git", False, "git pull impossible : cycle arrêté")
        return 1
    if not args.dry and config.env("BUFFER_API_KEY"):
        _linkedin([], False)
    if args.dry:
        scripts = schema.load_all(config.SCRIPTS_DIR)
        blocked = {i.script_id for i in lint.lint_all([s for s in scripts if s.status == "draft"], publish=True)
                   if i.level == "error" and "status !=" not in i.message}
        ready = [s for s in scripts if s.status == "approved" or (s.status == "draft" and s.id not in blocked)]
    else:
        cmd_approve(argparse.Namespace(ids=[], force=False))
        ready = [s for s in schema.load_all(config.SCRIPTS_DIR) if s.status == "approved"]
    todo = _lot_order([s for s in ready if not publish_mod.youtube_published(s.id, config.build_dir(s))])
    if not todo:
        print("· rien à publier")
        runlog.event("-", "auto", True, "rien à publier")
        return 0
    start = args.start or _next_free_day()
    done, failed = [], []
    if not args.dry:
        _auto_captions()
        _auto_tiktok()
    for n, s in enumerate(todo, 1):
        if len(done) >= args.limit or (args.dry and n > args.limit):
            print(f"\n· limite de {args.limit} par run : {', '.join(x.id for x in todo[n - 1:])} au run suivant")
            break
        slot = _publish_slot(n if args.dry else len(done) + 1, start)
        print(f"\n=== [{n}/{len(todo)}] {s.id} — {slot} ===")
        if args.dry:
            continue
        bdir = config.build_dir(s)
        quota = False
        try:
            if not (bdir / "out.mp4").exists():
                ns = argparse.Namespace(id=s.id, until="render", dry=False, proportional=False, force=False, no_bg=False,
                                        background=None, placeholder_mascots=False, no_preview=True, publish_slot=slot)
                if cmd_build(ns):
                    raise RuntimeError("build en échec")
            at = _slot_datetime(slot)
            publish_mod.check_publishable(s, platforms, True, at)
            if lint.has_errors(lint.lint_all([s], publish=True)):
                raise RuntimeError("lint --publish en erreur")
            results = publish_mod.publish(s, bdir, platforms, at=at)
            quota = any("quota" in r.lower() for r in results.values())
            for name, r in results.items():
                print(f"  {name} : {r}")
                runlog.event(s.id, name, not r.startswith("✗"), f"{r} — créneau {at:%d/%m %H:%M}")
            if any(r.startswith("✗") for r in results.values()):
                raise RuntimeError("envoi en échec")
            _state_note(bdir, slot_date=at.date().isoformat(),
                        captions_todo=any("cli.py captions" in r for r in results.values()))
            _auto_tiktok_send(s, bdir, at)
            (config.SCRIPTS_DIR / "OLD").mkdir(exist_ok=True)
            (config.SCRIPTS_DIR / f"{s.id}.yaml").replace(config.SCRIPTS_DIR / "OLD" / f"{s.id}.yaml")
            _archive_build(s, bdir)
            done.append(s.id)
        except (Exception, SystemExit) as exc:          # check_publishable quitte par SystemExit
            print(f"✗ {s.id} sauté : {exc}")
            runlog.event(s.id, "auto", False, f"sauté : {exc}")
            failed.append(s.id)
            quota = quota or "quota" in str(exc).lower()
        if quota:
            print("⚠ quota YouTube atteint : arrêt, reprise au run suivant (remise à zéro vers 9h, heure de Paris)")
            break
    if not args.dry and not args.no_git:
        _git("add", "-A", "scripts", "youtube_ids.yaml")
        if _git("diff", "--cached", "--quiet"):                # quelque chose à commiter
            _git("commit", "-m", f"auto: publié {' '.join(done)}" if done else "auto: mise à jour des scripts")
            if _git("push"):
                print("⚠ git push échoué : à pousser à la main")
                runlog.event("-", "git", False, "git push échoué : à pousser à la main")
    if not args.dry:
        print(f"\n{len(done)} publiée(s)" + (f" · sautée(s) : {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


def cmd_log(args) -> int:
    """Journal du cycle `auto` : dernier run, ou `--since N` jours ; `--errors` ne garde que les échecs."""
    events = [e for e in runlog.read(args.since) if not (args.errors and e["ok"])]
    if not events:
        print("· aucun événement")
        return 0
    run = None
    for e in events:
        if e["run"] != run:
            run = e["run"]
            print(f"\n=== run {run}")
        print(f"  {e['ts'][5:16].replace('T', ' ')} {'✓' if e['ok'] else '✗'} {e['script']:<10} {e['plat']:<9} {e['detail']}")
    return 0


def cmd_studio(args) -> int:
    scripts = schema.load_all(config.SCRIPTS_DIR)
    if not args.all:
        scripts = _lot_order([s for s in scripts if s.id in args.ids])
    if not scripts:
        print("✗ aucun script : donner des ids ou --all")
        return 1
    for n, sc in enumerate(scripts, 1):
        bdir = config.build_dir(sc)
        bdir.mkdir(parents=True, exist_ok=True)
        slot = _publish_slot(n, args.start) if (args.start or not args.all) else None
        print(f"✓ {publish_mod.studio_file(sc, bdir, publish_slot=slot)}")
    return 0


def cmd_thumbnail(args) -> int:
    config.RETRO = config.RETRO or args.retro
    scripts = schema.load_all(config.SCRIPTS_DIR)
    if not args.all:
        scripts = [s for s in scripts if s.id in args.ids]
    if not scripts:
        print("✗ aucun script : donner des ids ou --all")
        return 1
    for sc in scripts:
        print(f"✓ {thumbnail_mod.save(sc, config.build_dir(sc))}")
    return 0


def cmd_subs(args) -> int:
    script = schema.find_script(config.SCRIPTS_DIR, args.id)
    if args.langs is not None:
        langs = [x.strip() for x in args.langs.split(",") if x.strip()]
    else:
        langs = config.SUB_LANGS_LONG if script.format == "long" else config.SUB_LANGS_SHORT
    bdir = config.build_dir(script)
    if not langs:
        print(f"· {script.format} : aucune traduction par défaut (français seul). Forcer avec --langs ar,en,es,zh-Hans")
    paths, missing = subtitles.generate(bdir, langs, dry=args.dry, script=script)
    for p in paths:
        print(f"✓ {p}")
    if missing:
        print(f"· traductions manquantes : {', '.join(missing)} → dans Claude : « Utilise le skill llamakusi-sous-titres sur {script.id} », "
              f"puis relancer `python cli.py subs {script.id}` (demande : {subtitles.REQUEST_FILE})")
    print("  Studio → Sous-titres → Ajouter une langue → Importer un fichier → « Avec minutage ».")
    return 0


def cmd_publish(args) -> int:
    script = schema.find_script(config.SCRIPTS_DIR, args.id)
    platforms = [x.strip() for x in args.platforms.split(",") if x.strip()]
    bdir = config.build_dir(script)
    if not args.dry:
        publish_mod.check_publishable(script, platforms, args.confirm_public, args.at)
        if lint.has_errors(lint.lint_all([script], publish=True)):
            print(f"✗ lint --publish en erreur : corriger d'abord (python cli.py lint --publish {script.id})")
            return 1
    results = publish_mod.publish(script, bdir, platforms, dry=args.dry, force=args.force, at=args.at)
    for name, result in results.items():
        print(f"  {name} : {result}")
    if not args.dry:
        _archive_build(script, bdir)
    return 1 if any(r.startswith("✗") for r in results.values()) else 0


def cmd_captions(args) -> int:
    """Envoie les pistes .srt d'une vidéo déjà publiée sur YouTube (reprise après quota, ou vidéos publiées avant l'envoi automatique)."""
    script = schema.find_script(config.SCRIPTS_DIR, args.id)
    try:
        lines = publish_mod.youtube_captions(script, config.build_dir(script))
    except publish_mod.PublishError as e:
        print(f"✗ {e}")
        return 1
    for line in lines:
        print(f"  {line}")
    return 1 if any("non envoy" in x or "non généré" in x for x in lines) else 0


def cmd_tiktok(args) -> int:
    """Programme un Short sur TikTok via l'API Buffer (étape de test, hors `auto`). `--schema` : schéma réel de createPost."""
    try:
        if args.schema:
            print("\n".join(tiktok_mod.schema_tree()))
            return 0
        if not args.id:
            raise tiktok_mod.PublishError("id de Short obligatoire (python cli.py tiktok short-03 --at \"JJ/MM HH:MM\")")
        script = schema.find_script(config.SCRIPTS_DIR, args.id)
        bdir = config.build_dir(script)
        if script.format != "short":
            raise tiktok_mod.PublishError("TikTok : Shorts seulement")
        if not (bdir / "out.mp4").exists():
            raise tiktok_mod.PublishError(f"build/{script.id}/out.mp4 absent : python cli.py build {script.id}")
        if args.at is None or args.at <= datetime.now(args.at.tzinfo):
            raise tiktok_mod.PublishError("--at obligatoire et dans le futur (« JJ/MM HH:MM », heure de Paris)")
        print(f"  tiktok : {tiktok_mod.send(script, bdir, args.at, args.dry, args.force)}")
        if not args.dry:
            _archive_build(script, bdir)
    except (tiktok_mod.PublishError, OSError) as e:
        print(f"✗ {e}")
        return 1
    return 0


def cmd_comment(args) -> int:
    """1er commentaire (registre Supabase) : sans option, état sans appel YouTube ; `--post` poste les vidéos échues ;
    `--sync` aligne le registre sur YouTube. `--quiet` (tâche planifiée) : n'écrit rien quand il n'y a rien à faire."""
    try:
        lines = publish_mod.youtube_sync() if args.sync else publish_mod.youtube_comments(args.ids or None, args.post, args.limit)
        err = None
    except publish_mod.PublishError as e:
        lines, err = [f"✗ {e}"], 1
    if args.quiet and not lines:
        return 0
    if args.quiet:
        print(f"===== {datetime.now(ZoneInfo('Europe/Paris')):%d/%m/%Y %H:%M:%S}")
    for line in lines or ["rien d'échu (aucun appel YouTube)"]:
        print(f"  {line}")
    return err or (1 if any("✗" in x for x in lines) else 0)


def cmd_pack(args) -> int:
    """Envoi MANUEL (YouTube Studio) : écrit build/<id>/studio.txt (titre, description + chapitres, tags) et liste les fichiers."""
    script = schema.find_script(config.SCRIPTS_DIR, args.id)
    bdir = config.build_dir(script)
    t = publish_mod.texts(script, bdir, "youtube")
    bdir.mkdir(parents=True, exist_ok=True)
    publish_mod.studio_file(script, bdir)                       # même fichier que `build` / `studio` (titre, description, tags)
    thumb = thumbnail_mod.thumbnail_path(bdir)
    if script.format == "long" and not thumb.exists():
        thumb = thumbnail_mod.save(script, bdir)
    print(f"Titre : {t['title']}\n\n{t['text']}\n")
    for label, path in (("Vidéo", bdir / "out.mp4"), ("Miniature", thumb if script.format == "long" else None),
                        ("Textes", bdir / "studio.txt")):
        if path:
            print(f"  {label:<9}: {path}{'' if path.exists() else '  ✗ ABSENT (python cli.py build ' + script.id + ')'}")
    if script.format == "short":
        print("  (Short : pas de miniature personnalisée dans Studio ; choisir l'image de couverture dans la vidéo)")
    return 0


def cmd_publish_auth(args) -> int:
    publish_mod.youtube_authorize()
    return 0


def cmd_list(args) -> int:
    scripts = schema.load_all(config.SCRIPTS_DIR)
    print(f"{'id':<10} {'statut':<9} {'pilier':<6} {'hook':<14} {'~durée':>7}  {'claims ok':<9} build")
    for sc in scripts:
        secs = lint.estimate_seconds(sc)
        ok = sum(1 for c in sc.claims if c.source_guide)
        bd = config.build_dir(sc)
        out = bd / "out.mp4"
        built = "out.mp4 ✓" if out.exists() else ("dry seulement" if (bd / "out.dry.mp4").exists() else "-")
        print(f"{sc.id:<10} {sc.status:<9} {sc.pillar:<6} {(sc.hook_formula or '-'):<14} "
              f"{secs:>6.0f}s  {ok}/{len(sc.claims):<7} {built:<14} {sc.title[:40]}")
    return 0


TEMPLATE = """# Script {id} — à compléter puis : python cli.py lint {id}
id: {id}
format: short
status: draft            # draft → approved (après VOTRE relecture, GATE 1)
pillar: {pillar}         # A produit TEF · B actu · C méthode (en pause) · D civique · E FLE · F comparatif · G quiz CO/CE (cli.py quiz)
product: {product}       # tef_irn | examen_civique | both | fle_bridge
hook_formula: {formula}  # stakes | contrarian | curiosity_gap | in_medias_res | direct_promise
accent: {accent}         # indigo (TEF) | blue (civique) | gold
title: "TITRE DE TRAVAIL"
cta_overlay: Lien en bio # texte discret, JAMAIS parlé
blocks:
  - id: hook             # 0-1,5 s : démarre en plein milieu, sans « salut »
    voice: "À REMPLACER"
    mascot: perplexe
    # overlay: "2026"    # gros badge doré (facultatif)
    # card: {{kind: question, data: {{question_id: null, question: "…", choices: ["…", "…", "…", "…"], correct: "C", draft: true}}}}
  - id: build            # une seule idée, zéro remplissage
    voice: "À REMPLACER"
    mascot: reflechit
    # card_from: hook      # réutilise la carte du hook
  - id: payoff           # la réponse, nette
    voice: "À REMPLACER"
    mascot: victorieux
    # card_from: hook
    # card_state: revealed # allume la bonne réponse
  - id: loop             # BOUCLE : phrase SUSPENDUE (finit par … : —) qui se raccorde au hook
    voice: "À REMPLACER…"
    mascot: heureux
    card_from: hook      # obligatoire : même carte que le hook
    # card_state: initial  # OBLIGATOIRE si la carte est progressive (terms, text_annotated)
claims:                  # chaque affirmation factuelle, avec sa source à vérifier
  - text: "AFFIRMATION À SOURCER"
    source_hint: "service-public.fr …"
"""


def cmd_new(args) -> int:
    path = config.SCRIPTS_DIR / f"{args.id}.yaml"
    if path.exists():
        print(f"✗ {path.name} existe déjà")
        return 1
    accent = {"A": "indigo", "C": "indigo", "D": "blue", "G": "indigo"}.get(args.pillar, "gold")
    product = args.product or {"A": "tef_irn", "C": "tef_irn", "D": "examen_civique", "E": "fle_bridge",
                               "G": "tef_irn"}.get(args.pillar, "both")
    path.write_text(TEMPLATE.format(id=args.id, pillar=args.pillar, product=product,
                                    formula=args.formula, accent=accent), encoding="utf-8")
    print(f"✓ {path} — remplir les « À REMPLACER », puis : python cli.py lint {args.id}")
    return 0


def cmd_preview(args) -> int:
    from PIL import Image
    bdir = config.build_dir(schema.find_script(config.SCRIPTS_DIR, args.id))
    tl = json.loads((bdir / "timeline.json").read_text())
    video = bdir / ("out.dry.mp4" if (bdir / "out.dry.mp4").exists() and not (bdir / "out.mp4").exists() else "out.mp4")
    frames = []
    vertical = tl["size"][1] > tl["size"][0]
    cell = (360, 640) if vertical else (640, 360)
    for b in tl["blocks"]:
        t = min(tl["duration"] - 0.1, b["start"] + (b["end"] - b["start"]) * 0.6)
        png = bdir / f"prev_{b['id']}.png"
        audio.run(["ffmpeg", "-y", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", str(png)])
        frames.append(Image.open(png).convert("RGB").resize(cell))
    cols = len(frames) if vertical else min(3, len(frames))              # long : grille de 3 colonnes
    rows = -(-len(frames) // cols)
    sheet = Image.new("RGB", (cell[0] * cols, cell[1] * rows))
    for i, f in enumerate(frames):
        sheet.paste(f, (cell[0] * (i % cols), cell[1] * (i // cols)))
    dst = bdir / "preview.jpg"
    sheet.save(dst, quality=88)
    print(f"✓ {dst}")
    return 0


def main() -> int:
    # Console Windows (cp1252, tâche planifiée/redirection) : évite UnicodeEncodeError sur ✓/✗
    for st in (sys.stdout, sys.stderr):
        st.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch-assets").set_defaults(fn=cmd_fetch_assets)

    p = sub.add_parser("lint")
    p.add_argument("ids", nargs="*")
    p.add_argument("--publish", action="store_true", help="règles de publication (claims reprises d'un guide publié, status approved)")
    p.add_argument("--quiet", action="store_true", help="masque les rappels")
    p.set_defaults(fn=cmd_lint)

    p = sub.add_parser("approve", help="GATE 1 : approuve les scripts draft sans erreur lint --publish restante "
                                       "(ids explicites + --force pour outrepasser)")
    p.add_argument("ids", nargs="*")
    p.add_argument("--force", action="store_true",
                   help="approuve même avec des erreurs restantes (claims non sourcées, etc.) — "
                        "à réserver à une relecture manuelle réelle")
    p.set_defaults(fn=cmd_approve)

    p = sub.add_parser("fetch-question")
    p.add_argument("search")
    p.add_argument("--limit", type=int, default=10)
    p.set_defaults(fn=cmd_fetch_question)

    p = sub.add_parser("build")
    p.add_argument("id")
    p.add_argument("--until", choices=STAGES, default="render")
    p.add_argument("--dry", action="store_true", help="aucun appel API : voix muette + timings estimés")
    p.add_argument("--proportional", action="store_true", help="TTS réel mais timings estimés (sans ASR)")
    p.add_argument("--force", action="store_true", help="ignore le cache TTS/ASR")
    p.add_argument("--no-bg", action="store_true", help="fond noir uni (rendu plus rapide, pour tester)")
    p.add_argument("--background", help="vidéo de fond personnalisée (assets/backgrounds/<nom> ou chemin) ; "
                                        "répétée avant/arrière si trop courte. Prioritaire sur `background:` du script")
    p.add_argument("--retro", action="store_true", help="fond ville pixel art + mascotte animée sur la musique (Short ; voir retro/README.md)")
    p.add_argument("--placeholder-mascots", action="store_true", help="silhouettes de test si assets absents")
    p.add_argument("--no-preview", action="store_true", help="ne génère pas l'image d'aperçu avec l'interface des réseaux")
    p.set_defaults(fn=cmd_build)


    p = sub.add_parser("auto", help="cycle sans intervention : pull, approbation par lint, build, publication YouTube programmée (+ TikTok via Buffer si BUFFER_API_KEY), archivage, push")
    p.add_argument("--dry", action="store_true", help="plan seul : aucun git, build, publication ni écriture")
    p.add_argument("--start", type=_parse_start, help="date de la 1re publication (défaut : lendemain du dernier créneau programmé, au plus tôt demain)")
    p.add_argument("--limit", type=int, default=4, help="publications max par run (≈2 100 unités de quota chacune, 10 000/jour) ; défaut 4")
    p.add_argument("--platforms", default="youtube", help="défaut : youtube")
    p.add_argument("--no-git", action="store_true", help="ni pull, ni commit, ni push")
    p.set_defaults(fn=cmd_auto)

    p = sub.add_parser("log", help="journal du cycle auto : dernier run (--since N jours, --errors)")
    p.add_argument("--since", type=int, metavar="JOURS", help="les N derniers jours au lieu du dernier run")
    p.add_argument("--errors", action="store_true", help="seulement les échecs")
    p.set_defaults(fn=cmd_log)

    p = sub.add_parser("week", help="génère TOUTES les vidéos du lot (scripts `approved` sans out.mp4, ou ids donnés)")
    p.add_argument("ids", nargs="*")
    p.add_argument("--dry", action="store_true", help="aucun appel API : voix muette, timings estimés")
    p.add_argument("--force", action="store_true", help="regénère aussi les vidéos déjà faites (TTS/ASR payants)")
    p.add_argument("--start", type=_parse_start, help="date de la 1re publication (JJ/MM, JJ/MM/AAAA ou AAAA-MM-JJ) : les vidéos suivantes = un jour de plus chacune. Défaut : demain")
    p.set_defaults(fn=cmd_week)

    p = sub.add_parser("studio", help="build/<id>/studio.txt : titre, description, tags à copier dans YouTube Studio")
    p.add_argument("ids", nargs="*")
    p.add_argument("--all", action="store_true")
    p.add_argument("--start", type=_parse_start, help="date de la 1re publication (JJ/MM, JJ/MM/AAAA ou AAAA-MM-JJ) : les vidéos suivantes = un jour de plus chacune. Défaut : demain avec des ids ; avec --all seul, aucune date")
    p.set_defaults(fn=cmd_studio)

    p = sub.add_parser("thumbnail", help="miniature build/<id>/thumbnail.jpg (sans rendu vidéo ni API)")
    p.add_argument("ids", nargs="*")
    p.add_argument("--all", action="store_true")
    p.add_argument("--retro", action="store_true", help="fond ville pixel art (comme la vidéo --retro)")
    p.set_defaults(fn=cmd_thumbnail)

    p = sub.add_parser("subs")
    p.add_argument("id")
    p.add_argument("--langs", help="ex. ar,en,es,zh-Hans (défaut : long = SUB_LANGS_LONG, short = aucune)")
    p.add_argument("--dry", action="store_true", help="traduction factice « [ar] texte », aucun fichier de demande")
    p.set_defaults(fn=cmd_subs)

    p = sub.add_parser("publish")
    p.add_argument("id")
    p.add_argument("--platforms", default="youtube,facebook,instagram",
                   help="youtube,facebook,instagram (défaut : les trois ; instagram = Shorts seulement)")
    p.add_argument("--confirm-public", action="store_true",
                   help="obligatoire (hors --dry) : la publication est PUBLIQUE et immédiate, sans brouillon")
    p.add_argument("--at", type=_parse_at, help="YouTube (obligatoire hors --dry) : mise en ligne programmée, « JJ/MM HH:MM » heure de Paris")
    p.add_argument("--dry", action="store_true", help="affiche les textes par plateforme, aucun appel réseau")
    p.add_argument("--force", action="store_true", help="republie même si déjà envoyé (crée un doublon)")
    p.set_defaults(fn=cmd_publish)

    p = sub.add_parser("tiktok", help="programme un Short sur TikTok via l'API Buffer (test) ; --schema : schéma de l'API")
    p.add_argument("id", nargs="?")
    p.add_argument("--at", type=_parse_at, help="mise en ligne programmée, « JJ/MM HH:MM » heure de Paris")
    p.add_argument("--dry", action="store_true", help="affiche le corps de la requête, aucun appel réseau")
    p.add_argument("--force", action="store_true", help="reprogramme même si déjà envoyé (crée un doublon)")
    p.add_argument("--schema", action="store_true", help="affiche le schéma réel de createPost (introspection Buffer)")
    p.set_defaults(fn=cmd_tiktok)

    p = sub.add_parser("linkedin", help="programme article + carrousel LinkedIn (linkedin/<semaine>.yaml) sur la page, via Buffer")
    p.add_argument("weeks", nargs="*", help="ex. 2026-S52 (défaut : toutes)")
    p.add_argument("--dry", action="store_true", help="génère le PDF et affiche les dates, aucun appel réseau")
    p.set_defaults(fn=cmd_linkedin)

    p = sub.add_parser("captions", help="envoie les pistes .srt d'une vidéo déjà publiée (API YouTube)")
    p.add_argument("id")
    p.set_defaults(fn=cmd_captions)

    p = sub.add_parser("comment", help="1er commentaire (registre Supabase : état sans option ; --post pour poster les vidéos échues ; --sync)")
    p.add_argument("ids", nargs="*", help="ids de scripts (défaut : tout youtube_ids.yaml)")
    p.add_argument("--post", action="store_true", help="poste les commentaires manquants (50 unités de quota chacun)")
    p.add_argument("--limit", type=int, help="nombre maximum de commentaires postés")
    p.add_argument("--sync", action="store_true", help="aligne le registre sur YouTube (ids de youtube_ids.yaml, créneaux, commentaires déjà présents)")
    p.add_argument("--quiet", action="store_true", help="tâche planifiée : n'écrit que s'il y a quelque chose à rapporter")
    p.set_defaults(fn=cmd_comment)

    p = sub.add_parser("pack", help="prépare l'envoi MANUEL dans YouTube Studio (titre, description, chapitres, fichiers)")
    p.add_argument("id")
    p.set_defaults(fn=cmd_pack)

    p = sub.add_parser("publish-auth")
    p.add_argument("platform", choices=["youtube"])
    p.set_defaults(fn=cmd_publish_auth)

    sub.add_parser("list").set_defaults(fn=cmd_list)

    p = sub.add_parser("new")
    p.add_argument("id")
    p.add_argument("--pillar", choices=list("ABCDEFG"), required=True)
    p.add_argument("--product", choices=["tef_irn", "examen_civique", "both", "fle_bridge"])
    p.add_argument("--formula", default="stakes",
                   choices=["stakes", "contrarian", "curiosity_gap", "in_medias_res", "direct_promise"])
    p.set_defaults(fn=cmd_new)

    p = sub.add_parser("quiz", help="Short Quiz (pilier G) : 1 question CO/CE de la base → scripts/<id>.yaml (draft)")
    p.add_argument("kind", choices=["co", "ce"])
    p.add_argument("question_id", help="uuid de co_scenario_questions / ce_scenario_questions")
    p.add_argument("--id", help="id du script (défaut : prochain short-NN libre)")
    p.set_defaults(fn=cmd_quiz)

    p = sub.add_parser("preview")
    p.add_argument("id")
    p.set_defaults(fn=cmd_preview)

    args = ap.parse_args()
    try:
        return args.fn(args)
    except (FileNotFoundError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"✗ {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
