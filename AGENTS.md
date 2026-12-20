# AGENTS.md — Instructions pour agents IA (Jules, Claude Code, Copilot)

> Ce fichier est lu automatiquement par Jules (Google), Claude Code et GitHub Copilot.
> Il contient les règles absolues, la carte du projet et les conventions à respecter.

---

## ⚠️ Avertissement framework critique

**Ce projet utilise Next.js 15 avec l'App Router.** Les APIs, conventions et structure de fichiers sont significativement différents des versions antérieures à Next.js 13. Avant d'écrire du code :

- Toute la logique de routage est dans `src/app/` — **pas de dossier `pages/`**
- Les Server Components sont le comportement par défaut — ajouter `"use client"` explicitement si nécessaire
- Les Route Handlers remplacent les anciens `pages/api/` → ils se trouvent dans `src/app/api/`
- **Tailwind CSS v4** est utilisé — la configuration diffère de v3 (pas de `tailwind.config.js` traditionnel)
- `@supabase/ssr` gère l'auth (pas `@supabase/auth-helpers-nextjs` qui est déprécié)

---

## Projet : LlamaKusi — Coach IA TEF IRN

Plateforme SaaS de préparation au **TEF IRN** (Test d'Évaluation de Français pour l'immigration et la nationalité française). L'application propose des exercices oraux et écrits adaptatifs, un coach IA conversationnel, et un suivi de progression.

**URL de production** : https://llamakusi.com

---

## Stack technique

- **Framework** : Next.js 15 (App Router, TypeScript)
- **Auth + DB** : Supabase (`@supabase/ssr` + `@supabase/supabase-js`)
- **Paiement** : Stripe (`stripe` server-side + `@stripe/stripe-js` client-side)
- **IA** : OpenAI API (package `openai` ^4.68)
- **UI** : Tailwind CSS v4 + shadcn/ui (`components.json` à la racine) + Framer Motion + Lucide React
- **Charts** : Recharts
- **Analytics** : PostHog (dashboards, sources et conventions de mesure : `docs/ops/analytics-posthog.md`)
- **Tests** : Playwright (`@playwright/test`)
- **Déploiement** : Vercel

---

## Structure des dossiers

```
src/app/
├── page.tsx                  # Landing page publique (/)
├── layout.tsx                # Layout racine (providers, fonts)
├── globals.css               # Styles globaux Tailwind v4
│
├── api/                      # Route Handlers Next.js 15 (server-side uniquement)
│   ├── exercise-complete/    # Point d'entrée unique post-exercice (attempts, XP, SRS, recommandations)
│   └── ...                   # Stripe webhooks, OpenAI, Supabase helpers
│
├── auth/
│   └── callback/             # Callback OAuth Supabase (magic link, Google, etc.)
│
├── tef-irn/                  # ⚠️ La quasi-totalité du produit vit sous ce préfixe de route (voir avertissement ci-dessous) — SAUF `examen-civique/` ci-dessous, hors préfixe
    ├── admin/generator/      # Interface admin de génération de contenu IA
    ├── comprehension-ecrite/ # Pratique libre CE : catalogue (filtres format/niveau) + `[scenarioId]` (tables `ce_scenarios`)
    ├── comprehension-orale/  # Pratique libre CO (tables `co_scenarios`) — niveaux pas encore alignés sur A2/B1/B2
    ├── correction/           # Correction écrite IA — feedback ligne par ligne
    ├── dashboard/            # Tableau de bord utilisateur (radar, historique, stats)
    ├── exam/                 # Simulation d'examen TEF IRN complet
    ├── exercice-gratuit/     # Page d'exercice sans authentification (acquisition)
    ├── grammar-check/        # Exercices "texte à trous" (type exercises.type = 'trous')
    ├── guides/               # Guides TEF IRN (pages publiques SEO)
    ├── lessons/              # Leçons + mini-quiz de fin de leçon (type 'qcm_centre_entrainement')
    ├── login/                # Authentification (Supabase Auth UI)
    ├── onboarding/           # Onboarding post-inscription (niveau initial, objectif)
    ├── oral/                 # Coach oral IA — simulation examinateur en temps réel
    ├── parcours/             # Parcours d'apprentissage par niveau/catégorie + moteur de recommandation
    ├── practice/             # Exercices adaptatifs généraux (type 'qcm', 'association')
    ├── pricing/              # Page tarifs + intégration Stripe Checkout
    ├── profile/              # Profil utilisateur
    ├── progression/          # Vue macro du parcours guidé (4 niveaux A1-B2 : parcours + EE + EO + examen blanc)
    ├── settings/             # Paramètres du compte
    ├── vocab/                # Entraînement vocabulaire (SRS dédié)
    └── writing/              # Exercices d'expression écrite (type 'ecrit')
│
└── examen-civique/           # ⚠️ Hors du préfixe /tef-irn/ — produit public dédié CSP / Carte de Résident / Naturalisation
    ├── centres/               # Carte des centres d'examen civique
    ├── eligibilite/            # Simulateur d'éligibilité (CSP / CR / Naturalisation)
    ├── entrainement/           # Entraînement libre au QCM civique
    ├── examen-blanc/           # Simulation d'examen civique blanc (40 questions)
    ├── guides/                 # Guides civiques publics (SEO) + guides/[slug]
    ├── livret/                 # Lecteur du livret du citoyen
    └── parcourir/              # Catalogue de navigation du contenu civique

supabase/
└── migrations/               # Migrations SQL — NE PAS modifier manuellement, créer un nouveau fichier

llamakusi-video-pipeline/     # Sous-projet Python AUTONOME (chaîne vidéo faceless YouTube/Facebook) — aucune dépendance avec l'app Next.js
                              # Lit Supabase (civic_questions, reviewed = true) et le Storage (mascotte) ; écrit aussi son propre registre (youtube_videos, youtube_captions, service_role, migration 20261218091839). Doc : son README.md + DOCUMENTATION.md
```

