import unittest

from pricing import order_total


class OrderTotalTest(unittest.TestCase):
    def test_small_orders_pay_full_price(self):
        self.assertEqual(order_total(3, 5.0), 15.0)

    def test_large_orders_get_the_bulk_discount(self):
        self.assertEqual(order_total(20, 5.0), 90.0)


if __name__ == "__main__":
    unittest.main()
