"""
Étape 1 : préparation des vols au départ de New York en 2013.
Entrée  : data/raw/flights.csv (336 776 vols)
Sortie  : data/derived/flights_analyse.csv (même grain, colonnes dérivées)
          reports/controles_preparation.csv (contrôles bloquants)
Lancement depuis la racine du projet : python src/01_preparation_vols.py
"""
from pathlib import Path
import platform
import sys

import numpy as np
import pandas as pd

ROOT = Path.cwd().resolve()
RAW_DIR = ROOT / "data" / "raw"
DERIVED_DIR = ROOT / "data" / "derived"
REPORTS_DIR = ROOT / "reports"

FLIGHTS_PATH = RAW_DIR / "flights.csv"
OUTPUT_PATH = DERIVED_DIR / "flights_analyse.csv"

if not FLIGHTS_PATH.exists():
    raise FileNotFoundError(
        f"Fichier complet absent : {FLIGHTS_PATH}\n"
        "Lancez le script depuis la racine du projet."
    )

"""
print("Système :", platform.platform())
print("Python :", sys.version)
print("Exécutable :", sys.executable)
print("pandas :", pd.__version__)
print("Racine :", ROOT)
print("Source :", FLIGHTS_PATH)
"""

EXPECTED_COLUMNS = [
    "year", "month", "day", "dep_time", "sched_dep_time",
    "dep_delay", "arr_time", "sched_arr_time", "arr_delay",
    "carrier", "flight", "tailnum", "origin", "dest",
    "air_time", "distance", "hour", "minute", "time_hour",
]

FLIGHTS_DTYPES = {
    "year": "Int16",
    "month": "Int8",
    "day": "Int8",
    "dep_time": "Int16",
    "sched_dep_time": "Int16",
    "dep_delay": "Float64",
    "arr_time": "Int16",
    "sched_arr_time": "Int16",
    "arr_delay": "Float64",
    "carrier": "string",
    "flight": "Int32",
    "tailnum": "string",
    "origin": "string",
    "dest": "string",
    "air_time": "Float64",
    "distance": "Float64",
    "hour": "Int8",
    "minute": "Int8",
}

flights = pd.read_csv(
    FLIGHTS_PATH,
    sep=";",
    decimal=",",
    encoding="utf-8",
    dtype=FLIGHTS_DTYPES,
    keep_default_na=False,
    na_values=["NA"],
)

if flights.columns.tolist() != EXPECTED_COLUMNS:
    raise ValueError(
        "Schéma critique non conforme : "
        f"{flights.columns.tolist()}"
    )

flights["time_hour"] = pd.to_datetime(
    flights["time_hour"],
    format="ISO8601",
    utc=True,
    errors="raise",
)

print("Dimensions d'entrée :", flights.shape)
print(flights.dtypes)


# 2.2 Annoncer le contrat avant le code
# Grain Sortie : un vol programmé enregistré
# Population Sortie : vols au départ de New York en 2013
# Nombre de lignes Sortie : identique à l'entrée, 336 776 lignes, aucune suppression
# Valeurs manquantes Sortie : les nouvelles colonnes dérivées héritent du même principe : un manquant en entrée reste un manquant en sortie (pas de remplacement par 0 ou une valeur inventée), sauf pour departure_status qui documente explicitement le cas "non observé" comme une catégorie à part

# Variables : Règle du manquant
# flight_date : manquante si year/month/day incomplets ou forment une date invalide 
# sched_dep_minutes : manquante si sched_dep_time est manquant
# sched_dep_day_offset : manquante si sched_dep_time est manquant (même source)
# period : 	manquante si sched_dep_minutes est manquant (dépend directement de cette variable)

FOCUS_COLUMNS = [
    "year", "month", "day", "carrier", "flight",
    "origin", "dest", "sched_dep_time", "dep_time",
    "dep_delay", "air_time",
]

flights_focus = flights.loc[:, FOCUS_COLUMNS].copy()

assert len(flights_focus) == len(flights)
assert flights_focus.columns.tolist() == FOCUS_COLUMNS
print(flights_focus.head())

# 3.1 Sélectionner sans modifier les lignes
# .copy() garantit que flights_focus est une table indépendante en mémoire. 
# Sans lui, modifier flights_focus par la suite en ajoutant une colonne risquerait de modifier silencieusement flights

late15_mask = (
    flights["dep_delay"].notna()
    & flights["dep_delay"].gt(15)
)

flights_late15 = flights.loc[
    late15_mask,
    [
        "year", "month", "day", "carrier", "flight",
        "origin", "dest", "dep_delay",
    ],
].copy()

assert len(flights_late15) <= len(flights)
assert flights_late15["dep_delay"].gt(15).all()

