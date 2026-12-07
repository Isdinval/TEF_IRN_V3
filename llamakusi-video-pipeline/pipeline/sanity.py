"""Contrôle des timings de mots contre l'AUDIO RÉEL, avec repli automatique.

Pourquoi : l'ASR peut renvoyer des timestamps faux alors que le texte s'apparie bien (couverture 100 %). Résultat
constaté (short-25) : la voix parle, mais les sous-titres s'arrêtent, puis reviennent tous d'un coup. Seul le signal
audio permet de le voir : on détecte les zones de parole (énergie) et on vérifie que chaque mot est dit là où il
est affiché. Sinon, repli : les mots sont répartis sur les seules zones de parole (précision ~±150 ms).
"""
from __future__ import annotations

import copy
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .align import Word

FRAME_S = 0.02
MERGE_GAP_S = 0.18            # silences plus courts que ça = respiration dans la phrase, pas une coupure
MIN_SPEECH_S = 0.08
LEAD_S, HOLD_S = 0.05, 0.30   # fenêtre d'affichage d'un mot : [début − LEAD, fin + HOLD] (cf. timeline)
MAX_UNCOVERED_S = 0.45        # parole sans aucun sous-titre au-delà : défaut visible
MAX_WORDS_PER_S = 8           # > 8 mots démarrant en 1 s : mots entassés (débit normal ≈ 3,2 mots/s)


@dataclass
class SyncResult:
    words: list[Word]
    issues: list[str] = field(default_factory=list)     # défauts constatés AVANT réparation
    repaired: bool = False
    ok: bool = True


def speech_intervals(path: Path) -> list[tuple[float, float]]:
    """Zones de parole d'un WAV PCM 16 bits (énergie par trames de 20 ms, seuil relatif à la voix)."""
    with wave.open(str(path), "rb") as w:
        sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError(f"WAV 16 bits attendu ({path})")
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float64)
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    hop = max(1, int(sr * FRAME_S))
    frames = len(data) // hop
    if frames == 0:
        return []
    rms = np.sqrt((data[: frames * hop].reshape(frames, hop) ** 2).mean(axis=1))
    active = rms > max(np.percentile(rms, 95) * 0.06, 30.0)
    spans: list[list[float]] = []
    start = None
    for i, a in enumerate(list(active) + [False]):
        if a and start is None:
            start = i
        elif not a and start is not None:
            spans.append([start * FRAME_S, i * FRAME_S])
            start = None
    merged: list[list[float]] = []
    for s, e in spans:
        if merged and s - merged[-1][1] < MERGE_GAP_S:
            merged[-1][1] = e
        else:
            merged.append([s, e])
    return [(s, e) for s, e in merged if e - s >= MIN_SPEECH_S]


def check_timings(words: list[Word], speech: list[tuple[float, float]]) -> list[str]:
    """Défauts de synchronisation visibles. Liste vide = les sous-titres suivent la voix."""
    issues: list[str] = []
    wins = sorted((w.start - LEAD_S, w.end + HOLD_S) for w in words)
    for s, e in speech:                                       # 1. voix sans sous-titre
        cur = s
        for a, b in wins:
            if b <= cur:
                continue
            if a >= e:
                break
            if a > cur and a - cur > MAX_UNCOVERED_S:
                issues.append(f"voix sans sous-titre de {cur:.1f}s à {a:.1f}s")
            cur = max(cur, b)
            if cur >= e:
                break
        if cur < e and e - cur > MAX_UNCOVERED_S:
            issues.append(f"voix sans sous-titre de {cur:.1f}s à {e:.1f}s")
    for w in words:                                           # 2. mot affiché dans le silence
        dur = w.end - w.start
        if dur < 0.25:
            continue
        said = sum(max(0.0, min(w.end, e) - max(w.start, s)) for s, e in speech)
        if said < 0.25 * dur:
            issues.append(f"« {w.text.strip(' .,;:!?…')} » affiché de {w.start:.1f}s à {w.end:.1f}s, en plein silence")
    starts = [w.start for w in words]                          # 3. mots entassés
    j = 0
    for i in range(len(starts)):
        while starts[i] - starts[j] > 1.0:
            j += 1
        if i - j + 1 > MAX_WORDS_PER_S:
            issues.append(f"{i - j + 1} mots entassés en 1 s vers {starts[i]:.1f}s")
            break
    return issues


def vad_timings(words: list[Word], speech: list[tuple[float, float]]) -> list[Word]:
    """Repli : les mots sont répartis (au prorata de leur longueur) sur le seul temps de parole détecté."""
    if not words or not speech:
        return words
    total = sum(e - s for s, e in speech)
    weights = [len(w.norm) + 1 for w in words]
    wsum = float(sum(weights))

    def at(x: float) -> tuple[float, int]:                    # x = secondes de PAROLE écoulées → (temps réel, zone)
        for k, (s, e) in enumerate(speech):
            if x <= e - s or k == len(speech) - 1:
                return s + min(x, e - s), k
            x -= e - s
        return speech[-1][1], len(speech) - 1

    acc = 0.0
    for w, wt in zip(words, weights):
        span = total * wt / wsum
        start, zone = at(acc)
        end, zone_end = at(acc + span * 0.9)
        w.start, w.end, w.sim = start, (end if zone_end == zone else speech[zone][1]), 0.0
        acc += span
    return words


def verify_and_repair(words: list[Word], voice: Path) -> SyncResult:
    """Contrôle `words` contre `voice` ; si défaut, tente le repli VAD (accepté seulement s'il corrige tout)."""
    speech = speech_intervals(voice)
    issues = check_timings(words, speech)
    if not issues:
        return SyncResult(words)
    alt = vad_timings(copy.deepcopy(words), speech)
    if check_timings(alt, speech):
        return SyncResult(words, issues, repaired=False, ok=False)
    return SyncResult(alt, issues, repaired=True, ok=True)
