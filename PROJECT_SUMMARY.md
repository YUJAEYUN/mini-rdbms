# MiniRDBMS - 프로젝트 요약

## 프로젝트 개요

전통적인 RDBMS(관계형 데이터베이스)를 Python으로 구현한 학습용 프로젝트

**위치:** `/Users/user/Desktop/mini-rdbms`

## 핵심 특징

### 1. B-Tree 기반 인덱스
- 전통적인 RDBMS 방식 (MySQL InnoDB, PostgreSQL 스타일)
- O(log n) 검색/삽입/삭제
- 범위 검색 지원
- Primary Key 자동 인덱스

### 2. 페이지 기반 스토리지
- 4KB 고정 크기 페이지 (MySQL InnoDB와 동일)
- Slot-based 레코드 관리
- Buffer Pool (간단한 캐시)
- 디스크 영속성

### 3. SQL 지원
- DDL: CREATE TABLE
- DML: INSERT, SELECT, UPDATE, DELETE
- TCL: BEGIN, COMMIT, ROLLBACK
- 절: WHERE, ORDER BY, LIMIT

### 4. ACID 트랜잭션
- **A**tomicity: Undo Log로 Rollback 지원
- **C**onsistency: 스키마 검증
- **I**solation: Lock Manager
- **D**urability: WAL (Write-Ahead Logging)

### 5. 크래시 복구
- WAL (Write-Ahead Log)
- REDO: 커밋된 트랜잭션 재실행
- UNDO: 미완료 트랜잭션 취소
- Checkpoint 지원

## 파일 구조

```
mini-rdbms/
├── src/                      # 소스 코드
│   ├── btree.py             # B-Tree 인덱스 (350줄)
│   ├── storage.py           # 페이지 기반 스토리지 (350줄)
│   ├── parser.py            # SQL 파서 (450줄)
│   ├── executor.py          # 쿼리 실행기 (400줄)
│   ├── transaction.py       # 트랜잭션 관리 (300줄)
│   ├── wal.py              # Write-Ahead Log (350줄)
│   └── database.py          # 메인 인터페이스 (450줄)
│
├── tests/                   # 테스트
│   ├── test_btree.py
│   └── test_database.py
│
├── examples/                # 예제
│   ├── basic_usage.py       # 기본 사용법
│   ├── transaction_demo.py  # ACID 데모
│   └── crash_recovery_demo.py # WAL 복구 데모
│
├── README.md               # 프로젝트 소개
├── ARCHITECTURE.md         # 아키텍처 문서
├── QUICKSTART.md          # 빠른 시작 가이드
└── PROJECT_SUMMARY.md     # 이 파일
```

**총 코드:** 약 2,650줄

## 기술 스택

- **언어:** Python 3.7+
- **라이브러리:** 표준 라이브러리만 사용 (외부 의존성 없음)
  - `json`: 데이터 직렬화
  - `os`: 파일 시스템
  - `re`: 정규식 (토크나이저)
  - `enum`: 열거형
  - `time`: 타임스탬프

## 구현된 컴포넌트

### 1. B-Tree Index (`btree.py`)
- 자가 균형 트리
- 삽입/삭제 시 자동 분할/병합
- In-order 순회
- 범위 검색

### 2. Storage Engine (`storage.py`)
- Page 클래스: 4KB 페이지
- StorageEngine 클래스: 페이지 관리
- Buffer Pool: 간단한 LRU 캐시
- 디스크 I/O 최적화

### 3. SQL Parser (`parser.py`)
- Tokenizer: SQL → Tokens
- Parser: Tokens → AST
- 지원 문법: CREATE, INSERT, SELECT, UPDATE, DELETE, BEGIN, COMMIT, ROLLBACK

### 4. Query Executor (`executor.py`)
- TableSchema: 스키마 관리
- QueryExecutor: AST 실행
- 인덱스 활용 (Primary Key)
- WHERE 필터링

### 5. Transaction Manager (`transaction.py`)
- Transaction 클래스
- LockManager: Row-level locking
- Undo Log: Rollback 지원
- Snapshot Isolation (간단한 구현)

