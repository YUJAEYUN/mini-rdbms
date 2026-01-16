# Mini RDBMS - Traditional B-Tree Based Database

Python으로 구현한 미니 관계형 데이터베이스 시스템

## 주요 특징

### 전통적인 RDBMS 아키텍처
- **B-Tree 인덱스** - 읽기/쓰기 모두 최적화
- **페이지 기반 스토리지** - MySQL InnoDB 스타일
- **ACID 트랜잭션** - BEGIN, COMMIT, ROLLBACK
- **WAL (Write-Ahead Logging)** - 크래시 복구
- **SQL 지원** - SELECT, INSERT, UPDATE, DELETE

## 아키텍처

```
┌─────────────────────────────────────┐
│  SQL Interface                      │
│  - Parser (Tokenizer + AST)         │
│  - Query Executor                   │
├─────────────────────────────────────┤
│  Transaction Manager                │
│  - ACID 보장                        │
│  - Lock Manager                     │
├─────────────────────────────────────┤
│  Storage Engine                     │
│  - B-Tree Index                     │
│  - Page Manager (4KB pages)        │
│  - Buffer Pool                      │
├─────────────────────────────────────┤
│  WAL (Write-Ahead Log)              │
│  - Crash Recovery                   │
│  - REDO/UNDO Logging                │
└─────────────────────────────────────┘
```

## 빠른 시작

```python
from src.database import MiniRDBMS

# 데이터베이스 생성
db = MiniRDBMS("./data")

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

# 조회
result = db.execute("SELECT name, age FROM users WHERE age > 20")
print(result)
# [{'name': 'Alice', 'age': 25}, {'name': 'Bob', 'age': 30}]

# 트랜잭션
db.execute("BEGIN")
db.execute("UPDATE users SET age = 26 WHERE id = 1")
db.execute("COMMIT")

db.close()
```

## 프로젝트 구조

```
mini-rdbms/
├── src/
│   ├── btree.py           # B-Tree 인덱스 구현
│   ├── storage.py         # 페이지 기반 스토리지
│   ├── parser.py          # SQL 파서
│   ├── executor.py        # 쿼리 실행기
│   ├── transaction.py     # 트랜잭션 관리
│   ├── wal.py            # Write-Ahead Log
│   └── database.py        # 메인 인터페이스
├── tests/
│   ├── test_btree.py
│   └── test_database.py
├── examples/
│   ├── basic_usage.py
│   ├── transaction_demo.py
│   └── crash_recovery_demo.py
├── README.md
├── ARCHITECTURE.md        # 상세 아키텍처 문서
├── QUICKSTART.md         # 빠른 시작 가이드
├── PROJECT_SUMMARY.md    # 프로젝트 요약
└── BUGFIX.md             # 버그 수정 기록
```

### 데이터베이스 파일

```
mydb/
├── users.dat             # 테이블 데이터 파일
├── orders.dat            # 테이블 데이터 파일
├── schemas.json          # 테이블 스키마 메타데이터
└── wal.log              # Write-Ahead Log
```

## 구현된 기능

### SQL 지원
- [x] CREATE TABLE
- [x] INSERT INTO
- [x] SELECT (WHERE, ORDER BY, LIMIT)
- [x] UPDATE
- [x] DELETE
- [x] CREATE INDEX

### 트랜잭션
- [x] BEGIN
- [x] COMMIT
- [x] ROLLBACK
- [x] ACID 속성 보장

### 저장소
- [x] B-Tree 인덱스
- [x] 페이지 기반 저장
- [x] WAL 로깅
- [x] 크래시 복구

## 학습 목표

이 프로젝트를 통해 다음을 이해할 수 있습니다:

1. **B-Tree 자료구조** - 데이터베이스 인덱스의 핵심
2. **페이지 기반 스토리지** - 디스크 I/O 최적화
3. **SQL 파싱** - Tokenizer, Parser, AST
4. **트랜잭션 처리** - ACID 구현 방법
5. **WAL** - 크래시 복구 메커니즘
6. **쿼리 최적화** - 인덱스 활용

## 실행 예제

```bash
# 기본 사용
python examples/basic_usage.py

# 트랜잭션 데모
python examples/transaction_demo.py

# 테스트 실행
python -m pytest tests/
```

## 참고 자료

- SQLite 소스코드
- MySQL InnoDB 아키텍처
- PostgreSQL 문서
- Database Internals (Alex Petrov)
