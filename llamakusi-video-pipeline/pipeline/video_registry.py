"""Registre des vidéos YouTube (Supabase) : publication, 1er commentaire, sous-titres.

Tables `youtube_videos` / `youtube_captions` (migration 20261218_youtube_videos_registry.sql ; RLS sans policy,
accès service_role comme `supabase_source`). Le registre garde l'état TERMINÉ (commentaire posté, piste envoyée) pour
ne plus interroger YouTube dessus ; YouTube reste la référence (`cli.py comment --sync`).

Une ligne par vidéo : `publish_at` (créneau réel), `public_at` (constaté public), `comment_status`
pending → posting → posted | skipped | failed. Réservation atomique par verrou optimiste sur `updated_at` : deux
passages simultanés ne postent jamais deux fois. Requêtes REST (requests), aucune dépendance de plus.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import requests

from .supabase_source import _base_url, _headers

VIDEOS, CAPTIONS = "youtube_videos", "youtube_captions"
GRACE = timedelta(minutes=10)            # délai après `publish_at` avant la 1re tentative de commentaire
STALE_POSTING = timedelta(minutes=10)    # ligne « posting » plus vieille = interruption probable
MAX_ATTEMPTS = 3
BACKOFF = (timedelta(minutes=15), timedelta(hours=1), timedelta(hours=4))


class RegistryError(RuntimeError):
    """Registre injoignable ou refus de Supabase : l'appelant décide s'il peut continuer sans."""


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(s: str | None) -> datetime | None:
    """Horodatage Supabase/YouTube → datetime UTC (fractions de seconde ignorées : leur longueur varie)."""
    if not s:
        return None
    return datetime.fromisoformat(re.sub(r"\.\d+", "", s).replace("Z", "+00:00")).astimezone(timezone.utc)


def _rest(method: str, table: str, params: dict | None = None, json: object = None, prefer: str | None = None) -> list[dict]:
    try:
        headers = {**_headers(), "Content-Type": "application/json", **({"Prefer": prefer} if prefer else {})}
        r = requests.request(method, f"{_base_url()}/rest/v1/{table}", headers=headers, params=params, json=json, timeout=30)
    except (RuntimeError, requests.RequestException) as e:       # clé absente, réseau
        raise RegistryError(str(e)) from e
    if not r.ok:
        raise RegistryError(f"{method} {table} → HTTP {r.status_code} : {r.text[:200]}")
    return r.json() if r.text else []


# ---------- vidéos ----------

def get(script_id: str) -> dict | None:
    rows = _rest("GET", VIDEOS, {"script_id": f"eq.{script_id}", "select": "*"})
    return rows[0] if rows else None


def list_videos(script_ids: list[str] | None = None, statuses: list[str] | None = None) -> list[dict]:
    params = {"select": "*", "order": "script_id.asc"}
    if script_ids:
        params["script_id"] = f"in.({','.join(script_ids)})"
    if statuses:
        params["comment_status"] = f"in.({','.join(statuses)})"
    return _rest("GET", VIDEOS, params)


def register(script_id: str, youtube_id: str, title: str | None, publish_at: datetime | None = None) -> None:
    """Crée ou met à jour la ligne. Un nouvel id YouTube pour un script déjà suivi (republication = autre vidéo)
    remet le commentaire et les sous-titres à zéro."""
    old = get(script_id)
    row: dict = {"script_id": script_id, "youtube_id": youtube_id, "title": title, "updated_at": iso(now())}
    if publish_at:
        row["publish_at"] = iso(publish_at)
    if old is not None and old.get("youtube_id") not in (None, youtube_id):
        row.update(public_at=None, comment_status="pending", comment_id=None, commented_at=None,
                   comment_attempts=0, next_retry_at=None, last_error=None)
        _rest("DELETE", CAPTIONS, {"script_id": f"eq.{script_id}"})
    _rest("POST", VIDEOS, {"on_conflict": "script_id"}, row, "resolution=merge-duplicates,return=minimal")


def update(script_id: str, **fields) -> list[dict]:
    fields["updated_at"] = iso(now())
    return _rest("PATCH", VIDEOS, {"script_id": f"eq.{script_id}"}, fields, "return=representation")


# ---------- 1er commentaire ----------

def due_comments(at: datetime | None = None, script_ids: list[str] | None = None) -> list[dict]:
    """Vidéos dont le 1er commentaire est à tenter : `pending` dont le créneau est passé (+ délai), `posting` périmé.
    Avec des ids explicites : aussi les `failed`, sans délai ni attente de reprise (demande manuelle)."""
    at = at or now()
    statuses = ["pending", "posting"] + (["failed"] if script_ids else [])
    params = {"select": "*", "youtube_id": "not.is.null", "comment_status": f"in.({','.join(statuses)})",
              "order": "publish_at.asc.nullsfirst"}
    if script_ids:
        params["script_id"] = f"in.({','.join(script_ids)})"
    out = []
    for r in _rest("GET", VIDEOS, params):
        if r["comment_status"] == "posting" and not ((u := parse(r.get("updated_at"))) and at - u > STALE_POSTING):
            continue
        if not script_ids:
            if (p := parse(r.get("publish_at"))) and at < p + GRACE:
                continue
            if (n := parse(r.get("next_retry_at"))) and at < n:
                continue
        out.append(r)
    return out


def claim_comment(row: dict, public_at: datetime | None = None) -> bool:
    """Réserve la ligne (→ posting) et, dans la même requête, note qu'elle est publique. Verrou optimiste sur
    `updated_at` : faux si un autre passage a modifié la ligne depuis qu'on l'a lue (donc aucune écriture entre-temps)."""
    fields = {"comment_status": "posting", "updated_at": iso(now())}
    if public_at and not row.get("public_at"):
        fields["public_at"] = iso(public_at)
    got = _rest("PATCH", VIDEOS, {"script_id": f"eq.{row['script_id']}", "comment_status": f"eq.{row['comment_status']}",
                                  "updated_at": f"eq.{row['updated_at']}"}, fields, "return=representation")
    return bool(got)


def mark_posted(script_id: str, comment_id: str | None, attempts: int, detected: bool = False) -> None:
    """`detected` : commentaire déjà présent sur YouTube (amorçage, reprise) : la date de pose n'est pas connue."""
    fields = {} if detected else {"commented_at": iso(now())}
    update(script_id, comment_status="posted", comment_id=comment_id, comment_attempts=attempts,
           next_retry_at=None, last_error=None, **fields)


