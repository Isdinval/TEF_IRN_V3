"""LinkedIn hebdomadaire (page LlamaKusi, via Buffer) : `linkedin/<AAAA-Sxx>.yaml` → un post long (« article ») et un
carrousel PDF qui font la synthèse des 7 Shorts. Le YAML est écrit par le skill llamakusi-linkedin-batch.
L'API Buffer ne publie pas les articles LinkedIn natifs : l'article est un post texte (3 000 caractères max).
État des envois : build/linkedin/<semaine>.json (pas de doublon)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from PIL import Image, ImageDraw
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from . import config, retro, tiktok
from .layers import _wrap, font, rgb
from .publish import PublishError

LINKEDIN_DIR = config.ROOT / "linkedin"
STALE = timedelta(days=7)                       # date dépassée de plus d'une semaine : post abandonné
SIZE, MARGIN = (1080, 1350), 80
BG, CARD, TEXT, MUTED, RULE = "#F3F0E4", "#FFFFFF", "#14201A", "#55604F", "#D9CFAE"
GOLD, ROSE = "#8C6A10", "#A63D63"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Post(_Model):
    at: datetime                                # « AAAA-MM-JJ HH:MM », heure de Paris
    text: str = Field(min_length=1, max_length=3000)

    @field_validator("at")
    @classmethod
    def _paris(cls, v: datetime) -> datetime:
        return v if v.tzinfo else v.replace(tzinfo=ZoneInfo("Europe/Paris"))


class Slide(_Model):
    title: str
    points: list[str] = Field(default_factory=list, max_length=4)


class Carousel(_Post):
    title: str                                  # titre du document affiché par LinkedIn
    slides: list[Slide] = Field(min_length=6, max_length=10)


class Week(_Model):
    week: str = Field(pattern=r"^\d{4}-S\d{2}$")
    sources: list[str] = Field(min_length=1)    # ids des Shorts résumés
    article: _Post
    carousel: Carousel


def load(path: Path) -> Week:
    try:
        return Week.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (yaml.YAMLError, ValidationError) as exc:
        raise PublishError(f"{path.name} invalide : {exc}") from exc


def _slide(slide: Slide, n: int, total: int) -> Image.Image:
    w, h = SIZE
    im = Image.new("RGBA", SIZE, rgb(BG))
    d = ImageDraw.Draw(im)
    for i in range(total):                      # barre de progression
        step = (w - 2 * MARGIN) / total
        d.rounded_rectangle([MARGIN + i * step, 52, MARGIN + (i + 1) * step - 8, 62], 5, rgb(GOLD if i <= n else RULE))
    edge = n in (0, total - 1)                  # accroche et CTA : mascotte pixel art, sans halo

    size = 100 if edge else 88
    title = font("cormorant", size, 700)
    lines = _wrap(slide.title, title, w - 2 * MARGIN)
    body = font("inter", 46, 500)
    cards = [_wrap(point, body, w - 2 * MARGIN - 72) for point in slide.points]
    height = len(lines) * int(size * 1.08) + 70 + sum(56 + 60 * len(c) + 24 for c in cards)
    y = 130 if edge else max(130, (h - height) // 2)          # slides intérieures : contenu centré
    for line in lines:
        d.text((MARGIN, y), line, font=title, fill=rgb(TEXT))
        y += int(size * 1.08)
    d.rectangle([MARGIN, y + 18, MARGIN + 180, y + 26], rgb(ROSE))
    y += 70

    for wrapped in cards:
        box = 56 + 60 * len(wrapped)
        d.rounded_rectangle([MARGIN, y, w - MARGIN, y + box], 24, rgb(CARD), outline=rgb(RULE), width=3)
        for k, line in enumerate(wrapped):
            d.text((MARGIN + 36, y + 30 + 60 * k), line, font=body, fill=rgb(TEXT))
        y += box + 24

    mascot_h = 440
    limit = h - 140 - (mascot_h if edge else 0)
    if y > limit:
        raise PublishError(f"slide {n + 1} trop chargée (« {slide.title[:40]} ») : raccourcir le titre ou les points")
    if edge:
        poses = sorted(config.MASCOT_DIR.glob(f"{'victorieux' if n else 'neutre'}_*_transparent.webp"))
        if not poses:
            raise PublishError("mascotte absente → python cli.py fetch-assets")
        pose = retro._load_pose(poses[0])
        small = pose.resize((round(pose.width * (mascot_h // 4) / pose.height), mascot_h // 4), Image.LANCZOS)
        big = small.resize((small.width * 4, small.height * 4), Image.NEAREST)
        x = (w - big.width) // 2
        d.ellipse([x, h - 150, x + big.width, h - 120], rgb(RULE))
        im.alpha_composite(big, (x, h - 135 - big.height))

    brand = font("cormorant", 48, 700)
    d.text((MARGIN, h - 90), "Llama", font=brand, fill=rgb(TEXT))
    d.text((MARGIN + brand.getlength("Llama"), h - 90), "Kusi", font=brand, fill=rgb(GOLD))
    right = "llamakusi.com" if n == total - 1 else "Glissez →"
    small_font = font("inter", 32, 600)
    d.text((w - MARGIN - small_font.getlength(right), h - 76), right, font=small_font, fill=rgb(MUTED))
    return im.convert("RGB")


def render(week: Week, out: Path) -> Path:
    slides = week.carousel.slides
    pages = [_slide(s, n, len(slides)) for n, s in enumerate(slides)]
    out.parent.mkdir(parents=True, exist_ok=True)
    pages[0].save(out, save_all=True, append_images=pages[1:], resolution=150)
    return out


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


def _create(channel: str, text: str, at: datetime, document: tuple[str, str] | None = None) -> str:
    assets = ""
    if document:
        assets = f", assets: [{{ document: {{ id: {json.dumps(document[0])}, title: {json.dumps(document[1], ensure_ascii=False)} }} }}]"
    out = tiktok._gql(
        "mutation { createPost(input: { text: %s, channelId: %s, schedulingType: automatic, mode: customScheduled, "
        'needsApproval: false, dueAt: "%s"%s }) { ... on PostActionSuccess { post { id } } ... on MutationError { message } } }'
        % (json.dumps(text, ensure_ascii=False), json.dumps(channel),
           at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"), assets))["createPost"]
    if "message" in out:
        raise PublishError(f"Buffer a refusé le post : {out['message']}")
    return out["post"]["id"]


def _future(at: datetime, now: datetime) -> datetime:
    """Date passée (PC éteint) : même heure, au premier jour à venir."""
    while at <= now + timedelta(minutes=15):
        at += timedelta(days=1)
    return at


def send(path: Path, dry: bool = False, now: datetime | None = None) -> list[tuple[str, bool, str]]:
    """Programme les deux posts d'une semaine ; renvoie (pièce, ok, détail) pour chaque envoi tenté."""
    now = now or datetime.now(timezone.utc)
    week = load(path)
    out_dir = config.BUILD_DIR / "linkedin"
    state_path = out_dir / f"{week.week}.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    results = []
    for name, post in (("article", week.article), ("carrousel", week.carousel)):
        if name in state or (not dry and now - post.at > STALE):
            continue
        at = _future(post.at, now)
        try:
            pdf = render(week, out_dir / f"{week.week}.pdf") if name == "carrousel" else None
            if dry:
                results.append((name, True, f"[dry] {at:%d/%m %H:%M}" + (f" — {pdf}" if pdf else f" — {len(post.text)} caractères")))
                continue
            org = tiktok.organization()
            channel = channel_id(org)
            document = (tiktok.upload(pdf, org), week.carousel.title) if pdf else None
            state[name] = _create(channel, post.text, at, document)
            out_dir.mkdir(parents=True, exist_ok=True)
            state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
            results.append((name, True, f"programmé le {at:%d/%m %H:%M}"))
        except Exception as exc:                     # LinkedIn ne doit jamais arrêter le cycle YouTube
            results.append((name, False, f"{exc} (reprise au run suivant)"))
    return results
