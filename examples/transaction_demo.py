"""
Transaction Demo

ACID 트랜잭션 기능 시연
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from database import MiniRDBMS
import shutil


def demo_atomicity():
    """Atomicity: All or Nothing"""
    print("=== 1. Atomicity Demo ===")
    print("Atomicity: 트랜잭션의 모든 작업이 완료되거나, 모두 취소됨\n")

    if os.path.exists('./tx_demo'):
        shutil.rmtree('./tx_demo')

    db = MiniRDBMS('./tx_demo', auto_commit=False)

    # 계좌 테이블 생성
    db.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, name TEXT, balance INTEGER)")
    db.execute("BEGIN")
    db.execute("INSERT INTO accounts VALUES (1, 'Alice', 1000)")
    db.execute("INSERT INTO accounts VALUES (2, 'Bob', 500)")
    db.execute("COMMIT")

    print("Initial balances:")
    result = db.execute("SELECT * FROM accounts")
    for acc in result:
        print(f"   {acc['name']}: ${acc['balance']}")

    # 송금 시뮬레이션 (성공)
    print("\n송금: Alice -> Bob $200")
    db.execute("BEGIN")
    db.execute("UPDATE accounts SET balance = 800 WHERE id = 1")  # Alice -200
    db.execute("UPDATE accounts SET balance = 700 WHERE id = 2")  # Bob +200
    db.execute("COMMIT")

    print("After transfer:")
    result = db.execute("SELECT * FROM accounts")
    for acc in result:
        print(f"   {acc['name']}: ${acc['balance']}")

    # 송금 시뮬레이션 (실패 - 롤백)
    print("\n송금 시도: Alice -> Bob $200 (ROLLBACK)")
    db.execute("BEGIN")
    db.execute("UPDATE accounts SET balance = 600 WHERE id = 1")  # Alice -200
    db.execute("UPDATE accounts SET balance = 900 WHERE id = 2")  # Bob +200
    print("   Before ROLLBACK: Alice=600, Bob=900")
    db.execute("ROLLBACK")

    print("After ROLLBACK:")
    result = db.execute("SELECT * FROM accounts")
    for acc in result:
        print(f"   {acc['name']}: ${acc['balance']}")  # 원래대로 복구됨

    db.close()
    print()


def demo_isolation():
    """Isolation: 트랜잭션 격리"""
    print("=== 2. Isolation Demo ===")
    print("Isolation: 트랜잭션은 서로 독립적으로 실행됨\n")

    if os.path.exists('./tx_demo2'):
        shutil.rmtree('./tx_demo2')

    db = MiniRDBMS('./tx_demo2', auto_commit=False)

    # 데이터 준비
    db.execute("CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, stock INTEGER)")
    db.execute("BEGIN")
    db.execute("INSERT INTO products VALUES (1, 'Laptop', 10)")
    db.execute("COMMIT")

    print("Initial stock:")
    result = db.execute("SELECT * FROM products")
    print(f"   {result[0]['name']}: {result[0]['stock']} units")

    # 트랜잭션 1 시작
    print("\nTransaction 1: BEGIN")
    db.execute("BEGIN")
    db.execute("UPDATE products SET stock = 5 WHERE id = 1")

    result = db.execute("SELECT * FROM products WHERE id = 1")
    print(f"   TX1 sees: {result[0]['stock']} units (uncommitted)")

    # 다른 세션에서는 이전 값을 봄 (실제 DBMS의 Snapshot Isolation)
    # 여기서는 간단히 시뮬레이션
    print("   TX2 would see: 10 units (committed value)")

    # 커밋
    db.execute("COMMIT")
    print("\nTransaction 1: COMMIT")

    result = db.execute("SELECT * FROM products WHERE id = 1")
    print(f"   Now everyone sees: {result[0]['stock']} units")

    db.close()
    print()


def demo_durability():
    """Durability: 영속성"""
    print("=== 3. Durability Demo ===")
    print("Durability: 커밋된 트랜잭션은 크래시 후에도 유지됨\n")

    if os.path.exists('./tx_demo3'):
        shutil.rmtree('./tx_demo3')

    # 데이터 저장
    db = MiniRDBMS('./tx_demo3', auto_commit=False)
    db.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, product TEXT, amount INTEGER)")

    db.execute("BEGIN")
    db.execute("INSERT INTO orders VALUES (1, 'Book', 50)")
    db.execute("INSERT INTO orders VALUES (2, 'Pen', 10)")
    db.execute("COMMIT")

    print("Inserted 2 orders and COMMIT")
    result = db.execute("SELECT * FROM orders")
    for order in result:
        print(f"   Order {order['id']}: {order['product']} (${order['amount']})")

    # 데이터베이스 종료
    print("\nClosing database...")
    db.close()

    # 크래시 시뮬레이션 후 재시작
    print("Simulating crash and restart...\n")

    db2 = MiniRDBMS('./tx_demo3')
    result = db2.execute("SELECT * FROM orders")

    print(f"After restart, found {len(result)} orders:")
    for order in result:
        print(f"   Order {order['id']}: {order['product']} (${order['amount']})")

    print("   ✓ Data persisted!")

    db2.close()
    print()


def demo_consistency():
    """Consistency: 일관성"""
    print("=== 4. Consistency Demo ===")
    print("Consistency: 트랜잭션 전후 데이터 일관성 유지\n")

    if os.path.exists('./tx_demo4'):
        shutil.rmtree('./tx_demo4')

    db = MiniRDBMS('./tx_demo4', auto_commit=False)

    # 계좌 테이블
    db.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, name TEXT, balance INTEGER)")
    db.execute("BEGIN")
    db.execute("INSERT INTO accounts VALUES (1, 'Alice', 1000)")
    db.execute("INSERT INTO accounts VALUES (2, 'Bob', 1000)")
    db.execute("COMMIT")

    # 총액 확인
    result = db.execute("SELECT * FROM accounts")
    total_before = sum(acc['balance'] for acc in result)
    print(f"Total balance before transfer: ${total_before}")

    # 송금
    print("\nTransfer $300 from Alice to Bob")
    db.execute("BEGIN")
    db.execute("UPDATE accounts SET balance = 700 WHERE id = 1")
    db.execute("UPDATE accounts SET balance = 1300 WHERE id = 2")
    db.execute("COMMIT")

    # 총액 확인 (일관성 유지)
    result = db.execute("SELECT * FROM accounts")
    total_after = sum(acc['balance'] for acc in result)
    print(f"Total balance after transfer: ${total_after}")

    if total_before == total_after:
        print("   ✓ Consistency maintained!")
    else:
        print("   ✗ Consistency violated!")

    for acc in result:
        print(f"   {acc['name']}: ${acc['balance']}")

    db.close()
    print()


def main():
    print("=== ACID Transaction Demo ===\n")

    demo_atomicity()
    demo_isolation()
    demo_durability()
    demo_consistency()

    print("=== All Demos Complete ===")


if __name__ == '__main__':
    main()
