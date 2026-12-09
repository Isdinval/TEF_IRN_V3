-- SEO / GEO (étape 2) : liens vers des sources officielles dans 3 piliers qui n'en avaient aucun.
-- Chaque lien est posé sur une affirmation factuelle déjà présente (aucune phrase ajoutée),
-- vérifiée sur la source le 2026-12-09.
-- Idempotent : ne touche que les guides qui contiennent encore le texte d'origine.
-- Met aussi updated_at à jour (lastModified du sitemap, modifiedTime de l'article).

-- format oral : 2 sections de 5 min (Le Français des Affaires, présentation du TEF IRN)
UPDATE guides
SET content = replace(content, 'face-à-face avec un examinateur, en deux sections de 5 minutes chacune', 'face-à-face avec un examinateur, en [deux sections de 5 minutes chacune](https://www.lefrancaisdesaffaires.fr/candidat/test-evaluation-francais/tef-irn/presentation/)'),
    updated_at = now()
WHERE slug = 'expression-orale-tef-irn-guide-complet'
  AND content LIKE '%face-à-face avec un examinateur, en deux sections de 5 minutes chacune%'
  AND content NOT LIKE '%face-à-face avec un examinateur, en [deux sections de 5 minu%';

-- FAQ oral : 10 min, 2 x 5 min (Le Français des Affaires, changements du 1er avril 2025)
UPDATE guides
SET content = replace(content, 'réparties en deux sections de 5 minutes chacune', 'réparties en [deux sections de 5 minutes chacune](https://lefrancaisdesaffaires.fr/en/tef-irn-changes-on-april-1-2025)'),
    updated_at = now()
WHERE slug = 'expression-orale-tef-irn-guide-complet'
  AND content LIKE '%réparties en deux sections de 5 minutes chacune%'
  AND content NOT LIKE '%réparties en [deux sections de 5 minutes chacune](https://le%';

-- CE : 20 questions, 30 min (présentation du TEF IRN)
UPDATE guides
SET content = replace(content, 'à traiter en 30 minutes', 'à traiter [en 30 minutes](https://www.lefrancaisdesaffaires.fr/candidat/test-evaluation-francais/tef-irn/presentation/)'),
    updated_at = now()
WHERE slug = 'expression-ecrite-comprehension-tef-irn-guide-complet'
  AND content LIKE '%à traiter en 30 minutes%'
  AND content NOT LIKE '%à traiter [en 30 minutes](https://www.lefrancaisdesaffaires.%';

-- FAQ CE : 20 questions, 30 min (changements du 1er avril 2025)
UPDATE guides
SET content = replace(content, 'Environ 30 minutes pour une vingtaine de questions', '[Environ 30 minutes pour une vingtaine de questions](https://lefrancaisdesaffaires.fr/en/tef-irn-changes-on-april-1-2025)'),
    updated_at = now()
WHERE slug = 'expression-ecrite-comprehension-tef-irn-guide-complet'
  AND content LIKE '%Environ 30 minutes pour une vingtaine de questions%'
  AND content NOT LIKE '%[Environ 30 minutes pour une vingtaine de questions](https:/%';

-- niveaux A2/B1 depuis le 1er janvier 2026 (service-public.gouv.fr)
UPDATE guides
SET content = replace(content, 'A2 pour la carte de séjour pluriannuelle, B1 pour la carte de résident', '[A2 pour la carte de séjour pluriannuelle, B1 pour la carte de résident](https://www.service-public.gouv.fr/particuliers/vosdroits/F34501?lang=fr)'),
    updated_at = now()
WHERE slug = 'methode-revision-tef-irn-guide-complet'
  AND content LIKE '%A2 pour la carte de séjour pluriannuelle, B1 pour la carte de résident%'
  AND content NOT LIKE '%[A2 pour la carte de séjour pluriannuelle, B1 pour la carte %';
