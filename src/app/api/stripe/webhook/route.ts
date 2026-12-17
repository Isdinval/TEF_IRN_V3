import { NextResponse } from "next/server";
import type Stripe from "stripe";
import { getStripe } from "@/lib/stripe";
import { createAdminClient } from "@/lib/supabase-admin";
import { addMonths, planFromPriceId } from "@/lib/stripe-plans";

// Le corps brut est indispensable à la vérification de signature : on lit
// req.text() (jamais req.json()) et on reste en runtime Node.
export const runtime = "nodejs";

type Admin = ReturnType<typeof createAdminClient>;
type Match = { userId?: string; customerId?: string; subscriptionId?: string };

// past_due = relances d'impayé en cours : l'accès est maintenu (décision produit).
const ACCESS_STATUSES = new Set(["active", "trialing", "past_due"]);

async function updateProfile(
  admin: Admin,
  match: Match,
  patch: Record<string, unknown>
): Promise<number> {
  let q = admin.from("profiles").update(patch);
  if (match.userId) q = q.eq("id", match.userId);
  if (match.customerId) q = q.eq("stripe_customer_id", match.customerId);
  if (match.subscriptionId) q = q.eq("stripe_subscription_id", match.subscriptionId);
  const { data, error } = await q.select("id");
  if (error) throw new Error(`profiles update: ${error.message}`);
  return data?.length ?? 0;
}

const idOf = (v: string | { id: string } | null | undefined) =>
  typeof v === "string" ? v : v?.id;

async function syncSubscription(admin: Admin, sub: Stripe.Subscription) {
  const customerId = idOf(sub.customer)!;
  const item = sub.items.data[0];

  // Abonnement jamais payé (3DS en cours, carte refusée) : rien à activer.
  if (sub.status === "incomplete") return;

  if (!ACCESS_STATUSES.has(sub.status)) {
    // canceled / unpaid / incomplete_expired : retour au palier Gratuit.
    // Filtré sur l'ID d'abonnement pour ne jamais effacer un forfait 4 mois
    // ou un nouvel abonnement.
    await updateProfile(admin, { subscriptionId: sub.id }, {
      subscription_tier: "gratuit",
      subscription_status: sub.status,
      stripe_subscription_id: null,
      billing_cycle: null,
      subscription_ends_at: null,
    });
    return;
  }

  const plan = planFromPriceId(item?.price.id);
  if (!plan || plan.cycle !== "monthly") {
    console.error(`[stripe-webhook] prix inconnu pour ${sub.id}: ${item?.price.id}`);
    return;
  }

  const userId = sub.metadata?.userId || undefined;
  const count = await updateProfile(
    admin,
    userId ? { userId } : { customerId },
    {
      subscription_tier: plan.tier,
      // "canceling" = résiliation programmée (cancel_at_period_end ou cancel_at, selon la version d'API) : accès conservé jusqu'à la fin de période.
      subscription_status:
        (sub.cancel_at_period_end || sub.cancel_at != null) && sub.status === "active"
          ? "canceling"
          : sub.status,
      stripe_customer_id: customerId,
      stripe_subscription_id: sub.id,
      billing_cycle: "monthly",
      subscription_ends_at: item?.current_period_end
        ? new Date(item.current_period_end * 1000).toISOString()
        : null,
    }
  );
  // Profil pas encore relié (événement arrivé avant checkout.session.completed) :
  // on échoue pour que Stripe réessaie.
  if (count === 0) throw new Error(`aucun profil pour l'abonnement ${sub.id}`);
}

async function handleCheckoutCompleted(
  stripe: Stripe,
  admin: Admin,
  session: Stripe.Checkout.Session
) {
  const userId = session.client_reference_id || session.metadata?.userId;
  if (!userId) {
    console.error(`[stripe-webhook] session ${session.id} sans userId`);
    return;
  }
  const customerId = idOf(session.customer);

  if (session.mode === "subscription") {
    const subId = idOf(session.subscription);
    if (!subId) return;
    const sub = await stripe.subscriptions.retrieve(subId);
    // Relie d'abord le client Stripe au profil, puis synchronise le palier.
    if (customerId) await updateProfile(admin, { userId }, { stripe_customer_id: customerId });
    await syncSubscription(admin, sub);
    return;
  }

  if (session.mode !== "payment" || session.payment_status !== "paid") return;

  // Forfait 4 mois : paiement unique, le prix lu chez Stripe fait foi.
  const items = await stripe.checkout.sessions.listLineItems(session.id, { limit: 1 });
  const plan = planFromPriceId(items.data[0]?.price?.id);
  if (!plan || plan.cycle !== "4months") {
    console.error(`[stripe-webhook] forfait inconnu pour la session ${session.id}`);
    return;
  }
  const count = await updateProfile(admin, { userId }, {
    subscription_tier: plan.tier,
    subscription_status: "active",
    stripe_subscription_id: null,
    billing_cycle: "4months",
    subscription_ends_at: addMonths(new Date(), 4).toISOString(),
    ...(customerId ? { stripe_customer_id: customerId } : {}),
  });
  if (count === 0) throw new Error(`profil ${userId} introuvable`);
}

