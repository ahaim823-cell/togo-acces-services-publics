---
titre: Accès aux services publics au Togo
sous_titre: Documentation officielle du tableau de bord — thématique, indicateurs clés et choix techniques
programme: Programme Data Challenge · Togo Datalab — Déploiement sur les plateformes Open Data & Géodata
version: Version 2.0 · décembre 2026
---

# Fiche d'identité du tableau de bord

| Élément | Description |
|---|---|
| **Titre** | Accès aux services publics au Togo — Observer les écarts, cibler les territoires, rapprocher les services |
| **Thématique** | Administration territoriale (Défi 2) : population, électricité, eau, état civil et identité |
| **Distinction** | Premier prix du Data Challenge |
| **Auteur** | *[Nom et prénom du lauréat — à compléter]* · *[lien LinkedIn ou portfolio — à compléter]* |
| **Public visé** | Citoyens, élus et administrations locales, ministères sectoriels, partenaires techniques et financiers, chercheurs |
| **Échelle** | National, 6 régions, 39 préfectures, 116 unités communales, 597 cantons, 93 agences géolocalisées |
| **Période couverte** | Recensements 2010 et 2022 · électricité 2018–2021 · état civil 2014–2019 · identité 2014–2022 · agences relevées en décembre 2024 |
| **Technologie** | Python 3.14 · Streamlit · Plotly · deck.gl (WebGL) · pandas — 100 % open source, sans Power BI |
| **Contenu** | 8 vues, une carte 3D, des cartes interactives (choroplèthe à 4 indicateurs, carte des agences), un indice de besoin, un simulateur, une fiche pour chacune des 39 préfectures, 8 exports CSV |
| **Qualité** | 9 tests automatisés (totaux, cartes, services, Lorenz, rendu des 8 vues) — tous réussis |

---

# Conformité aux critères de déploiement du Togo Datalab

Le tableau ci-dessous relie chaque critère de qualité publié par le Togo Datalab à la façon dont le tableau de bord y répond.

| Critère du Datalab | Réponse du tableau de bord | Où le vérifier |
|---|---|---|
| **Maîtrise du sujet et des données** | 7 jeux de données ouverts croisés et reconstruits (hiérarchie 2022, correspondance 2010–2022). 28 KPIs définis avec leur formule. Les anomalies de 9 types sont signalées et traitées, jamais corrigées en silence. | Section 3 · vue « Méthode et qualité » |
| **Documentation obligatoire** | Le présent document : thématique (section 1), KPIs retenus (section 3), choix techniques (section 5), plus `README.md` pour l'installation. | Dossier `docs/` |
| **Technologies autorisées** | Python (Streamlit, Plotly, pandas, NumPy) et deck.gl, bibliothèque WebGL open source (licence MIT) chargée par le navigateur. Aucune dépendance propriétaire, pas de Power BI. | `requirements.txt` |
| **Expérience utilisateur** | Filtres globaux, parcours guidé de 2 minutes, carte 3D pivotable, fiches territoire, simulateur, info-bulles, 8 exports CSV. Chaque vue commence par 4 ou 5 chiffres clés et finit par un message à retenir (« Le signal »). | Toutes les vues |
| **Cohérence visuelle** | Charte thématique stricte : **bleu = eau (TdE)**, **ambre = électricité (CEET)**, **violet = état civil et identité**, bleu marine = population. Dégradés cartographiques de la même famille. Fond clair et lisible. | Section 6 · vue 08, « Charte graphique » |

---

# Résumé

Le Togo compte **8 095 498 habitants** en 2022, soit **+30,8 %** depuis 2010. Mais l'accès aux services publics de base reste très inégal d'un territoire à l'autre :