filter_audit = pd.DataFrame(
    {
        "population": [
            "vols programmés",
            "retard de départ observé",
            "retard observé > 15 min",
        ],
        "n": [
            len(flights),
            int(flights["dep_delay"].notna().sum()),
            len(flights_late15),
        ],
    }
)
print(filter_audit)

#3.2 Filtrer en annonçant la population éligible
# Grain de sortie : un vol programmé enregistré 
# Population de sortie : les vols au départ de NYC en 2013 dont le retard est strictement supérieur à 15 minutes
# Sort des retards manquants : exclus, flights_late15 ne contient aucun vol dont dep_delay est manquant
# Dénominateur pertinent pour une proportion : le nombre de vols avec un retard observé soit 328 521 et non 336 776 qui prennent en compte
# les vols sans données 

flights_focus["air_time_hours"] = flights_focus["air_time"] / 60

assert len(flights_focus) == len(flights)
assert flights_focus["air_time_hours"].isna().equals(
    flights_focus["air_time"].isna()
)
assert flights_focus["air_time_hours"].dropna().gt(0).all()

print(
    flights_focus.loc[
        :, ["air_time", "air_time_hours"]
    ].head()
)

# Si on remplace air_time manquant par 0 ça transformerait "durée inconnue" en une affirmation fausse : "ce vol a duré 0 heure". 
# ça fausserait tout les calcul statistique en supposant les vols sans donnée comme des vols de durée nulle.

def decode_hhmm(series):
    """Décoder une série HHMM en minute du jour et décalage de jour."""
    values = series.astype("Float64")
    hours = values.floordiv(100)
    minutes = values.mod(100)

    whole = values.isna() | values.mod(1).eq(0)
    valid = values.isna() | (
        whole
        & values.ge(0)
        & hours.between(0, 24)
        & minutes.between(0, 59)
        & ((hours.lt(24)) | minutes.eq(0))
    )

    if not valid.all():
        invalid_values = values.loc[~valid].drop_duplicates().tolist()
        raise ValueError(f"codes HHMM invalides : {invalid_values}")

    minute_of_day = (
        hours.mod(24).mul(60).add(minutes)
        .where(values.notna())
        .astype("Int64")
    )
    day_offset = (
        values.eq(2400)
        .where(values.notna())
        .astype("Int8")
    )

    return pd.DataFrame(
        {
            "minutes": minute_of_day,
            "day_offset": day_offset,
        },
        index=series.index,
    )


scheduled_decoded = decode_hhmm(flights["sched_dep_time"])
print(scheduled_decoded.head())

scheduled_decoded = decode_hhmm(flights["sched_dep_time"])
print(scheduled_decoded.head())

flights_focus["sched_dep_minutes"] = scheduled_decoded["minutes"]
flights_focus["sched_dep_day_offset"] = scheduled_decoded["day_offset"]

print(flights[["sched_dep_time"]].join(flights_focus[["sched_dep_minutes", "sched_dep_day_offset"]]).head(10))

date_complete = flights[["year", "month", "day"]].notna().all(axis=1)
if not date_complete.all():
    raise ValueError(
        "La date civile ne peut pas être construite pour toutes les lignes."
    )

flight_date = pd.to_datetime(
    flights[["year", "month", "day"]],
    errors="raise",
)

assert flight_date.notna().all()
assert flight_date.dt.year.eq(flights["year"]).all()
assert flight_date.dt.month.eq(flights["month"]).all()
assert flight_date.dt.day.eq(flights["day"]).all()

print(flight_date.head())

# 4.2 Construire la date civile
# flight_date est un jour sans fuseau (référence locale au calendrier), alors que time_hour est un instant UTC.


PERIOD_LABELS = ["nuit", "matin", "après-midi", "soir"]

def recode_period(minutes):
    out_of_domain = minutes.notna() & ~minutes.between(0, 1439)
    if out_of_domain.any():
        raise ValueError("valeurs hors domaine [0, 1439] détectées")

    period = pd.cut(
        minutes,
        bins=[0, 360, 720, 1080, 1440],
        labels=PERIOD_LABELS,
        right=False,
        include_lowest=True,
        ordered=True,
    )
    return period

period_cases = pd.Series(
    [0, 359, 360, 719, 720, 1079, 1080, 1439, pd.NA],
    index=list("abcdefghi"),
    dtype="Int64",
)
period_expected = pd.Series(
    pd.Categorical(
        [
            "nuit", "nuit", "matin", "matin", "après-midi",
            "après-midi", "soir", "soir", pd.NA,
        ],
        categories=PERIOD_LABELS,
        ordered=True,
    ),
    index=period_cases.index,
)

