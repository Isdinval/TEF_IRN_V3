"""Publication DIRECTE (publique, sans brouillon) : YouTube, Facebook (Page) et Instagram (Reels).

Entrée : build/<id>/out.mp4 (+ chapters.txt / thumbnail.png pour YouTube, formats longs).
Sortie : build/<id>/published.json (plateforme → lien) — évite les doublons ; `--force` pour republier.
Seulement `requests` : OAuth YouTube par boucle locale, jetons Meta fournis dans .env (voir .env.example).
"""
from __future__ import annotations

import json
import re
import secrets
import time
import webbrowser
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse
from zoneinfo import ZoneInfo

import requests
import yaml

from . import config, schema, subtitles
from . import video_registry as registry
from .schema import VideoScript
from .thumbnail import STYLE_NAMES, thumbnail_path, tiktok_cover_path, variant_count

PLATFORMS = ("youtube", "facebook", "instagram")
SITE = "https://llamakusi.com"
# Défauts par produit (surchargés par `publish.hashtags` / `publish.description` du script). Hashtags sans accent ni espace.
# Jamais de promesse « gratuit » : certaines briques sont réservées aux abonnés.
DEFAULT_HASHTAGS = {
    "tef_irn": ["LlamaKusi", "TEFIRN", "TEF", "Naturalisation"],
    "examen_civique": ["LlamaKusi", "ExamenCivique", "CSP", "CarteDeResident", "Naturalisation"],
    "both": ["LlamaKusi", "TEFIRN", "ExamenCivique", "Naturalisation"],
    "fle_bridge": ["LlamaKusi", "FLE", "Prefecture", "Naturalisation"],
}
DEFAULT_PITCH = {
    "tef_irn": "Prépare le TEF IRN avec LlamaKusi : exercices et coach d'expression écrite et orale.",
    "examen_civique": "Prépare l'examen civique (CSP, carte de résident, naturalisation) avec LlamaKusi.",
    "both": "Prépare le TEF IRN et l'examen civique avec LlamaKusi.",
    "fle_bridge": "Comprends le français administratif et prépare ta démarche avec LlamaKusi.",
}
# Tags YouTube par produit (≠ hashtags) : variantes d'orthographe et requêtes proches. 8 maximum au total.
DEFAULT_TAGS = {
    "tef_irn": ["TEF IRN", "TEF-IRN", "TCF IRN", "test de français naturalisation", "préparation TEF IRN"],
    "examen_civique": ["examen civique", "examen civique 2026", "carte de résident", "carte de séjour pluriannuelle", "naturalisation française"],
    "both": ["TEF IRN", "examen civique", "naturalisation française", "carte de résident"],
    "fle_bridge": ["français administratif", "préfecture", "naturalisation française", "FLE"],
}
SITE_PATHS = {   # (accueil, dossier des guides) : sitemap.ts → /tef-irn/guides/<slug> et /examen-civique/guides/<slug>
    "tef_irn": ("/tef-irn", "/tef-irn/guides"), "examen_civique": ("/examen-civique", "/examen-civique/guides"),
    "both": ("/tef-irn", "/tef-irn/guides"), "fle_bridge": ("/tef-irn", "/tef-irn/guides"),
}
# Playlists de la chaîne (clé → titre, description) : à créer dans YouTube Studio ; `studio.txt` indique laquelle choisir.
PLAYLISTS = {
    "start": ("Commencer ici : naturalisation, TEF IRN, examen civique",
              "Tu débutes ? Les bases pour comprendre le TEF IRN, le TCF IRN et l'examen civique, et savoir par où commencer.\n→ https://llamakusi.com/tef-irn"),
    "tef": ("TEF IRN : réussir l'expression écrite et orale",
            "Méthodes et exemples pour préparer le TEF IRN (niveaux A2, B1, B2) : expression écrite, expression orale, pièges à éviter.\n→ https://llamakusi.com/tef-irn"),
    "civique": ("Examen civique : questions et pièges",
                "Questions types, pièges et repères pour préparer l'examen civique (carte de séjour, carte de résident, naturalisation).\n→ https://llamakusi.com/examen-civique"),
    "regles": ("Naturalisation et titre de séjour : les règles 2026",
               "Niveau de français, démarches, délais : ce qui change en 2026, expliqué simplement.\n→ https://llamakusi.com/tef-irn"),
    "prefecture": ("Français de la préfecture : vocabulaire et courriers",
                   "Les mots et les courriers de l'administration expliqués simplement (récépissé, convocation, justificatifs…).\n→ https://llamakusi.com/tef-irn"),
}
_PLAYLIST_BY_PILLAR = {"C": "tef", "D": "civique", "B": "regles", "E": "prefecture", "F": "start", "G": "tef"}
_PLAYLIST_PILLAR_A = {"tef_irn": "tef", "examen_civique": "civique", "both": "start", "fle_bridge": "prefecture"}
COMMENT_LINE = "Une question ? Pose-la en commentaire, on te répond."
TIKTOK_CTA = "Guide complet : lien dans la bio (llamakusi.com)"      # un lien en légende TikTok n'est pas cliquable
GRAPH_VERSION = config.env("GRAPH_VERSION", "v25.0")
GRAPH = f"https://graph.facebook.com/{GRAPH_VERSION}"
GRAPH_VIDEO = f"https://graph-video.facebook.com/{GRAPH_VERSION}"
YT_UPLOAD = "https://www.googleapis.com/upload/youtube/v3"
YT_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
YT_TOKEN = "https://oauth2.googleapis.com/token"
YT_TOKEN_FILE = config.ROOT / ".youtube_token.json"      # ignoré par git
YT_API = "https://www.googleapis.com/youtube/v3"
YT_SCOPE = ("https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube "
            "https://www.googleapis.com/auth/youtube.force-ssl")   # `youtube` : playlists ; `force-ssl` : sous-titres (captions.*)


