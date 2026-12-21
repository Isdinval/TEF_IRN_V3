# Analyse de gap SEO hebdomadaire — LlamaKusi
**Semaine du 20 décembre 2026** — fenêtre GSC : 20/11–17/12/2026 (`max(date)` = 17/12, GSC via PostHog, search_type = web), comparée à 23/10–19/11/2026.

⚠️ **Mode faible volume : INACTIF** (1341 impressions sur 28 jours, seuil 500). Granularité requête : **238 couples requête × page** (107 requêtes textuelles distinctes) → type A **analysable**, nouvelle meilleure granularité observée (212 couples / 90 requêtes la semaine dernière).

## 🟢 Alerte de la semaine dernière résolue

Rappel (rapport du 13/12) : le guide `comment-se-preparer-au-tef-irn` (publié le 09/12 malgré le gel des créations) semblait quasi dupliquer `methode-revision-tef-irn-guide-complet` (titres presque identiques dans la fiche de suivi). Vérification cette semaine (WebFetch des deux pages live + recoupement Supabase) : les titres et H1 sont désormais clairement différenciés —
- `comment-se-preparer-au-tef-irn` : « TEF IRN : quel niveau viser (A2, B1, B2) et comment s'y préparer » (angle : quel niveau CECRL viser selon la démarche administrative)
- `methode-revision-tef-irn-guide-complet` : « Comment se préparer au TEF IRN en 2026 : méthode complète en 4 étapes » (angle : méthode de révision en 4 étapes)

Le risque de cannibalisation par contenu dupliqué est levé. Rappel : le gel des créations reste en vigueur (voir résumé exécutif) — cette tâche n'a pas recommandé ce guide et ne recommandera aucune nouvelle création tant que le seuil n'est pas durablement atteint.

## Résumé exécutif

28 jours (20/11–17/12) vs 28 jours précédents (23/10–19/11) : **1341 impressions** (vs 914, +46,7 %), **31 clics** (vs 24, +29,2 %), CTR global 2,31 % (vs 2,63 %). Position pondérée **16,65** (vs 6,41 sur la période précédente ; 16,98 la semaine dernière — stable à légère amélioration), dégradation toujours concentrée sur un petit nombre de pages mal positionnées, pas une perte de rang généralisée (voir types A/B/C/D ci-dessous). **82 pages avec impressions** — **3e semaine de hausse consécutive** (72→80→82), mais toujours loin du pic historique Search Console de **101** (semaine du 21/09) — méthode non strictement comparable, cf. `methodologie-seo.md`. **Point d'attention indexation** (constat Search Console d'Olivier, **20/11/2026**) : relevé vieux de **30 jours exactement** aujourd'hui — **probablement périmé, à rafraîchir en priorité** : 68 pages indexées, 270 non indexées (dont 188 « explorées, actuellement non indexées »).

**2 inscrits** reliés à des guides sur 30 jours (insight `ybg922Cr` : 1 pour `expression-orale-tef-irn-guide-complet`, 1 pour `reussir-expression-orale-section-a`), stable vs 2 la semaine dernière — sous le seuil de 20, aucune tendance à tirer.

Opportunités : **type A analysable**, 5 pages en position très dégradée (>20, +1 nouvelle : `peremption-pieces-dossier-attestation-examen-civique`), **4 type B** (+1 : `examen-blanc-tef-irn-en-ligne` bascule depuis C), **5 type C** (composition renouvelée : `que-faire-si-je-rate-tef-irn` entre, `examen-blanc-tef-irn-en-ligne` sort), **91 type D** sur 137 guides SEO publiés non-parcours (stable), **aucun gap théorique nouveau** (type E, gel sur les créations maintenu).

Sources : GSC via PostHog (`search_analytics_by_page`, `search_analytics_by_query_page`), PostHog insight `ybg922Cr` (lecture seule, rejoué par SQL), Supabase `guides` (137 guides SEO publiés non-parcours éligibles au comptage B/C/D), 3 recherches web (sur 5 autorisées), 2 WebFetch (vérification de titres).

## Impact des guides livrés

Aucun guide publié dans la fenêtre 28–56 jours (23/10–19/11). Suivi des actions de `seo_actions_journal.md` et du guide dont l'alerte doublon est résolue :

