"""Tokenisation partagée (lint, alignement, sous-titres)."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

NBSP = "\u00a0"
_ATTACH = {":", ";", "?", "!", "»"}
_DASHES = {"—", "–", "-", "--"}


def normalize(token: str) -> str:
    """minuscules, sans accents ni ponctuation (utilisé des deux côtés de l'alignement)."""
    t = unicodedata.normalize("NFKD", token.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", t)


@dataclass
class Token:
    text: str            # forme affichée (ponctuation attachée)
    norm: str            # forme normalisée pour l'alignement
    pause_after: bool = False


def tokenize(text: str) -> list[Token]:
    out: list[Token] = []
    for raw in text.split():
        if raw in _DASHES:
            if out:
                out[-1].pause_after = True
            continue
        if not any(c.isalnum() for c in raw):
            if out:
                out[-1].text += (NBSP + raw) if raw in _ATTACH else raw
                out[-1].pause_after = True
            continue
        out.append(Token(raw, normalize(raw)))
    for t in out:
        if t.text and t.text[-1] in ".,;:!?…":
            t.pause_after = True
    return out


def count_words(text: str) -> int:
    return len(tokenize(text))


# --- élisions et nombres (appariement voix ↔ ASR) ----------------------------------------------
_ELISION = re.compile(r"^(?:qu|jusqu|lorsqu|puisqu|[ldjmtsnc])['’]", re.IGNORECASE)


def strip_elision(raw: str) -> str:
    """« L'attestation » → « attestation » (l', d', j', qu'… collés au mot : la forme normalisée n'est plus le mot seul)."""
    return _ELISION.sub("", raw)


_UNITS = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", "onze", "douze",
          "treize", "quatorze", "quinze", "seize", "dix-sept", "dix-huit", "dix-neuf"]
_TENS = {20: "vingt", 30: "trente", 40: "quarante", 50: "cinquante", 60: "soixante"}


def _below_100(n: int) -> list[str]:
    if n < 20:
        return _UNITS[n].split("-")
    if n >= 80 and n < 100 and n != 80:
        return ["quatre", "vingt", *_below_100(n - 80)]
    if n == 80:
        return ["quatre", "vingt"]
    tens, unit = (n // 10) * 10, n % 10
    if tens >= 70:                                     # 70-79 = soixante + 10-19
        return ["soixante", *(["et"] if unit == 1 else []), *_below_100(n - 60)]
    if unit == 0:
        return [_TENS[tens]]
    return [_TENS[tens], *(["et"] if unit == 1 else []), *_UNITS[unit].split("-")]


def french_number_words(n: int) -> list[str]:
    """0 à 9999 en mots français, un mot par élément (« 123 » → cent, vingt, trois). Hors plage : []."""
    if not 0 <= n <= 9999:
        return []
    out: list[str] = []
    th, rest = divmod(n, 1000)
    if th:
        out += (["mille"] if th == 1 else [*french_number_words(th), "mille"])
    hu, rest = divmod(rest, 100)
    if hu:
        out += (["cent"] if hu == 1 else [*_below_100(hu), "cent"])
    if rest or not out:
        out += _below_100(rest)
    return out


_NUM_TOKEN = re.compile(r"^(\d{1,4})(h|€|%|e|er|ème)?$", re.IGNORECASE)
_SYMBOLS = {"€": ["euros"], "%": ["pourcent"], "h": ["heures"]}


def spoken_forms(raw: str) -> list[str]:
    """Mot ASR → mots tels que la VOIX les dit (« 120 » → cent vingt ; « 320€ » → trois cent vingt euros).
    Un mot sans chiffre est renvoyé tel quel."""
    s = raw.strip()
    if s in _SYMBOLS:
        return list(_SYMBOLS[s])
    m = _NUM_TOKEN.match(s.replace(" ", "").replace(" ", ""))
    if not m:
        return [raw]
    words = french_number_words(int(m.group(1)))
    suffix = (m.group(2) or "").lower()
    return (words + _SYMBOLS.get(suffix, [])) if words else [raw]
