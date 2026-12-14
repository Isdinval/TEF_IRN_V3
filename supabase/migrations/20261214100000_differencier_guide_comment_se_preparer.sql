-- SEO : le satellite « comment-se-preparer-au-tef-irn » portait quasiment le même titre que son pilier
-- (methode-revision-tef-irn-guide-complet, retitré « Comment se préparer au TEF IRN en 2026 : méthode complète en 4 étapes »).
-- Même intention de recherche => risque de cannibalisation. Le satellite prend l'angle « niveau à viser » (A2 / B1 / B2).
-- Le slug ne change pas (liens entrants conservés). Idempotent : ne s'applique que si l'ancien titre est encore là.

UPDATE public.guides
SET
  title = 'TEF IRN : quel niveau viser (A2, B1, B2) et comment s''y préparer',
  mot_cle_principal = 'niveau TEF IRN à viser',
  description = 'Quel niveau de TEF IRN viser selon votre démarche (A2, B1, B2), scores à atteindre pour chaque épreuve et planning de préparation adapté à votre niveau cible.',
  content = replace(
    content,
    E'# Comment se Préparer au TEF IRN en 2026 : Méthode Complète pour Réussir le A2, B1 ou B2',
    E'# TEF IRN en 2026 : quel niveau viser (A2, B1 ou B2) et comment s''y préparer'
  )
WHERE slug = 'comment-se-preparer-au-tef-irn'
  AND product = 'tef-irn'
  AND title = 'Comment se Préparer au TEF IRN en 2026 : Méthode Complète par Niveau';
