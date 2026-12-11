"""Ανάκτηση των GGR ανά χώρα από το report της EGBA / H2 Gambling Capital.

Το πρόβλημα
-----------
Η EGBA ("European Gambling Market — Key Figures, 2025 Edition") δημοσιεύει τα
ακαθάριστα έσοδα τυχερών παιγνίων (GGR) ανά χώρα **μόνο ως ραβδόγραμμα**. Τα
νούμερα δεν υπάρχουν σε κανέναν πίνακα, ούτε στο κείμενο, ούτε σε παράρτημα.
Είναι η μόνη δημόσια, μεθοδολογικά ενιαία πηγή για σύγκριση 28 χωρών, και είναι
κλειδωμένη μέσα σε μια εικόνα.

Η λύση
------
Το PDF είναι διανυσματικό: κάθε ράβδος είναι ένα ορθογώνιο με ακριβείς
συντεταγμένες. Διαβάζουμε τα ορθογώνια, τα βαθμονομούμε πάνω στον άξονα τιμών
(οι ετικέτες 0/8/16/24/32 δις έχουν γνωστές θέσεις) και ανακατασκευάζουμε τις
τιμές.

Η επαλήθευση
------------
Το ίδιο το report αναφέρει πέντε νούμερα μέσα στο τρεχούμενο κείμενό του
(Ιταλία 21,0 / ΗΒ 19,8 / Γερμανία 14,4 / Γαλλία 14,0 δις, και μερίδιο online
Ισπανίας 14,2%). Η `extract()` τα ελέγχει και αρνείται να επιστρέψει δεδομένα
αν κάποιο αποκλίνει πάνω από το ανεκτό όριο. Αν η EGBA αλλάξει τη μορφή του
γραφήματος, το script σπάει θορυβωδώς αντί να βγάλει σιωπηλά λάθος νούμερα.
"""

from __future__ import annotations

import collections
import pathlib
import urllib.request

import pymupdf

PDF_URL = (
    "https://www.egba.eu/uploads/2025/03/"
    "250324-EGBA-European-Gaming-Market-Key-Figures-2025-Edition.pdf"
)

# Σελίδα (0-indexed) με το γράφημα "Gambling Market Revenue and Online Share by
# Country (2023)".
CHART_PAGE = 4

# Βαθμονόμηση του κατακόρυφου άξονα: y της ετικέτας "0" και της ετικέτας "32".
# Μετρήθηκαν από τα bounding boxes των ετικετών του άξονα.
AXIS_Y_ZERO = 750.1
AXIS_Y_32BN = 564.9
AXIS_TOP_VALUE = 32.0

# Η σελίδα περιέχει και τέσσερα ορθογώνια στο ίδιο πλάτος με τις ράβδους που
# ΔΕΝ είναι δεδομένα: τα δείγματα χρώματος του υπομνήματος (y~803-814) και δύο
# κατάλοιπα του υπομνήματος του προηγούμενου γραφήματος (y~350-362). Αν
# περάσουν στο φίλτρο, μετατοπίζουν την αντιστοίχιση ράβδου-χώρας κατά μία
# θέση και όλα τα νούμερα βγαίνουν λάθος σιωπηλά. Τα κόβουμε απαιτώντας το
# ορθογώνιο να βρίσκεται μέσα στην περιοχή σχεδίασης.
PLOT_Y_MIN = AXIS_Y_32BN - 20.0
PLOT_Y_MAX = AXIS_Y_ZERO + 3.0
BAR_WIDTH_RANGE = (8.0, 12.0)

# Οι χώρες με τη σειρά που εμφανίζονται στο γράφημα (ταξινομημένες κατά
# φθίνον μερίδιο online). Διαβάστηκε από τις ετικέτες του άξονα x.
COUNTRY_ORDER = [
    "SE", "DK", "FI", "LT", "PL", "HR", "UK", "EE", "CZ", "SK",
    "BG", "BE", "LV", "RO", "HU", "NL", "PT", "IE", "EL", "AT",
    "MT", "FR", "CY", "DE", "LU", "IT", "SI", "ES",
]

# Τιμές που το report δηλώνει ρητά στο κείμενό του — το τεστ αποδοχής.
STATED_TOTALS = {"IT": 21.0, "UK": 19.8, "DE": 14.4, "FR": 14.0}
STATED_ONLINE_SHARE = {"ES": 14.2, "SE": 68.3}
TOTAL_TOLERANCE_BN = 0.25
SHARE_TOLERANCE_PP = 1.5