### 6. Write-Ahead Log (`wal.py`)
- LogRecord: 로그 레코드
- WAL: 로그 기록 및 재생
- REDO/UNDO 로직
- Checkpoint

### 7. Main Interface (`database.py`)
- MiniRDBMS: 모든 컴포넌트 통합
- Auto-commit 지원
- 크래시 복구

## 사용 예제

### 기본 사용

```python
from src.database import MiniRDBMS

db = MiniRDBMS("./mydb")

# 테이블 생성
db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER)")

# 데이터 삽입
db.execute("INSERT INTO users VALUES (1, 'Alice', 25)")

# 조회
result = db.execute("SELECT * FROM users WHERE age > 20")
print(result)  # [{'id': 1, 'name': 'Alice', 'age': 25}]

db.close()
```

### 트랜잭션

```python
db = MiniRDBMS("./mydb", auto_commit=False)

db.execute("BEGIN")
db.execute("UPDATE accounts SET balance = balance - 100 WHERE id = 1")
db.execute("UPDATE accounts SET balance = balance + 100 WHERE id = 2")
db.execute("COMMIT")  # 또는 ROLLBACK

db.close()
```

## 성능 특성

| 연산 | 시간 복잡도 | 설명 |
|------|------------|------|
| INSERT | O(log n) | B-Tree 삽입 |
| SELECT (PK) | O(log n) | 인덱스 검색 |
| SELECT (Full) | O(n) | 전체 스캔 |
| UPDATE | O(log n) | 인덱스 검색 + 업데이트 |
| DELETE | O(log n) | 인덱스 검색 + 삭제 |

## LSM-Tree vs B-Tree (우리 선택)

| 특성 | LSM-Tree (NoSQL) | B-Tree (RDBMS) |
|------|------------------|----------------|
| 쓰기 | 매우 빠름 O(1) | 중간 O(log n) |
| 읽기 | 느림 O(log n × k) | 빠름 O(log n) |
| 공간 | Write Amplification | Read Amplification |
| 사용처 | Cassandra, RocksDB | MySQL, PostgreSQL |
| 우리 선택 | ❌ | ✅ |

**선택 이유:** 전통적인 RDBMS 학습이 목적이므로 B-Tree 선택

## 실제 DBMS와 비교

### MySQL InnoDB

**유사점:**
- B-Tree 인덱스 ✓
- 페이지 기반 스토리지 ✓
- WAL (Redo Log) ✓
- ACID 트랜잭션 ✓

**차이점:**
- Clustered Index (PK에 데이터 포함)
- MVCC (Multi-Version Concurrency Control)
- Adaptive Hash Index
- Buffer Pool 관리 더 정교

### PostgreSQL

**유사점:**
- WAL ✓
- ACID ✓
- B-Tree ✓

**차이점:**
- MVCC 기반 (tuple versioning)
- TOAST (큰 데이터 별도 저장)
- 다양한 인덱스 타입

## 테스트 결과

모든 테스트 통과 ✓

```bash
# B-Tree 테스트
python3 src/btree.py
# ✓ 삽입, 검색, 삭제, 범위 검색 모두 성공

# 기본 사용 예제
python3 examples/basic_usage.py
# ✓ CREATE, INSERT, SELECT, UPDATE, DELETE 모두 성공

# 트랜잭션 데모
python3 examples/transaction_demo.py
# ✓ ACID 속성 모두 확인

# 크래시 복구 데모
python3 examples/crash_recovery_demo.py
# ✓ REDO/UNDO 정상 작동
```

## 학습 포인트

이 프로젝트를 통해 다음을 학습할 수 있습니다:

1. **B-Tree 자료구조** - 데이터베이스 인덱스의 핵심
2. **페이지 기반 스토리지** - 디스크 I/O 최적화
3. **SQL 파싱** - Tokenizer, Parser, AST
4. **트랜잭션 처리** - ACID 구현 방법
5. **WAL** - 크래시 복구 메커니즘
6. **쿼리 최적화** - 인덱스 활용
7. **동시성 제어** - Lock Manager
8. **데이터베이스 아키텍처** - 전체 시스템 설계

## 확장 가능성

### 추가 가능한 기능

**인덱스:**
- [ ] Secondary Index
- [ ] Composite Index
- [ ] Hash Index
- [ ] Full-text Index

