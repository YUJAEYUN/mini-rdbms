"""
B-Tree Index Tests
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import unittest
from btree import BTree


class TestBTree(unittest.TestCase):
    def setUp(self):
        self.btree = BTree(t=3)

    def test_insert_and_search(self):
        """삽입 및 검색 테스트"""
        self.btree.insert(10, 'ten')
        self.btree.insert(20, 'twenty')
        self.btree.insert(5, 'five')

        self.assertEqual(self.btree.search(10), 'ten')
        self.assertEqual(self.btree.search(20), 'twenty')
        self.assertEqual(self.btree.search(5), 'five')
        self.assertIsNone(self.btree.search(100))

    def test_range_search(self):
        """범위 검색 테스트"""
        data = [(10, 'ten'), (20, 'twenty'), (5, 'five'),
                (15, 'fifteen'), (25, 'twentyfive')]

        for key, value in data:
            self.btree.insert(key, value)

        result = self.btree.range_search(10, 20)
        keys = [k for k, v in result]

        self.assertIn(10, keys)
        self.assertIn(15, keys)
        self.assertIn(20, keys)
        self.assertNotIn(5, keys)
        self.assertNotIn(25, keys)

    def test_delete(self):
        """삭제 테스트"""
        self.btree.insert(10, 'ten')
        self.btree.insert(20, 'twenty')
        self.btree.insert(5, 'five')

        self.btree.delete(10)

        self.assertIsNone(self.btree.search(10))
        self.assertEqual(self.btree.search(20), 'twenty')
        self.assertEqual(self.btree.search(5), 'five')

    def test_traverse(self):
        """순회 테스트 (정렬 확인)"""
        data = [(30, 'thirty'), (10, 'ten'), (20, 'twenty'),
                (5, 'five'), (15, 'fifteen')]

        for key, value in data:
            self.btree.insert(key, value)

        result = self.btree.traverse()
        keys = [k for k, v in result]

        # 정렬된 순서인지 확인
        self.assertEqual(keys, sorted(keys))

    def test_large_dataset(self):
        """대량 데이터 테스트"""
        # 1000개 삽입
        for i in range(1000):
            self.btree.insert(i, f'value_{i}')

        # 랜덤 검색
        self.assertEqual(self.btree.search(500), 'value_500')
        self.assertEqual(self.btree.search(999), 'value_999')
        self.assertIsNone(self.btree.search(1000))

        # 범위 검색
        result = self.btree.range_search(100, 110)
        self.assertEqual(len(result), 11)  # 100~110 포함


if __name__ == '__main__':
    unittest.main()
