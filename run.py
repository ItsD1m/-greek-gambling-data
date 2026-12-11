"""Τρέχει ολόκληρη την ανάλυση: δεδομένα -> πίνακας -> στατιστικά -> γραφήματα.

    python run.py

Δεν υπάρχουν ενδιάμεσα βήματα με το χέρι και κανένα νούμερο δεν είναι γραμμένο
στον κώδικα: όλα κατεβαίνουν από την EGBA και τη Eurostat σε κάθε εκτέλεση.
"""

from __future__ import annotations

import json
import math
import pathlib
import sys

from tzogos import egba, eurostat, figures, panel, stats

# Η κονσόλα των Windows είναι cp1253 και τρώει τα ελληνικά της αναφοράς.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = pathlib.Path(__file__).parent
DATA = ROOT / "data"
FIGURES = ROOT / "figures"
CACHE = DATA / "cache"

# Οι υποψήφιοι κοινωνικοοικονομικοί δείκτες. Δηλώνονται ΟΛΟΙ μαζί και
# διορθώνονται κατά Holm: αν δοκιμάσεις επτά και αναφέρεις τον καλύτερο χωρίς
# διόρθωση, έχεις βρει θόρυβο.
CANDIDATES = [
    ("median_income", "Διάμεσο εισόδημα"),
    ("gdp_pps", "ΑΕΠ κατά κεφαλήν (ΜΑΔ)"),
    ("hce_pc", "Δαπάνη νοικοκυριού"),
    ("at_risk_poverty", "Κίνδυνος φτώχειας"),
    ("deprivation", "Υλική στέρηση"),
    ("unemployment", "Ανεργία"),
    ("gini", "Ανισότητα (Gini)"),
]

MEDITERRANEAN = {"EL", "IT", "ES", "PT", "CY", "MT", "HR", "SI"}


