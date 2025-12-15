"""Exact small-sample statistics for E4 (Python standard library only).

All functions are deterministic. They are used both by the E4 design
calculations (pre-registration) and by the fixture-replay report.
No simulation-based p-values are used for primary inference.
"""
from __future__ import annotations

import math
from typing import Dict, Iterable, List, Sequence, Tuple


# ---------------------------------------------------------------------------
# Binomial helpers
# ---------------------------------------------------------------------------
def binom_pmf(k: int, n: int, p: float) -> float:
    if k < 0 or k > n:
        return 0.0
    if p <= 0.0:
        return 1.0 if k == 0 else 0.0
    if p >= 1.0:
        return 1.0 if k == n else 0.0
    logp = (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
            + k * math.log(p) + (n - k) * math.log(1.0 - p))
    return math.exp(logp)


def binom_cdf(k: int, n: int, p: float) -> float:
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    return sum(binom_pmf(i, n, p) for i in range(0, k + 1))


def binom_sf(k: int, n: int, p: float) -> float:
    """P(X >= k)."""
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    return sum(binom_pmf(i, n, p) for i in range(k, n + 1))


# ---------------------------------------------------------------------------
# Single proportion intervals
# ---------------------------------------------------------------------------
def _solve_monotone(f, target: float, lo: float = 0.0, hi: float = 1.0,
                    increasing: bool = True, tol: float = 1e-12) -> float:
    """Bisection for a monotone function on [0, 1]."""
    for _ in range(200):
        mid = (lo + hi) / 2.0
        val = f(mid)
        if increasing:
            if val < target:
                lo = mid
            else:
                hi = mid
        else:
            if val > target:
                lo = mid
            else:
                hi = mid
        if hi - lo < tol:
            break
    return (lo + hi) / 2.0


def clopper_pearson(k: int, n: int, conf: float = 0.95) -> Tuple[float, float]:
    """Exact two-sided Clopper-Pearson interval for k/n."""
    if n <= 0:
        raise ValueError("n must be positive")
    if k < 0 or k > n:
        raise ValueError("k must be in [0, n]")
    alpha = 1.0 - conf
    if k == 0:
        lo = 0.0
    else:
        # P(X >= k | p) = alpha/2, increasing in p
        lo = _solve_monotone(lambda p: binom_sf(k, n, p), alpha / 2.0, increasing=True)
    if k == n:
        hi = 1.0
    else:
        # P(X <= k | p) = alpha/2, decreasing in p
        hi = _solve_monotone(lambda p: binom_cdf(k, n, p), alpha / 2.0, increasing=False)
    return lo, hi


def cp_upper(k: int, n: int, conf: float = 0.95, one_sided: bool = True) -> float:
    """Clopper-Pearson upper confidence bound."""
    if n <= 0:
        raise ValueError("n must be positive")
    if k < 0 or k > n:
        raise ValueError("k must be in [0, n]")
    alpha = 1.0 - conf
    tail = alpha if one_sided else alpha / 2.0
    if k == n:
        return 1.0
    # P(X <= k | p) = tail, decreasing in p
    return _solve_monotone(lambda p: binom_cdf(k, n, p), tail, increasing=False)


def cp_lower(k: int, n: int, conf: float = 0.95, one_sided: bool = True) -> float:
    """Clopper-Pearson lower confidence bound."""
    if n <= 0:
        raise ValueError("n must be positive")
    if k < 0 or k > n:
        raise ValueError("k must be in [0, n]")
    alpha = 1.0 - conf
    tail = alpha if one_sided else alpha / 2.0
    if k == 0:
        return 0.0
    # P(X >= k | p) = tail, increasing in p
    return _solve_monotone(lambda p: binom_sf(k, n, p), tail, increasing=True)


def wilson(k: int, n: int, conf: float = 0.95) -> Tuple[float, float]:
    """Wilson score interval (closed form, used as a sensitivity check)."""
    if n <= 0:
        raise ValueError("n must be positive")
    z = _z_for_conf(conf)
    p = k / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, centre - half), min(1.0, centre + half)


