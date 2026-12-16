import { NextResponse } from "next/server";
import { createClient } from "@/lib/supabase-server";
import { createAdminClient } from "@/lib/supabase-admin";
import { captureServerEvent } from "@/lib/posthog-server";
import { getStripe } from "@/lib/stripe";
import { getPriceId, type BillingCycle, type PaidTier } from "@/lib/stripe-plans";
import { siteUrl } from "@/lib/site";

const TIERS: PaidTier[] = ["essentiel", "premium", "super_premium"];
const CYCLES: BillingCycle[] = ["monthly", "4months"];

export async function POST(req: Request) {
  try {
    const stripe = getStripe();
    if (!stripe) return NextResponse.json({ error: "Stripe not configured" }, { status: 500 });

    const supabase = await createClient();
    const { data: { user } } = await supabase.auth.getUser();
    if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

    // Le client n'envoie jamais un ID de prix : seulement un palier et une durée,
    // résolus côté serveur (liste blanche).
    const body = await req.json().catch(() => ({}));
    const tier = body?.tier as PaidTier;
    const cycle = body?.cycle as BillingCycle;
    if (!TIERS.includes(tier) || !CYCLES.includes(cycle)) {
      return NextResponse.json({ error: "Offre invalide" }, { status: 400 });
    }
    const priceId = getPriceId(tier, cycle);
    if (!priceId) return NextResponse.json({ error: "Offre indisponible" }, { status: 500 });

    const { data: profile } = await supabase
      .from("profiles")
      .select("subscription_tier, subscription_ends_at, billing_cycle, stripe_customer_id")
      .eq("id", user.id)
      .single();

    // Déjà abonné : un changement d'offre passe par le portail (pas de 2e abonnement).
    const endsAt = profile?.subscription_ends_at ? new Date(profile.subscription_ends_at) : null;
    const hasActiveAccess =
      !!profile?.subscription_tier &&
      profile.subscription_tier !== "gratuit" &&
      (!endsAt || endsAt > new Date());
    if (hasActiveAccess) {
      // Forfait 4 mois : pas de portail, on attend l'échéance. Mensuel : le portail gère changement et réactivation.
      if (profile?.billing_cycle === "4months" && endsAt) {
        return NextResponse.json(
          {
            error: `Votre forfait est actif jusqu'au ${endsAt.toLocaleDateString("fr-FR")}. Vous pourrez en reprendre un à son échéance.`,
          },
          { status: 409 }
        );
      }
      return NextResponse.json(
        {
          error: "Vous avez déjà un abonnement actif. Changez d'offre ou réactivez-le depuis votre espace abonnement.",
          manage: true,
        },
        { status: 409 }
      );
    }

    // Un seul client Stripe par utilisateur, mémorisé dans profiles.
    let customerId = profile?.stripe_customer_id as string | null | undefined;
    if (!customerId) {
      const customer = await stripe.customers.create({
        email: user.email,
        metadata: { userId: user.id },
      });
      customerId = customer.id;
      await createAdminClient()
        .from("profiles")
        .update({ stripe_customer_id: customerId })
        .eq("id", user.id);
    }

    const isSubscription = cycle === "monthly";
    const session = await stripe.checkout.sessions.create({
      mode: isSubscription ? "subscription" : "payment",
      // Cartes uniquement : le webhook n'active que les paiements immédiats
      // (pas de moyens de paiement asynchrones).
      payment_method_types: ["card"],
      line_items: [{ price: priceId, quantity: 1 }],
      customer: customerId,
      client_reference_id: user.id,
      metadata: { userId: user.id, tier, cycle },
      ...(isSubscription
        ? { subscription_data: { metadata: { userId: user.id } } }
        : { invoice_creation: { enabled: true } }),
      locale: "fr",
      custom_text: {
        submit: {
          message:
            "En validant, vous acceptez les [conditions d'utilisation](" +
            `${siteUrl}/tef-irn/conditions-utilisation). Remboursement sous 14 jours selon l'offre.`,
        },
      },
      success_url: `${siteUrl}/tef-irn/settings?section=subscription&checkout=success`,
      cancel_url: `${siteUrl}/tef-irn/pricing?checkout=canceled`,
    });

    await captureServerEvent(user.id, "checkout_session_created", { tier, cycle });

    return NextResponse.json({ url: session.url });
  } catch (error) {
    console.error("Stripe Checkout Error:", error);
    return NextResponse.json({ error: "Impossible de lancer le paiement" }, { status: 500 });
  }
}
