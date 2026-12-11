"""Συνένωση των πηγών σε έναν πίνακα χωρών."""

from __future__ import annotations

import csv
import math
import pathlib

# Το γράφημα της EGBA αφορά το 2023· οι δείκτες της Eurostat τραβιούνται για
# το πιο πρόσφατο έτος με πλήρη κάλυψη. Η διαφορά είναι συνειδητή και
# δηλώνεται: τα μερίδια του εισοδήματος μεταβάλλονται αργά, οι κατατάξεις δεν
# αλλάζουν σε έναν χρόνο. Όπου αυτό έχει σημασία φαίνεται στο README.
GGR_YEAR = 2023
EUROSTAT_YEAR = 2024

# Το ΗΒ υπάρχει στο report της EGBA αλλά όχι στους δείκτες της Eurostat που
# χρησιμοποιούμε, οπότε μένει εκτός του πίνακα συσχετίσεων.
EXCLUDE = {"UK"}

COLUMNS = [
    "country",
    "ggr_bn",
    "ggr_online_bn",
    "ggr_per_capita",
    "burden_pct",
    "population",
    "hce_pc",
    "median_income",
    "at_risk_poverty",
    "deprivation",
    "unemployment",
    "gini",
    "gdp_pps",
    "tourist_nights_per_capita",
]


def build(ggr: dict[str, dict[str, float]], eurostat: dict[str, dict[str, float]]) -> list[dict]:
    """Φτιάχνει μία γραμμή ανά χώρα με όλα τα μεγέθη ευθυγραμμισμένα."""
    rows = []
    for country, values in sorted(ggr.items()):
        if country in EXCLUDE:
            continue
        population = eurostat["population"].get(country)
        household_spend = eurostat["hce_pc"].get(country)
        if not population or not household_spend:
            continue

        per_capita = values["total"] * 1e9 / population
        nights = eurostat["tourist_nights"].get(country)
        rows.append(
            {
                "country": country,
                "ggr_bn": round(values["total"], 3),
                "ggr_online_bn": round(values["online"], 3),
                "ggr_per_capita": round(per_capita, 1),
                # Το κεντρικό μέγεθος: τι ποσοστό όλων όσων ξοδεύει ένα
                # νοικοκυριό καταλήγει σε απώλειες από τυχερά παίγνια.
                "burden_pct": round(100.0 * per_capita / household_spend, 3),
                "population": population,
                "hce_pc": household_spend,
                "median_income": eurostat["median_income"].get(country),
                "at_risk_poverty": eurostat["at_risk_poverty"].get(country),
                "deprivation": eurostat["deprivation"].get(country),
                "unemployment": eurostat["unemployment"].get(country),
                "gini": eurostat["gini"].get(country),
                "gdp_pps": eurostat["gdp_pps"].get(country),
                "tourist_nights_per_capita": (
                    round(nights / population, 3) if nights else None
                ),
            }
        )
    return rows


def write_csv(rows: list[dict], path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def logs(rows: list[dict], field: str) -> list[float]:
    return [math.log(row[field]) for row in rows]


def complete(rows: list[dict], fields: list[str]) -> list[dict]:
    """Κρατά μόνο τις χώρες που έχουν τιμή σε όλα τα ζητούμενα πεδία."""
    return [r for r in rows if all(r.get(f) not in (None, 0) for f in fields)]
