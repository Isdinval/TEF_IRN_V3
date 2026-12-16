import type { SubscriptionTier } from "@/lib/entitlements";

/**
 * Correspondance palier + durée <-> ID de prix Stripe.
 * Les IDs vivent dans les variables d'environnement (différents en test et
 * en production) ; ce fichier ne contient que les noms des variables.
 * Source de vérité côté serveur : le client n'envoie jamais un ID de prix.
 */
export type PaidTier = Exclude<SubscriptionTier, "gratuit">;
export type BillingCycle = "monthly" | "4months";

const PRICE_ENV: Record<PaidTier, Record<BillingCycle, string>> = {
  essentiel: {
    monthly: "STRIPE_PRICE_ESSENTIEL_MONTHLY",
    "4months": "STRIPE_PRICE_ESSENTIEL_4MONTHS",
  },
  premium: {
    monthly: "STRIPE_PRICE_PREMIUM_MONTHLY",
    "4months": "STRIPE_PRICE_PREMIUM_4MONTHS",
  },
  super_premium: {
    monthly: "STRIPE_PRICE_SUPER_PREMIUM_MONTHLY",
    "4months": "STRIPE_PRICE_SUPER_PREMIUM_4MONTHS",
  },
};

export function getPriceId(tier: PaidTier, cycle: BillingCycle): string | null {
  return process.env[PRICE_ENV[tier][cycle]] || null;
}

export function planFromPriceId(
  priceId: string | null | undefined
): { tier: PaidTier; cycle: BillingCycle } | null {
  if (!priceId) return null;
  for (const tier of Object.keys(PRICE_ENV) as PaidTier[]) {
    for (const cycle of Object.keys(PRICE_ENV[tier]) as BillingCycle[]) {
      if (process.env[PRICE_ENV[tier][cycle]] === priceId) return { tier, cycle };
    }
  }
  return null;
}

/** Ajoute des mois en UTC en plafonnant au dernier jour du mois (31 oct + 4 mois = 28/29 fév). */
export function addMonths(date: Date, months: number): Date {
  const d = new Date(date.getTime());
  const day = d.getUTCDate();
  d.setUTCDate(1);
  d.setUTCMonth(d.getUTCMonth() + months);
  const lastDay = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate();
  d.setUTCDate(Math.min(day, lastDay));
  return d;
}
