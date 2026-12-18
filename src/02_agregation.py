"""
Étape 2 : agrégation au grain mois x compagnie x avion x destination.
Entrées : data/derived/flights_analyse.csv, data/raw/airlines.csv
Sortie  : data/derived/vols_mois_compagnie_avion_destination.csv
          (CSV UTF-8, séparateur virgule, relu et contrôlé après écriture)
Lancement depuis la racine du projet : python src/02_agregation.py
"""
import numpy as np
import pandas as pd

FLIGHTS_PATH = "data/derived/flights_analyse.csv"
AIRLINES_PATH = "data/raw/airlines.csv"
OUTPUT_PATH = "data/derived/vols_mois_compagnie_avion_destination.csv"

flights_analyse = pd.read_csv(FLIGHTS_PATH)
airlines = pd.read_csv(AIRLINES_PATH, sep=";")
print(airlines.head())
print(airlines.columns.tolist())
print("Vols :", flights_analyse.shape)
print("Compagnies :", airlines.shape)
"""
jointure gauche vers airlines, sans perte ni multiplication de vols
"""
n_before = len(flights_analyse)
flights_enriched = flights_analyse.merge(airlines, on="carrier", how="left", validate="many_to_one")
n_after = len(flights_enriched)
assert n_before == n_after, "la jointure airlines a changé le nombre de vols"

flights_enriched = flights_enriched.rename(columns={"name": "carrier_name"})
missing_carrier_name = flights_enriched["carrier_name"].isna()
if missing_carrier_name.any():
    raise ValueError(f"carrier_name manquant pour {int(missing_carrier_name.sum())} vol(s)")

"""
le tailnum manquant est gardé, pas supprimé
"""
n_tailnum_missing = flights_enriched["tailnum"].isna().sum()
print("Avions (tailnum) non renseignés :", n_tailnum_missing)
flights_enriched["tailnum"] = flights_enriched["tailnum"].fillna("NON_RENSEIGNE")
print("Après jointure et traitement tailnum :", flights_enriched.shape)

group_keys = ["month", "carrier", "tailnum", "dest"]
missing_group_keys = pd.concat([flights_enriched[k].isna() for k in group_keys], axis=1).any(axis=1)
if missing_group_keys.any():
    raise ValueError(f"Clé de groupement incomplète pour {int(missing_group_keys.sum())} vol(s)")

flights_enriched["_parti"] = flights_enriched["dep_time"].notna()
flights_enriched["_retard_obs"] = flights_enriched["dep_delay"].notna()
flights_enriched["_distance_obs"] = flights_enriched["distance"].notna()
flights_enriched["_air_time_obs"] = flights_enriched["air_time"].notna()
flights_enriched["_retard_15"] = flights_enriched["dep_delay"].notna() & flights_enriched["dep_delay"].gt(15)
agg_source = flights_enriched

vols_agreges = agg_source.groupby(group_keys, dropna=False, observed=True).agg(
    carrier_name=("carrier_name", "first"),
    n_vols=("year", "size"),
    n_partis=("_parti", "sum"),
    n_retard_observe=("_retard_obs", "sum"),
    n_distance_observee=("_distance_obs", "sum"),
    n_temps_vol_observe=("_air_time_obs", "sum"),
    n_retard_15=("_retard_15", "sum"),
    retard_moyen=("dep_delay", "mean"),
    distance_moyenne=("distance", "mean"),
)
vols_agreges = vols_agreges.reset_index()

export_columns = ["month", "carrier", "carrier_name", "tailnum", "dest", "n_vols", "n_partis", "n_retard_observe", "n_distance_observee", "n_temps_vol_observe", "n_retard_15", "retard_moyen", "distance_moyenne"]
vols_agreges = vols_agreges.loc[:, export_columns]
vols_agreges = vols_agreges.sort_values(group_keys, kind="stable").reset_index(drop=True)
print("Dimensions :", vols_agreges.shape)
print(vols_agreges.head())

"""
controles obligatoires
"""

assert vols_agreges.columns.tolist() == export_columns
assert not vols_agreges[group_keys].isna().any(axis=1).any()
assert not vols_agreges.duplicated(subset=group_keys).any()
assert vols_agreges["carrier_name"].notna().all()

count_columns = ["n_vols", "n_partis", "n_retard_observe", "n_distance_observee", "n_temps_vol_observe", "n_retard_15"]
for col in count_columns:
    assert vols_agreges[col].ge(0).all(), f"{col} contient une valeur négative"

assert vols_agreges["n_retard_15"].le(vols_agreges["n_retard_observe"]).all()
assert vols_agreges["n_retard_observe"].le(vols_agreges["n_partis"]).all()
assert vols_agreges["n_partis"].le(vols_agreges["n_vols"]).all()
assert vols_agreges["n_temps_vol_observe"].le(vols_agreges["n_partis"]).all()
assert vols_agreges["n_distance_observee"].le(vols_agreges["n_vols"]).all()

expected_totals = {
    "n_vols": 336776,
    "n_partis": 328521,
    "n_retard_observe": 328521,
    "n_distance_observee": 336776,
    "n_temps_vol_observe": 327346,
    "n_retard_15": 70774,
}
for col, expected in expected_totals.items():
    observed = int(vols_agreges[col].sum())
    assert observed == expected, f"{col} : somme observée {observed} != attendue {expected}"

print("Tous les controles sont passés")

vols_agreges.to_csv(OUTPUT_PATH, index=False, encoding="utf-8", sep=",")
written = pd.read_csv(OUTPUT_PATH, encoding="utf-8", sep=",")
assert written.columns.tolist() == export_columns
assert len(written) == len(vols_agreges)
assert not written.duplicated(subset=group_keys).any()
for col, expected in expected_totals.items():
    observed = int(written[col].sum())
    assert observed == expected, f"[relu] {col} : somme observée {observed} != attendue {expected}"

print("CSV écrit et relu :", OUTPUT_PATH)
print("Dimensions :", written.shape)