**쿼리:**
- [ ] JOIN (INNER, LEFT, RIGHT)
- [ ] GROUP BY, HAVING
- [ ] Aggregate Functions (SUM, COUNT, AVG)
- [ ] Subquery
- [ ] UNION, INTERSECT

**동시성:**
- [ ] MVCC (Multi-Version Concurrency Control)
- [ ] Snapshot Isolation
- [ ] Deadlock Detection
- [ ] Read Committed, Repeatable Read

**최적화:**
- [ ] Query Planner
- [ ] Cost-based Optimizer
- [ ] Statistics Collection
- [ ] Execution Plan

**저장소:**
- [ ] Compression
- [ ] Columnar Storage
- [ ] Partitioning
- [ ] Sharding

## 참고 자료

### 실제 DBMS 소스코드
- [SQLite](https://www.sqlite.org/src/doc/trunk/README.md) - 가장 간단한 RDBMS
- [MySQL](https://github.com/mysql/mysql-server) - InnoDB 엔진
- [PostgreSQL](https://github.com/postgres/postgres)

### 책
- **Database Internals** (Alex Petrov) - 데이터베이스 내부 구조
- **Designing Data-Intensive Applications** (Martin Kleppmann)
- **Transaction Processing** (Jim Gray, Andreas Reuter)

### 온라인 자료
- [SQLite Architecture](https://www.sqlite.org/arch.html)
- [MySQL InnoDB](https://dev.mysql.com/doc/refman/8.0/en/innodb-storage-engine.html)
- [PostgreSQL Internals](https://www.postgresql.org/docs/current/internals.html)
- [CMU Database Course](https://15445.courses.cs.cmu.edu/)

## 실행 가이드

### 빠른 시작

```bash
cd /Users/user/Desktop/mini-rdbms

# 예제 실행
python3 examples/basic_usage.py
python3 examples/transaction_demo.py
python3 examples/crash_recovery_demo.py

# 개별 컴포넌트 테스트
python3 src/btree.py
python3 src/storage.py
python3 src/parser.py

# 단위 테스트
python3 tests/test_btree.py
python3 tests/test_database.py
```

### 문서

- **README.md** - 프로젝트 소개
- **QUICKSTART.md** - 빠른 시작 가이드
- **ARCHITECTURE.md** - 상세 아키텍처
- **PROJECT_SUMMARY.md** - 이 문서

## 프로젝트 완성도

✅ **완료된 기능:**
- B-Tree 인덱스
- 페이지 기반 스토리지
- SQL 파서
- 쿼리 실행기
- 트랜잭션 관리
- WAL 크래시 복구
- 예제 및 테스트

✅ **테스트 커버리지:**
- 모든 핵심 기능 테스트 완료
- 예제 코드 정상 작동 확인
- 크래시 복구 시나리오 검증

## 다음 단계

1. **이 프로젝트 학습**
   - 소스 코드 읽기
   - 예제 실행
   - 아키텍처 이해

2. **NoSQL 버전 만들기**
   - LSM-Tree 기반
   - MemTable + SSTable
   - Compaction

3. **실제 DBMS 소스 읽기**
   - SQLite의 `btree.c`, `pager.c`
   - MySQL의 InnoDB 코드
   - PostgreSQL의 버퍼 관리

4. **고급 기능 추가**
   - JOIN 구현
   - MVCC 구현
   - Query Optimizer

## 결론

이 프로젝트는 **전통적인 RDBMS의 핵심 개념**을 모두 포함하고 있습니다:

- ✅ B-Tree 인덱스
- ✅ 페이지 기반 스토리지
- ✅ SQL 파싱
- ✅ ACID 트랜잭션
- ✅ WAL 크래시 복구

약 2,650줄의 코드로 **실제로 작동하는 관계형 데이터베이스**를 만들었습니다.

이제 MySQL, PostgreSQL 같은 실제 DBMS의 동작 원리를 이해할 수 있는 기반이 마련되었습니다! 🎉

---

**작성일:** 2026-01-16
**위치:** /Users/user/Desktop/mini-rdbms
**라이선스:** MIT (학습용 프로젝트)