// Remboursement total : fin d'accès immédiate. Un remboursement ne résilie pas
// l'abonnement chez Stripe, donc on le résilie pour éviter un prochain prélèvement.
// Un remboursement partiel (geste commercial) ne change rien.
async function handleChargeRefunded(stripe: Stripe, admin: Admin, charge: Stripe.Charge) {
  if (!charge.refunded) return;
  const customerId = idOf(charge.customer);
  if (!customerId) return;

  const { data: profile, error } = await admin
    .from("profiles")
    .select("id, stripe_subscription_id")
    .eq("stripe_customer_id", customerId)
    .maybeSingle();
  if (error) throw new Error(`profiles select: ${error.message}`);
  if (!profile) {
    console.error(`[stripe-webhook] remboursement ${charge.id} : aucun profil pour ${customerId}`);
    return;
  }

  if (profile.stripe_subscription_id) {
    try {
      await stripe.subscriptions.cancel(profile.stripe_subscription_id);
    } catch (err) {
      // Déjà résilié côté Stripe : rien à faire.
      if ((err as { code?: string }).code !== "resource_missing") throw err;
    }
  }
  await updateProfile(admin, { userId: profile.id }, {
    subscription_tier: "gratuit",
    subscription_status: "refunded",
    stripe_subscription_id: null,
    billing_cycle: null,
    subscription_ends_at: null,
  });
}

async function handleEvent(stripe: Stripe, admin: Admin, event: Stripe.Event) {
  switch (event.type) {
    case "checkout.session.completed":
      return handleCheckoutCompleted(stripe, admin, event.data.object);
    case "customer.subscription.updated":
    case "customer.subscription.deleted":
      return syncSubscription(admin, event.data.object);
    case "charge.refunded":
      return handleChargeRefunded(stripe, admin, event.data.object);
    case "invoice.paid":
    case "invoice.payment_failed": {
      const subId = idOf(event.data.object.parent?.subscription_details?.subscription);
      if (!subId) return; // facture d'un paiement unique : rien à synchroniser
      return syncSubscription(admin, await stripe.subscriptions.retrieve(subId));
    }
    default:
      return;
  }
}

export async function POST(req: Request) {
  const stripe = getStripe();
  const secret = process.env.STRIPE_WEBHOOK_SECRET;
  if (!stripe || !secret) {
    return NextResponse.json({ error: "Stripe not configured" }, { status: 500 });
  }

  const signature = req.headers.get("stripe-signature");
  if (!signature) return NextResponse.json({ error: "Missing signature" }, { status: 400 });

  let event: Stripe.Event;
  try {
    event = stripe.webhooks.constructEvent(await req.text(), signature, secret);
  } catch {
    return NextResponse.json({ error: "Invalid signature" }, { status: 400 });
  }

  const admin = createAdminClient();

  // Idempotence : l'ID d'événement est la clé primaire de stripe_events.
  const { error: insertError } = await admin
    .from("stripe_events")
    .insert({ id: event.id, type: event.type });
  if (insertError) {
    if (insertError.code === "23505") {
      return NextResponse.json({ received: true, duplicate: true });
    }
    console.error(`[stripe-webhook] stripe_events: ${insertError.message}`);
    return NextResponse.json({ error: "Storage error" }, { status: 500 });
  }

  try {
    await handleEvent(stripe, admin, event);
  } catch (err) {
    // On libère l'ID pour que la nouvelle tentative de Stripe soit traitée.
    await admin.from("stripe_events").delete().eq("id", event.id);
    console.error(`[stripe-webhook] ${event.type} ${event.id}:`, err);
    return NextResponse.json({ error: "Handler failed" }, { status: 500 });
  }

  return NextResponse.json({ received: true });
}
