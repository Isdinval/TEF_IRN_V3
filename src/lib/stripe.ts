import Stripe from "stripe";

/**
 * Client Stripe côté serveur uniquement (la clé secrète ne doit jamais
 * atteindre le navigateur). Pas de `apiVersion` forcée : on utilise celle
 * du SDK installé, dont les types correspondent aux objets reçus.
 * Retourne null si la clé n'est pas configurée.
 */
export function getStripe(): Stripe | null {
  const key = process.env.STRIPE_SECRET_KEY;
  return key ? new Stripe(key) : null;
}
