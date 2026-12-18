# Documentation — pipeline vidéo LlamaKusi

Toutes les commandes se lancent depuis le dossier `llamakusi-video-pipeline`, environnement conda activé.

---

## 1. Comprendre le pipeline en 30 secondes

```
scripts/short-03.yaml        ← LE SCRIPT (texte de la voix, mascotte, carte…) : écrit par vous / avec Claude
        │  lint              ← contrôle automatique (durée, CTA parlé, claims sourcées…)
        ▼
   TTS Gemini                ← voix (1 seul appel, intonation continue)          → voice.wav
        ▼
   ASR Gemini                ← ré-écoute la voix pour dater chaque mot            → words_asr.json
        ▼
   Alignement                ← texte = celui du script, horaires = ceux de l'ASR  → words.json
        ▼
   Timeline + calques PNG    ← cartes, sous-titres karaoké, mascotte, badge, CTA  → timeline.json
        ▼
   Fond animé + ffmpeg       ← assemble tout + musique                             → out.mp4
```

Chaque étape écrit son résultat dans `build\<id>\` : relancer une commande **ne refait pas** ce qui est déjà fait
(donc ne repaie pas l'API pour la voix si le texte n'a pas changé).

---

## 2. Qui écrit les scripts ? (réponse à « c'est automatique ? »)

**Aujourd'hui : c'est manuel. Le pipeline ne génère aucun script.**

- Les scripts sont des fichiers `scripts\*.yaml`. Les 6 premiers ont été convertis depuis votre document *Phase 0*.
- Le pipeline **lit** ces fichiers, les **contrôle** (`lint`) et les **transforme en vidéo** (`build`). Il n'invente rien.
- Pour créer un nouveau script, deux façons :
  1. **Avec Claude dans le chat** : vous donnez le pilier, la formule de hook et le sujet ; Claude écrit le YAML ; vous le
     copiez dans `scripts\` (c'est le « GATE 1 » : vous relisez et vous passez `status: approved`).
  2. **Squelette à remplir vous-même** : `python cli.py new short-06 --pillar D --formula stakes`.
- Pour passer en `approved` une fois les scripts prêts : `python cli.py approve` (sans id) ne touche qu'aux scripts
  qui n'ont **plus aucune erreur** `lint --publish` ; `python cli.py approve short-06 --force` force un id précis
  (à ne faire qu'après relecture manuelle — `--force` ne source pas les claims pour vous, il change juste le statut).
- **Pas encore construit** : une commande `generate` qui écrirait le script toute seule via une API de LLM. C'est une
  évolution possible, mais volontairement laissée pour plus tard : tant que les vidéos ne sont pas validées à la main,
  automatiser la création multiplierait les erreurs (surtout que chaque affirmation doit être sourcée).

**Règle des claims (décision du 01/10/2026)** : une affirmation factuelle (chiffre, délai, règle) n'est publiable que si
elle est reprise d'un **guide LlamaKusi publié et sourcé**. Chaque claim porte `source_guide: <slug>` ; `lint --publish`
vérifie dans Supabase (table `guides`, `is_published = true`) que ce guide existe et est publié. Si Supabase est
injoignable, la vidéo est bloquée (jamais de publication non vérifiée).

---

## 3. Workflow d'une nouvelle vidéo

| # | Action | Commande |
|---|---|---|
| 1 | Créer / obtenir le script YAML | `python cli.py new short-06 --pillar D` (ou coller un YAML écrit avec Claude) |
| 2 | Compléter le texte, les cartes, les claims | éditer `scripts\short-06.yaml` |
| 3 | Vérifier le script | `python cli.py lint short-06` |
| 4 | Test rapide sans API (voix muette) | `python cli.py build short-06 --dry` |
| 5 | Voir une planche des 4 blocs | `python cli.py preview short-06` |
| 6 | Vrai rendu (voix + alignement + musique) | `python cli.py build short-06` |
| 7 | **Regarder sur téléphone, son activé** | ouvrir `build\short-06\out.mp4` |
| 8 | Relier chaque claim à un guide publié (`source_guide`) puis passer `status: approved` | éditer le YAML, `python cli.py lint --publish short-06`, puis `python cli.py approve short-06` |

---

## 4. Toutes les commandes — et pourquoi

### `fetch-assets` — récupérer polices et mascotte
`python cli.py fetch-assets`
**Pourquoi :** les polices (Montserrat, Inter) et les 23 poses de la mascotte ne sont pas dans git (trop lourds, et la
mascotte vit déjà sur Supabase Storage). À lancer **une fois** après l'installation, ou si un dossier `assets\` a été vidé.

### `lint` — contrôler les scripts
`python cli.py lint` · `python cli.py lint short-03` · `python cli.py lint --quiet` · `python cli.py lint --publish`
**Pourquoi :** attraper les erreurs avant de payer un appel API.
Vérifie : durée estimée trop longue, CTA parlé (interdit en Short), formule de hook identique à la vidéo précédente,
ordre de la mascotte, texte « À REMPLACER » oublié, cartes pas encore implémentées.
- `--quiet` : masque les simples rappels (« · »).
- `--publish` : règles strictes avant mise en ligne → chaque claim reprise d'un guide publié (`source_guide`, vérifié dans Supabase), carte sans données
  provisoires (`draft`), `status: approved`. Tant qu'une erreur reste, la vidéo n'est pas publiable.

### `approve` — passer les scripts en `status: approved` (GATE 1)
`python cli.py approve` · `python cli.py approve short-06` · `python cli.py approve short-06 --force`
**Pourquoi :** éviter d'éditer le YAML à la main pour ce seul champ, sans jamais approuver un script qui a encore une
erreur bloquante.
- Sans id : approuve tous les scripts `draft` qui n'ont **plus aucune erreur** `lint --publish` (claims sourcées,
  cartes finalisées…) — ne force jamais le passage d'un script encore invalide.
- Avec un ou plusieurs ids : idem, limité à ces scripts.
- `--force` : passe l'id donné en `approved` même s'il reste des erreurs `lint --publish` — à n'utiliser qu'après
  relecture manuelle ; `--force` **ne source pas les claims pour vous**, il ne fait que changer le statut.

### `list` — vue d'ensemble
`python cli.py list`
**Pourquoi :** voir en un coup d'œil chaque script : statut, pilier, formule de hook, durée estimée, claims vérifiées,
et si une vidéo a déjà été générée.

### `new` — créer un squelette de script
`python cli.py new short-06 --pillar D [--formula stakes] [--product examen_civique]`
**Pourquoi :** démarrer avec la bonne structure (4 blocs, champs commentés). Piliers : A produit TEF · B actu ·
C méthode (format long, **en pause**, voir § Format long 16:9) · D civique · E FLE · F comparatif · G quiz CO/CE
(squelette générique ; pour un vrai Quiz, utiliser plutôt `cli.py quiz co|ce`, voir § Shorts Quiz plus bas). Le
fichier contient des « À REMPLACER » : `lint` refuse tant qu'il en reste.

### `fetch-question` — chercher de vraies questions civiques
`python cli.py fetch-question contravention [--limit 10]`
**Pourquoi :** les cartes « question » doivent reprendre de **vraies** questions de la base (`civic_questions`,
uniquement `reviewed = true`). La commande affiche les questions trouvées avec leur `id` ; copiez l'`id` dans
`card.data.question_id` du script. Au `build`, la carte est alors remplie depuis Supabase.

### `build` — fabriquer la vidéo
`python cli.py build short-03`
**Pourquoi :** exécute toute la chaîne (voix → alignement → carte/sous-titres → assemblage). Résultat : `build\short-03\out.mp4`.

| Option | Effet | Quand l'utiliser |
|---|---|---|
| `--dry` | **aucun appel API** : voix muette, timings estimés → `out.dry.mp4` | tester la mise en page, gratuit |
| `--until tts` | s'arrête après la voix (`voice.wav`) | écouter la voix avant de continuer |
| `--until asr` | s'arrête après la transcription (`words_asr.json`) | |
| `--until align` | s'arrête après l'alignement (`align_report.json`) | vérifier la couverture (≥ 90 %) |
| `--until timeline` | s'arrête avant l'assemblage ffmpeg | |
| `--proportional` | vrai TTS mais **sans ASR** : timings estimés | repli si l'alignement échoue |
| `--force` | refait TTS et ASR même si en cache (**payant**) | voix à regénérer sans changer le texte |
| `--no-bg` | fond noir uni au lieu du fond animé | rendu un peu plus rapide pour tester |
| `--background <fichier>` | **fond vidéo personnalisé** (voir § ci-dessous) ; prioritaire sur `background:` du script | tes propres fonds |
| `--placeholder-mascots` | silhouettes de test si les assets manquent | tests hors-ligne uniquement |

Le cache TTS se **réinvalide tout seul** si le texte, le modèle, la voix ou le style changent.

### `week` — toutes les vidéos du lot en une commande
`python cli.py week` · `python cli.py week short-06 short-07 long-03` · `python cli.py week --dry`
**Pourquoi :** après la validation manuelle des scripts (`status: approved`, GATE 1, voir `approve` ci-dessus), génère tout le lot d'un coup.
Sans id : tous les scripts `approved` qui n'ont pas encore `build/<id>/out.mp4` (`--force` : tous les `approved`, TTS/ASR payants).
Le lint du lot passe **avant** tout appel payant ; ensuite `build` de chaque vidéo (miniature comprise, sans ouvrir l'aperçu réseaux),
un échec n'arrête pas les suivantes, récapitulatif et code de sortie 1 en fin de lot. Cache par étape : relancer ne repaie que ce qui a changé.

**Cadence hebdomadaire (depuis le lot 2026-S51)** : le lot par défaut est **7 Shorts, sans Long** (piliers A, B, D, E, F une fois chacun,
+ pilier G deux fois : 1 Quiz Compréhension Orale + 1 Quiz Compréhension Écrite, voir § Shorts Quiz plus bas). Décision d'Olivier : les
vidéos longues publiées avaient quasiment aucune vue (1 à 16 vues) ; le format long, son code et ses commandes (`week`, `publish`,
`studio`…) restent intacts et se réactivent simplement en ajoutant un `long-NN` au lot.

**Ordre et date de publication du lot :** le(s) Long d'abord s'il y en a un dans le lot (son URL sert de « vidéo associée » aux Shorts),
puis les Shorts dans leur ordre existant — jamais l'ordre alphabétique des fichiers (qui mettrait un `long-*` avant les `short-*`). Sans
Long dans le lot (cas par défaut), les Shorts gardent simplement leur ordre existant. Chaque vidéo reçoit une date de publication
prévue (aujourd'hui + sa position dans le lot, 1 jour de plus par vidéo ; ou à partir de `--start`) écrite dans `studio.txt` — détail dans `studio` ci-dessous.

### `studio` — textes à copier dans YouTube Studio (SEO / GEO)
`python cli.py studio long-01` · `python cli.py studio --all` · `python cli.py studio --all --start 29/11`
Écrit `build/<id>/studio.txt` en 3 sections, dans l'ordre de saisie. **YOUTUBE** : **titre** (alerte > 60 caractères), **hashtags** (3 max ; ils sont déjà la dernière ligne de la description, Studio n'a pas de champ à part), **description**, **playlist**, **date de programmation**, **vidéo associée** (+ test A/B des longs), **tags** (8 max), **1er commentaire** (`publish.first_comment`, posté ensuite par `python cli.py comment`). **TIKTOK** puis **INSTAGRAM** (Shorts) : **description**, **hashtags** (5 max), **date de programmation**. Créé automatiquement à la fin de `build` (donc de `week`) ;
la commande sert pour les vidéos déjà générées (aucun rendu, aucun réseau).

**Date de publication prévue** : calculée uniquement quand `studio` reçoit une liste d'ids explicite (même ordre que `week` :
Long d'abord, puis Shorts) — un jour de plus par position dans ce lot, 12h30 les jours pairs / 19h30 les jours impairs de la
semaine, créneau fixe 11h00 le week-end. Avec `--all`, ou pour une vidéo passée seule par `build`/`pack` (hors génération de lot),
aucun lot n'est connu : la ligne affiche `à définir (hors génération de lot via cli.py week)`.
**`--start JJ/MM`** (aussi `JJ/MM/AAAA` ou `AAAA-MM-JJ` ; accepté par `studio` et `week`) fixe la date de la **première** vidéo du lot : les suivantes = un jour de plus chacune, mêmes créneaux horaires. Utile quand le lot est généré avant que le planning précédent soit épuisé. Sans année, l'année en cours (la suivante si la date est passée). `--all --start` date tous les scripts de `scripts/` : préférer des ids explicites (`studio short-11 … long-04 --start 29/11`) si le dossier contient d'anciennes vidéos.

Description YouTube = **ligne 1** la réponse en une phrase (`publish.answer`, contient le mot-clé), **ligne 2** le lien profond (visibles avant « Voir plus »), puis le corps
(`publish.description`), `CHAPITRES` (longs), `S'ENTRAÎNER SUR LLAMAKUSI` (accueil, longs), pied de page, **3 hashtags max** (Short : le dernier est `#Shorts`).
Liens : guide = `publish.guide`, sinon `source_guide` de la 1re claim → `/tef-irn/guides/<slug>` ou `/examen-civique/guides/<slug>` ; sans guide → accueil du produit.
Liens propres, sans paramètres UTM (l'origine YouTube se lit dans PostHog via le référent ; pas de suivi par vidéo).

Champs facultatifs du bloc `publish:` du script (rédigés avec le script, validés au GATE 1) :

| Champ | Rôle |
|---|---|
| `keyword` | requête cible : dans les 40 premiers caractères du titre (lint), 1er tag |
| `answer` | réponse en UNE phrase, citable par les moteurs IA (ligne 1 de la description) |
| `description` | corps ; longs : 200-300 mots (lint) |
| `tags` | tags YouTube (variantes d'orthographe), 8 max ; défaut par produit |
| `hashtags` | sans `#`, 3 max affichés |
| `guide` | slug du guide à lier (défaut : source_guide de la 1re claim) |

Les liens dans les descriptions de Shorts ne sont probablement pas cliquables sur YouTube (à vérifier) : le CTA reste « Lien en bio ».

**Légende TikTok (Shorts)** : `studio.txt` contient une section `TIKTOK` (description, hashtags, date) à coller à la publication : réponse en une phrase (`publish.answer`, sinon le titre), « Guide complet : lien dans la bio (llamakusi.com) » (un lien en légende n'est pas cliquable ; le lien cliquable est celui du profil professionnel), puis **5 hashtags max** (`publish.hashtags`, sinon le jeu par `product`). Rappel des réglages : couverture `tiktok_cover.jpg`, option « Contenu généré par IA » (voix et mascotte de synthèse). Aucun nouveau champ YAML ; pas de section pour les longs.

**TikTok via Buffer** : `python cli.py tiktok <id> --at "JJ/MM HH:MM" [--dry]` programme un Short (plan Buffer gratuit : 10 posts programmés par canal). La vidéo est téléversée chez Buffer (une seule requête, ≤ 100 Mo), puis `createPost` programmé (envoi automatique) avec la légende TikTok et le label « contenu généré par IA » désactivé (`isAiGenerated: false`, décision d'Olivier). **Couverture** : l'API n'accepte pas d'image ; la copie envoyée (`build/<id>/out_tiktok.mp4`) a `tiktok_cover.jpg` comme toute 1re image (1/30 s) et `thumbnailOffset: 0` la désigne comme couverture. **Dans `cli.py auto`** (si `BUFFER_API_KEY` est défini) : chaque Short est programmé sur TikTok au MÊME créneau que sur YouTube ; un échec (limite de 10 posts, réseau) ne bloque jamais YouTube : `tiktok_todo` est noté dans `published.json` et repris au run suivant tant que le créneau est futur. Réglages `.env` : `BUFFER_API_KEY` (+ `BUFFER_ORGANIZATION_ID` / `BUFFER_CHANNEL_ID` si plusieurs). `python cli.py tiktok --schema` affiche le schéma réel de l'API. Id noté dans `published.json` (clé `tiktok`).

**Légende Instagram (Shorts)** : `studio.txt` contient aussi une section `INSTAGRAM` à coller dans le Reel, avec le **même texte que TikTok** (réponse, « lien dans la bio », 5 hashtags max). La **couverture est `tiktok_cover.jpg`** (format TikTok 1080×1920, contenu dans la bande 3:4 centrale, testée à la main sur Instagram) : à importer depuis la galerie (Reel → Modifier la couverture). Pas de section pour les longs.

### `publish` — publier (PUBLIC, immédiat, sans brouillon)
`python cli.py publish short-03 --dry` affiche les textes par plateforme (aucun réseau) ; `--confirm-public` envoie pour de bon.
Prérequis : `build/<id>/out.mp4`, `lint --publish` sans erreur (script `approved`, claims sourcées), réglages du `.env` (voir `.env.example`).

| Option | Effet |
|---|---|
| `--platforms youtube,facebook,instagram` | défaut : les trois ; Instagram = Shorts seulement (Reels) |
| `--at "JJ/MM HH:MM"` | YouTube, obligatoire hors `--dry` : heure de Paris, dans le futur. La vidéo est envoyée **privée** avec `publishAt` et devient publique à l'heure dite |
| `--confirm-public` | obligatoire hors `--dry` |
| `--force` | republie même si `build/<id>/published.json` contient déjà la plateforme (doublon) |

- **YouTube, envoi manuel (choix actuel, sans audit Google)** : `python cli.py pack <id>` écrit `build/<id>/studio.txt` (titre, description avec chapitres, hashtags) et liste `out.mp4` + `thumbnail.jpg` à importer dans YouTube Studio. L'API reste inutilisable en public tant que le projet n'a pas passé l'audit « API Services ».
- **YouTube, API** : une fois `python cli.py publish-auth youtube` (client OAuth « application de bureau »). Long : chapitres (`chapters.txt`) dans la description + `thumbnail.png|jpg` s'il existe. L'envoi est toujours programmé (privé + `publishAt`), avec « promotion rémunérée : non », « contenu IA : non », la miniature (`thumbnail.jpg|png`, Shorts compris) (posée après la fin du traitement YouTube, attente jusqu'à ~3 min) et l'ajout à la playlist du pilier (retrouvée par son nom parmi les playlists de la chaîne, à créer avant dans Studio ; nécessite de relancer `publish-auth youtube` une fois pour le droit `youtube`) ; si YouTube n'a pas pris la date en compte (projet API non audité), un avertissement est affiché et la vidéo reste privée : la programmer à la main dans Studio.
- **Facebook** : Short → Reel de Page ; long → vidéo de Page. **Instagram** : Reel (envoi direct du fichier, attente du traitement).
- Titre = `title` ; description = `publish.description` (sinon : titre + phrase de présentation selon `product` + lien llamakusi.com) + hashtags `publish.hashtags` (sinon jeu par `product`, ex. Examen Civique : `#LlamaKusi #ExamenCivique #CSP #CarteDeResident #Naturalisation`).
- Une erreur sur une plateforme n'arrête pas les autres ; code de sortie 1 si au moins une échoue.

### `auto` — cycle sans intervention (tâche quotidienne)

```
python cli.py auto --dry     # plan seul : quels scripts, à quels créneaux (aucun git, build ni envoi)
python cli.py auto           # le cycle complet
```

**Étapes** : `git pull --rebase --autostash` → approbation des scripts `draft` qui ne lèvent aucune erreur `lint --publish` (les autres restent `draft`) → pour chaque script `approved` pas encore sur YouTube (ni dans `youtube_ids.yaml`, ni dans `published.json`) : build s'il n'y a pas de `out.mp4`, contrôle `check_publishable` et `lint --publish`, envoi YouTube **programmé** (privé + `publishAt`, miniature, playlist, sous-titres), puis archivage dans `scripts/OLD/` → commit (`scripts/`, `youtube_ids.yaml`) et `git push`.

**Créneaux** : ceux de `week` (`_publish_slot`), à partir du lendemain du dernier créneau déjà programmé par `auto` (au plus tôt demain ; `--start` pour forcer) : long d'abord s'il y en a un, puis les Shorts dans l'ordre des fichiers. Le créneau est noté dans `build/<id>/published.json` (`slot_date`).

**Quota YouTube** (10 000 unités/jour, remise à zéro vers 9h Paris) : un envoi complet coûte ≈ 2 100 unités (vidéo 1 600, miniature, playlist, sous-titres 400). `--limit N` (défaut 4) plafonne les publications par run ; au premier `quota` renvoyé par l'API, `auto` s'arrête sans builder les suivants, ils partent au run suivant. Des sous-titres bloqués par le quota sont marqués (`captions_todo`) et repris automatiquement au début du run suivant. D'où une tâche **quotidienne** : un lot de 7 Shorts s'écoule en 2 jours.

**Contrôles** : plus d'`approve` manuel, de confirmation `--confirm-public` ni de visionnage. Restent, automatiques : `lint --publish` (claims sourcées, cartes non provisoires, commentaire unique sans lien) et `check_publishable`. Un script qui échoue (lint, build, envoi) est sauté et signalé (`✗ <id> sauté`), reste à sa place et est réessayé au cycle suivant ; le code retour est 1 s'il y a eu un échec. Un `git pull` impossible arrête tout le cycle.

**Planification Windows** (une fois). `comment_auto.bat` appelle directement le python de l'environnement ; pour un build il faut l'environnement **activé** (DLL des paquets conda, ffmpeg) :

```bat
@echo off
call D:\ANACONDA\condabin\conda.bat activate llamakusi_pipeline_youtube
cd /d D:\TEF_IRN_V3\TEF_IRN_V3\llamakusi-video-pipeline
echo ===== %date% %time% >> auto_log.txt
python cli.py auto >> auto_log.txt 2>&1
```

```
schtasks /create /tn "LlamaKusi cycle auto" /tr "D:\TEF_IRN_V3\TEF_IRN_V3\llamakusi-video-pipeline\auto_weekly.bat" /sc daily /st 10:00
```

Cocher ensuite « Exécuter la tâche dès que possible si un démarrage planifié est manqué » (Propriétés > Paramètres). Le PC doit être allumé : le build de 7 Shorts prend du temps. Tester d'abord avec `python cli.py auto --dry`.

**Journal** : chaque run écrit une ligne JSON par événement (script, plateforme, résultat, id ou erreur, créneau) dans `logs/auto-AAAA-MM.jsonl`, et réécrit `logs/dernier_run.txt`, le rapport à lire chaque jour : sa 1re ligne dit `✓ TOUT EST OK` ou `✗ N ERREUR(S)` avec la date du run (une date ancienne = la tâche n'a pas tourné). Le dossier `logs/` est ignoré par git. `python cli.py log` affiche le dernier run ; `--since 7` les 7 derniers jours ; `--errors` seulement les échecs. En cas d'échec le code de sortie est ≠ 0, visible dans « Dernier résultat » du Planificateur. Une reprise qui échoue de nouveau (TikTok, sous-titres) réapparaît à chaque run jusqu'à sa réussite ou son abandon. `auto_weekly.bat` force l'UTF-8 pour `auto_log.txt` (sortie brute, dans le dossier du pipeline, comme `comment_log.txt`).

**Limites** : la « Vidéo associée » reste à régler à la main dans Studio. Les commentaires sont postés par la tâche `comment` (voir ci-dessous), pas par `auto`. La tâche planifiée Claude qui écrit le lot du lundi pousse son commit sur `main` ; si elle n'y arrive pas, le lot reste un patch à appliquer à la main (`git am`) et `auto` n'a rien à publier.

### `comment` — 1er commentaire (registre Supabase)

```
python cli.py comment                       # état des vidéos non terminées, lu dans le registre (aucun appel YouTube)
python cli.py comment short-03 short-04     # seulement ces scripts (même terminés)
python cli.py comment --post [--limit 3]    # poste les vidéos ÉCHUES (créneau passé + 10 min, publiques, pas encore commentées)
python cli.py comment --sync                # aligne le registre sur YouTube : mise en service, puis à la demande
python cli.py comment --post --quiet        # tâche planifiée : n'écrit rien quand il n'y a rien à faire
```

**Pourquoi** : un premier commentaire de la chaîne lance l'engagement. Il est écrit avec le script (`publish.first_comment`), donc **différent pour chaque vidéo** et lié au fait central de son contenu. Formule : **accroche précise** (le piège, le chiffre ou la règle de la vidéo) + **question fermée** facile à répondre en une ligne (A ou B, oui ou non, un chiffre, un mot) + **consigne de réponse** (« Écris ton chiffre en commentaire »). 200 caractères maximum, un seul « ? », sans lien (souvent filtré), sans emoji, sans promesse de réponse, jamais d'ouverture générique du type « Toi, tu… ? ». Exemple : « Carte de résident, première demande : timbre fiscal à 250 € ou à 350 € ? Écris ton montant en commentaire. »

**Registre** : tables Supabase `youtube_videos` (une ligne par vidéo : `youtube_id`, `url`, `publish_at` = créneau réel envoyé à YouTube, `public_at` = constatée publique, `comment_status` pending → posting → posted | skipped | failed, `comment_id`, tentatives, reprise, dernière erreur) et `youtube_captions` (une ligne par vidéo et par langue : pending | done | failed). Migration `supabase/migrations/20261218091839_youtube_videos_registry.sql` ; RLS sans policy, accès service_role seul (clé `SUPABASE_SERVICE_ROLE_KEY` déjà utilisée par la pipeline). La ligne est créée à l'envoi YouTube (`publish`/`auto`, avec l'heure programmée réelle, donc 12h30, 19h30, 11h00 le week-end ou un `--at` manuel : la tâche n'a pas besoin de la connaître). Republier un script (nouvel id YouTube) remet son commentaire et ses sous-titres à zéro.

**Fonctionnement** : `comment --post` lit dans le registre les lignes `pending` dont `publish_at` + 10 min est passé (et les `posting` abandonnées depuis plus de 10 min). **Aucune ligne échue = aucun appel YouTube.** Sinon : un seul `videos.list` pour tout le lot (1 unité) ne garde que les vidéos publiques ; une vidéo pas encore publique reste en attente sans compter d'échec. Chaque vidéo publique est **réservée** par une écriture conditionnelle (`pending` → `posting`, verrou optimiste sur `updated_at` : deux passages simultanés ne postent jamais deux fois), puis `commentThreads.insert` poste `first_comment` (2,5 s de pause entre deux envois) et la ligne passe à `posted` avec l'id du commentaire. Une ligne restée en `posting` (arrêt brutal) est vérifiée sur YouTube (`commentThreads.list`) avant tout nouvel envoi. Erreurs : `commentsDisabled` → `skipped` (définitif) ; `quotaExceeded` ou `ineligibleAccount` → le passage s'arrête, la ligne redevient `pending`, aucune tentative comptée ; autre erreur → reprise après 15 min, 1 h, 4 h, puis `failed` après 3 tentatives (code retour 1, plus de reprise automatique ; `comment --post <id>` force un nouvel essai). Texte absent → reporté de 6 h. Registre injoignable : rien n'est posté.

**Mise en service** (une fois, après la migration) : `python cli.py comment --sync` ajoute au registre les ids de `youtube_ids.yaml`, récupère `publish_at` / `public_at` (1 `videos.list` par tranche de 50 vidéos) et marque `posted` les vidéos publiques où la chaîne a déjà un commentaire (1 unité par vidéo, une seule fois). Contrôler ensuite : `python cli.py comment`.

**Tâche planifiée Windows** : une seule, `comment_auto.bat`, répétée **toutes les 15 minutes de 11h00 à 21h00**, « ne pas démarrer une nouvelle instance » si elle tourne encore. À vide, un passage coûte une requête Supabase et aucune unité YouTube ; le commentaire part 10 à 25 minutes après l'heure de mise en ligne. Un PC éteint à l'heure dite n'est pas un problème : le passage suivant rattrape tout ce qui est échu. Le `.bat` force l'UTF-8 (`chcp 65001`, `PYTHONUTF8=1`) et `--quiet` n'écrit dans `comment_log.txt` que les passages qui ont quelque chose à rapporter.

**Garde-fous** : sans `--post`, aucune écriture. `lint` (avec `--publish`) refuse un `first_comment` identique à celui d'un autre script ou contenant un lien, et signale un texte absent, de plus de 200 caractères ou sans `?`.

**Quota** (10 000 unités par jour, partagées avec l'envoi des vidéos et les sous-titres) : un passage sans rien d'échu coûte 0 ; sinon 1 unité (`videos.list`) + 50 par commentaire posté. Avant le registre, chaque passage relisait toutes les vidéos publiques (~1 unité chacune, deux fois par jour) et pouvait même échouer sur une vidéo déjà commentée.

**Limites** : l'API YouTube ne permet **pas d'épingler** un commentaire : c'est un geste manuel dans Studio (⋮ > Épingler), facultatif, et non suivi par le pipeline. Le commentaire est signé par la chaîne autorisée lors de `publish-auth youtube` (erreur 403 `ineligibleAccount` : compte non fusionné avec la chaîne ; autre 403 : relancer `publish-auth youtube`, droit `youtube.force-ssl`).

### `subs` — sous-titres `.srt` multilingues

La traduction est faite **par Claude, avec le skill `llamakusi-sous-titres`** (pas d'appel API payant dans la pipeline).

```
python cli.py subs short-03                     # écrit subs.fr.srt + les .srt des langues déjà traduites ; demande les autres
python cli.py subs short-03 --langs ar,en       # forcer des langues (défaut : ar, es, longs ET Shorts ; l'anglais vient du doublage YouTube)
python cli.py subs short-03 --dry               # traduction factice « [ar] texte », sans fichier de demande
```

**Voie automatique (recommandée) : traductions dans le script.** Chaque bloc parlé peut porter `subs:` = langue → liste de traductions,
UNE par phrase de `voice` (phrases coupées après `.` `!` `?` `…` suivi d'une espace) :
```yaml
- id: hook
  voice: "Ton texte part dans tous les sens ? Voici la solution."
  subs:
    ar: ["...", "..."]
    es: ["¿Tu texto se va por las ramas?", "Esta es la solución."]
```
Les timings viennent des mots alignés du français ; une phrase traduite trop longue (> 84 caractères) est coupée en plusieurs cues. `build`,
`publish` et `subs` les utilisent d'office (aucun fichier à déposer). `lint` avertit si une langue de la config manque ou n'a pas le bon nombre
de phrases ; dans ce cas, la voie ci-dessous (skill, après le build) prend le relais.

**Voie de repli (skill, après le build).** Circuit : (1) `build <id>` ; (2) `subs <id>` écrit `build/<id>/subs_to_translate.json` (cues françaises, langues manquantes, clé de chaque
langue) ; (3) dans Claude : « Utilise le skill llamakusi-sous-titres sur <id> [<id>…] » → le skill écrit `translation.<langue>.json`
({"key", "texts"}) ; (4) `subs <id>` produit `subs.<langue>.srt`. Une traduction n'est valable que tant que le texte français est inchangé
(clé) : sinon la langue redevient « manquante ». Les cues suivent les **phrases**, les timings sont ceux du français ; les mots français
enseignés restent en français, suivis de leur traduction.

Envoi automatique : `publish` envoie les pistes (`captions.insert`, ~400 unités de quota par piste ; langues déjà présentes ignorées) ; si le quota
est atteint, `python cli.py captions <id>` reprend le lendemain (fonctionne aussi pour une vidéo déjà publiée, id lu dans `published.json` ou `youtube_ids.yaml`). Les pistes envoyées sont suivies dans `youtube_captions` : une vidéo déjà suivie n'est plus interrogée (`captions.list`, 50 unités) et seules les langues pas encore `done` sont envoyées ; une vidéo qui vient d'être envoyée n'a rien à vérifier. Une vidéo publiée avant le registre est interrogée une seule fois, puis suivie.

Envoi manuel : YouTube Studio → *Sous-titres* → *Ajouter une langue* → *Importer un fichier* → **avec minutage**. Codes YouTube : `ar`, `en`, `es`,
`zh-Hans` (chinois simplifié). Un `.srt` français est aussi produit : YouTube indexe les pistes de sous-titres (bon pour le SEO).

### Fond par défaut : boucles vidéo (motion design)
Déposer dans `assets/backgrounds/` (non versionné) des boucles parfaites, numérotées :

| Format | Fichiers | Exemple de source |
|---|---|---|
| Short 9:16 | `short-loop-01.mp4`, `short-loop-02.mp4`, `short-loop-03.mp4`… | Pixabay « loop spiral particles glow light » (313919) |
| Long 16:9 | `long-loop-01.mp4`, `long-loop-02.mp4`… | Pixabay « network loop energy technology » (12716) |

**Rotation** : le numéro final du script choisit la boucle (`short-01` → `-01`, `short-02` → `-02`… puis on recommence).
Choix stable (re-rendre une vidéo garde son fond) et alternance entre vidéos consécutives ; ajouter une boucle suffit,
sans toucher au code. Pour un fond précis sur UN script : `background:` dans son YAML. Pour forcer un fichier sur tout un
format : `BG_SHORT` / `BG_LONG` dans `.env`. À la première utilisation, la boucle est recadrée au format (« cover »),
assombrie (`BG_VIDEO_DIM`, 0,70 par défaut, pour la lisibilité) et mise en cache dans `build/_bg/` (durée complète conservée).
Elle est ensuite **lue en boucle, sans boomerang**. En Short, sa vitesse est recalée (≈ ±25 %) pour qu'un nombre entier de boucles
tienne pile dans la vidéo : la fin raccorde au début. Fichier absent → repli sur le fond de halos généré (message dans la console).
Priorité : `--no-bg` > `--background` / `background:` du script (lecture boomerang) > boucle par défaut > halos générés.

### Premier plan vivant — comment ça marche
`assemble.motion_y` anime les calques à partir des instants calculés dans `timeline.json` → `motion` : mascotte qui respire et saute
à chaque nouveau bloc, carte qui arrive par le bas (nouvelle carte) puis rebondit quand la réponse est révélée, badge qui tombe,
sous-titres qui « poppent » à chaque nouveau groupe. **Aucune animation à t = 0 en Short** (boucle sans raccord).

### `preview` — planche contact
`python cli.py preview short-03`
**Pourquoi :** produit `build\short-03\preview.jpg` (une image par bloc) pour valider la mise en page d'un coup d'œil sans
regarder la vidéo. À lancer **après** un `build`.

---

## 5. Où est quoi

```
llamakusi-video-pipeline/
├─ scripts/            ← les scripts YAML (un par vidéo)  ← ce que vous éditez
├─ assets/
│   ├─ music/          ← bed.mp3 (musique de fond)        ← vous y déposez la musique
│   ├─ mascot/  fonts/ ← téléchargés par fetch-assets
├─ build/<id>_<début-du-titre>/  ← tout ce qui est généré (ignoré par git ; ancien `build/<id>/` renommé automatiquement)
│   ├─ voice.wav  words_asr.json  words.json  align_report.json
│   ├─ timeline.json   ← qui apparaît quand
│   ├─ layers/         ← les PNG (cartes, sous-titres…)
│   ├─ background_*.mp4← fond animé
│   ├─ out.mp4  out.dry.mp4  preview.jpg
├─ pipeline/           ← le code (schema, lint, tts, asr, align, layers, background, timeline, assemble)
├─ tests/              ← `python -m pytest -q`
├─ .env                ← vos clés (JAMAIS dans git)
└─ cli.py              ← point d'entrée
```

`build\<id>\align_report.json` : couverture de l'alignement (1.0 = tous les mots datés). Si elle est < 0,9, le build s'arrête.

---

## 6. Réglages

### `.env` (vos clés et choix)
| Variable | Rôle |
|---|---|
| `GEMINI_API_KEY` | clé Google AI Studio (TTS + transcription) |
| `GEMINI_TTS_VOICE` | voix (ex. `Charon`) — changer de voix régénère la voix |
| `GEMINI_TTS_STYLE` | consigne de ton optionnelle (ex. « voix posée, chaleureuse ») |
| `TTS_BUDGET_USD` | solde de départ du suivi des coûts TTS (voir `pipeline/cost.py`) : `build` et `week` affichent `[note] TTS Gemini ≈ … $ · reste ≈ … $` ; registre local `tts_ledger.json` (non versionné). Tarif Gemini 3.8 Flash TTS : 0,50 / 9,00 $ par million de jetons (texte / audio, 25 jetons audio par seconde) jusqu'au 31/12/2026, puis 1,00 / 18,00 $ ; surcharge `TTS_PRICE_IN_PER_M`, `TTS_PRICE_OUT_PER_M`. L'ASR n'est pas compté ; Google ne donne pas le solde par l'API |
| `NEXT_PUBLIC_SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | lecture des questions civiques (lues aussi dans `..\.env.local` de l'app) |
| `MUSIC_FILE` | chemin d'un fichier musique (sinon `assets\music\bed.*`) |
| `MUSIC_GAIN_DB` | niveau de la musique **sous la voix**, en dB (défaut **-14**) |
| `TAIL_SECONDS` | vidéo longue : silence final après le dernier mot, en secondes (défaut **0.4**) |
| `SHORT_TAIL_SECONDS` | Short : silence final après le dernier mot (défaut **0.05** : la boucle enchaîne directement sur le hook) |
| `SHORT_VOICE_TAIL_DB` | Short : la traîne de la voix du dernier mot sous ce niveau (dBFS, défaut **-35**) est coupée |
| `SEG_MAX_WORDS` | vidéo longue : taille maximale d'un segment de voix, en mots (défaut **150**, ~47 s) |
| `SUB_LANGS_LONG` / `SUB_LANGS_SHORT` | langues `.srt` par défaut (défaut pour les deux : `ar,es`) |

> ⚠ Si votre `.env` contient encore `MUSIC_GAIN_DB=-20` (copié de l'ancien `.env.example`), **supprimez la ligne ou mettez -14**.
> Plus le nombre est proche de 0, plus la musique est forte : `-10` fort · `-14` défaut · `-18` discret.

### `pipeline\config.py` (mise en page et look)
- `PROFILES` : **un profil de mise en page par format** (`short` 1080×1920 centré sur x = 540 ; `long` 1920×1080, cartes à gauche, mascotte à droite). `LAYOUT` (positions du logo, badge, carte, sous-titres, mascotte, CTA) est le profil actif ; on règle les positions dans `PROFILES[...]["layout"]`. Le format du script (`format: short|long`) choisit le profil automatiquement.
- `BG_PALETTES` : couleurs et intensité des halos du fond animé (une palette par accent : `indigo`, `blue`, `gold`) — charte 2026 « émeraude / or / rose » (noir émeraude, halos or + rose, cartes crème).
- `BG_STYLE=geo|halo` : fond « constellation » (défaut : polygones fins, orbes lumineux, poussière nette ; disposition propre à chaque script) ou anciens halos. Réglages dans `config.GEO`. Le fond comprend : polygones (remplis, doubles), maillage de facettes, grille de points en onde, orbes, poussière, étoiles filantes, zoom lent.
  Pour les vidéos ≤ `BG_LOOP_S` (75 s, donc les Shorts) il **suit la voix** (la lueur et l'onde pulsent avec `voice.wav`) et **change de motif à chaque bloc** ;
  les vidéos plus longues utilisent une boucle générique. Calcul en parallèle (`BG_WORKERS`, défaut : nb de cœurs, max 8).
- `BG_USE_LOOPS=1` : réactive la rotation des boucles de `assets/backgrounds/` (par défaut : fond généré = aurore + poussière dorée `BG_DUST_COUNT`).
- `PROGRESS_BAR=0` : désactive la barre de progression or → rose (haut de l'image ; `progress_y` dans les profils).
- `STYLE_VERSION` : à changer quand la charte visuelle évolue (invalide le cache des calques PNG).
- Titres d'accroche et de chapitre en Cormorant Garamond (`python cli.py fetch-assets` la télécharge) ; sous-titres inchangés (Montserrat).
- `DEFAULT_BG_PREFIX` / `BG_VIDEO_DIM` : préfixe des boucles de fond par défaut et leur luminosité (`BG_SHORT`, `BG_LONG`, `BG_VIDEO_DIM` dans `.env`).
- `FG_*` : amplitudes (px) et durées (s) du premier plan vivant — à baisser si l'image bouge trop, à 0 pour couper un effet.
  Pour un fond plus discret, baisser les intensités (2ᵉ valeur de chaque ligne) ; plus présent, les augmenter.
- `MASCOT_MOOD` : correspondance des expressions (`heureux` → `neutre`, car le repo n'a pas de « heureux »).
- `SPEECH_WPS` : mots par seconde (mesuré), sert seulement à estimer la durée avant de payer le TTS.

---

## 7. Format d'un script (`scripts\<id>.yaml`)

Un Short = 4 blocs **dans cet ordre** : `hook`, `build`, `payoff`, `loop`.

| Champ du bloc | Rôle |
|---|---|
| `voice` | texte dit **et** affiché en sous-titres |
| `mascot` | `perplexe` · `reflechit` · `victorieux` · `heureux` |
| `overlay` | gros badge doré en haut (ex. `"2026"`, `"B1 → B2"`) |
| `card` | carte à afficher (`question`, `compare`, `terms`, `text_annotated`, `plan` sont prêtes) |
| `card_from` | réutilise la carte d'un bloc précédent (ex. `hook`) |
| `card_state` | `plain` (défaut) · `revealed` (allume la bonne réponse / dévoile tout) · `initial` (retour visuel à l'accroche) |
| `background` | fond vidéo personnalisé (nom dans `assets/backgrounds/` ou chemin) ; défaut : fond animé généré |
| `cta_overlay` | petit texte discret ; en Short, `Lien en bio` sur le dernier bloc. **Jamais parlé.** |
| `tts_text` | prononciation forcée (TTS seulement, sans changer les sous-titres) |

En tête de fichier : `pillar`, `product`, `hook_formula`, `accent` (`indigo` TEF · `blue` civique · `gold`), `title`, et
`claims:` (chaque affirmation factuelle avec `source_guide` = slug du guide publié dont elle est reprise ; `source_url` et
`source_hint` restent informatifs).

---

### Fond vidéo personnalisé

Au lieu du fond animé généré, tu peux fournir **ta propre vidéo de fond** : déposer le fichier dans `assets/backgrounds/` (non versionné), puis soit
`python cli.py build short-03 --background mon-fond.mp4`, soit `background: mon-fond.mp4` dans le script (le lint vérifie que le fichier existe ;
un chemin absolu marche aussi). Le son du fond est ignoré.

| Situation | Comportement |
|---|---|
| fond **plus court** que la vidéo, mêmes dimensions | lu **en avant puis en arrière (boomerang)**, répété jusqu'à la fin ; raccords sans temps d'arrêt |
| fond **assez long**, mêmes dimensions | utilisé tel quel, coupé à la durée de la vidéo |
| dimensions **différentes** | recadrage centré (« cover ») avec avertissement ; pour un rendu net, fournir 1080×1920 (Short) ou 1920×1080 (Long) |

Le fond préparé est mis en cache dans `build/<id>/` (`bg_pingpong_*.mp4`) : il ne dépend pas de la durée cible, donc il est réutilisé d'un script à l'autre.
Coût temporaire à la première préparation : le fond est décodé sur disque (~3 Mo par image en 1080×1920, soit ~1 Go pour 10 s), puis supprimé ; un message
clair s'affiche s'il manque de la place. Conseil de création : un mouvement lent et peu contrasté (les cartes et les sous-titres doivent rester lisibles) ;
un fond dont la première et la dernière image sont proches n'a pas besoin d'être « bouclable » : le boomerang s'en charge.
**Si tu avais remplacé à la main `build/<id>/background_*.mp4`, utilise désormais cette option** (ce fichier est prévu pour le fond généré).

### Format long 16:9 (état : L1 mise en page + L2 voix par segments + L3 plan/chapitres/lint livrés ; **en pause depuis le lot 2026-S51**, voir § `week` ci-dessus)

`format: long` dans le script → profil 1920×1080 : logo en haut à gauche, carte dans la colonne gauche (x 96-1216), sous-titres karaoké sous la carte,
mascotte dans la colonne droite. Pas de flèche ni de CTA incrusté en long (le CTA est parlé, une seule fois, à la fin). Le fond animé n'est calculé que
sur **30 s** puis répété (`BG_LOOP_S`) ; la musique boucle déjà.

- `scripts/long-01.yaml` = **premier vrai script long** (expression écrite TEF IRN, section B : méthode en 4 blocs ; 8 chapitres, 718 mots, `status: draft`) ; ses 4 claims ont une
  source officielle mais pas encore de `source_guide` : non publiable en l'état. `scripts/long-02.yaml` = **démo technique** (les 5 cartes enchaînées, ~108 s, avec chapitres) pour contrôler la mise en page : `python cli.py build long-02 --dry --placeholder-mascots`
  puis `python cli.py preview long-02` (planche en grille 3 colonnes). Elle ne sera pas publiée.
- Le cache des calques PNG (`build/<id>/layers`) est **vidé automatiquement** quand `layers.py`, `textutil.py` ou le profil changent : plus de suppression manuelle.
- **Temps de rendu mesuré (sandbox, ffmpeg 6, preset `veryfast`, `--dry`)** : ~8 min pour 97 s de vidéo, soit ~5× la durée. Une vidéo de 6 min demandera donc
  beaucoup plus (plusieurs dizaines de minutes) : à confirmer sur ta machine ; voir la piste d'optimisation dans la stratégie.
- **Voix par segments (L2)** : pour `format: long`, `build` fait un appel TTS **et** un appel ASR par segment (= un bloc ; un bloc de plus de
  `SEG_MAX_WORDS` mots, 150 par défaut, est coupé en fin de phrase). Chaque segment est mis en cache dans `build/<id>/voice_segments/` par empreinte de son
  texte (+ modèle, voix, style) : **corriger un bloc ne régénère et ne paie que ce bloc**. Les segments sont assemblés avec une respiration de 0,35 s entre blocs
  (0,15 s entre deux morceaux d'un même bloc), niveaux recalés (± 6 dB max) et fondus de 5 ms aux raccords ; les timings de chaque segment sont alignés puis décalés.
  `build/<id>/voice_segments.json` liste les segments (début, fin, mots, clé, `cached`). `--force` refait **tous** les segments (payant) ; pour un seul bloc,
  modifier son texte suffit. Les Shorts gardent leur appel unique. Si l'alignement échoue (< 90 %), c'est le segment fautif qu'il faut écouter.
  Limite : les segments sont synthétisés l'un après l'autre (pas en parallèle) ; un bloc avec `tts_text` n'est jamais coupé (le lint prévient s'il dépasse `SEG_MAX_WORDS`).
- **Carte `plan` (L3)** : étapes numérotées reliées par un fil, qui apparaissent une à une sur un mot prononcé (mêmes règles que `terms` : `at:`, sinon le titre ;
  `card_state: plain | revealed | initial`). Données : `items: [{title, detail?, at?}]`, 6 étapes maximum. Étapes pas encore annoncées = cases « … ».
  Exemple dans `scripts/long-02.yaml` (bloc `intro`). Usage type : un bloc `setup` qui annonce le plan, puis `card_state: revealed` pour le rappeler.
- **Chapitres (L3)** : `chapter: "Titre"` sur un bloc **ouvre** un chapitre (il dure jusqu'au prochain). Effet : titre « CHAPITRE n » en haut à droite de l'image,
  et `build/<id>/chapters.txt` (lignes `m:ss Titre`, à coller dans la description YouTube). Règles YouTube contrôlées par le lint et à l'export : 1er chapitre à 0:00
  (donc `chapter:` sur le premier bloc), 3 chapitres minimum, 10 s minimum chacun (règles rappelées de mémoire : à confirmer dans l'aide YouTube).
  Le dernier chapitre va jusqu'à la fin ; ne pas ouvrir de chapitre sur un bloc final très court (le CTA).
- **Lint des longs (L3)** : durée estimée 4-8 min (600-1200 mots) ; bloc `rehook*` attendu dès ~2 min 30 ; **un seul** CTA parlé, dans le dernier bloc ;
  titres de chapitres ≤ 48 caractères et uniques ; `overlay` déconseillé. `long-02` (démo de ~100 s) garde donc 1 avertissement de durée : c'est normal.
- Ce qui reste (hors MVP) : optimisation du temps de rendu, barre de progression, plan « fil rouge » avec étape courante mise en évidence.

### Miniatures
- **Cadre** fin or → rose qui suit la forme de l'image (coins arrondis, en retrait du bord). `THUMB_FRAME=0` dans `.env` le coupe (test A/B de YouTube Studio : avec / sans).
- **Fond** = une image de la scène « constellation » de la vidéo (même `seed` = id du script, donc même disposition) ; `BG_STYLE=halo` restaure l'ancien fond de miniature.
- `python cli.py thumbnail <id…|--all>` (aussi appelé en fin de `build`) → `build/<id>/thumbnail.jpg` : même gabarit pour toutes les vidéos
  (fond sombre constellation, mascotte en contre-jour, logo, pastille produit, titre en Montserrat 900 majuscules, filet or → rose).
  Long = 1280×720 ; Short = 1080×1920, contenu dans la zone centrale 3:4 (couverture Reels/Facebook).
  JPEG ≤ 2 Mo (limite YouTube). Aucun appel réseau ni rendu vidéo nécessaire.
- Bloc YAML facultatif `thumbnail:` — `text` (accroche ≤ 7 mots ; `*mot*` = en or ; défaut = titre, tronqué si trop long), `badge`
  (défaut = 1er `overlay`), `mascot` / `pose` (défaut = 1er bloc). Le lint prévient si l'accroche dépasse 7 mots.
- Chapitres : inchangés (`chapters.txt`, à coller dans la description YouTube).

### Règle de boucle (Shorts) — obligatoire

Sur YouTube, Facebook, etc., un Short est **construit en boucle** : la fin doit se raccorder au début pour que la vidéo
redémarre sans que le spectateur s'en rende compte (temps de visionnage moyen artificiellement doublé, très bien vu des
algorithmes). Le `lint` vérifie ce qui est automatisable ; le raccord de phrase reste à valider **à l'oreille**.

| Règle | Contrôle |
|---|---|
| Le bloc `loop` reprend la carte du `hook` (`card_from: hook`, pas de `card` propre) | erreur de lint |
| Carte progressive (`terms`, `text_annotated`) → `card_state: initial` sur `loop` | erreur de lint |
| Carte non progressive → `card_state: plain` sur `loop` | avertissement |
| Même `overlay` (ou aucun) sur `hook` et `loop` | avertissement |
| **Dernière phrase suspendue** : finit par `…` `:` `—` `,` (pas de point final) | avertissement |
| Mascotte du `loop` ≠ celle du `hook` | rappel (compromis assumé, voir ci-dessous) |
| **`loop_sentence`** : la phrase ENTIÈRE, coupée en deux (fin du dernier bloc + 1re phrase du hook) | erreur de lint si `fin + début` ≠ `loop_sentence` ; avertissement si absent |
| La boucle lue à la suite forme-t-elle UNE phrase correcte ? | **à l'oreille** : le lint affiche la phrase reconstituée |

**Boucle grammaticale** : on écrit d'abord la phrase entière, puis on la coupe en deux. La fin du Short en est la première moitié (≤ 8 mots,
terminée par un mot-pivot : « que », « si »…, puis `…`), le début en est la seconde moitié, qui doit rester une phrase autonome (le spectateur
ne l'a pas entendue la première fois). Ex. : `loop_sentence: "Et c'est pour ça que ton diplôme français ne te dispense pas de l'examen civique."`
→ fin : « Et c'est pour ça que… » ; hook : « Ton diplôme français ne te dispense pas de l'examen civique. » Si le hook a plusieurs phrases, seule la
première complète la fin. Cette phrase entière est exemptée de la limite des 15 mots. `SHORT_TAIL_SECONDS` par défaut 0,05 s (pas de vide avant le hook).

Écriture : la dernière phrase reste en suspens et la première la complète, ou du moins la relance sans « salut ».
Exemple : `… sans jamais l'avoir apprise…` → `Il y a une raison qui bloque 9 candidats…`.

**Pas de CTA parlé** : dire « lien en bio » à voix haute casserait le raccord. Le CTA est visuel : pill « Lien en bio » +
**flèche animée** (`cta_arrow: true` par défaut, désactivable par script).

**Silence final** : Short = `SHORT_TAIL_SECONDS` (défaut 0,05 s) et la traîne du TTS après « que… » est coupée (`SHORT_VOICE_TAIL_DB`) : tout
vide entre « que » et le hook casse la phrase unique de la boucle (« tempo » entendu sur short-27). Vidéo longue = `TAIL_SECONDS` (0,4 s,
`.env` ou `config.py`) : la carte, la mascotte, le fond et le CTA sont prolongés, la musique continue puis s'estompe (`MUSIC_FADE_S`, 0,8 s).

### Garde-fous de rendu (défauts vus au visionnage du lot S50)

Chaque défaut constaté à l'œil est devenu une règle **bloquante** : il ne doit plus pouvoir arriver sans que la commande s'arrête.

| Défaut constaté | Garde-fou | Où |
|---|---|---|
| Un item de carte (`terms`/`plan`/`text_annotated`) apparaît APRÈS la voix (short-28 : « L'attestation » non reconnue) | L'ancre reconnaît l'élision (l', d', qu'…). `lint` : **erreur** si une ancre n'est dite que dans un bloc `revealed`/`initial` ou après la carte | `timeline._word_matches`, `lint._lint_anchor_range` |
| Un texte sort de sa carte (short-27 : choix trop long) | Le choix passe sur **2 lignes** (28 → 24 px). Si rien ne tient : `LayoutOverflow` → le **lint** (avant TTS) et le **build** s'arrêtent. Même refus pour `compare`, `terms`, `plan`, `text_annotated` | `layers._fit_lines`, `lint._lint_card_fit` |
| L'ASR écrit « 120 € », la voix dit « cent vingt euros » : mots non appariés, build refusé à 79 % (short-29) | Les nombres ASR sont convertis en mots (0-9999, €, %, h) avant l'alignement | `textutil.spoken_forms`, `align.expand_asr` |

Un script avec une carte longue ou une ancre mal placée est refusé dès `python cli.py lint`, avant tout appel TTS payant.

---

## 8. Dépannage

| Symptôme | Cause probable | Action |
|---|---|---|
| `ffmpeg` introuvable | environnement non activé | `conda activate llamakusi_pipeline_youtube` |
| `UnicodeEncodeError` | UTF-8 non actif | `conda env config vars set PYTHONUTF8=1`, puis réactiver l'env |
| `polices absentes` / `mascotte absente` | assets non téléchargés | `python cli.py fetch-assets` |
| `alignement insuffisant (<90 %)` | ASR a mal compris la voix | réécouter `voice.wav`, sinon `build … --proportional` |
| `LayoutOverflow` / `trop long pour son cadre` | texte d'une carte trop long | raccourcir le texte indiqué (le message le cite) |
| Musique trop faible / trop forte | gain | `MUSIC_GAIN_DB` dans `.env` |
| Pas de musique | fichier absent | déposer `assets\music\bed.mp3` (ou `MUSIC_FILE`) |
| `preview.jpg` introuvable | `preview` pas lancé | `python cli.py preview <id>` après un build |
| Erreur 403/429 Gemini | quota / facturation | vérifier le projet dans AI Studio |
| `pip install` a changé | nouvelle dépendance (numpy) | `pip install -r requirements.txt` |


### Cartes à apparition progressive : `terms` et `text_annotated`

Ces cartes dévoilent leurs éléments **un par un pendant la voix**. Chaque élément est déclenché par un **mot
d'ancrage** : il apparaît à l'instant où la voix le prononce (timings réels de l'ASR). Les éléments sont listés
**dans l'ordre où la voix les nomme**.

```yaml
# terms : N lignes « terme + définition » (cases « ? » tant que non dévoilées)
card:
  kind: terms
  data:
    label: Vocabulaire · Préfecture
    items:
    - term: Récépissé
      definition: Papier provisoire qui prouve que ta demande est en cours
      at: récépissé          # optionnel : mot de la voix qui déclenche (défaut : 1er mot de `term`)

# text_annotated : un texte d'exemple, d'abord DÉSORDONNÉ, puis RÉORGANISÉ en blocs colorés
card:
  kind: text_annotated
  data:
    label: Exemple · Faut-il limiter les écrans ?
    shuffled: [2, 0, 3, 1]   # ordre d'affichage avant réorganisation (défaut : ordre inverse)
    parts:                   # ordre LOGIQUE (= ordre dans lequel la voix les nomme)
    - role: intro            # intro | argument | conclusion  (couleur de l'étiquette)
      label: Intro           # texte de la pastille (défaut : le rôle)
      at: intro              # mot de la voix qui fait apparaître la pastille (défaut : label, puis rôle)
      text: Aujourd'hui, les enfants passent beaucoup de temps devant les écrans.
```

Cycle typique d'un Short (la carte est définie dans `hook`, les autres blocs font `card_from: hook`) :

| Bloc | `card_state` | Ce qu'on voit |
|---|---|---|
| `hook` | `plain` | tout masqué (`terms` : cases « ? ») / texte désordonné sans étiquette |
| `build` | `plain` | un élément apparaît à chaque mot d'ancrage (le dernier apparu est mis en évidence) |
| `payoff` | `revealed` | tout dévoilé (`text_annotated` : texte réordonné, blocs colorés) |
| `loop` | `initial` (ou `plain`) | `initial` = retour à l'état de l'accroche ; `plain` = tout reste dévoilé, sans mise en évidence |

Règles d'ancrage :
- `at` accepte le pluriel (`argument` ↔ `arguments`) et `mot#2` pour « 2e occurrence du mot » (après l'ancre
  précédente). Utile si le mot est déjà prononcé plus tôt (dans le hook, par exemple).
- Une ancre introuvable est signalée **par `lint`, avant tout appel TTS** (erreur bloquante).
- **L'ancre doit être un mot isolé** de la voix : `l'épreuve` (= un seul mot pour le code) ne peut pas être ciblé par `épreuve`, ni `d'abord` par `abord` ;
  choisir un autre mot de la phrase. Les ancres sont cherchées dans **toute la voix du script**, à partir de la première : un mot déjà prononcé dans un bloc
  antérieur déclencherait l'apparition trop tôt. Le `lint` **avertit** quand une ancre tombe dans un bloc où la carte n'est pas affichée ; corriger la voix
  ou cibler la bonne occurrence (`mot#2`).
- Limites de lisibilité (`lint` avertit au-delà) : 4 lignes pour `terms`, 5 parties pour `text_annotated`.
- La bascule « désordonné → réorganisé » est une coupe franche (pas d'animation) : voir §9.

---

## 9. Ce qui n'existe pas encore

- Génération automatique des scripts (section 2).
- Transition animée pour la réorganisation de `text_annotated` (aujourd'hui : coupe franche).
- Boucle visuelle complète : la mascotte finit `heureux` alors que le hook commence `perplexe` (coupe visible).
- Baisse automatique de la musique quand la voix parle (« ducking ») : aujourd'hui un niveau fixe.

## Aperçu avec l'interface des réseaux sociaux

`python ui_preview.py build/short-03/out.mp4 --platform all --zones` superpose une maquette (YouTube Shorts, TikTok, Reels ; YouTube pour le 16:9)
sur une vidéo ou une image et écrit `<nom>.ui-<plateforme>.<ext>` ; `--zones` colore en rouge les zones à éviter. Maquette approximative :
valider dans YouTube Studio.

`python cli.py build <id>` génère **automatiquement** à la fin, en plus de `out.mp4` (sans interface), UNE image `build/<id>/preview_reseaux.png`
(short : YouTube, TikTok, Instagram côte à côte ; long : YouTube) et l'ouvre sous Windows. `--no-preview` la désactive.


## Test A/B titre + miniature (longs uniquement)

YouTube Studio > Détails > A/B Testing (bureau, hors Shorts, jusqu'à 3 variantes, gagnant au watch time).
- Script long : `publish.title_variants` (2 titres B et C ; A = `title`, mot-clé dans les 40 premiers caractères, ≤ 60 car.) et, facultatif, `thumbnail.variant_texts` (accroches des miniatures B et C).
- `build` / `thumbnail` / `studio` génèrent `thumbnail.jpg` (A, classique), `thumbnail_B.jpg` (gros plan expressif), `thumbnail_C.jpg` (mascotte à gauche, texte à droite) ; la mascotte de B et C **tourne à chaque vidéo** (n° de l'id, jamais celle de A ni de l'autre style) ; `studio.txt` contient la section **TEST A/B** (combinaisons A/B/C). Sans `title_variants` : « Miniature seule » (titre A).
- Ne rien modifier pendant le test (il s'arrête). Noter le gagnant (part du watch time) pour décider du style par défaut après 4 à 6 longs.
- **Shorts** : une seule miniature, mais la mascotte tourne aussi à chaque vidéo (même règle que B/C : n° de l'id, jamais celle du premier bloc) ; la **mise en page** tourne aussi (4 variantes `SHORT_PRESETS`, rang de l'id modulo 4, mascotte toujours centrée : texte en haut + mascotte moyenne ; mascotte en haut + texte en bas ; grande mascotte en bas + texte plus petit ; mascotte en haut + gros texte en bas). La mascotte reste toujours entière (marge de sécurité).
- **Couverture TikTok (Shorts)** : `build` / `thumbnail` / `studio` écrivent aussi `tiktok_cover.jpg` (1080×1920, < 2 Mo). Même mascotte et même rang de mise en page que la miniature YouTube Short, mais cadre, marque, texte et mascotte sont recalés dans la bande **3:4 centrée (y 240-1680)** que la grille du profil TikTok découpe (`LAYOUTS["tiktok"]`, `TIKTOK_PRESETS`). À importer à la main depuis la galerie du téléphone (TikTok → Modifier la couverture). Pas de couverture pour les longs.

## Shorts Quiz (pilier G) : 1 Short = 1 question réelle de CO ou de CE

Intégré à la cadence hebdomadaire par défaut depuis le lot 2026-S51 : **2 Quiz par semaine** (1 CO + 1 CE), voir § `week`.

- **Création** : `python cli.py quiz co|ce <uuid-question> [--id short-NN]` lit la question en base (clé Supabase du `.env`) et écrit `scripts/<id>.yaml` en `status: draft` (relire, `lint`, `approve`, `build` comme tout Short). La formule de hook est choisie différente du Short précédent (rotation imposée par le lint).
- **CO** (table `co_scenario_questions`) : seules les questions qui ont leur **propre** extrait (`audio_url` ≠ audio du sujet, ≤ 22 s) sont acceptées. Le bloc `hook` porte `clip: <url>` : l'extrait démarre dès la 1re image, joué tel quel (pas de TTS, sous-titres masqués), puis la voix reprend (« À toi de choisir : A, B, C ou D ? », réponse) (`pipeline/voice.py`, `clip_spans.json`).
- **CE** (format `trous` seulement) : on n'affiche que la phrase de la lacune (coupée après la 1re virgule suivant la lacune si > 18 mots, les autres lacunes de la phrase sont remplies avec leur bonne réponse) ; la lacune est lue « blanc » ; cette phrase lue EST le hook.
- **Gabarit commun (toutes épreuves, à reprendre pour EE/EO)** : 1) pas d'introduction parlée, la question est le hook ; 2) badge jaune sur 2 lignes `TEF IRN · niveau` / `Compréhension <épreuve>` (niveau lu en base) sur hook et loop (le rendu accepte « \n » dans `overlay`) ; 3) consigne écrite dans l'étiquette de la carte (`label`) ; 4) épreuves audio : `note: Active le son` sous la carte (visible hook/loop, masqué en `build` via `card_state: initial` pour libérer les sous-titres) ; 5) réponse surlignée avec la preuve entendue/lue en sous-titres ; 6) aucun jargon ni dépendance à la marque. Le lint avertit si un Quiz y déroge.
- **Publication** : `quiz:` (kind, question_id, scenario_id) donne le lien profond de `studio.txt` vers le MÊME sujet (`/tef-irn/comprehension-orale|ecrite/<scenario_id>`). Playlist `tef`, `first_comment` propre à chaque Short Quiz, aucune claim (exercice de langue, pas un fait à sourcer).
- `--dry` d'un script à `clip` télécharge l'extrait et remplace la voix par un bip (cache `voice_segments_dry`, jamais mélangé aux vrais segments TTS).

