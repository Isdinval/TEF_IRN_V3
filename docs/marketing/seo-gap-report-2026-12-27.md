# Analyse de gap SEO hebdomadaire — LlamaKusi
**Semaine du 27 décembre 2026** — fenêtre GSC : 27/11–24/12/2026 (`max(date)` = 24/12, GSC via PostHog, search_type = web), comparée à 30/10–26/11/2026.

⚠️ **Mode faible volume : INACTIF** (1362 impressions sur 28 jours, seuil 500). Granularité requête : **137 couples requête × page** (110 requêtes textuelles distinctes) → type A **analysable**, mais granularité en retrait vs la semaine dernière (238 couples / 107 requêtes) — Google anonymise davantage cette fenêtre.

## 🟡 Événement de la semaine : mise à jour de contenu groupée sur 125 guides

Détecté par cette tâche (pas signalé en amont dans le prompt) : 125 des 137 guides éligibles au comptage ont un `updated_at` Supabase entre le 2026-12-22 15:50 et le 2026-12-23 10:12 — une mise à jour de contenu quasi générale, cohérente avec le chantier de scoring SEO documenté dans le projet (grille de notation sur 154 guides, cadrage du 22/12). Ligne ajoutée à `seo_actions_journal.md` (mesure prévue à partir du 2027-01-20, 28 jours après déploiement).

Signal indirect déjà visible cette semaine : **pages avec impressions en forte hausse (82→97, +15)**, la 4e semaine de hausse consécutive et le point le plus proche du pic historique de 101 (21/09) depuis le début de la baisse de cet automne. La fenêtre se termine seulement 1 à 2 jours après le déploiement : trop tôt pour en isoler l'effet causal avec certitude (le pic de 101 n'est lui-même qu'un repère qualitatif, cf. `methodologie-seo.md`) — à confirmer la semaine prochaine. Le gel des créations de nouveaux guides reste néanmoins strictement en vigueur (voir résumé exécutif) : le seuil de 101 n'est pas encore durablement dépassé.

## Résumé exécutif

28 jours (27/11–24/12) vs 28 jours précédents (30/10–26/11) : **1362 impressions** (vs 913, +49,2 %), **29 clics** (vs 21, +38,1 %), CTR global 2,13 % (vs 2,30 %). Position pondérée **16,22** (vs 9,62 sur la période précédente ; 16,65 la semaine dernière — légère amélioration), toujours concentrée sur un petit nombre de pages mal positionnées, pas une perte de rang généralisée (voir types A/B/C/D ci-dessous). **97 pages avec impressions** — **4e semaine de hausse consécutive** (72→80→82→97), au plus proche du pic historique Search Console de **101** (semaine du 21/09) depuis le début de la baisse — méthode non strictement comparable, cf. `methodologie-seo.md`. **Point d'attention indexation** (constat Search Console d'Olivier, relevé du **18/12/2026**, soit 9 jours) : 105 pages indexées, 242 non indexées (dont 166 « explorées, actuellement non indexées »).

**1 inscrit** relié à un guide sur 30 jours (insight `ybg922Cr` : `examen-blanc-tef-irn-en-ligne`), en léger retrait vs 2 la semaine dernière — sous le seuil de 20, aucune tendance à tirer.

Opportunités : **type A analysable**, 5 pages en position très dégradée (>20, composition renouvelée : `formation-civique-ofii-programme` entre, `resultats-attestation-recours-examen-civique` sort — repli sous le seuil), **3 type B** (-1 : `comment-se-deroule-examen-tef-irn` sort, repli sous le seuil), **5 type C** (composition stable), **78 type D sur 137 guides SEO publiés non-parcours** (forte baisse vs 91 la semaine dernière — +13 guides sortis du type D), **aucun gap théorique nouveau** (type E, gel sur les créations maintenu, 0 recherche web ce run faute de nouveau signal le justifiant).

