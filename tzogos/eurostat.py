"""Μίνιμαλ client για το REST API της Eurostat.

Δεν υπάρχει εξάρτηση από pandas/eurostat packages: το JSON-stat που επιστρέφει
η Eurostat είναι ένας επίπεδος πίνακας με αριθμητικά κλειδιά, και η αποκωδικο-
ποίησή του είναι 15 γραμμές. Κρατάμε την εξάρτηση στο μηδέν ώστε το repo να
τρέχει παντού.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"

# Κάθε δείκτης: (dataset, φίλτρα). Το έτος δίνεται από τον caller.
INDICATORS = {
    # Καταναλωτική δαπάνη νοικοκυριών κατά κεφαλήν, τρέχουσες τιμές σε ευρώ.
    # Είναι ο παρονομαστής του "βάρους": τι ξοδεύει συνολικά ένα νοικοκυριό.
    "hce_pc": ("nama_10_pc", dict(na_item="P31_S14", unit="CP_EUR_HAB")),
    # Πληθυσμός 1ης Ιανουαρίου.
    "population": ("tps00001", dict()),
    # Διάμεσο ισοδύναμο καθαρό εισόδημα.
    "median_income": ("ilc_di03", dict(statinfo="MED_EI", unit="EUR", sex="T", age="TOTAL")),
    # Ποσοστό σε κίνδυνο φτώχειας (κατώφλι 60% του διαμέσου).
    "at_risk_poverty": (
        "ilc_li02",
        dict(statinfo="MED_EI", unit="PC", rskpovth="B_60", sex="T", age="TOTAL"),
    ),
    # Σοβαρή υλική και κοινωνική στέρηση.
    "deprivation": ("ilc_mdsd11", dict(sex="T", age="TOTAL", unit="PC")),
    # Ανεργία 20-64.
    "unemployment": ("une_rt_a", dict(sex="T", age="Y20-64", unit="PC_ACT")),
    # Συντελεστής Gini διαθέσιμου εισοδήματος.
    "gini": ("ilc_di12", dict(age="TOTAL", statinfo="GINI_HND")),
    # ΑΕΠ κατά κεφαλήν σε μονάδες αγοραστικής δύναμης, ΕΕ27 = 100.
    "gdp_pps": ("tec00114", dict(indic_ppp="VI_PPS_EU27_2020_HAB", ppp_cat18="GDP")),
    # Διανυκτερεύσεις αλλοδαπών σε καταλύματα — proxy για τον τουριστικό όγκο.
    "tourist_nights": (
        "tour_occ_ninat",
        dict(c_resid="FOR", unit="NR", nace_r2="I551-I553"),
    ),
    # Μέσος ετήσιος ΚΑΘΑΡΟΣ μισθός, άγαμος χωρίς παιδιά στο 100% του μέσου
    # μισθού. Η μονάδα μέτρησης για το «πόσο κοστίζει αυτό σε ανθρώπους».
    "net_annual_wage": (
        "earn_nt_net",
        dict(currency="EUR", estruct="NET", ecase="P1_NCH_AW100"),
    ),
}


def fetch(dataset: str, **filters) -> dict[str, float]:
    """Κατεβάζει ένα dataset και επιστρέφει {κωδικός χώρας: τιμή}.

    Τα φίλτρα πρέπει να αφήνουν ακριβώς μία τιμή ανά χώρα· αν αφήσουν
    περισσότερες, κρατιέται η τελευταία και σηκώνεται AssertionError.
    """
    query = urllib.parse.urlencode({"format": "JSON", "lang": "EN", **filters}, doseq=True)
    with urllib.request.urlopen(f"{BASE}{dataset}?{query}") as response:
        payload = json.load(response)

    dims = list(payload["dimension"])
    sizes = [len(payload["dimension"][d]["category"]["index"]) for d in dims]
    decode = {
        d: {pos: code for code, pos in payload["dimension"][d]["category"]["index"].items()}
        for d in dims
    }
    geo_axis = dims.index("geo")

    out: dict[str, float] = {}
    for flat_index, value in payload["value"].items():
        remaining, labels = int(flat_index), []
        for axis in reversed(range(len(sizes))):
            labels.append(decode[dims[axis]][remaining % sizes[axis]])
            remaining //= sizes[axis]
        geo = list(reversed(labels))[geo_axis]
        assert geo not in out, f"{dataset}: τα φίλτρα αφήνουν >1 τιμή για {geo}"
        out[geo] = value
    return out


def fetch_all(year: int) -> dict[str, dict[str, float]]:
    """Κατεβάζει όλους τους δείκτες του INDICATORS για το δοσμένο έτος."""
    result = {}
    for name, (dataset, filters) in INDICATORS.items():
        result[name] = fetch(dataset, time=str(year), **filters)
    return result


def adult_population(geo: str, year: int) -> float:
    """Πληθυσμός 18 ετών και άνω.

    Η Eurostat δεν δημοσιεύει όριο στα 18 — μόνο πενταετείς ομάδες. Αφαιρούμε
    τις ομάδες κάτω των 15 και τα τρία πέμπτα της ομάδας 15-19 (ηλικίες 15,
    16, 17), υποθέτοντας ομοιόμορφη κατανομή μέσα στην ομάδα. Το σφάλμα της
    παραδοχής είναι της τάξης του 0,2% του πληθυσμού και δεν επηρεάζει κανένα
    συμπέρασμα· η παραδοχή δηλώνεται ώστε ο αριθμός να αναπαράγεται.
    """
    def one(age: str) -> float:
        return fetch("demo_pjangroup", geo=geo, time=str(year), sex="T",
                     unit="NR", age=age)[geo]

    total = one("TOTAL")
    children = one("Y_LT5") + one("Y5-9") + one("Y10-14")
    return total - children - 0.6 * one("Y15-19")
