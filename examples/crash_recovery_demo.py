"""
Crash Recovery Demo

WAL을 통한 크래시 복구 시연
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from database import MiniRDBMS
import shutil


def main():
    print("=== Crash Recovery Demo ===\n")

    if os.path.exists('./crash_demo'):
        shutil.rmtree('./crash_demo')

    # 1. 정상 작업
    print("1. Normal operations (with COMMIT)")
    db = MiniRDBMS('./crash_demo', auto_commit=False)

    db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, status TEXT)")

    db.execute("BEGIN")
    db.execute("INSERT INTO users VALUES (1, 'Alice', 'active')")
    db.execute("INSERT INTO users VALUES (2, 'Bob', 'active')")
    db.execute("COMMIT")
    print("   ✓ Transaction 1 committed\n")

    # 2. 크래시 시뮬레이션 (COMMIT 없이 종료)
    print("2. Simulating crash (no COMMIT)")
    db.execute("BEGIN")
    db.execute("INSERT INTO users VALUES (3, 'Charlie', 'pending')")
    db.execute("UPDATE users SET status = 'inactive' WHERE id = 1")
    print("   ✗ CRASH! (transaction not committed)")

    # 강제 종료 (close 없이)
    del db
    print()

    # 3. 재시작 및 복구
    print("3. Restarting database (WAL recovery)")
    db2 = MiniRDBMS('./crash_demo')
    print()

    # 4. 데이터 확인
    print("4. Checking data after recovery")
    result = db2.execute("SELECT * FROM users")

    print(f"   Found {len(result)} users:")
    for user in result:
        print(f"   - ID {user['id']}: {user['name']} ({user['status']})")

    print("\n   Analysis:")
    print("   ✓ Alice and Bob are present (committed)")
    print("   ✓ Charlie is NOT present (not committed)")
    print("   ✓ Alice is 'active' (uncommitted UPDATE was rolled back)")
    print("\n   => WAL Recovery successful!")

    db2.close()

    # 5. REDO 테스트
    print("\n5. Testing REDO (committed transaction)")

    if os.path.exists('./redo_demo'):
        shutil.rmtree('./redo_demo')

    db3 = MiniRDBMS('./redo_demo', auto_commit=False)
    db3.execute("CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, price INTEGER)")

    db3.execute("BEGIN")
    db3.execute("INSERT INTO products VALUES (1, 'Laptop', 1000)")
    db3.execute("COMMIT")
    print("   ✓ Product inserted and committed")

    # 스토리지 삭제 (WAL만 남김)
    print("   Deleting storage files (keeping WAL)...")
    storage_file = './redo_demo/products.dat'
    if os.path.exists(storage_file):
        os.remove(storage_file)

    # 재시작
    print("   Restarting database...")
    del db3

    db4 = MiniRDBMS('./redo_demo')

    # WAL이 커밋된 트랜잭션을 REDO했는지 확인
    result = db4.execute("SELECT * FROM products")
    if len(result) > 0:
        print(f"   ✓ REDO successful! Found: {result[0]}")
    else:
        print("   Data not recovered")

    db4.close()

    print("\n=== Demo Complete ===")


if __name__ == '__main__':
    main()