period_observed = recode_period(period_cases)
pd.testing.assert_series_equal(
    period_observed,
    period_expected,
    check_names=False,
)
assert period_observed.index.equals(period_cases.index)
assert period_observed.isna().equals(period_cases.isna())

# Les deux valeurs juste hors du domaine doivent être refusées.
for invalid_value in [-1, 1440]:
    try:
        recode_period(pd.Series([invalid_value], dtype="Int64"))
    except ValueError:
        pass
    else:
        raise AssertionError(f"valeur non rejetée : {invalid_value}")

period = recode_period(scheduled_decoded["minutes"])

print(period.value_counts(sort=False, dropna=False))

DEPARTURE_STATUS_LEVELS = [
    "sans départ observé",
    "retard non renseigné",
    "à l'heure ou en avance",
    "retard faible",
    "retard supérieur à 15 min",
]


def recode_departure_status(dep_time, dep_delay):
    """Recoder le statut en conservant la distinction entre absence et zéro."""
    status = pd.Series(pd.NA, index=dep_time.index, dtype="string")

    no_departure = dep_time.isna()
    delay_unknown = dep_time.notna() & dep_delay.isna()
    on_time = dep_time.notna() & dep_delay.notna() & dep_delay.le(0)
    small_delay = (
        dep_time.notna()
        & dep_delay.notna()
        & dep_delay.gt(0)
        & dep_delay.le(15)
    )
    large_delay = dep_time.notna() & dep_delay.notna() & dep_delay.gt(15)

    status = status.mask(no_departure, "sans départ observé")
    status = status.mask(delay_unknown, "retard non renseigné")
    status = status.mask(on_time, "à l'heure ou en avance")
    status = status.mask(small_delay, "retard faible")
    status = status.mask(large_delay, "retard supérieur à 15 min")

    if status.isna().any():
        raise ValueError("recodage du statut non exhaustif")

    return pd.Series(
        pd.Categorical(
            status,
            categories=DEPARTURE_STATUS_LEVELS,
            ordered=False,
        ),
        index=dep_time.index,
        name="departure_status",
    )


departure_status = recode_departure_status(
    flights["dep_time"],
    flights["dep_delay"],
)

print(departure_status.value_counts(sort=False, dropna=False))

#4.4 Recoder le statut de départ 
#"Quel fait autorise ou interdit d’interpréter « sans départ observé » comme une annulation ?"
# Sans départ observé = annulation ?

DERIVED_COLUMNS = [
    "flight_date",
    "sched_dep_minutes",
    "sched_dep_day_offset",
    "period",
    "departure_status",
    "air_time_hours",
]


def build_flights_analyse(table):
    """Construire la table d'analyse au grain d'un vol programmé."""
    result = table.copy()

    decoded = decode_hhmm(result["sched_dep_time"])
    result["flight_date"] = pd.to_datetime(
        result[["year", "month", "day"]],
        errors="raise",
    )
    result["sched_dep_minutes"] = decoded["minutes"]
    result["sched_dep_day_offset"] = decoded["day_offset"]
    result["period"] = recode_period(result["sched_dep_minutes"])
    result["departure_status"] = recode_departure_status(
        result["dep_time"],
        result["dep_delay"],
    )
    result["air_time_hours"] = result["air_time"] / 60

    return result.loc[:, EXPECTED_COLUMNS + DERIVED_COLUMNS].copy()


flights_analyse = build_flights_analyse(flights)
print("Dimensions de sortie :", flights_analyse.shape)
print(flights_analyse.head())

pd.testing.assert_frame_equal(
    flights_analyse.loc[:, EXPECTED_COLUMNS],
    flights,
    check_dtype=True,
)

control_rows = []


def record_control(rule_id, observed, expected, ok):
    control_rows.append(
        {
            "rule_id": rule_id,
            "observed": observed,
            "expected": expected,
            "ok": bool(ok),
        }
    )