Sources : GSC via PostHog (`search_analytics_by_page`, `search_analytics_by_query_page`), PostHog insight `ybg922Cr` (lecture seule, rejoué par SQL), Supabase `guides` (137 guides SEO publiés non-parcours éligibles au comptage B/C/D, requête `updated_at` pour détecter l'action de la semaine), 1 vérification WebFetch (`robots.txt` + tentative FAQ), 0 recherche web (aucun nouveau signal ne le justifiait). `sitemap_contents` retenté comme prévu (succès, voir `methodologie-seo.md`).

## Impact des guides livrés

Aucun guide publié dans la fenêtre 28–56 jours (30/10–26/11). Suivi des actions de `seo_actions_journal.md` :

| Guide / action | Impr. | Clics | Position | Évolution vs semaine dernière | Verdict |
|---|---|---|---|---|---|
| **Mise à jour groupée de 125 guides (22–23/12, nouveau)** | — | — | — | Trop récent (1-2 j post-déploiement) | à mesurer le 2027-01-20 |
| `salarie-employeur-examen-civique` (title/meta 20/11) | 319 | 10 | 4,5 | Léger retrait (327→319 impr., 11→10 clics) | visible, toujours en net progrès vs baseline pré-changement |
| `tef-irn-delai-reception-resultats` (réindexé 20/11) | 148 | 4 | 7,1 | Poursuite de la hausse (136→148) | visible, en progression continue |
| `comment-se-preparer-au-tef-irn` (alerte doublon résolue 20/12 ; publié 09/12, mesure due 06/01) | 15 | 1 | 7,7 | Impr. 10→15, CTR stable | trop récent, aucune conclusion |
| `resultats-attestation-recours-examen-civique` (réindexé 20/11 ; liens 09/12, mesure due 30/12) | 12 | 0 | 56,4 | **Repli sous le seuil de 20 (25→12)** | signal insuffisant cette semaine |
| `repasser-examen-civique-delai-attente` (réindexé 20/11) | 8 | 0 | 9,6 | Repli (14→8), sous le seuil | faible |
| `nombre-questions-officielles-examen-civique` (réindexé 20/11) | 7 | 0 | 21,9 | Repli (15→7) et position qui se dégrade | faible, sous le seuil |
| `naturalisation-2026-tef-irn-b2-examen-civique` (réindexé 20/11) | 2 | 0 | 16,5 | Repli (5→2) | stagnant |
| Correctifs FAQ HTML + robots.txt (déployés 09/12, mesure due 30/12) | — | — | — | **robots.txt confirmé en ligne ce jour (WebFetch)** ; FAQ en HTML non vérifiable automatiquement | à mesurer le 30/12 |
| `certificat-medical-dispense-examen-civique` | 0 | 0 | — | Toujours 0 (6e fenêtre consécutive) | invisible, vérification d'indexation toujours en attente |

## Demande réelle non couverte — priorité haute (type A)

137 couples requête × page (110 requêtes textuelles distinctes). Clusters significatifs (composition inchangée vs la semaine dernière, volumes en mouvement) :

| Cluster de requêtes | Page qui ressort | Impr. (page) | Position |
|---|---|---|---|
| **formation civique ofii 4 jours / ofii examen civique / ofii formation…** (persistant, 5e semaine) | `formation-civique-ofii-vs-examen-civique` | 65 (en baisse vs 92) | 59,8 |
| qui est dispensé de l'examen civique / dispense examen civique | `dispenses-examen-civique-guide-complet` | 64 (en hausse vs 42) | 51,9 (en amélioration vs 61,0) |
| attestation examen civique / attestation de réussite | `peremption-pieces-dossier-attestation-examen-civique` | 31 (en hausse vs 21) | 33,3 (en dégradation vs 23,9) |
| livre/livret examen civique 2026 | `livret-du-citoyen-examen-civique` | 40 (en baisse vs 52) | 52,0 |
| préparation tef / participation orale / tef expression orale | `reussir-expression-orale-section-b` | 106 (stable) | 13,9 (légère amélioration) |
| formation civique ofii 4 jours (le bon guide, **nouveau signal ≥20 impr.**) | `formation-civique-ofii-programme` | 24 | 53,5 |

**Cannibalisation OFII : le rapport de force commence à bouger.** `formation-civique-ofii-vs-examen-civique` recule nettement (92→65 impr.) pendant que `formation-civique-ofii-programme` — le guide qui porte l'angle exact recherché — franchit pour la première fois le seuil de 20 impressions (24 impr., pos. 53,5). Le problème de fond (une page à l'angle « VS » capte le volume qui devrait aller à la page informationnelle dédiée) reste entier, mais ce basculement de volume est le premier mouvement observé depuis l'identification du problème. **5e semaine consécutive sans l'action de maillage/retitrage recommandée** d'après `seo_actions_journal.md` — la fenêtre est peut-être en train de se refermer d'elle-même si la tendance se poursuit, à confirmer avant d'ajuster la recommandation.

