import { siteUrl } from "@/lib/site";
import {
  plans,
  formatPrice,
  PRICING_LAST_UPDATED,
  type Plan,
} from "@/lib/pricing-plans";

export const dynamic = "force-static";

const perMonth = (p: Plan) => formatPrice(Math.round((p.price4Months / 4) * 100) / 100);

function planSection(plan: Plan): string {
  const free = plan.priceMonthly === 0;
  const title = free
    ? `### ${plan.name} — 0 €`
    : `### ${plan.name} — ${formatPrice(plan.priceMonthly)} €/mois ou ${formatPrice(plan.price4Months)} € le forfait 4 mois`;
  const lines = [title, "", plan.desc, ""];
  if (free) {
    lines.push("- Aucune carte bancaire requise.");
  } else {
    lines.push(
      `- **Mensuel** : ${formatPrice(plan.priceMonthly)} €/mois, sans engagement, annulable en 1 clic.`,
      `- **Forfait 4 mois** : ${formatPrice(plan.price4Months)} € en paiement unique (soit ${perMonth(plan)} €/mois).`
    );
  }
  if (plan.features) {
    lines.push(...plan.features.map((f) => `- ${f}`));
  } else {
    lines.push(`- **${plan.includesLabel}**`, ...(plan.deltaFeatures ?? []).map((f) => `  - ${f}`));
  }
  if (plan.guarantee) lines.push("", `Garantie : ${plan.guarantee}`);
  return lines.join("\n");
}

function buildMarkdown(): string {
  const rows = plans.map((p) =>
    p.priceMonthly === 0
      ? `| ${p.name} | 0 € | — | — |`
      : `| ${p.name} | ${formatPrice(p.priceMonthly)} € | ${formatPrice(p.price4Months)} € | ${perMonth(p)} € |`
  );

  return [
    "# Tarifs LlamaKusi",
    "",
    `> Source : ${siteUrl}/tef-irn/pricing — dernière mise à jour : ${PRICING_LAST_UPDATED} — devise : euro (EUR). En cas de différence, la page Tarifs fait foi.`,
    "",
    "LlamaKusi est une plateforme française d'entraînement par IA pour préparer le TEF IRN et l'examen civique (coach d'expression écrite, coach oral en temps réel, compréhension écrite et orale, examens blancs). Elle propose 4 paliers et 2 formules de paiement.",
    "",
    "## Formules de paiement",
    "",
    "- **Mensuel** : abonnement sans engagement, annulable en 1 clic.",
    "- **Forfait 4 mois** : paiement unique, environ 10 % moins cher que 4 mensualités. Pas de renouvellement.",
    "",
    "## Récapitulatif",
    "",
    "| Palier | Mensuel | Forfait 4 mois (paiement unique) | Équivalent par mois |",
    "|---|---|---|---|",
    ...rows,
    "",
    "## Détail des paliers",
    "",
    plans.map(planSection).join("\n\n"),
    "",
    "## Questions fréquentes",
    "",
    "### Y a-t-il une offre gratuite ?",
    "Oui, sans carte bancaire : test de positionnement A1 → B2, quelques exercices par jour et l'entraînement à l'examen civique illimité.",
    "",
    "### À partir de quel palier le coach oral est-il inclus ?",
    "À partir de Premium (40 min par jour). Super Premium porte le temps à 75 min par jour. Essentiel n'inclut pas le coach oral ; l'offre gratuite en donne 1 session à vie.",
    "",
    "### L'entraînement à l'examen civique est-il payant ?",
    "Non, il est gratuit et inclus dans tous les paliers.",
    "",
    "### Peut-on payer avec le CPF ?",
    "Pas encore. LlamaKusi est en cours de certification Qualiopi ; l'éligibilité CPF n'est pas effective à ce jour.",
    "",
    "### Peut-on être remboursé ?",
    "Oui, sous 14 jours, selon les conditions indiquées pour chaque palier ci-dessus.",
    "",
    "## Liens",
    "",
    `- [Page Tarifs](${siteUrl}/tef-irn/pricing)`,
    `- [Présentation de LlamaKusi pour les assistants IA](${siteUrl}/llms.txt)`,
    `- [Conditions d'utilisation](${siteUrl}/tef-irn/conditions-utilisation)`,
    "",
  ].join("\n");
}

export function GET() {
  return new Response(buildMarkdown(), {
    headers: {
      "Content-Type": "text/markdown; charset=utf-8",
      "Cache-Control": "public, s-maxage=3600, stale-while-revalidate=86400",
    },
  });
}
