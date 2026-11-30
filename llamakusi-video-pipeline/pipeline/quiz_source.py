"""Shorts « Quiz » (pilier G) : 1 Short = 1 question réelle de CO ou de CE déjà en base.

CO : table co_scenario_questions (+ co_scenarios) ; l'extrait audio PROPRE à la question (audio_url ≠ audio du sujet) est
     joué tel quel (bloc `clip`), jamais re-synthétisé. CE : phrase à trous de ce_scenarios.texte (« (n) » = lacune n).
Écrit scripts/<id>.yaml en `status: draft` (validation humaine GATE 1 comme tout script) ; aucun fait à sourcer (pas de claim).
"""
from __future__ import annotations

import re
import tempfile
from pathlib import Path

import requests
import yaml

from . import audio, config
from .supabase_source import _PREFIX, _base_url, _headers

MAX_CLIP_S = 22.0                        # extrait CO : au-delà, le Short dépasse ~35 s
_SENTENCE = re.compile(r"(?<=[.!?…])\s+")
_GAP = re.compile(r"_{3,}\s*\((\d+)\)")


def _get(table: str, params: dict) -> list[dict]:
    r = requests.get(f"{_base_url()}/rest/v1/{table}", headers=_headers(), params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def _options(row: dict) -> tuple[list[str], str]:
    opts = [_PREFIX.sub("", str(o)).strip() for o in row["options"]][:4]
    letter = str(row["correct_answer"]).strip().upper()[:1]
    if letter not in "ABCD" or "ABCD".index(letter) >= len(opts):
        raise ValueError(f"correct_answer inexploitable : {row['correct_answer']!r}")
    return opts, letter


def _short(text: str, max_words: int = 24) -> str:
    text = re.sub(r"\s+", " ", text.replace("«", "").replace("»", "").replace('"', "")).strip()
    first = _SENTENCE.split(text)[0]
    return first if len(text.split()) > max_words else text


def clip_seconds(url: str) -> float:
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "c.mp3"
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        f.write_bytes(r.content)
        return audio.probe_duration(f)


def next_id(scripts_dir: Path) -> str:
    nums = [int(m.group(1)) for p in Path(scripts_dir).glob("short-*.yaml") if (m := re.match(r"short-(\d+)$", p.stem))]
    return f"short-{max(nums, default=0) + 1:02d}"


def _common(script_id: str, kind: str, level: str, title: str, keyword: str, answer: str, desc: str,
            tags: list[str], hashtags: list[str], thumb: str, q: dict, scenario_id: str, blocks: list[dict]) -> dict:
    return {
        "id": script_id, "format": "short", "status": "draft", "pillar": "G", "product": "tef_irn",
        "hook_formula": "in_medias_res", "accent": "indigo", "title": title,
        "thumbnail": {"text": thumb, "badge": level},
        "publish": {"keyword": keyword, "answer": answer, "description": desc, "tags": tags, "hashtags": hashtags},
        "quiz": {"kind": kind, "question_id": q["id"], "scenario_id": scenario_id},
        "cta_overlay": "Lien en bio", "blocks": blocks, "claims": [],
    }


CHOOSE = "À toi de choisir : A, B, C ou D ?"


def _badge(epreuve: str, level: str) -> str:
    """Badge jaune sur 2 lignes : « TEF IRN · niveau » puis l'épreuve (lisible sans connaître la marque)."""
    return f"TEF IRN · {level}\nCompréhension {epreuve}"


def _blocks(hook: dict, payoff: str, loop: str, card: dict, badge: str) -> list[dict]:
    """Gabarit commun à toutes les épreuves : la question EST l'accroche (aucune introduction parlée), badge jaune
    « épreuve · niveau », consigne écrite dans la carte, puis choix, réponse avec preuve, boucle sur la carte initiale."""
    return [
        {"id": "hook", **hook, "mascot": "perplexe", "overlay": badge, "card": {"kind": "question", "data": card}},
        {"id": "build", "voice": CHOOSE, "mascot": "reflechit", "card_from": "hook", "card_state": "initial",
         "visual_note": "Même carte, sans le rappel sous la carte (place libre pour les sous-titres)."},
        {"id": "payoff", "voice": payoff, "mascot": "victorieux", "card_from": "hook", "card_state": "revealed",
         "visual_note": "Bonne réponse surlignée."},
        {"id": "loop", "voice": loop, "mascot": "heureux", "overlay": badge, "card_from": "hook", "card_state": "plain",
         "visual_note": "Retour à la carte initiale."},
    ]


def build_co(question_id: str, script_id: str, max_clip: float = MAX_CLIP_S) -> dict:
    rows = _get("co_scenario_questions", {"select": "*,co_scenarios(*)", "id": f"eq.{question_id}"})
    if not rows:
        raise RuntimeError(f"question CO {question_id} introuvable")
    q = rows[0]
    sc = q["co_scenarios"]
    if not sc.get("is_active"):
        raise RuntimeError("sujet CO inactif")
    clip = q.get("audio_url")
    if not clip or clip == sc.get("audio_url"):
        raise RuntimeError("cette question n'a pas d'extrait propre (audio = sujet entier, trop long pour un Short)")
    secs = clip_seconds(clip)
    if secs > max_clip:
        raise RuntimeError(f"extrait de {secs:.1f}s > {max_clip:.0f}s")
    opts, letter = _options(q)
    level = sc["level"]
    answer_opt = opts["ABCD".index(letter)]
    expl = _short(q.get("explanation") or "")
    payoff = f"La réponse : {answer_opt}." + (f" On l'entend : {expl}" if expl else "")
    card = {"label": "Écoute, puis choisis", "note": "Active le son", "question": q["question"].strip(),
            "choices": opts, "correct": letter}
    blocks = _blocks({"clip": clip, "voice": "", "visual_note": f"L'extrait audio ({secs:.0f} s) démarre dès la 1re image."},
                     payoff, "Tu avais compris ? Réécoute encore une fois…", card, _badge("orale", level))
    d = _common(script_id, "co", level, f"TEF IRN compréhension orale {level} : tu comprends ?",
                "TEF IRN compréhension orale", f"{q['question'].strip()} Réponse : {answer_opt}.",
                f"Une vraie question de compréhension orale niveau {level} du TEF IRN : écoute l'extrait, choisis A, B, C ou D. "
                "Les autres questions de ce sujet sont sur LlamaKusi.",
                ["TEF IRN compréhension orale", f"compréhension orale {level}", "TEF IRN", f"TEF IRN {level}",
                 "test de français", "écouter le français", "naturalisation 2026"],
                ["TEFIRN", "ComprehensionOrale", "ApprendreLeFrancais"], "Tu comprends *ça* ?", q, sc["id"], blocks)
    return d


def _trim_after_gap(sentence: str, max_words: int = 18) -> str:
    """Phrase longue : on coupe à la 1re virgule APRÈS la lacune (la suite n'aide pas à répondre) et on ajoute « … »."""
    if len(sentence.split()) <= max_words:
        return sentence
    gap = sentence.index("_____")
    cut = sentence.find(",", gap)
    return sentence[:cut] + "…" if cut != -1 else sentence


def _gap_sentence(texte: str, order: int, answers: dict[int, str]) -> str:
    """Phrase contenant la lacune `order` ; les autres lacunes de la phrase sont remplies avec leur bonne réponse."""
    for sent in _SENTENCE.split(texte.replace("\n", " ")):
        nums = [int(n) for n in _GAP.findall(sent)]
        if order in nums:
            return _GAP.sub(lambda m: "_____" if int(m.group(1)) == order else answers.get(int(m.group(1)), "…"), sent).strip()
    raise RuntimeError(f"lacune ({order}) introuvable dans le texte")


def build_ce(question_id: str, script_id: str) -> dict:
    rows = _get("ce_scenario_questions", {"select": "*,ce_scenarios(*)", "id": f"eq.{question_id}"})
    if not rows:
        raise RuntimeError(f"question CE {question_id} introuvable")
    q = rows[0]
    sc = q["ce_scenarios"]
    if not sc.get("is_active") or sc.get("format") != "trous":
        raise RuntimeError("seul le format CE « trous » est géré (sujet actif requis)")
    siblings = _get("ce_scenario_questions", {"select": "order_index,options,correct_answer", "scenario_id": f"eq.{sc['id']}"})
    answers = {}
    for s in siblings:
        o, l = _options(s)
        answers[s["order_index"]] = o["ABCD".index(l)]
    opts, letter = _options(q)
    sentence = _trim_after_gap(_gap_sentence(sc["texte"], q["order_index"], answers))
    if len(sentence.split()) > 32:
        raise RuntimeError(f"phrase de {len(sentence.split())} mots : trop longue pour un Short")
    level = sc["level"]
    answer_opt = opts["ABCD".index(letter)]
    expl = _short(q.get("explanation") or "")
    card = {"label": "Complète la phrase : quel mot manque ?", "question": sentence, "choices": opts, "correct": letter}
    blocks = _blocks({"voice": sentence.replace("_____", "blanc"),
                      "visual_note": "La phrase est lue dès la 1re image, la lacune dite « blanc »."},
                     f"La réponse : {answer_opt}. {expl}".strip(), "Tu avais trouvé ? Relis la phrase…", card,
                     _badge("écrite", level))
    return _common(script_id, "ce", level, f"TEF IRN compréhension écrite {level} : quel mot ?",
                   "TEF IRN compréhension écrite", f"« {sentence.replace('_____', answer_opt)} » : le mot juste est « {answer_opt} ».",
                   f"Une vraie question de compréhension écrite niveau {level} du TEF IRN : trouve le mot qui manque. "
                   "Le texte complet et les autres questions sont sur LlamaKusi.",
                   ["TEF IRN compréhension écrite", f"compréhension écrite {level}", "TEF IRN", f"TEF IRN {level}",
                    "test de français", "grammaire française", "naturalisation 2026"],
                   ["TEFIRN", "ComprehensionEcrite", "ApprendreLeFrancais"], "Quel *mot* manque ?", q, sc["id"], blocks)


_FORMULAS = ["curiosity_gap", "direct_promise"]      # accroches de quiz : promesse / curiosité (le lint impose la rotation)


def _hook_formula(script_id: str, scripts_dir: Path) -> str:
    """Formule différente de celle du Short précédent (règle lint : deux Shorts consécutifs ne partagent pas la leur)."""
    prev = None
    for p in sorted(Path(scripts_dir).glob("short-*.yaml")):
        if p.stem < script_id:
            prev = yaml.safe_load(p.read_text(encoding="utf-8")).get("hook_formula")
    return next((f for f in _FORMULAS if f != prev), _FORMULAS[0])


def write(script: dict, scripts_dir: Path) -> Path:
    path = Path(scripts_dir) / f"{script['id']}.yaml"
    if path.exists():
        raise FileExistsError(f"{path} existe déjà (choisir un autre --id)")
    script["hook_formula"] = _hook_formula(script["id"], scripts_dir)
    path.write_text(yaml.safe_dump(script, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    return path
