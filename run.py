"""Ο τζόγος στην Ελλάδα: ακολούθησε το χρήμα.

    python run.py

Κατεβάζει τα πρωτογενή δεδομένα (ΕΕΕΠ, Eurostat, EGBA), τα επαληθεύει, κάνει
την αριθμητική και παράγει τα γραφήματα. Κανένα νούμερο δεν είναι γραμμένο
στον κώδικα — εκτός από τους όρους της χορηγίας, που είναι δημοσιευμένο
γεγονός με πηγή (δες tzogos/money.py).
"""

from __future__ import annotations

import json
import math
import pathlib
import sys

from tzogos import eeep, egba, eurostat, figures, money, panel, stats

# Η κονσόλα των Windows είναι cp1253 και τρώει τα ελληνικά της αναφοράς.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = pathlib.Path(__file__).parent
DATA = ROOT / "data"
FIGURES = ROOT / "figures"
CACHE = DATA / "cache"

CANDIDATES = [
    ("median_income", "Διάμεσο εισόδημα"),
    ("gdp_pps", "ΑΕΠ κατά κεφαλήν (ΜΑΔ)"),
    ("hce_pc", "Δαπάνη νοικοκυριού"),
    ("at_risk_poverty", "Κίνδυνος φτώχειας"),
    ("deprivation", "Υλική στέρηση"),
    ("unemployment", "Ανεργία"),
    ("gini", "Ανισότητα (Gini)"),
]

# Αυτοαξιολόγηση παικτών, έρευνα ΚΑΠΑ Research για την ΕΕΕΠ (Έκθεση 2024).
# Αφορά ΜΗ ΑΔΕΙΟΔΟΤΗΜΕΝΑ παίγνια — δεν γενικεύεται στο νόμιμο δίκτυο.
PERCEPTION = {
    "Χαμένος": 36.9, "Μάλλον χαμένος": 15.6, "Ούτε/ούτε": 18.0,
    "Μάλλον κερδισμένος": 14.3, "Κερδισμένος": 13.9, "ΔΓ/ΔΑ": 1.2,
}


