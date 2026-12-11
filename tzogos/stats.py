"""Στατιστικά χωρίς εξαρτήσεις: OLS, Spearman, permutation tests, Holm.

Όλα υλοποιημένα με τη στοιχειώδη άλγεβρα ώστε το repo να τρέχει με σκέτη
Python. Οι έλεγχοι σημαντικότητας γίνονται με permutation και όχι με πίνακες
κατανομών: n=27 χώρες, οι ασυμπτωτικές προσεγγίσεις δεν είναι αξιόπιστες.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

PERMUTATIONS = 20000


@dataclass
class Fit:
    """Αποτέλεσμα παλινδρόμησης."""

    intercept: float
    coefficients: list[float]
    std_errors: list[float]
    r_squared: float
    residuals: list[float]
    fitted: list[float]
    n: int

    def t_against(self, index: int, value: float) -> float:
        return (self.coefficients[index] - value) / self.std_errors[index]


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def ols(predictors: list[list[float]], y: list[float]) -> Fit:
    """OLS με 1 ή 2 παλινδρομητές (κλειστός τύπος, χωρίς numpy)."""
    n = len(y)
    k = len(predictors)
    if k not in (1, 2):
        raise ValueError("υποστηρίζονται 1 ή 2 παλινδρομητές")

    means = [_mean(x) for x in predictors]
    y_mean = _mean(y)
    centred = [[v - m for v in x] for x, m in zip(predictors, means)]
    y_centred = [v - y_mean for v in y]

    if k == 1:
        sxx = sum(v * v for v in centred[0])
        beta = [sum(a * b for a, b in zip(centred[0], y_centred)) / sxx]
        variance_factors = [1.0 / sxx]
    else:
        s11 = sum(v * v for v in centred[0])
        s22 = sum(v * v for v in centred[1])
        s12 = sum(a * b for a, b in zip(centred[0], centred[1]))
        s1y = sum(a * b for a, b in zip(centred[0], y_centred))
        s2y = sum(a * b for a, b in zip(centred[1], y_centred))
        det = s11 * s22 - s12 * s12
        beta = [(s22 * s1y - s12 * s2y) / det, (s11 * s2y - s12 * s1y) / det]
        variance_factors = [s22 / det, s11 / det]

    fitted = [y_mean + sum(b * c[i] for b, c in zip(beta, centred)) for i in range(n)]
    residuals = [a - b for a, b in zip(y, fitted)]
    sse = sum(r * r for r in residuals)
    sst = sum(v * v for v in y_centred)
    sigma2 = sse / (n - k - 1)

    return Fit(
        intercept=y_mean - sum(b * m for b, m in zip(beta, means)),
        coefficients=beta,
        std_errors=[math.sqrt(sigma2 * f) for f in variance_factors],
        r_squared=1 - sse / sst,
        residuals=residuals,
        fitted=fitted,
        n=n,
    )


def bootstrap_ci(x: list[float], y: list[float], draws: int = 10000, seed: int = 11):
    """Διάστημα εμπιστοσύνης 95% για την κλίση, με bootstrap ζευγών."""
    rng = random.Random(seed)
    n = len(y)
    slopes = []
    for _ in range(draws):
        idx = [rng.randrange(n) for _ in range(n)]
        xs = [x[i] for i in idx]
        if len(set(xs)) < 2:
            continue
        slopes.append(ols([xs], [y[i] for i in idx]).coefficients[0])
    slopes.sort()
    lower = slopes[int(0.025 * len(slopes))]
    upper = slopes[int(0.975 * len(slopes))]
    share_at_or_above_one = sum(1 for s in slopes if s >= 1.0) / len(slopes)
    return lower, upper, share_at_or_above_one


def _ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    for position, index in enumerate(order):
        ranks[index] = position + 1
    return ranks


def pearson(x: list[float], y: list[float]) -> float:
    mx, my = _mean(x), _mean(y)
    sx = math.sqrt(sum((v - mx) ** 2 for v in x))
    sy = math.sqrt(sum((v - my) ** 2 for v in y))
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


def spearman(x: list[float], y: list[float]) -> float:
    return pearson(_ranks(x), _ranks(y))


def permutation_p(x: list[float], y: list[float], seed: int = 7) -> float:
    """Αμφίπλευρο p για τον Spearman, με ανακάτεμα του y."""
    rng = random.Random(seed)
    observed = abs(spearman(x, y))
    shuffled = list(y)
    hits = 0
    for _ in range(PERMUTATIONS):
        rng.shuffle(shuffled)
        if abs(spearman(x, shuffled)) >= observed:
            hits += 1
    return (hits + 1) / (PERMUTATIONS + 1)


def holm(p_values: dict[str, float]) -> dict[str, float]:
    """Διόρθωση Holm-Bonferroni — ελέγχει το family-wise error rate.

    Χωρίς αυτό, το να δοκιμάσεις επτά κοινωνικοοικονομικούς δείκτες και να
    αναφέρεις τον καλύτερο είναι p-hacking.
    """
    ordered = sorted(p_values.items(), key=lambda kv: kv[1])
    m = len(ordered)
    adjusted: dict[str, float] = {}
    running = 0.0
    for i, (name, p) in enumerate(ordered):
        running = min(1.0, max(running, (m - i) * p))
        adjusted[name] = running
    return adjusted


def group_difference_p(
    values: list[float], in_group: list[bool], seed: int = 5
) -> tuple[float, float]:
    """Διαφορά μέσων δύο ομάδων και permutation p."""
    rng = random.Random(seed)
    group = [v for v, flag in zip(values, in_group) if flag]
    rest = [v for v, flag in zip(values, in_group) if not flag]
    observed = _mean(group) - _mean(rest)
    pool = list(values)
    k = len(group)
    hits = 0
    for _ in range(PERMUTATIONS):
        rng.shuffle(pool)
        if abs(_mean(pool[:k]) - _mean(pool[k:])) >= abs(observed):
            hits += 1
    return observed, (hits + 1) / (PERMUTATIONS + 1)