`peremption-pieces-dossier-attestation-examen-civique` continue sa progression en impressions (21→31) mais sa position continue de se dégrader (23,9→33,3) — pas d'action nouvelle identifiée au-delà du maillage déjà évoqué (hypothèse d'intention trop large pour la niche, cf. `target_keywords.md`).

Pas de nouvelle recherche web ce run : aucun des clusters ci-dessus n'a changé de nature depuis les investigations des semaines précédentes (voir rapports du 2026-12-13 et 2026-12-20), et le budget a été conservé pour vérifier la fiabilité des correctifs déployés (robots.txt, FAQ) à la place.

## Guides existants à optimiser (types B, C, D)

**Type B — position strictement entre 8 et 20, ≥ 20 impressions** (3 guides, -1 vs la semaine dernière) :

| Guide | Impr. | Clics | Position | Évolution | Action |
|---|---|---|---|---|---|
| `reussir-expression-orale-section-b` | 106 | 0 | 13,9 | Impr. stable (106→106), position qui s'améliore (14,6→13,9) | Enrichir avec une section pratique/exercices (recommandation maintenue 5e semaine, non réalisée) |
| `cout-tef-irn-centre-examen` | 50 | 0 | 8,4 | Repli d'impressions (62→50), position proche du seuil 8 | Title/meta « prix TEF IRN 2026 » (recommandation maintenue) |
| `examen-blanc-tef-irn-en-ligne` | 22 | 2 | 8,2 | Impr. stable (21→22), CTR en repli (14,3 %→9,1 %) mais reste correct | À surveiller — pas d'action, reste un bon convertisseur |

**Sorti du type B cette semaine** : `comment-se-deroule-examen-tef-irn` (25→16 impr., repli sous le seuil de 20 — signal insuffisant, pas de conclusion).

**Type C — position ≤ 8, ≥ 20 impressions, CTR faible** (5 guides, composition stable) :

| Guide | Impr. | Clics | Position | CTR | Évolution | Action |
|---|---|---|---|---|---|---|
| `salarie-employeur-examen-civique` | 319 | 10 | 4,5 | 3,1 % | Léger retrait (327→319 impr., 11→10 clics) | Pas de nouvelle action — à surveiller si la baisse se confirme |
| `tef-irn-delai-reception-resultats` | 148 | 4 | 7,1 | 2,7 % | Poursuite de la hausse d'impressions, CTR toujours bas | Title/meta à envisager (recommandation maintenue) |
| `tef-irn-validite-attestation-duree` | 31 | 0 | 5,7 | 0,0 % | **CTR nul depuis 4 fenêtres consécutives malgré une bonne position** | Title/meta prioritaire — ne se résout toujours pas seul |
| `que-faire-si-je-rate-tef-irn` | 42 | 1 | 4,3 | 2,4 % | Forte hausse d'impressions (25→42), CTR en repli (4,0 %→2,4 %) | À surveiller — bonne position, CTR à ne pas laisser continuer de baisser |
| `reussir-expression-ecrite-section-b` | 26 | 1 | 5,3 | 3,8 % | Stable (24→26) | — |

