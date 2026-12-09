from decimal import Decimal, ROUND_HALF_UP

FEE_RATE = Decimal("0.03")      # 3% of the amount
MIN_FEE = Decimal("2.00")       # minimum fee in USD
CENT = Decimal("0.01")


def calculate_fee(amount) -> Decimal:
    """Return the fee in USD: 3% of amount, minimum 2.00, rounded to cents.

    Uses Decimal (not float) so money maths is exact. Floats are converted
    via str() so 66.67 stays 66.67.
    """
    amount = Decimal(str(amount))
    if amount <= 0:
        raise ValueError("amount must be greater than 0")
    fee = max(amount * FEE_RATE, MIN_FEE)
    return fee.quantize(CENT, rounding=ROUND_HALF_UP)
