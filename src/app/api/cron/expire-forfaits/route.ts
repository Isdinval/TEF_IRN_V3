import { NextResponse } from "next/server";
import { createAdminClient } from "@/lib/supabase-admin";

/**
 * Fin des forfaits 4 mois : Stripe n'envoie aucun événement à l'échéance d'un
 * paiement unique, donc ce cron quotidien repasse en Gratuit les profils dont
 * `subscription_ends_at` est dépassée. Les abonnements mensuels ne sont jamais
 * touchés ici (le webhook s'en charge).
 */
export async function GET(req: Request) {
  const authHeader = req.headers.get("authorization");
  if (authHeader !== `Bearer ${process.env.CRON_SECRET}`) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { data, error } = await createAdminClient()
    .from("profiles")
    .update({
      subscription_tier: "gratuit",
      subscription_status: "expired",
      billing_cycle: null,
      subscription_ends_at: null,
    })
    .eq("billing_cycle", "4months")
    .lt("subscription_ends_at", new Date().toISOString())
    .select("id");

  if (error) {
    console.error("[cron expire-forfaits]", error.message);
    return NextResponse.json({ error: "Update failed" }, { status: 500 });
  }
  return NextResponse.json({ expired: data?.length ?? 0 });
}
