# Retards des vols au départ de New York · tableau de bord Excel

Chaîne complète, des données brutes au tableau de bord. Python prépare et agrège les 336 776 vols au départ de New York en 2013 et vérifie chaque étape. Excel importe le résultat et le présente dans un tableau de bord d'une page.

**Outils** · Python (pandas), Excel (Power Query, tableaux structurés, tableaux croisés dynamiques, graphiques)

![Aperçu du tableau de bord](docs/tableau_de_bord.png)

## Questions

- Comment évolue le retard moyen au départ des cinq plus grosses compagnies au fil de l'année ?
- Quels avions accumulent le plus de retards de plus de 15 minutes, et ce classement tient-il quand on le rapporte au nombre de vols ?
- Quelles compagnies assurent les trajets les plus longs ou les plus courts ?

## Démarche

**1. Préparation des vols** (`src/01_preparation_vols.py`)
- Lecture de `flights.csv` avec un schéma imposé (19 colonnes, types explicites). Le script s'arrête si une colonne manque ou change de type.
- Colonnes dérivées : date du vol, heure programmée en minutes, période de la journée, statut du départ (à l'heure ou en avance, retard faible, retard de plus de 15 min, sans départ observé), durée de vol en heures.
- Règle du manquant explicite. Un vol sans départ observé reste dans la table et n'est jamais recodé en retard nul.
- 9 contrôles bloquants (aucune ligne perdue, domaines des valeurs, cohérence des dates), écrits dans `reports/controles_preparation.csv`.

**2. Agrégation** (`src/02_agregation.py`)
- Jointure gauche vers le référentiel des compagnies, validée `many_to_one`. Elle ne peut ni perdre ni dupliquer un vol.
- Les 2 512 vols sans immatriculation d'avion sont gardés sous la valeur `NON_RENSEIGNE`, et non supprimés.
- Agrégation au grain mois × compagnie × avion × destination (171 649 lignes), avec les effectifs observés de chaque mesure.
- Contrôles : clé unique et complète, effectifs cohérents (`n_retard_15 ≤ n_retard_observe ≤ n_partis ≤ n_vols`), totaux réconciliés avec la table au grain du vol. Le CSV est relu après écriture et recontrôlé.

**3. Tableau de bord** (`tableau-de-bord/tableau_de_bord_vols_nyc_2013.xlsx`)
- Import du CSV par Power Query, tableau structuré `VolsAgreges`, colonne calculée en kilomètres.
- **Moyennes pondérées.** Une moyenne de moyennes est fausse dès que les groupes n'ont pas la même taille. Chaque moyenne est donc recomposée à partir des totaux, pondérée par son propre effectif (`n_retard_observe` pour le retard, `n_distance_observee` pour la distance).
- Les cinq plus grosses compagnies sont choisies sur l'année entière, et la liste reste fixe pour les douze mois.
- Onglets de calcul séparés (TCD, tables auxiliaires, contrôles), et un premier onglet lisible sans les ouvrir.

## Ce que montre le tableau de bord

- **Retard mensuel.** ExpressJet reste au-dessus des quatre autres grandes compagnies presque toute l'année. L'écart le plus net est en décembre, 27,9 min contre 10,8 min pour Delta. Tous les retards montent en juin et juillet et retombent en septembre.
- **Avions.** N725MQ et N15910 comptent chacun 114 retards de plus de 15 minutes. Rapporté aux départs, N725MQ (575 vols) tombe à 20,9 %, la part la plus faible du top 10, alors que N15910 (280 vols) atteint 43,0 %. Le classement brut reflète surtout l'usage de l'avion.
- **Distances.** Hawaiian Airlines a la distance moyenne la plus longue (8 019 km, une seule liaison vers Honolulu), Mesa la plus courte (604 km). Ce graphique décrit la structure des réseaux, pas la performance des compagnies.

**Limites.** Ce sont des associations descriptives. Les compagnies n'ont ni les mêmes horaires ni les mêmes destinations, donc un écart de retard ne peut pas être attribué à la compagnie elle-même. Les données ne disent rien des pannes ni de l'entretien.

## Reproduire

```bash
pip install -r requirements.txt
python src/01_preparation_vols.py   # écrit data/derived/flights_analyse.csv
python src/02_agregation.py         # écrit data/derived/vols_mois_compagnie_avion_destination.csv
```

Les deux scripts se lancent depuis la racine du dépôt et prennent quelques secondes. Le CSV final est en UTF-8, séparateur virgule.

Pour actualiser le classeur après avoir régénéré le CSV, indiquer le chemin du fichier dans Excel (Données > Requêtes et connexions > modifier la source), puis Actualiser tout.

## Contenu du dépôt

| Chemin | Contenu |
|---|---|
| `src/01_preparation_vols.py` | Préparation et contrôles au grain du vol |
| `src/02_agregation.py` | Jointure, agrégation, contrôles et export du CSV |
| `data/raw/` | Données sources : `flights.csv` (vols, séparateur `;`) et `airlines.csv` (compagnies) |
| `data/derived/` | Sorties des scripts (non versionnées, recréées par les scripts) |
| `tableau-de-bord/` | Le classeur Excel |
| `docs/` | Le tableau de bord en PDF et en image |

## Données

[nycflights13](https://github.com/tidyverse/nycflights13) : tous les vols au départ des aéroports de New York (JFK, LaGuardia, Newark) en 2013, issus du Bureau of Transportation Statistics américain. Licence CC0.

---

Alain Kouki