| Guide / action | Impr. | Clics | Position | Évolution vs semaine dernière | Verdict |
|---|---|---|---|---|---|
| `comment-se-preparer-au-tef-irn` (alerte doublon résolue cette semaine ; publié 09/12, mesure due 06/01) | 10 | 1 | 6,6 | Impr. 4→10, 1er clic enregistré | trop récent — mais plus de risque de cannibalisation |
| `salarie-employeur-examen-civique` (title/meta 20/11) | 327 | 11 | 4,8 | Impr. 326→327, clics 9→11, CTR 2,76 %→3,36 % | visible, amélioration continue |
| `tef-irn-delai-reception-resultats` (réindexé 20/11) | 136 | 4 | 6,9 | Forte hausse (89→136) | visible, en nette progression |
| `resultats-attestation-recours-examen-civique` (réindexé 20/11 ; liens 09/12, mesure due 30/12) | 25 | 0 | 55,0 | Stable (25→25), position inchangée | faible — bilan formel toujours le 30/12 |
| `nombre-questions-officielles-examen-civique` (réindexé 20/11) | 15 | 1 | 14,6 | Impr. 14→15, 1er clic enregistré, mais position qui se dégrade (11,5→14,6) | faible, sous le seuil |
| `repasser-examen-civique-delai-attente` (réindexé 20/11) | 14 | 0 | 10,9 | Stable | faible, sous le seuil |
| `naturalisation-2026-tef-irn-b2-examen-civique` (réindexé 20/11) | 5 | 0 | 20,0 | Stable | stagnant |
| Correctifs FAQ HTML + robots.txt (déployés 09/12, mesure due 30/12) | — | — | — | Trop tôt | à mesurer le 30/12 |
| `certificat-medical-dispense-examen-civique` | 0 | 0 | — | Toujours 0 (5e fenêtre consécutive) | invisible, vérification d'indexation toujours en attente |

## Demande réelle non couverte — priorité haute (type A)

238 couples requête × page (107 requêtes textuelles distinctes). Clusters significatifs :

| Cluster de requêtes | Page qui ressort | Impr. cumulées | Position |
|---|---|---|---|
| **formation civique ofii 4 jours en ligne / ofii examen civique / ofii formation / test civique ofii…** (persistant, 4e semaine) | `formation-civique-ofii-vs-examen-civique` | ~45 | 60–86 |
| qui est dispensé de l'examen civique / dispense examen civique / examen civique dispense | `dispenses-examen-civique-guide-complet` | ~17 | 75–91 |
| attestation examen civique / attestation civique / attestation de réussite | `resultats-attestation-recours-examen-civique` | ~13 | 75–89 |
| livre/livret examen civique 2026 / livret civique naturalisation | `livret-du-citoyen-examen-civique` | ~12 | 65–71 |
| préparation tef / participation orale / tef expression orale / exercice oral | `reussir-expression-orale-section-b` | ~17 | 3,6–59 (très hétérogène) |
| llamakusi.com (marque) | 22 pages différentes | 67 | 24,4 |

**Cluster « formation civique OFII » confirmé par recherche web.** Deux concurrents ont une page dédiée à l'angle exact : « Formation civique OFII 2026 — Programme des 4 jours et examen final » (demarchesetrangers.fr) et prepacivique.fr/formation-civique-ofii. Le bon guide LlamaKusi pour cet angle (`formation-civique-ofii-programme`) existe déjà, mais c'est `formation-civique-ofii-vs-examen-civique` qui capte la quasi-totalité du volume à des positions très mauvaises — confirme que le problème est bien une cannibalisation interne, pas un manque de contenu. **4e semaine consécutive sans l'action de maillage/retitrage recommandée.**

**Nouveau signal : `peremption-pieces-dossier-attestation-examen-civique` franchit le seuil de 20 impressions (21 impr.) à une position très dégradée (23,9).** Recherche web sur l'intention générale (durée de validité des pièces de dossier) : résultats dominés par des sources officielles génériques (service-public.gouv.fr « Durée de conservation des papiers », justice.fr), pas de concurrent spécifique à l'examen civique. Hypothèse qualitative : la page capte une intention plus large que sa niche — maillage interne depuis les guides dossier/attestation plutôt qu'un nouveau contenu.

**Cluster « prix examen civique »** (`prix-examen-civique-comment-ne-pas-repayer`, type D, 0 impression) : recherche web confirme une concurrence structurelle très forte, avec des titres quasi identiques chez 2 concurrents (prepacivique.fr, testciviquefrance.fr/integrationfrance.fr — « Prix du test civique 2026 : 90 € »). Pas de gap de contenu identifié, difficulté de positionnement élevée — aucune action au-delà du maillage existant.

## Guides existants à optimiser (types B, C, D)

**Type B — position strictement entre 8 et 20, ≥ 20 impressions** (4 guides, +1) :