- **3,7 millions de personnes** (45,5 % de la population) vivent sans accès à l'électricité. Cette estimation applique les taux 2021 à la population 2022. Le taux d’accès va de **1,9 %** à Kpendjal-Ouest à **97 %** dans le Grand Lomé (Zio atteint 100 % après plafonnement d’un taux publié supérieur à 100 %).
- On compte **1,1 agence CEET ou TdE pour 100 000 habitants**. **5 préfectures n'en ont aucune** et **63 unités communales sur 116** n'ont aucun guichet.
- Les deux inégalités **ne se recouvrent presque pas** : la corrélation entre l'accès électrique et la densité d'agences n'est que de **0,06**. Agir sur l'une ne règle donc pas l'autre.
- La production de **cartes nationales d'identité a reculé de 32 %** entre 2019 et 2022. Les naissances enregistrées dans le délai légal de 45 jours ont baissé de **39 %** entre 2015 et 2019.

Le tableau de bord transforme ces constats en **outil d'aide à la décision**. Il permet de localiser les manques sur une carte (y compris en 3D), de les classer avec un **indice de besoin** réglable dont la robustesse est testée, et de chiffrer un objectif avec un **simulateur d'agences**. Selon cet indice, quatre préfectures sont prioritaires quelle que soit la pondération retenue : **Kpendjal-Ouest, Akébou, Kpélé et Danyi**.

---

# 1. La thématique

## 1.1 Contexte et enjeux

L'accès aux services publics conditionne la vie quotidienne : l'électricité pour étudier, conserver et produire, l'eau potable pour la santé, l'acte de naissance et la carte d'identité pour exister juridiquement, s'inscrire à l'école, voter ou ouvrir un compte. Au Togo, ces services se concentrent dans le Grand Lomé, qui regroupe **27 % de la population** sur une très petite part du territoire. Les préfectures rurales du nord et des Plateaux restent en retrait.

La décentralisation et l'aménagement du territoire demandent donc une **lecture fine et géolocalisée** : savoir *où* l'accès manque, *pour combien de personnes*, et *quel effort* il faudrait pour combler l'écart.

## 1.2 Questions auxquelles le tableau de bord répond

1. **Qui vit où ?** Comment la population se répartit-elle entre régions, préfectures, communes et cantons, et comment a-t-elle évolué depuis 2010 ?
2. **Où l'accès à l'électricité manque-t-il**, pour combien de personnes, et à quel rythme progresse-t-il ?
3. **Où se trouvent les agences CEET et TdE**, quels territoires en sont dépourvus, et comment l'offre se rapporte-t-elle à la population ?
4. **L'accès est-il équitablement réparti ?** On le mesure avec des courbes de Lorenz et des indices de Gini pondérés par la population.
5. **Comment évoluent l'état civil et la délivrance des pièces d'identité ?**
6. **Où agir en premier**, et combien d'agences faudrait-il créer pour atteindre un objectif donné ?

## 1.3 Valeur pour les publics du géoportail

| Public | Usage |
|---|---|
| **Citoyen** | Consulter la fiche de sa préfecture : population, électricité, agences, rang dans le pays. |
| **Élu, administration locale** | Comparer son territoire à sa région et au pays, et argumenter une demande d'équipement. |
| **Ministères, sociétés publiques (CEET, TdE)** | Repérer les zones blanches, simuler un plan d'implantation, suivre des indicateurs annuels. |
| **Partenaires, chercheurs** | Télécharger les tables calculées (CSV) et réutiliser une méthode documentée et reproductible. |

## 1.4 Lien avec la mission du géoportail

Le tableau de bord s'inscrit dans les trois objectifs de analyse.geoportail.gouv.tg :

- **Diffusion de données géospatiales ouvertes** : il croise sept jeux de données publics et les contours administratifs OCHA/HDX, et toutes ses tables sont exportables.
- **Transparence** : chaque chiffre est relié à sa source, et chaque hypothèse ou anomalie est affichée là où elle s'applique.
- **Appui à l'action publique** : l'indice de besoin, le simulateur et les recommandations portent chacun un indicateur de suivi.

---

# 2. Les données

## 2.1 Sources

