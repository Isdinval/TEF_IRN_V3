-- SEO (plan indexation GSC, P1) : liens entrants vers le guide
-- resultats-attestation-recours-examen-civique depuis deux guides civiques
-- voisins, sur une phrase existante (aucune phrase ajoutée).
-- Idempotent : ne touche que les guides qui contiennent encore le texte d'origine.
-- Met aussi updated_at à jour (lastModified du sitemap, modifiedTime de l'article).

UPDATE guides
SET content = replace(
      content,
      'Un candidat qui attend un recours ou repasse',
      'Un candidat qui attend [un recours](https://llamakusi.com/examen-civique/guides/resultats-attestation-recours-examen-civique) ou repasse'
    ),
    updated_at = now()
WHERE slug = 'peremption-pieces-dossier-attestation-examen-civique'
  AND content LIKE '%Un candidat qui attend un recours ou repasse%';

UPDATE guides
SET content = replace(
      content,
      'Demandez le délai de résultats exact',
      'Demandez le [délai de résultats](https://llamakusi.com/examen-civique/guides/resultats-attestation-recours-examen-civique) exact'
    ),
    updated_at = now()
WHERE slug = 'cci-vs-fei-centre-examen-civique'
  AND content LIKE '%Demandez le délai de résultats exact%';