def main() -> int:
    print("1/5  Κατέβασμα και εξαγωγή των GGR ανά χώρα από την EGBA...")
    ggr = egba.extract(egba.download(CACHE))
    print(f"     {len(ggr)} χώρες. Επαλήθευση απέναντι στο κείμενο του report:")
    for country, what, got, stated in egba.verification_report(ggr):
        print(f"       {country} {what:22s} {got:7.2f}  vs δηλωμένο {stated:7.2f}  ok")

    print(f"2/5  Κατέβασμα δεικτών Eurostat ({panel.EUROSTAT_YEAR})...")
    indicators = eurostat.fetch_all(panel.EUROSTAT_YEAR)
    for name, values in indicators.items():
        print(f"       {name:26s} {len(values)} χώρες")

    print("3/5  Σύνθεση πίνακα...")
    rows = panel.build(ggr, indicators)
    panel.write_csv(rows, DATA / "panel.csv")
    print(f"     {len(rows)} χώρες -> data/panel.csv")

    results = analyse(rows)
    (DATA / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("     -> data/results.json")

    print("5/5  Γραφήματα...")
    usable = panel.complete(rows, ["hce_pc", "ggr_per_capita", "tourist_nights_per_capita"])
    fit = stats.ols([panel.logs(usable, "hce_pc")], panel.logs(usable, "ggr_per_capita"))
    figures.burden_by_country(rows, FIGURES / "01-varos-ana-xora.png")
    figures.income_vs_gambling(usable, fit, FIGURES / "02-eisodima-vs-tzogos.png")
    figures.residuals(usable, results["excess_after_income_and_tourism"],
                      FIGURES / "03-ypoloipa.png")
    print("     -> figures/")
    return 0


def analyse(rows: list[dict]) -> dict:
    out: dict = {}

    print("4/5  Στατιστικά.")
    print("\n     Α. Συσχέτιση του βάρους με κοινωνικοοικονομικούς δείκτες")
    print(f"     {'δείκτης':26s}{'rho':>8}{'p':>9}{'p (Holm)':>11}")
    raw_p, rho = {}, {}
    for field, label in CANDIDATES:
        subset = panel.complete(rows, [field, "burden_pct"])
        x = [r[field] for r in subset]
        y = [r["burden_pct"] for r in subset]
        rho[field] = stats.spearman(x, y)
        raw_p[field] = stats.permutation_p(x, y)
    adjusted = stats.holm(raw_p)
    for field, label in CANDIDATES:
        flag = "  <-- επιβιώνει" if adjusted[field] < 0.05 else ""
        print(f"     {label:26s}{rho[field]:+8.3f}{raw_p[field]:9.4f}{adjusted[field]:11.4f}{flag}")
    out["correlations"] = {
        f: {"spearman": rho[f], "p": raw_p[f], "p_holm": adjusted[f]} for f, _ in CANDIDATES
    }

    print("\n     ΠΡΟΣΟΧΗ: το βάρος έχει τη δαπάνη νοικοκυριού στον παρονομαστή,")
    print("     άρα η συσχέτισή του με δείκτες εισοδήματος είναι εν μέρει μηχανική.")
    print("     Ο σωστός έλεγχος είναι η ελαστικότητα.\n")

    usable = panel.complete(rows, ["hce_pc", "ggr_per_capita", "tourist_nights_per_capita"])
    log_income = panel.logs(usable, "hce_pc")
    log_ggr = panel.logs(usable, "ggr_per_capita")
    log_tourism = panel.logs(usable, "tourist_nights_per_capita")

    print("     Β. Ελαστικότητα του τζόγου ως προς το εισόδημα")
    simple = stats.ols([log_income], log_ggr)
    low, high, share = stats.bootstrap_ci(log_income, log_ggr)
    print(f"        beta = {simple.coefficients[0]:.3f} (SE {simple.std_errors[0]:.3f}), "
          f"R2 = {simple.r_squared:.3f}, n = {simple.n}")
    print(f"        95% CI [{low:.3f}, {high:.3f}]   P(beta >= 1) = {share:.4f}")
    print(f"        t έναντι beta=1: {simple.t_against(0, 1.0):+.2f}")
    out["elasticity_income_only"] = {
        "beta": simple.coefficients[0], "se": simple.std_errors[0],
        "r2": simple.r_squared, "ci95": [low, high], "p_beta_ge_1": share, "n": simple.n,
    }

    print("\n     Γ. Μήπως φταίει ο τουρισμός; (Κύπρος, Μάλτα, Κροατία: καζίνο για ξένους)")
    rho_tourism = stats.spearman(log_tourism, simple.residuals)
    p_tourism = stats.permutation_p(log_tourism, simple.residuals, seed=3)
    print(f"        rho(τουρισμός, υπόλοιπο) = {rho_tourism:+.3f}, p = {p_tourism:.4f}")
    both = stats.ols([log_income, log_tourism], log_ggr)
    print(f"        εισόδημα beta = {both.coefficients[0]:+.3f} "
          f"(SE {both.std_errors[0]:.3f}), t έναντι 1 = {both.t_against(0, 1.0):+.2f}")
    print(f"        τουρισμός beta = {both.coefficients[1]:+.3f} "
          f"(SE {both.std_errors[1]:.3f}), t έναντι 0 = {both.t_against(1, 0.0):+.2f}")
    print(f"        R2 = {both.r_squared:.3f}  (από {simple.r_squared:.3f})")
    out["tourism"] = {"spearman_with_residual": rho_tourism, "p": p_tourism}
    out["elasticity_with_tourism"] = {
        "beta_income": both.coefficients[0], "se_income": both.std_errors[0],
        "beta_tourism": both.coefficients[1], "se_tourism": both.std_errors[1],
        "r2": both.r_squared, "n": both.n,
    }

    print("\n     Δ. Υπάρχει «μεσογειακή κουλτούρα» πέρα από εισόδημα και τουρισμό;")
    print("        [POST-HOC: το μοτίβο εντοπίστηκε στα δεδομένα, δεν ήταν υπόθεση]")
    flags = [r["country"] in MEDITERRANEAN for r in usable]
    difference, p_group = stats.group_difference_p(both.residuals, flags)
    print(f"        διαφορά = {difference:+.3f} log ({100 * (math.exp(difference) - 1):+.0f}%), "
          f"p = {p_group:.4f}")
    out["mediterranean_after_controls"] = {
        "difference_log": difference,
        "difference_pct": 100 * (math.exp(difference) - 1),
        "p": p_group,
        "note": "post-hoc",
    }

    excess = {
        r["country"]: 100 * (math.exp(res) - 1)
        for r, res in zip(usable, both.residuals)
    }
    out["excess_after_income_and_tourism"] = excess
    greece = next(r for r in usable if r["country"] == "EL")
    print(f"\n     ΕΛΛΑΔΑ: βάρος {greece['burden_pct']:.2f}% της δαπάνης νοικοκυριού, "
          f"{greece['ggr_per_capita']:.0f} € ανά κάτοικο")
    print(f"             απόκλιση από το αναμενόμενο: {excess['EL']:+.0f}%")
    out["greece"] = {
        "burden_pct": greece["burden_pct"],
        "ggr_per_capita": greece["ggr_per_capita"],
        "excess_pct": excess["EL"],
        "burden_rank": sorted(
            (r["burden_pct"] for r in rows), reverse=True
        ).index(greece["burden_pct"]) + 1,
        "of_countries": len(rows),
    }
    return out


if __name__ == "__main__":
    sys.exit(main())
