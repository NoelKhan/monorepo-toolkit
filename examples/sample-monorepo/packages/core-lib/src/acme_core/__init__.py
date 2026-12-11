"""Money helpers shared by Acme services."""


def cents(amount: float) -> int:
    """Dollars to whole cents, rounding half up."""
    return int(round(amount * 100))