def mark_skipped(script_id: str, error: str) -> None:
    update(script_id, comment_status="skipped", last_error=error[:300])


def release(script_id: str) -> None:
    """Quota ou compte inéligible : la tentative ne compte pas, la ligne redevient `pending`."""
    update(script_id, comment_status="pending")


def defer(script_id: str, error: str, delay: timedelta) -> None:
    update(script_id, comment_status="pending", next_retry_at=iso(now() + delay), last_error=error[:300])


def mark_error(row: dict, error: str) -> str:
    """Erreur reprenable : `pending` avec attente croissante, puis `failed` après MAX_ATTEMPTS. Renvoie le statut."""
    n = row.get("comment_attempts", 0) + 1
    if n >= MAX_ATTEMPTS:
        update(row["script_id"], comment_status="failed", comment_attempts=n, next_retry_at=None, last_error=error[:300])
        return "failed"
    update(row["script_id"], comment_status="pending", comment_attempts=n,
           next_retry_at=iso(now() + BACKOFF[min(n, len(BACKOFF)) - 1]), last_error=error[:300])
    return "pending"


# ---------- sous-titres ----------

def caption_rows(script_id: str) -> dict[str, dict]:
    return {r["lang"]: r for r in _rest("GET", CAPTIONS, {"script_id": f"eq.{script_id}", "select": "*"})}


def mark_caption(script_id: str, lang: str, status: str, caption_id: str | None = None, error: str | None = None,
                 attempts: int = 0) -> None:
    _rest("POST", CAPTIONS, {"on_conflict": "script_id,lang"},
          {"script_id": script_id, "lang": lang, "status": status, "caption_id": caption_id,
           "last_error": error[:300] if error else None, "attempts": attempts, "updated_at": iso(now())},
          "resolution=merge-duplicates,return=minimal")
