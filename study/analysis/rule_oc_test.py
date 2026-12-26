import math

from rule_oc import (
    _bootstrap_counts,
    _clopper_pearson,
    _format_probability,
    claim,
    claim_mixed,
    model_pass,
)


def close(actual, expected):
    assert math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12), (
        actual,
        expected,
    )


def test_clopper_pearson_closed_forms():
    lower, upper = _clopper_pearson(1, 0)
    close(lower, 0.0)
    close(upper, 0.975)

    lower, upper = _clopper_pearson(1, 1)
    close(lower, 0.025)
    close(upper, 1.0)

    lower, upper = _clopper_pearson(2, 1)
    close(lower, 1.0 - math.sqrt(0.975))
    close(upper, math.sqrt(0.975))

    lower, upper = _clopper_pearson(100, 0)
    close(lower, 0.0)
    close(upper, 1.0 - 0.025 ** (1.0 / 100.0))


def test_bootstrap_quantiles_hand_counted():
    assert _bootstrap_counts(10, 10) == (10, 10)
    assert _bootstrap_counts(20, 10) == (6, 14)


def test_model_pass_small_n():
    close(model_pass(1, 0.3, "low", 0.98), 0.7)
    close(model_pass(1, 0.3, "high", 0.02), 0.3)
    close(model_pass(10, 0.25, "high", 0.9), 0.25 ** 10)
    close(model_pass(100, 0.0, "low", 0.04), 1.0)
    close(model_pass(100, 0.0, "low", 0.03), 0.0)
    close(model_pass(20, 0.4, "low", 1.0), 1.0)
    close(model_pass(20, 0.4, "high", 0.0), 1.0)
    close(model_pass(300, 0.05, "low", 0.25), 1.0)


def test_claim_hand_derived():
    assert claim(4, 0.0) == (0.0, 1.0, 0.0)
    assert claim(4, 1.0) == (1.0, 0.0, 0.0)

    holds, fails, opened = claim(4, 0.5)
    close(holds, 5.0 / 16.0)
    close(fails, 11.0 / 16.0)
    close(opened, 0.0)

    holds, fails, opened = claim(2, 0.5)
    close(holds, 0.25)
    close(fails, 0.25)
    close(opened, 0.5)


def test_claim_mixed_hand_derived():
    assert claim_mixed([]) == (0.0, 0.0, 1.0)
    assert claim_mixed([0.0, 1.0, 1.0, 1.0]) == (1.0, 0.0, 0.0)
    assert claim_mixed([0.0, 0.0, 1.0, 1.0]) == (0.0, 1.0, 0.0)

    holds, fails, opened = claim_mixed([0.25, 0.75])
    close(holds, 0.1875)
    close(fails, 0.1875)
    close(opened, 0.625)

    homogeneous = claim(4, 0.2)
    mixed = claim_mixed([0.2] * 4)
    for actual, expected in zip(mixed, homogeneous):
        close(actual, expected)


def test_probability_formatting():
    assert _format_probability(0.0) == "0.0000"
    assert _format_probability(0.00001) == "<0.0001"
    assert _format_probability(0.0001) == "0.0001"
    assert _format_probability(1.0) == "1.0000"


if __name__ == "__main__":
    test_clopper_pearson_closed_forms()
    test_bootstrap_quantiles_hand_counted()
    test_model_pass_small_n()
    test_claim_hand_derived()
    test_claim_mixed_hand_derived()
    test_probability_formatting()
    print("All hand-derived assertion tests passed.")
