import { NextResponse } from "next/server";
import { createClient } from "@/lib/supabase-server";
import { captureServerEvent } from "@/lib/posthog-server";
import { getStripe } from "@/lib/stripe";
import { siteUrl } from "@/lib/site";

export async function POST() {
  try {
    const stripe = getStripe();
    if (!stripe) return NextResponse.json({ error: "Stripe not configured" }, { status: 500 });

    const supabase = await createClient();
    const { data: { user } } = await supabase.auth.getUser();
    if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

    // Le client Stripe est créé au checkout et mémorisé dans profiles : on ne
    // le cherche plus par email (risque de tomber sur un autre compte).
    const { data: profile } = await supabase
      .from("profiles")
      .select("stripe_customer_id")
      .eq("id", user.id)
      .single();

    if (!profile?.stripe_customer_id) {
      return NextResponse.json(
        { error: "Aucun paiement n'est associé à ce compte. Contactez le support." },
        { status: 404 }
      );
    }

    const session = await stripe.billingPortal.sessions.create({
      customer: profile.stripe_customer_id,
      return_url: `${siteUrl}/tef-irn/settings?section=subscription`,
    });

    await captureServerEvent(user.id, "billing_portal_opened");

    return NextResponse.json({ url: session.url });
  } catch (error) {
    console.error("Stripe Portal Error:", error);
    return NextResponse.json({ error: "Impossible d'ouvrir le portail de facturation" }, { status: 500 });
  }
}