class PublishError(RuntimeError):
    pass


def _http(method: str, url: str, **kw) -> requests.Response:
    r = requests.request(method, url, timeout=kw.pop("timeout", (10, 600)), **kw)
    if not r.ok:
        raise PublishError(f"{method} {url.split('?')[0]} → HTTP {r.status_code} : {r.text[:300]}")
    return r


def _meta_token(platform: str) -> str:
    own = config.env("INSTAGRAM_TOKEN") if platform == "instagram" else ""
    return own or config.env("FACEBOOK_PAGE_TOKEN")


def _missing(platform: str) -> list[str]:
    """Réglages absents pour une plateforme (noms des variables .env)."""
    if platform == "youtube":
        miss = [k for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET") if not config.env(k)]
        return miss + ([] if YT_TOKEN_FILE.exists() else ["autorisation (python cli.py publish-auth youtube)"])
    id_var = "FACEBOOK_PAGE_ID" if platform == "facebook" else "INSTAGRAM_USER_ID"
    return [v for v, ok in ((id_var, config.env(id_var)), ("FACEBOOK_PAGE_TOKEN", _meta_token(platform))) if not ok]


def links(script: VideoScript) -> dict[str, str]:
    """Liens CTA propres (sans paramètres) : `guide` (lien profond : publish.guide, sinon source_guide de la 1re claim) et `home`."""
    home, guides = SITE_PATHS[script.product]
    slug = script.publish.guide or next((c.source_guide for c in script.claims if c.source_guide), None)
    out = {"home": SITE + home}
    if script.quiz:      # Quiz : lien profond vers le MÊME sujet sur le site (continuité : Q1 dans la vidéo, Q2-Q5 sur le site)
        page = "comprehension-orale" if script.quiz.kind == "co" else "comprehension-ecrite"
        out["guide"] = f"{SITE}/tef-irn/{page}/{script.quiz.scenario_id}"
    elif slug:
        out["guide"] = f"{SITE}{guides}/{slug}"
    return out


def hashtags(script: VideoScript, platform: str) -> list[str]:
    """3 hashtags maximum sur YouTube (les premiers sont affichés au-dessus du titre) ; Short : le dernier est #Shorts."""
    tags = list(script.publish.hashtags or DEFAULT_HASHTAGS[script.product])
    if platform != "youtube":
        return tags
    return tags[:2] + ["Shorts"] if script.format == "short" else tags[:3]


def seo_tags(script: VideoScript) -> list[str]:
    raw = [script.publish.keyword or "", *(script.publish.tags or DEFAULT_TAGS[script.product])]
    seen, out = set(), []
    for t in raw:
        if t.strip() and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t.strip())
    return out[:8]


def _youtube_text(script: VideoScript, bdir: Path) -> str:
    """Ligne 1 = réponse (mot-clé), ligne 2 = lien profond (visibles avant « Voir plus »), puis corps, chapitres, liens, hashtags."""
    info, lk = script.publish, links(script)
    parts = [f"{info.answer or script.title}\n→ {lk.get('guide', lk['home'])}"]
    parts.append(info.description or DEFAULT_PITCH[script.product])
    if script.format == "long":
        chapters = bdir / "chapters.txt"
        if chapters.exists():
            parts.append("CHAPITRES\n" + chapters.read_text(encoding="utf-8").strip())
        parts.append(COMMENT_LINE)
        parts.append(f"S'ENTRAÎNER SUR LLAMAKUSI\n{lk['home']}")
        parts.append(f"LlamaKusi — {DEFAULT_PITCH[script.product]}")
    if script.format == "short":
        parts.append(COMMENT_LINE)
    parts.append(" ".join("#" + t for t in hashtags(script, "youtube")))
    return "\n\n".join(parts).strip()


def texts(script: VideoScript, bdir: Path, platform: str) -> dict[str, str]:
    """Titre + texte de publication d'une plateforme. YouTube : description SEO/GEO (voir `_youtube_text`) ; autres : titre + pitch + hashtags."""
    if platform == "youtube":
        return {"title": script.title[:100], "text": _youtube_text(script, bdir), "tags": seo_tags(script)}
    info = script.publish
    tags = hashtags(script, platform)
    body = info.description or f"{script.title}\n\n{DEFAULT_PITCH[script.product]}\n{SITE}"
    return {"title": script.title[:100], "text": f"{body}\n\n{' '.join('#' + t for t in tags)}".strip(), "tags": tags}


def _social_parts(script: VideoScript) -> tuple[str, list[str]]:
    """Légende TikTok/Instagram d'un Short en deux champs : description (réponse en une phrase en tête, la recherche
    TikTok indexe le texte, + renvoi vers la bio) et hashtags (5 max)."""
    info = script.publish
    return f"{info.answer or script.title}\n\n{TIKTOK_CTA}", (info.hashtags or DEFAULT_HASHTAGS[script.product])[:5]


def tiktok_caption(script: VideoScript) -> str:
    """Légende complète (description + hashtags) à coller en un bloc."""
    desc, tags = _social_parts(script)
    return f"{desc}\n{' '.join('#' + t for t in tags)}"


