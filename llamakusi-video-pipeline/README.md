# llamakusi-video-pipeline

> **Toutes les commandes, leur rôle et le workflow : voir [DOCUMENTATION.md](DOCUMENTATION.md).**

Pipeline de création des vidéos de la chaîne **La Naturalisation avec LlamaKusi** (Shorts 9:16 d'abord).
Sous-dossier autonome de `TEF_IRN_V3` : Python, aucune dépendance avec l'app Next.js.

```
scripts/*.yaml ──lint──▶ TTS (1 appel) ──▶ ASR mots ──▶ alignement ──▶ timeline.json + PNG ──▶ ffmpeg ──▶ out.mp4
   (GATE 1)                Gemini             Gemini      texte=script      calques Pillow        1 commande      (GATE 2 : téléphone)
                                                          timing=ASR
```

## Démarrage

```bash
cd llamakusi-video-pipeline
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt            # + ffmpeg installé sur la machine
cp .env.example .env                        # GEMINI_API_KEY, GEMINI_TTS_VOICE (voix du site), SUPABASE_ANON_KEY
python cli.py fetch-assets                  # polices (Google Fonts) + mascotte (Supabase Storage)
python cli.py lint --quiet                  # contrôle des scripts
python cli.py build short-03 --dry          # rendu SANS API : voix muette, timings estimés
python cli.py preview short-03              # planche contact build/short-03/preview.jpg
python cli.py build short-03                # vrai run : TTS → ASR → alignement → rendu
python -m pytest -q                         # tests
```

Fond : déposer `assets/backgrounds/short-loop-01.mp4`, `-02.mp4`… et `long-loop-01.mp4`… (boucles en rotation, voir DOCUMENTATION.md). Absents → halos générés.
Musique : déposer `assets/music/bed.wav` (30 s, générée avec le prompt de la stratégie). Absente → voix seule.

**Mode retro** (fond ville pixel art + mascotte animée sur la musique, Shorts et Longs) : `python cli.py build <id> --retro`
(actif par défaut ; `RETRO=0` dans `.env` pour le désactiver). Installation une fois : Node.js 18+, `cd retro && npm install`, `pip install -r retro/requirements.txt`.
Il faut une musique. Détails dans [`retro/README.md`](retro/README.md).

## Mode automatique (sans intervention)

`python cli.py auto` enchaîne tout le lot : `git pull`, approbation des scripts `draft` qui passent `lint --publish`, build, publication YouTube **programmée** sur les créneaux habituels (à partir de demain), archivage dans `scripts/OLD/`, commit et push. Un script en erreur est sauté et signalé, les autres continuent ; il est réessayé au cycle suivant. Au plus 4 publications par run (`--limit`) et arrêt dès que le quota API est atteint : le lot s'écoule sur 2 jours. `python cli.py auto --dry` montre le plan sans rien faire. Prévu pour une tâche planifiée Windows **quotidienne à 10h** (après la remise à zéro du quota) (détails dans `DOCUMENTATION.md`, section `auto`) ; `comment` tourne à part (tâche unique toutes les 15 min, pilotée par le registre Supabase : voir `DOCUMENTATION.md`, section `comment`). Reste manuel : la « Vidéo associée » dans Studio (l'API ne le permet pas).

## Aide-mémoire : routine de la semaine

Le lot (**7 Shorts** : piliers A, B, D, E, F + 2 Quiz CO/CE du pilier G) arrive de la tâche planifiée sous forme de patch.
Le format long est **en pause** (vues quasi nulles sur les longs publiés, 1 à 16 vues) : s'il revient un jour dans un lot,
le publier **en premier** (son URL sert de « vidéo associée » aux Shorts) — ses commandes restent inchangées ci-dessous.