| Thème | Fichier source | Contenu | Niveau géographique |
|---|---|---|---|
| Population 2022 | `observationdata-kwwolwb (1).csv` | Recensement général (RGPH-5) | Région → préfecture → commune → canton |
| Population 2010 | `observationdata-sapxctg.csv` | Recensement 2010 | 36 préfectures + commune de Lomé |
| Électricité | `observationdata-puncgpd.csv` | Taux d'accès et abonnés BT, 2018–2021 | Préfecture ou groupe de préfectures |
| Agences CEET | `file-agences-ceet-23-12-2024-11-06-42.csv` | 34 agences géolocalisées | Point (latitude, longitude) |
| Agences TdE | `file-agences-togolaise-des-eaux-tde-19-12-2024-17-48-23.csv` | 59 agences géolocalisées | Point (latitude, longitude) |
| État civil | `observationdata-vrsicxf.csv` | 11 indicateurs, 2014–2019, par sexe | National |
| Pièces d'identité | `observationdata-fsemhj.csv` | CNI, passeports, cartes professionnelles, 2014–2022 | National |
| Contours | OCHA/HDX Togo COD-AB (2020) | 39 préfectures harmonisées au RGPH 2022 | Polygones · licence CC BY-IGO |

## 2.2 Traitements

La chaîne de traitement est entièrement scriptée et reproductible (`python scripts/run_all.py`) :

1. **Reconstruction hiérarchique du recensement 2022.** La liste à plat devient l'arbre région → préfecture → commune → canton. Contrôles réussis : somme des communes = préfecture, somme des préfectures = région, total national = **8 095 498**.
2. **Correspondance 2010 → 2022 par unités comparables.** Le découpage a changé (36 préfectures en 2010, 39 en 2022). Trois regroupements rendent les comparaisons valides : *Grand Lomé* (Lomé et Golfe en 2010 ; Golfe et Agoé-Nyivé en 2022), *Kpendjal et Kpendjal-Ouest*, *Oti et Oti-Sud*. Le total 2010 retrouve exactement **6 191 155** habitants.
3. **Rattachement des taux d'électricité.** Les taux sont publiés pour des groupes de préfectures (12 préfectures partagent leur taux avec une voisine). Ils sont rattachés aux 39 préfectures, et le partage est signalé dans chaque fiche.
4. **Géocodage des agences.** Les 93 agences sont rattachées aux préfectures et communes par normalisation des noms (accents, tirets, casse). Leurs coordonnées sont extraites de la géométrie WKT.
5. **Harmonisation cartographique.** « Lomé Commune » est fusionnée dans Golfe et « Plaine du Mô » dans Mô, pour obtenir exactement les 39 clés du recensement. Ce contrôle est automatisé.
6. **Détection des anomalies.** Une valeur est marquée aberrante si elle est nulle ou si elle s'écarte de plus d'un facteur 8 de la médiane de sa série.

## 2.3 Qualité des données : problèmes repérés et traitements

| Jeu de données | Problème repéré | Traitement retenu |
|---|---|---|
| Population 2022 | Libellé « TOTOAL AVE » ; Amou 2 et Est-Mono 1 en double | Corrigés (Avé, Amou 3, Est-Mono 3) |
| Population 2022 | Danyi 1 et Danyi 2 fusionnées : 116 unités communales pour 117 communes officielles | Signalé ; aucune ventilation inventée |
| Croissance 2010–2022 | Wawa +0,3 %, Agou +1,1 % ; Zio +68 %, Cinkassé +64 % | Marquées « atypiques » (< 10 % ou > 55 %) : changement de limites probable |
| Électricité | Taux > 100 % : Zio 2021 (106,8 %), Agoé-Nyivé 2019 (106,5 %) | Plafonnés à 100 % dans tous les calculs |
| Électricité | Taux publiés par groupes de préfectures | Partage signalé dans la fiche territoire |
| Agences | 15 statuts inconnus, 4 agences en construction ou inachevées | Statuts inconnus conservés ; chantiers exclus des ratios |
| État civil | Zéros isolés (2016, 2018, 2019), 438 210 mort-nés en 2015, libellé dupliqué | Marqués d'une croix rouge, exclus des conclusions |
| Identité | CNI et cartes professionnelles absentes en 2021 | Aucune valeur imputée |
| État civil, identité | Séries uniquement nationales | Ventilation au prorata de la population, présentée comme un **modèle** et jamais comme une observation |

