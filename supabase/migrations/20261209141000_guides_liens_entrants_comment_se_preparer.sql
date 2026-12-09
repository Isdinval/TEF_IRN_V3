-- SEO / GEO (étape 2) : liens entrants vers le guide comment-se-preparer-au-tef-irn depuis
-- 7 guides voisins, sur une phrase existante (aucune phrase ajoutée).
-- Idempotent : ne touche que les guides qui contiennent encore le texte d'origine.
-- Met aussi updated_at à jour (lastModified du sitemap, modifiedTime de l'article).
-- À appliquer APRÈS 20261209140000_guide_comment_se_preparer_tef_irn.sql.

UPDATE guides
SET content = replace(content, 'pour vous préparer et passer le test', 'pour [vous préparer](https://llamakusi.com/tef-irn/guides/comment-se-preparer-au-tef-irn) et passer le test'),
    updated_at = now()
WHERE slug = 'tout-comprendre-tef-irn'
  AND content LIKE '%pour vous préparer et passer le test%'
  AND content NOT LIKE '%comment-se-preparer-au-tef-irn%';

UPDATE guides
SET content = replace(content, 'peut compléter votre préparation.', 'peut compléter [votre préparation](https://llamakusi.com/tef-irn/guides/comment-se-preparer-au-tef-irn).'),
    updated_at = now()
WHERE slug = 'comment-se-deroule-examen-tef-irn'
  AND content LIKE '%peut compléter votre préparation.%'
  AND content NOT LIKE '%comment-se-preparer-au-tef-irn%';

UPDATE guides
SET content = replace(content, 'une préparation équilibrée sur les quatre compétences', 'une [préparation équilibrée sur les quatre compétences](https://llamakusi.com/tef-irn/guides/comment-se-preparer-au-tef-irn)'),
    updated_at = now()
WHERE slug = 'niveaux-francais-naturalisation-2026'
  AND content LIKE '%une préparation équilibrée sur les quatre compétences%'
  AND content NOT LIKE '%comment-se-preparer-au-tef-irn%';

UPDATE guides
SET content = replace(content, 'Quelques semaines de préparation régulière suffisent', 'Quelques semaines de [préparation régulière](https://llamakusi.com/tef-irn/guides/comment-se-preparer-au-tef-irn) suffisent'),
    updated_at = now()
WHERE slug = 'tef-irn-carte-sejour-A2'
  AND content LIKE '%Quelques semaines de préparation régulière suffisent%'
  AND content NOT LIKE '%comment-se-preparer-au-tef-irn%';

UPDATE guides
SET content = replace(content, 'le temps de préparation à prévoir', 'le temps de [préparation à prévoir](https://llamakusi.com/tef-irn/guides/comment-se-preparer-au-tef-irn)'),
    updated_at = now()
WHERE slug = 'test-niveau-francais-gratuit-tef-irn'
  AND content LIKE '%le temps de préparation à prévoir%'
  AND content NOT LIKE '%comment-se-preparer-au-tef-irn%';

UPDATE guides
SET content = replace(content, 'avant de choisir une méthode évite', 'avant de [choisir une méthode](https://llamakusi.com/tef-irn/guides/comment-se-preparer-au-tef-irn) évite'),
    updated_at = now()
WHERE slug = 'methode-revision-tef-irn-guide-complet'
  AND content LIKE '%avant de choisir une méthode évite%'
  AND content NOT LIKE '%comment-se-preparer-au-tef-irn%';

UPDATE guides
SET content = replace(content, 'mais aucune idée de par où commencer', 'mais aucune idée de [par où commencer](https://llamakusi.com/tef-irn/guides/comment-se-preparer-au-tef-irn)'),
    updated_at = now()
WHERE slug = 'comment-reviser-tef-irn-en-30-jours'
  AND content LIKE '%mais aucune idée de par où commencer%'
  AND content NOT LIKE '%comment-se-preparer-au-tef-irn%';
