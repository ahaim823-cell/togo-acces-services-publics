# Accès aux services publics au Togo — tableau de bord (Défi 2)

Tableau de bord interactif Python (Streamlit) : profil des territoires, évolution 2010–2022 à découpage constant,
cartographie préfectorale, **carte 3D interactive**, inégalités d'accès à l'électricité et aux agences CEET/TdE, état civil, documents d'identité, indice de besoin et simulateur.

## Documentation (déploiement Togo Datalab)
- `docs/Documentation_Dashboard_Acces_Services_Publics_Togo.pdf` : documentation officielle — thématique, KPIs retenus (définitions et formules), choix techniques, charte graphique, limites. Source : `docs/DOCUMENTATION.md`.
- `docs/Guide_Maitrise_Sujet_et_Donnees.pdf` : guide de préparation du lauréat (données, chiffres clés, questions du comité, pitch). Source : `docs/GUIDE_MAITRISE_SUJET.md`.

## Déployer sur un serveur
    pip install -r requirements.txt
    streamlit run app.py --server.port 8501 --server.headless true

Ou en conteneur : `docker build -t togo-acces-services .` puis `docker run -p 8501:8501 togo-acces-services`.
Pour l'intégrer dans un portail en iframe, ajouter `?embed=true` à l'adresse de l'application.
Les versions des bibliothèques sont figées dans `requirements.txt` (testées avec Python 3.14).

## Lancer en local
    python launch_dashboard.py

Le lanceur crée `.venv` si nécessaire, installe les dépendances seulement à la première utilisation
(ou après une modification de `requirements.txt`), puis démarre Streamlit. Sous Windows, on peut aussi
double-cliquer sur `lancer_dashboard.bat` ; sous macOS/Linux, exécuter `./lancer_dashboard.sh`.

## Contenu
- `app.py`, `lib.py` : application (10 vues au gabarit du géoportail, carte 3D animée deck.gl dans `assets/deck3d.html`, filtres globaux, parcours guidé, fiche territoire, exports CSV, charte graphique thématique : bleu = eau, ambre = électricité, violet = état civil)
- `analysis/` : tables calculées (préfectures, communes, cantons, correspondance 2010-2022, agences, état civil, identité)
- `scripts/` : reconstruction du découpage administratif et calculs (`python scripts/run_all.py` régénère `analysis/`)
- `data/raw/` : fichiers sources ouverts, non modifiés
- `data/geo/prefectures_cod_ab_2020.geojson` : contours OCHA/HDX Togo COD-AB (2020), sous licence Creative Commons Attribution for Intergovernmental Organisations (CC BY-IGO), harmonisés aux 39 clés du recensement 2022. Attribution : OCHA ROWCA / GAUL, [Togo COD-AB sur HDX](https://data.humdata.org/dataset/togo-cod-ab).
- Filtres : région/préfecture et opérateur/statut d’agence sont appliqués aux indicateurs associés ; l’année électrique de référence (2018–2021) met à jour les vues concernées ; les sélecteurs commune/canton affinent les seuls graphiques démographiques qui disposent de données à ce niveau.
- Cartes : population 2022, accès électrique, densité d’agences et couverture communale. La page « État civil et identité » conserve les séries nationales observées et propose séparément une répartition modélisée au prorata de la population 2022.

## Limites cartographiques et territoriales
Les contours COD-AB représentent le millésime administratif 2020 et ne sont pas certifiés comme limites légales de 2022. Pour obtenir 39 entités comparables aux données du recensement, « Lomé Commune » est rattachée à Golfe et « Plaine du Mô » à Mô ; cette harmonisation est uniquement cartographique. Le fond Carto / OpenStreetMap nécessite une connexion internet.

Les CSV d’état civil et de documents d’identité sont nationaux. Leur ventilation affichée par préfecture dans le repère territorial est une hypothèse mécanique (total national × part de population 2022), et non une observation locale, un taux d’accès ou une mesure de performance. Aucune inégalité territoriale d’état civil ou d’identité ne peut être conclue sans données locales.

## Vérifications
    .venv\Scripts\python.exe -m unittest discover -s tests

Les tests vérifient les totaux de population, la correspondance des 39 contours, les allocations indicatives, les données de services, les courbes de Lorenz et le rendu des huit vues.

## Points de méthode
Voir la vue « Méthode et qualité » : hiérarchie 2022 reconstruite et contrôlée, correspondance 2010 → 2022 par unités comparables,
taux d'électricité plafonnés à 100 %, anomalies signalées plutôt que corrigées en silence.

## Livrables du challenge
`Rapport_Acces_Services_Publics_Togo.pptx` présente les résultats en 10 diapositives.
`Dashboard_Acces_Services_Publics_Togo.zip` contient uniquement l’application, les données et analyses, ainsi que les instructions de lancement. Le rapport PowerPoint est livré séparément.
Pour reconstruire ces livrables après régénération des analyses : `.venv\Scripts\python.exe scripts\build_deliverables.py`.

**Note sur le découpage communal :** le recensement source livre 116 unités communales, car Danyi 1 et Danyi 2 y sont agrégées en une ligne. Le total officiel est de 117 communes. Le tableau de bord et le rapport signalent cette limite ; aucune ventilation de population n’est fabriquée.
