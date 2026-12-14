from datetime import date
from decimal import Decimal as D

import pytest

from claims.slices.rules.service import Excess, payout, waiting_period_passed


def test_fixed_excess_is_deducted():
    assert payout(D("10000"), Excess(fixed=D("2500")), limit=D("50000")).amount == D("7500.00")


def test_percentage_excess_uses_minimum_when_higher():
    # 10% of R10,000 is R1,000; the policy minimum of R2,500 applies.
    p = payout(D("10000"), Excess(percent=D("10"), minimum=D("2500")), limit=D("50000"))
    assert (p.excess, p.amount) == (D("2500.00"), D("7500.00"))


def test_percentage_excess_when_above_minimum():
    p = payout(D("40000"), Excess(percent=D("10"), minimum=D("2500")), limit=D("100000"))
    assert (p.excess, p.amount) == (D("4000.00"), D("36000.00"))


def test_limit_caps_payout_after_excess():
    p = payout(D("80000"), Excess(fixed=D("5000")), limit=D("50000"))
    assert p.amount == D("50000.00") and p.capped


def test_claim_below_excess_pays_nothing():
    assert payout(D("1500"), Excess(fixed=D("2500")), limit=D("50000")).amount == D("0.00")


def test_cents_round_half_up():
    assert payout(D("1000.05"), Excess(percent=D("10")), limit=D("5000")).excess == D("100.01")


@pytest.mark.parametrize("bad", [D("-1"), D("NaN")])
def test_rejects_invalid_claim_amount(bad):
    with pytest.raises(ValueError):
        payout(bad, Excess(fixed=D("0")), limit=D("1000"))


def test_excess_needs_exactly_one_kind():
    with pytest.raises(ValueError):
        Excess()
    with pytest.raises(ValueError):
        Excess(fixed=D("1"), percent=D("5"))


def test_waiting_period_counts_calendar_days():
    start = date(2026, 1, 1)
    assert not waiting_period_passed(start, incident=date(2026, 1, 30), days=30)
    assert waiting_period_passed(start, incident=date(2026, 1, 31), days=30)


def test_incident_before_cover_started_fails():
    assert not waiting_period_passed(date(2026, 3, 1), incident=date(2026, 2, 28), days=0)
