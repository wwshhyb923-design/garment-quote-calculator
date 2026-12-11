from __future__ import annotations

import unittest

from src.quote import Bom, QuoteInput, cost_breakdown, margin_at, quote_price, sensitivity


def make(**kw):
    bom = Bom(
        fabric_usage_m=kw.get("usage", 1.6),
        fabric_price_per_m=kw.get("price", 22.0),
        pattern=kw.get("pattern", "plain"),
        accessories={"扣": 6.5},
        labor_per_piece=kw.get("labor", 18.0),
        outsourced=kw.get("outsourced", False),
    )
    return QuoteInput(
        bom=bom,
        quantity=kw.get("qty", 1000),
        freight_per_shipment=kw.get("freight", 0.0),
        duty_rate=kw.get("duty", 0.0),
        exchange_rate=kw.get("fx", 7.1),
        target_margin=kw.get("margin", 0.25),
    )


class TestCost(unittest.TestCase):
    def test_fabric_includes_wastage(self):
        c = cost_breakdown(make(usage=1.0, price=10.0, pattern="plain"))
        self.assertAlmostEqual(c["面料"], 10.0 * 1.08, places=2)

    def test_check_pattern_costs_more_than_plain(self):
        plain = cost_breakdown(make(pattern="plain"))["面料"]
        check = cost_breakdown(make(pattern="check"))["面料"]
        self.assertGreater(check, plain)

    def test_outsourcing_adds_management_fee(self):
        self_ = cost_breakdown(make(outsourced=False))["加工费"]
        out = cost_breakdown(make(outsourced=True))["加工费"]
        self.assertAlmostEqual(out, self_ * 1.12, places=2)

    def test_freight_spread_over_quantity(self):
        c = cost_breakdown(make(qty=100, freight=1000))
        self.assertAlmostEqual(c["物流"], 10.0, places=2)


class TestQuote(unittest.TestCase):
    def test_margin_is_realised(self):
        inp = make(margin=0.25)
        q = quote_price(inp)
        self.assertAlmostEqual(margin_at(inp, q["fob_cny"]), 0.25, places=4)

    def test_duty_raises_price(self):
        no_duty = quote_price(make(duty=0.0))["fob_cny"]
        with_duty = quote_price(make(duty=0.12))["fob_cny"]
        self.assertGreater(with_duty, no_duty)

    def test_margin_plus_duty_over_one_raises(self):
        with self.assertRaises(ValueError):
            quote_price(make(margin=0.9, duty=0.2))

    def test_discount_lowers_margin_and_flags_approval(self):
        rows = sensitivity(make(margin=0.25), [0.0, 0.25])
        self.assertEqual(rows[0]["实际毛利率"], "25.0%")
        self.assertEqual(rows[0]["是否需审批"], "否")
        # 降 25% 价格后毛利率已跌破 15% 红线，必须走审批
        self.assertEqual(rows[1]["是否需审批"], "是")


if __name__ == "__main__":
    unittest.main()
