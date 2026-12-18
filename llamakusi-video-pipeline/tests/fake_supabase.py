"""Supabase simulé en mémoire pour les tests du registre : remplace `video_registry._rest` (aucun réseau).

Gère les seuls opérateurs PostgREST utilisés par le registre (eq., in., not.is.null) et échoue sur tout autre,
pour qu'une requête mal formée ne passe pas inaperçue."""
import copy

_DEFAULTS = {"youtube_id": None, "title": None, "publish_at": None, "public_at": None, "comment_status": "pending",
             "comment_id": None, "commented_at": None, "comment_attempts": 0, "next_retry_at": None, "last_error": None}
_IGNORED = {"select", "order", "on_conflict"}


def _match(row: dict, params: dict) -> bool:
    for k, v in params.items():
        if k in _IGNORED:
            continue
        if v.startswith("eq."):
            ok = str(row.get(k)) == v[3:]
        elif v.startswith("in.(") and v.endswith(")"):
            ok = str(row.get(k)) in v[4:-1].split(",")
        elif v == "not.is.null":
            ok = row.get(k) is not None
        else:
            raise AssertionError(f"opérateur PostgREST non géré par le faux : {k}={v}")
        if not ok:
            return False
    return True


class FakeSupabase:
    def __init__(self):
        self.videos: dict[str, dict] = {}
        self.captions: dict[tuple, dict] = {}
        self.calls: list[tuple] = []

    def __call__(self, method, table, params=None, json=None, prefer=None):
        params = params or {}
        self.calls.append((method, table, dict(params), json))
        store = self.videos if table == "youtube_videos" else self.captions
        if method == "GET":
            return [copy.deepcopy(r) for r in store.values() if _match(r, params)]
        if method == "DELETE":
            for key in [k for k, r in store.items() if _match(r, params)]:
                del store[key]
            return []
        if method == "PATCH":
            hit = [r for r in store.values() if _match(r, params)]
            for r in hit:
                r.update(json)
            return [copy.deepcopy(r) for r in hit] if prefer and "return=representation" in prefer else []
        if method == "POST":                                   # upsert (merge-duplicates)
            key = json["script_id"] if table == "youtube_videos" else (json["script_id"], json["lang"])
            if table == "youtube_videos":
                base = store.get(key) or {**_DEFAULTS, "created_at": json.get("updated_at"), "updated_at": json.get("updated_at")}
                store[key] = {**base, **json}
                store[key]["url"] = f"https://youtu.be/{json['youtube_id']}" if store[key].get("youtube_id") else None
            else:
                assert json["script_id"] in self.videos, "clé étrangère : la vidéo doit exister"
                store[key] = {**store.get(key, {}), **json}
            return []
        raise AssertionError(f"méthode non gérée : {method}")