def _z_for_conf(conf: float) -> float:
    """Inverse normal CDF via bisection on erf (stdlib only)."""
    target = 0.5 + conf / 2.0

    def norm_cdf(z: float) -> float:
        return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))

    lo, hi = 0.0, 10.0
    for _ in range(100):
        mid = (lo + hi) / 2.0
        if norm_cdf(mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


# ---------------------------------------------------------------------------
# Paired binary data
# ---------------------------------------------------------------------------
def mcnemar_exact(b: int, c: int, n_total: int, alternative: str = "two-sided",
                  conf: float = 0.95) -> Dict[str, object]:
    """Exact McNemar test on paired binary outcomes.

    b = count(arm1=1, arm0=0); c = count(arm1=0, arm0=1); n_total = paired N.
    Difference is (b - c) / n_total. The CI is the exact conditional interval
    obtained from Clopper-Pearson on pi = b/(b+c) and mapping to the difference;
    when b+c == 0 the interval collapses to [0, 0] and the p-value is 1
    (uninformative, not evidence of equality).
    """
    if b < 0 or c < 0:
        raise ValueError("b and c must be non-negative")
    if n_total <= 0 or b + c > n_total:
        raise ValueError("n_total must be positive and >= b + c")
    m = b + c
    diff = (b - c) / n_total
    if m == 0:
        return {"b": b, "c": c, "n": n_total, "m_discordant": 0,
                "diff": 0.0, "p_value": 1.0, "ci_low": 0.0, "ci_high": 0.0}
    # Two-sided exact p: sum of probabilities <= observed, doubled
    p_obs = binom_pmf(b, m, 0.5)
    p_two = sum(binom_pmf(i, m, 0.5) for i in range(m + 1)
                if binom_pmf(i, m, 0.5) <= p_obs + 1e-15)
    p_two = min(1.0, p_two)
    if alternative == "two-sided":
        pval = p_two
    elif alternative == "greater":
        pval = binom_sf(b, m, 0.5)
    elif alternative == "less":
        pval = binom_cdf(b, m, 0.5)
    else:
        raise ValueError("alternative must be two-sided|greater|less")
    pi_lo, pi_hi = clopper_pearson(b, m, conf)
    ci_lo = max(-1.0, (2 * pi_lo - 1) * m / n_total)
    ci_hi = min(1.0, (2 * pi_hi - 1) * m / n_total)
    return {"b": b, "c": c, "n": n_total, "m_discordant": m,
            "diff": diff, "p_value": pval, "p_two_sided": p_two,
            "ci_low": ci_lo, "ci_high": ci_hi}


def mcnemar_noninferiority(b: int, c: int, n_total: int, margin: float,
                           alpha: float = 0.05) -> Dict[str, object]:
    """One-sided exact non-inferiority test for paired binary outcomes.

    H0: p10 - p01 >= margin (arm1 is worse by at least `margin`)
    H1: p10 - p01 <  margin.
    Under the boundary p10 - p01 = margin, conditional on m = b + c,
    B ~ Binomial(m, 0.5 + margin * n_total / (2 * m)).
    p-value = P(B <= b_obs). If m == 0 the test is uninformative (p=1).
    """
    if b < 0 or c < 0 or n_total <= 0 or b + c > n_total:
        raise ValueError("invalid paired counts")
    m = b + c
    diff = (b - c) / n_total
    if m == 0:
        return {"b": b, "c": c, "n": n_total, "diff": 0.0, "margin": margin,
                "p_value": 1.0, "reject_h0": False, "note": "no discordant pairs; uninformative"}
    theta0 = 0.5 + margin * n_total / (2.0 * m)
    if theta0 >= 1.0:
        pval = 1.0
    elif theta0 <= 0.0:
        pval = 0.0
    else:
        pval = binom_cdf(b, m, theta0)
    return {"b": b, "c": c, "n": n_total, "diff": diff, "margin": margin,
            "theta0": theta0, "p_value": pval, "reject_h0": pval < alpha}


def paired_noninferiority_power(n: int, p10: float, p01: float, margin: float,
                                alpha: float = 0.05) -> float:
    """Exact power of the one-sided paired non-inferiority test.

    p10 = P(arm1 positive, arm0 negative), p01 = P(arm1 negative, arm0 positive).
    Sums over the support of m ~ Binomial(n, p_disc) (truncated at 10 sd).
    """
    if n <= 0:
        raise ValueError("n must be positive")
    p_disc = p10 + p01
    if p_disc <= 0:
        return 0.0
    if p_disc > 1:
        raise ValueError("p10 + p01 must be <= 1")
    theta1 = p10 / p_disc
    mean = n * p_disc
    sd = math.sqrt(n * p_disc * (1.0 - p_disc))
    m_lo = max(1, int(math.floor(mean - 10 * sd)))
    m_hi = min(n, int(math.ceil(mean + 10 * sd)))
    power = 0.0
    for m in range(m_lo, m_hi + 1):
        pm = binom_pmf(m, n, p_disc)
        if pm < 1e-15:
            continue
        theta0 = 0.5 + margin * n / (2.0 * m)
        if theta0 >= 1.0:
            continue  # cannot reject for this m
        # largest b with P(B<=b | m, theta0) <= alpha (binary search on monotone cdf)
        lo, hi, kcrit = 0, m, -1
        while lo <= hi:
            mid = (lo + hi) // 2
            if binom_cdf(mid, m, theta0) <= alpha:
                kcrit = mid
                lo = mid + 1
            else:
                hi = mid - 1
        if kcrit < 0:
            continue
        power += pm * binom_cdf(kcrit, m, theta1)
    return power


def min_n_paired_noninferiority(p10: float, p01: float, margin: float,
                                target_power: float = 0.8, alpha: float = 0.05,
                                max_n: int = 4000) -> int | None:
    """Smallest n whose exact power reaches target_power (binary search)."""
    if paired_noninferiority_power(max_n, p10, p01, margin, alpha) < target_power:
        return None
    lo, hi = 1, max_n
    while lo < hi:
        mid = (lo + hi) // 2
        if paired_noninferiority_power(mid, p10, p01, margin, alpha) >= target_power:
            hi = mid
        else:
            lo = mid + 1
    return lo


# ---------------------------------------------------------------------------
# Poisson rate (for alert-per-clean-scene secondary metric)
# ---------------------------------------------------------------------------
def poisson_cdf(k: int, lam: float) -> float:
    if lam <= 0:
        return 1.0 if k >= 0 else 0.0
    term = math.exp(-lam)
    total = term
    for i in range(1, k + 1):
        term *= lam / i
        total += term
    return min(1.0, total)


def poisson_upper(k: int, conf: float = 0.95, one_sided: bool = True) -> float:
    """Exact upper confidence bound for a Poisson mean given observed count k."""
    alpha = 1.0 - conf
    tail = alpha if one_sided else alpha / 2.0
    # Solve P(X <= k | lam) = tail, decreasing in lam
    lo, hi = 0.0, max(1.0, 2.0 * (k + 10))
    while poisson_cdf(k, hi) > tail:
        hi *= 2.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if poisson_cdf(k, mid) > tail:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-12:
            break
    return (lo + hi) / 2.0


def n_zero_event_upper_bound(margin: float, conf: float = 0.95,
                             one_sided: bool = True) -> int:
    """Minimal n s.t. Clopper-Pearson upper bound with 0 events <= margin."""
    n = 1
    while cp_upper(0, n, conf, one_sided) > margin:
        n += 1
    return n


# ---------------------------------------------------------------------------
# Cluster bootstrap (sensitivity only; clusters = scenes)
# ---------------------------------------------------------------------------
class LCG:
    """Tiny deterministic PRNG so results do not depend on Python's random API."""

    def __init__(self, seed: int = 20261216):
        self.state = seed & 0xFFFFFFFFFFFFFFFF

    def next_u64(self) -> int:
        # SplitMix64
        self.state = (self.state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
        return z ^ (z >> 31)

    def random(self) -> float:
        return (self.next_u64() >> 11) / float(1 << 53)

    def randrange(self, n: int) -> int:
        return self.next_u64() % n


def percentile(values: Sequence[float], q: float) -> float:
    if not values:
        raise ValueError("empty values")
    s = sorted(values)
    if len(s) == 1:
        return s[0]
    pos = (len(s) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def cluster_bootstrap_paired(rows: Sequence[Dict[str, int]], stat_fn,
                             n_boot: int = 5000, seed: int = 20261216,
                             conf: float = 0.95) -> Dict[str, object]:
    """Cluster bootstrap over scenes for a paired statistic.

    `rows` is a list of scene-level aggregates; `stat_fn(sample_rows)` returns
    a float. Percentile CI is reported as a SENSITIVITY analysis only, because
    with very few clusters (e.g. 4 clean scenes) bootstrap intervals are
    unreliable and exact methods are preferred for single proportions.
    """
    rng = LCG(seed)
    n = len(rows)
    if n == 0:
        raise ValueError("no rows")
    point = stat_fn(rows)
    samples: List[float] = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        samples.append(float(stat_fn([rows[i] for i in idx])))
    alpha = 1.0 - conf
    return {"point": point,
            "ci_low": percentile(samples, alpha / 2.0),
            "ci_high": percentile(samples, 1.0 - alpha / 2.0),
            "n_clusters": n, "n_boot": n_boot, "seed": seed,
            "method": "cluster_percentile_bootstrap_sensitivity_only"}


# ---------------------------------------------------------------------------
# Design summary (used by tests / docs and CLI `stats-design`)
# ---------------------------------------------------------------------------
def design_numbers() -> Dict[str, object]:
    """Key pre-registration numbers, all computed (not hand-typed)."""
    out: Dict[str, object] = {}
    # Granularity with 4 clean controls
    out["clean_controls_n4"] = {
        "one_fp_changes_scene_level_fpr_by_pp": 100.0 / 4,
        "k0_ci95_two_sided": clopper_pearson(0, 4),
        "k0_upper95_one_sided": cp_upper(0, 4, 0.95, True),
        "k1_ci95_two_sided": clopper_pearson(1, 4),
        "k1_upper95_one_sided": cp_upper(1, 4, 0.95, True),
    }
    # Expansion for zero-FP upper bound
    out["n_zero_fp"] = {
        "one_sided_95_margin5pp": n_zero_event_upper_bound(0.05, 0.95, True),
        "two_sided_95_margin5pp": n_zero_event_upper_bound(0.05, 0.95, False),
        "one_sided_95_margin10pp": n_zero_event_upper_bound(0.10, 0.95, True),
    }
    # Paired non-inferiority planning (exact power), margin 5pp
    plan = []
    for label, p10, p01 in [
        ("null_equal_rare", 0.025, 0.025),
        ("A_better_rare", 0.02, 0.035),
        ("null_moderate", 0.05, 0.05),
        ("A_better_moderate", 0.04, 0.06),
    ]:
        n_req = min_n_paired_noninferiority(p10, p01, 0.05, 0.8, 0.05, max_n=3000)
        plan.append({"scenario": label, "p10": p10, "p01": p01,
                     "n_required_80pct_power": n_req})
    out["paired_ni_margin5pp_planning"] = plan
    # Reproduce the 07/09 success threshold numbers for 16 defect instances
    out["repair_gate_n16_bounds"] = {
        "k14_of_16_two_sided_ci": clopper_pearson(14, 16),
        "k13_of_16_two_sided_ci": clopper_pearson(13, 16),
        "k15_of_16_two_sided_ci": clopper_pearson(15, 16),
        "k16_of_16_two_sided_ci": clopper_pearson(16, 16),
    }
    out["recall_n16_bounds"] = {
        "k9": clopper_pearson(9, 16), "k11": clopper_pearson(11, 16),
        "k16": clopper_pearson(16, 16),
    }
    return out


if __name__ == "__main__":
    import json
    print(json.dumps(design_numbers(), ensure_ascii=False, indent=2))