def _social_section(script: VideoScript, bdir: Path, name: str, date_line: str, settings: str) -> str:
    """Shorts uniquement : section TikTok ou Instagram (même texte, même renvoi vers la bio) = description, hashtags, date."""
    if script.format != "short":
        return ""
    desc, tags = _social_parts(script)
    return (f"\n=== {name} ===\n\nDESCRIPTION ({len(tiktok_caption(script))} caractères avec les hashtags)\n{desc}\n\n"
            f"HASHTAGS ({len(tags)}/5)\n{' '.join('#' + t for t in tags)}\n\n"
            f"DATE DE PROGRAMMATION\n{date_line}\n\nRéglages : {settings}\n")


def playlist_key(script: VideoScript) -> str:
    key = script.publish.playlist or (_PLAYLIST_PILLAR_A[script.product] if script.pillar == "A" else _PLAYLIST_BY_PILLAR[script.pillar])
    if key not in PLAYLISTS:
        raise ValueError(f"{script.id} : playlist « {key} » inconnue ({', '.join(PLAYLISTS)})")
    return key


def _youtube_ids() -> dict[str, str]:
    """Correspondance id de script -> id YouTube (`youtube_ids.yaml`, à la racine de la pipeline)."""
    path = config.ROOT / "youtube_ids.yaml"
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}


def _record_youtube_id(script: VideoScript, video_id: str) -> None:
    """Après un envoi API : note l'id YouTube dans `youtube_ids.yaml` (une ligne ajoutée, commentaires conservés)."""
    path = config.ROOT / "youtube_ids.yaml"
    if script.id in _youtube_ids():
        return
    with path.open("a", encoding="utf-8") as f:
        f.write(f"{script.id}: {video_id}      # {script.title}\n")


def _youtube_url(script_id: str) -> str:
    ids = _youtube_ids()
    return f"https://youtu.be/{ids[script_id]}" if script_id in ids else "URL : à renseigner après publication"


def _related_section(script: VideoScript) -> str:
    """Short → long (ou Short, à défaut de long pertinent) à lier ; long → Shorts qui pointent vers lui (réglage manuel :
    Studio > Contenu > Short > Détails)."""
    if script.format == "short":
        if not script.publish.related:
            return "VIDÉO ASSOCIÉE\naucune (pas de vidéo liée)"
        if script.publish.related == script.id:
            raise ValueError(f"{script.id} : related ne peut pas pointer vers lui-même")
        target = schema.find_script(config.SCRIPTS_DIR, script.publish.related)
        kind = "long" if target.format == "long" else "Short"
        return (f"VIDÉO ASSOCIÉE (Studio > Contenu > ce Short > Détails)\n{target.id} ({kind}) — « {target.title} »\n"
                f"{_youtube_url(target.id)}")
    shorts = [s for d in (config.SCRIPTS_DIR, config.SCRIPTS_DIR / "OLD") for s in schema.load_all(d) if s.publish.related == script.id]
    lines = "\n".join(f"{s.id} — « {s.title} »" for s in shorts) or "aucun"
    return f"SHORTS LIÉS (leur « Vidéo associée » = cette vidéo)\n{lines}"


SUB_TRACK_NAMES = {"fr": "Français", "ar": "العربية", "en": "English", "es": "Español", "zh-Hans": "中文（简体）", "uk": "Українська"}


def sub_langs(script: VideoScript) -> list[str]:
    """Pistes de sous-titres .srt : le français (toujours ; YouTube indexe cette piste) + les langues de la config."""
    extra = config.SUB_LANGS_LONG if script.format == "long" else config.SUB_LANGS_SHORT
    return ["fr", *[x for x in extra if x != "fr"]]


def _subs_section(script: VideoScript, bdir: Path) -> str:
    langs = sub_langs(script)
    lines = "\n".join(f"{lang} — " + (f"subs.{lang}.srt" if (bdir / f"subs.{lang}.srt").exists() else f"à générer (python cli.py subs {script.id})")
                      for lang in langs)
    return (f"SOUS-TITRES ({len(langs)} pistes .srt, envoyées par `publish` ; sinon `python cli.py captions {script.id}`, "
            f"ou Studio > Sous-titres > Ajouter une langue > Importer un fichier > Avec minutage)\n{lines}\n\n")


def _ab_section(script: VideoScript, bdir: Path) -> str:
    """Long : test A/B (Studio > Détails > A/B Testing). 3 combinaisons titre + miniature si `title_variants`, sinon miniature seule."""
    if script.format != "long":
        return ""
    titles = [script.title, *script.publish.title_variants] if len(script.publish.title_variants) == 2 else [script.title] * 3
    mode = "Titre et miniature" if titles[1] != titles[0] else "Miniature seule (titre A)"
    lines = [f"{'ABC'[v]} · {titles[v] if mode.startswith('Titre') else '(titre A)'} · {thumbnail_path(bdir, v).name} "
             f"(style {STYLE_NAMES[v]})" for v in range(3)]
    return (f"TEST A/B — choisir « {mode} » (YouTube Studio > Détails > A/B Testing ; ne plus rien changer pendant le test)\n"
            + "\n".join(lines) + "\n\n")


