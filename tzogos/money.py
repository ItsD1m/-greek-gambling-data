"""Ακολούθησε το χρήμα: από τις απώλειες των παικτών στα ορατά deals.

Το επιχείρημα είναι μια λογιστική ταυτότητα, όχι εκτίμηση. Το GGR δεν είναι
τζίρος και δεν είναι «κάποιοι κερδίζουν, κάποιοι χάνουν»: είναι το ποσό που
μπήκε και δεν ξαναβγήκε, αφού πληρώθηκε κάθε κέρδος σε κάθε νικητή. Είναι
ταυτόχρονα η ζημιά των παικτών και το έσοδο των εταιρειών — το ίδιο νούμερο,
ιδωμένο από τις δύο πλευρές του ταμείου.

Από αυτό το έσοδο πληρώνονται οι χορηγίες, οι φανέλες και τα ονόματα των
γηπέδων. Αυτό το module μεταφράζει το ένα στο άλλο.
"""

from __future__ import annotations

from dataclasses import dataclass

HOURS_PER_YEAR = 365 * 24


@dataclass(frozen=True)
class Deal:
    """Μια τεκμηριωμένη χορηγία. Κάθε πεδίο πρέπει να στέκει σε έλεγχο."""

    sponsor: str
    recipient: str
    what: str
    total_eur: float
    years: int
    announced: str
    source: str

    @property
    def per_year_eur(self) -> float:
        return self.total_eur / self.years


# Μόνο ό,τι έχει επιβεβαιωθεί από δημοσίευμα με ημερομηνία. Ο πλήρης χάρτης
# των χορηγιών στον ελληνικό αθλητισμό δεν έχει συγκεντρωθεί ακόμη· ό,τι
# προστίθεται εδώ χρειάζεται πηγή, αλλιώς δεν μπαίνει.
DEALS = [
    Deal(
        sponsor="Novibet",
        recipient="ΠΑΕ Παναθηναϊκός",
        what="δικαιώματα εμπορικής ονομασίας του γηπέδου στον Βοτανικό",
        total_eur=50_000_000,
        years=7,
        announced="2026-11-12",
        source="Ναυτεμπορική, «Συμφωνία-μαμούθ 50 εκατ. ευρώ με τη Novibet για το γήπεδο στον Βοτανικό»",
    ),
]


@dataclass(frozen=True)
class Scale:
    """Οι απώλειες των παικτών, σε μονάδες που καταλαβαίνει ο καθένας."""

    ggr_eur: float
    population: int
    net_annual_wage_eur: float
    year: int

    @property
    def per_day(self) -> float:
        return self.ggr_eur / 365

    @property
    def per_hour(self) -> float:
        return self.ggr_eur / HOURS_PER_YEAR

    @property
    def per_minute(self) -> float:
        return self.per_hour / 60

    @property
    def per_resident(self) -> float:
        return self.ggr_eur / self.population

    @property
    def annual_wages(self) -> float:
        """Πόσοι εργαζόμενοι δουλεύουν έναν χρόνο για να καλυφθούν οι απώλειες."""
        return self.ggr_eur / self.net_annual_wage_eur

    def hours_to_fund(self, amount_eur: float) -> float:
        """Πόσες ώρες απωλειών χρειάζονται για να πληρωθεί ένα ποσό."""
        return amount_eur / self.per_hour

    def wages_to_fund(self, amount_eur: float) -> float:
        return amount_eur / self.net_annual_wage_eur


def hold_rates(ggr_eur: float, turnover_eur: float | None,
               stakes_eur: float | None) -> dict[str, float | None]:
    """Το ποσοστό που κρατάει το σύστημα, στις δύο βάσεις που δημοσιεύονται.

    `turnover` = αναμορφωμένος τζίρος (χωρίς ανακύκλωση εντός συνεδρίας)·
    `stakes` = όλα τα πονταρίσματα. Η πρώτη βάση απαντά «τι απέγιναν τα λεφτά
    που κατέθεσα», η δεύτερη «πόσο μου κοστίζει κάθε πονταρισμα».
    """
    return {
        "on_turnover_pct": 100.0 * ggr_eur / turnover_eur if turnover_eur else None,
        "on_stakes_pct": 100.0 * ggr_eur / stakes_eur if stakes_eur else None,
    }


def erosion(hold_pct: float, rounds: int = 20) -> list[float]:
    """Τι μένει από 100 ευρώ αν τα ξαναπαίξεις ξανά και ξανά.

    Δεν είναι κορώνα-γράμματα, είναι διάβρωση: κάθε γύρος αφαιρεί το ίδιο
    ποσοστό από ό,τι έχει απομείνει.
    """
    keep = 1.0 - hold_pct / 100.0
    return [100.0 * keep ** n for n in range(rounds + 1)]


def half_life(hold_pct: float) -> float:
    """Σε πόσους γύρους ανακύκλωσης μένει ο μισός αρχικός λογαριασμός."""
    from math import log

    keep = 1.0 - hold_pct / 100.0
    return log(0.5) / log(keep)


def addiction_counts(adults: int, playing_pct: float,
                     addiction_pct_of_players: float) -> dict[str, float]:
    """Από τα ποσοστά της ΕΕΕΠ σε ανθρώπους.

    Προσοχή στη διατύπωση της έκθεσης: το 3% αφορά τους ΠΑΙΚΤΕΣ, όχι τον
    ενήλικο πληθυσμό. Η σύγχυση των δύο αλλάζει το νούμερο κατά 40%.
    """
    players = adults * playing_pct / 100.0
    return {
        "adults": adults,
        "players": players,
        "addicted": players * addiction_pct_of_players / 100.0,
    }
