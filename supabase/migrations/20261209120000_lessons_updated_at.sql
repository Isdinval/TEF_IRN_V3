-- SEO : date de dernière modification réelle des leçons (lastModified du sitemap).
-- La colonne est initialisée à created_at (pas de fausse fraîcheur) puis mise à jour
-- par un trigger uniquement quand le texte visible change (title, objective, content),
-- pas quand un script modifie des drapeaux (have_qcm, tags…).
-- À exécuter AVANT le déploiement du code de sitemap.ts qui lit updated_at.

ALTER TABLE public.lessons ADD COLUMN IF NOT EXISTS updated_at timestamptz;

UPDATE public.lessons SET updated_at = created_at WHERE updated_at IS NULL;

ALTER TABLE public.lessons ALTER COLUMN updated_at SET DEFAULT now();
ALTER TABLE public.lessons ALTER COLUMN updated_at SET NOT NULL;

CREATE OR REPLACE FUNCTION public.lessons_touch_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_lessons_touch_updated_at ON public.lessons;
CREATE TRIGGER trg_lessons_touch_updated_at
  BEFORE UPDATE ON public.lessons
  FOR EACH ROW
  WHEN (
    OLD.title IS DISTINCT FROM NEW.title
    OR OLD.objective IS DISTINCT FROM NEW.objective
    OR OLD.content IS DISTINCT FROM NEW.content
  )
  EXECUTE FUNCTION public.lessons_touch_updated_at();