def studio_file(script: VideoScript, bdir: Path, publish_slot: str | None = None) -> Path:
    """build/<id>/studio.txt, en 3 sections dans l'ordre de saisie des plateformes. YOUTUBE : titre, hashtags, description,
    playlist, date, vidéo associée, (test A/B des longs), tags, commentaire à épingler. TIKTOK puis INSTAGRAM (Shorts) :
    description, hashtags, date. `publish_slot` est calculé par l'appelant (position dans le lot ; `--start` fixe le 1er jour) —
    absent (None) hors génération de lot (`build` seul, `pack`, `studio --all`)."""
    t = texts(script, bdir, "youtube")
    files = [f.name for f in (bdir / "out.mp4", *(thumbnail_path(bdir, v) for v in range(variant_count(script))), tiktok_cover_path(bdir)) if f.exists()]
    short_title = "" if len(t["title"]) <= 60 else " — > 60 : tronqué sur mobile"
    date_line = publish_slot or "à définir (hors génération de lot via `cli.py week`)"
    tags_yt = hashtags(script, "youtube")
    out = bdir / "studio.txt"
    out.write_text(f"FICHIERS\n{' · '.join(files)}\n\n=== YOUTUBE ===\n\n"
                   f"TITRE ({len(t['title'])}/100{short_title} ; c'est lui qui porte le mot-clé : dans les 40 premiers caractères)\n{t['title']}\n\n"
                   f"HASHTAGS ({len(tags_yt)}/3 — déjà en dernière ligne de la description ; Studio n'a pas de champ à part, "
                   f"les 3 premiers s'affichent au-dessus du titre)\n{' '.join('#' + h for h in tags_yt)}\n\n"
                   f"DESCRIPTION ({len(t['text'].split())} mots)\n{t['text']}\n\n"
                   f"PLAYLIST (Studio > Contenu > Playlists)\n{PLAYLISTS[playlist_key(script)][0]}\n\n"
                   f"DATE DE PROGRAMMATION\n{date_line}\n\n"
                   f"{_related_section(script)}\n\n"
                   f"{_ab_section(script, bdir)}"
                   f"{_subs_section(script, bdir)}"
                   f"TAGS ({len(t['tags'])}/8, séparés par des virgules ; variantes d'orthographe seulement, impact minime sur la visibilité)\n{', '.join(t['tags'])}\n\n"
                   f"1ER COMMENTAIRE (posté par `python cli.py comment`)\n{script.publish.first_comment or '(à écrire : publish.first_comment)'}\n"
                   + _social_section(script, bdir, "TIKTOK", date_line,
                                     f"couverture = {tiktok_cover_path(bdir).name} · activer « Contenu généré par IA »")
                   + _social_section(script, bdir, "INSTAGRAM", date_line,
                                     f"couverture = {tiktok_cover_path(bdir).name} (format TikTok, recadrée au centre) · Reel partagé aussi sur le fil · "
                                     "indiquer le contenu généré par IA si l'option est proposée"), encoding="utf-8")
    return out


def check_publishable(script: VideoScript, platforms: list[str], confirm_public: bool, at: datetime | None = None) -> None:
    """Garde-fous avant tout envoi (la publication est PUBLIQUE ; YouTube est toujours programmé). Quitte avec un message si KO."""
    errors = []
    if "youtube" in platforms:
        if at is None:
            errors.append("youtube : date de programmation obligatoire (--at \"JJ/MM HH:MM\", heure de Paris)")
        elif at <= datetime.now(timezone.utc):
            errors.append("youtube : la date de programmation doit être dans le futur")
    if not confirm_public:
        errors.append("publication publique immédiate : relancer avec --confirm-public")
    errors += [f"plateforme inconnue « {p} » (youtube, facebook, instagram)" for p in platforms if p not in PLATFORMS]
    if not (config.build_dir(script) / "out.mp4").exists():
        errors.append(f"build/{script.id}/out.mp4 absent : python cli.py build {script.id}")
    if "instagram" in platforms and script.format != "short":
        errors.append("instagram : Reels verticaux seulement (formats short)")
    for p in platforms:
        if p in PLATFORMS and (miss := _missing(p)):
            errors.append(f"{p} : réglage manquant — {', '.join(miss)}")
    if errors:
        raise SystemExit("✗ publication impossible :\n  - " + "\n  - ".join(errors))


