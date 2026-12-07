"""Sous-titres .srt : `words.json` (texte du script + timings) → cues → traductions (skill Claude) → fichiers .srt.

Choix :
- les cues suivent les PHRASES (pas le karaoké 2-3 mots de l'image) : une traduction mot à mot n'aurait pas de sens ;
- la traduction est faite par le skill Claude « llamakusi-sous-titres » (une langue = un tableau de cues, contexte complet) ;
- les timings sont ceux de la cue française, jamais recalculés ;
- une traduction est valable tant que le texte français n'a pas changé (clé) ; `--dry` = traduction factice, sans fichier.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import config
from .align import Word

_STRONG = (".", "?", "!", "…")
_SOFT = (",", ";", ":")
SOFT_MIN_WORDS, HARD_MAX_WORDS, MAX_CHARS_LINE = 6, 12, 42
MIN_DUR, HOLD = 1.0, 0.3            # durée mini d'une cue ; maintien après le dernier mot (si la place le permet)


@dataclass
class Cue:
    text: str
    start: float
    end: float


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u00a0", " ")).strip()


def load_words(path: Path) -> list[Word]:
    return [Word(**d) for d in json.loads(Path(path).read_text(encoding="utf-8"))]


def build_cues(words: list[Word]) -> list[Cue]:
    """Coupe aux fins de phrase ; aux virgules/tirets si la cue est déjà longue ; plafond dur en mots."""
    groups: list[list[Word]] = []
    cur: list[Word] = []
    for i, w in enumerate(words):
        cur.append(w)
        last_of_block = i + 1 == len(words) or words[i + 1].block != w.block
        t = w.text.rstrip()
        cut = (t.endswith(_STRONG) or last_of_block
               or (len(cur) >= SOFT_MIN_WORDS and (t.endswith(_SOFT) or w.pause_after))
               or len(cur) >= HARD_MAX_WORDS)
        if cut:
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    cues = [Cue(_clean(" ".join(w.text for w in g)), g[0].start, g[-1].end) for g in groups]
    for k, c in enumerate(cues):                       # maintien / durée mini sans chevaucher la suivante
        limit = cues[k + 1].start if k + 1 < len(cues) else c.end + HOLD
        c.end = min(max(c.end + HOLD, c.start + MIN_DUR), max(limit, c.end))
    return cues


# --- traduction : faite HORS pipeline par le skill Claude « llamakusi-sous-titres » ---------------
REQUEST_FILE = "subs_to_translate.json"      # demande écrite par `subs` (cues françaises + langues manquantes + clé de chaque langue)


def _sha(*parts: str) -> str:
    return hashlib.sha1("\x1f".join(parts).encode("utf-8")).hexdigest()


def translation_key(texts: list[str], lang: str) -> str:
    """Empreinte du texte français + langue : une traduction dont la clé diffère est périmée (script modifié)."""
    return _sha(json.dumps(texts, ensure_ascii=False), lang)


def translate(texts: list[str], lang: str, cache_dir: Path, *, dry: bool = False) -> list[str] | None:
    """Traduction déposée par le skill dans `translation.<lang>.json` ({"key", "texts"}). None si absente, périmée ou de
    mauvaise longueur : la langue est alors « manquante » (voir `generate`). `--dry` = traduction factice, sans fichier."""
    if lang == "fr":
        return texts
    if dry:
        return [f"[{lang}] {t}" for t in texts]
    path = cache_dir / f"translation.{lang}.json"
    if not path.exists():
        return None
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None
    out = obj.get("texts")
    if obj.get("key") != translation_key(texts, lang) or not isinstance(out, list) or len(out) != len(texts):
        return None
    return [_clean(x) for x in out]


def _write_request(build_dir: Path, texts: list[str], missing: list[str]) -> None:
    path = build_dir / REQUEST_FILE
    if not missing:
        path.unlink(missing_ok=True)
        return
    req = {"cues": [{"i": i, "fr": t} for i, t in enumerate(texts, 1)],
           "langs": {lang: {"name": config.SUB_LANG_NAMES.get(lang, lang), "key": translation_key(texts, lang)} for lang in missing}}
    path.write_text(json.dumps(req, ensure_ascii=False, indent=1), encoding="utf-8")


# --- SRT -------------------------------------------------------------------------------------
def _wrap(text: str, lang: str) -> str:
    """≤ 2 lignes. CJK : ~20 caractères par ligne, sans espaces ; autres : 42."""
    if lang.startswith("zh"):
        return text if len(text) <= 20 else "\n".join([text[:len(text) // 2 + len(text) % 2], text[len(text) // 2 + len(text) % 2:]])
    if len(text) <= MAX_CHARS_LINE:
        return text
    words, best, mid = text.split(), None, len(text) / 2
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        score = abs(len(a) - mid)
        if best is None or score < best[0]:
            best = (score, a, b)
    return f"{best[1]}\n{best[2]}" if best else text


def _ts(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def to_srt(cues: list[Cue], texts: list[str], lang: str) -> str:
    blocks = [f"{i}\n{_ts(c.start)} --> {_ts(c.end)}\n{_wrap(t, lang)}\n"
              for i, (c, t) in enumerate(zip(cues, texts), 1)]
    return "\n".join(blocks)


def generate(build_dir: Path, langs: list[str], *, dry: bool = False) -> tuple[list[Path], list[str]]:
    """Écrit build/<id>/subs.fr.srt (toujours) + subs.<lang>.srt pour chaque langue DÉJÀ traduite. Renvoie (fichiers écrits,
    langues manquantes) ; pour celles-ci, écrit `subs_to_translate.json` (à traduire avec le skill llamakusi-sous-titres)
    et supprime un ancien .srt devenu périmé."""
    words_path = build_dir / "words.json"
    if not words_path.exists():
        raise FileNotFoundError(f"{words_path} introuvable : lancer d'abord `python cli.py build <id>`")
    cues = build_cues(load_words(words_path))
    fr = [c.text for c in cues]
    written, missing = [], []
    for lang in ["fr", *[x for x in langs if x != "fr"]]:
        path = build_dir / f"subs.{lang}.srt"
        texts = translate(fr, lang, build_dir, dry=dry)
        if texts is None:
            missing.append(lang)
            path.unlink(missing_ok=True)
            continue
        path.write_text(to_srt(cues, texts, lang), encoding="utf-8")
        written.append(path)
    if not dry:
        _write_request(build_dir, fr, missing)
    return written, missing