```bash
# 1. Récupérer le lot (commiter d'abord tout changement local, sinon « does not match index »)
git pull
git am C:\Users\Olivi\Downloads\video-lot-AAAA-SWW.patch

# 2. Relire les scripts, puis valider (GATE 1)
python cli.py list                          # état de tous les scripts (draft / approved, vidéo générée ou non)
python cli.py lint --publish                # 0 erreur attendue : claims sourcées, cartes qui tiennent, ancres bien placées
python cli.py approve                       # approuve les drafts propres (`approve <id> --force` pour un cas précis)
git add -A ; git commit -m "approve lot SWW" ; git push

# 3. Fabriquer les vidéos (essai gratuit d'abord)
python cli.py week --dry                    # essai SANS API de tout le lot
python cli.py week short-NN short-NN short-NN short-NN short-NN short-NN short-NN --start JJ/MM
                                            # vrai TTS + ASR + rendu (+ long-NN en tête si le lot en contient un). Affiche [note] = coût TTS estimé et budget restant
# 4. Regarder chaque out.mp4 (cartes entières, sous-titres suivent la voix, boucle des Shorts = UNE phrase)
#    Un défaut → corriger le script ou le code, puis : python cli.py build <id> --force

# 5. Publier sur YouTube (créneaux : jours pairs 12h30, jours impairs 19h30 ; long d'abord s'il y en a un)
python cli.py publish short-NN --at "JJ/MM HH:MM" --platforms youtube --confirm-public     # un par Short
python cli.py captions <id>                 # seulement si l'envoi des sous-titres a échoué (403)

# 6. Textes Studio, miniatures, suivi
python cli.py studio --all --start JJ/MM    # build/<id>/studio.txt (titre, description, tags, playlist, vidéo associée, 1er commentaire)
git add youtube_ids.yaml ; git commit -m "ids YouTube lot SWW" ; git push

# 7. Une fois les vidéos PUBLIQUES (impossible de commenter une vidéo privée ou programmée)
python cli.py comment                       # état lu dans le registre Supabase (aucun appel YouTube) : en attente ? échu ? texte prévu
python cli.py comment --post --limit 3      # poste les vidéos échues (créneau passé, publiques, pas encore commentées), à contrôler sur YouTube ; puis sans --limit
python cli.py comment --sync                # une fois à la mise en service : aligne le registre sur YouTube
```

