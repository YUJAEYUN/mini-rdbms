"""
Database Integration Tests
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import unittest
import shutil
from database import MiniRDBMS


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.db_dir = './test_integration'
        if os.path.exists(self.db_dir):
            shutil.rmtree(self.db_dir)
        self.db = MiniRDBMS(self.db_dir)

    def tearDown(self):
        self.db.close()
        if os.path.exists(self.db_dir):
            shutil.rmtree(self.db_dir)

    def test_create_and_insert(self):
        """테이블 생성 및 삽입"""
        self.db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER)")
        self.db.execute("INSERT INTO users VALUES (1, 'Alice', 25)")

        result = self.db.execute("SELECT * FROM users")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['name'], 'Alice')

    def test_select_where(self):
        """WHERE 절 테스트"""
        self.db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER)")
        self.db.execute("INSERT INTO users VALUES (1, 'Alice', 25)")
        self.db.execute("INSERT INTO users VALUES (2, 'Bob', 30)")
        self.db.execute("INSERT INTO users VALUES (3, 'Charlie', 20)")

        result = self.db.execute("SELECT * FROM users WHERE age > 20")
        self.assertEqual(len(result), 2)

        result = self.db.execute("SELECT name FROM users WHERE age = 25")
        self.assertEqual(result[0]['name'], 'Alice')

    def test_update(self):
        """UPDATE 테스트"""
        self.db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER)")
        self.db.execute("INSERT INTO users VALUES (1, 'Alice', 25)")

        self.db.execute("UPDATE users SET age = 26 WHERE id = 1")

        result = self.db.execute("SELECT age FROM users WHERE id = 1")
        self.assertEqual(result[0]['age'], 26)

    def test_delete(self):
        """DELETE 테스트"""
        self.db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER)")
        self.db.execute("INSERT INTO users VALUES (1, 'Alice', 25)")
        self.db.execute("INSERT INTO users VALUES (2, 'Bob', 30)")

        self.db.execute("DELETE FROM users WHERE id = 1")

        result = self.db.execute("SELECT * FROM users")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['name'], 'Bob')

    def test_transaction_commit(self):
        """트랜잭션 커밋 테스트"""
        self.db.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, balance INTEGER)")
        self.db.execute("INSERT INTO accounts VALUES (1, 1000)")

        self.db.execute("BEGIN")
        self.db.execute("UPDATE accounts SET balance = 500 WHERE id = 1")
        self.db.execute("COMMIT")

        result = self.db.execute("SELECT balance FROM accounts WHERE id = 1")
        self.assertEqual(result[0]['balance'], 500)

    def test_transaction_rollback(self):
        """트랜잭션 롤백 테스트"""
        self.db.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, balance INTEGER)")
        self.db.execute("INSERT INTO accounts VALUES (1, 1000)")

        self.db.execute("BEGIN")
        self.db.execute("UPDATE accounts SET balance = 500 WHERE id = 1")
        self.db.execute("ROLLBACK")

        result = self.db.execute("SELECT balance FROM accounts WHERE id = 1")
        self.assertEqual(result[0]['balance'], 1000)  # 원래대로

    def test_persistence(self):
        """영속성 테스트"""
        self.db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)")
        self.db.execute("INSERT INTO users VALUES (1, 'Alice')")
        self.db.close()

        # 재시작
        db2 = MiniRDBMS(self.db_dir)
        result = db2.execute("SELECT * FROM users")

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['name'], 'Alice')

        db2.close()

    def test_order_by(self):
        """ORDER BY 테스트"""
        self.db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER)")
        self.db.execute("INSERT INTO users VALUES (1, 'Charlie', 20)")
        self.db.execute("INSERT INTO users VALUES (2, 'Alice', 25)")
        self.db.execute("INSERT INTO users VALUES (3, 'Bob', 30)")

        result = self.db.execute("SELECT name FROM users ORDER BY age")
        names = [r['name'] for r in result]

        self.assertEqual(names, ['Charlie', 'Alice', 'Bob'])

    def test_limit(self):
        """LIMIT 테스트"""
        self.db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)")
        self.db.execute("INSERT INTO users VALUES (1, 'Alice')")
        self.db.execute("INSERT INTO users VALUES (2, 'Bob')")
        self.db.execute("INSERT INTO users VALUES (3, 'Charlie')")

        result = self.db.execute("SELECT * FROM users LIMIT 2")
        self.assertEqual(len(result), 2)


if __name__ == '__main__':
    unittest.main()