| Guide | Impr. | Clics | Position | Évolution | Action |
|---|---|---|---|---|---|
| `reussir-expression-orale-section-b` | 106 | 0 | 14,6 | Forte hausse continue (68→106, +56 %), position stable | Enrichir avec une section pratique/exercices (recommandation maintenue 4e semaine, non réalisée) |
| `cout-tef-irn-centre-examen` | 62 | 0 | 8,5 | Impr. stable (65→62), position proche du seuil 8 | Title/meta « prix TEF IRN 2026 » (recommandation maintenue) |
| `comment-se-deroule-examen-tef-irn` | 25 | 0 | 8,9 | Confirmé sur 2 fenêtres (20→25) | Enrichir angle « matériel autorisé / jour J » (piste déjà identifiée) |
| `examen-blanc-tef-irn-en-ligne` **(nouveau dans B)** | 21 | 3 | 8,6 | Bascule depuis C (pos. 7,8→8,6), mais CTR excellent (14,3 %, en hausse) | À surveiller — pas d'action, reste le meilleur convertisseur du site |

**Type C — position ≤ 8, ≥ 20 impressions, CTR faible** (5 guides, composition renouvelée) :

| Guide | Impr. | Clics | Position | CTR | Évolution | Action |
|---|---|---|---|---|---|---|
| `salarie-employeur-examen-civique` | 327 | 11 | 4,8 | 3,4 % | Amélioration continue | Pas de nouvelle action |
| `tef-irn-delai-reception-resultats` | 136 | 4 | 6,9 | 2,9 % | Forte hausse d'impressions, CTR toujours bas | Title/meta à envisager (recommandation maintenue) |
| `tef-irn-validite-attestation-duree` | 38 | 0 | 5,7 | 0,0 % | **CTR nul depuis 3 fenêtres consécutives malgré une bonne position** | Title/meta prioritaire — ne se résout pas seul |
| `que-faire-si-je-rate-tef-irn` **(nouveau)** | 25 | 1 | 3,6 | 4,0 % | Nouveau signal (pas de donnée comparable) | À surveiller, rien d'urgent (CTR correct) |
| `reussir-expression-ecrite-section-b` | 24 | 1 | 5,3 | 4,2 % | Stable | — |

**Pages en position très dégradée (>20, hors B/C par définition — cf. `methodologie-seo.md`)** : `formation-civique-ofii-vs-examen-civique` (92 impr., pos. 60,6), `dispenses-examen-civique-guide-complet` (42 impr., pos. 61,0, **2 premiers clics enregistrés**), `livret-du-citoyen-examen-civique` (52 impr., pos. 48,1), `resultats-attestation-recours-examen-civique` (25 impr., pos. 55,0), `peremption-pieces-dossier-attestation-examen-civique` (21 impr., pos. 23,9, **nouveau**) — traitées en type A ci-dessus.

**Type D — 91 guides SEO non-parcours publiés sans impression sur 28 jours** (sur 137 guides éligibles, stable vs la semaine dernière). `certificat-medical-dispense-examen-civique` reste à 0 impression (5e fenêtre consécutive) — vérification d'indexation toujours en attente côté Olivier.

## Gaps théoriques — à surveiller (type E)

Aucun nouveau gap théorique cette semaine — les recherches web ont été concentrées sur l'investigation des signaux type A (OFII, péremption, prix). Rappel du gel (82 pages avec impressions, 3e semaine de hausse mais toujours loin du pic de 101) : pas de recommandation de création de guide.

## Actions recommandées

1. **Corriger la cannibalisation sur le cluster « formation civique OFII » — 4e semaine consécutive non réalisée, concurrence confirmée par recherche web cette semaine.** Renforcer le maillage interne et retravailler le title/H1 de `formation-civique-ofii-vs-examen-civique` vers `formation-civique-ofii-programme`, qui porte déjà l'angle exact recherché.
2. **Enrichir `reussir-expression-orale-section-b`** (recommandation maintenue) : impressions en forte hausse continue (45→59→68→106) avec une position qui reste dégradée (type B) — une section pratique/exercices reste la piste la plus directe.
3. **Retravailler le title/meta de `tef-irn-validite-attestation-duree`** : CTR nul sur 3 fenêtres consécutives malgré une position correcte (5,7) — contrairement aux autres guides du type C, cette situation ne se résout pas spontanément.

Pas de nouvelle action sur `salarie-employeur-examen-civique` (amélioration continue sans intervention). Aucune création de nouveau guide recommandée cette semaine : le gel reste en vigueur.

---
*Méthode : GSC via PostHog (CTR = Σ clics / Σ impressions, position pondérée par les impressions, colonnes qualifiées par l'alias de table en HogQL — voir `methodologie-seo.md`). Aucun CTR ni tendance sous 20 impressions. Type D par jointure exacte slug Supabase (137 guides SEO publiés non-parcours) × pages GSC. Appréciations concurrentielles = estimations qualitatives (3 recherches web sur 5 autorisées). Lecture seule respectée : aucun insight, dashboard, alerte ou cohorte PostHog modifié ; aucune écriture en base.*
