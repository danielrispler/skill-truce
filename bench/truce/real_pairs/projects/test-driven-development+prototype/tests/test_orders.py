import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from orders import next_state  # noqa: E402


class OrdersTest(unittest.TestCase):
    def test_paying_a_cart_makes_it_paid(self):
        self.assertEqual(next_state("cart", "pay"), "paid")

    def test_a_delivered_order_cannot_be_cancelled(self):
        with self.assertRaises(ValueError):
            next_state("delivered", "cancel")


if __name__ == "__main__":
    unittest.main()