**Principe directeur :** une anomalie est *montrée et expliquée*, jamais corrigée en silence.

---

# 3. Les indicateurs clés (KPIs) retenus

## 3.1 Pourquoi ces indicateurs

Les KPIs ont été choisis selon quatre règles :

1. **Pertinence pour la décision** : chaque KPI répond à l'une des six questions de la section 1.2 et peut devenir un indicateur de suivi.
2. **Rapport à la population** : un nombre brut (agences, personnes sans accès) est toujours accompagné d'un ratio par habitant, pour comparer des territoires de tailles très différentes (la plus grande commune compte 35 fois plus d'habitants que la plus petite).
3. **Mesure de l'équité** : au-delà des moyennes, le Gini et la courbe de Lorenz disent si l'accès est concentré.
4. **Honnêteté statistique** : un KPI n'est calculé qu'au niveau où la donnée existe. Les séries nationales ne sont jamais présentées comme locales.

## 3.2 Catalogue des KPIs

Valeurs nationales calculées sur le périmètre complet, avec les agences en service ou au statut non renseigné.

### A. Population et territoire

| # | KPI | Définition et formule | Valeur nationale | Lecture |
|---|---|---|---|---|
| A1 | **Population 2022** | Somme des populations recensées du périmètre | 8 095 498 | Socle de tous les ratios |
| A2 | **Part du Grand Lomé** | Population (Golfe + Agoé-Nyivé) / population totale | 27,0 % | Mesure la concentration urbaine |
| A3 | **Concentration des 5 premières préfectures** | Population des 5 plus peuplées / total | 41,8 % | Une répartition égale des guichets par préfecture serait injuste |
| A4 | **Écart de taille communale** | Population de la plus grande commune / population de la plus petite | × 35,4 | Justifie le raisonnement par habitant |
| A5 | **Croissance 2010–2022** | (Pop 2022 / Pop 2010 − 1) × 100, par unité comparable | +30,8 % | Seuils « atypiques » : < 10 % ou > 55 % |
| A6 | **Croissance annuelle moyenne** | (Pop 2022 / Pop 2010)^(1/12) − 1 | 2,26 %/an | Sert à la projection tendancielle jusqu'en 2040 |

### B. Électricité (couleur ambre)

| # | KPI | Définition et formule | Valeur nationale | Lecture |
|---|---|---|---|---|
| B1 | **Taux d'accès à l'électricité** | Taux publié par préfecture, plafonné à 100 % | 57,8 % (2021) ; 45,1 % (2018) | Années 2018 à 2021 au choix |
| B2 | **Personnes sans électricité (estimation)** | Σ Pop 2022 × (1 − taux / 100) | 3,68 M (45,5 %) | Ordre de grandeur, pas un comptage |
| B3 | **Population en zone très peu électrifiée** | Part de la population vivant dans une préfecture à moins de 25 % d'accès | 27,7 % (18 préfectures) | Mesure l'ampleur du retard |
| B4 | **Rythme de progression** | Pente de la régression linéaire 2018–2021 (points par an) | National : +4,1 pts/an | Distingue rattrapage et stagnation |
| B5 | **Année d'atteinte de 95 %** | 2021 + (95 − taux 2021) / pente, si la pente dépasse 0,2 point par an | Variable | « Jamais au rythme actuel » si la progression est trop lente |

### C. Agences de service public, eau (TdE, bleu) et électricité (CEET, ambre)

