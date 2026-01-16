# Quick Start Guide

MiniRDBMS 빠른 시작 가이드

## 설치

Python 3.7 이상 필요

```bash
cd /Users/user/Desktop/mini-rdbms
```

## 기본 사용법

### 1. 데이터베이스 생성 및 기본 작업

```python
from src.database import MiniRDBMS

# 데이터베이스 생성
db = MiniRDBMS("./mydb")

# 테이블 생성
db.execute("""
    CREATE TABLE users (
        id INTEGER PRIMARY KEY,
        name TEXT,
        age INTEGER
    )
""")

# 데이터 삽입
db.execute("INSERT INTO users VALUES (1, 'Alice', 25)")
db.execute("INSERT INTO users VALUES (2, 'Bob', 30)")
db.execute("INSERT INTO users VALUES (3, 'Charlie', 20)")

# 조회
result = db.execute("SELECT * FROM users")
for user in result:
    print(user)
# {'id': 1, 'name': 'Alice', 'age': 25, ...}

# WHERE 절
result = db.execute("SELECT name, age FROM users WHERE age > 20")
for user in result:
    print(f"{user['name']}: {user['age']}")

# 업데이트
db.execute("UPDATE users SET age = 26 WHERE id = 1")

# 삭제
db.execute("DELETE FROM users WHERE age < 25")

# 종료
db.close()
```

### 2. 트랜잭션 사용

```python
db = MiniRDBMS("./mydb", auto_commit=False)

# 트랜잭션 시작
db.execute("BEGIN")

# 작업 수행
db.execute("UPDATE accounts SET balance = balance - 100 WHERE id = 1")
db.execute("UPDATE accounts SET balance = balance + 100 WHERE id = 2")

# 커밋
db.execute("COMMIT")

# 또는 롤백
# db.execute("ROLLBACK")

db.close()
```

### 3. 크래시 복구

```python
# 데이터 저장
db = MiniRDBMS("./mydb")
db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)")
db.execute("INSERT INTO users VALUES (1, 'Alice')")
db.close()

# 재시작 (자동 복구)
db2 = MiniRDBMS("./mydb")
result = db2.execute("SELECT * FROM users")
print(result)  # Alice가 복구됨!
```

## 예제 실행

### 기본 사용 예제

```bash
cd /Users/user/Desktop/mini-rdbms
python examples/basic_usage.py
```

출력:
```
=== MiniRDBMS Basic Usage Example ===

1. Creating table...
   ✓ Table created

2. Inserting data...
   ✓ 5 employees inserted

3. SELECT * FROM employees
   Found 5 employees:
   - Alice: Engineering, $80,000
   - Bob: Sales, $60,000
   ...
```

### 트랜잭션 데모

```bash
python examples/transaction_demo.py
```

출력:
```
=== ACID Transaction Demo ===

=== 1. Atomicity Demo ===
Atomicity: 트랜잭션의 모든 작업이 완료되거나, 모두 취소됨

Initial balances:
   Alice: $1000
   Bob: $500

송금: Alice -> Bob $200
After transfer:
   Alice: $800
   Bob: $700

송금 시도: Alice -> Bob $200 (ROLLBACK)
   Before ROLLBACK: Alice=600, Bob=900
After ROLLBACK:
   Alice: $800
   Bob: $700
```

### 크래시 복구 데모

```bash
python examples/crash_recovery_demo.py
```

출력:
```
=== Crash Recovery Demo ===

1. Normal operations (with COMMIT)
   ✓ Transaction 1 committed

2. Simulating crash (no COMMIT)
   ✗ CRASH! (transaction not committed)

3. Restarting database (WAL recovery)
Recovering from WAL...
  REDO: INSERT into users
  UNDO: DELETE from users (rollback INSERT)
Recovery complete: REDO 2, UNDO 2

4. Checking data after recovery
   Found 2 users:
   - ID 1: Alice (active)
   - ID 2: Bob (active)

   Analysis:
   ✓ Alice and Bob are present (committed)
   ✓ Charlie is NOT present (not committed)
   ✓ Alice is 'active' (uncommitted UPDATE was rolled back)

   => WAL Recovery successful!
```

## 테스트 실행

### 모든 테스트 실행

```bash
cd /Users/user/Desktop/mini-rdbms
python -m pytest tests/ -v
```

### 개별 테스트

```bash
# B-Tree 테스트
python tests/test_btree.py

# 데이터베이스 통합 테스트
python tests/test_database.py
```