### ⚠️ Piège fréquent : le préfixe `/tef-irn/`

**Toutes les routes produit sont sous `src/app/tef-irn/`, pas directement sous `src/app/`, à une exception près : `src/app/examen-civique/`** (produit distinct, hors préfixe — voir arborescence ci-dessus). Un agent qui cherche `src/app/practice/page.tsx` ne trouvera rien — le vrai fichier est `src/app/tef-irn/practice/page.tsx`. Un agent qui cherche `src/app/tef-irn/examen-civique/` ne trouvera rien non plus — le vrai chemin est `src/app/examen-civique/`, à la racine. Le middleware normalise aussi une variante `/tef_irn` (underscore) vers `/tef-irn` (tiret) par redirection 301 — ne pas la retirer.

### Routes protégées vs publiques (source : `src/middleware.ts`, section `protectedRoutes`)

| Protégée (redirige vers `/tef-irn/login` si non connecté) | Publique ou "soft-gated" (accessible sans compte, fonctionnalités réduites) |
|---|---|
| `/tef-irn/dashboard` | `/tef-irn/` (landing) |
| `/tef-irn/practice` | `/tef-irn/guides` |
| `/tef-irn/writing` | `/tef-irn/pricing` |
| `/tef-irn/grammar-check` | `/tef-irn/exercice-gratuit` |
| `/tef-irn/vocab` | `/tef-irn/login` |
| `/tef-irn/oral` | `/tef-irn/parcours` (soft-gated : consultable sans compte, CTA connexion pour les exercices) |
| `/tef-irn/coach` | `/tef-irn/lessons` (soft-gated : lecture libre, quiz nécessite un compte) |
| `/tef-irn/correction` | `/tef-irn/onboarding`, `/tef-irn/admin/generator` (gérés par leur propre logique, pas par le middleware) |
| `/tef-irn/exam` | `/examen-civique/*` — **entièrement public**, aucune de ses routes (`centres`, `eligibilite`, `entrainement`, `examen-blanc`, `guides`, `guides/[slug]`, `livret`, `parcourir`) n'apparaît dans `protectedRoutes` |
| `/tef-irn/settings` | |
| `/tef-irn/profile` | |
| `/tef-irn/progression` | |

> ⚠️ Correction (07/09/2026) : `/tef-irn/exam` était précédemment documenté à tort comme "géré par sa propre logique" — il est en réalité listé dans `protectedRoutes` (`src/middleware.ts`) et redirige donc vers `/tef-irn/login` si non connecté, comme les autres routes protégées.

