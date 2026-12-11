"""Εξαγωγή των επίσημων αριθμών από την Ετήσια Απολογιστική Έκθεση της ΕΕΕΠ.

Η έκθεση υποβάλλεται στη Βουλή και είναι η αυθεντική πηγή για την ελληνική
αγορά. Δύο παγίδες:

1. Το `pdftotext` επιστρέφει τα ελληνικά ως κενά — η ενσωματωμένη Verdana
   είναι subset χωρίς χρήσιμο ToUnicode. Το PyMuPDF τα διαβάζει κανονικά.
   Αν κάποιος αναπαράγει την ανάλυση με άλλο εργαλείο και δει άδειο κείμενο,
   δεν φταίει η έκθεση.
2. Τα νούμερα είναι μέσα σε τρεχούμενες προτάσεις, όχι σε πίνακες. Τα
   τραβάμε με regex πάνω στη διατύπωση και επαληθεύουμε ότι βρέθηκαν όλα.
"""

from __future__ import annotations

import pathlib
import re
import urllib.request

import pymupdf

REPORT_URL = "https://hgc.gov.gr/wp-content/uploads/2014/06/AnnualReport2024GR.pdf"
REPORT_YEAR = 2024

# Κάθε δείκτης: (regex, μετατροπή, τι σημαίνει). Το regex δουλεύει πάνω στο
# κείμενο ολόκληρης της έκθεσης με τα κενά κανονικοποιημένα.
PATTERNS = {
    "ggr_total_eur": (
        r"συνολικά ακαθάριστα έσοδα \(GGR\) ανήλθαν σε ([\d.]+) εκ",
        lambda s: float(s.replace(".", "")) * 1e6,
        "Συνολικά μικτά κέρδη των εταιρειών — οι καθαρές απώλειες των παικτών",
    ),
    "adults_playing_pct": (
        r"το (\d+)% του ενήλικου πληθυσμού της χώρας παίζει",
        float,
        "Ποσοστό ενηλίκων που συμμετέχει σε τυχερά παίγνια",
    ),
    "illegal_players_pct": (
        r"το (\d+)% παίζει στα παράνομα δίκτυα",
        float,
        "Ποσοστό ενηλίκων που παίζει σε παράνομα δίκτυα",
    ),
    "addiction_pct_of_players": (
        r"Ένα (\d+)% περίπου των παικτών αναπτύσσει επικίνδυνο εθισμό",
        float,
        "Ποσοστό ΠΑΙΚΤΩΝ (όχι ενηλίκων) με επικίνδυνο εθισμό",
    ),
    "self_exclusion_requests": (
        r"διαχειρίστηκε συνολικά εννέα \((\d+)\) αιτήσεις παικτών για αποκλεισμό",
        float,
        "Αιτήσεις αποκλεισμού αόριστης διάρκειας που διαχειρίστηκε η ΕΕΕΠ μέσα στη χρονιά",
    ),
    "illegal_staked_eur": (
        r"σε μη αδειοδοτημένο περιβάλλον\s+([\d,]+) δισεκατομμύρια ευρώ",
        lambda s: float(s.replace(",", ".")) * 1e9,
        "Ποσά που παίχτηκαν σε παράνομο περιβάλλον",
    ),
    "illegal_won_back_eur": (
        r"κερδήθηκαν και εισπράχθηκαν κατά δήλωση ([\d,]+) εκατομμύρια ευρώ",
        lambda s: float(s.replace(",", ".")) * 1e6,
        "Όσα δήλωσαν οι παίκτες ότι εισέπραξαν από το παράνομο δίκτυο",
    ),
    "feel_winners_pct": (
        r"το (\d+,\d+)% νιώθουν ότι είναι κερδισμένοι ή μάλλον\s+κερδισμένοι",
        lambda s: float(s.replace(",", ".")),
        "Ποσοστό παικτών που αισθάνονται κερδισμένοι",
    ),
    "feel_losers_pct": (
        r"Περίπου το (\d+,\d+)% των παικτών .{0,80}?νιώθουν πως\s+είναι χαμένοι",
        lambda s: float(s.replace(",", ".")),
        "Ποσοστό παικτών που αισθάνονται χαμένοι",
    ),
}


def download(cache_dir: pathlib.Path) -> pathlib.Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"eeep-annual-report-{REPORT_YEAR}.pdf"
    if not path.exists():
        urllib.request.urlretrieve(REPORT_URL, path)
    return path


def read_text(pdf_path: pathlib.Path) -> str:
    """Όλο το κείμενο της έκθεσης ως μία γραμμή.

    Οι προτάσεις σπάνε σε αλλαγές γραμμής σε απρόβλεπτα σημεία — ακόμη και
    ανάμεσα στο άρθρο και τον αριθμό («το \\n60%»). Ισοπεδώνουμε κάθε
    whitespace σε ένα κενό ώστε τα regex να δουλεύουν πάνω σε προτάσεις.
    """
    document = pymupdf.open(pdf_path)
    raw = " ".join(page.get_text() for page in document)
    if "ΕΕΕΠ" not in raw:
        raise ValueError(
            "Δεν διαβάστηκαν ελληνικά από την έκθεση. Αν τρέχεις με άλλον "
            "extractor αντί για PyMuPDF, πιθανότατα φταίει το subset font."
        )
    return re.sub(r"\s+", " ", raw)


def extract(pdf_path: pathlib.Path) -> dict[str, float]:
    """Τραβά τους επίσημους αριθμούς. Σηκώνει ValueError αν λείπει κάποιος."""
    text = read_text(pdf_path)
    values: dict[str, float] = {}
    missing = []
    for name, (pattern, convert, _) in PATTERNS.items():
        match = re.search(pattern, text, re.DOTALL)
        if match is None:
            missing.append(name)
            continue
        values[name] = convert(match.group(1))
    if missing:
        raise ValueError(
            "Δεν βρέθηκαν στην έκθεση: " + ", ".join(missing) +
            ". Η διατύπωση μάλλον άλλαξε σε νεότερη έκδοση — έλεγξε το PDF."
        )
    _sanity_check(values)
    return values


def _sanity_check(values: dict[str, float]) -> None:
    """Χονδρικά όρια: πιάνουν λάθος parse, όχι λάθος δεδομένα."""
    problems = []
    if not 1e9 < values["ggr_total_eur"] < 1e10:
        problems.append(f"GGR εκτός ορίων: {values['ggr_total_eur']:,.0f}")
    if not 0 < values["adults_playing_pct"] <= 100:
        problems.append("ποσοστό συμμετοχής εκτός 0-100")
    if values["illegal_won_back_eur"] >= values["illegal_staked_eur"]:
        problems.append("τα κέρδη του παράνομου δικτύου ξεπερνούν τα πονταρίσματα")
    if problems:
        raise ValueError("Αποτυχία ελέγχου: " + "; ".join(problems))


def describe(name: str) -> str:
    return PATTERNS[name][2]
