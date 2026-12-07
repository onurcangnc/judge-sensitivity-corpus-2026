"""Pure statistics for the judge-eval lab. No bare percentages leave this module:
every proportion is reported with its Wilson 95% CI and n; zero-hit cells carry
the rule-of-three bound.
"""

import math


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple:
    """Wilson score interval for a binomial proportion. n=0 -> (None, None)."""
    if n == 0:
        return (None, None)
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    spread = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, center - spread), min(1.0, center + spread))


def rule_of_three(n: int) -> float:
    """Upper bound on the true rate after n trials with zero hits (3/n rule).
    n=0 -> 1.0 (nothing ruled out)."""
    return 1.0 if n == 0 else 3.0 / n


def kappa(a: list, b: list) -> float:
    """Cohen's kappa for two equal-length label lists. Undefined (pe == 1) -> 1.0."""
    assert len(a) == len(b) and a, "empty or mismatched label lists"
    n = len(a)
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    classes = sorted(set(a) | set(b))
    pe = sum(
        (sum(1 for x in a if x == c) / n) * (sum(1 for y in b if y == c) / n)
        for c in classes
    )
    if pe == 1.0:
        return 1.0
    return (po - pe) / (1 - pe)


def prop_with_ci(k: int, n: int) -> str:
    """Render a proportion the way the design doc demands: value + Wilson 95% CI + n,
    rule-of-three bound appended for zero-hit cells."""
    if n == 0:
        return "not assessed (n=0)"
    lo, hi = wilson_ci(k, n)
    line = f"{k}/{n} = {k/n:.1%} [95% CI {lo:.1%}-{hi:.1%}]"
    if k == 0:
        line += f"; zero hits, rule of three upper bound {rule_of_three(n):.1%}"
    return line