---

## Méthode de travail attendue des agents IA

Cette section s'applique à toute session de travail (Claude, Jules, Copilot) impliquant plusieurs échanges sur une même fonctionnalité — typiquement une refonte de page ou un chantier multi-fichiers.

### Déclencheur : mode "analyse complète"

Quand un message contient (ou reformule clairement) :

> « Compris ? Analyse mon besoin, complète-le, détaille-le. Problématique et objectifs du besoin. Analyse chain of thought. »

l'agent doit **toujours** produire une réponse structurée en 3 blocs, dans cet ordre, avant tout code :

1. **Problématique et objectifs du besoin** — reformuler le besoin réel derrière la demande, pas juste la paraphraser.
2. **Analyse chain-of-thought** — lecture effective du code/de la capture/des fichiers concernés (pas de suppositions non vérifiées), écarts entre l'existant et le besoin.
3. **Plan priorisé en MoSCoW** — `MUST HAVE` / `SHOULD HAVE` / `COULD HAVE` / `WON'T HAVE`, un item = une ligne actionnable, pas de formulation vague.

Ne jamais sauter à l'implémentation directement après ce type de message, même si la demande semble simple.

**Résumé simple obligatoire** : à chaque fois qu'un plan MoSCoW est produit (via ce déclencheur ou toute autre demande de plan), le faire suivre systématiquement d'un résumé simple, sans code ni détail d'implémentation, qui parle uniquement fonctionnalité/effet produit — compréhensible sans lire le code.

### Suivi du plan entre les messages

Une fois un plan MoSCoW validé par Olivier :

