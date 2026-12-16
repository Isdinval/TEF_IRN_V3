/**
 * Source unique des prix et des droits affichés : la page Tarifs (Pricing.tsx)
 * et le fichier machine-readable /pricing.md (src/app/pricing.md/route.ts)
 * lisent ces données. Si un prix change, mettre aussi à jour la date
 * PRICING_LAST_UPDATED et le fichier public/llms.txt (tableau des tarifs).
 */
export const PRICING_LAST_UPDATED = "2026-12-16";

// Gratuit et Essentiel affichent leur liste complète (ce sont les 2 paliers de "base").
// Premium et Super Premium n'ajoutent qu'1 seule chose de plus que le palier en dessous
// (la durée du coach oral) — on l'affiche en delta ("Tout X, plus :") plutôt que de
// relister les 5 mêmes lignes 3 fois, ce qui gonflait inutilement la hauteur des cartes.
export interface Plan {
  name: string;
  priceMonthly: number;
  price4Months: number;
  desc: string;
  cta: string;
  highlight: boolean;
  badge?: string;
  guarantee: string | null;
  features?: string[];
  includesLabel?: string;
  deltaFeatures?: string[];
}

export const plans: Plan[] = [
  {
    name: "Gratuit",
    priceMonthly: 0,
    price4Months: 0,
    desc: "Pour découvrir la plateforme et tester votre niveau réel.",
    features: [
      "Test de positionnement A1 → B2",
      "1 correction d'Expression Écrite (à vie)",
      "1 session de Coach Oral (à vie)",
      "Accès libre aux fiches de vocabulaire",
      "3 exercices par jour (vocabulaire, QCM, chasse aux erreurs)",
      "1 sujet de Compréhension Écrite et 1 de Compréhension Orale par jour",
      "Entraînement Examen Civique illimité"
    ],
    cta: "Commencer gratuitement",
    highlight: false,
    guarantee: null
  },
  {
    name: "Essentiel",
    priceMonthly: 32.9,
    price4Months: 118.9,
    desc: "Pour progresser sérieusement à l'écrit et en compréhension, sans coach oral.",
    features: [
      "Coach Expression Écrite illimité",
      "Compréhension Écrite & Orale illimitée",
      "Tableau de bord de progression : points, séries de jours et radar de compétences",
      "Simulateur d'examen complet",
      "Entraînement Examen Civique illimité"
    ],
    cta: "Choisir Essentiel",
    highlight: false,
    guarantee: "Remboursé sous 14 jours, sans condition."
  },
  {
    name: "Premium",
    priceMonthly: 54.9,
    price4Months: 197.9,
    desc: "Pour préparer sérieusement les 4 épreuves du TEF IRN.",
    includesLabel: "Tout Essentiel, plus :",
    deltaFeatures: [
      "Coach Expression Orale : 40 min / jour"
    ],
    cta: "Choisir Premium",
    highlight: true,
    badge: "LE PLUS CHOISI",
    guarantee: "Remboursé sous 14 jours si moins de 60 min de coach oral utilisées."
  },
  {
    name: "Super Premium",
    priceMonthly: 77.9,
    price4Months: 279.9,
    desc: "Exactement Premium, avec plus de temps de coach oral par jour.",
    includesLabel: "Tout Premium, plus :",
    deltaFeatures: [
      "35 min de coach oral en plus par jour (75 min au total)"
    ],
    cta: "Choisir Super Premium",
    highlight: false,
    guarantee: "Remboursé sous 14 jours si moins de 90 min de coach oral utilisées."
  }
];

export function formatPrice(n: number): string {
  return n % 1 === 0 ? String(n) : n.toFixed(2).replace(".", ",");
}
