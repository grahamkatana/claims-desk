"""Deterministic claim maths. The model never computes money or dates; these functions do."""
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def _money(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Excess:
    """Either a fixed rand amount, or a percentage of the claim with an optional minimum."""
    fixed: Decimal | None = None
    percent: Decimal | None = None
    minimum: Decimal = Decimal("0")

    def __post_init__(self):
        if (self.fixed is None) == (self.percent is None):
            raise ValueError("excess needs exactly one of fixed or percent")

    def of(self, claim: Decimal) -> Decimal:
        if self.fixed is not None:
            return _money(self.fixed)
        return _money(max(claim * self.percent / 100, self.minimum))


@dataclass(frozen=True)
class Payout:
    claimed: Decimal
    excess: Decimal
    amount: Decimal
    capped: bool


def payout(claim: Decimal, excess: Excess, limit: Decimal) -> Payout:
    if not claim.is_finite() or claim < 0:
        raise ValueError("claim amount must be a non-negative number")
    ex = excess.of(claim)
    after = max(claim - ex, Decimal("0"))
    return Payout(claimed=_money(claim), excess=ex, amount=_money(min(after, limit)), capped=after > limit)


def waiting_period_passed(cover_start: date, incident: date, days: int) -> bool:
    """True when the incident falls on or after cover_start + days (calendar days)."""
    return incident >= cover_start and (incident - cover_start).days >= days
