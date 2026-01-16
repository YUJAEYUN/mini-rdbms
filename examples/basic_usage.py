"""
Basic Usage Example

MiniRDBMS의 기본 사용법
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from database import MiniRDBMS
import shutil


def main():
    print("=== MiniRDBMS Basic Usage Example ===\n")

    # 테스트 DB 삭제
    if os.path.exists('./example_db'):
        shutil.rmtree('./example_db')

    # 데이터베이스 생성
    db = MiniRDBMS('./example_db')

    # 1. 테이블 생성
    print("1. Creating table...")
    db.execute("""
        CREATE TABLE employees (
            id INTEGER PRIMARY KEY,
            name TEXT,
            department TEXT,
            salary INTEGER
        )
    """)
    print("   ✓ Table created\n")

    # 2. 데이터 삽입
    print("2. Inserting data...")
    employees = [
        (1, 'Alice', 'Engineering', 80000),
        (2, 'Bob', 'Sales', 60000),
        (3, 'Charlie', 'Engineering', 75000),
        (4, 'David', 'Marketing', 65000),
        (5, 'Eve', 'Engineering', 90000),
    ]

    for emp in employees:
        db.execute(f"INSERT INTO employees VALUES {emp}")

    print(f"   ✓ {len(employees)} employees inserted\n")

    # 3. 전체 조회
    print("3. SELECT * FROM employees")
    result = db.execute("SELECT * FROM employees")
    print(f"   Found {len(result)} employees:")
    for emp in result:
        print(f"   - {emp['name']}: {emp['department']}, ${emp['salary']:,}")

    # 4. WHERE 절 사용
    print("\n4. SELECT * FROM employees WHERE department = 'Engineering'")
    result = db.execute("SELECT * FROM employees WHERE department = 'Engineering'")
    print(f"   Found {len(result)} engineers:")
    for emp in result:
        print(f"   - {emp['name']}: ${emp['salary']:,}")

    # 5. 특정 컬럼 선택
    print("\n5. SELECT name, salary FROM employees WHERE salary > 70000")
    result = db.execute("SELECT name, salary FROM employees WHERE salary > 70000")
    print(f"   High earners:")
    for emp in result:
        print(f"   - {emp['name']}: ${emp['salary']:,}")

    # 6. ORDER BY
    print("\n6. SELECT * FROM employees ORDER BY salary")
    result = db.execute("SELECT * FROM employees ORDER BY salary")
    print(f"   Employees by salary:")
    for emp in result:
        print(f"   - {emp['name']}: ${emp['salary']:,}")

    # 7. LIMIT
    print("\n7. SELECT * FROM employees LIMIT 3")
    result = db.execute("SELECT * FROM employees LIMIT 3")
    print(f"   Top 3 employees:")
    for emp in result:
        print(f"   - {emp['name']}: {emp['department']}")

    # 8. UPDATE
    print("\n8. UPDATE employees SET salary = 85000 WHERE id = 3")
    result = db.execute("UPDATE employees SET salary = 85000 WHERE id = 3")
    print(f"   {result}")

    result = db.execute("SELECT name, salary FROM employees WHERE id = 3")
    print(f"   Charlie's new salary: ${result[0]['salary']:,}")

    # 9. DELETE
    print("\n9. DELETE FROM employees WHERE salary < 65000")
    result = db.execute("DELETE FROM employees WHERE salary < 65000")
    print(f"   {result}")

    result = db.execute("SELECT * FROM employees")
    print(f"   Remaining employees: {len(result)}")

    # 10. 데이터베이스 종료
    print("\n10. Closing database...")
    db.close()
    print("   ✓ Database closed\n")

    # 11. 재시작 및 데이터 확인
    print("11. Restarting database...")
    db2 = MiniRDBMS('./example_db')
    result = db2.execute("SELECT * FROM employees")
    print(f"   ✓ Found {len(result)} employees after restart")
    for emp in result:
        print(f"   - {emp['name']}: {emp['department']}, ${emp['salary']:,}")

    db2.close()

    print("\n=== Example Complete ===")


if __name__ == '__main__':
    main()
