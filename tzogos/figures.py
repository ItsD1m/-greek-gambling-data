"""Τα γραφήματα του report.

Σκόπιμα μονόχρωμο light theme: τα PNG προορίζονται για αναδημοσίευση σε
εφημερίδα και για εκτύπωση, όπου δεν υπάρχει dark mode. Κάθε χρώμα δηλώνεται
ρητά· τίποτα δεν κληρονομείται από το στυλ του συστήματος.
"""

from __future__ import annotations

import math
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_SOFT = "#52514e"
GRID = "#e3e2de"
HIGHLIGHT = "#2a78d6"   # μπλε — η Ελλάδα
NEUTRAL = "#b9b7b0"     # γκρι — οι υπόλοιπες χώρες
ABOVE = "#eb6834"       # πορτοκαλί — πάνω από την πρόβλεψη
BELOW = "#2a78d6"       # μπλε — κάτω από την πρόβλεψη

NAMES = {
    "AT": "Αυστρία", "BE": "Βέλγιο", "BG": "Βουλγαρία", "CY": "Κύπρος",
    "CZ": "Τσεχία", "DE": "Γερμανία", "DK": "Δανία", "EE": "Εσθονία",
    "EL": "Ελλάδα", "ES": "Ισπανία", "FI": "Φινλανδία", "FR": "Γαλλία",
    "HR": "Κροατία", "HU": "Ουγγαρία", "IE": "Ιρλανδία", "IT": "Ιταλία",
    "LT": "Λιθουανία", "LU": "Λουξεμβούργο", "LV": "Λετονία", "MT": "Μάλτα",
    "NL": "Ολλανδία", "PL": "Πολωνία", "PT": "Πορτογαλία", "RO": "Ρουμανία",
    "SE": "Σουηδία", "SI": "Σλοβενία", "SK": "Σλοβακία",
}

# Ποιες χώρες ονοματίζονται πάνω στο διάγραμμα διασποράς: η Ελλάδα, οι μεγάλες
# οικονομίες και τα άκρα. Οι υπόλοιπες μένουν ως σημεία.
LABELLED = {"EL", "CY", "IT", "IE", "DE", "FR", "PL", "HU", "LU", "BG", "RO", "HR", "FI"}


def _style(ax, title: str, subtitle: str = "") -> None:
    ax.set_facecolor(SURFACE)
    ax.figure.set_facecolor(SURFACE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=INK_SOFT, labelsize=9, length=0)
    heading = title if not subtitle else f"{title}\n{subtitle}"
    ax.set_title(heading, color=INK, fontsize=13, loc="left", pad=16, linespacing=1.5)


def _save(fig, path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)


def burden_by_country(rows: list[dict], path: pathlib.Path) -> None:
    """Το βάρος του τζόγου ως ποσοστό της δαπάνης του νοικοκυριού."""
    data = sorted(rows, key=lambda r: r["burden_pct"])
    labels = [NAMES.get(r["country"], r["country"]) for r in data]
    values = [r["burden_pct"] for r in data]
    colours = [HIGHLIGHT if r["country"] == "EL" else NEUTRAL for r in data]

    fig, ax = plt.subplots(figsize=(8, 9))
    ax.barh(labels, values, color=colours, height=0.62)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("% της συνολικής καταναλωτικής δαπάνης του νοικοκυριού", color=INK_SOFT, fontsize=9)
    for label, value in zip(labels, values):
        weight = "bold" if label == "Ελλάδα" else "normal"
        colour = INK if label == "Ελλάδα" else INK_SOFT
        ax.text(value + 0.03, label, f"{value:.2f}%".replace(".", ","),
                va="center", fontsize=8.5, color=colour, fontweight=weight)
    ax.set_xlim(0, max(values) * 1.16)
    _style(ax, "Πόσο από το νοικοκυριό πάει στον τζόγο",
           "Απώλειες σε τυχερά παίγνια ως ποσοστό όσων ξοδεύει ένα νοικοκυριό, ΕΕ-27")
    _save(fig, path)