**Pages en position très dégradée (>20, hors B/C par définition — cf. `methodologie-seo.md`)** : `formation-civique-ofii-vs-examen-civique` (65 impr., pos. 59,8), `dispenses-examen-civique-guide-complet` (64 impr., pos. 51,9, 2 clics), `peremption-pieces-dossier-attestation-examen-civique` (31 impr., pos. 33,3), `livret-du-citoyen-examen-civique` (40 impr., pos. 52,0), `formation-civique-ofii-programme` (24 impr., pos. 53,5, **nouveau au-dessus du seuil**) — traitées en type A ci-dessus. `resultats-attestation-recours-examen-civique` en est sorti (repli sous 20 impr.).

**Type D — 78 guides SEO non-parcours publiés sans impression sur 28 jours** (sur 137 guides éligibles — **forte baisse vs 91 la semaine dernière, +13 guides sortis du type D**). Cette amélioration coïncide avec la mise à jour de contenu groupée du 22–23/12 (voir encadré en tête de rapport) ; prématuré d'y voir un lien causal certain après seulement 1-2 jours de recul, mais le mouvement est notable et à suivre. `certificat-medical-dispense-examen-civique` reste à 0 impression (6e fenêtre consécutive) — vérification d'indexation toujours en attente côté Olivier.

## Gaps théoriques — à surveiller (type E)

Aucun nouveau gap théorique cette semaine. Aucune recherche web n'a été jugée nécessaire : tous les signaux de la semaine relèvent de guides déjà couverts (évolutions de volume/position), pas de nouvelle requête ni de nouvel angle non couvert. Rappel du gel (97 pages avec impressions, 4e semaine de hausse et plus proche du pic de 101 que jamais depuis cet automne, mais seuil pas encore durablement dépassé) : pas de recommandation de création de guide.

## Actions recommandées

1. **Retravailler le title/meta de `tef-irn-validite-attestation-duree`** : CTR nul sur 4 fenêtres consécutives malgré une position correcte (5,7) — la situation qui se résout le moins spontanément de tout le portefeuille de guides.
2. **Enrichir `reussir-expression-orale-section-b`** (recommandation maintenue, 5e semaine) : impressions stabilisées à un haut niveau (106) avec une position qui commence à s'améliorer (14,6→13,9) — une section pratique/exercices reste la piste la plus directe pour franchir le seuil de 8.
3. **Observer sans agir sur le cluster « formation civique OFII »** cette semaine : le volume commence à se déplacer de `formation-civique-ofii-vs-examen-civique` vers `formation-civique-ofii-programme` sans intervention — à confirmer sur 1-2 fenêtres avant de décider si le maillage/retitrage recommandé depuis le 29/11 reste nécessaire ou si la situation se résorbe d'elle-même.

Pas de nouvelle action sur `salarie-employeur-examen-civique` ni `que-faire-si-je-rate-tef-irn` : à surveiller simplement si leur repli de CTR respectif se poursuit. Aucune création de nouveau guide recommandée cette semaine : le gel reste en vigueur, même si l'écart au pic de référence (101) se réduit nettement.

---
*Méthode : GSC via PostHog (CTR = Σ clics / Σ impressions, position pondérée par les impressions, colonnes qualifiées par l'alias de table en HogQL — voir `methodologie-seo.md`). Aucun CTR ni tendance sous 20 impressions. Type D par jointure exacte slug Supabase (137 guides SEO publiés non-parcours) × pages GSC. Lecture seule respectée : aucun insight, dashboard, alerte ou cohorte PostHog modifié ; aucune écriture en base. `sitemap_contents` retenté comme prévu ce run (succès, résultat consigné dans `methodologie-seo.md`).*