À la main dans YouTube Studio (l'API ne le permet pas) : régler la **« Vidéo associée »** de chaque Short (indiquée dans `studio.txt`), puis, une fois la vidéo publique, `python cli.py comment --post` (1er commentaire). L'épingler reste manuel et facultatif : l'API YouTube ne le permet pas.

Points d'attention :
- `.env` : `TTS_BUDGET_USD` = solde Gemini actuel (la `[note]` en déduit le reste ; Google ne donne pas le solde par l'API). Environ 0,005 $ par Short, 0,05 $ par long.
- Sous-titres : **ar + es** uniquement (l'anglais vient du doublage automatique de YouTube). Les traductions sont écrites dans chaque script (`blocks[].subs`), rien à faire à la main.
- Boucle des Shorts : `loop_sentence` = phrase entière, coupée entre la fin et le début de la vidéo ; le lint la vérifie.
- Messages du build : `[align] timestamps ASR aberrants corrigés` = l'ASR s'est trompé, c'est réparé automatiquement ; `LayoutOverflow` = un texte de carte est trop long (le message le cite) ; `alignement insuffisant` = réécouter `voice.wav` ou `--proportional`.
- Erreur 403 sur les sous-titres : relancer une fois `python cli.py publish-auth youtube` (droit `youtube.force-ssl`).

## Aide-mémoire : toutes les commandes

| Besoin | Commande |
|---|---|
| Préparer (une fois) | `python cli.py fetch-assets` · `python cli.py publish-auth youtube` |
| Nouveau script | `python cli.py new short-06 --pillar D [--product …] [--formula …]` (piliers : A, B, C — long, en pause —, D, E, F ; pour un Quiz pilier G, voir ci-dessous) |
| Nouveau Quiz CO/CE (pilier G) | `python cli.py quiz co\|ce <uuid-question> [--id short-NN]` |
| Contrôler | `python cli.py lint [--publish] [--quiet] [ids…]` |
| Approuver (GATE 1) | `python cli.py approve [ids…] [--force]` (sans id : approuve les drafts déjà sans erreur `lint --publish`) |
| Une vidéo, sans API | `python cli.py build <id> --dry` (voix muette) · `--no-bg` (fond noir, plus rapide) |
| Une vidéo, pour de vrai | `python cli.py build <id>` (TTS → ASR → alignement → rendu) |
| Une vidéo en mode retro | `python cli.py build <id> --retro` (Short ou Long ; ville pixel art, mascotte animée, miniatures assorties) |
| Aperçu | `python cli.py preview <id>` (planche contact `preview.jpg`) |
| Tout le lot | `python cli.py week [--dry] [--force] [ids…]` |
| Textes Studio | `python cli.py studio <id…>` ou `--all` |
| Miniatures | `python cli.py thumbnail <id…>` ou `--all` (`--retro` : fond ville pixel art) |
| Sous-titres | `python cli.py subs <id> [--langs ar,es] [--dry] [--force]` (défaut ar,es, pris dans `blocks[].subs`) · `python cli.py captions <id>` : renvoie les sous-titres d'une vidéo déjà publiée |
| 1er commentaire | `python cli.py comment [ids…]` : état lu dans le registre Supabase (aucun appel YouTube) · `--post [--limit N]` : poste `publish.first_comment` sur les vidéos échues · `--sync` : aligne le registre sur YouTube (mise en service). Tâche planifiée unique `comment_auto.bat`, toutes les 15 min de 11h à 21h : un passage sans vidéo échue ne coûte aucune unité de quota |
| Dossier d'envoi manuel | `python cli.py pack <id>` |
| Publication directe | `python cli.py publish <id> --platforms youtube --at "JJ/MM HH:MM" --dry` puis `--confirm-public` : YouTube est **programmé** (privé + `publishAt`, heure de Paris, `--at` obligatoire), avec miniature, playlist du pilier, « promotion rémunérée : non » et « IA : non » ; `--force` = doublon ; `publish-auth youtube` à relancer une fois pour le droit playlists |
| Vraies questions civiques | `python cli.py fetch-question <mot> [--limit 10]` |
| Tests | `python -m pytest -q` |

Champs `publish:` utiles dans un script : `keyword`, `answer`, `description`, `guide`, `tags`, `hashtags`, `playlist` (`start|tef|civique|regles|prefecture`, sinon selon le pilier),
`related` (Short → id du long à lier ; à défaut de Long dans le lot — cas par défaut depuis le lot 2026-S51 — un Long déjà publié dans `scripts/OLD/`, sinon un autre Short), `first_comment` (1er commentaire : accroche précise tirée de la vidéo + question fermée (A/B, oui/non, un chiffre, un mot) + consigne de réponse, unique par script, 200 caractères max, sans lien ni emoji, jamais « Toi, tu… » ; posté par `comment`, voir DOCUMENTATION.md).

## Options de `build`

| Commande | Effet |
|---|---|
| `build <id> --until tts\|asr\|align\|timeline\|render` | s'arrête après l'étape (cache par étape) |
| `build <id> --proportional` | vrai TTS, timings estimés (pas d'ASR) : repli si l'alignement échoue |
| `build <id> --force` | ignore le cache TTS/ASR (le cache est invalidé seul si le texte/la voix change) |
| `build <id> --placeholder-mascots` | silhouettes de test si les assets sont absents |
| `build <id> --retro` | fond ville pixel art + mascotte animée sur la musique (Short et Long ; un long de 5 min prend ≈ 35 min de rendu). Nuit pour les quiz, **jour** pour les piliers `RETRO_DAY_PILLARS` (B, C). Réglages : `RETRO`, `RETRO_REACT` (0,6), `RETRO_BROWSER` (Chrome) |
| `lint --publish` | règles de publication : claims reprises d'un guide publié (`source_guide`), cartes non `draft`, `status: approved` |
| `fetch-question <mot>` | liste de vraies questions de `civic_questions` (`reviewed = true`) |

## Contrat de script (`scripts/<id>.yaml`)

Un Short = 4 blocs `hook / build / payoff / loop`. Par bloc : `voice`, `mascot` (`perplexe|reflechit|victorieux|heureux`),
`overlay` (gros badge doré), `card` ou `card_from` (réutilise la carte d'un bloc précédent), `card_state` (`plain|revealed`).
`claims[]` = affirmations factuelles, chacune reprise d'un guide publié (`source_guide: <slug>`, vérifié par `lint --publish`). Le CTA n'est **jamais parlé** :
`cta_overlay` est un petit texte sur le dernier bloc.

## État (au 14/12/2026)

- ✅ Livré : Shorts 9:16 (boucle, CTA animé), cartes `question`, `compare`, `terms`, `text_annotated`, `plan`,
  format long 16:9 (L1 mise en page, L2 voix par segments en cache, L3 chapitres + `chapters.txt` + lint des longs),
  sous-titres `.srt` multilingues (`subs`), fond vidéo personnalisé (`--background`, boucle boomerang),
  mode `--retro` (ville pixel art nuit/jour, îlot andin, mascotte animée sur la musique, miniatures assorties),
  commande `approve` (GATE 1), date de publication auto-calculée dans `studio.txt` (lot : Long d'abord s'il y en a un, puis Shorts),
  Shorts Quiz pilier G (`cli.py quiz co|ce`, voir DOCUMENTATION.md § Shorts Quiz).
- 🔄 **Pivot (lot 2026-S51, 14/12/2026)** : le format long passe **en pause par défaut** (longs publiés à 1-16 vues) ; le
  lot hebdomadaire par défaut devient **7 Shorts** — A, B, D, E, F une fois chacun + G deux fois (1 Quiz CO + 1 Quiz CE).
  Le code et les commandes du format long restent intacts et se réactivent en ajoutant un `long-NN` au lot.
- ✅ Testé hors-ligne : schéma, lint, alignement (bruit ASR simulé), karaoké, timeline, rendu ffmpeg en `--dry`.
- ✅ Lots réels rendus et publiés sur YouTube, dernier en date : 2026-S50 (long-06 + short-25 à short-29), avec sous-titres ar/es, boucle en une phrase et garde-fous de rendu. Le lot 2026-S51 (short-30 à short-36, 7 Shorts, aucun long) est livré en scripts `draft` ; pas encore rendu ni publié.
- ⚠ À compléter : `short-23` et `short-24` n'ont pas encore `subs` ni `loop_sentence` (avertissements du lint) ; « Vidéo associée » reste manuelle dans Studio.

## Hypothèses à confirmer

- `heureux` → mascotte **`neutre`** (le repo n'a pas d'expression « heureux »). Changer dans `config.MASCOT_MOOD`.
- Voix : `Kore` par défaut → mettre celle utilisée sur le site dans `.env`.
- `SPEECH_WPS = 2.7` (mots/s) sert uniquement à estimer la durée avant TTS.
- Sous-titres karaoké en **Montserrat ExtraBold** (lisibilité) au lieu d'Inter Medium : à trancher (`layers.render_subs`).
- Clé Supabase : `SUPABASE_SERVICE_ROLE_KEY`, sinon `SUPABASE_ANON_KEY` (lecture seule, filtre `reviewed = true` toujours appliqué).

## Prochaines tâches

Voir `DOCUMENTATION.md` § 9 (ce qui n'existe pas encore). En tête : génération de scripts sourcés. Publication : `python cli.py publish <id> --dry` (voir DOCUMENTATION.md).

## LinkedIn (page LlamaKusi, via Buffer)

1. Une fois : dans Buffer, connecter la **page** LinkedIn LlamaKusi (`BUFFER_API_KEY` déjà dans `.env`).
2. Chaque semaine : le skill `llamakusi-linkedin-batch` écrit `linkedin/<AAAA-Sxx>.yaml` (synthèse des 7 Shorts) et le pousse sur `main`.
3. `cli.py auto` génère la couverture 1920×1080 de l'article (`article.cover` avec `tags`, sinon 1re slide ; Node requis comme pour les vidéos) et le carrousel PDF, puis programme les 2 posts, sans validation. L'article part d'abord ; le carrousel est programmé après sa publication (lien ajouté), au moins 4 jours plus tard, jamais le week-end. `python cli.py linkedin --dry` : PDF dans `build/linkedin/`, sans envoi.

Carrousel : style « Affiche », décor et couleurs de la saison de la date de publication (`SEASON` dans `.env` pour forcer), rendu en PDF par Chrome ou Edge headless (`CHROME_PATH` si introuvable). Dans le YAML : `*mot*` dans un titre pour le mettre en valeur, `kicker` (surtitre), `choices` (slide quiz).

L'« article » est un post long : Buffer ne publie pas les articles LinkedIn natifs.
