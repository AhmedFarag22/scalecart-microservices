import unittest
from decimal import Decimal
from common.logic import order_hash,calculate_total,retry_delay,can_fulfill,heap_top_k

class LogicTests(unittest.TestCase):
    def test_hash_order_independent(self):
        a=[{"product_id":"a","quantity":1},{"product_id":"b","quantity":2}]
        self.assertEqual(order_hash(a),order_hash(list(reversed(a))))
        self.assertNotEqual(order_hash(a),order_hash([{"product_id":"a","quantity":2}]))
    def test_money_precision(self):
        self.assertEqual(calculate_total([{"unit_price":"0.10","quantity":3},{"unit_price":"0.20","quantity":1}]),Decimal("0.50"))
    def test_fulfillment(self):
        self.assertTrue(can_fulfill("UNFULFILLED","PACKED"))
        self.assertTrue(can_fulfill("PACKED","PACKED"))
        self.assertFalse(can_fulfill("UNFULFILLED","SHIPPED"))
        self.assertFalse(can_fulfill("DELIVERED","PACKED"))
    def test_retry_bound(self):
        self.assertGreater(retry_delay(2),retry_delay(1))
        self.assertLessEqual(retry_delay(100),300)
    def test_heap_top_k(self):
        self.assertEqual(heap_top_k(iter([2,8,1,9,3]),2,lambda x:x),[9,8])

if __name__=="__main__":unittest.main()