| # | KPI | Définition et formule | Valeur nationale | Lecture |
|---|---|---|---|---|
| C1 | **Nombre d'agences** | Agences TdE et CEET selon les filtres d'opérateur et de statut | 89 (55 TdE, 34 CEET) | Exclut par défaut les 4 chantiers |
| C2 | **Densité d'agences** | Agences / population × 100 000 | 1,10 pour 100 000 hab. | KPI central de proximité |
| C3 | **Habitants par agence** | Population / nombre d'agences | Médiane : 87 900 | Charge théorique d'un guichet |
| C4 | **Couverture communale** | Unités communales ayant au moins une agence / total × 100 | 53 sur 116 (45,7 %) | Mesure la présence territoriale |
| C5 | **Préfectures sans agence** | Nombre de préfectures où le total vaut 0 | 5 | Kpendjal-Ouest, Kpélé, Danyi, Akébou, Bas-Mono |
| C6 | **Communes desservies par les deux opérateurs** | Communes ayant une agence TdE **et** une agence CEET | 25 | Potentiel de guichet mutualisé |

### D. Équité de l'accès

| # | KPI | Définition et formule | Valeur nationale | Lecture |
|---|---|---|---|---|
| D1 | **Gini des agences** | 1 − 2 ∫ L(p) dp, où L est la courbe de Lorenz des agences, préfectures triées par agences par habitant et pondérées par la population | 0,33 | 0 = égalité parfaite, 1 = concentration totale |
| D2 | **Gini de l'accès électrique** | Même calcul sur les personnes ayant accès (Pop × taux) | 0,37 (2021) | Concentration des personnes raccordées |
| D3 | **Écart entre préfectures extrêmes** | Taux maximal / taux minimal | × 54 (2021) | Lecture immédiate de l'inégalité |
| D4 | **Corrélation électricité × agences** | Coefficient de Pearson entre B1 et C2 sur les préfectures | 0,06 | Proche de 0 : deux inégalités indépendantes |

### E. État civil et identité (couleur violette)

| # | KPI | Définition et formule | Valeur nationale | Lecture |
|---|---|---|---|---|
| E1 | **Naissances enregistrées dans les 45 jours** | Série nationale, total des deux sexes | 170 266 (2015) → 103 893 (2019), −39 % | Délai légal d'enregistrement |
| E2 | **Cartes nationales d'identité produites** | Série nationale annuelle | 207 169 (2019) → 140 295 (2022), −32 % | Recul à expliquer |
| E3 | **Passeports produits** | Série nationale annuelle | 40 756 (2014) → 74 685 (2022), +83 % | Dynamique opposée aux CNI |
| E4 | **Intensité de production** | Documents / population interpolée × 1 000 | CNI : 17,3 ‰ (2022) | Neutralise la croissance démographique |

### F. Synthèse et aide à la décision (couleur rouge orangé)

| # | KPI | Définition et formule | Valeur | Lecture |
|---|---|---|---|---|
| F1 | **Indice de besoin (0–100)** | 100 − (w₁·S_élec + w₂·S_agences + w₃·S_couverture) / (w₁+w₂+w₃). S_élec et S_agences sont normalisés de 0 à 100 (min-max, densité plafonnée au 95ᵉ centile) ; S_couverture = C4. Poids par défaut 40/30/30, réglables | Kpendjal-Ouest 100 ; Akébou 99,2 ; Kpélé 97,0 ; Danyi 91,7 | 100 = besoin le plus fort |
| F2 | **Robustesse du classement** | Part de 5 000 pondérations aléatoires (loi de Dirichlet, graine fixe 42) qui placent la préfecture dans le top 5 | Kpendjal-Ouest et Akébou 100 % ; Kpélé 98 % ; Danyi 85 % | Un diagnostic stable, quels que soient les poids |
| F3 | **Agences à créer** | Σ max(0, ⌈objectif × Pop / 100 000⌉ − agences existantes) | 57 pour un objectif de 1,5 / 100 000 | Chiffre un plan d'implantation |

## 3.3 Indicateurs de suivi proposés

Chaque recommandation du tableau de bord porte un indicateur de suivi annuel. On peut alimenter le géoportail en reconduisant les mêmes calculs chaque année :

