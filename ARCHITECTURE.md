# MiniRDBMS Architecture

전통적인 RDBMS의 핵심 컴포넌트 구현

## 전체 아키텍처

```
┌─────────────────────────────────────────────────┐
│                SQL Interface                    │
│  ┌─────────────────────────────────────────┐   │
│  │ Parser (parser.py)                      │   │
│  │  - Tokenizer: SQL → Tokens              │   │
│  │  - Parser: Tokens → AST                 │   │
│  └─────────────────────────────────────────┘   │
├─────────────────────────────────────────────────┤
│           Transaction Manager                   │
│  ┌─────────────────────────────────────────┐   │
│  │ Transaction (transaction.py)            │   │
│  │  - ACID 보장                            │   │
│  │  - Undo Log (Rollback)                  │   │
│  │  - Lock Manager (Isolation)             │   │
│  └─────────────────────────────────────────┘   │
├─────────────────────────────────────────────────┤
│            Query Executor                       │
│  ┌─────────────────────────────────────────┐   │
│  │ Executor (executor.py)                  │   │
│  │  - SELECT/INSERT/UPDATE/DELETE          │   │
│  │  - WHERE 평가                           │   │
│  │  - 인덱스 활용                          │   │
│  └─────────────────────────────────────────┘   │
├─────────────────────────────────────────────────┤
│            Storage Engine                       │
│  ┌─────────────────────────────────────────┐   │
│  │ B-Tree Index (btree.py)                 │   │
│  │  - O(log n) 검색/삽입/삭제              │   │
│  │  - 범위 검색 지원                       │   │
│  └─────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────┐   │
│  │ Storage (storage.py)                    │   │
│  │  - 페이지 기반 (4KB)                    │   │
│  │  - Buffer Pool (캐시)                   │   │
│  │  - Slot-based 레코드 관리               │   │
│  └─────────────────────────────────────────┘   │
├─────────────────────────────────────────────────┤
│        Write-Ahead Logging                      │
│  ┌─────────────────────────────────────────┐   │
│  │ WAL (wal.py)                            │   │
│  │  - REDO: 커밋된 트랜잭션 재실행         │   │
│  │  - UNDO: 미완료 트랜잭션 취소           │   │
│  │  - Checkpoint                           │   │
│  └─────────────────────────────────────────┘   │
└─────────────────────────────────────────────────┘
```

## 핵심 컴포넌트

### 1. B-Tree Index (btree.py)

**역할:** 빠른 검색을 위한 인덱스

**특징:**
- 균형 잡힌 트리 구조
- O(log n) 시간 복잡도
- 범위 검색 지원
- Primary Key 인덱스로 사용

**B-Tree vs LSM-Tree:**
```
B-Tree (우리 구현):
- 읽기: O(log n) - 빠름
- 쓰기: O(log n) - 중간
- 용도: 전통적인 RDBMS (MySQL, PostgreSQL)

LSM-Tree (NoSQL):
- 읽기: O(log n) × SSTable 개수 - 느림
- 쓰기: O(1) 메모리 - 매우 빠름
- 용도: 쓰기 많은 시스템 (Cassandra, RocksDB)
```

### 2. Page-Based Storage (storage.py)

**역할:** 디스크에 데이터 저장

**페이지 구조:**
```
┌──────────────────────────┐
│ Header (32 bytes)        │
│  - page_id               │
│  - slot_count            │
│  - free_offset           │
├──────────────────────────┤
│ Slot Directory           │
│  [(offset, size), ...]   │
├──────────────────────────┤
│ Free Space               │
├──────────────────────────┤
│ Records (역순 저장)       │
│  - Record 3              │
│  - Record 2              │
│  - Record 1              │
└──────────────────────────┘
```

**왜 4KB 페이지?**
- OS 페이지 크기와 일치 (효율적 I/O)
- MySQL InnoDB 기본값
- 캐시 친화적

### 3. SQL Parser (parser.py)

**단계:**
```
SQL 문자열
    ↓
Tokenizer (Lexical Analysis)
    ↓
Tokens (SELECT, FROM, WHERE, ...)
    ↓
Parser (Syntax Analysis)
    ↓
AST (Abstract Syntax Tree)
```

**지원 SQL:**
- DDL: CREATE TABLE
- DML: INSERT, SELECT, UPDATE, DELETE
- TCL: BEGIN, COMMIT, ROLLBACK
- 절: WHERE, ORDER BY, LIMIT

### 4. Query Executor (executor.py)

**실행 과정:**
```
1. AST 분석
2. 인덱스 사용 가능 여부 확인
   - Primary Key = value → 인덱스 스캔
   - 그 외 → Full Table Scan
3. WHERE 필터링
4. ORDER BY 정렬
5. LIMIT 적용
```

**최적화:**
- Primary Key 인덱스 활용
- WHERE 조건 조기 평가

### 5. Transaction Manager (transaction.py)

**ACID 구현:**

