-- SEO / pédagogie : la leçon « Subjonctif vs Indicatif » (B2) répétait presque mot pour mot
-- deux sections de « Subjonctif présent et passé » (B2) : formation du subjonctif présent et
-- verbes irréguliers. Ces deux sections deviennent un rappel court + lien vers la leçon
-- de référence. Les titres de section (et donc les tags) ne changent pas ; le reste de la
-- leçon (déclencheurs, indicatif, verbes d'opinion, tableau, exemples, astuce) est intact.
-- Idempotent : ne touche la leçon que si le texte d'origine est encore présent.
-- À exécuter APRÈS 20261209120000_lessons_updated_at.sql (le trigger met updated_at à jour).

UPDATE public.lessons
SET content = regexp_replace(
      regexp_replace(
        content,
        E'(### 🔑 Comment se forme le subjonctif présent au TEF IRN B2 \\?\n\n).*?(\n\n---\n)',
        E'\\1Rappel : on part de la 3e personne du pluriel du présent de l''indicatif (*ils finissent*), on enlève *-ent* (*finiss-*), puis on ajoute *-e, -es, -e, -ions, -iez, -ent* (*que je finisse*, *que nous finissions*). Le détail de la formation, avec les tableaux et les pièges, est dans la leçon [Subjonctif présent et passé au TEF IRN B2](/tef-irn/lessons/subjonctif-present-et-passe-au-tef-irn).\\2'
      ),
      E'(### 🔑 Quels sont les verbes irréguliers au subjonctif pour le TEF IRN B2 \\?\n\n).*?(\n\n---\n)',
      E'\\1Sept verbes très fréquents sont irréguliers au subjonctif présent : *être* (*que je sois*), *avoir* (*que j''aie*), *aller* (*que j''aille*), *faire* (*que je fasse*), *pouvoir* (*que je puisse*), *savoir* (*que je sache*) et *vouloir* (*que je veuille*). Les tableaux complets et les moyens mnémotechniques sont dans la leçon [Subjonctif présent et passé au TEF IRN B2](/tef-irn/lessons/subjonctif-present-et-passe-au-tef-irn).\n\n**Le piège du TEF IRN ⚠️** : Les verbes irréguliers au subjonctif sont fréquemment testés dans les QCM du TEF IRN. Mémorisez les formes de *être, avoir, aller, faire, pouvoir, savoir* et *vouloir*. Une erreur sur l''un de ces verbes est très visible.\\2'
    )
WHERE slug = 'subjonctif-vs-indicatif-au-tef-irn'
  AND content LIKE '%La formation du subjonctif présent suit une règle simple pour la plupart des verbes : on prend le radical%';