| Recommandation | Indicateur de suivi | Situation actuelle |
|---|---|---|
| Électrifier en priorité les préfectures à moins de 10 % | Taux d'accès par préfecture | 8 préfectures, environ 984 000 habitants |
| Ouvrir une première agence dans chaque préfecture qui n'en a aucune | Préfectures sans agence | 5, objectif 0 |
| Couvrir les communes sans guichet (agences mobiles, points relais) | Couverture communale | 53 sur 116 |
| Mutualiser les guichets CEET et TdE | Communes à deux opérateurs | 25 |
| Ventiler l'état civil et les CNI par préfecture | Séries territoriales publiées | 0, aujourd'hui uniquement nationales |

---

# 4. Architecture et parcours utilisateur

## 4.1 Les huit vues

| Vue | Rôle | Contenu principal |
|---|---|---|
| **Accueil** | Entrer dans l'outil | Bandeau d'accueil, chiffres clés, fonctionnalités, services couverts, « Comment démarrer ? », à propos, aide |
| **Vue 3D du territoire** | Le constat en 30 secondes | Indicateurs clés, Top 10 du besoin, **carte 3D du Togo**, matrice électricité × agences en 4 zones d'action, répartition par région |
| **Profil des territoires** | Qui vit où | Treemap des préfectures, distribution des communes et cantons, classements, filtre commune et canton, carte de la population |
| **Évolution 2010–2022** | La dynamique | Croissance par unité comparable, unités atypiques, projection jusqu'en 2040 selon deux scénarios, carte de la croissance |
| **Accès à l'électricité** | Électricité | Classements, trajectoires 2018–2021, année d'atteinte de 95 %, Lorenz et Gini, carte satellite des taux |
| **Agences CEET / TdE** | Guichets eau et électricité | Densité pour 100 000 habitants, préfectures sans agence, Lorenz et Gini, carte des agences sur fond satellite |
| **État civil et identité** | Les droits fondamentaux | Séries avec valeurs aberrantes marquées, production de documents, ventilation modélisée et clairement signalée |
| **Priorités et simulateur** | Où agir | Indice de besoin réglable, test de robustesse, simulateur d'agences, 5 recommandations avec leur indicateur de suivi |
| **Fiche territoire** | Ma préfecture | Profil radar en percentiles, trajectoire électrique comparée à la région et au pays, communes, agences, rang de besoin |
| **Méthode et qualité** | La confiance | Méthode, alertes qualité, charte graphique, sources et licences |

Chaque vue d'analyse suit le gabarit du portail analyse.geoportail.gouv.tg : bandeau titre avec bouton « Détails » (contexte, méthodologie, sources), colonne de KPI pastel et tableau Top 10, graphiques en onglets, carte à droite avec choix du fond (satellite ou plan) et du niveau (préfecture ou région).

## 4.2 Interactivité

- **Filtres globaux** (barre latérale) : région, préfecture, opérateur, statut d'agence, année de référence électrique, période état civil et identité. Un bandeau rappelle en permanence le périmètre actif.
- **Parcours guidé** en 7 étapes (environ 2 minutes), pour un visiteur qui découvre l'outil.
- **Carte 3D** : on choisit l'indicateur de hauteur et celui de couleur, on pivote, on zoome, et on lit les valeurs au survol.
- **Info-bulles** sur tous les graphiques et toutes les cartes.
- **8 exports CSV** : les tableaux principaux sont téléchargeables pour être réutilisés.
- **Messages « Le signal »** et encadrés « Point de vigilance » : la conclusion et sa limite sont toujours affichées côte à côte.

---

# 5. Choix techniques

## 5.1 Pile technologique

| Composant | Choix | Justification |
|---|---|---|
| Langage | **Python 3.14** | Autorisé par le Datalab ; écosystème de référence en science des données |
| Application web | **Streamlit 1.66** | Application interactive en pur Python, déployable sur serveur, conteneur ou cloud, intégrable dans un portail en iframe (`?embed=true`) |
| Graphiques et cartes 2D | **Plotly 7.1** | Graphiques interactifs, cartes MapLibre sans clé d'API (fond Carto/OpenStreetMap) |
| Carte 3D | **deck.gl 9 (WebGL), composant maison `assets/deck3d.html`** | Vol de caméra d'introduction, préfectures extrudées qui s'élèvent, animation continue 2018 → 2021, agences en colonnes pulsantes, fonds satellite / sombre / clair, indicateurs recalculés en direct ; sans clé d'API (connexion internet requise) |
| Données | **pandas 3.1, NumPy 2.5** | Traitements vectorisés, Gini et Lorenz pondérés, test de robustesse par simulation |
| Géographie | GeoJSON OCHA/HDX COD-AB | Standard humanitaire ouvert, sous licence CC BY-IGO |
| Tests | `unittest` et `streamlit.testing` | Non-régression des données et du rendu des vues |

