-- SEO / GEO (étape 2) : nouveau guide « Comment se préparer au TEF IRN en 2026 ».
-- Satellite du cluster "Méthode de révision" (parent = pilier methode-revision-tef-irn-guide-complet).
-- Idempotent : n'insère que si le slug n'existe pas encore.
-- Faits officiels : service-public.gouv.fr (niveaux A2/B1, vérifié 10/02/2026), France Éducation
-- international (B2 naturalisation), Le Français des Affaires (format, seuils, validité).

INSERT INTO guides (
  slug, title, level, category, type, icon, description, content, reading_time,
  is_published, key_points, product, silo_role, parent_guide_id,
  mot_cle_principal, cta_doux_variant, cta_fort_variant, aide_variant
)
SELECT
  'comment-se-preparer-au-tef-irn',
  'Comment se Préparer au TEF IRN en 2026 : Méthode Complète par Niveau',
  'A2, B1, B2', 'methodologie', 'complet', 'Target',
  'Comment se préparer au TEF IRN en 2026 : niveau exigé, format des 4 épreuves, scores à viser, planning et ressources officielles gratuites pour A2, B1 et B2.',
  $guide$# Comment se Préparer au TEF IRN en 2026 : Méthode Complète pour Réussir le A2, B1 ou B2

Vous visez le TEF IRN sans savoir par où commencer. Pour bien vous préparer, fixez d'abord votre niveau cible, puis entraînez les 4 épreuves, la plus faible en priorité.

## Par où commencer pour préparer le TEF IRN ?

Commencez par identifier le niveau exigé par votre démarche : tout votre plan de préparation en dépend.

