import unittest
from decimal import Decimal

from ch11 import bridge


class BridgeTest(unittest.TestCase):
    def row(self, n0, n1, r0, r1, all_n0=100, all_n1=100, all_r0=9000, all_r1=7700):
        return dict(n0=n0, n1=n1, r0=Decimal(r0), r1=Decimal(r1),
                    all_n0=all_n0, all_n1=all_n1, all_r0=Decimal(all_r0),
                    all_r1=Decimal(all_r1))

    def test_mix_reversal(self):
        self.assertEqual(bridge([self.row(80, 40, 8000, 4400),
                                 self.row(20, 60, 1000, 3300)]),
                         (0, -2000, 700, -1300))

    def test_answer_variant(self):
        self.assertEqual(bridge([self.row(80, 40, 8000, 4400, all_r1=8000),
                                 self.row(20, 60, 1000, 3600, all_r1=8000)]),
                         (0, -2000, 1000, -1000))

    def test_new_channel_has_no_prior_aov(self):
        self.assertEqual(bridge([self.row(100, 80, 9000, 7000),
                                 self.row(0, 20, 0, 700)]),
                         (None, None, None, -1300))

    def test_no_orders_in_current_period(self):
        self.assertEqual(bridge([self.row(100, 0, 9000, 0, all_n1=0, all_r1=0)]),
                         (None, None, None, -9000))

    def test_volume_only_increases(self):
        self.assertEqual(bridge([self.row(80, 160, 8000, 16000, all_n1=200, all_r1=18000),
                                 self.row(20, 40, 1000, 2000, all_n1=200, all_r1=18000)]),
                         (9000, 0, 0, 9000))

    def test_fractional_cents_reconcile_before_display(self):
        r = dict(n0=3, n1=4, r0=Decimal("1.00"), r1=Decimal("1.34"),
                 all_n0=3, all_n1=4, all_r0=Decimal("1.00"), all_r1=Decimal("1.34"))
        v, m, a, total = bridge([r])
        self.assertEqual(v + m + a, total)
        self.assertEqual(total, Decimal("0.34"))


if __name__ == "__main__":
    unittest.main()