## 개별 컴포넌트 테스트

### B-Tree 인덱스

```bash
cd src
python btree.py
```

출력:
```
=== B-Tree Index Test ===

1. 데이터 삽입
   INSERT 10: ten
   INSERT 20: twenty
   ...

2. 검색
   SEARCH 6: six
   SEARCH 12: twelve
   SEARCH 100: None

3. 범위 검색 (5 ~ 15)
   5: five
   6: six
   ...
```

### Storage Engine

```bash
python storage.py
```

### SQL Parser

```bash
python parser.py
```

### Transaction Manager

```bash
python transaction.py
```

### WAL

```bash
python wal.py
```

## 지원 SQL 문법

### DDL (Data Definition Language)

```sql
CREATE TABLE table_name (
    column1 INTEGER PRIMARY KEY,
    column2 TEXT,
    column3 INTEGER
)
```

### DML (Data Manipulation Language)

```sql
-- INSERT
INSERT INTO table_name VALUES (value1, value2, value3)

-- SELECT
SELECT * FROM table_name
SELECT column1, column2 FROM table_name
SELECT * FROM table_name WHERE column1 > 10
SELECT * FROM table_name ORDER BY column1
SELECT * FROM table_name LIMIT 5
SELECT * FROM table_name WHERE age > 20 ORDER BY age LIMIT 10

-- UPDATE
UPDATE table_name SET column1 = value1 WHERE column2 = value2
UPDATE table_name SET col1 = val1, col2 = val2 WHERE id = 1

-- DELETE
DELETE FROM table_name WHERE column1 > 10
```

### TCL (Transaction Control Language)

```sql
BEGIN
COMMIT
ROLLBACK
```

## 데이터 타입

- `INTEGER`: 정수
- `TEXT`: 문자열

## 연산자

- 비교: `=`, `>`, `<`, `>=`, `<=`, `!=`
- 논리: `AND`, `OR` (구현 예정)

## 제약사항

현재 버전의 제약사항:

1. **JOIN 미지원** - 단일 테이블 쿼리만 가능
2. **집계 함수 미지원** - SUM, COUNT, AVG 등
3. **GROUP BY 미지원**
4. **Subquery 미지원**
5. **인덱스 제한** - Primary Key만 자동 인덱스
6. **데이터 타입 제한** - INTEGER, TEXT만 지원

## 디렉토리 구조

```
mini-rdbms/
├── src/
│   ├── btree.py          # B-Tree 인덱스
│   ├── storage.py        # 페이지 기반 스토리지
│   ├── parser.py         # SQL 파서
│   ├── executor.py       # 쿼리 실행기
│   ├── transaction.py    # 트랜잭션 관리
│   ├── wal.py           # Write-Ahead Log
│   └── database.py       # 메인 인터페이스
├── tests/
│   ├── test_btree.py
│   └── test_database.py
├── examples/
│   ├── basic_usage.py
│   ├── transaction_demo.py
│   └── crash_recovery_demo.py
├── README.md
├── ARCHITECTURE.md       # 아키텍처 문서
└── QUICKSTART.md        # 이 파일
```

## 생성되는 파일

데이터베이스 디렉토리 구조:

```
mydb/
├── users.dat            # 테이블 데이터 파일
├── orders.dat           # 테이블 데이터 파일
└── wal.log             # Write-Ahead Log
```

## 문제 해결

### 에러: "Table does not exist"

테이블을 먼저 CREATE 했는지 확인

```python
db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)")
```

### 에러: "Transaction already active"

현재 트랜잭션을 COMMIT 또는 ROLLBACK 후 새 트랜잭션 시작

```python
db.execute("COMMIT")  # 또는 ROLLBACK
db.execute("BEGIN")
```

### 데이터가 사라짐

`db.close()`를 호출했는지 확인. close()는 Buffer Pool을 flush하고 checkpoint를 생성합니다.

```python
db.close()  # 반드시 호출!
```

## 다음 단계

1. **ARCHITECTURE.md** 읽기 - 내부 구조 이해
2. **예제 코드** 실행 - 기능 확인
3. **소스 코드** 읽기 - 구현 세부사항 학습
4. **확장 기능** 추가 - JOIN, GROUP BY 등

## 참고

- 이 프로젝트는 학습 목적으로 만들어졌습니다
- Production 환경에서 사용하지 마세요
- SQLite, MySQL, PostgreSQL 등 실제 DBMS 사용을 권장합니다
