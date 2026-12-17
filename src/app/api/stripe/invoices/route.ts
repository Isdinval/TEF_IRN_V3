import { NextResponse } from "next/server";
import { createClient } from "@/lib/supabase-server";
import { getStripe } from "@/lib/stripe";

// Historique des paiements de l'utilisateur connecté, lu directement chez Stripe.
export async function GET() {
  try {
    const stripe = getStripe();
    if (!stripe) return NextResponse.json({ error: "Stripe not configured" }, { status: 500 });

    const supabase = await createClient();
    const { data: { user } } = await supabase.auth.getUser();
    if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

    const { data: profile } = await supabase
      .from("profiles")
      .select("stripe_customer_id")
      .eq("id", user.id)
      .single();

    // Jamais payé : pas de client Stripe, historique simplement vide.
    if (!profile?.stripe_customer_id) return NextResponse.json({ invoices: [] });

    const list = await stripe.invoices.list({ customer: profile.stripe_customer_id, limit: 24 });

    const invoices = list.data
      .filter((inv) => inv.status && inv.status !== "draft" && inv.status !== "void")
      .map((inv) => ({
        id: inv.id,
        date: inv.created * 1000,
        amount: inv.amount_paid || inv.amount_due,
        currency: inv.currency,
        status: inv.status,
        label: inv.lines.data[0]?.description ?? "Paiement LlamaKusi",
        url: inv.hosted_invoice_url ?? null,
        pdf: inv.invoice_pdf ?? null,
      }));

    return NextResponse.json({ invoices });
  } catch (error) {
    console.error("Stripe Invoices Error:", error);
    return NextResponse.json({ error: "Impossible de charger l'historique" }, { status: 500 });
  }
}
