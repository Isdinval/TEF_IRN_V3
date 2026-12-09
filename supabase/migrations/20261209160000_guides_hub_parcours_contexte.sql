-- SEO / GEO (étape 2) :
-- 1) le hub Naturalisation (indexé) lie le nouvel article « Comment se préparer au TEF IRN » ;
-- 2) la page parcours-guides-aide-tef-irn (index de liens, classée « doublon » par Google)
--    gagne une phrase de contexte par catégorie et 4 liens vers des guides de fond.
-- Idempotent : ne s'applique que si le texte d'origine est encore présent.

UPDATE guides
SET content = replace(content, 'aide à structurer cette préparation, qu''elle dure une semaine ou plusieurs mois.', 'aide à structurer cette préparation, qu''elle dure une semaine ou plusieurs mois, et notre guide [Comment se préparer au TEF IRN en 2026](https://llamakusi.com/tef-irn/guides/comment-se-preparer-au-tef-irn) en détaille la méthode par niveau.'),
    updated_at = now()
WHERE slug = 'naturalisation-francaise-guide-complet'
  AND content LIKE '%aide à structurer cette préparation, qu''elle dure une semaine ou plusieurs mois.%'
  AND content NOT LIKE '%comment-se-preparer-au-tef-irn%';

UPDATE guides
SET content =
    replace(replace(replace(replace(content,
    '- [Structures d''argumentation (B2)](/tef-irn/guides/structures-argumentation-gram-b2-guide-parcours)',
    '- [Structures d''argumentation (B2)](/tef-irn/guides/structures-argumentation-gram-b2-guide-parcours)

À l''examen, la grammaire se travaille surtout pour l''expression écrite et l''expression orale. Pour voir comment ces notions s''appliquent aux épreuves, consulte le [guide complet Expression Écrite & Compréhension](https://llamakusi.com/tef-irn/guides/expression-ecrite-comprehension-tef-irn-guide-complet).'),
    '- [Nuances temporelles (B2)](/tef-irn/guides/nuances-temporelles-conj-b2-guide-parcours)',
    '- [Nuances temporelles (B2)](/tef-irn/guides/nuances-temporelles-conj-b2-guide-parcours)

Cette compétence sert d''abord à l''oral, quand il faut raconter une expérience ou formuler une hypothèse sans temps de préparation. Le [guide complet Expression Orale](https://llamakusi.com/tef-irn/guides/expression-orale-tef-irn-guide-complet) montre comment elle intervient dans les deux sections.'),
    '- [Textes clairs et argumentation (B2)](/tef-irn/guides/textes-clairs-argumentation-syn-b2-guide-parcours)',
    '- [Textes clairs et argumentation (B2)](/tef-irn/guides/textes-clairs-argumentation-syn-b2-guide-parcours)

Si tu prépares le TEF IRN dans son ensemble, [Comment se préparer au TEF IRN en 2026](https://llamakusi.com/tef-irn/guides/comment-se-preparer-au-tef-irn) explique par où commencer selon ton niveau et ton échéance.'),
    '- [Débat, société, monde (B2)](/tef-irn/guides/debat-societe-monde-voc-b2-guide-parcours)',
    '- [Débat, société, monde (B2)](/tef-irn/guides/debat-societe-monde-voc-b2-guide-parcours)

Pour retenir ce vocabulaire dans la durée, il faut surtout organiser ses révisions. Le [guide complet Méthode de Révision](https://llamakusi.com/tef-irn/guides/methode-revision-tef-irn-guide-complet) t''aide à planifier cette mémorisation.'),
    updated_at = now()
WHERE slug = 'parcours-guides-aide-tef-irn'
  AND content NOT LIKE '%comment-se-preparer-au-tef-irn%'
  AND content LIKE '%- [Débat, société, monde (B2)](/tef-irn/guides/debat-societe-monde-voc-b2-guide-parcours)%';
