from decimal import Decimal

import pytest

from app.fees import calculate_fee


@pytest.mark.parametrize(
    "amount, expected",
    [
        (10.00, "2.00"),     # brief's cases
        (50.00, "2.00"),
        (66.67, "2.00"),
        (100.00, "3.00"),
        (1000.00, "30.00"),
        (66.66, "2.00"),     # 3% = 1.9998 -> minimum applies
        (66.67, "2.00"),
        (70, "2.10"),        # just above the minimum threshold
        (333.33, "10.00"),   # 9.9999 -> rounds to cents, not whole dollars
        (150.50, "4.52"),    # 4.515 -> rounds half up
        ("250", "7.50"),     # string input
    ],
)
def test_fee_matches_expected(amount, expected):
    assert calculate_fee(amount) == Decimal(expected)


def test_fee_keeps_cents():
    # the old code used round(fee) which dropped the cents
    assert calculate_fee(250) == Decimal("7.50")


@pytest.mark.parametrize("bad", [0, -5])
def test_fee_rejects_non_positive(bad):
    with pytest.raises(ValueError):
        calculate_fee(bad)
