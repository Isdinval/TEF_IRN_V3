-- Chantier Stripe, item 1 (2026-12-10) : colonnes d'abonnement sur profiles
-- + journal des événements Stripe (idempotence du webhook).
--
-- Écrites uniquement par le webhook /api/stripe/webhook (service_role).
-- Les colonnes sont ajoutées au garde-fou prevent_self_admin_escalation :
-- sans ça, un utilisateur pourrait s'attribuer un abonnement via PostgREST
-- (même faille que subscription_tier, voir 20260828000002).
--
-- billing_cycle : 'monthly' (abonnement récurrent) ou '4months' (paiement
-- unique, sans renouvellement). subscription_ends_at : fin d'accès du
-- forfait 4 mois, ou fin de période en cours pour un abonnement mensuel.

BEGIN;

ALTER TABLE profiles ADD COLUMN IF NOT EXISTS stripe_customer_id text;
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS stripe_subscription_id text;
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS subscription_status text;
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS billing_cycle text;
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS subscription_ends_at timestamptz;

ALTER TABLE profiles DROP CONSTRAINT IF EXISTS profiles_billing_cycle_check;
ALTER TABLE profiles
  ADD CONSTRAINT profiles_billing_cycle_check
  CHECK (billing_cycle IS NULL OR billing_cycle = ANY (ARRAY['monthly'::text, '4months'::text]));

CREATE UNIQUE INDEX IF NOT EXISTS profiles_stripe_customer_id_key
  ON profiles (stripe_customer_id) WHERE stripe_customer_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS stripe_events (
  id text PRIMARY KEY,
  type text NOT NULL,
  processed_at timestamptz NOT NULL DEFAULT now()
);

-- RLS activée sans policy : seule la clé service_role (webhook) y accède.
ALTER TABLE stripe_events ENABLE ROW LEVEL SECURITY;

CREATE OR REPLACE FUNCTION public.prevent_self_admin_escalation()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  IF auth.role() = 'service_role' THEN
    RETURN NEW;
  END IF;

  IF EXISTS (
    SELECT 1 FROM profiles WHERE id = auth.uid() AND is_admin = true
  ) THEN
    RETURN NEW;
  END IF;

  IF NEW.is_admin IS DISTINCT FROM OLD.is_admin THEN
    NEW.is_admin := OLD.is_admin;
  END IF;

  IF NEW.subscription_tier IS DISTINCT FROM OLD.subscription_tier THEN
    NEW.subscription_tier := OLD.subscription_tier;
  END IF;

  IF NEW.is_test_account IS DISTINCT FROM OLD.is_test_account THEN
    NEW.is_test_account := OLD.is_test_account;
  END IF;

  IF NEW.ai_credits IS DISTINCT FROM OLD.ai_credits THEN
    NEW.ai_credits := OLD.ai_credits;
  END IF;

  IF NEW.total_xp IS DISTINCT FROM OLD.total_xp THEN
    NEW.total_xp := OLD.total_xp;
  END IF;

  IF NEW.streak_count IS DISTINCT FROM OLD.streak_count THEN
    NEW.streak_count := OLD.streak_count;
  END IF;

  IF NEW.free_ee_correction_used IS DISTINCT FROM OLD.free_ee_correction_used THEN
    NEW.free_ee_correction_used := OLD.free_ee_correction_used;
  END IF;

  IF NEW.free_oral_trial_used IS DISTINCT FROM OLD.free_oral_trial_used THEN
    NEW.free_oral_trial_used := OLD.free_oral_trial_used;
  END IF;

  IF NEW.stripe_customer_id IS DISTINCT FROM OLD.stripe_customer_id THEN
    NEW.stripe_customer_id := OLD.stripe_customer_id;
  END IF;

  IF NEW.stripe_subscription_id IS DISTINCT FROM OLD.stripe_subscription_id THEN
    NEW.stripe_subscription_id := OLD.stripe_subscription_id;
  END IF;

  IF NEW.subscription_status IS DISTINCT FROM OLD.subscription_status THEN
    NEW.subscription_status := OLD.subscription_status;
  END IF;

  IF NEW.billing_cycle IS DISTINCT FROM OLD.billing_cycle THEN
    NEW.billing_cycle := OLD.billing_cycle;
  END IF;

  IF NEW.subscription_ends_at IS DISTINCT FROM OLD.subscription_ends_at THEN
    NEW.subscription_ends_at := OLD.subscription_ends_at;
  END IF;

  RETURN NEW;
END;
$$;

COMMIT;