**Atomicity (원자성):**
- Undo Log 사용
- Rollback 시 역순 실행

**Consistency (일관성):**
- 애플리케이션 레벨에서 보장
- 스키마 검증

**Isolation (격리성):**
- Lock Manager
- Row-level locking (간단한 구현)

**Durability (지속성):**
- WAL (Write-Ahead Logging)

### 6. Write-Ahead Log (wal.py)

**원리:**
```
1. 데이터 변경 전에 로그에 먼저 기록
2. 로그를 디스크에 쓰기 (fsync)
3. 데이터 변경
4. 크래시 발생 시:
   - REDO: 커밋된 트랜잭션 재실행
   - UNDO: 미완료 트랜잭션 취소
```

**로그 레코드:**
```json
{
  "lsn": 123,
  "tx_id": 1,
  "type": "UPDATE",
  "data": {
    "table": "users",
    "page_id": 0,
    "slot_id": 1,
    "old_record": {"id": 1, "name": "Alice"},
    "new_record": {"id": 1, "name": "Alice Updated"}
  }
}
```

## 데이터 흐름

### INSERT 흐름

```
1. SQL 파싱
   "INSERT INTO users VALUES (1, 'Alice', 25)"
   → AST

2. 트랜잭션 시작 (auto_commit)
   → BEGIN 로그

3. WAL 기록
   → INSERT 로그 (먼저!)

4. 스토리지에 삽입
   → Page에 레코드 저장
   → (page_id, slot_id) 반환

5. 인덱스 업데이트
   → B-Tree에 (pk_value, location) 삽입

6. 트랜잭션 커밋
   → COMMIT 로그
```

### SELECT 흐름

```
1. SQL 파싱
   "SELECT * FROM users WHERE id = 1"
   → AST

2. 인덱스 확인
   WHERE id = 1 → Primary Key!
   → B-Tree에서 location 검색

3. 레코드 조회
   → Storage.get_record(page_id, slot_id)

4. 결과 반환
```

### 크래시 복구 흐름

```
1. WAL 읽기
   → 모든 로그 레코드 로드

2. 트랜잭션 상태 파악
   - COMMIT 있음 → REDO 대상
   - COMMIT 없음 → UNDO 대상

3. REDO (순방향)
   → 커밋된 트랜잭션 재실행

4. UNDO (역방향)
   → 미완료 트랜잭션 취소
```

## 성능 특성

### 시간 복잡도

| 연산 | B-Tree | Storage | 총합 |
|------|--------|---------|------|
| INSERT | O(log n) | O(1) | O(log n) |
| SELECT (PK) | O(log n) | O(1) | O(log n) |
| SELECT (Full Scan) | - | O(n) | O(n) |
| UPDATE | O(log n) | O(1) | O(log n) |
| DELETE | O(log n) | O(1) | O(log n) |

### 공간 복잡도

- 페이지: 4KB × 페이지 수
- B-Tree: O(n) (인덱스 엔트리)
- WAL: O(트랜잭션 수)

## 실제 DBMS와의 비교

### MySQL InnoDB

**유사점:**
- B-Tree 인덱스
- 페이지 기반 스토리지 (16KB)
- WAL (InnoDB Redo Log)
- ACID 트랜잭션

**차이점:**
- InnoDB는 Clustered Index (PK에 데이터 포함)
- MVCC (Multi-Version Concurrency Control)
- Buffer Pool 관리 더 정교
- Adaptive Hash Index

### PostgreSQL

**유사점:**
- WAL (Write-Ahead Log)
- ACID 트랜잭션
- B-Tree 인덱스

**차이점:**
- MVCC 기반 (tuple versioning)
- TOAST (큰 데이터 별도 저장)
- 다양한 인덱스 타입 (GiST, GIN, BRIN)

## 확장 가능성

### 추가 가능한 기능

1. **인덱스:**
   - Secondary Index
   - Composite Index
   - Hash Index

2. **쿼리 최적화:**
   - Query Planner
   - Cost-based Optimizer
   - Statistics

3. **동시성:**
   - MVCC
   - Snapshot Isolation
   - Deadlock Detection

4. **저장소:**
   - Compression
   - Columnar Storage
   - Partitioning

5. **SQL:**
   - JOIN
   - GROUP BY, HAVING
   - Subquery
   - Aggregate Functions

## 학습 포인트

1. **B-Tree의 동작 원리** ✓
2. **페이지 기반 스토리지** ✓
3. **SQL 파싱 과정** ✓
4. **트랜잭션 ACID** ✓
5. **WAL 크래시 복구** ✓
6. **인덱스 활용** ✓

## 참고 자료

- [SQLite Architecture](https://www.sqlite.org/arch.html)
- [MySQL InnoDB](https://dev.mysql.com/doc/refman/8.0/en/innodb-storage-engine.html)
- [PostgreSQL Internals](https://www.postgresql.org/docs/current/internals.html)
- Database Internals (Alex Petrov)
- Designing Data-Intensive Applications (Martin Kleppmann)