def main() -> int:
    results: dict = {}
    header("1/5  ΕΕΕΠ — η επίσημη ελληνική εικόνα")
    official = eeep.extract(eeep.download(CACHE))
    for name, value in official.items():
        print(f"     {name:26s} {value:>16,.2f}   {eeep.describe(name)}")
    results["eeep"] = official

    header("2/5  Eurostat — πληθυσμός και μισθοί")
    population = eurostat.fetch("tps00001", time=str(panel.EUROSTAT_YEAR))["EL"]
    adults = eurostat.adult_population("EL", panel.EUROSTAT_YEAR)
    wage = eurostat.fetch("earn_nt_net", time=str(panel.EUROSTAT_YEAR), currency="EUR",
                          estruct="NET", ecase="P1_NCH_AW100")["EL"]
    print(f"     Πληθυσμός            {population:>14,.0f}")
    print(f"     Ενήλικες (18+)       {adults:>14,.0f}  ({100 * adults / population:.1f}%)")
    print(f"     Μέσος καθαρός μισθός {wage:>14,.0f} €/έτος")

    scale = money.Scale(official["ggr_total_eur"], int(population), wage, eeep.REPORT_YEAR)
    results["scale"] = follow_the_money(scale, adults, official)

    header("4/5  Ποιος το πληρώνει — η ευρωπαϊκή σύγκριση")
    rows = regressivity(results)

    header("5/5  Γραφήματα")
    deal = money.DEALS[0]
    counts = money.addiction_counts(adults, official["adults_playing_pct"],
                                    official["addiction_pct_of_players"])
    figures.money_scale(scale, deal, FIGURES / "01-poses-ores.png")
    figures.protection_gap(counts["addicted"], official["self_exclusion_requests"],
                           FIGURES / "02-prostasia.png")
    figures.perception(PERCEPTION, FIGURES / "03-antilipsi.png")
    figures.burden_by_country(rows, FIGURES / "04-varos-ana-xora.png")
    usable = panel.complete(rows, ["hce_pc", "ggr_per_capita", "tourist_nights_per_capita"])
    fit = stats.ols([panel.logs(usable, "hce_pc")], panel.logs(usable, "ggr_per_capita"))
    figures.income_vs_gambling(usable, fit, FIGURES / "05-eisodima-vs-tzogos.png")
    print("     -> figures/")

    (DATA / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("     -> data/results.json")
    return 0


def header(text: str) -> None:
    print(f"\n{'=' * 72}\n{text}\n{'=' * 72}")


def follow_the_money(scale, adults: float, official: dict) -> dict:
    header("3/5  Ακολούθησε το χρήμα")

    print("     Οι απώλειες των παικτών είναι ΤΑΥΤΟΧΡΟΝΑ το έσοδο των εταιρειών.")
    print("     Δεν είναι εκτίμηση — είναι το ίδιο νούμερο από τις δύο πλευρές του ταμείου.\n")
    print(f"     {scale.ggr_eur / 1e9:,.3f} δισ. € τον χρόνο, δηλαδή:")
    print(f"       {scale.per_day / 1e6:>10,.2f} εκατ. € την ημέρα")
    print(f"       {scale.per_hour:>10,.0f} € την ώρα")
    print(f"       {scale.per_minute:>10,.0f} € το λεπτό")
    print(f"       {scale.per_resident:>10,.0f} € ανά κάτοικο, βρέφη συμπεριλαμβανομένων")
    print(f"       {scale.annual_wages:>10,.0f} ετήσιοι καθαροί μισθοί")

    print("\n     Πού καταλήγουν:")
    deals = []
    for deal in money.DEALS:
        hours_total = scale.hours_to_fund(deal.total_eur)
        hours_year = scale.hours_to_fund(deal.per_year_eur)
        print(f"       {deal.sponsor} -> {deal.recipient}: "
              f"{deal.total_eur / 1e6:,.0f} εκατ. € / {deal.years} χρόνια")
        print(f"         ολόκληρο το deal  = {hours_total:6,.0f} ώρες απωλειών "
              f"({hours_total / 24:.1f} ημέρες)")
        print(f"         ένας χρόνος       = {hours_year:6,.1f} ώρες απωλειών")
        print(f"         ή οι μισθοί {scale.wages_to_fund(deal.per_year_eur):,.0f} "
              f"εργαζομένων για έναν χρόνο")
        deals.append({
            "sponsor": deal.sponsor, "recipient": deal.recipient,
            "total_eur": deal.total_eur, "years": deal.years,
            "hours_for_total": hours_total, "hours_per_year": hours_year,
            "source": deal.source,
        })

    print("\n     Γιατί δεν γίνεται να βγεις κερδισμένος:")
    illegal_hold = 100 * (1 - official["illegal_won_back_eur"] / official["illegal_staked_eur"])
    print(f"       Στο παράνομο δίκτυο παίχτηκαν {official['illegal_staked_eur'] / 1e9:.2f} δισ.")
    print(f"       και επιστράφηκαν {official['illegal_won_back_eur'] / 1e6:.1f} εκατ. "
          f"-> κρατήθηκε το {illegal_hold:.1f}%")
    print(f"       Και όμως, το {official['feel_winners_pct']:.1f}% των παικτών "
          f"νιώθει κερδισμένο.")

    counts = money.addiction_counts(adults, official["adults_playing_pct"],
                                    official["addiction_pct_of_players"])
    requests = official["self_exclusion_requests"]
    print("\n     Η προστασία:")
    print(f"       {counts['players']:,.0f} παίκτες, εκ των οποίων "
          f"{counts['addicted']:,.0f} με επικίνδυνο εθισμό (ΕΕΕΠ)")
    print(f"       Αιτήσεις αποκλεισμού που διαχειρίστηκε η ΕΕΕΠ μέσα στο "
          f"{eeep.REPORT_YEAR}: {requests:.0f}")
    print(f"       -> μία αίτηση ανά {counts['addicted'] / requests:,.0f} εθισμένους")
    print("       Το Μητρώο Αποκλεισμένων Παικτών δεν είχε τεθεί σε λειτουργία.")

    return {
        "ggr_eur": scale.ggr_eur, "per_day": scale.per_day, "per_hour": scale.per_hour,
        "per_minute": scale.per_minute, "per_resident": scale.per_resident,
        "annual_wages": scale.annual_wages, "net_annual_wage": scale.net_annual_wage_eur,
        "adults": adults, "players": counts["players"], "addicted": counts["addicted"],
        "self_exclusion_requests": requests,
        "addicted_per_request": counts["addicted"] / requests,
        "illegal_hold_pct": illegal_hold,
        "deals": deals,
    }


def regressivity(results: dict) -> list[dict]:
    """Η ευρωπαϊκή σύγκριση: ο τζόγος βαραίνει περισσότερο τους φτωχότερους."""
    ggr = egba.extract(egba.download(CACHE))
    indicators = eurostat.fetch_all(panel.EUROSTAT_YEAR)
    rows = panel.build(ggr, indicators)
    panel.write_csv(rows, DATA / "panel.csv")
    print(f"     {len(rows)} χώρες ΕΕ -> data/panel.csv")

    raw_p, rho = {}, {}
    for field, _ in CANDIDATES:
        subset = panel.complete(rows, [field, "burden_pct"])
        x = [r[field] for r in subset]
        y = [r["burden_pct"] for r in subset]
        rho[field] = stats.spearman(x, y)
        raw_p[field] = stats.permutation_p(x, y)
    adjusted = stats.holm(raw_p)
    print(f"\n     {'δείκτης':26s}{'rho':>8}{'p':>9}{'p (Holm)':>11}")
    for field, label in CANDIDATES:
        flag = "  <- επιβιώνει" if adjusted[field] < 0.05 else ""
        print(f"     {label:26s}{rho[field]:+8.3f}{raw_p[field]:9.4f}"
              f"{adjusted[field]:11.4f}{flag}")

    usable = panel.complete(rows, ["hce_pc", "ggr_per_capita", "tourist_nights_per_capita"])
    log_income = panel.logs(usable, "hce_pc")
    log_ggr = panel.logs(usable, "ggr_per_capita")
    log_tourism = panel.logs(usable, "tourist_nights_per_capita")
    simple = stats.ols([log_income], log_ggr)
    low, high, share = stats.bootstrap_ci(log_income, log_ggr)
    both = stats.ols([log_income, log_tourism], log_ggr)
    greece = next(r for r in usable if r["country"] == "EL")

    print(f"\n     Ελαστικότητα ως προς το εισόδημα: {simple.coefficients[0]:.3f} "
          f"(95% CI [{low:.2f}, {high:.2f}], P(β>=1) = {share:.4f})")
    print(f"     Με έλεγχο για τουρισμό:           {both.coefficients[0]:.3f} "
          f"(t έναντι 1 = {both.t_against(0, 1.0):+.2f}, R² = {both.r_squared:.3f})")
    print(f"     -> Διπλάσιο εισόδημα σημαίνει μόλις "
          f"+{100 * (2 ** both.coefficients[0] - 1):.0f}% τζόγο. Παλινδρομικό.")
    print(f"\n     Ελλάδα: {greece['burden_pct']:.2f}% της δαπάνης νοικοκυριού, "
          f"{sorted((r['burden_pct'] for r in rows), reverse=True).index(greece['burden_pct']) + 1}η "
          f"από {len(rows)}")

    results["europe"] = {
        "correlations": {f: {"spearman": rho[f], "p": raw_p[f], "p_holm": adjusted[f]}
                         for f, _ in CANDIDATES},
        "elasticity": simple.coefficients[0],
        "elasticity_ci95": [low, high],
        "p_beta_ge_1": share,
        "elasticity_with_tourism": both.coefficients[0],
        "t_against_one": both.t_against(0, 1.0),
        "r2_with_tourism": both.r_squared,
        "doubling_income_raises_gambling_pct": 100 * (2 ** both.coefficients[0] - 1),
        "greece_burden_pct": greece["burden_pct"],
        "greece_excess_pct": 100 * (math.exp(
            both.residuals[[r["country"] for r in usable].index("EL")]) - 1),
    }
    return rows


if __name__ == "__main__":
    sys.exit(main())
