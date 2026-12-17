"use client";

import { useState, useEffect, Suspense } from "react";
import { createClient } from "@/lib/supabase";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/shared/PageHeader";
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Loader2, User, CreditCard, Bell, Shield, LogOut, Sparkles, CheckCircle, Camera, Trash2, Key, Smartphone, AlertTriangle, Menu, X, ChevronRight, Home, Receipt, Download } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { useRouter, useSearchParams } from "next/navigation";
import { Profile, UserPreferences } from "@/types/database";
import { cn } from "@/lib/utils";
import Link from "next/link";
import { useParcours } from "@/contexts/ParcoursContext";
import { TIER_LABELS, TIER_FEATURES, normalizeTier } from "@/lib/entitlements";

type SettingsSection = "profile" | "subscription" | "notifications" | "security";

function SettingsContent() {
  const [activeSection, setActiveSection] = useState<SettingsSection>("profile");
  const [profile, setProfile] = useState<Profile | null>(null);
  const [preferences, setPreferences] = useState<UserPreferences | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const router = useRouter();
  const searchParams = useSearchParams();
  const { refreshLearningMode } = useParcours();
  const supabase = createClient();

  useEffect(() => {
    const section = searchParams.get("section") as SettingsSection;
    if (section && ["profile", "subscription", "notifications", "security"].includes(section)) {
      setActiveSection(section);
    }
  }, [searchParams]);

  useEffect(() => {
    async function loadData() {
      const { data: { user } } = await supabase.auth.getUser();
      if (user) {
        // Load Profile
        const { data: profileData } = await supabase.from('profiles').select('*').eq('id', user.id).single();
        if (profileData) {
          setProfile({
            ...profileData,
            email: user.email
          } as Profile);
        }

        // Load Preferences
        const { data: prefData } = await supabase.from('user_preferences').select('*').eq('user_id', user.id).single();
        if (prefData) {
          setPreferences(prefData as UserPreferences);
        } else {
          // Initialize default preferences if they don't exist
          const defaultPrefs = {
            user_id: user.id,
            email_marketing: true,
            email_reminders: true,
            email_new_courses: true,
            email_results: true,
            email_promotions: false,
            push_enabled: false,
            frequency: 'daily'
          };
          const { data: newPrefs } = await supabase.from('user_preferences').insert(defaultPrefs).select().single();
          if (newPrefs) setPreferences(newPrefs as UserPreferences);
        }
      }
      setLoading(false);
    }
    loadData();
  }, []);

  // Retour depuis le portail Stripe (ou autre onglet) : relit le profil pour afficher l'état à jour.
  useEffect(() => {
    const refresh = async () => {
      const { data: { user } } = await supabase.auth.getUser();
      if (!user) return;
      const { data } = await supabase.from('profiles').select('*').eq('id', user.id).single();
      if (data) setProfile({ ...data, email: user.email } as Profile);
    };
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, []);

  const handleSignOut = async () => {
    await supabase.auth.signOut();
    router.push("/tef-irn/login");
  };

  const showError = (msg: string) => {
    setErrorMessage(msg);
    setTimeout(() => setErrorMessage(""), 6000);
  };

  const showToast = (msg: string) => {
    setMessage(msg);
    setTimeout(() => setMessage(""), 3000);
  };

  const updateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    setSaving(true);
    const { data: { user } } = await supabase.auth.getUser();
    if (user) {
      const { error } = await supabase.from('profiles').update({
        full_name: profile.full_name,
        username: profile.username,
        goal_level: profile.goal_level,
        current_level: profile.current_level,
        learning_mode: profile.learning_mode,
      }).eq('id', user.id);

      if (error) showError(error.message);
      else {
        showToast("Profil mis à jour !");
        await refreshLearningMode();
      }
    }
    setSaving(false);
  };

  const updatePreferences = async (updates: Partial<UserPreferences>) => {
    if (!preferences) return;
    const newPrefs = { ...preferences, ...updates };
    setPreferences(newPrefs);

    const { error } = await supabase.from('user_preferences').update(updates).eq('user_id', preferences.user_id);
    if (error) showError(error.message);
  };

  // Retour de paiement : le webhook peut arriver quelques secondes après la redirection.
  const checkoutSuccess = searchParams.get("checkout") === "success";
  const currentTier = profile?.subscription_tier;
  useEffect(() => {
    if (!checkoutSuccess || !profile || currentTier !== "gratuit") return;
    let tries = 0;
    const timer = setInterval(async () => {
      tries += 1;
      const { data } = await supabase
        .from("profiles")
        .select("*")
        .eq("id", profile.id)
        .single();
      if (data && data.subscription_tier !== "gratuit") {
        setProfile((p) => (p ? { ...p, ...data } : p));
      }
      if (tries >= 8) clearInterval(timer);
    }, 2000);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [checkoutSuccess, currentTier]);

  const openStripePortal = async () => {
    setSaving(true);
    try {
      const res = await fetch("/api/stripe/portal", { method: "POST" });
      const { url, error } = await res.json();
      if (error) throw new Error(error);
      window.location.href = url;
    } catch (err: any) {
      showError(err.message);
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="p-8 flex justify-center h-screen items-center"><Loader2 className="animate-spin text-indigo-600" size={32} /></div>;

  const sidebarItems = [
    { id: "profile", label: "Profil", icon: User },
    { id: "subscription", label: "Abonnement", icon: CreditCard },
    { id: "notifications", label: "Notifications", icon: Bell },
    { id: "security", label: "Sécurité", icon: Shield },
  ];

  return (
    <div className="min-h-screen bg-zinc-50/50 pb-6">
    <div className="mx-auto w-full p-4 md:px-8 md:py-5 space-y-4 selection:bg-indigo-100">
      {/* Breadcrumb Section */}
      <nav className="flex items-center gap-2 text-xs font-black uppercase tracking-widest text-zinc-500">
        <Link href="/tef-irn/dashboard" className="hover:text-indigo-600 transition-colors flex items-center gap-1">
          <Home size={12} />
        </Link>
        <ChevronRight size={12} />
        <span className="text-zinc-500">Paramètres</span>
        <ChevronRight size={12} />
        <span className="text-indigo-600">
          {sidebarItems.find(i => i.id === activeSection)?.label}
        </span>
      </nav>

      <PageHeader
        compact
        badge={sidebarItems.find(i => i.id === activeSection)?.label ?? "Paramètres"}
        title="Paramètres"
        description="Gérez votre compte et vos préférences d'apprentissage."
        aside={
          <Button
            variant="outline"
            aria-label={mobileMenuOpen ? "Fermer le menu des paramètres" : "Ouvrir le menu des paramètres"}
            className="md:hidden rounded-2xl h-12 w-12 p-0 border-zinc-200 bg-white shadow-sm"
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          >
            {mobileMenuOpen ? <X aria-hidden /> : <Menu aria-hidden />}
          </Button>
        }
      />

      {checkoutSuccess && profile && (
        <div role="status" className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm font-bold text-emerald-800">
          {currentTier !== "gratuit"
            ? `Paiement confirmé : votre offre ${TIER_LABELS[normalizeTier(currentTier)]} est active.`
            : "Paiement reçu : votre offre s'active, cela prend quelques secondes."}
        </div>
      )}

      {errorMessage && (
        <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm font-bold text-red-700">
          {errorMessage}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-[14rem_minmax(0,1fr)] gap-6 relative">
        {/* Sidebar Desktop */}
        <aside className="hidden md:block space-y-1 sticky top-10 h-fit">
          {sidebarItems.map((item) => (
            <Button
              key={item.id}
              variant="ghost"
              className={cn(
                "w-full justify-start gap-3 h-11 rounded-2xl font-bold transition-all duration-300",
                activeSection === item.id
                  ? "bg-indigo-600 text-white shadow-lg shadow-indigo-100 hover:bg-indigo-700 hover:text-white"
                  : "text-zinc-500 hover:bg-zinc-50 hover:text-zinc-900"
              )}
              onClick={() => setActiveSection(item.id as SettingsSection)}
            >
              <item.icon size={20} className={activeSection === item.id ? "text-white" : "text-zinc-500"} />
              {item.label}
            </Button>
          ))}
          <div className="pt-3 mt-3 border-t border-zinc-100">
            <Button
              variant="ghost"
              className="w-full justify-start gap-3 h-11 rounded-2xl text-red-600 hover:text-red-700 hover:bg-red-50 font-bold transition-all"
              onClick={handleSignOut}
            >
              <LogOut size={20} /> Déconnexion
            </Button>
          </div>
        </aside>

        {/* Mobile Menu Overlay */}
        <AnimatePresence>
          {mobileMenuOpen && (
            <>
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="fixed inset-0 bg-zinc-900/20 backdrop-blur-sm z-40 md:hidden"
                onClick={() => setMobileMenuOpen(false)}
              />
              <motion.div
                initial={{ opacity: 0, y: -20, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -20, scale: 0.95 }}
                className="absolute z-50 top-0 left-0 right-0 md:hidden bg-white rounded-3xl shadow-xl border border-zinc-100 p-6 space-y-2 mx-4"
              >
                {sidebarItems.map((item) => (
                  <Button
                    key={item.id}
                    variant="ghost"
                    className={cn(
                      "w-full justify-start gap-3 h-11 rounded-2xl font-bold transition-all",
                      activeSection === item.id ? "bg-indigo-50 text-indigo-600" : "text-zinc-500"
                    )}
                    onClick={() => {
                      setActiveSection(item.id as SettingsSection);
                      setMobileMenuOpen(false);
                    }}
                  >
                    <item.icon size={20} />
                    {item.label}
                  </Button>
                ))}
                <div className="pt-4 mt-4 border-t border-zinc-100">
                  <Button
                    variant="ghost"
                    className="w-full justify-start gap-3 h-11 rounded-2xl text-red-600 font-bold"
                    onClick={handleSignOut}
                  >
                    <LogOut size={20} /> Déconnexion
                  </Button>
                </div>
              </motion.div>
            </>
          )}
        </AnimatePresence>

        <main className="min-w-0">
          <AnimatePresence mode="wait">
            <motion.div
              key={activeSection}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -20 }}
              transition={{ duration: 0.3, ease: "easeOut" }}
            >
              {activeSection === "profile" && (
                <ProfileSection
                  profile={profile}
                  setProfile={setProfile}
                  updateProfile={updateProfile}
                  saving={saving}
                  message={message}
                  showError={showError}
                />
              )}
              {activeSection === "subscription" && (
                <SubscriptionSection
                  profile={profile}
                  openPortal={openStripePortal}
                  saving={saving}
                />
              )}
              {activeSection === "notifications" && (
                <NotificationsSection
                  preferences={preferences}
                  updatePreferences={updatePreferences}
                />
              )}
              {activeSection === "security" && (
                <SecuritySection
                  supabase={supabase}
                  showToast={showToast}
                  showError={showError}
                />
              )}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
    </div>
  );
}

export default function SettingsPage() {
  return (
    <Suspense fallback={<div className="p-8 flex justify-center h-screen items-center"><Loader2 className="animate-spin text-indigo-600" size={32} /></div>}>
      <SettingsContent />
    </Suspense>
  );
}

// --- SUB-COMPONENTS ---

function ProfileSection({ profile, setProfile, updateProfile, saving, message, showError }: any) {
  const [uploading, setUploading] = useState(false);
  const supabase = createClient();

  const handleAvatarUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    try {
      setUploading(true);
      if (!e.target.files || e.target.files.length === 0) return;
      const file = e.target.files[0];
      const fileExt = file.name.split('.').pop();
      const filePath = `${profile.id}/${Math.random()}.${fileExt}`;

      const { error: uploadError } = await supabase.storage
        .from('avatars')
        .upload(filePath, file);

      if (uploadError) throw uploadError;

      const { data: { publicUrl } } = supabase.storage
        .from('avatars')
        .getPublicUrl(filePath);

      const { error: updateError } = await supabase.from('profiles')
        .update({ avatar_url: publicUrl })
        .eq('id', profile.id);

      if (updateError) throw updateError;

      setProfile({ ...profile, avatar_url: publicUrl });
    } catch (error: any) {
      showError(error.message);
    } finally {
      setUploading(false);
    }
  };

  return (
    <Card className="gap-0 py-0 rounded-3xl border-zinc-100 shadow-sm overflow-hidden bg-white">
      <CardHeader className="p-5 md:p-6 pb-3">
        <CardTitle className="text-lg font-black uppercase tracking-tight">Informations Personnelles</CardTitle>
        <CardDescription className="font-medium text-sm md:text-base text-zinc-500 mt-1">Mettez à jour vos informations publiques et vos objectifs d&apos;apprentissage.</CardDescription>
      </CardHeader>
      <CardContent className="p-5 md:p-6 pt-0">
        <div className="grid gap-6 md:grid-cols-[11rem_minmax(0,1fr)]">
          <div className="flex flex-col items-center gap-2 text-center">
            <div className="relative group">
              <div className="h-28 w-28 rounded-2xl bg-indigo-50 flex items-center justify-center overflow-hidden border-4 border-white shadow-lg">
                {profile?.avatar_url ? (
                  <img src={profile.avatar_url} alt="Avatar" className="h-full w-full object-cover" />
                ) : (
                  <User size={40} className="text-indigo-200" />
                )}
                {uploading && (
                  <div className="absolute inset-0 bg-zinc-900/60 backdrop-blur-sm flex items-center justify-center text-white">
                    <Loader2 className="animate-spin" />
                  </div>
                )}
              </div>
              <label className="absolute -bottom-2 -right-2 h-10 w-10 bg-indigo-600 text-white rounded-2xl flex items-center justify-center cursor-pointer hover:bg-indigo-700 transition-all shadow-lg group-hover:scale-110 duration-300">
                <Camera size={18} />
                <input type="file" className="hidden" accept="image/*" onChange={handleAvatarUpload} disabled={uploading} />
              </label>
            </div>
            <h3 className="mt-2 text-lg font-black text-zinc-900">{profile?.full_name || "Utilisateur"}</h3>
            <p className="max-w-full break-all text-sm font-bold text-zinc-500">{profile?.email}</p>
            <div className="flex flex-wrap gap-2 justify-center">
              <Badge className={cn(
                "border-none px-3 py-1 font-black uppercase tracking-widest text-xs rounded-full",
                profile?.subscription_tier && profile.subscription_tier !== 'gratuit' ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-100' : 'bg-zinc-100 text-zinc-500'
              )}>
                {TIER_LABELS[normalizeTier(profile?.subscription_tier)]}
              </Badge>
              {profile?.current_level && (
                <Badge className="bg-emerald-50 text-emerald-700 border-none px-3 py-1 font-black uppercase tracking-widest text-xs rounded-full">
                  Niveau {profile.current_level}
                </Badge>
              )}
            </div>
          </div>

          <form onSubmit={updateProfile} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-x-4 gap-y-3">
              <div className="space-y-2">
                <Label htmlFor="name" className="text-xs font-black uppercase tracking-widest text-zinc-500 ml-1">Nom complet</Label>
                <Input
                  id="name"
                  className="h-11 rounded-2xl border-zinc-200 focus:border-indigo-500 focus:ring-4 focus:ring-indigo-50 transition-all font-medium text-base px-4"
                  value={profile?.full_name || ""}
                  onChange={e => setProfile((p: any) => p ? {...p, full_name: e.target.value} : null)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="username" className="text-xs font-black uppercase tracking-widest text-zinc-500 ml-1">Nom d&apos;utilisateur</Label>
                <div className="relative">
                  <span className="absolute left-4 top-1/2 -translate-y-1/2 text-zinc-500 font-bold text-base">@</span>
                  <Input
                    id="username"
                    className="h-11 rounded-2xl border-zinc-200 focus:border-indigo-500 focus:ring-4 focus:ring-indigo-50 transition-all font-medium text-base pl-10 pr-4"
                    value={profile?.username || ""}
                    placeholder="nomutilisateur"
                    onChange={e => setProfile((p: any) => p ? {...p, username: e.target.value} : null)}
                  />
                </div>
              </div>
              <div className="space-y-2">
                <Label htmlFor="level" className="text-xs font-black uppercase tracking-widest text-zinc-500 ml-1">Niveau actuel de français</Label>
                <Select
                  value={profile?.current_level || ""}
                  onValueChange={(val: any) => setProfile((p: any) => p ? {...p, current_level: val} : null)}
                >
                  <SelectTrigger className="h-11 w-full rounded-2xl border-zinc-200 font-medium text-base px-4 focus:ring-4 focus:ring-indigo-50">
                    <SelectValue placeholder="Votre niveau actuel" />
                  </SelectTrigger>
                  <SelectContent className="bg-white border rounded-3xl shadow-xl z-50 p-2">
                    {['A1', 'A2', 'B1', 'B2', 'C1', 'C2'].map(lvl => (
                      <SelectItem key={lvl} value={lvl} className="font-bold rounded-2xl h-11">{lvl}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="goal" className="text-xs font-black uppercase tracking-widest text-zinc-500 ml-1">Objectif TEF IRN</Label>
                <Select
                  value={profile?.goal_level || ""}
                  onValueChange={(val: any) => setProfile((p: any) => p ? {...p, goal_level: val} : null)}
                >
                  <SelectTrigger className="h-11 w-full rounded-2xl border-zinc-200 font-medium text-base px-4 focus:ring-4 focus:ring-indigo-50">
                    <SelectValue placeholder="Choisir un objectif" />
                  </SelectTrigger>
                  <SelectContent className="bg-white border rounded-3xl shadow-xl z-50 p-2">
                    <SelectItem value="A2" className="font-bold rounded-2xl h-11">Carte de séjour (A2)</SelectItem>
                    <SelectItem value="B1" className="font-bold rounded-2xl h-11">Carte de résident (B1)</SelectItem>
                    <SelectItem value="B2" className="font-bold rounded-2xl h-11">Nationalité française (B2)</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="flex items-center justify-between gap-4 p-4 border border-zinc-200 rounded-2xl md:col-span-2">
                <div className="space-y-1">
                  <p className="text-xs font-black uppercase tracking-widest text-zinc-500">Mode d&apos;apprentissage</p>
                  <p className="font-black text-base text-zinc-900">
                    {profile?.learning_mode === "academique" ? "Parcours guidé" : "Entraînement libre"}
                  </p>
                  <p className="text-sm text-zinc-500 font-medium leading-snug">
                    {profile?.learning_mode === "academique"
                      ? "Vos leçons se débloquent dans l'ordre, une à la fois."
                      : "Vous choisissez vous-même vos leçons, exercices et examens blancs."}
                  </p>
                </div>
                <Switch
                  checked={profile?.learning_mode === "academique"}
                  onCheckedChange={(val) => setProfile((p: any) => p ? { ...p, learning_mode: val ? "academique" : "libre" } : null)}
                  className="shrink-0"
                />
              </div>
            </div>

            <div className="flex items-center justify-between">
              <div className="text-sm text-emerald-600 font-black flex items-center gap-2">
                <AnimatePresence>
                  {message && (
                    <motion.div initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 10 }}>
                      <CheckCircle size={20} className="inline mr-2" /> {message}
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
              <Button type="submit" disabled={saving} className="bg-indigo-600 hover:bg-indigo-700 text-white font-black uppercase tracking-widest text-sm h-11 px-8 rounded-2xl shadow-lg shadow-indigo-200 transition-all active:scale-[0.97]">
                {saving ? <Loader2 className="animate-spin mr-2" /> : "Sauvegarder"}
              </Button>
            </div>
          </form>
        </div>
      </CardContent>
    </Card>
  );
}

function SubscriptionSection({ profile, openPortal, saving }: any) {
  const router = useRouter();
  const tier = normalizeTier(profile?.subscription_tier);
  const isGratuit = tier === 'gratuit';
  const isTopTier = tier === 'super_premium';
  const features = TIER_FEATURES[tier];

  const cycle = profile?.billing_cycle;
  const status = profile?.subscription_status;
  const endDate = profile?.subscription_ends_at
    ? new Date(profile.subscription_ends_at).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" })
    : null;
  const billingInfo = isGratuit || !endDate
    ? null
    : cycle === "4months"
      ? `Forfait 4 mois : accès jusqu'au ${endDate}, sans renouvellement.`
      : status === "canceling"
        ? `Résiliation programmée : accès jusqu'au ${endDate}.`
        : status === "past_due"
          ? "Paiement en échec : mettez à jour votre carte via « Gérer mes factures »."
          : `Prochain renouvellement le ${endDate}.`;

  const TIER_COPY: Record<string, { title: string; description: string }> = {
    gratuit: {
      title: "Débloquez tout le potentiel de LlamaKusi",
      description: "Rejoignez les candidats qui préparent sérieusement leur TEF IRN grâce à nos outils IA avancés.",
    },
    essentiel: {
      title: "Vous progressez avec Essentiel",
      description: "Passez à Premium pour ajouter l'entraînement à l'Expression Orale avec notre coach IA.",
    },
    premium: {
      title: "Vous êtes sur notre plan le plus choisi",
      description: "Passez à Super Premium pour plus de temps de coaching oral chaque jour.",
    },
    super_premium: {
      title: "Vous avez le meilleur plan",
      description: "Profitez de l'intégralité des fonctionnalités pour une préparation sans compromis.",
    },
  };
  const copy = TIER_COPY[tier];

  const CTA_LABEL: Record<string, string> = {
    gratuit: "Découvrir les abonnements",
    essentiel: "Passer à Premium",
    premium: "Passer à Super Premium",
    super_premium: "",
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] items-start lg:items-stretch">
      <Card className="gap-0 py-0 border-indigo-100 bg-indigo-50/20 overflow-hidden relative rounded-3xl border-2 shadow-sm">
        <div className="absolute top-0 right-0 p-6 opacity-10 pointer-events-none">
          <Sparkles size={110} className="text-indigo-600" />
        </div>
        <CardHeader className="p-5 md:p-6 pb-3">
          <div className="flex justify-between items-start">
            <div>
              <Badge className={cn(
                "px-5 py-2 font-black uppercase tracking-[0.3em] text-xs rounded-full mb-3",
                isGratuit ? 'bg-zinc-200 text-zinc-600' : 'bg-indigo-600 text-white shadow-xl shadow-indigo-100'
              )}>
                {TIER_LABELS[tier]}
              </Badge>
              <CardTitle className="text-xl md:text-2xl font-black uppercase tracking-tight text-zinc-900 leading-tight">
                {copy.title}
              </CardTitle>
              <CardDescription className="text-indigo-900/60 font-medium mt-2 text-base leading-relaxed max-w-xl">
                {copy.description}
              </CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent className="p-5 md:p-6 pt-0">
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-x-4 gap-y-2">
            {features.map((f, i) => (
              <div key={i} className="flex items-center gap-3 font-bold text-zinc-900 text-base">
                <div className="h-7 w-7 bg-indigo-600 text-white rounded-full flex items-center justify-center shrink-0 shadow-lg shadow-indigo-100">
                  <CheckCircle size={16} />
                </div>
                {f}
              </div>
            ))}
          </div>
        </CardContent>
        <CardFooter className="bg-white/80 backdrop-blur-md border-t border-indigo-100 p-5 md:p-6 flex flex-col gap-3">
          <div>
            <div className="flex items-center gap-3">
              <div className={cn("h-3 w-3 rounded-full", isGratuit ? "bg-zinc-300" : "bg-emerald-500 animate-pulse")} />
              <p className="text-base font-black text-zinc-900 uppercase tracking-widest">
                {isGratuit ? "Palier : Gratuit" : <>Statut: <span className="text-emerald-600">ACTIF</span></>}
              </p>
            </div>
            {billingInfo && (
              <p className="mt-2 text-sm font-bold text-zinc-600">{billingInfo}</p>
            )}
          </div>
          <div className="flex flex-wrap gap-3 items-center">
            {!isGratuit && (
              <Button
                variant="outline"
                className="h-11 px-6 rounded-2xl font-bold border-zinc-200 hover:bg-zinc-50 transition-all text-sm shadow-sm"
                onClick={openPortal}
                disabled={saving}
              >
                {saving ? <Loader2 className="animate-spin mr-2" /> : <CreditCard size={20} className="mr-3" />}
                Gérer mes factures
              </Button>
            )}
            {!isGratuit && (
              <p className="w-full text-sm font-medium text-zinc-500">
                Vous serez redirigé vers Stripe. Pour revenir ici, cliquez sur le nom LlamaKusi en haut à gauche.
              </p>
            )}
            {!isTopTier && cycle !== "4months" && (
              <Button
                className="h-11 px-6 rounded-2xl font-black uppercase tracking-widest bg-indigo-600 hover:bg-indigo-700 text-white shadow-lg shadow-indigo-200 transition-all active:scale-95 text-sm"
                // Abonné mensuel : le changement d'offre se fait dans le portail Stripe.
                onClick={cycle === "monthly" ? openPortal : () => router.push('/tef-irn/pricing')}
              >
                {CTA_LABEL[tier]}
              </Button>
            )}
          </div>
        </CardFooter>
      </Card>

      <div className="relative lg:min-h-[24rem]">
        <TransactionHistory />
      </div>
    </div>
  );
}

type InvoiceRow = {
  id: string; date: number; amount: number; currency: string;
  status: string; label: string; kind: string; url: string | null; pdf: string | null;
};

const INVOICE_STATUS: Record<string, { label: string; cls: string }> = {
  paid: { label: "Payée", cls: "bg-emerald-50 text-emerald-700" },
  open: { label: "En attente", cls: "bg-amber-50 text-amber-700" },
  uncollectible: { label: "Échec", cls: "bg-red-50 text-red-600" },
};

const HISTORY_COLS = "md:grid-cols-[minmax(0,1fr)_6.5rem_9.5rem_5.5rem_6rem_2.25rem]";

function TransactionHistory() {
  const [invoices, setInvoices] = useState<InvoiceRow[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    fetch("/api/stripe/invoices")
      .then((r) => r.json())
      .then((d) => (d.error ? setFailed(true) : setInvoices(d.invoices)))
      .catch(() => setFailed(true));
  }, []);

  return (
    <Card className="gap-0 py-0 rounded-3xl border-zinc-100 shadow-sm bg-white lg:absolute lg:inset-0">
      <CardHeader className="p-5 md:p-6 pb-3">
        <div className="flex flex-wrap items-center gap-3">
          <CardTitle className="text-lg font-black uppercase tracking-tight">Historique des transactions</CardTitle>
          {invoices && invoices.length > 0 && (
            <span className="rounded-full bg-indigo-600 px-2.5 py-0.5 text-xs font-bold text-white">
              {invoices.length} paiement{invoices.length > 1 ? "s" : ""}
            </span>
          )}
        </div>
        <CardDescription className="font-medium text-sm md:text-base text-zinc-500 mt-1">Téléchargez vos justificatifs de paiement.</CardDescription>
      </CardHeader>
      <CardContent className="flex min-h-0 flex-1 flex-col p-5 md:p-6 pt-0">
        {failed ? (
          <div className="rounded-2xl border-2 border-red-200 bg-red-50/50 p-4 text-sm font-bold text-red-700">
            Historique indisponible pour le moment. Rechargez la page pour réessayer.
          </div>
        ) : invoices === null ? (
          <div className="flex justify-center py-10"><Loader2 className="animate-spin text-zinc-300" size={32} /></div>
        ) : invoices.length === 0 ? (
          <div className="flex flex-col items-center rounded-2xl border border-dashed border-zinc-200 py-10 text-zinc-500">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
              <Receipt size={22} />
            </div>
            <p className="text-sm md:text-base font-medium">Aucun paiement pour le moment. Vos factures apparaîtront ici.</p>
          </div>
        ) : (
          <div className="flex min-h-0 flex-1 flex-col">
            <div className={`${HISTORY_COLS} hidden px-3 pb-2 text-xs font-black uppercase tracking-widest text-zinc-500 md:grid`}>
              <span>Désignation</span><span>Date</span><span>Type</span><span>Statut</span><span className="text-right">Montant</span><span className="sr-only">Facture</span>
            </div>
            <ul className="max-h-[62vh] space-y-2 overflow-y-auto pr-1 lg:max-h-none lg:min-h-0 lg:flex-1">
              {invoices.map((inv) => {
                const st = INVOICE_STATUS[inv.status] ?? { label: inv.status, cls: "bg-zinc-100 text-zinc-600" };
                const link = inv.pdf || inv.url;
                return (
                  <li
                    key={inv.id}
                    className={`${HISTORY_COLS} grid items-center gap-x-3 gap-y-1 rounded-2xl border border-zinc-100 bg-white px-3 py-2 transition-colors hover:border-indigo-200 hover:bg-indigo-50/40`}
                  >
                    <span className="font-bold text-zinc-900">{inv.label}</span>
                    <span className="text-sm font-medium text-zinc-500">
                      {new Date(inv.date).toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" })}
                    </span>
                    <span><span className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-xs font-bold text-zinc-600">{inv.kind}</span></span>
                    <span><span className={cn("rounded-full px-2.5 py-0.5 text-xs font-bold", st.cls)}>{st.label}</span></span>
                    <span className="font-black text-zinc-900 md:text-right">
                      {(inv.amount / 100).toLocaleString("fr-FR", { style: "currency", currency: inv.currency.toUpperCase() })}
                    </span>
                    {link ? (
                      <a
                        href={link}
                        target="_blank"
                        rel="noopener noreferrer"
                        aria-label="Télécharger la facture"
                        className="inline-flex h-11 w-11 items-center justify-center rounded-2xl border border-indigo-200 text-indigo-600 transition-colors hover:bg-indigo-50 hover:text-indigo-700 md:h-9 md:w-9"
                      >
                        <Download size={16} />
                      </a>
                    ) : <span />}
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

const FREQUENCY_LABELS: Record<string, string> = { immediate: "Instantané", daily: "Quotidien", weekly: "Hebdomadaire" };

function NotificationsSection({ preferences, updatePreferences }: any) {
  if (!preferences) return null;

  const notificationOptions = [
    { key: "email_reminders", label: "Rappels d'entraînement", desc: "Soyez motivé à pratiquer si vous n'avez pas ouvert l'app depuis 48h." },
    { key: "email_new_courses", label: "Nouveaux contenus", desc: "Restez à jour avec les dernières leçons et examens ajoutés." },
    { key: "email_results", label: "Résultats d'examens", desc: "Recevez vos bilans de compétences détaillés directement dans votre boîte mail." },
    { key: "email_marketing", label: "Coaching & Astuces", desc: "Des conseils exclusifs chaque semaine pour améliorer votre français." },
    { key: "email_promotions", label: "Promotions & Offres", desc: "Ne manquez aucune opportunité de bénéficier de tarifs préférentiels." },
  ];

  return (
    <Card className="gap-0 py-0 rounded-3xl border-zinc-100 shadow-sm overflow-hidden bg-white">
      <CardHeader className="p-5 md:p-6 pb-3">
        <CardTitle className="text-lg font-black uppercase tracking-tight">Préférences de Notification</CardTitle>
        <CardDescription className="font-medium text-sm md:text-base text-zinc-500 mt-1">Personnalisez votre expérience pour rester concentré sur vos objectifs.</CardDescription>
      </CardHeader>
      <CardContent className="p-5 md:p-6 pt-0 space-y-4">
        <div className="space-y-3">
          <div className="flex flex-col md:flex-row items-center justify-between p-4 bg-zinc-50 rounded-2xl border border-zinc-100 gap-4">
            <div className="text-center md:text-left">
              <p className="font-black text-base text-zinc-900">Fréquence du résumé</p>
              <p className="text-zinc-500 font-bold mt-1">À quel rythme souhaitez-vous être contacté ?</p>
            </div>
            <Select
              value={preferences.frequency}
              onValueChange={(val) => updatePreferences({ frequency: val })}
            >
              <SelectTrigger className="w-56 h-11 rounded-2xl border-zinc-200 font-bold text-base bg-white px-4 focus:ring-4 focus:ring-indigo-50 shadow-sm">
                <SelectValue>{FREQUENCY_LABELS[preferences.frequency as string] ?? preferences.frequency}</SelectValue>
              </SelectTrigger>
              <SelectContent className="bg-white border rounded-3xl shadow-xl p-2">
                <SelectItem value="immediate" className="font-bold h-12 rounded-2xl">Instantané</SelectItem>
                <SelectItem value="daily" className="font-bold h-12 rounded-2xl">Quotidien</SelectItem>
                <SelectItem value="weekly" className="font-bold h-12 rounded-2xl">Hebdomadaire</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
            {notificationOptions.map((opt) => (
              <div key={opt.key} className="flex items-center justify-between p-4 border border-zinc-100 hover:bg-zinc-50 transition-all rounded-2xl group">
                <div className="space-y-1 pr-6">
                  <p className="font-black text-base text-zinc-900 group-hover:text-indigo-600 transition-colors">{opt.label}</p>
                  <p className="text-sm md:text-base text-zinc-500 font-medium leading-snug">{opt.desc}</p>
                </div>
                <Switch
                  checked={preferences[opt.key as keyof UserPreferences] as boolean}
                  onCheckedChange={(val) => updatePreferences({ [opt.key]: val })}
                />
              </div>
            ))}
          </div>
        </div>

        <div className="pt-3 border-t border-zinc-100 flex justify-end">
          <Button
            variant="ghost"
            className="text-red-600 font-bold hover:bg-red-50 rounded-2xl h-11 px-6 text-sm"
            onClick={() => updatePreferences({
              email_marketing: false, email_reminders: false, email_new_courses: false,
              email_results: false, email_promotions: false
            })}
          >
            Désactiver toutes les notifications par email
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

function SecuritySection({ supabase, showToast, showError }: any) {
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
  const [deleteLoading, setDeleteLoading] = useState(false);

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      showError("Les mots de passe ne correspondent pas.");
      return;
    }
    setSaving(true);
    const { error } = await supabase.auth.updateUser({ password: newPassword });
    if (error) showError(error.message);
    else {
      showToast("Mot de passe mis à jour !");
      setNewPassword("");
      setConfirmPassword("");
    }
    setSaving(false);
  };

  const handleSignOutAll = async () => {
    const { error } = await supabase.auth.signOut({ scope: 'others' });
    if (error) showError(error.message);
    else showToast("Toutes les autres sessions ont été déconnectées.");
  };

  const handleDeleteAccount = async () => {
    setDeleteLoading(true);
    try {
      const res = await fetch('/api/account/delete', { method: 'POST' });
      const data = await res.json();

      if (!res.ok) {
        showError(data.error || "La suppression a échoué. Réessayez ou contactez le support.");
        setDeleteLoading(false);
        setDeleteConfirmOpen(false);
        return;
      }

      await supabase.auth.signOut();
      window.location.assign('/');
    } catch (err) {
      console.error("Erreur lors de la suppression du compte:", err);
      showError("La suppression a échoué. Réessayez ou contactez le support.");
      setDeleteLoading(false);
      setDeleteConfirmOpen(false);
    }
  };

  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4 items-start">
      {/* Change Password */}
      <Card className="gap-0 py-0 rounded-3xl border-zinc-100 shadow-sm bg-white">
        <CardHeader className="p-5 md:p-6 pb-3">
          <div className="flex items-center gap-4 mb-2">
            <div className="h-11 w-11 bg-indigo-50 text-indigo-600 rounded-2xl flex items-center justify-center shadow-inner">
              <Key size={22} />
            </div>
            <CardTitle className="text-lg font-black uppercase tracking-tight">Sécurité du compte</CardTitle>
          </div>
          <CardDescription className="font-medium text-sm md:text-base text-zinc-500">Mettez régulièrement à jour votre mot de passe pour protéger votre accès.</CardDescription>
        </CardHeader>
        <CardContent className="p-5 md:p-6 pt-0">
          <form onSubmit={handlePasswordChange} className="space-y-4 max-w-lg">
            <div className="space-y-2">
              <Label className="text-xs font-black uppercase tracking-widest text-zinc-500 ml-1">Nouveau mot de passe</Label>
              <Input
                type="password"
                className="h-11 rounded-2xl border-zinc-200 font-medium text-base px-4 focus:ring-4 focus:ring-indigo-50 transition-all"
                value={newPassword}
                onChange={e => setNewPassword(e.target.value)}
                placeholder="••••••••••••"
                required
              />
            </div>
            <div className="space-y-2">
              <Label className="text-xs font-black uppercase tracking-widest text-zinc-500 ml-1">Confirmer le mot de passe</Label>
              <Input
                type="password"
                className="h-11 rounded-2xl border-zinc-200 font-medium text-base px-4 focus:ring-4 focus:ring-indigo-50 transition-all"
                value={confirmPassword}
                onChange={e => setConfirmPassword(e.target.value)}
                placeholder="••••••••••••"
                required
              />
            </div>
            <Button disabled={saving} className="bg-indigo-600 hover:bg-indigo-700 text-white font-black uppercase tracking-widest text-sm h-auto min-h-12 w-full py-2 px-4 rounded-2xl shadow-lg shadow-indigo-200 transition-all whitespace-normal text-center">
              {saving ? <Loader2 className="animate-spin mr-2" /> : "Mettre à jour mon mot de passe"}
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Active Sessions */}
      <Card className="gap-0 py-0 rounded-3xl border-zinc-100 shadow-sm bg-white">
        <CardHeader className="p-5 md:p-6 pb-3">
          <div className="flex items-center gap-4 mb-2">
            <div className="h-11 w-11 bg-emerald-50 text-emerald-600 rounded-2xl flex items-center justify-center shadow-inner">
              <Smartphone size={22} />
            </div>
            <CardTitle className="text-lg font-black uppercase tracking-tight">Sessions actives</CardTitle>
          </div>
          <CardDescription className="font-medium text-sm md:text-base text-zinc-500">Gérez vos connexions actives sur vos différents appareils.</CardDescription>
        </CardHeader>
        <CardContent className="p-5 md:p-6 pt-0">
          <div className="flex flex-col gap-4 bg-zinc-50 p-4 rounded-2xl border border-zinc-100">
            <div className="flex items-center gap-4">
              <div className="h-12 w-12 bg-white text-emerald-600 rounded-2xl flex items-center justify-center shadow-sm">
                <Smartphone size={24} />
              </div>
              <div>
                <p className="font-black text-base text-zinc-900">Appareil actuel</p>
                <div className="flex items-center gap-2 mt-1">
                  <div className="h-2 w-2 bg-emerald-500 rounded-full" />
                  <p className="text-sm text-emerald-600 font-black uppercase tracking-widest">En ligne</p>
                </div>
              </div>
            </div>
            <Button
              variant="outline"
              className="rounded-2xl font-bold border-red-200 text-red-600 hover:bg-red-50 h-11 px-6 text-sm w-full"
              onClick={handleSignOutAll}
            >
              Déconnecter les autres sessions
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* 2FA */}
      <Card className="gap-0 py-0 rounded-3xl border-zinc-100 shadow-sm bg-white overflow-hidden">
        <CardHeader className="p-5 md:p-6 pb-3">
          <div className="flex items-center gap-4 mb-2">
            <div className="h-11 w-11 bg-zinc-50 text-zinc-500 rounded-2xl flex items-center justify-center shadow-inner">
              <Shield size={22} />
            </div>
            <CardTitle className="text-lg font-black uppercase tracking-tight">Authentification à deux facteurs</CardTitle>
          </div>
          <CardDescription className="font-medium text-sm md:text-base text-zinc-500">Ajoutez une couche de protection ultime pour sécuriser votre compte.</CardDescription>
        </CardHeader>
        <CardContent className="p-5 md:p-6 pt-0">
          <div className="flex flex-col items-start gap-3 p-4 border-2 border-dashed border-zinc-100 rounded-2xl bg-zinc-50/30">
            <div className="flex items-center gap-3">
              <div className="h-12 w-12 bg-white text-zinc-500 rounded-full flex items-center justify-center shadow-sm">
                <Shield size={24} />
              </div>
              <p className="font-medium text-base text-zinc-500">La 2FA n&apos;est pas encore activée sur votre compte.</p>
            </div>
            <span className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-xs font-bold text-zinc-600">Bientôt disponible</span>
          </div>
        </CardContent>
      </Card>

      {/* Danger Zone */}
      <Card className="gap-0 py-0 rounded-3xl border-red-100 bg-red-50/10 overflow-hidden">
        <CardHeader className="p-5 md:p-6 pb-3">
          <div className="flex items-center gap-3 mb-2">
            <div className="h-12 w-12 bg-red-100 text-red-600 rounded-2xl flex items-center justify-center shadow-sm">
              <AlertTriangle size={24} />
            </div>
            <CardTitle className="text-lg font-black uppercase tracking-tight text-red-600">Zone de danger</CardTitle>
          </div>
          <CardDescription className="text-red-700 font-medium text-base leading-relaxed">Attention, ces actions sont définitives et entraîneront la perte de toute votre progression.</CardDescription>
        </CardHeader>
        <CardFooter className="p-5 md:p-6 pt-0">
          <Button
            variant="ghost"
            className="bg-red-50 text-red-700 border border-red-200 hover:bg-red-100 font-bold h-auto min-h-11 py-2 px-4 rounded-2xl w-full whitespace-normal text-center text-sm transition-all"
            onClick={() => setDeleteConfirmOpen(true)}
          >
            Supprimer mon compte LlamaKusi définitivement
          </Button>
        </CardFooter>
      </Card>

      {/* Delete Confirmation Modal */}
      <AnimatePresence>
        {deleteConfirmOpen && (
          <div className="fixed inset-0 z-[200] flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="absolute inset-0 bg-zinc-900/40 backdrop-blur-md"
              onClick={() => setDeleteConfirmOpen(false)}
            />
            <motion.div
              initial={{ scale: 0.9, opacity: 0, y: 20 }}
              animate={{ scale: 1, opacity: 1, y: 0 }}
              exit={{ scale: 0.9, opacity: 0, y: 20 }}
              className="relative z-10 bg-white rounded-3xl p-10 md:p-12 max-w-xl w-full shadow-xl space-y-10 border border-zinc-100"
            >
              <div className="h-24 w-24 bg-red-50 text-red-600 rounded-3xl flex items-center justify-center mx-auto shadow-inner">
                <AlertTriangle size={48} />
              </div>
              <div className="text-center space-y-4">
                <h3 className="text-lg font-black uppercase tracking-tight text-zinc-900 leading-tight">Confirmation requise</h3>
                <p className="text-zinc-500 font-medium text-sm leading-relaxed">Toutes vos leçons, notes, abonnements et résultats seront effacés de nos serveurs. Cette action est irréversible.</p>
              </div>
              <div className="flex flex-col gap-4">
                <Button
                  className="bg-red-600 hover:bg-red-700 text-white font-black uppercase tracking-widest h-12 rounded-2xl text-sm"
                  onClick={handleDeleteAccount}
                  disabled={deleteLoading}
                >
                  {deleteLoading ? <Loader2 className="animate-spin mr-3" /> : <Trash2 size={22} className="mr-3" />}
                  Confirmer la suppression
                </Button>
                <Button
                  variant="ghost"
                  className="font-bold h-12 rounded-2xl text-sm text-zinc-500 hover:text-zinc-900 hover:bg-zinc-50"
                  onClick={() => setDeleteConfirmOpen(false)}
                >
                  Je change d&apos;avis
                </Button>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}