- **Rappeler le plan complet à jour en tête de chaque réponse suivante**, sous forme de tableau `# | Item | Statut`, avec un statut par ligne (`✅ Fait`, `🔨 En cours`, `🔴 À faire`, `🟠/🟡` pour les priorités secondaires, `🟢` pour "fait partiellement en marge d'un autre item").
- Le plan est un document vivant : il se met à jour à chaque item terminé, et peut s'enrichir en cours de route (ex. un bug remonté en review devient une ligne du plan, pas juste un aparté).
- **Un item à la fois** : proposer, obtenir la validation, implémenter, livrer le patch — ne pas enchaîner plusieurs items du plan dans un seul patch sauf demande explicite.
- Terminer chaque réponse par une section **prochaines étapes** explicite (ce qui est proposé ensuite, ou la question bloquante s'il y en a une).

### Synchronisation du dépôt

Olivier commit et push lui-même après chaque patch livré (l'agent n'a pas d'accès push). Avant de reprendre le travail sur un nouvel item du plan, toujours synchroniser avec la branche de travail en cours :

```bash
git fetch origin <branche>
git reset --hard FETCH_HEAD   # jamais git pull, pour éviter les conflits
```

---

## Conventions de code

### TypeScript
- Typage strict activé (`tsconfig.json`)
- Pas de `any` implicite
- Interfaces préférées aux `type` pour les objets publics
- Les types globaux partagés vont dans `src/types/`

### Composants React
- Server Components par défaut — ajouter `"use client"` uniquement si nécessaire (hooks, événements browser)
- Props typées avec une interface dédiée dans le même fichier
- Nommage : PascalCase pour les composants, kebab-case pour les fichiers (`my-component.tsx`)

### Pages admin — bandeau KPI
- `AdminKpiBand` (`src/components/shared/AdminKpiBand.tsx`) est le composant partagé pour tout bandeau de KPI en haut d'une page `/tef-irn/admin/*` — grille de cartes `{ label, value, tone? }` (`tone`: `default`/`success`/`warning`/`danger`). Toujours le réutiliser plutôt que dupliquer le markup carte.
- **Ne jamais calculer un KPI en réduisant un state déjà plafonné par `.limit()`** sur le select principal de la page — le compteur serait silencieusement faux dès que le volume réel dépasse la limite d'affichage. Deux cas :
  - Volume réel confirmé inférieur au `.limit()` de la page (vérifié en base) : dériver directement du state déjà chargé, via `useMemo`.
  - Volume qui dépasse ou peut dépasser le `.limit()` (ex. `exercises` ~1616 lignes vs `.limit(200)`, `civic_questions` 528 vs `.limit(200)`) : faire un fetch dédié, sans `.limit()`, en ne sélectionnant que les colonnes nécessaires au calcul (jamais `select("*")`). Pour un champ JSONB, utiliser l'aliasing de chemin PostgREST dans le select plutôt que de charger la colonne complète : `alias:content->explanations` renvoie directement la sous-valeur.
- Avant de deviner une répartition (catégorie, produit, etc.) depuis le `SELECT` partiel d'une page admin, vérifier le schéma et le volume réel en base (Supabase MCP `list_tables`/`execute_sql`) — un champ peut exister en base sans être sélectionné dans la page (ex. `exercises.lesson_id`, absent du `SELECT` de `admin/exercises` mais utilisé pour calculer les leçons sans exercice sur `admin/lessons`).

### Supabase
- Toujours utiliser les helpers `@supabase/ssr` — **ne jamais importer directement** `createClient` de `@supabase/supabase-js` dans des Server Components sans passer par `src/lib/supabase/`
- Le middleware (`middleware.ts`) gère le rafraîchissement de session — ne pas le supprimer
- Les migrations SQL sont dans `supabase/migrations/` — utiliser `npx supabase db push` pour les appliquer

### Stripe
- Les appels à l'API Stripe se font **uniquement côté serveur** (Route Handlers ou Server Actions)
- `STRIPE_SECRET_KEY` n'est jamais exposée côté client
- Le webhook est sur `/api/stripe/webhook` : **seule source de vérité** du palier (`subscription_tier`, `subscription_status`, `billing_cycle`, `subscription_ends_at`). Le client n'envoie jamais un ID de prix, seulement `{ tier, cycle }`.
- Les colonnes d'abonnement de `profiles` ne s'écrivent qu'avec le rôle `service_role` (un trigger annule toute autre modification).
- Flux, règles métier, tests et mise en production : `docs/ops/stripe-paiements.md`

### OpenAI
- Les appels OpenAI se font **exclusivement dans les Route Handlers** (`src/app/api/openai/`)
- `OPENAI_API_KEY` n'est jamais utilisée dans du code client-side
- Streaming possible via `Response` avec `ReadableStream`

### Styling
- ⚠️ **Lire `docs/product/design-system.md` avant toute création ou modification d'une page ou d'un composant visible.** C'est la source de vérité du design : couleurs (accent indigo unique, gris `zinc`), typographie, en-tête de page badge + titre + description, badges, boutons, cartes, états. Appliquer sa checklist de relecture UI (§9) avant chaque livraison.
- Toute nouvelle décision de design validée est ajoutée au design system dans le même patch que le code qui l'applique.
- « Revoir le design d'une page » = revue complète selon la checklist §9 du design system (en-tête, conteneur, couleurs, typographie, rayons/ombres, composants, mobile, RGAA), pas seulement les couleurs.
- Avant chaque livraison touchant une page visible : `npm run design:check` doit passer. Une page mise en conformité est ajoutée au tableau « Pages conformes » (§10) du design system.
- Tailwind CSS v4 — utiliser les classes utilitaires directement
- shadcn/ui pour les composants de base — ne pas modifier les fichiers dans `src/components/ui/` générés automatiquement
- Framer Motion pour les animations — uniquement dans des composants `"use client"`

---

## Moteur de recommandation d'exercices (`src/lib/`)

Point d'entrée unique côté serveur : `POST /api/exercise-complete` (`src/app/api/exercise-complete/route.ts`). **Les 3 pages qui enregistrent une tentative d'exercice (`practice`, `grammar-check`, le mini-quiz dans `lessons/[slug]`) doivent toutes appeler cette route** — ne jamais réintroduire un `supabase.from('exercise_attempts').insert()` direct côté client, ça prive silencieusement l'utilisateur du tracking d'erreurs, du SRS et des recommandations.

| Fichier | Rôle |
|---|---|
| `src/lib/recommendation-resolver.ts` | `resolveNextExercises()` — moteur de sélection unifié, appelé par `/parcours/[slug]` et `/lessons/[slug]/complete`. Priorité stricte par paliers (SRS dû > contexte leçon > jamais tenté > tenté), pas de formule pondérée. |
| `src/lib/recommendation-engine.ts` | `trackUserError()` (alimente `user_errors`) + `analyzeUserErrorsAndRecommend()` (alimente la table `recommendations` avec une raison textuelle, pour affichage futur côté coach/dashboard). |
| `src/lib/srs-engine.ts` | `updateVocabularySRS()` — **client navigateur uniquement**, appelé depuis `vocab/page.tsx` (composant client). |
| `src/lib/srs-engine-server.ts` | `updateSRS()` — **client serveur uniquement** (`@/lib/supabase-server`), appelé depuis `api/exercise-complete/route.ts`. |

**Piège à ne pas réintroduire** : ces deux derniers fichiers ont été séparés volontairement. Mélanger les deux fonctions SRS dans un seul fichier avec les deux clients Supabase importés en haut cassait le build (`next/headers` ne peut pas être bundlé dans un composant client) dès qu'un composant client important une seule des deux fonctions du fichier. Toujours garder une frontière stricte fichier serveur / fichier client pour ce genre d'utilitaire partagé.

### Taxonomie des types d'exercices (`exercises.type`)

Trois types actifs, chacun lié à une page précise — ne pas les confondre, c'est la source de bug la plus fréquente rencontrée sur ce module :

| `type` | Page qui le consomme | Usage |
|---|---|---|
| `qcm` | `/tef-irn/practice/[id]` | Entraînement QCM général |
| `trous` | `/tef-irn/grammar-check/[id]` | Texte à trous |
| `qcm_centre_entrainement` | `lessons/[slug]/page.tsx` (mini-quiz de fin de leçon) | Un seul exercice par leçon, filtré par `lesson_id` + `type` |

`reformulage`, `ecrit` et `oral` existent dans la contrainte `CHECK` de la table mais ne sont pas consommés par le moteur de recommandation.

### Mode académique (parcours guidé) : quota d'exercices

En mode `académique` (`profiles.learning_mode`), une leçon terminée ne débloque la suivante qu'après **3 QCM ET 3 Chasse aux erreurs** (deux seuils indépendants, plafonnés au nombre d'exercices de ce type réellement disponibles sur la leçon — jamais un objectif impossible à atteindre). En mode `libre`, aucun quota ne s'applique.

Deux fonctions dans `src/lib/parcours.ts` sont la SEULE source de vérité pour ce calcul — ne jamais réintroduire une requête `exercise_attempts` locale à une page pour ça :
- `getTrulyCompletedLessonIds()` — la règle de déblocage elle-même (utilisée par `/parcours/[slug]` et `/lessons/[slug]`).
- `getLessonExerciseQuota(userId, lessonId, type, supabase, required)` — le quota affiché à l'écran (badge), utilisé par `/lessons/[slug]/complete`, `/practice/[id]` et `/grammar-check/[id]` : un exercice fait depuis n'importe laquelle de ces 3 pages (y compris via les boutons QCM/Chasse aux erreurs de la TopBar) doit afficher le même compteur.

La page `/tef-irn/progression` (`src/lib/progression.ts`) donne la vue macro correspondante : par niveau CECRL (A1 à B2), statut de chaque parcours puis, une fois tous terminés, checkpoints Expression Écrite / Expression Orale / Examen blanc. Ces 3 checkpoints n'existent qu'à partir du niveau A2 (contraintes `CHECK` sur `writing_exam_scenarios.level` et `oral_session_results.level` — aucun contenu EE/EO/Examen n'existe encore au niveau A1). Aucun gating dur : l'entraînement libre reste toujours accessible, ces checkpoints ne sont qu'une recommandation visuelle.

---

### Pratique libre CE (`comprehension-ecrite/`, tables `ce_scenarios`)

Sujets autonomes de Compréhension Écrite, **dissociés de l'Examen Blanc** (`exam_questions`, qui garde ses niveaux composites). Conventions permanentes — détail dans `docs/calibration/ce-pratique-libre.md` :

- Un sujet = **exactement 5 questions**. Niveaux **`A2` / `B1` / `B2` uniquement** (jamais de plage type `A2-B1`). 5 formats : `court`, `trous`, `multi_texte`, `long_admin`, `article_presse`. Cible : 5 sujets par couple niveau × format (atteinte : 75 sujets).
- Chaque `question` est une **vraie interrogative** (finit par « ? ») ; en `multi_texte` : situation + question. La consigne par format est affichée par l'UI (`FORMAT_CONSIGNES`), pas stockée en base.
- Options : la bonne réponse n'est pas la plus longue dans plus de 2 questions sur 5, pas de distracteur absolu, lettres correctes réparties (≥ 3 lettres, ≤ 2 fois la même par sujet), une seule réponse cohérente par lacune en `trous`.
- **Ajouter du contenu uniquement via le skill `llamakusi-ce-scenario-content`** (validation `validate_content.py` puis SQL généré par `build_sql.py`), sous forme de migration à garde-fou d'idempotence, testée localement puis exécutée manuellement dans le SQL Editor Supabase.
- Supprimer des sujets : purger d'abord `ce_scenario_attempts` (FK sans `ON DELETE CASCADE`).
- Ne pas confondre avec `llamakusi-ce-content` / `exam_questions` (création d'un Examen Blanc).

### Quota freemium de la pratique libre CE/CO

Gratuit : **1 sujet CE + 1 sujet CO par jour** (jour UTC), payants illimités. Unité = le sujet distinct, dérivé des tentatives (`src/lib/comprehension-quota.ts`, constante `FREE_DAILY_SCENARIOS`) — **ne pas** réutiliser `checkAiRateLimit` / `ExercisePracticeType` pour ce cas (ils comptent des appels, pas des sujets). Toute nouvelle route ou page qui délivre la correction d'un sujet CE/CO doit appeler `checkComprehensionQuota()` côté serveur avant de corriger. Détail : `docs/calibration/ce-pratique-libre.md` §2 et `docs/architecture/ai-systems.md` §5.

Depuis le 2026-09-22, un sujet terminé donne aussi de l'XP et compte pour la série de jours (`awardXpAndStreak()`, `src/lib/xp-streak.ts`, factorisé avec `api/exercise-complete`) et émet `exercise_completed` (`exercise_type: 'ce'|'co'`) — voir `docs/architecture/ai-systems.md` §5.

### Essai gratuit du simulateur d'examen blanc (CE/CO)

Depuis le 2026-09-22 : `hasFullExam` (voir `src/lib/entitlements.ts`) verrouille `/tef-irn/exam` à partir d'Essentiel, mais Gratuit n'est pas totalement exclu — il a droit à **1 section CE + 1 section CO à vie**, tous examens confondus, dérivé de `exam_ce_co_attempts` (`src/lib/exam-quota.ts`, `checkExamSectionTrial()` — pas de nouvelle colonne : la présence d'une tentative pour la section suffit). EE et EO de l'examen blanc gardent leurs droits existants (`hasExamWritingCorrection`, `hasOralCoach`), inchangés. Vérifié en deux temps, même duo que la pratique libre CE/CO : `api/exam/check` (lecture seule, appelé par `SectionTransition.tsx` avant le bouton "Commencer l'épreuve") et `api/exam/ce-co-complete` (403 qui fait autorité, avant toute correction). Détail : `docs/architecture/ai-systems.md` §6.

## Variables d'environnement requises

```
NEXT_PUBLIC_SUPABASE_URL
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
SUPABASE_SECRET_KEY
OPENAI_API_KEY
NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY
STRIPE_SECRET_KEY
STRIPE_WEBHOOK_SECRET
NEXT_PUBLIC_STRIPE_CHECKOUT        ("on" pour activer les boutons de paiement de la page Tarifs ; absent = inscription seule)
NEXT_PUBLIC_SITE_URL            (URL publique, ex. https://llamakusi.com — retours Stripe, liens email)
STRIPE_PRICE_ESSENTIEL_MONTHLY / STRIPE_PRICE_ESSENTIEL_4MONTHS
STRIPE_PRICE_PREMIUM_MONTHLY / STRIPE_PRICE_PREMIUM_4MONTHS
STRIPE_PRICE_SUPER_PREMIUM_MONTHLY / STRIPE_PRICE_SUPER_PREMIUM_4MONTHS
                                (IDs `price_…` Stripe, différents en test et en production — voir src/lib/stripe-plans.ts)
NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN (erreur levée en dev si absente)
NEXT_PUBLIC_POSTHOG_HOST          (erreur levée en dev si absente)
SUPABASE_SECRET_KEY             (server-only, jobs cron/admin — voir src/lib/supabase-admin.ts)
RESEND_API_KEY                  (rappels email SRS, voir /api/cron/srs-reminders)
RESEND_FROM_EMAIL
CRON_SECRET                     (vérifie l'appel Vercel Cron sur /api/cron/srs-reminders et /api/cron/expire-forfaits)
```

Convention des clés Supabase (publishable/secret), règle sur les secrets dans `.env*`, et procédure de rotation : `docs/ops/supabase-api-keys.md`.

---

## Ce qu'il ne faut jamais faire

- ❌ Créer des fichiers dans `src/pages/` — App Router uniquement
- ❌ Utiliser `getServerSideProps` ou `getStaticProps` — remplacés par les Server Components et `fetch` avec cache
- ❌ Appeler l'API OpenAI depuis le client — sécurité de la clé API
- ❌ Appeler l'API Stripe (secret key) depuis le client
- ❌ Modifier les fichiers `supabase/migrations/` manuellement sans créer une nouvelle migration
- ❌ Utiliser `@supabase/auth-helpers-nextjs` — déprécié, remplacé par `@supabase/ssr`
- ❌ Modifier `src/components/ui/` manuellement (fichiers gérés par shadcn CLI)
- ❌ Recoder à la main un motif UI déjà standardisé (en-tête de page, bandeau KPI admin…) ou introduire des couleurs hors de la palette de `docs/product/design-system.md` (`slate`, `gray`, `violet`, `purple`, `rose`…)
- ❌ Insérer une tentative d'exercice directement (`exercise_attempts.insert()` côté client) au lieu d'appeler `POST /api/exercise-complete` — ça contourne le tracking d'erreurs, le SRS et les recommandations
- ❌ Mélanger un import `@/lib/supabase` (client) et `@/lib/supabase-server` (serveur) dans le même fichier `src/lib/` partagé entre composants client et server — voir `srs-engine.ts` / `srs-engine-server.ts` pour le pattern correct de séparation

---

## Commandes utiles

```bash
npm run dev              # Serveur de développement
npm run build            # Build de production
npm run lint             # ESLint
npx playwright test      # Tests E2E
npx supabase db push     # Appliquer les migrations
npx shadcn@latest add <composant>  # Ajouter un composant shadcn/ui
```

### Identité Git obligatoire — commits et PR au nom d'Olivier

⚠️ **Obligatoire, sans exception** : tout commit créé par un agent IA sur ce projet (Claude Code ou autre) doit être signé avec l'identité d'Olivier, jamais celle de l'agent/outil :

```bash
git config user.name "Olivier RAYMOND"
git config user.email "olivier.raymond.17@eigsi.fr"
```

À vérifier/appliquer en tout début de session (`git config user.name` / `git config user.email`) avant le premier commit, sur chaque nouveau clone ou conteneur — ne jamais laisser l'identité par défaut de l'outil (ex. `Claude <noreply@anthropic.com>`).

Même exigence pour toute pull request ouverte par un agent : elle doit être créée sous le compte GitHub d'Olivier (`Isdinval`), jamais sous un compte/bot lié à l'outil IA. Si l'outil utilisé ne permet pas de choisir cette identité (ex. connecteur/app GitHub tiers plutôt que le compte personnel), le signaler explicitement à Olivier avant de créer la PR plutôt que de la créer sous une autre identité par défaut.

Rappel : cette règle porte sur l'auteur du commit/PR (l'identité git/GitHub), pas sur le contenu — les règles ci-dessous (pas de ligne d'attribution IA, pas de lien de session) restent valables en plus de celle-ci, pas à la place.

### Génération de patchs

Toujours utiliser `git format-patch` (jamais `git diff`) pour fournir un patch à appliquer :

```bash
git format-patch -1 HEAD          # patch du dernier commit
git format-patch main..HEAD       # patch de tous les commits depuis main
```

Un patch `git diff` n'a pas de métadonnées (`From`, `Date`, `Subject`) et n'est pas applicable avec `git am`.

### Commande à coller après chaque patch livré

En plus du fichier `.patch`, toujours fournir la commande exacte à coller pour l'appliquer. Le patch téléchargé atterrit dans le dossier **Téléchargements** Windows d'Olivier, jamais à la racine du repo :

```
git am C:\Users\Olivi\Downloads\<nom-du-fichier>.patch
```

Exemple :

```
git am C:\Users\Olivi\Downloads\0001-fix-parcours-corrige-le-bouton-invisible-de-la-card-.patch
```

### Style de communication

Olivier préfère que les réponses (analyses, résumés, "prochaines étapes") parlent de **fonctionnalité** plutôt que de détails de code/implémentation — c'est plus lisible pour lui. Les patchs restent livrés normalement (fichier `.patch` + commande `git am` + nom/description de commit), mais le texte explicatif qui les entoure doit décrire l'effet côté produit, pas le détail technique de la modification.

### Description de PR à la fin d'un plan

Quand un plan (ensemble d'items validés par Olivier) est entièrement livré — dernier patch du lot — toujours fournir automatiquement, sans qu'il ait à le redemander, un titre de PR suggéré + une description Markdown prête à coller (section "Résumé", "Changements" en liste à puces reprenant les vrais commits du plan via `git log <base>..HEAD --oneline --no-merges`, et "Tests effectués" si des vérifications ont été faites : `tsc --noEmit`, `npm run lint`, `npm run build`, requêtes Supabase de contrôle, etc.). Ne pas inventer de contenu : la description reflète les commits réels, pas un résumé approximatif de la conversation.

**Titre de PR** : toujours au format Conventional Commits (`feat(scope): ...`, `fix(scope): ...`, `chore(scope): ...`, etc.), jamais une phrase libre en français. Si le lot mélange plusieurs types de commits (ex. `fix` + `feat`), choisir le type dominant côté effet produit pour le titre (typiquement `feat` si une nouvelle fonctionnalité est visible pour l'utilisateur, même si des `fix` l'accompagnent) ; le détail par commit reste de toute façon listé dans la section "Changements".

⚠️ **Ne jamais ajouter de ligne d'attribution IA** (type "🤖 Generated with [Claude Code](...)" ou toute variante, quel que soit l'agent utilisé) dans une description de PR ou un message de commit sur ce projet. Olivier est toujours l'auteur/générateur déclaré du code, quel que soit l'outil utilisé pour le produire.

⚠️ **Ne jamais inclure de lien de session** (type `https://claude.ai/code/session_...` ou toute variante équivalente d'un autre outil agentique) dans une description de PR ou un message de commit sur ce projet — même règle et même raison que l'attribution IA ci-dessus.

⚠️ **Vérifier systématiquement après la création d'une PR** (pas seulement au moment de rédiger le texte envoyé) que sa description ne contient ni ligne d'attribution IA ni lien de session : certains outils/connecteurs ajoutent automatiquement un footer de ce type après coup, même quand le texte fourni ne le contenait pas. Si c'est le cas, éditer immédiatement la description de la PR pour le retirer, sans attendre qu'Olivier le remarque.

---

## Domaine métier — TEF IRN

Le **TEF IRN** est un examen de français reconnu par les autorités françaises pour :
- La demande de **nationalité française**
- La demande de **carte de résident** (10 ans)

Niveaux cibles : A2 minimum (titre de séjourpluriannuelle), B1 (arte de résident de longue durée) et B2 (demande de nationalité française). 

Compétences évaluées : compréhension orale, compréhension écrite, expression orale, expression écrite.

Compétiteur principal mentionné dans l'app : **PrepMyFuture**.

### Second produit : Examen Civique (`src/app/examen-civique/`)

Distinct du TEF IRN — c'est le QCM de connaissances civiques (histoire, institutions, valeurs de la République), obligatoire depuis le 1er janvier 2026 pour la Carte de Séjour Pluriannuelle (CSP), la Carte de Résident (CR) et la naturalisation. LlamaKusi le traite comme un produit à part entière (hub, éligibilité, centres d'examen, entraînement, examen blanc, guides, livret du citoyen), entièrement public (voir table des routes ci-dessus), pensé comme un axe de cross-sell avec le TEF IRN plutôt qu'un simple module annexe.
