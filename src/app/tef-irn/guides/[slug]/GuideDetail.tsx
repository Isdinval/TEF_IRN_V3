"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  ArrowLeft,
  Clock,
  Share2,
  Sparkles,
  ChevronRight,
  BookOpen,
  Calendar,
  ExternalLink,
  BrainCircuit,
  Info
} from "lucide-react";
import Link from "next/link";
import { motion } from "framer-motion";
import { Guide } from "@/types/guides";
import GuideContent from "@/components/features/guides/GuideContent";
import { useCoachContext } from "@/contexts/CoachContext";
import { useAuth } from "@/components/providers/AuthProvider";
import { captureEvent } from "@/lib/analytics";

export default function GuideDetail({ guide }: { guide: Guide }) {
  const router = useRouter();
  const { setPageContext } = useCoachContext();
  const { user: currentUser } = useAuth();
  const ctaHref = currentUser ? "/tef-irn/dashboard" : "/tef-irn/login?mode=signup";
  const trackCta = (placement: string) =>
    captureEvent("guide_cta_clicked", { guide_slug: guide.slug, placement, logged_in: !!currentUser });

  useEffect(() => {
    setPageContext({
      type: "guide",
      title: guide.title,
      level: guide.level ?? undefined,
      category: guide.category ?? undefined,
      description: guide.description ?? undefined,
    });
    return () => setPageContext(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [guide.id]);

  const formattedDate = new Date(guide.created_at).toLocaleDateString('fr-FR', {
    day: 'numeric',
    month: 'long',
    year: 'numeric'
  });

  return (
    <div className="min-h-screen bg-white selection:bg-blue-100 pb-20">
      {/* Navigation Sticky Bar */}
      <nav className="sticky top-0 z-50 bg-white/80 backdrop-blur-md border-b border-zinc-50 px-6 py-4">
        <div className="max-w-6xl mx-auto flex justify-between items-center">
          <Link href="/tef-irn/guides" className="flex items-center gap-2 text-zinc-500 hover:text-blue-600 font-bold transition-colors">
            <ArrowLeft size={18} />
            <span className="text-sm">Ressources</span>
          </Link>
          <div className="flex items-center gap-4">
            <button
              className="p-2 hover:bg-zinc-50 rounded-full transition-colors text-zinc-500"
              onClick={() => {
                navigator.share({
                  title: guide.title,
                  text: guide.description || '',
                  url: window.location.href,
                }).catch(() => {
                   navigator.clipboard.writeText(window.location.href);
                   alert('Lien copié dans le presse-papier !');
                });
              }}
            >
              <Share2 size={18} />
            </button>
            <Link href={ctaHref} onClick={() => trackCta("nav")}>
              <Button size="sm" className="bg-blue-600 font-black rounded-2xl shadow-lg shadow-blue-100 px-6">
                S'entraîner
              </Button>
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero Header */}
      <header className="max-w-6xl mx-auto px-6 pt-16 pb-12">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="space-y-8"
        >
          <div className="flex flex-wrap items-center gap-4">
            <Badge className="bg-blue-50 text-blue-600 hover:bg-blue-50 border-none font-black uppercase tracking-widest text-xs px-3 py-1">
              {guide.type}
            </Badge>
            {guide.level && (
               <Badge variant="outline" className="text-zinc-500 font-black text-xs uppercase border-zinc-100">
                 {guide.level}
               </Badge>
            )}
            <div className="flex items-center gap-1.5 text-zinc-500 text-sm font-bold">
              <Clock size={14} />
              {guide.reading_time} min de lecture
            </div>
          </div>

          <h1 className="text-4xl lg:text-7xl font-black tracking-tight text-zinc-900 leading-[1.05]">
            {guide.title}
          </h1>

          <div className="flex flex-col sm:flex-row sm:items-center gap-6 py-6 border-y border-zinc-50">
             <div className="flex items-center gap-3">
                <div className="w-10 h-10 bg-zinc-900 rounded-full flex items-center justify-center text-white text-xs font-bold">
                  L
                </div>
                <div>
                   <p className="text-xs font-black text-zinc-900 uppercase tracking-widest">
                     Par <Link href="/tef-irn/notre-histoire" className="underline underline-offset-4 decoration-zinc-300 hover:decoration-zinc-900">Olivier &amp; Grecia</Link>, fondateurs de LlamaKusi
                   </p>
                   <p className="text-sm text-zinc-500 font-medium">Grecia a obtenu son TEF IRN B2 en juin 2026</p>
                </div>
             </div>
             <div className="hidden sm:block w-[1px] h-8 bg-zinc-100"></div>
             <div className="flex items-center gap-2 text-zinc-500 text-sm font-bold">
                <Calendar size={14} />
                Publié le {formattedDate}
             </div>
          </div>

          <p className="text-2xl text-zinc-500 font-medium leading-relaxed max-w-4xl">
            {guide.description}
          </p>
        </motion.div>
      </header>


      {/* Hero Image */}
      {guide.image_url && (
        <div className="max-w-6xl mx-auto px-6 -mt-8 mb-12">
          <div className="relative rounded-3xl overflow-hidden shadow-xl">
            <img
              src={guide.image_url}
              alt={guide.title}
              className="w-full h-auto object-cover aspect-[16/9] md:aspect-[2.5/1]"
              loading="eager"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-black/30 via-transparent to-transparent" />
          </div>
          {guide.image_caption && (
            <p className="mt-3 text-sm text-zinc-500 text-center italic">
              {guide.image_caption}
            </p>
          )}
        </div>
      )}

      

      {/* AI Summary / GEO Optimization */}
      <section className="max-w-6xl mx-auto px-6 mb-12">
        <div className="bg-zinc-50 rounded-3xl p-8 border border-zinc-100 relative overflow-hidden">
          <div className="absolute top-0 right-0 p-8 opacity-5">
            <BrainCircuit size={100} className="text-blue-600" />
          </div>
          <div className="relative z-10">
            <div className="flex items-center gap-2 text-blue-600 mb-4">
              <Sparkles size={18} />
              <h2 className="text-sm font-black uppercase tracking-widest">Points clés du guide</h2>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
              <div>
                <h3 className="text-lg font-bold text-zinc-900 mb-2">L'essentiel en 30 secondes</h3>
                <p className="text-zinc-600 leading-relaxed">
                  Ce guide {guide.type} traite de <strong>{guide.title}</strong> pour le niveau {guide.level || 'tous niveaux'}.
                  Il est conçu pour aider les candidats au TEF IRN à maîtriser les compétences de {guide.category?.replace('-', ' ') || 'français'}.
                </p>
              </div>
      
              {/* Points clés dynamiques */}
              <div>
                <h3 className="text-lg font-bold text-zinc-900 mb-3">Ce que vous allez retenir</h3>
                <ul className="space-y-3">
                  {guide.key_points && guide.key_points.length > 0 ? (
                    guide.key_points.map((point: string, index: number) => (
                      <li key={index} className="flex items-start gap-2 text-zinc-600">
                        <div className="mt-1.5 w-1.5 h-1.5 rounded-full bg-blue-500 shrink-0" />
                        <span>{point}</span>
                      </li>
                    ))
                  ) : (
                    // Fallback si pas encore de key_points
                    <>
                      <li className="flex items-start gap-2 text-zinc-600">
                        <div className="mt-1.5 w-1.5 h-1.5 rounded-full bg-blue-500 shrink-0" />
                        <span>Stratégies concrètes adaptées à l'examen TEF IRN</span>
                      </li>
                      <li className="flex items-start gap-2 text-zinc-600">
                        <div className="mt-1.5 w-1.5 h-1.5 rounded-full bg-blue-500 shrink-0" />
                        <span>Exemples réalistes et méthodologie éprouvée</span>
                      </li>
                      <li className="flex items-start gap-2 text-zinc-600">
                        <div className="mt-1.5 w-1.5 h-1.5 rounded-full bg-blue-500 shrink-0" />
                        <span>Conseils pratiques pour éviter les pièges courants</span>
                      </li>
                    </>
                  )}
                </ul>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Content */}
      <main className="max-w-6xl mx-auto px-6 pt-8">
        <GuideContent guide={guide} />

        {/* Action Sidebar for Desktop / Bottom CTA for Mobile */}
        <section className="mt-24 p-8 lg:p-16 bg-blue-600 rounded-3xl text-white relative overflow-hidden shadow-xl shadow-blue-100">
          <div className="absolute top-0 right-0 p-12 opacity-10">
            <Sparkles size={140} className="text-white" />
          </div>

          <div className="relative z-10 space-y-8 max-w-2xl">
            <Badge className="bg-white/20 text-white border-none font-black text-xs uppercase tracking-widest px-4 py-1">
              Prêt à passer à l'action ?
            </Badge>
            <h2 className="text-3xl lg:text-5xl font-black tracking-tight leading-tight">
              Ne laissez pas votre avenir au hasard. Pratiquez dès maintenant.
            </h2>
            <p className="text-blue-100 text-xl font-medium">
              Ce guide vous a donné les bases. Notre IA vous donne l'expérience nécessaire pour réussir le jour J.
            </p>
            <div className="flex flex-col sm:flex-row gap-4 pt-4">
              <Link href={ctaHref} onClick={() => trackCta("bottom")} className="w-full sm:w-auto">
                <Button size="lg" className="h-16 px-10 bg-white text-blue-600 hover:bg-blue-50 font-black text-xl rounded-2xl shadow-xl w-full">
                  Démarrer l'entraînement
                </Button>
              </Link>
              <Link href="/tef-irn/practice" className="w-full sm:w-auto">
                <Button size="lg" variant="outline" className="h-16 px-10 border-white/30 bg-transparent hover:bg-white/10 text-white font-bold text-lg rounded-2xl w-full">
                  Voir les exercices <ExternalLink size={18} className="ml-2" />
                </Button>
              </Link>
            </div>
          </div>
        </section>

        {/* E-E-A-T Footer */}
        <div className="mt-20 pt-12 border-t border-zinc-100">
          <div className="bg-zinc-50 rounded-3xl p-8 flex flex-col md:flex-row items-center gap-8">
            <div className="w-20 h-20 bg-blue-600 rounded-3xl flex items-center justify-center text-white text-2xl font-black shadow-lg shadow-blue-100">L</div>
            <div className="flex-grow space-y-2 text-center md:text-left">
              <h3 className="font-black text-zinc-900 text-xl">À propos de LlamaKusi</h3>
              <p className="text-zinc-600">
                LlamaKusi est la plateforme leader pour la préparation au TEF IRN. Nos guides sont rédigés par des experts en pédagogie et en intelligence artificielle pour offrir la meilleure expérience d'apprentissage.
              </p>
              <div className="flex flex-wrap justify-center md:justify-start gap-4 pt-2">
                <Badge variant="outline" className="bg-white border-zinc-200 text-zinc-500 font-bold">Expertise TEF IRN</Badge>
                <Badge variant="outline" className="bg-white border-zinc-200 text-zinc-500 font-bold">Certifié Qualiopi (en cours)</Badge>
                <Badge variant="outline" className="bg-white border-zinc-200 text-zinc-500 font-bold">Technologie IA 2026</Badge>
              </div>
            </div>
          </div>
        </div>

        {/* Footer Navigation */}
        <div className="mt-12 flex flex-col sm:flex-row justify-between items-center gap-8">
           <Link href="/tef-irn/guides" className="text-blue-600 font-black flex items-center gap-2 hover:translate-x-1 transition-transform">
             <ChevronRight size={18} className="rotate-180" /> Voir tous les guides
           </Link>
           <div className="flex items-center gap-4 text-sm text-zinc-500 font-medium italic">
             <Info size={14} /> Dernière mise à jour le {new Date(guide.updated_at || guide.created_at).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' })}
           </div>
        </div>
      </main>
    </div>
  );
}
