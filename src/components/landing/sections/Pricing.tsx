"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Check, Sparkles, ShieldCheck, Flame, ChevronRight, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { plans, formatPrice } from "@/lib/pricing-plans";

// Interrupteur de mise en service du paiement : tant que NEXT_PUBLIC_STRIPE_CHECKOUT
// n'est pas "on", les boutons payants mènent à l'inscription comme avant.
const CHECKOUT_ENABLED = process.env.NEXT_PUBLIC_STRIPE_CHECKOUT === "on";

const TIER_BY_PLAN: Record<string, string> = {
  Essentiel: "essentiel",
  Premium: "premium",
  "Super Premium": "super_premium",
};

export function Pricing() {
  const router = useRouter();
  const [billingCycle, setBillingCycle] = useState<"monthly" | "forfait4mois">("monthly");
  const [loadingPlan, setLoadingPlan] = useState<string | null>(null);
  const [checkoutError, setCheckoutError] = useState<string | null>(null);
  const [canManage, setCanManage] = useState(false);
  const [canceled, setCanceled] = useState(false);

  // Retour de Stripe sans paiement (bouton retour) : message rassurant.
  useEffect(() => {
    setCanceled(new URLSearchParams(window.location.search).get("checkout") === "canceled");
  }, []);

  // Lance le paiement Stripe ; visiteur non connecté (401) -> inscription,
  // puis retour sur cette page pour choisir l'offre.
  const startCheckout = async (planName: string) => {
    setCheckoutError(null);
    setCanManage(false);
    setLoadingPlan(planName);
    try {
      const res = await fetch("/api/checkout", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tier: TIER_BY_PLAN[planName],
          cycle: billingCycle === "monthly" ? "monthly" : "4months",
        }),
      });
      if (res.status === 401) {
        router.push("/tef-irn/login?mode=signup&from=pricing");
        return;
      }
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.url) {
        window.location.href = data.url;
        return;
      }
      setCheckoutError(data.error ?? "Impossible de lancer le paiement. Réessayez.");
      setCanManage(!!data.manage);
    } catch {
      setCheckoutError("Impossible de lancer le paiement. Réessayez.");
    }
    setLoadingPlan(null);
  };

  return (
    <section id="pricing" className="py-20 md:py-28 px-6 bg-indigo-50 dark:bg-indigo-950 relative overflow-hidden">
      <div className="max-w-7xl mx-auto relative z-10">
        <div className="flex flex-col items-center text-center mb-8">
          <h2 className="text-3xl md:text-5xl font-black mb-3 leading-tight text-slate-900 dark:text-white">
            Un investissement pour <span className="text-brand-gold">votre avenir.</span>
          </h2>
          <p className="text-base text-slate-500 dark:text-slate-400 font-medium max-w-xl">
            Une formation traditionnelle coûte <span className="line-through">300 à 800 €</span> pour une préparation complète au TEF IRN.
            LlamaKusi, c&apos;est <span className="font-black text-slate-900 dark:text-white">5 à 14 fois moins cher</span>, pour un entraînement illimité.
          </p>

          <div className="mt-4 inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-600 dark:text-emerald-400 text-xs font-black">
            🎓 Ailleurs jusqu&apos;à 25€, l&apos;entraînement Examen Civique est 100% gratuit chez LlamaKusi, sans carte bancaire — inclus dans tous les plans.
          </div>

          {/* Billing toggle */}
          <div className="flex items-center gap-4 bg-indigo-100 dark:bg-white/5 p-1.5 rounded-2xl border border-indigo-200 dark:border-white/10 mt-5">
             <button
               onClick={() => setBillingCycle("monthly")}
               className={`px-6 py-2 rounded-xl font-black text-sm transition-all ${billingCycle === "monthly" ? "bg-white dark:bg-white text-brand-blue shadow-lg" : "text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"}`}
             >
               Mensuel
             </button>
             <button
               onClick={() => setBillingCycle("forfait4mois")}
               className={`px-6 py-2 rounded-xl font-black text-sm transition-all flex items-center gap-2 ${billingCycle === "forfait4mois" ? "bg-white dark:bg-white text-brand-blue shadow-lg" : "text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"}`}
             >
               Forfait 4 mois
               <span className="px-2 py-0.5 bg-emerald-500 text-white text-[10px] rounded-full">-10%</span>
             </button>
          </div>
        </div>

        {canceled && !checkoutError && (
          <div role="status" className="mb-6 text-center text-sm font-bold text-slate-600">
            Paiement annulé : vous n&apos;avez pas été débité.
          </div>
        )}

        {checkoutError && (
          <div role="alert" className="mb-6 text-center text-sm font-bold text-red-600">
            {checkoutError}
            {canManage && (
              <>
                {" "}
                <Link href="/tef-irn/settings?section=subscription" className="underline">
                  Gérer mon abonnement
                </Link>
              </>
            )}
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 items-start">
           {plans.map((plan, i) => {
             const isFree = plan.priceMonthly === 0;
             const isForfait = billingCycle === "forfait4mois";
             const displayPrice = isFree ? 0 : isForfait ? plan.price4Months : plan.priceMonthly;
             const monthlyEquivalent = isFree ? 0 : plan.price4Months / 4;
             const btnClass = `group/btn w-full min-h-12 px-4 py-2.5 rounded-xl font-black text-sm whitespace-normal leading-snug transition-all duration-300 hover:scale-[1.03] active:scale-95 ${plan.highlight ? 'bg-white text-brand-blue hover:bg-slate-100 hover:shadow-xl' : 'bg-brand-blue text-white hover:bg-brand-blue/90 hover:shadow-xl hover:shadow-brand-blue/30'}`;
             const btnLabel = (
               <span className="flex items-center justify-center gap-2 text-center">
                 {loadingPlan === plan.name ? <Loader2 size={16} className="animate-spin" /> : null}
                 {plan.cta}
                 <ChevronRight size={16} className="shrink-0 transition-transform duration-300 group-hover/btn:translate-x-1" />
               </span>
             );

             return (
               <motion.div
                 key={plan.name}
                 initial={{ opacity: 0, y: 20 }}
                 whileInView={{ opacity: 1, y: 0 }}
                 viewport={{ once: true }}
                 transition={{ delay: i * 0.1 }}
                 className={`relative p-6 rounded-[2rem] border-2 transition-all duration-300 ${plan.highlight ? 'bg-brand-blue text-white border-brand-blue shadow-2xl md:scale-105 hover:md:scale-[1.07] hover:shadow-brand-blue/40 z-10' : 'bg-white dark:bg-white/5 border-transparent hover:border-brand-blue/20 dark:hover:border-white/10 hover:-translate-y-1 hover:shadow-2xl'}`}
               >
                  {plan.badge && (
                    <div className="absolute top-0 right-1/2 translate-x-1/2 -translate-y-1/2 px-4 py-1.5 rounded-full bg-brand-gold text-brand-dark font-black text-xs uppercase tracking-widest shadow-xl">
                      {plan.badge}
                    </div>
                  )}

                  <div className="mb-4">
                     <h3 className={`text-lg font-black mb-1.5 uppercase tracking-widest ${plan.highlight ? 'opacity-80' : 'text-slate-900 dark:text-white opacity-80'}`}>{plan.name}</h3>
                     <div className={`flex items-baseline gap-1 ${plan.highlight ? 'text-white' : 'text-slate-900 dark:text-white'}`}>
                        <span className="text-xl font-bold">€</span>
                        <span className="text-4xl font-black tracking-tighter">{formatPrice(displayPrice)}</span>
                        <span className="text-xs font-bold opacity-70">{isFree ? "/ mois" : isForfait ? "/ 4 mois*" : "/ mois"}</span>
                     </div>
                     {!isFree && isForfait && (
                       <p className={`text-[11px] font-bold mt-1 opacity-60 ${plan.highlight ? 'text-white' : 'text-slate-900 dark:text-white'}`}>*paiement unique (soit {formatPrice(monthlyEquivalent)}€/mois)</p>
                     )}
                  </div>

                  <p className={`text-xs font-medium leading-relaxed mb-5 ${plan.highlight ? 'text-indigo-100' : 'text-slate-500 dark:text-slate-400'}`}>
                    {plan.desc}
                  </p>

                  {plan.features ? (
                    <ul className="space-y-2.5 mb-6">
                       {plan.features.map((feature, idx) => (
                         <li key={idx} className={`flex items-start gap-2.5 text-[13px] font-bold leading-snug ${plan.highlight ? 'text-white' : 'text-slate-700 dark:text-slate-200'}`}>
                            <div className={`mt-0.5 w-4 h-4 rounded-full flex items-center justify-center shrink-0 ${plan.highlight ? 'bg-white/20 text-white' : 'bg-brand-blue/10 dark:bg-white/10 text-brand-blue dark:text-brand-gold'}`}>
                               <Check size={10} strokeWidth={4} />
                            </div>
                            {feature}
                         </li>
                       ))}
                    </ul>
                  ) : (
                    <div className="mb-6">
                       <p className={`text-[11px] font-black uppercase tracking-wide mb-2.5 ${plan.highlight ? 'text-indigo-200' : 'text-brand-blue dark:text-brand-gold'}`}>
                         {plan.includesLabel}
                       </p>
                       <ul className="space-y-2.5">
                          {plan.deltaFeatures!.map((feature, idx) => (
                            <li key={idx} className={`flex items-start gap-2.5 text-[13px] font-bold leading-snug ${plan.highlight ? 'text-white' : 'text-slate-700 dark:text-slate-200'}`}>
                               <div className={`mt-0.5 w-4 h-4 rounded-full flex items-center justify-center shrink-0 ${plan.highlight ? 'bg-white/20 text-white' : 'bg-brand-blue/10 dark:bg-white/10 text-brand-blue dark:text-brand-gold'}`}>
                                  <Check size={10} strokeWidth={4} />
                               </div>
                               {feature}
                            </li>
                          ))}
                       </ul>
                    </div>
                  )}

                  <div className="flex justify-center mb-3">
                    <div className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11px] font-black uppercase tracking-wide ${plan.highlight ? 'bg-white/15 border border-white/25 text-emerald-200' : 'bg-emerald-500/10 border border-emerald-500/25 text-emerald-600 dark:text-emerald-400'}`}>
                       <ShieldCheck size={13} />
                       {isFree ? "Aucune carte bancaire requise" : isForfait ? "Sans engagement • Paiement unique" : "Sans engagement • Annulation en 1 clic"}
                    </div>
                  </div>

                  {isFree || !CHECKOUT_ENABLED ? (
                    <Link href="/tef-irn/login?mode=signup">
                      <Button className={btnClass}>{btnLabel}</Button>
                    </Link>
                  ) : (
                    <Button
                      className={btnClass}
                      onClick={() => startCheckout(plan.name)}
                      disabled={loadingPlan !== null}
                    >
                      {btnLabel}
                    </Button>
                  )}

                  {!isFree && plan.guarantee && (
                     <div className={`mt-3 text-center text-[10px] font-bold leading-snug ${plan.highlight ? 'text-indigo-100' : 'text-slate-500 dark:text-slate-400'}`}>
                       {plan.guarantee}
                     </div>
                  )}
               </motion.div>
             );
           })}
        </div>

        <motion.div
          initial={{ opacity: 0 }}
          whileInView={{ opacity: 1 }}
          viewport={{ once: true }}
          className="mt-10 flex flex-col items-center gap-3 text-center"
        >
           <p className="flex items-center justify-center gap-2 text-slate-500 dark:text-slate-400 font-bold text-sm">
             <Sparkles size={14} className="text-brand-gold" />
             Prix transparents, aucune charge cachée. Déjà client ? <Link href="/tef-irn/login" className="text-brand-gold underline">Connectez-vous ici</Link>.
           </p>
           <p className="text-xs font-bold text-slate-500 dark:text-slate-400">
             <a href="/pricing.md" className="underline">Voir les tarifs lisibles par machine (pour les agents IA)</a>
           </p>
           <p className="flex items-center justify-center gap-2 text-xs font-black text-brand-gold">
             <Flame size={13} />
             Bientôt éligible au CPF — préparez et passez votre TEF IRN sans rien sortir de votre poche.
           </p>
        </motion.div>
      </div>
    </section>
  );
}