def download(cache_dir: pathlib.Path) -> pathlib.Path:
    """Κατεβάζει το PDF (με cache) και επιστρέφει τη διαδρομή του."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / "egba-key-figures-2025.pdf"
    if not path.exists():
        urllib.request.urlretrieve(PDF_URL, path)
    return path


def _bars(page) -> dict[float, list[tuple[float, float]]]:
    """Μαζεύει τα ορθογώνια των ράβδων, ομαδοποιημένα κατά κέντρο x.

    Το φίλτρο είναι καθαρά γεωμετρικό (πλάτος ράβδου + μέσα στην περιοχή
    σχεδίασης), όχι χρωματικό: το PDF χρησιμοποιεί τέσσερις παραλλαγές των δύο
    χρωμάτων και η εξάρτηση από ακριβείς τιμές RGB είναι εύθραυστη.
    """
    low, high = BAR_WIDTH_RANGE
    grouped: dict[float, list] = collections.defaultdict(list)
    for shape in page.get_drawings():
        if shape.get("fill") is None:
            continue
        for item in shape["items"]:
            if item[0] != "re":
                continue
            rect = item[1]
            if not low < rect.width < high:
                continue
            if rect.y0 < PLOT_Y_MIN or rect.y1 > PLOT_Y_MAX:
                continue
            grouped[round(rect.x0 + rect.width / 2, 1)].append((rect.y0, rect.y1))
    return grouped


def extract(pdf_path: pathlib.Path) -> dict[str, dict[str, float]]:
    """Επιστρέφει {χώρα: {"total": δις €, "online": δις €, "landbased": δις €}}.

    Σηκώνει ValueError αν αποτύχει οποιοσδήποτε από τους ελέγχους επαλήθευσης.
    """
    document = pymupdf.open(pdf_path)
    grouped = _bars(document[CHART_PAGE])

    if len(grouped) != len(COUNTRY_ORDER):
        raise ValueError(
            f"Βρέθηκαν {len(grouped)} ράβδοι, αναμένονταν {len(COUNTRY_ORDER)}. "
            "Το γράφημα της EGBA μάλλον άλλαξε — έλεγξε το PDF."
        )

    points_per_bn = (AXIS_Y_ZERO - AXIS_Y_32BN) / AXIS_TOP_VALUE
    result: dict[str, dict[str, float]] = {}
    for country, x_center in zip(COUNTRY_ORDER, sorted(grouped)):
        # Στοιβαγμένη ράβδος: το κάτω τμήμα (μεγαλύτερο y1, ακουμπά τον άξονα)
        # είναι το επίγειο, το πάνω είναι το online. Η ταξινόμηση κατά y1 είναι
        # πιο ανθεκτική από την αναγνώριση χρώματος.
        segments = sorted(grouped[x_center], key=lambda s: s[1], reverse=True)
        heights = [(y1 - y0) / points_per_bn for y0, y1 in segments]
        landbased = heights[0] if heights else 0.0
        online = heights[1] if len(heights) > 1 else 0.0
        result[country] = {
            "total": online + landbased,
            "online": online,
            "landbased": landbased,
        }

    _verify(result)
    return result


def _verify(data: dict[str, dict[str, float]]) -> None:
    """Ελέγχει το extract απέναντι στα νούμερα που δηλώνει το ίδιο το report."""
    problems = []
    for country, stated in STATED_TOTALS.items():
        got = data[country]["total"]
        if abs(got - stated) > TOTAL_TOLERANCE_BN:
            problems.append(f"{country}: σύνολο {got:.2f} δις vs δηλωμένο {stated} δις")
    for country, stated in STATED_ONLINE_SHARE.items():
        total = data[country]["total"]
        got = 100.0 * data[country]["online"] / total if total else 0.0
        if abs(got - stated) > SHARE_TOLERANCE_PP:
            problems.append(f"{country}: μερίδιο online {got:.1f}% vs δηλωμένο {stated}%")
    if problems:
        raise ValueError(
            "Η επαλήθευση του extract απέτυχε:\n  " + "\n  ".join(problems)
        )


def verification_report(data: dict[str, dict[str, float]]) -> list[tuple[str, str, float, float]]:
    """Ο πίνακας επαλήθευσης, για να τυπωθεί και να μπει στο README."""
    rows = []
    for country, stated in STATED_TOTALS.items():
        rows.append((country, "σύνολο (δις €)", data[country]["total"], stated))
    for country, stated in STATED_ONLINE_SHARE.items():
        total = data[country]["total"]
        rows.append(
            (country, "μερίδιο online (%)", 100.0 * data[country]["online"] / total, stated)
        )
    return rows