# --- YouTube ----------------------------------------------------------------------------------------
def youtube_authorize() -> None:
    """Une fois : ouvre le navigateur, enregistre le jeton de rafraîchissement dans .youtube_token.json."""
    cid, secret = config.env("YOUTUBE_CLIENT_ID"), config.env("YOUTUBE_CLIENT_SECRET")
    if not (cid and secret):
        raise SystemExit("✗ YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET absents du .env (client OAuth « application de bureau »)")
    box: dict[str, str] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            box.update({k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Autorisation reçue : vous pouvez fermer cet onglet.".encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    redirect, state = f"http://127.0.0.1:{server.server_port}", secrets.token_urlsafe(16)
    url = YT_AUTH + "?" + urlencode({"client_id": cid, "redirect_uri": redirect, "response_type": "code", "scope": YT_SCOPE,
                                     "access_type": "offline", "prompt": "consent", "state": state})
    print(f"Autorisation YouTube — si le navigateur ne s'ouvre pas, ouvrir :\n{url}")
    webbrowser.open(url)
    while "code" not in box and "error" not in box:
        server.handle_request()
    if box.get("state") != state or "code" not in box:
        raise SystemExit(f"✗ autorisation refusée ({box.get('error', 'état invalide')})")
    r = _http("POST", YT_TOKEN, data={"code": box["code"], "client_id": cid, "client_secret": secret,
                                      "redirect_uri": redirect, "grant_type": "authorization_code"})
    YT_TOKEN_FILE.write_text(json.dumps({"refresh_token": r.json()["refresh_token"]}), encoding="utf-8")
    print(f"✓ jeton enregistré : {YT_TOKEN_FILE.name}")


def _youtube_headers() -> dict[str, str]:
    refresh = json.loads(YT_TOKEN_FILE.read_text(encoding="utf-8"))["refresh_token"]
    r = _http("POST", YT_TOKEN, data={"client_id": config.env("YOUTUBE_CLIENT_ID"), "client_secret": config.env("YOUTUBE_CLIENT_SECRET"),
                                      "refresh_token": refresh, "grant_type": "refresh_token"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _wait_processed(video_id: str, h: dict[str, str], tries: int = 36, pause: float = 5.0) -> None:
    """Attend la fin du traitement YouTube (jusqu'à ~3 min) : une miniature posée pendant le traitement peut être remplacée
    par une image automatique. Si le statut n'est pas lisible, on n'attend pas."""
    for _ in range(tries):
        items = _http("GET", f"{YT_API}/videos?part=processingDetails&id={video_id}", headers=h).json().get("items", [])
        status = items[0].get("processingDetails", {}).get("processingStatus") if items else None
        if status in (None, "succeeded", "failed", "terminated"):
            return
        time.sleep(pause)


def _add_to_playlist(script: VideoScript, video_id: str, h: dict[str, str]) -> None:
    """Ajoute la vidéo à la playlist du pilier (retrouvée par son NOM parmi les playlists de la chaîne ; à créer avant dans Studio)."""
    name = PLAYLISTS[playlist_key(script)][0]
    items = _http("GET", f"{YT_API}/playlists?part=snippet&mine=true&maxResults=50", headers=h).json().get("items", [])
    pid = next((i["id"] for i in items if i.get("snippet", {}).get("title") == name), None)
    if not pid:
        raise PublishError(f"playlist « {name} » introuvable sur la chaîne : la créer dans Studio")
    _http("POST", f"{YT_API}/playlistItems?part=snippet", headers=h,
          json={"snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": video_id}}})


def _track(fn, *a, **kw) -> None:
    """Note l'état dans le registre sans jamais faire échouer un envoi (la vidéo est déjà en ligne) : `comment --sync` rattrape."""
    try:
        fn(*a, **kw)
    except registry.RegistryError:
        pass


def _resp_id(resp) -> str | None:
    try:
        return (resp.json() or {}).get("id")
    except ValueError:
        return None


def _send_captions(script: VideoScript, bdir: Path, video_id: str, h: dict[str, str], fresh: bool = False) -> list[str]:
    """Envoie les pistes .srt (fr + langues de la config) via `captions.insert` ; les langues déjà présentes sont ignorées.
    Régénère les .srt depuis les traductions du skill llamakusi-sous-titres (les langues sans traduction sont
    signalées, pas envoyées). Renvoie des avertissements, jamais d'exception : la vidéo est déjà en ligne. Quota API : environ 400 unités par piste (voir `captions <id>` pour reprendre).
    Registre Supabase : une vidéo déjà suivie n'est plus interrogée (`captions.list`, 50 unités) ; `fresh` = vidéo
    envoyée à l'instant, aucune piste à chercher."""
    langs, missing = sub_langs(script), []
    if (bdir / "words.json").exists():
        try:
            _, missing = subtitles.generate(bdir, [x for x in langs if x != "fr"], script=script)
        except Exception as e:                               # words.json illisible…
            return [f"sous-titres non générés ({e}) : python cli.py subs {script.id} puis python cli.py captions {script.id}"]
        langs = [x for x in langs if x not in missing]
    else:                                                    # build sans words.json : on n'envoie que les .srt déjà présents
        langs = [x for x in langs if (bdir / f"subs.{x}.srt").exists()]
    if not langs:
        return []
    tracked: dict[str, dict] = {}
    if not fresh:
        try:
            registry.register(script.id, video_id, script.title)
            tracked = registry.caption_rows(script.id)
        except registry.RegistryError:
            tracked = {}
    if fresh:
        have: set = set()
    elif tracked:                                            # déjà suivie : le registre sait ce qui est parti
        have = {lang for lang, r in tracked.items() if r["status"] == "done"}
    else:
        try:
            have = {i.get("snippet", {}).get("language") for i in
                    _http("GET", f"{YT_API}/captions?part=snippet&videoId={video_id}", headers=h).json().get("items", [])}
        except PublishError as e:
            return [f"sous-titres non envoyés ({e})"]
        for lang in langs:
            if lang in have:
                _track(registry.mark_caption, script.id, lang, "done")
    notes = ([f"traductions manquantes ({', '.join(missing)}) : dans Claude « Utilise le skill llamakusi-sous-titres sur {script.id} », "
              f"puis python cli.py captions {script.id}"] if missing else [])
    for lang in langs:
        if lang in have:
            continue
        try:
            r = _http("POST", f"{YT_UPLOAD}/captions?uploadType=resumable&part=snippet",
                      headers={**h, "X-Upload-Content-Type": "application/octet-stream"},
                      json={"snippet": {"videoId": video_id, "language": lang, "name": SUB_TRACK_NAMES.get(lang, lang), "isDraft": False}})
            sent = _http("PUT", r.headers["Location"], headers={**h, "Content-Type": "application/octet-stream"},
                         data=(bdir / f"subs.{lang}.srt").read_bytes())
            _track(registry.mark_caption, script.id, lang, "done", _resp_id(sent))
        except PublishError as e:
            notes.append(f"sous-titres {lang} non envoyés ({e})")
            if "quota" in str(e).lower():                    # inutile d'insister : reprendre demain
                notes.append(f"quota API atteint : relancer demain `python cli.py captions {script.id}`")
                break
            _track(registry.mark_caption, script.id, lang, "failed", error=str(e),
                   attempts=tracked.get(lang, {}).get("attempts", 0) + 1)
    return notes


def youtube_captions(script: VideoScript, bdir: Path) -> list[str]:
    """Envoie les pistes .srt d'une vidéo DÉJÀ publiée (reprise après quota, ou vidéo publiée avant cette fonction).
    L'id YouTube vient de published.json, sinon de youtube_ids.yaml."""
    state_path = bdir / "published.json"
    link = json.loads(state_path.read_text(encoding="utf-8")).get("youtube", "") if state_path.exists() else ""
    m = re.search(r"youtu\.be/([\w-]{11})", link)
    video_id = m.group(1) if m else _youtube_ids().get(script.id)
    if not video_id:
        raise PublishError(f"{script.id} : id YouTube inconnu (published.json ou youtube_ids.yaml)")
    return _send_captions(script, bdir, video_id, _youtube_headers()) or [f"✓ pistes à jour ({', '.join(sub_langs(script))})"]


def youtube_published(script_id: str, bdir: Path) -> bool:
    """Vrai si la vidéo est déjà sur YouTube (id dans `youtube_ids.yaml` ou envoi noté dans published.json)."""
    state = bdir / "published.json"
    return script_id in _youtube_ids() or bool(state.exists() and json.loads(state.read_text(encoding="utf-8")).get("youtube"))


def _channel_id(h: dict[str, str]) -> str:
    items = _http("GET", f"{YT_API}/channels?part=id&mine=true", headers=h).json().get("items", [])
    if not items:
        raise PublishError("chaîne introuvable pour ce compte (python cli.py publish-auth youtube)")
    return items[0]["id"]


def _public_ids(video_ids: list[str], h: dict[str, str]) -> set[str]:
    """Ids publics parmi `video_ids` (privées et programmées exclues) : un appel par tranche de 50."""
    out: set[str] = set()
    for i in range(0, len(video_ids), 50):
        items = _http("GET", f"{YT_API}/videos?part=status&id={','.join(video_ids[i:i + 50])}", headers=h).json().get("items", [])
        out |= {it["id"] for it in items if it.get("status", {}).get("privacyStatus") == "public"}
    return out


def _has_channel_comment(video_id: str, channel_id: str, h: dict[str, str], max_pages: int = 10) -> bool:
    """Vrai si la chaîne a déjà un commentaire de premier niveau sur la vidéo (jusqu'à max_pages × 100 commentaires)."""
    token = ""
    for _ in range(max_pages):
        data = _http("GET", f"{YT_API}/commentThreads?part=snippet&videoId={video_id}&maxResults=100&pageToken={token}", headers=h).json()
        for it in data.get("items", []):
            if it["snippet"]["topLevelComment"]["snippet"].get("authorChannelId", {}).get("value") == channel_id:
                return True
        token = data.get("nextPageToken", "")
        if not token:
            return False
    return False


_PARIS = ZoneInfo("Europe/Paris")


def _first_comment(script_id: str) -> str | None:
    try:
        return schema.find_script(config.SCRIPTS_DIR, script_id).publish.first_comment
    except FileNotFoundError:
        return None


def _comment_state(r: dict, at: datetime) -> str:
    """État d'une ligne du registre, en une phrase (aucun appel réseau)."""
    st = r["comment_status"]
    if st == "posted":
        c = registry.parse(r.get("commented_at"))
        return "déjà commenté" + (f" ({c.astimezone(_PARIS):%d/%m %H:%M})" if c else "")
    if st == "skipped":
        return "commentaires désactivés : ignorée"
    if st == "failed":
        return f"✗ échec après {r.get('comment_attempts', 0)} essais : {r.get('last_error') or '?'}"
    p = registry.parse(r.get("publish_at"))
    if p and at < p + registry.GRACE:
        return f"en attente : publication prévue {p.astimezone(_PARIS):%d/%m %H:%M}"
    return "à poster"


def _comments(script_ids: list[str] | None, post: bool, limit: int | None) -> list[str]:
    at = registry.now()
    if not post:                                             # état seul : registre uniquement, aucun appel YouTube
        rows = registry.list_videos(script_ids) if script_ids else registry.list_videos(statuses=["pending", "posting", "failed"])
        lines = [f"{s:<12} inconnu du registre (python cli.py comment --sync)" for s in script_ids or []
                 if s not in {r["script_id"] for r in rows}]
        for r in rows:
            state = _comment_state(r, at)
            if state == "à poster":
                state += f" : {_first_comment(r['script_id']) or 'texte absent (publish.first_comment)'}"
            lines.append(f"{r['script_id']:<12} {state}")
        return lines
    due = registry.due_comments(at, script_ids)
    lines = []
    if script_ids:                                           # ids demandés : une ligne chacun, même sans rien à faire
        rows, due_ids = {r["script_id"]: r for r in registry.list_videos(script_ids)}, {r["script_id"] for r in due}
        lines = [f"{s:<12} " + (_comment_state(rows[s], at) if s in rows else "inconnu du registre (python cli.py comment --sync)")
                 for s in script_ids if s not in due_ids]
    if not due:
        return lines
    h = _youtube_headers()
    public, me, sent = _public_ids([r["youtube_id"] for r in due], h), None, 0     # 1 appel pour tous les échus
    for r in due:
        sid, vid = r["script_id"], r["youtube_id"]
        if vid not in public:
            lines.append(f"{sid:<12} pas encore publique : reste en attente")
            continue
        text = _first_comment(sid)
        if not text:
            registry.defer(sid, "texte absent (publish.first_comment)", timedelta(hours=6))
            lines.append(f"{sid:<12} texte absent (publish.first_comment)")
            continue
        if limit is not None and sent >= limit:
            lines.append(f"{sid:<12} à poster (limite atteinte)")
            continue
        try:
            if r["comment_status"] == "posting":             # interruption au passage précédent : vérifier avant de reposter
                me = me or _channel_id(h)
                if _has_channel_comment(vid, me, h):
                    registry.mark_posted(sid, None, r.get("comment_attempts", 0), detected=True)
                    lines.append(f"{sid:<12} déjà commenté (repris après interruption)")
                    continue
            if not registry.claim_comment(r, at):
                lines.append(f"{sid:<12} déjà pris par un autre passage")
                continue
            res = _http("POST", f"{YT_API}/commentThreads?part=snippet", headers=h, json={"snippet": {
                "videoId": vid, "topLevelComment": {"snippet": {"textOriginal": text}}}})
            registry.mark_posted(sid, _resp_id(res), r.get("comment_attempts", 0) + 1)
            sent += 1
            lines.append(f"{sid:<12} ✓ posté")
            time.sleep(2.5)
        except PublishError as e:
            msg = str(e)
            if "commentsDisabled" in msg:
                registry.mark_skipped(sid, msg)
                lines.append(f"{sid:<12} ✗ commentaires désactivés")
            elif "quota" in msg.lower() or "ineligibleAccount" in msg:      # inutile d'insister : la tentative ne compte pas
                registry.release(sid)
                lines.append(f"{sid:<12} ✗ {msg} : reprise au prochain passage")
                break
            else:
                lines.append(f"{sid:<12} ✗ {msg} ({registry.mark_error(r, msg)})")
    return lines


def youtube_comments(script_ids: list[str] | None = None, post: bool = False, limit: int | None = None) -> list[str]:
    """1er commentaire des vidéos ÉCHUES du registre Supabase (créneau passé, vidéo publique, pas encore commenté).
    Sans `post` : état seul, aucun appel YouTube. Rien d'échu = aucun appel YouTube. Ids explicites : aussi les échecs.
    Registre injoignable : rien n'est posté (échec sûr). Une ligne de résultat par vidéo concernée."""
    try:
        return _comments(script_ids, post, limit)
    except registry.RegistryError as e:
        raise PublishError(f"registre Supabase : {e}") from e


def youtube_sync() -> list[str]:
    """Aligne le registre sur YouTube : ajoute les ids de `youtube_ids.yaml` (amorçage), rafraîchit créneaux et vidéos
    publiques, détecte les commentaires déjà présents. Quota : 1 unité par tranche de 50 vidéos + 1 par vidéo publique
    non marquée commentée. À lancer une fois à la mise en service, puis à la demande."""
    try:
        return _sync()
    except registry.RegistryError as e:
        raise PublishError(f"registre Supabase : {e}") from e


def _sync() -> list[str]:
    h, at, lines, me = _youtube_headers(), registry.now(), [], None
    known = {r["script_id"]: r for r in registry.list_videos()}
    for sid, vid in _youtube_ids().items():
        if known.get(sid, {}).get("youtube_id") != vid:
            try:
                title = schema.find_script(config.SCRIPTS_DIR, sid).title
            except FileNotFoundError:
                title = None
            registry.register(sid, vid, title)
            lines.append(f"{sid:<12} ajouté au registre")
    rows = {r["youtube_id"]: r for r in registry.list_videos() if r.get("youtube_id")}
    ids = list(rows)
    for i in range(0, len(ids), 50):
        items = _http("GET", f"{YT_API}/videos?part=snippet,status&id={','.join(ids[i:i + 50])}", headers=h).json().get("items", [])
        for it in items:
            r, st, sn = rows[it["id"]], it.get("status", {}), it.get("snippet", {})
            sid, public, fields = r["script_id"], st.get("privacyStatus") == "public", {}
            if st.get("publishAt"):                          # programmée : l'heure de YouTube fait foi
                if registry.parse(st["publishAt"]) != registry.parse(r.get("publish_at")):
                    fields["publish_at"] = st["publishAt"]
            elif public and not r.get("publish_at") and sn.get("publishedAt"):
                fields["publish_at"] = sn["publishedAt"]
            if public and not r.get("public_at"):
                fields["public_at"] = sn.get("publishedAt") or registry.iso(at)
            if fields:
                registry.update(sid, **fields)
                lines.append(f"{sid:<12} mis à jour : {', '.join(fields)}")
            if public and r["comment_status"] == "pending":
                try:
                    me = me or _channel_id(h)
                    if _has_channel_comment(it["id"], me, h):
                        registry.mark_posted(sid, None, r.get("comment_attempts", 0), detected=True)
                        lines.append(f"{sid:<12} déjà commenté (détecté)")
                except PublishError as e:
                    if "commentsDisabled" in str(e):
                        registry.mark_skipped(sid, str(e))
                    lines.append(f"{sid:<12} ✗ {e}")
    return lines or ["registre à jour"]


def _send_youtube(script: VideoScript, bdir: Path, video: Path, t: dict) -> str:
    h = _youtube_headers()
    body = {"snippet": {"title": t["title"], "description": t["text"], "tags": t["tags"], "categoryId": "27",
                        "defaultLanguage": "fr", "defaultAudioLanguage": "fr"},
            "status": {"privacyStatus": "private", "publishAt": t["publish_at"], "selfDeclaredMadeForKids": False,
                       "containsPaidProductPlacement": False, "containsSyntheticMedia": False}}   # « Non » aux deux questions de Studio
    r = _http("POST", f"{YT_UPLOAD}/videos?uploadType=resumable&part=snippet,status",
              headers={**h, "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(video.stat().st_size)}, json=body)
    with video.open("rb") as f:
        info = _http("PUT", r.headers["Location"], headers={**h, "Content-Type": "video/mp4"}, data=f).json()
    link, notes = f"https://youtu.be/{info['id']}", []
    _record_youtube_id(script, info["id"])
    try:                                                     # registre Supabase : id + créneau réel, dès l'envoi
        registry.register(script.id, info["id"], t["title"], registry.parse(t.get("publish_at")))
    except registry.RegistryError as e:
        notes.append(f"registre Supabase non mis à jour ({e}) : python cli.py comment --sync")
    if not info.get("status", {}).get("publishAt"):
        notes.append("programmation NON prise en compte (vidéo privée) : projet API non audité ? Programmer à la main dans Studio")
    thumb = next((p for p in (bdir / "thumbnail.png", bdir / "thumbnail.jpg") if p.exists()), None)
    if thumb:
        try:
            _wait_processed(info["id"], h)
            _http("POST", f"{YT_UPLOAD}/thumbnails/set?videoId={info['id']}", data=thumb.read_bytes(),
                  headers={**h, "Content-Type": "image/png" if thumb.suffix == ".png" else "image/jpeg"})
        except PublishError as e:
            notes.append(f"miniature non envoyée ({e})")
    else:
        notes.append("pas de miniature (python cli.py thumbnail " + script.id + ")")
    try:
        _add_to_playlist(script, info["id"], h)
    except PublishError as e:
        notes.append(f"playlist non renseignée ({e}) ; si HTTP 403 : relancer `publish-auth youtube` (nouveau droit)")
    notes += _send_captions(script, bdir, info["id"], h, fresh=True)
    return link + "".join(f"  ⚠ {n}" for n in notes)


# --- Facebook / Instagram (Graph API) ----------------------------------------------------------------
def _upload_headers(token: str, video: Path) -> dict[str, str]:
    return {"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(video.stat().st_size)}


def _send_facebook(script: VideoScript, bdir: Path, video: Path, t: dict) -> str:
    page, token = config.env("FACEBOOK_PAGE_ID"), _meta_token("facebook")
    if script.format == "long":                          # vidéo de Page classique (16:9)
        with video.open("rb") as f:
            r = _http("POST", f"{GRAPH_VIDEO}/{page}/videos", files={"source": f},
                      data={"title": t["title"], "description": t["text"], "published": "true", "access_token": token})
        return f"https://www.facebook.com/{page}/videos/{r.json()['id']}"
    start = _http("POST", f"{GRAPH}/{page}/video_reels", data={"upload_phase": "start", "access_token": token}).json()
    with video.open("rb") as f:
        _http("POST", start["upload_url"], headers=_upload_headers(token, video), data=f)
    _http("POST", f"{GRAPH}/{page}/video_reels", data={"upload_phase": "finish", "video_id": start["video_id"],
                                                       "video_state": "PUBLISHED", "title": t["title"],
                                                       "description": t["text"], "access_token": token})
    return f"https://www.facebook.com/reel/{start['video_id']}"


def _send_instagram(script: VideoScript, bdir: Path, video: Path, t: dict) -> str:
    uid, token = config.env("INSTAGRAM_USER_ID"), _meta_token("instagram")
    box = _http("POST", f"{GRAPH}/{uid}/media", data={"media_type": "REELS", "upload_type": "resumable", "share_to_feed": "true",
                                                      "caption": t["text"][:2200], "access_token": token}).json()
    with video.open("rb") as f:
        _http("POST", box["uri"], headers=_upload_headers(token, video), data=f)
    for _ in range(60):                                  # traitement asynchrone : jusqu'à ~5 min
        status = _http("GET", f"{GRAPH}/{box['id']}", params={"fields": "status_code", "access_token": token}).json()["status_code"]
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            raise PublishError(f"Instagram a rejeté la vidéo (status_code={status})")
        time.sleep(5)
    else:
        raise PublishError("Instagram : traitement > 5 min, réessayer (python cli.py publish <id> --platforms instagram)")
    media = _http("POST", f"{GRAPH}/{uid}/media_publish", data={"creation_id": box["id"], "access_token": token}).json()
    return f"instagram media {media['id']}"


SENDERS = {"youtube": _send_youtube, "facebook": _send_facebook, "instagram": _send_instagram}


def publish(script: VideoScript, bdir: Path, platforms: list[str], dry: bool = False, force: bool = False,
            at: datetime | None = None) -> dict[str, str]:
    """Envoie la vidéo ; renvoie plateforme → lien (ou « ✗ erreur »). Une erreur n'empêche pas les autres plateformes.
    `at` : date de mise en ligne YouTube (envoi privé + `publishAt`, UTC)."""
    state_path = bdir / "published.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    out: dict[str, str] = {}
    for p in platforms:
        t = texts(script, bdir, p)
        if p == "youtube" and at:
            t["publish_at"] = at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if dry:
            out[p] = f"[dry] « {t['title']} »\n" + "\n".join("      " + line for line in t["text"].splitlines())
        elif p in state and not force:
            out[p] = f"déjà publié ({state[p]}) — --force pour republier"
        else:
            try:
                out[p] = state[p] = f"{SENDERS[p](script, bdir, bdir / 'out.mp4', t)}"
                state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
            except (PublishError, requests.RequestException, KeyError, OSError) as e:
                out[p] = f"✗ {e}"
    return out
