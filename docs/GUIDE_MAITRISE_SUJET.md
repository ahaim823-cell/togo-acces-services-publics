---
titre: Maîtriser le sujet et les données
sous_titre: Guide de préparation du lauréat pour le comité de validation — sujet, données, KPIs, questions probables et démonstration
programme: Programme Data Challenge · Togo Datalab — Document de travail du lauréat
version: Version 1.0 · décembre 2026 · usage personnel
---

# Comment utiliser ce guide

Le comité de validation hebdomadaire contrôle trois choses avant un déploiement : la **conformité métier** (comprends-tu le sujet ?), la **conformité technique** (l'outil est-il solide ?) et la **conformité visuelle** (est-il clair et cohérent ?). Ce guide te prépare aux trois.

**Méthode conseillée :**

1. Lis les parties 1 à 3 pour avoir le sujet et les chiffres en tête.
2. Lis la partie 4 avec le tableau de bord ouvert à côté : chaque KPI doit être retrouvé à l'écran.
3. Entraîne-toi à voix haute avec la partie 7 (questions du comité) et la partie 8 (pitch et démonstration).
4. La veille du passage, relis la partie 3 (chiffres clés) et la partie 10 (check-list).

> Règle d'or devant un jury : **un chiffre, sa source, sa limite.** Par exemple : « 3,7 millions de personnes sans électricité — c'est une estimation : taux 2021 appliqués à la population 2022. »

---

# 1. Le sujet en cinq minutes

## 1.1 De quoi parle-t-on ?

Le défi porte sur l'**accès aux services publics** sous l'angle de l'**administration territoriale** : *qui* a accès, *où*, et *quels écarts* existent entre territoires. Le tableau de bord couvre trois familles de services :

| Famille | Ce que mesurent les données | Couleur dans le tableau de bord |
|---|---|---|
| **Électricité** | Taux d'accès des ménages par préfecture (2018–2021) et agences de la CEET | Ambre |
| **Eau** | Agences de la Togolaise des Eaux (TdE) | Bleu |
| **État civil et identité** | Naissances enregistrées, jugements supplétifs, CNI, passeports | Violet |

La **population** (recensements 2010 et 2022) sert de dénominateur commun : on ne compare jamais des territoires sans tenir compte de leur nombre d'habitants.

## 1.2 Le découpage administratif à connaître

| Niveau | Nombre dans les données | À savoir |
|---|---|---|
| Régions | 5 régions + le Grand Lomé | Maritime, Plateaux, Centrale, Kara, Savanes. Le Grand Lomé (District autonome, DAGL) est traité comme une 6ᵉ entité. |
| Préfectures | 39 en 2022 (36 + Lomé commune en 2010) | Le découpage a changé entre les deux recensements. |
| Communes | 116 unités dans le fichier, 117 communes officielles | Danyi 1 et Danyi 2 sont fusionnées dans la source. |
| Cantons | 597 lignes dans le recensement 2022 | Les populations des cantons se réconcilient avec celles des communes. |

**Pourquoi c'est important :** comme le découpage a changé, comparer 2010 et 2022 préfecture par préfecture serait faux. C'est la raison d'être des *unités comparables* (partie 5.4).

## 1.3 Les cinq messages à retenir

1. **La population est très concentrée** : le Grand Lomé abrite **27 %** des habitants, et les 5 préfectures les plus peuplées en abritent **42 %**.
2. **L'électricité progresse mais laisse 3,7 millions de personnes sans accès** : le taux national passe de **45,1 % (2018) à 57,8 % (2021)**, mais 18 préfectures restent sous 25 %.
3. **Les guichets sont rares et mal répartis** : **1,1 agence pour 100 000 habitants**, **5 préfectures sans aucune agence**, **63 unités communales sur 116** sans guichet.
4. **Les deux inégalités sont indépendantes** (corrélation 0,06) : un territoire électrifié n'a pas forcément d'agence, et inversement.
5. **L'état civil et l'identité reculent au niveau national** : CNI **−32 %** (2019–2022), naissances enregistrées dans les 45 jours **−39 %** (2015–2019). Ces données n'existent pas par territoire.

---

# 2. Les données, fichier par fichier

## 2.1 Population 2022 (`observationdata-kwwolwb (1).csv`)

- **Contenu :** recensement 2022, liste à plat de toutes les unités (région, préfecture, commune, canton).
- **Ce qui a été fait :** reconstruction de l'arbre hiérarchique, puis contrôle que chaque niveau est la somme du niveau inférieur. Total : **8 095 498**.
- **Pièges repérés :** « TOTOAL AVE » (faute de frappe pour Avé), Amou 2 et Est-Mono 1 en double (corrigés en Amou 3 et Est-Mono 3), Danyi 1 et 2 fusionnées.
- **À dire :** « Je n'ai pas inventé la répartition entre Danyi 1 et Danyi 2 : la donnée n'existe pas. Je le signale. »

## 2.2 Population 2010 (`observationdata-sapxctg.csv`)

- **Contenu :** recensement 2010, 36 préfectures plus la commune de Lomé. Total : **6 191 155**.
- **Usage :** mesurer la croissance 2010–2022 sur des unités comparables.

## 2.3 Électricité (`observationdata-puncgpd.csv`)

- **Contenu :** taux d'accès et nombre d'abonnés basse tension (BT), 2018 à 2021, par préfecture **ou par groupe de préfectures**.
- **Pièges :**
    - **12 préfectures partagent leur taux** avec une voisine (Lacs/Bas-Mono, Ogou/Anié, Haho/Moyen-Mono, Sotouboua/Mô, Kpendjal/Kpendjal-Ouest, Oti/Oti-Sud).
    - **Deux taux dépassent 100 %** : Zio 2021 (106,8 %) et Agoé-Nyivé 2019 (106,5 %). C'est impossible, donc ils sont plafonnés à 100 %. Pour Zio, la population a augmenté de 68 % : la population de référence utilisée par la source est sans doute ancienne.
    - Il manque des taux pour certaines années (par exemple Blitta en 2018) : ces territoires sont exclus des calculs concernés.

## 2.4 Agences CEET et TdE (deux fichiers, relevés de décembre 2024)

- **Contenu :** **93 agences** géolocalisées (**59 TdE**, **34 CEET**) avec leur statut.
- **Statuts :** 74 en service, 15 non renseignés, 2 en construction, 2 inachevées.
- **Choix :** les agences en service et celles au statut non renseigné sont comptées (**89**). Les 4 chantiers sont exclus des ratios par habitant. Les filtres de la barre latérale permettent de changer ce choix.
- **Rattachement :** par le nom de la préfecture et de la commune, après normalisation (accents, tirets, majuscules).

## 2.5 État civil (`observationdata-vrsicxf.csv`)

- **Contenu :** 11 indicateurs nationaux, 2014–2019, par sexe (naissances enregistrées dans les 45 jours, jugements supplétifs, naissances en formation sanitaire, mort-nés, enfants scolarisés sans acte de naissance…).
- **Anomalies détectées** (règle : valeur nulle, ou plus de 8 fois au-dessus ou en dessous de la médiane de la série) :
    - 0 naissance enregistrée en 2016, 2018 et 2019 : impossible ;
    - 438 210 mort-nés hors formations sanitaires en 2015 : invraisemblable ;
    - « enfants scolarisés sans acte de naissance » apparaît deux fois, avec des ordres de grandeur différents (environ 360 000 puis environ 2 500).
- **Traitement :** valeurs conservées mais marquées d'une croix rouge, et exclues des conclusions.

## 2.6 Pièces d'identité (`observationdata-fsemhj.csv`)

- **Contenu :** CNI, passeports et cartes professionnelles produits par an, 2014–2022, au niveau national.
- **Piège :** CNI et cartes professionnelles absentes en 2021. Aucune valeur n'est imputée.
- **Calcul :** documents pour 1 000 habitants, avec une population interpolée entre 2010 et 2022 (croissance exponentielle).

## 2.7 Contours des préfectures (OCHA/HDX COD-AB 2020)

- **Licence :** CC BY-IGO, attribution obligatoire (elle figure dans l'application).
- **Harmonisation :** « Lomé Commune » fusionnée dans Golfe et « Plaine du Mô » dans Mô, pour obtenir exactement les 39 préfectures du recensement 2022. L'application vérifie ce point au démarrage.

---

# 3. Les chiffres clés à connaître par cœur

| Thème | Chiffre | Détail |
|---|---|---|
| Population 2022 | **8 095 498** | +30,8 % depuis 2010 (6 191 155), soit 2,26 % par an |
| Grand Lomé | **27 %** | 2 188 376 habitants (Golfe 1 305 681 et Agoé-Nyivé 882 695) |
| Top 5 des préfectures | **42 %** | Golfe, Agoé-Nyivé, Zio, Tône, Haho |
| Écart entre communes | **× 35** | De la plus grande à la plus petite |
| Électricité nationale | **57,8 %** (2021) | 45,1 % en 2018, soit environ +4 points par an |
| Sans électricité | **3,7 M** (45,5 %) | Estimation : taux 2021 × population 2022 |
| Taux le plus bas | **1,9 %** | Kpendjal-Ouest (Savanes), en baisse depuis 2018 |
| Préfectures < 10 % | **8** | Environ 984 000 habitants |
| Préfectures < 25 % | **18** | 27,7 % de la population |
| Agences | **89** retenues (93 au total) | 55 TdE et 34 CEET retenues |
| Densité | **1,10 pour 100 000 hab.** | Médiane : 87 900 habitants par agence |
| Sans agence | **5 préfectures** | Kpendjal-Ouest, Kpélé, Danyi, Akébou, Bas-Mono |
| Sans agence CEET | **15 préfectures** | Sans agence TdE : 7 |
| Communes couvertes | **53 sur 116** | 25 ont les deux opérateurs |
| Gini des agences | **0,33** | Gini de l'électricité : 0,37 |
| Corrélation électricité × agences | **0,06** | Inégalités indépendantes |
| CNI | **−32 %** | 207 169 (2019) → 140 295 (2022) |
| Passeports | **+83 %** | 40 756 (2014) → 74 685 (2022) |
| Naissances dans les 45 jours | **−39 %** | 170 266 (2015) → 103 893 (2019) |
| Agences à créer | **57** | Pour atteindre 1,5 agence pour 100 000 habitants |

## Les régions en un coup d'œil (2021)

| Région | Population | Préfectures | Électricité (pondérée) | Agences pour 100 000 hab. |
|---|---|---|---|---|
| Grand Lomé | 2 188 376 | 2 | 97,4 % | 1,14 |
| Plateaux | 1 635 946 | 12 | 28,1 % | 1,10 |
| Maritime | 1 346 615 | 6 | 66,8 % | 0,82 |
| Savanes | 1 143 520 | 7 | **23,3 %** (la plus basse) | **0,61** (la plus basse) |
| Kara | 985 512 | 7 | 36,5 % | 1,72 (la plus haute) |
| Centrale | 795 529 | 5 | 37,2 % | 1,38 |

**Lecture :** les **Savanes** cumulent le plus faible accès électrique et la plus faible densité d'agences. Les **Plateaux** comptent le plus grand nombre absolu de personnes sans électricité (environ 1,18 million).

---

# 4. Comprendre et défendre chaque KPI

Pour chaque indicateur : **ce qu'il dit**, **pourquoi il a été choisi**, et **sa limite**.

## 4.1 Densité d'agences pour 100 000 habitants

- **Ce qu'il dit :** combien de guichets sont disponibles par rapport au nombre d'habitants.
- **Pourquoi :** un nombre brut favorise les territoires peuplés. Golfe a 18 agences, Danyi n'en a aucune, mais il faut rapporter ces chiffres à 1,3 million d'habitants d'un côté et 40 000 de l'autre.
- **Limite :** l'indicateur ne tient pas compte de la distance ni de la capacité des agences.

## 4.2 Couverture communale

- **Ce qu'il dit :** la part des communes ayant au moins un guichet.
- **Pourquoi :** il complète la densité. Une préfecture peut avoir plusieurs agences concentrées dans son chef-lieu et laisser ses autres communes sans rien.
- **Limite :** une commune « couverte » peut rester étendue, avec des villages éloignés.

## 4.3 Taux d'accès à l'électricité et personnes sans accès

- **Ce qu'ils disent :** le taux montre la situation relative, le nombre de personnes montre l'ampleur.
- **Pourquoi les deux :** Kpendjal-Ouest a le taux le plus bas, mais ce sont les Plateaux qui comptent le plus de personnes sans électricité. Une politique de rattrapage et une politique de volume ne visent pas les mêmes territoires.
- **Limite :** les taux partagés et les taux supérieurs à 100 % (voir partie 2.3).

## 4.4 Année d'atteinte de 95 %

- **Ce qu'il dit :** au rythme observé entre 2018 et 2021, quand la préfecture atteindrait 95 %.
- **Exemples marquants :** Kpendjal-Ouest, Kpendjal, Tandjoaré, Blitta et Kpélé n'y arriveraient **jamais** au rythme actuel (progression nulle ou négative). Akébou et Est-Mono, après 2250. Bas-Mono vers 2030.
- **Limite :** seulement 4 points de mesure. C'est un ordre de grandeur, pas une prévision.

## 4.5 Indice de Gini et courbe de Lorenz

- **Ce qu'ils disent :** si l'accès est concentré sur une partie de la population.
- **Pourquoi :** une moyenne nationale peut masquer de fortes inégalités. Le Gini les résume en un seul nombre, entre 0 (égalité parfaite) et 1 (tout pour un seul territoire).
- **Valeurs :** 0,33 pour les agences, 0,37 pour l'électricité. C'est une inégalité marquée sans être extrême.
- **Limite :** le calcul est fait entre préfectures. Il ne voit pas les inégalités à l'intérieur d'une préfecture.

## 4.6 Indice de besoin (0 à 100)

- **Ce qu'il dit :** où le manque de services est le plus grand, en combinant trois piliers :
    - l'électricité (poids par défaut 40) ;
    - la densité d'agences (poids 30) ;
    - la couverture communale (poids 30).
- **Pourquoi des poids réglables :** le choix des priorités appartient aux décideurs, pas au data scientist. Le tableau de bord rend ce choix explicite.
- **Pourquoi plafonner la densité au 95ᵉ centile :** pour qu'une seule préfecture très dotée n'écrase pas l'échelle des autres.
- **Limite :** l'indice est relatif. Une note de 100 veut dire « le plus en retard parmi les préfectures affichées », pas « 0 service ».

## 4.7 Robustesse du classement

- **Ce qu'il dit :** le classement change-t-il si l'on change les poids ? On teste **5 000 combinaisons de poids tirées au hasard**.
- **Résultat :** Kpendjal-Ouest et Akébou sont dans le top 5 dans **100 %** des cas, Kpélé dans 98 %, Danyi dans 85 %. **Le diagnostic ne dépend donc pas d'un choix arbitraire de poids.** C'est un argument très fort devant un jury.

## 4.8 Simulateur d'agences

- **Ce qu'il dit :** combien d'agences créer, et où, pour atteindre un objectif de densité.
- **Exemple :** pour atteindre 1,5 agence pour 100 000 habitants partout, il faudrait **57 agences** de plus.
- **Limite :** l'outil raisonne par préfecture. Il ne tient compte ni de la distance ni du coût.

---

# 5. Les méthodes expliquées simplement

## 5.1 La courbe de Lorenz en une image

On classe les préfectures de la moins bien servie à la mieux servie (en agences par habitant). On trace ensuite la **part cumulée de la population** en abscisse et la **part cumulée des agences** en ordonnée.

- Si tout le monde avait le même accès, la courbe suivrait la **diagonale**.
- Plus la courbe s'éloigne de la diagonale, plus l'accès est **concentré**.

**Formule à citer si on te la demande :** Gini = 1 − 2 × (aire sous la courbe de Lorenz).

## 5.2 Pourquoi un Gini « pondéré par la population »

Un Gini calculé simplement sur 39 préfectures donnerait le même poids à Golfe (1,3 million d'habitants) et à Danyi (40 000). La pondération donne à chaque préfecture un poids proportionnel à sa population : **on mesure l'inégalité entre personnes, pas entre territoires administratifs.**

## 5.3 La normalisation min-max

Pour additionner des indicateurs d'unités différentes (des % et des agences par habitant), on ramène chacun sur une échelle de 0 à 100 :

score = (valeur − minimum) / (maximum − minimum) × 100

C'est le cas de l'électricité et de la densité d'agences. La couverture communale est déjà un pourcentage (0 à 100) : elle est utilisée telle quelle. Le minimum et le maximum sont pris sur les préfectures sélectionnées : en filtrant une région, le classement devient relatif à cette région.

## 5.4 Les unités comparables 2010 → 2022

Certaines préfectures ont été découpées entre 2010 et 2022. On regroupe donc les territoires pour comparer des périmètres identiques :

- **Grand Lomé** = Lomé et Golfe (2010) ↔ Golfe et Agoé-Nyivé (2022) ;
- **Kpendjal et Kpendjal-Ouest** ;
- **Oti et Oti-Sud**.

Une croissance « atypique » (moins de 10 % ou plus de 55 % en 12 ans) signale **probablement un changement de limites**, pas une vraie dynamique démographique. Exemples : Wawa +0,3 %, Zio +68 %.

## 5.5 La loi de Dirichlet (test de robustesse)

C'est une façon de tirer au hasard trois poids positifs dont la somme fait 1, tous les mélanges étant également probables. Avec 5 000 tirages, on explore toutes les priorités possibles. La graine aléatoire est fixée (42) pour que le résultat soit identique à chaque exécution.

---

# 6. Les territoires à connaître

| Préfecture | Région | Population | Électricité 2021 | Agences | Ce qu'il faut savoir |
|---|---|---|---|---|---|
| **Kpendjal-Ouest** | Savanes | 123 330 | 1,9 % (en baisse) | 0 | Besoin n° 1. Son taux est **partagé avec Kpendjal** : prudence sur la valeur exacte. |
| **Akébou** | Plateaux | 73 830 | 3,7 % | 0 | Besoin n° 2. 95 % ne serait atteint qu'après 2250 au rythme actuel. |
| **Kpélé** | Plateaux | 80 939 | 9,3 % (en baisse) | 0 | Besoin n° 3. Seulement +7 % de population depuis 2010. |
| **Danyi** | Plateaux | 40 240 | 22,3 % | 0 | Besoin n° 4. Danyi 1 et 2 sont fusionnées dans la source. |
| **Bas-Mono** | Maritime | 94 860 | 50,7 % | 0 | Électricité correcte mais aucun guichet (taux partagé avec Lacs). |
| **Dankpen** | Kara | 185 662 | 6,3 % | 1 | Besoin n° 5. Population en forte croissance (+42 %). |
| **Golfe** | Grand Lomé | 1 305 681 | 98,5 % | 18 | La plus peuplée et la mieux servie : besoin n° 39. |
| **Agoé-Nyivé** | Grand Lomé | 882 695 | 95,6 % | 7 | Rattrapage électrique très rapide (+8 points par an). |
| **Zio** | Maritime | 500 032 | 100 % (plafonné) | 3 | Taux publié de 106,8 % et population en hausse de 68 % : anomalie probable. |
| **Kozah** | Kara | 283 738 | 76,6 % | 4 | Préfecture par défaut de la fiche territoire. Proche de 95 % vers 2024. |

---

# 7. Questions probables du comité et réponses modèles

**1. Pourquoi avoir choisi ces KPIs plutôt que d'autres ?**
> Chacun répond à une question de décision : où, combien, et à quel rythme. Je rapporte toujours les volumes à la population, parce que les territoires sont très hétérogènes (×35 entre communes). J'ajoute le Gini pour mesurer l'équité, et non la seule moyenne.

**2. Votre indice de besoin n'est-il pas arbitraire ?**
> Les poids sont réglables par l'utilisateur. Surtout, je teste 5 000 pondérations aléatoires : Kpendjal-Ouest, Akébou, Kpélé et Danyi restent dans le top 5 dans 85 à 100 % des cas. Le diagnostic ne dépend pas de mes choix.

**3. Comment avez-vous traité les données aberrantes ?**
> Je ne corrige jamais en silence. Les taux supérieurs à 100 % sont plafonnés et signalés. Les valeurs nulles ou extrêmes de l'état civil sont marquées d'une croix rouge et exclues des conclusions. Toutes les anomalies sont listées dans la vue « Méthode et qualité ».

**4. Pourquoi l'état civil n'est-il pas cartographié par préfecture ?**
> Parce que la donnée n'existe qu'au niveau national. Je propose une ventilation au prorata de la population, clairement présentée comme un modèle et non comme une observation. Ma recommandation n° 5 est justement de publier ces séries par préfecture.

**5. Comment comparez-vous 2010 et 2022 alors que le découpage a changé ?**
> Par des unités comparables : je regroupe les préfectures découpées (Grand Lomé, Kpendjal, Oti). Le total 2010 retrouve exactement 6 191 155 habitants.

**6. Pourquoi Python et Streamlit ?**
> C'est conforme aux technologies autorisées. L'application est 100 % open source, sans licence, testée automatiquement, et elle se déploie sur un serveur, dans un conteneur Docker ou dans le cloud. Elle peut aussi être intégrée au géoportail en iframe.

**7. Comment mettre à jour les données ?**
> On remplace les fichiers sources dans `data/raw/`, on lance `python scripts/run_all.py`, puis les tests. Toute la chaîne est scriptée.

**8. Le tableau de bord est-il accessible au grand public ?**
> Oui. Un parcours guidé de 2 minutes, une question par vue, quatre ou cinq chiffres clés, un message à retenir, et une fiche par préfecture pour qu'un citoyen retrouve son territoire.

**9. Pourquoi ces couleurs ?**
> Une couleur par service : bleu pour l'eau, ambre pour l'électricité, violet pour l'état civil. Les cartes utilisent des dégradés de la même famille. C'est documenté dans la charte graphique (vue 08).

**10. Que montre la carte 3D de plus qu'une carte classique ?**
> Elle croise deux indicateurs à la fois : la hauteur (par exemple la population) et la couleur (par exemple l'accès électrique). On voit d'un coup d'œil les territoires très peuplés mais mal équipés. Les agences apparaissent en colonnes.

**11. Y a-t-il un lien entre électricité et nombre d'agences ?**
> Presque aucun : la corrélation est de 0,06. Ce sont deux inégalités distinctes, qui appellent deux politiques distinctes. C'est l'un des résultats clés.

**12. Que faut-il retenir pour les décideurs ?**
> Quatre préfectures sont prioritaires quel que soit l'angle : Kpendjal-Ouest, Akébou, Kpélé et Danyi. Cinq préfectures n'ont aucun guichet. Atteindre 1,5 agence pour 100 000 habitants demanderait 57 agences de plus.

**13. Quelles sont les limites de votre travail ?**
> Les contours datent de 2020, les taux électriques sont parfois partagés, la distance au guichet n'est pas mesurée, et l'état civil est uniquement national. Toutes ces limites sont écrites dans l'outil.

**14. Comment avez-vous vérifié vos chiffres ?**
> Neuf tests automatisés : réconciliation des totaux de population, correspondance des 39 contours, cohérence des allocations, Lorenz, et rendu de chaque vue.

**15. Quelles suites proposez-vous ?**
> Calculer la distance au guichet le plus proche, ajouter la santé et l'éducation, me connecter directement aux API du géoportail, et proposer une version anglaise.

---

# 8. Pitch et démonstration

## 8.1 Pitch de 2 minutes

> « Le Togo compte 8,1 millions d'habitants, mais l'accès aux services publics dépend fortement de l'endroit où l'on vit. Notre tableau de bord répond à une question simple : **où l'accès manque-t-il, pour combien de personnes, et où agir en premier ?**
>
> Il croise sept jeux de données ouverts : les deux derniers recensements, l'accès à l'électricité, les 93 agences de la CEET et de la TdE, l'état civil et les pièces d'identité.
>
> Trois constats. **Un** : 3,7 millions de personnes vivent encore sans électricité, et 18 préfectures sont sous 25 %. **Deux** : on compte à peine 1,1 guichet pour 100 000 habitants, et 5 préfectures n'en ont aucun. **Trois** : ces deux inégalités ne se recouvrent pas, donc il faut deux politiques distinctes.
>
> Pour aider à décider, nous proposons un indice de besoin réglable, testé sur 5 000 pondérations. Quatre préfectures ressortent toujours : Kpendjal-Ouest, Akébou, Kpélé et Danyi. Un simulateur chiffre l'effort : 57 agences de plus pour atteindre 1,5 guichet pour 100 000 habitants.
>
> L'outil est entièrement en Python, documenté, testé, et chaque anomalie de donnée est affichée plutôt que cachée. Il est prêt pour le géoportail. »

## 8.2 Démonstration de 5 minutes

| Temps | Vue | Action | Message |
|---|---|---|---|
| 0:00 | Vue 3D du territoire | Montrer les chiffres clés, puis faire pivoter la **carte 3D** | « Le pays en relief : la hauteur, c'est la population, la couleur, c'est l'électricité. » |
| 1:00 | Vue 3D du territoire | Passer la couleur sur « Indice de besoin » | « Les blocs rouges sont les territoires prioritaires. » |
| 1:30 | Agences CEET / TdE | Onglet « Inégalités » | « Gini de 0,33 : un accès concentré. » |
| 2:30 | Priorités et simulateur | Bouger un curseur de poids, puis montrer la robustesse | « Le top 4 ne bouge pas, quels que soient les poids. » |
| 3:15 | Priorités et simulateur | Onglet « Simulateur », régler l'objectif sur 1,5 | « 57 agences de plus, et voici où. » |
| 3:45 | Fiche territoire | Choisir Kpendjal-Ouest | « Ce qu'un élu ou un citoyen verra de son territoire. » |
| 4:30 | Méthode et qualité | Montrer les alertes qualité et la charte | « Tout est traçable et documenté. » |

**Conseil :** ouvre l'application **avant** de passer, pour que le premier chargement soit déjà fait.

---

# 9. Mobiliser le vote du public (30 %)

Le vote du public compte pour **30 %** de la note. Quelques idées respectueuses et efficaces :

- **Un message court et concret** : « Où manque l'électricité dans ta préfecture ? Va voir sa fiche. » Chacun aime retrouver son territoire.
- **Des captures de la carte 3D** sur LinkedIn, WhatsApp et Facebook : c'est l'élément le plus visuel.
- **Une vidéo de 45 secondes** où tu pivotes la carte 3D, puis où tu ouvres la fiche d'une préfecture.
- **Les associations étudiantes, les clubs data et les communautés tech** du Togo.
- **Un chiffre fort par publication** : « 5 préfectures sans aucun guichet CEET ni TdE », « 3,7 millions de Togolais sans électricité ».
- **Toujours renvoyer vers la plateforme officielle**, pour que le vote se fasse au bon endroit.

---

# 10. Check-list avant le passage devant le comité

- ☐ Compléter le **nom de l'auteur** et le **lien LinkedIn ou portfolio** dans la documentation (page « Fiche d'identité »).
- ☐ Relire les **chiffres clés** (partie 3).
- ☐ Ouvrir l'application à l'avance et tester la **carte 3D** sur l'ordinateur de présentation.
- ☐ Vérifier la **connexion internet** (les fonds de carte en dépendent).
- ☐ Avoir le **PDF de la documentation** prêt à être envoyé.
- ☐ Préparer **une réponse courte à chaque question** de la partie 7.
- ☐ Connaître le **mode de déploiement** demandé par le Datalab (lien hébergé, dépôt GitHub, ou conteneur sur leur serveur).
- ☐ Avoir l'adresse du **dépôt GitHub** si le Datalab la demande.
