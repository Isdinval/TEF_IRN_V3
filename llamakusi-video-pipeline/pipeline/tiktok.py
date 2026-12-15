"""Envoi d'un Short sur TikTok par l'API Buffer (plan gratuit : 10 posts programmés par canal).

Flux : vidéo (1re image = couverture TikTok) téléversée chez Buffer (uploads.buffer.com, un seul envoi ≤ 100 Mo) → mutation GraphQL `createPost`
programmée (envoi automatique) sur le canal TikTok, avec le label « contenu généré par IA » désactivé (décision d'Olivier).
Schéma vérifié par `python cli.py tiktok --schema` (15/12/2026) : une vidéo se rattache par `id` d'asset, pas par URL.
"""
from __future__ import annotations

import base64
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from . import config
from .publish import PublishError, _http, tiktok_caption
from .schema import VideoScript
from .thumbnail import tiktok_cover_path

API = "https://api.buffer.com"
UPLOAD = "https://uploads.buffer.com/uploads"
_TYPE = "name kind ofType { name kind ofType { name kind ofType { name kind } } }"


def _key() -> str:
    key = config.env("BUFFER_API_KEY")
    if not key:
        raise PublishError("BUFFER_API_KEY manquante dans .env (Buffer → Réglages → API)")
    return key


def _gql(query: str) -> dict:
    r = _http("POST", API, headers={"Authorization": f"Bearer {_key()}", "Content-Type": "application/json"},
              json={"query": query}, timeout=(10, 60))
    body = r.json()
    if body.get("errors"):
        raise PublishError("Buffer : " + "; ".join(e.get("message", str(e)) for e in body["errors"])[:400])
    return body["data"]


def organization() -> str:
    """BUFFER_ORGANIZATION_ID, sinon l'unique organisation du compte."""
    if config.env("BUFFER_ORGANIZATION_ID"):
        return config.env("BUFFER_ORGANIZATION_ID")
    orgs = _gql("query { account { organizations { id name } } }")["account"]["organizations"]
    if len(orgs) != 1:
        raise PublishError(f"{len(orgs)} organisations Buffer : renseigner BUFFER_ORGANIZATION_ID dans .env")
    return orgs[0]["id"]


def channel_id(org: str) -> str:
    """BUFFER_CHANNEL_ID, sinon l'unique canal TikTok de l'organisation."""
    if config.env("BUFFER_CHANNEL_ID"):
        return config.env("BUFFER_CHANNEL_ID")
    chans = _gql('query { channels(input: { organizationId: "%s" }) { id name service } }' % org)["channels"]
    found = [c for c in chans if str(c["service"]).lower() == "tiktok"]
    if len(found) != 1:
        raise PublishError(f"{len(found)} canal(aux) TikTok trouvé(s) : renseigner BUFFER_CHANNEL_ID dans .env")
    return found[0]["id"]


def upload(path: Path, org: str) -> str:
    """Téléverse la vidéo (un seul envoi, ≤ 100 Mo) chez Buffer ; renvoie l'id d'asset une fois `ready`."""
    b64 = lambda text: base64.b64encode(text.encode()).decode()
    asset = _http("POST", UPLOAD, data=path.read_bytes(), timeout=(10, 600), headers={
        "Authorization": f"Bearer {_key()}", "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream",
        "Upload-Length": str(path.stat().st_size),
        "Upload-Metadata": f"filename {b64(path.name)},organizationId {b64(org)}"}).json()
    wait = 5
    while asset.get("status") != "ready":
        if asset.get("status") == "failed":
            raise PublishError("Buffer n'a pas pu lire la vidéo (asset en échec)")
        time.sleep(wait)
        wait = min(wait * 2, 60)
        edges = _gql('query { assets(input: { organizationId: "%s", ids: ["%s"] }) { edges { node { id status } } } }'
                     % (org, asset["id"]))["assets"]["edges"]
        if not edges:
            raise PublishError("asset Buffer introuvable après l'envoi")
        asset = edges[0]["node"]
    return asset["id"]


def with_cover_frame(bdir: Path) -> Path:
    """Copie de `out.mp4` dont la 1re image (1/30 s) est `tiktok_cover.jpg` : le réglage `thumbnailOffset: 0` de Buffer
    en fait la couverture TikTok (l'API n'accepte pas d'image). Sans couverture, renvoie `out.mp4` tel quel."""
    cover, video = tiktok_cover_path(bdir), bdir / "out.mp4"
    if not cover.exists():
        return video
    out = bdir / "out_tiktok.mp4"
    graph = "[1:v]scale=iw:ih,setsar=1,format=yuv420p[c];[0:v][c]overlay=0:0:enable='lt(t,0.02)'[v]"
    r = subprocess.run(["ffmpeg", "-y", "-i", str(video), "-i", str(cover), "-filter_complex", graph, "-map", "[v]", "-map", "0:a?",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", str(out)],
                       capture_output=True, text=True)
    if r.returncode:
        raise PublishError(f"ffmpeg (couverture TikTok) : {r.stderr[-300:]}")
    return out


def _input(script: VideoScript, channel: str, asset_id: str, at: datetime) -> str:
    """Corps `createPost` : programmé à `at`, envoi automatique, label « contenu généré par IA » désactivé (décision d'Olivier)."""
    return (f"text: {json.dumps(tiktok_caption(script), ensure_ascii=False)}, channelId: {json.dumps(channel)}, "
            f"schedulingType: automatic, mode: customScheduled, needsApproval: false, "
            f'dueAt: "{at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")}", '
            f"assets: [{{ video: {{ id: {json.dumps(asset_id)}, metadata: {{ thumbnailOffset: 0 }} }} }}], metadata: {{ tiktok: {{ isAiGenerated: false }} }}")


def send(script: VideoScript, bdir: Path, at: datetime, dry: bool = False, force: bool = False) -> str:
    """Programme le Short sur TikTok ; renvoie un texte (id du post Buffer). `published.json` évite les doublons."""
    state_path = bdir / "published.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    if state.get("tiktok") and not force:
        return f"déjà programmé ({state['tiktok']}) — --force pour republier"
    if dry:
        return "[dry] " + _input(script, "<canal TikTok>", "<asset>", at)
    org = organization()
    asset_id = upload(with_cover_frame(bdir), org)
    out = _gql("mutation { createPost(input: { %s }) { ... on PostActionSuccess { post { id dueAt } } "
               "... on MutationError { message } } }" % _input(script, channel_id(org), asset_id, at))["createPost"]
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
