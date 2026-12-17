# Paiements Stripe

Deux formules par palier payant (Essentiel, Premium, Super Premium) : **abonnement mensuel** et **forfait 4 mois** (paiement unique, sans renouvellement). Franchise en base de TVA (art. 293 B du CGI) : aucun taux de TVA configuré.

## 1. Flux

| Étape | Route / fichier | Rôle |
|---|---|---|
| Choix de l'offre | `src/components/landing/sections/Pricing.tsx` | Boutons actifs seulement si `NEXT_PUBLIC_STRIPE_CHECKOUT=on` |
| Création du paiement | `POST /api/checkout` | Reçoit `{ tier, cycle }` (jamais un ID de prix), crée le client Stripe (mémorisé dans `profiles.stripe_customer_id`), ouvre Checkout : mode `subscription` (mensuel) ou `payment` + `invoice_creation` (forfait) |
| Mise à jour du compte | `POST /api/stripe/webhook` | Seule source de vérité du palier. Signature vérifiée sur le corps brut, idempotence via `stripe_events` |
| Gestion par l'utilisateur | `POST /api/stripe/portal` | Portail client Stripe : changement d'offre, résiliation, moyens de paiement, factures |
| Historique | `GET /api/stripe/invoices` | 24 dernières factures du client (brouillons et annulées exclues), lien PDF |
| Fin des forfaits | `GET /api/cron/expire-forfaits` | Cron quotidien (00:10 UTC, `vercel.json`), protégé par `CRON_SECRET` |

Correspondance palier/durée ↔ prix : `src/lib/stripe-plans.ts` (noms des variables `STRIPE_PRICE_*`, IDs dans l'environnement).

## 2. Événements webhook (6)

`checkout.session.completed`, `customer.subscription.updated`, `customer.subscription.deleted`, `invoice.paid`, `invoice.payment_failed`, `charge.refunded`.

Le client ne peut jamais modifier lui-même ces colonnes : le trigger `prevent_self_admin_escalation` les rétablit silencieusement (seul le rôle `service_role` écrit).

## 3. Données (`profiles`, migration `20261210150000_stripe_subscription_columns.sql`)

| Colonne | Valeurs |
|---|---|
| `stripe_customer_id`, `stripe_subscription_id` | IDs Stripe |
| `subscription_tier` | `gratuit`, `essentiel`, `premium`, `super_premium` |
| `subscription_status` | `active`, `canceling` (résiliation programmée, accès conservé), `past_due`, `refunded`, `expired` |
| `billing_cycle` | `monthly`, `4months`, `null` |
| `subscription_ends_at` | Fin de période (mensuel) ou d'accès (forfait) |

Table `stripe_events` (clé primaire = ID d'événement Stripe) : évite de traiter deux fois le même événement. Une erreur de traitement supprime la ligne pour que Stripe puisse réessayer.

## 4. Règles métier

- Accès conservé en `past_due` (Stripe relance), puis retour à Gratuit si l'abonnement est supprimé.
- Remboursement **total** : retour immédiat à Gratuit (`refunded`). Remboursement partiel : ignoré.
- Garantie de remboursement de 14 jours (CGU).
- Abonné mensuel qui rachète : renvoyé vers le portail (pas de 2e abonnement). Détenteur d'un forfait : message d'attente jusqu'à la date de fin (réponse 409).
- Forfait 4 mois : Stripe n'envoie aucun événement à l'échéance, d'où le cron `expire-forfaits`. **Ne pas l'appeler à la main sur la base partagée** : il met à jour tous les profils expirés.
- SDK v22 (API `2026-06-24.dahlia`) : `current_period_end` se lit sur `subscription.items.data[0]` ; la résiliation depuis le portail pose `cancel_at` ; l'abonnement d'une facture est dans `invoice.parent.subscription_details.subscription`.

## 5. Variables d'environnement

Voir `AGENTS.md` (liste complète). Points d'attention :
- `STRIPE_WEBHOOK_SECRET` : un secret **distinct** par point d'accès (CLI locale, webhook de production). Ne jamais réutiliser celui de la CLI en production.
- `CRON_SECRET` : valeur inventée en local ; ne jamais utiliser le vrai secret Vercel en local.
- `.env.local` n'est jamais commité.
- Test et production ont des IDs `price_…` différents. Vercel Production ne passe aux valeurs live qu'à la mise en production (section 7).

## 6. Tester en local

1. `stripe listen --forward-to localhost:3000/api/stripe/webhook` (la CLI affiche son propre `whsec_`).
2. Utiliser **uniquement le compte de test** (la base Supabase est partagée entre local et production) ; ne jamais tester avec un vrai utilisateur.
3. Cartes de test : `4242 4242 4242 4242` (succès), `4000 0000 0000 0002` (refus), `4000 0025 0000 3155` (3D Secure), `4000 0000 0000 9995` (fonds insuffisants).
4. Pour simuler un état sans paiement, modifier le profil en SQL **en se faisant passer pour `service_role`** (sinon le trigger annule la modification) :

```sql
begin;
select set_config('request.jwt.claims','{"role":"service_role"}',true);
update profiles set subscription_tier='gratuit', billing_cycle=null,
  subscription_status=null, subscription_ends_at=null
where id=(select id from auth.users where email='<compte de test>') returning id;
commit;
```

## 7. Mise en production (liste de contrôle)

1. Produits et 6 prix créés en mode live.
2. Clés live et `STRIPE_PRICE_*` dans Vercel Production ; `NEXT_PUBLIC_SITE_URL`, `CRON_SECRET`.
3. Webhook public avec les 6 événements ci-dessus et son propre `whsec_`.
4. Portail client live : résiliation, changement d'offre, moyens de paiement, factures ; pause désactivée.
5. Paramètres de facture : nom de l'entreprise, adresse, SIRET, pied de page « TVA non applicable, art. 293 B du CGI ». Vérifier qu'une facture réelle affiche « payé » (et non un montant dû).
6. `NEXT_PUBLIC_STRIPE_CHECKOUT=on`, puis un vrai paiement suivi de son remboursement.