record_control(
    "ROW_COUNT",
    len(flights_analyse),
    len(flights),
    len(flights_analyse) == len(flights),
)
record_control(
    "COLUMN_ORDER",
    len(flights_analyse.columns),
    len(EXPECTED_COLUMNS + DERIVED_COLUMNS),
    flights_analyse.columns.tolist() == EXPECTED_COLUMNS + DERIVED_COLUMNS,
)
record_control(
    "FLIGHT_DATE_COMPLETE",
    int(flights_analyse["flight_date"].isna().sum()),
    0,
    flights_analyse["flight_date"].notna().all(),
)
record_control(
    "SCHED_MINUTES_DOMAIN",
    int((
        ~flights_analyse["sched_dep_minutes"]
        .dropna()
        .between(0, 1439)
    ).sum()),
    0,
    flights_analyse["sched_dep_minutes"].dropna().between(0, 1439).all(),
)
record_control(
    "DAY_OFFSET_DOMAIN",
    int((
        ~flights_analyse["sched_dep_day_offset"]
        .dropna()
        .isin([0, 1])
    ).sum()),
    0,
    flights_analyse["sched_dep_day_offset"].dropna().isin([0, 1]).all(),
)
record_control(
    "PERIOD_MISSINGNESS",
    int(flights_analyse["period"].isna().sum()),
    int(flights_analyse["sched_dep_time"].isna().sum()),
    flights_analyse["period"].isna().equals(
        flights_analyse["sched_dep_time"].isna()
    ),
)
record_control(
    "STATUS_EXHAUSTIVE",
    int(flights_analyse["departure_status"].isna().sum()),
    0,
    flights_analyse["departure_status"].notna().all(),
)
record_control(
    "AIR_TIME_MISSINGNESS",
    int(flights_analyse["air_time_hours"].isna().sum()),
    int(flights_analyse["air_time"].isna().sum()),
    flights_analyse["air_time_hours"].isna().equals(
        flights_analyse["air_time"].isna()
    ),
)

air_time_observed = flights_analyse["air_time"].notna()
air_time_unit_matches = np.isclose(
    flights_analyse.loc[air_time_observed, "air_time_hours"].astype(float)
    * 60,
    flights_analyse.loc[air_time_observed, "air_time"].astype(float),
    rtol=1e-12,
    atol=1e-12,
)
record_control(
    "AIR_TIME_UNIT",
    int((~air_time_unit_matches).sum()),
    0,
    air_time_unit_matches.all(),
)

controles_preparation = pd.DataFrame(control_rows)
print(controles_preparation)

if not controles_preparation["ok"].all():
    failed_rules = controles_preparation.loc[~controles_preparation["ok"], "rule_id"].tolist()
    raise AssertionError(f"contrôles de préparation en échec : {failed_rules}")

hhmm_cases = pd.Series(
    [0, 5, 59, 100, 2359, 2400, pd.NA],
    dtype="Float64",
)
hhmm_expected = pd.DataFrame(
    {
        "minutes": pd.Series(
            [0, 5, 59, 60, 1439, 0, pd.NA],
            dtype="Int64",
        ),
        "day_offset": pd.Series(
            [0, 0, 0, 0, 0, 1, pd.NA],
            dtype="Int8",
        ),
    }
)

pd.testing.assert_frame_equal(
    decode_hhmm(hhmm_cases).reset_index(drop=True),
    hhmm_expected,
)

invalid_hhmm = [1260, 2401, -1, 517.5]
rejected = []
for value in invalid_hhmm:
    try:
        decode_hhmm(pd.Series([value], dtype="Float64"))
    except ValueError:
        rejected.append(value)

assert rejected == invalid_hhmm
print("Cas HHMM invalides correctement rejetés :", rejected)

status_dep_time = pd.Series(
    [pd.NA, 900, 900, 900, 900, 900],
    dtype="Int16",
)
status_dep_delay = pd.Series(
    [pd.NA, pd.NA, 0, 0.1, 15, 16],
    dtype="Float64",
)
status_expected = [
    "sans départ observé",
    "retard non renseigné",
    "à l'heure ou en avance",
    "retard faible",
    "retard faible",
    "retard supérieur à 15 min",
]

status_observed = recode_departure_status(
    status_dep_time,
    status_dep_delay,
).astype("string").tolist()

assert status_observed == status_expected
print(pd.DataFrame(
    {
        "dep_time": status_dep_time,
        "dep_delay": status_dep_delay,
        "status": status_observed,
    }
))

DERIVED_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

export_table = flights_analyse.copy()
export_table["flight_date"] = export_table["flight_date"].dt.strftime(
    "%Y-%m-%d"
)
export_table["time_hour"] = export_table["time_hour"].dt.strftime(
    "%Y-%m-%dT%H:%M:%SZ"
)

export_table.to_csv(
    OUTPUT_PATH,
    index=False,
    encoding="utf-8",
    sep=",",
    na_rep="",
)
controles_preparation.to_csv(
    REPORTS_DIR / "controles_preparation.csv",
    index=False,
    encoding="utf-8",
)

written_header = pd.read_csv(
    OUTPUT_PATH,
    encoding="utf-8",
    sep=",",
    nrows=0,
).columns.tolist()
written_nrows = len(pd.read_csv(
    OUTPUT_PATH,
    encoding="utf-8",
    sep=",",
    usecols=["year"],
    dtype={"year": "Int16"},
))

assert written_header == EXPECTED_COLUMNS + DERIVED_COLUMNS
assert written_nrows == len(flights_analyse)

print("Fichier écrit :", OUTPUT_PATH)
print("Lignes de données :", written_nrows)
print("Colonnes :", written_header)