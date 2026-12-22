"""LinkedIn hebdomadaire (page LlamaKusi, via Buffer) : `linkedin/<AAAA-Sxx>.yaml` → un post long (« article ») et un
carrousel PDF qui font la synthèse des 7 Shorts. Le YAML est écrit par le skill llamakusi-linkedin-batch.
L'API Buffer ne publie pas les articles LinkedIn natifs : l'article est un post texte (3 000 caractères max).
Ordre : l'article d'abord ; le carrousel n'est programmé qu'une fois l'article publié (son lien est ajouté au texte),
au moins 4 jours après lui, jamais le week-end.
État des envois : build/linkedin/<semaine>.json (pas de doublon)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from . import config, linkedin_carousel, tiktok
from .publish import PublishError

LINKEDIN_DIR = config.ROOT / "linkedin"
STALE = timedelta(days=7)                       # date dépassée de plus d'une semaine : post abandonné
GAP = timedelta(days=4)                         # délai minimal entre l'article et le carrousel
PARIS = ZoneInfo("Europe/Paris")
class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Post(_Model):
    at: datetime                                # « AAAA-MM-JJ HH:MM », heure de Paris
    text: str = Field(min_length=1, max_length=3000)

    @field_validator("at")
    @classmethod
    def _paris(cls, v: datetime) -> datetime:
        return v if v.tzinfo else v.replace(tzinfo=PARIS)


class Slide(_Model):
    title: str = Field(max_length=60)           # *mot* = mis en valeur
    kicker: str = Field("", max_length=30)      # surtitre
    points: list[str] = Field(default_factory=list, max_length=4)
    choices: list[str] = Field(default_factory=list, max_length=4)    # non vide = slide quiz

    @field_validator("points")
    @classmethod
    def _fits(cls, v: list[str]) -> list[str]:
        if sum(map(len, v)) > 220:
            raise ValueError("slide trop chargée : 220 caractères de points au maximum")
        return v


class Cover(Slide):
    tags: list[str] = Field(default_factory=list, max_length=4)    # bandeau de mots-clés


class Article(_Post):
    cover: Cover | None = None                  # image du post ; absente = 1re slide du carrousel


class Carousel(_Post):
    title: str                                  # titre du document affiché par LinkedIn
    slides: list[Slide] = Field(min_length=6, max_length=10)


class Week(_Model):
    week: str = Field(pattern=r"^\d{4}-S\d{2}$")
    sources: list[str] = Field(min_length=1)    # ids des Shorts résumés
    article: Article
    carousel: Carousel


def load(path: Path) -> Week:
    try:
        return Week.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (yaml.YAMLError, ValidationError) as exc:
        raise PublishError(f"{path.name} invalide : {exc}") from exc


def render(week: Week, out: Path) -> Path:
    """Carrousel (.pdf) ou image de couverture de l'article (.png)."""
    cover = out.suffix == ".png"
    season = config.retro_season((week.article if cover else week.carousel).at.date())   # saison du jour de publication
    slides = [week.article.cover or week.carousel.slides[0]] if cover else week.carousel.slides
    return linkedin_carousel.render(slides, season, out)


def channel_id(org: str) -> str:
    """BUFFER_LINKEDIN_CHANNEL_ID, sinon l'unique PAGE LinkedIn (jamais un profil personnel)."""
    if config.env("BUFFER_LINKEDIN_CHANNEL_ID"):
        return config.env("BUFFER_LINKEDIN_CHANNEL_ID")
    chans = tiktok._gql('query { channels(input: { organizationId: "%s" }) { id service type } }' % org)["channels"]
    found = [c for c in chans if str(c["service"]).lower() == "linkedin" and str(c["type"]).lower() == "page"]
    if len(found) != 1:
        raise PublishError(f"{len(found)} page(s) LinkedIn dans Buffer : connecter la page LlamaKusi "
                           "ou renseigner BUFFER_LINKEDIN_CHANNEL_ID dans .env")
    return found[0]["id"]


def _create(channel: str, text: str, at: datetime, asset: str) -> str:
    out = tiktok._gql(
        "mutation { createPost(input: { text: %s, channelId: %s, schedulingType: automatic, mode: customScheduled, "
        'needsApproval: false, dueAt: "%s", assets: [%s] }) { ... on PostActionSuccess { post { id } } ... on MutationError { message } } }'
        % (json.dumps(text, ensure_ascii=False), json.dumps(channel),
           at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"), asset))["createPost"]
    if "message" in out:
        raise PublishError(f"Buffer a refusé le post : {out['message']}")
    return out["post"]["id"]


def _future(at: datetime, now: datetime) -> datetime:
    """Date passée (PC éteint) ou week-end : même heure, au premier jour ouvrable à venir."""
    while at <= now + timedelta(minutes=15) or at.astimezone(PARIS).weekday() >= 5:
        at += timedelta(days=1)
    return at


def _published(post_id: str) -> tuple[datetime, str] | None:
    """(date, lien LinkedIn) d'un post Buffer ; None tant qu'il n'est pas publié."""
    post = tiktok._gql('query { post(input: { id: %s }) { dueAt externalLink } }' % json.dumps(post_id))["post"]
    if not post["externalLink"]:
        return None
    return datetime.fromisoformat(post["dueAt"].replace("Z", "+00:00")), post["externalLink"]


def _after(article: datetime, at: datetime) -> datetime:
    """Date du carrousel : celle du YAML, repoussée à 4 jours après l'article si besoin."""
    earliest = datetime.combine(article.astimezone(PARIS).date() + GAP, at.timetz())
    return max(at, earliest)


def send(path: Path, dry: bool = False, now: datetime | None = None) -> list[tuple[str, bool, str]]:
    """Programme les deux posts d'une semaine ; renvoie (pièce, ok, détail) pour chaque envoi tenté."""
    now = now or datetime.now(timezone.utc)
    week = load(path)
    out_dir = config.BUILD_DIR / "linkedin"
    state_path = out_dir / f"{week.week}.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    results = []
    for name, post in (("article", week.article), ("carrousel", week.carousel)):
        waiting = name == "carrousel" and "article" in state          # article parti : son carrousel reste dû
        if name in state or (not dry and not waiting and now - post.at > STALE):
            continue
        try:
            at, text = post.at, post.text
            if name == "carrousel" and dry:
                at = _after(_future(week.article.at, now), at)
            elif name == "carrousel":
                published = _published(state["article"]) if "article" in state else None
                if not published:
                    results.append((name, True, "attend la publication de l'article (pour son lien)"))
                    continue
                at, text = _after(published[0], at), f"{text.rstrip()}\n\nL'article complet : {published[1]}"
            at = _future(at, now)
            file = render(week, out_dir / f"{week.week}.{'pdf' if name == 'carrousel' else 'png'}")
            if dry:
                results.append((name, True, f"[dry] {at:%d/%m %H:%M} — {file}"))
                continue
            org = tiktok.organization()
            channel = channel_id(org)
            asset_id = json.dumps(tiktok.upload(file, org))
            asset = (f"{{ document: {{ id: {asset_id}, title: {json.dumps(week.carousel.title, ensure_ascii=False)} }} }}"
                     if name == "carrousel" else f"{{ image: {{ id: {asset_id} }} }}")
            state[name] = _create(channel, text, at, asset)
            out_dir.mkdir(parents=True, exist_ok=True)
            state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
            results.append((name, True, f"programmé le {at:%d/%m %H:%M}"))
        except Exception as exc:                     # LinkedIn ne doit jamais arrêter le cycle YouTube
            results.append((name, False, f"{exc} (reprise au run suivant)"))
    return results