Depuis le **1er janvier 2026**, le niveau dépend du titre visé. Il faut le **niveau A2** pour une première carte de séjour pluriannuelle et le **niveau B1** pour une première carte de résident ([service-public.gouv.fr](https://www.service-public.gouv.fr/particuliers/vosdroits/F34501?lang=fr)). Pour la naturalisation, il faut désormais le **niveau B2** ([France Éducation international](https://www.france-education-international.fr/actualites/nouveautes-tcf-irn?langue=fr)). Ces seuils guident le choix de vos exercices. Le détail est expliqué dans le guide sur le [niveau B2 de naturalisation](https://llamakusi.com/tef-irn/guides/niveaux-francais-naturalisation-2026).

Un candidat à la naturalisation peut se dire : « Je dois viser le B2, le B1 ne suffit plus. »

> Avant de planifier, situez votre niveau réel avec le [test de niveau gratuit](https://llamakusi.com/tef-irn/guides/test-niveau-francais-gratuit-tef-irn) : l'écart entre votre niveau actuel et la cible décide de la durée de préparation.

## Que faut-il préparer exactement à l'examen du TEF IRN ?

Vous devez préparer 4 épreuves, passées le même jour : compréhension écrite, compréhension orale, expression écrite et expression orale.

Selon [Le Français des Affaires](https://www.lefrancaisdesaffaires.fr/candidat/test-evaluation-francais/tef-irn/presentation/), le format est le suivant :

| Épreuve | Format |
|---|---|
| Compréhension écrite | 20 questions à choix multiple, 30 minutes |
| Compréhension orale | 20 questions à choix multiple, 20 minutes |
| Expression écrite | 30 minutes : section A (message, 40 mots minimum), section B (motivations, 100 mots minimum) |
| Expression orale | 10 minutes : section A (téléphoner pour obtenir des informations), section B (aider un ami à prendre une décision) |

Pour connaître l'ordre des épreuves et les règles en salle, consultez le [déroulé du jour J](https://llamakusi.com/tef-irn/guides/comment-se-deroule-examen-tef-irn).

À l'oral, la section A commence par une phrase comme : « Bonjour, je vous appelle pour obtenir des informations sur… »

> Entraînez-vous avec les durées exactes de chaque épreuve : le chronomètre est une difficulté à part entière.

## Quel score faut-il viser selon votre démarche ?

Il faut atteindre deux seuils : un score global minimal et un score minimal sur l'épreuve la plus faible.

Le Français des Affaires publie ces seuils pour chaque démarche :

| Démarche | Niveau | Score global minimal | Score minimal épreuve la plus faible |
|---|---|---|---|
| Carte de séjour pluriannuelle | A2 | 200 | 167 |
| Carte de résident | B1 | 300 | 267 |
| Naturalisation | B2 | 400 | 367 |

Une seule épreuve faible peut donc bloquer un bon score global. Un candidat au B2 qui obtient un bon score global mais seulement 350 à l'oral n'atteint pas le seuil de 367.

> Confirmez les seuils auprès de votre centre d'examen lors de l'inscription : ils peuvent évoluer.

## Combien de temps faut-il pour se préparer au TEF IRN ?

Cela dépend de l'écart entre votre niveau actuel et le niveau visé, pas d'une durée unique.

Un candidat proche de son objectif peut suivre un planning court, comme le [Défi 7 Jours](https://llamakusi.com/tef-irn/guides/challenge-7-jours-tef-irn) ou le [planning de 30 jours](https://llamakusi.com/tef-irn/guides/comment-reviser-tef-irn-en-30-jours). Un candidat plus éloigné de la cible doit prévoir une préparation plus longue et plus régulière, organisée selon la [méthode de révision complète](https://llamakusi.com/tef-irn/guides/methode-revision-tef-irn-guide-complet). Pour un suivi complet et une correction détaillée de chaque passage, découvrez les [offres Premium LlamaKusi](/tef-irn/pricing).

Un candidat peut se dire : « J'ai le niveau B1 à l'écrit, mais je vise le B2 : je dois surtout travailler l'oral. »

> Fixez d'abord votre date d'examen, puis remontez le calendrier. Les [délais d'inscription](https://llamakusi.com/tef-irn/guides/inscription-tef-irn-delais) limitent souvent le temps disponible.

## Comment s'entraîner pour chacune des 4 épreuves ?

Entraînez chaque épreuve dans les conditions du jour J : chronomètre, consignes lues une seule fois, aucun retour en arrière.

En compréhension orale, travaillez sur des documents du quotidien, comme des messages vocaux ou des micros-trottoirs (voir la [méthode de compréhension orale](https://llamakusi.com/tef-irn/guides/methodologie-comprehension-orale)). En compréhension écrite, lisez des courriers administratifs courts et cherchez l'information demandée (voir la [méthode de compréhension écrite](https://llamakusi.com/tef-irn/guides/methodologie-comprehension-ecrite)). Pour l'écrit, rédigez les deux sections puis comparez votre texte à un modèle ([guide expression écrite et compréhension](https://llamakusi.com/tef-irn/guides/expression-ecrite-comprehension-tef-irn-guide-complet)). Pour l'oral, répétez les deux situations à voix haute ([guide expression orale](https://llamakusi.com/tef-irn/guides/expression-orale-tef-irn-guide-complet)).

La meilleure façon de progresser reste la pratique. Essayez le [Coach IA Oral](/tef-irn/oral), inclus dans votre abonnement, pour vous entraîner aux deux sections de l'oral.

Pour la compréhension orale, écoutez un message vocal court, puis notez qui appelle, pourquoi, et ce qu'on attend de vous.

> Enregistrez-vous à l'oral au moins une fois par semaine : se réécouter révèle des erreurs qu'on ne remarque pas en parlant.

## Quelles ressources officielles gratuites pouvez-vous utiliser ?

Commencez par les ressources du Français des Affaires, l'organisme qui conçoit le TEF.

Sa page de [présentation du TEF IRN](https://www.lefrancaisdesaffaires.fr/candidat/test-evaluation-francais/tef-irn/presentation/) détaille le format et les seuils. Sa page de [préparation au TEF](https://lefrancaisdesaffaires.fr/en/tests-diplomas/prepare-for-the-tef) (en anglais) propose des sujets d'exemple pour vous familiariser avec le format. Pour les niveaux exigés par chaque démarche, la fiche de [service-public.gouv.fr](https://www.service-public.gouv.fr/particuliers/vosdroits/F34501?lang=fr) fait référence.

Un candidat peut télécharger un sujet d'exemple, puis le traiter en temps limité.

> Notez vos résultats après chaque entraînement : cela révèle l'épreuve à renforcer en priorité.

## Quelles erreurs éviter pendant la préparation ?

Évitez de négliger l'épreuve la plus faible : les seuils la prennent en compte, pas seulement la moyenne.

Ne préparez pas non plus uniquement le TEF IRN. Pour une première carte de séjour pluriannuelle, une première carte de résident ou une naturalisation, l'**examen civique** est aussi obligatoire depuis 2026. Découvrez comment le préparer dans le [guide de l'examen civique](https://llamakusi.com/examen-civique/guides/comprendre-examen-civique-guide-complet). Enfin, évitez de réviser sans chronomètre : l'examen se joue aussi sur le temps.

Un candidat qui s'entraîne seulement à l'écrit risque d'arriver à l'oral sans avoir parlé une seule fois en conditions réelles.

> Dès la première semaine, consacrez au moins une séance à votre épreuve la plus faible.

## Comment LlamaKusi vous aide

Comment s'entraîner efficacement sans y passer des heures chaque jour ? LlamaKusi évalue votre niveau sur chaque compétence, puis adapte vos parcours à vos points faibles. Le Coach IA Oral et la correction de l'expression écrite vous donnent un retour immédiat sur vos productions. Les abonnements Premium prolongent cet accompagnement jusqu'à votre date d'examen.

## FAQ

**Peut-on se préparer au TEF IRN gratuitement ?**
En partie. Le Français des Affaires publie le format de l'examen, et le test de niveau gratuit de LlamaKusi situe votre niveau de départ.

**Faut-il choisir le TEF IRN ou le TCF IRN ?**
Les deux tests sont acceptés pour ces démarches. Le [comparatif TEF IRN et TCF IRN](https://llamakusi.com/tef-irn/guides/tef-irn-vs-tcf-irn) vous aide à choisir selon votre profil.

**Les 4 épreuves doivent-elles être passées le même jour ?**
Oui. Selon le Français des Affaires, toutes les épreuves doivent être passées le même jour pour que l'attestation soit reconnue.

**Combien de temps l'attestation du TEF IRN est-elle valable ?**
Elle est valable 2 ans à compter de sa date d'émission, selon le Français des Affaires.
$guide$,
  8,
  true,
  ARRAY['Identifier le niveau exigé par votre démarche en 2026 : A2, B1 ou B2', 'Éviter qu''une seule épreuve faible bloque votre score au TEF IRN', 'Préparer les 4 épreuves en conditions réelles avec des ressources officielles'],
  'tef-irn', 'satellite',
  (SELECT id FROM guides WHERE slug = 'methode-revision-tef-irn-guide-complet' AND product = 'tef-irn'),
  'comment se préparer au TEF IRN', '3', '1', '1'
WHERE NOT EXISTS (SELECT 1 FROM guides WHERE slug = 'comment-se-preparer-au-tef-irn');
