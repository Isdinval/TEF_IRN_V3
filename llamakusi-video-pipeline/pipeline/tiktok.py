"""Envoi d'un Short sur TikTok par l'API Buffer (plan gratuit : 10 posts programmés par canal).

Flux : vidéo (+ couverture) déposées en lecture publique dans Supabase Storage (bucket `TIKTOK_BUCKET`, public) →
mutation GraphQL `createPost` (programmée, envoi automatique) sur le canal TikTok de Buffer.
⚠ ÉTAPE 1 (test) : la doc Buffer est contradictoire sur l'envoi vidéo (URL ou asset téléversé) et n'expose pas le
label « contenu généré par IA ». `python cli.py tiktok --schema` affiche le schéma réel pour corriger `_input()`.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import requests

from . import config, supabase_source
from .publish import PublishError, _http, tiktok_caption
from .schema import VideoScript
from .thumbnail import tiktok_cover_path

API = "https://api.buffer.com"
BUCKET = config.env("TIKTOK_BUCKET", "tiktok-tmp")
_TYPE = "name kind ofType { name kind ofType { name kind ofType { name kind } } }"


def _gql(query: str) -> dict:
    key = config.env("BUFFER_API_KEY")
    if not key:
        raise PublishError("BUFFER_API_KEY manquante dans .env (Buffer → Réglages → API)")
    r = _http("POST", API, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
              json={"query": query}, timeout=(10, 60))
    body = r.json()
    if body.get("errors"):
        raise PublishError("Buffer : " + "; ".join(e.get("message", str(e)) for e in body["errors"])[:400])
    return body["data"]


def channel_id() -> str:
    """BUFFER_CHANNEL_ID, sinon l'unique canal TikTok du compte."""
    if config.env("BUFFER_CHANNEL_ID"):
        return config.env("BUFFER_CHANNEL_ID")
    orgs = _gql("query { account { organizations { id name } } }")["account"]["organizations"]
    found = []
    for o in orgs:
        chans = _gql('query { channels(input: { organizationId: "%s" }) { id name service } }' % o["id"])["channels"]
        found += [c for c in chans if str(c["service"]).lower() == "tiktok"]
    if len(found) != 1:
        raise PublishError(f"{len(found)} canal(aux) TikTok trouvé(s) : renseigner BUFFER_CHANNEL_ID dans .env")
    return found[0]["id"]


def host(path: Path, name: str) -> str:
    """Dépose le fichier dans le bucket public Supabase et renvoie son URL publique (clé service role requise)."""
    base = supabase_source._base_url()
    mime = "video/mp4" if path.suffix == ".mp4" else "image/jpeg"
    _http("POST", f"{base}/storage/v1/object/{BUCKET}/{name}", data=path.read_bytes(), timeout=(10, 600),
          headers={**supabase_source._headers(), "Content-Type": mime, "x-upsert": "true"})
    return f"{base}/storage/v1/object/public/{BUCKET}/{name}"


def _input(script: VideoScript, channel: str, video_url: str, cover_url: str | None, at: datetime) -> str:
    """Corps `createPost` (programmé à `at`, envoi automatique). Schéma des vidéos à confirmer avec `--schema`."""
    thumb = f", thumbnailUrl: {json.dumps(cover_url)}" if cover_url else ""
    return (f"text: {json.dumps(tiktok_caption(script), ensure_ascii=False)}, channelId: {json.dumps(channel)}, "
            f"schedulingType: automatic, mode: customScheduled, "
            f'dueAt: "{at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")}", '
            f"assets: [{{ video: {{ url: {json.dumps(video_url)}{thumb} }} }}]")


def send(script: VideoScript, bdir: Path, at: datetime, dry: bool = False, force: bool = False) -> str:
    """Programme le Short sur TikTok ; renvoie un texte (id du post Buffer). `published.json` évite les doublons."""
    state_path = bdir / "published.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    if state.get("tiktok") and not force:
        return f"déjà programmé ({state['tiktok']}) — --force pour republier"
    cover = tiktok_cover_path(bdir)
    if dry:
        return "[dry] " + _input(script, "<canal TikTok>", f"<{BUCKET}>/{script.id}.mp4", f"<{BUCKET}>/{script.id}.jpg" if cover.exists() else None, at)
    video_url = host(bdir / "out.mp4", f"{script.id}.mp4")
    cover_url = host(cover, f"{script.id}.jpg") if cover.exists() else None
    out = _gql("mutation { createPost(input: { %s }) { ... on PostActionSuccess { post { id dueAt } } "
               "... on MutationError { message } } }" % _input(script, channel_id(), video_url, cover_url, at))["createPost"]
    if "message" in out:
        raise PublishError(f"Buffer a refusé le post : {out['message']}")
    state["tiktok"] = f"buffer post {out['post']['id']} ({out['post']['dueAt']})"
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return state["tiktok"]


def _ref(t: dict) -> str:
    return {"NON_NULL": lambda: _ref(t["ofType"]) + "!", "LIST": lambda: f"[{_ref(t['ofType'])}]"}.get(t["kind"], lambda: t["name"])()


def _base(t: dict) -> str:
    return _base(t["ofType"]) if t.get("ofType") else t["name"]


def schema_tree(limit: int = 25) -> list[str]:
    """Schéma réel de `createPost` (introspection) : arguments puis types d'entrée atteints (profondeur large, 25 types max)."""
    muts = _gql("query { __schema { mutationType { fields { name args { name type { %s } } } } } }" % _TYPE)
    create = next(f for f in muts["__schema"]["mutationType"]["fields"] if f["name"] == "createPost")
    lines = [f"createPost({', '.join(a['name'] + ': ' + _ref(a['type']) for a in create['args'])})"]
    queue, seen = [_base(a["type"]) for a in create["args"]], set()
    while queue and len(seen) < limit:
        name = queue.pop(0)
        if name in seen:
            continue
        seen.add(name)
        t = _gql('query { __type(name: "%s") { kind inputFields { name type { %s } } enumValues { name } } }' % (name, _TYPE))["__type"]
        if not t or t["kind"] == "SCALAR":
            continue
        if t["kind"] == "ENUM":
            lines.append(f"enum {name}: {' | '.join(v['name'] for v in t['enumValues'])}")
        for f in t.get("inputFields") or []:
            lines.append(f"{name}.{f['name']}: {_ref(f['type'])}")
            queue.append(_base(f["type"]))
    return lines
