-- GEO / SEO : le guide « Méthode de révision TEF IRN » devient le pilier « Comment se préparer au TEF IRN ».
-- Avant : aucune réponse directe en tête, aucun format officiel, aucun lien vers une source officielle.
-- Après : réponse directe en 4 étapes, tableau du format officiel (source : Le Français des Affaires),
-- liens vers les guides par épreuve, 3 liens externes officiels, 2 questions FAQ ajoutées.
-- Le slug ne change pas (les liens entrants restent valides). Le reste du contenu est intact.
-- Idempotent : ne touche le guide que si la section ajoutée n'est pas déjà présente.

UPDATE public.guides
SET
  title = 'Comment se préparer au TEF IRN en 2026 : méthode complète en 4 étapes',
  description = 'Les 4 étapes pour préparer le TEF IRN (A2, B1, B2) : niveau cible, point faible, entraînement par épreuve, simulation chronométrée. Format officiel inclus.',
  content = replace(
    replace(
      content,
      E'# Méthode de Révision TEF IRN 2026 : Organiser sa Préparation Sans s''Épuiser',
      E'# Comment se préparer au TEF IRN en 2026 : méthode complète en 4 étapes'
    ),
    E'## Pourquoi la méthode compte plus que le nombre d''heures\n',
    E'## Comment se préparer au TEF IRN en 4 étapes ?\n\n'
    || E'Pour préparer le TEF IRN, fixez d''abord le niveau exigé par votre démarche, repérez votre épreuve la plus faible, entraînez-vous épreuve par épreuve dans le format officiel, puis terminez par une simulation chronométrée des 4 épreuves.\n\n'
    || E'1. **Fixer le niveau cible** : A2 pour la carte de séjour pluriannuelle, B1 pour la carte de résident, B2 pour la naturalisation.\n'
    || E'2. **Repérer l''épreuve la plus faible** : faites un test blanc par épreuve. Le niveau final dépend de la plus faible des quatre.\n'
    || E'3. **S''entraîner par épreuve** : compréhension orale et écrite en QCM chronométrés, expression écrite en rédigeant (message court puis argumentation), expression orale en situation (téléphoner, conseiller un ami).\n'
    || E'4. **Simuler le jour J** : enchaînez les 4 épreuves en conditions réelles, puis corrigez les erreurs qui reviennent.\n\n'
    || E'> Les 4 épreuves se passent le même jour : une simulation complète vous apprend aussi à gérer l''effort sur toute la session.\n\n'
    || E'## Quel est le format officiel du TEF IRN ?\n\n'
    || E'Le TEF IRN comprend 4 épreuves obligatoires, à passer le même jour. Voici leur format d''après la [présentation officielle du TEF IRN](https://www.lefrancaisdesaffaires.fr/candidat/test-evaluation-francais/tef-irn/presentation/) :\n\n'
    || E'| Épreuve | Format | Durée |\n|---|---|---|\n'
    || E'| Compréhension écrite | 20 QCM | 30 min |\n'
    || E'| Compréhension orale | 20 QCM | 20 min |\n'
    || E'| Expression écrite | Section A : message pour prendre des nouvelles (40 mots minimum, 10 min). Section B : exposer ses motivations pour convaincre (100 mots minimum, 20 min) | 30 min |\n'
    || E'| Expression orale | Section A : téléphoner pour obtenir une information (5 min). Section B : aider un ami à prendre une décision (5 min) | 10 min |\n\n'
    || E'Chaque épreuve est notée séparément. Pour atteindre un niveau, il faut le score requis sur trois épreuves et un score légèrement inférieur sur la plus faible : c''est pourquoi l''étape 2 (repérer la plus faible) est la plus rentable. Les seuils exacts sont dans la même [page officielle](https://www.lefrancaisdesaffaires.fr/candidat/test-evaluation-francais/tef-irn/presentation/), et la [préparation proposée par l''organisme](https://www.lefrancaisdesaffaires.fr/candidat/test-evaluation-francais/tef-irn/preparation/) complète ces repères. Pour interpréter un score, consultez la [grille officielle des niveaux](https://www.lefrancaisdesaffaires.fr/wp-content/uploads/2024/10/grille-interpretation-des-niveaux-tef-cecr.pdf).\n\n'
    || E'## Quels guides lire pour chaque épreuve ?\n\n'
    || E'- **Compréhension orale** : [méthodologie de la compréhension orale](https://llamakusi.com/tef-irn/guides/methodologie-comprehension-orale)\n'
    || E'- **Expression orale** : [guide complet de l''expression orale](https://llamakusi.com/tef-irn/guides/expression-orale-tef-irn-guide-complet) et [réussir la section A](https://llamakusi.com/tef-irn/guides/reussir-expression-orale-section-a)\n'
    || E'- **Expression écrite et compréhension écrite** : [guide complet écrit](https://llamakusi.com/tef-irn/guides/expression-ecrite-comprehension-tef-irn-guide-complet)\n'
    || E'- **Comprendre la notation** : [comment l''examinateur note le TEF IRN](https://llamakusi.com/tef-irn/guides/comment-examinateur-note-tef-irn)\n'
    || E'- **Niveau A2 (carte de séjour)** : [TEF IRN et carte de séjour A2](https://llamakusi.com/tef-irn/guides/tef-irn-carte-sejour-A2)\n'
    || E'- **Hésitation TEF ou TCF** : [comparatif TEF IRN vs TCF IRN](https://llamakusi.com/tef-irn/guides/tef-irn-vs-tcf-irn)\n\n'
    || E'## Pourquoi la méthode compte plus que le nombre d''heures\n'
  ) || E'\n**Quel est le format officiel du TEF IRN ?**\nQuatre épreuves le même jour : compréhension écrite (20 QCM, 30 min), compréhension orale (20 QCM, 20 min), expression écrite (2 sections, 30 min) et expression orale (2 sections, 10 min).\n\n**Par quelle épreuve commencer pour se préparer ?**\nPar celle où votre niveau est le plus faible : le niveau final dépend de la plus faible des quatre épreuves, donc c''est elle qui rapporte le plus.\n',
  updated_at = now()
WHERE slug = 'methode-revision-tef-irn-guide-complet'
  AND content NOT LIKE '%## Quel est le format officiel du TEF IRN ?%';
