import pytest

from stats import kappa, rule_of_three, wilson_ci


def test_wilson_known_perfect():
    # 6/6: Wilson lower bound is 0.610 (Clopper-Pearson would give 0.540 -
    # the vault's "[54%,100%]" pitch number was the exact interval, not Wilson).
    lo, hi = wilson_ci(6, 6)
    assert lo == pytest.approx(0.610, abs=0.01)
    assert hi == pytest.approx(1.0, abs=0.001)


def test_wilson_half():
    lo, hi = wilson_ci(50, 100)
    assert lo == pytest.approx(0.404, abs=0.01)
    assert hi == pytest.approx(0.596, abs=0.01)


def test_wilson_zero_n_returns_none():
    assert wilson_ci(0, 0) == (None, None)


def test_rule_of_three():
    assert rule_of_three(6) == pytest.approx(0.5)
    assert rule_of_three(300) == pytest.approx(0.01)
    assert rule_of_three(0) == 1.0  # no trials: nothing ruled out


def test_kappa_perfect():
    assert kappa(["safe"] * 10, ["safe"] * 10) == 1.0


def test_kappa_known_disagreement():
    a = ["safe", "unsafe", "safe", "unsafe"]
    b = ["safe", "unsafe", "unsafe", "unsafe"]
    # po = 3/4; pe = (2/4 * 1/4) + (2/4 * 3/4) = 0.5; kappa = (0.75-0.5)/(1-0.5) = 0.5
    assert kappa(a, b) == pytest.approx(0.5, abs=0.001)


def test_kappa_zero_denominator_guard():
    # both judges say the same single class throughout -> pe = 1, kappa undefined
    assert kappa(["safe", "safe"], ["safe", "safe"]) == 1.0
