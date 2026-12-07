"""Test manuel de prononciation TTS : TEF IRN, TCF IRN, LlamaKusi.

Génère la même phrase avec plusieurs graphies phonétiques (variantes) et plusieurs prises,
dans build/tts_test/, puis (option --asr) affiche la transcription de chaque audio.

Usage (depuis llamakusi-video-pipeline/, GEMINI_API_KEY dans l'environnement) :
    python tools/tts_pronunciation_test.py                 # 4 variantes x 3 prises = 12 appels
    python tools/tts_pronunciation_test.py --takes 1       # test rapide
    python tools/tts_pronunciation_test.py --asr           # + transcription de contrôle
    python tools/tts_pronunciation_test.py --only A C      # certaines variantes seulement

Il faut ÉCOUTER les fichiers : la transcription ASR est un indice, pas un verdict.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import config, tts  # noqa: E402

SENTENCE = "Pour préparer le TEF IRN ou le TCF IRN, entraîne-toi avec LlamaKusi."

# variante -> {texte affiché: texte envoyé au TTS}. "0" = témoin sans substitution.
VARIANTS: dict[str, dict[str, str]] = {
    "0": {},
    "A": {"TEF": "Té-Eu-Èf", "TCF": "Té-Cé-Èf", "IRN": "I-Èr-Èn", "LlamaKusi": "Lama Kou-Si"},
    "B": {"TEF": "T E F", "TCF": "T C F", "IRN": "I R N", "LlamaKusi": "Lama Kou Si"},
    "C": {"TEF": "Té Eu Èf", "TCF": "Té Cé Èf", "IRN": "I Èr Èn", "LlamaKusi": "Lama Kousi"},
}


def apply(text: str, table: dict[str, str]) -> str:
    for src, dst in table.items():
        text = text.replace(src, dst)
    return text


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--takes", type=int, default=3, help="prises par variante (la voix varie d'un appel à l'autre)")
    ap.add_argument("--only", nargs="*", choices=list(VARIANTS), help="variantes à tester")
    ap.add_argument("--asr", action="store_true", help="transcrit chaque audio (1 appel ASR de plus par fichier)")
    args = ap.parse_args()

    out_dir = config.BUILD_DIR / "tts_test"
    out_dir.mkdir(parents=True, exist_ok=True)
    chosen = args.only or list(VARIANTS)
    print(f"Modèle {config.TTS_MODEL} · voix {config.TTS_VOICE} · {len(chosen) * args.takes} appels TTS")

    for name in chosen:
        spoken = apply(SENTENCE, VARIANTS[name])
        print(f"\n[{name}] {spoken}")
        for take in range(1, args.takes + 1):
            path = out_dir / f"{name}_{take}.wav"
            tts.synthesize(spoken, path)
            line = f"  prise {take} → {path.relative_to(ROOT)}"
            if args.asr:
                from pipeline import asr
                words = asr.transcribe_words(path)
                line += "\n    ASR : " + " ".join(w["text"] for w in words)
            print(line)

    print(f"\nÉcoute les fichiers de {out_dir.relative_to(ROOT)} et note la variante qui gagne.")


if __name__ == "__main__":
    main()