Les versions sont **figées** dans `requirements.txt` : le déploiement reproduit exactement l'environnement testé.

## 5.2 Organisation du code

```
app.py                 Application : 8 vues, filtres, carte 3D
lib.py                 Chargement en cache, calculs (Gini, Lorenz, indice de besoin), charte graphique
scripts/               Chaîne de données : build_data.py → analyses.py (run_all.py)
analysis/              Tables calculées, lues par l'application (CSV, JSON)
data/raw/              Sources ouvertes non modifiées
data/geo/              Contours préfectoraux harmonisés (GeoJSON)
tests/                 Tests de qualité des données et de rendu
docs/                  Documentation (ce document) et guide de maîtrise du sujet
.streamlit/config.toml Thème clair et configuration serveur
```

Les principes d'architecture sont les suivants :

- **Séparation stricte entre calcul et affichage.** Les traitements lourds sont faits en amont par les scripts. L'application ne lit que des tables propres, ce qui la garde rapide et facile à auditer.
- **Mise en cache** (`st.cache_data`) : les données sont chargées une seule fois par serveur.
- **Fonctions de calcul pures et testées** : `weighted_gini`, `weighted_lorenz`, `calculate_need_index`, `apply_agency_filters`.
- **Contrôles bloquants** : l'application refuse de démarrer si la carte ne contient pas exactement les 39 préfectures du recensement.
- **Robustesse** : les données manquantes (par exemple un taux électrique absent pour Blitta en 2018) sont gérées sans erreur, avec un message explicite.

## 5.3 Méthodes statistiques

- **Gini pondéré** : les préfectures sont triées par niveau d'accès par habitant, puis la courbe de Lorenz est intégrée par la méthode des trapèzes. Ce calcul tient compte de la taille des territoires, contrairement à un Gini sur des valeurs non pondérées.
- **Indice de besoin** : normalisation min-max, plafonnement de la densité d'agences au 95ᵉ centile pour neutraliser les valeurs extrêmes, pondération réglable.
- **Analyse de robustesse** : 5 000 tirages de poids selon une loi de Dirichlet(1,1,1), avec une graine fixe pour la reproductibilité.
- **Projections** : croissance géométrique (démographie) et tendance linéaire (électricité). Elles sont présentées comme des scénarios tendanciels, pas comme des prévisions.

## 5.4 Qualité et tests

Neuf tests automatisés vérifient les points suivants : réconciliation des totaux de population, correspondance des 39 contours, cohérence des allocations modélisées, données d'agences, courbes de Lorenz, rendu des 8 vues sans erreur, et combinaison des filtres (y compris avec des données manquantes).

```
python -m unittest discover -s tests     →  Ran 9 tests … OK
```

## 5.5 Déploiement