def income_vs_gambling(rows: list[dict], fit, path: pathlib.Path) -> None:
    """Το κεντρικό γράφημα: ο τζόγος ανεβαίνει πολύ πιο αργά από το εισόδημα."""
    x = [math.log(r["hce_pc"]) for r in rows]
    y = [math.log(r["ggr_per_capita"]) for r in rows]

    fig, ax = plt.subplots(figsize=(9, 6.5))
    for row, xi, yi in zip(rows, x, y):
        greek = row["country"] == "EL"
        ax.scatter(math.exp(xi), math.exp(yi), s=90 if greek else 48,
                   color=HIGHLIGHT if greek else NEUTRAL,
                   edgecolor=SURFACE, linewidth=1.4, zorder=3 if greek else 2)
        # Επιλεκτικές ετικέτες: η Ελλάδα και τα άκρα. Αν ονοματιστούν και οι 27,
        # οι ετικέτες πέφτουν η μία πάνω στην άλλη και δεν διαβάζεται καμία.
        if row["country"] not in LABELLED:
            continue
        ax.annotate(NAMES.get(row["country"], row["country"]),
                    (math.exp(xi), math.exp(yi)), textcoords="offset points",
                    xytext=(8, 5), fontsize=8.5,
                    color=INK if greek else INK_SOFT,
                    fontweight="bold" if greek else "normal")

    grid_x = [min(x) - 0.05, max(x) + 0.05]
    ax.plot([math.exp(v) for v in grid_x],
            [math.exp(fit.intercept + fit.coefficients[0] * v) for v in grid_x],
            color=HIGHLIGHT, linewidth=2, zorder=1,
            label=f"προσαρμογή: ελαστικότητα {fit.coefficients[0]:.2f}".replace(".", ","))

    # Γραμμή αναφοράς κλίσης 1: αν ο τζόγος ήταν απλώς αναλογικός του εισοδήματος.
    anchor_x, anchor_y = _mean(x), _mean(y)
    ax.plot([math.exp(v) for v in grid_x],
            [math.exp(anchor_y + 1.0 * (v - anchor_x)) for v in grid_x],
            color=INK_SOFT, linewidth=1.4, linestyle=(0, (5, 4)), zorder=1,
            label="αν ο τζόγος ήταν αναλογικός του εισοδήματος (κλίση 1)")

    ax.set_xscale("log")
    ax.set_yscale("log")
    # Απλοί αριθμοί στους άξονες· το "4 x 10^2" δεν διαβάζεται σε εφημερίδα.
    for axis, ticks in ((ax.xaxis, [10000, 15000, 20000, 30000, 40000]),
                        (ax.yaxis, [75, 100, 150, 200, 300, 400, 500])):
        axis.set_major_locator(matplotlib.ticker.FixedLocator(ticks))
        axis.set_minor_locator(matplotlib.ticker.NullLocator())
        axis.set_major_formatter(
            matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", "."))
        )
    ax.grid(True, which="major", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Καταναλωτική δαπάνη νοικοκυριού ανά κάτοικο (€, λογαριθμική κλίμακα)",
                  color=INK_SOFT, fontsize=9)
    ax.set_ylabel("Απώλειες σε τυχερά παίγνια ανά κάτοικο (€, λογ. κλίμακα)",
                  color=INK_SOFT, fontsize=9)
    legend = ax.legend(frameon=False, fontsize=9, loc="upper left")
    for text in legend.get_texts():
        text.set_color(INK_SOFT)
    _style(ax, "Ο τζόγος είναι παλινδρομικός",
           "Διπλάσιο εισόδημα δεν σημαίνει διπλάσιο τζόγο — σημαίνει πολύ λιγότερο")
    _save(fig, path)


def residuals(rows: list[dict], excess: dict[str, float], path: pathlib.Path) -> None:
    """Απόκλιση από την πρόβλεψη, αφού ληφθούν υπόψη εισόδημα και τουρισμός."""
    data = sorted(excess.items(), key=lambda kv: kv[1])
    labels = [NAMES.get(c, c) for c, _ in data]
    values = [v for _, v in data]
    colours = [ABOVE if v > 0 else BELOW for v in values]

    fig, ax = plt.subplots(figsize=(8, 9))
    ax.barh(labels, values, color=colours, height=0.62)
    ax.axvline(0, color=INK_SOFT, linewidth=1.1)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Απόκλιση από το αναμενόμενο, δεδομένων εισοδήματος και τουρισμού (%)",
                  color=INK_SOFT, fontsize=9)
    for label, value in zip(labels, values):
        offset = 1.6 if value >= 0 else -1.6
        ax.text(value + offset, label, f"{value:+.0f}%",
                va="center", ha="left" if value >= 0 else "right",
                fontsize=8.5, color=INK_SOFT,
                fontweight="bold" if label == "Ελλάδα" else "normal")
    span = max(abs(min(values)), abs(max(values))) * 1.3
    ax.set_xlim(-span, span)
    for tick in ax.get_yticklabels():
        if tick.get_text() == "Ελλάδα":
            tick.set_fontweight("bold")
            tick.set_color(INK)
    _style(ax, "Μήπως φταίει η «κουλτούρα»; Όχι.",
           "Αφού ληφθούν υπόψη εισόδημα και τουρισμός, η Ελλάδα ποντάρει όσο ακριβώς αναμένεται")
    _save(fig, path)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)
