# Clés API Supabase (publishable / secret) — LlamaKusi

Depuis 2026-12, l'app et le pipeline vidéo utilisent les nouvelles clés Supabase (`sb_publishable_...` / `sb_secret_...`), qui remplacent les anciennes clés JWT `anon` / `service_role` (retrait prévu par Supabase début 2027).

## 1. Convention actuelle

| Variable | Rôle | Lue par |
|---|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` | URL du projet (non sensible) | App Next.js + pipeline Python |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Clé publique, respecte RLS (remplace `NEXT_PUBLIC_SUPABASE_ANON_KEY`) | `src/lib/supabase.ts`, `supabase-server.ts`, `src/middleware.ts`, `api/coach/chat/route.ts`, `src/lib/og/data.ts` |
| `SUPABASE_SECRET_KEY` | Clé admin, contourne RLS, **server-only** (remplace `SUPABASE_SERVICE_ROLE_KEY`) | `src/lib/supabase-admin.ts` (23 routes/libs — cron, admin, Stripe webhook, etc.) et le pipeline vidéo |

Le pipeline vidéo (`llamakusi-video-pipeline/pipeline/supabase_source.py`, fonction `_headers()`) essaie d'abord les nouveaux noms, puis retombe sur les anciens (`SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_ANON_KEY`) s'ils sont absents — filet de sécurité temporaire, pas une raison de ne pas migrer un fichier `.env` oublié.

## 2. Règle d'or sur les secrets

`SUPABASE_SECRET_KEY` donne un accès admin total à la base (bypass RLS sur toutes les tables). Elle ne doit **jamais** apparaître en clair dans un fichier suivi par Git — y compris `.env.example`, qui ne doit contenir que des valeurs vides ou des placeholders manifestement faux, jamais une vraie clé.

> Contexte : une vraie clé `service_role` a fui dans `llamakusi-video-pipeline/.env.example` (commit du 2026-12-17), corrigée le 2026-12-20 par rotation complète des clés Supabase (désactivation des clés legacy + révocation du secret JWT qui les signait) et nettoyage du fichier.

Avant tout `git add`/`git commit` sur un fichier `.env*`, vérifier qu'aucune valeur réelle ne s'y trouve — un `.env.example` ne doit contenir que le nom des variables, pas leurs valeurs.

## 3. Si un client Supabase renvoie une erreur après un changement de clé

Erreurs à surveiller : `Your project's URL and Key are required to create a Supabase client` (variable absente — vérifier le nom exact côté Vercel/`.env`) ou `PGRST301 "Expected 3 parts in JWT; got 1"` (un composant tente de traiter la nouvelle clé comme un JWT). Supabase indique que toute version de `@supabase/supabase-js` / `@supabase/ssr` accepte les nouvelles clés sans changement de code ; si l'erreur persiste, mettre à jour ces deux packages (`package.json`, actuellement `^2.45.4` / `^0.5.2`, loin derrière les dernières versions).

## 4. Rotation d'une clé (en cas de nouvelle fuite)

1. Créer la nouvelle clé dans Supabase (Settings > API Keys).
2. La déployer partout où l'ancienne est utilisée (Vercel + fichiers `.env*` locaux de l'app et du pipeline).
3. Vérifier que tout fonctionne avec la nouvelle clé (app + pipeline).
4. Désactiver les clés legacy concernées (Settings > API Keys), puis révoquer le secret JWT associé (Settings > JWT Keys) — pas besoin d'attendre le délai habituel en cas d'incident actif (fuite).