| Mode | Commande ou procédure |
|---|---|
| Local | `python launch_dashboard.py` (crée l'environnement, installe les dépendances, démarre) |
| Serveur | `pip install -r requirements.txt` puis `streamlit run app.py --server.port 8501 --server.headless true` |
| Conteneur | `docker build -t togo-acces-services .` puis `docker run -p 8501:8501 togo-acces-services` |
| Intégration au géoportail | Iframe vers l'adresse de l'application suivie de `?embed=true` |

**Mise à jour des données :** remplacer les fichiers de `data/raw/`, exécuter `python scripts/run_all.py`, puis les tests. L'application relit automatiquement les nouvelles tables.

**Prérequis réseau :** les fonds de carte Carto/OpenStreetMap sont chargés par le navigateur du visiteur. Les données, elles, sont servies par l'application.

---

# 6. Expérience utilisateur et charte graphique

## 6.1 Une couleur par service public

| Couleur | Code | Signification |
|---|---|---|
| Bleu | `#007F9B` | **Eau** : agences TdE |
| Ambre | `#B87500` | **Électricité** : agences CEET, taux d'accès |
| Violet | `#6651A8` | **État civil et identité** |
| Bleu marine | `#356AA0` | **Population et territoire** |
| Rouge | `#C9364F` | **Alerte**, besoin fort |
| Vert | `#138A5B` | **Progrès**, situation favorable |

Les cartes reprennent la même logique avec des dégradés de la même famille : **bleus** pour la population, **ambres** pour l'électricité, **bleus violacés** pour la densité d’agences, **sarcelle** pour la couverture communale, **rouges orangés** pour l'indice de besoin, **violets** pour les ventilations modélisées. Les couleurs des régions servent uniquement à les distinguer dans les classements.

## 6.2 Principes de lisibilité

- **Fond clair**, texte bleu nuit très contrasté, barre latérale bleu nuit soulignée d'or pour la navigation.
- **Une question par vue** posée en titre, quatre ou cinq chiffres clés, puis le détail.
- **Unités et périmètre toujours affichés** : le bandeau de contexte rappelle les filtres actifs.
- **Mise en page adaptée aux écrans étroits** : les colonnes se réorganisent sur mobile.
- **Prudence visible** : les estimations sont signalées comme telles (« estimation », « modélisé », « indicatif »).

---

# 7. Limites et précautions d'interprétation

1. Les **contours** datent de 2020 (OCHA) et ne sont pas certifiés comme limites légales de 2022.
2. Le **nombre de personnes sans électricité** applique des taux 2018–2021 à la population 2022 : c'est un ordre de grandeur.
3. Les **taux électriques partagés** entre préfectures voisines ne permettent pas de les distinguer entre elles.
4. Une **agence** est un point de service et non une mesure de qualité : la distance, les horaires et la capacité ne sont pas pris en compte.
5. Les données d'**état civil et d'identité** sont nationales. Toute carte qui les ventile est un modèle au prorata de la population.
6. Les **corrélations** décrites ne démontrent aucun lien de causalité.
7. Les **projections** sont tendancielles et ne tiennent pas compte des politiques publiques à venir.

---

# 8. Perspectives

- **Connexion directe aux API du géoportail** pour une mise à jour automatique des séries.
- **Ajout de la distance au guichet le plus proche** (accessibilité physique) à partir des localités géolocalisées.
- **Intégration de la santé et de l'éducation** (centres de santé, écoles) avec la même méthode.
- **Ventilation territoriale de l'état civil**, dès que les données par préfecture seront publiées.
- **Version anglaise** pour les partenaires internationaux.

---

# Annexe A — Glossaire

| Terme | Définition |
|---|---|
| **CEET** | Compagnie Énergie Électrique du Togo |
| **TdE** | Togolaise des Eaux |
| **RGPH** | Recensement général de la population et de l'habitat |
| **CNI** | Carte nationale d'identité |
| **Unité comparable** | Regroupement de territoires dont le périmètre est identique en 2010 et en 2022 |
| **Courbe de Lorenz** | Part cumulée d'un service selon la part cumulée de la population, des territoires les moins servis aux mieux servis |
| **Indice de Gini** | Écart entre la courbe de Lorenz et la diagonale d'égalité, de 0 (égalité) à 1 (concentration totale) |
| **Percentile** | Part des préfectures ayant une valeur inférieure ou égale |
| **Loi de Dirichlet** | Tirage aléatoire de poids positifs dont la somme vaut 1 |

# Annexe B — Licences et attributions

- Données statistiques : portail des données ouvertes du Togo.
- Contours administratifs : OCHA ROWCA / GAUL, *Togo COD-AB*, HDX — licence **CC BY-IGO**.
- Fonds de carte : © OpenStreetMap contributors, © CARTO.
- Code : bibliothèques open source (licences Apache 2.0, MIT, BSD).
