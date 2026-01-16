# Bug Fix: Schema Recovery Issue

## 문제 설명

크래시 복구 시 다음 에러 발생:

```
ValueError: Table users does not exist
```

### 증상

1. 정상적으로 테이블 생성 및 데이터 삽입
2. 데이터베이스 재시작
3. SELECT 실행 시 "Table does not exist" 에러

## 원인 분석

### 문제의 근본 원인

**WAL은 데이터만 복구하고 메타데이터(스키마)는 복구하지 않음**

```python
# 기존 코드 (문제)
def _recover(self):
    if os.path.exists(os.path.join(self.db_dir, "wal.log")):
        stats = self.wal.replay(self.storage)  # ❌ storage만 복구
        # executor.schemas가 비어있음!
```

### 데이터베이스 구조

```
MiniRDBMS
├── storage        # 실제 데이터 (페이지)
│   └── users.dat  # ✅ WAL이 복구함
│
└── executor
    ├── schemas    # 테이블 스키마 정보
    │   └── users: TableSchema(...)  # ❌ 복구 안 됨!
    │
    └── indexes    # B-Tree 인덱스
        └── users.id: BTree(...)     # ❌ 복구 안 됨!
```

### 왜 이런 일이?

1. **WAL은 INSERT/UPDATE/DELETE만 기록**
   - CREATE TABLE은 DDL이지만 WAL에 기록 안 됨
   - 데이터 변경만 기록하는 설계

2. **executor.schemas는 메모리에만 존재**
   - CREATE TABLE 시 메모리에 생성
   - 재시작하면 사라짐

3. **인덱스도 재구축 필요**
   - B-Tree는 메모리 구조
   - 디스크에 저장 안 됨

## 해결 방법

### 스키마 메타데이터 파일 추가

```
mydb/
├── users.dat         # 데이터 (기존)
├── wal.log          # WAL (기존)
└── schemas.json     # 스키마 메타데이터 (신규) ✅
```

### schemas.json 형식

```json
{
  "users": {
    "columns": [
      {"name": "id", "type": "INTEGER", "primary_key": true},
      {"name": "name", "type": "TEXT"},
      {"name": "age", "type": "INTEGER"}
    ],
    "primary_key": "id"
  }
}
```

## 수정 내용

### 1. 스키마 저장 함수 추가

```python
def _save_schemas(self):
    """스키마 메타데이터 저장"""
    schema_file = os.path.join(self.db_dir, "schemas.json")
    schema_data = {}

    for table_name, schema in self.executor.schemas.items():
        schema_data[table_name] = {
            'columns': schema.columns,
            'primary_key': schema.primary_key
        }

    with open(schema_file, 'w') as f:
        json.dump(schema_data, f, indent=2)
```

### 2. 스키마 복구 함수 추가

```python
def _load_schemas(self):
    """스키마 메타데이터 복구"""
    schema_file = os.path.join(self.db_dir, "schemas.json")

    if not os.path.exists(schema_file):
        return

    # 1. 스키마 파일 읽기
    with open(schema_file, 'r') as f:
        schema_data = json.load(f)

    # 2. 스키마 객체 생성
    for table_name, data in schema_data.items():
        schema = TableSchema(...)
        self.executor.schemas[table_name] = schema

        # 3. 인덱스 재구축
        if schema.primary_key:
            self.executor.indexes[table_name][schema.primary_key] = BTree()

            # 4. 기존 데이터로 인덱스 채우기
            records = self.storage.scan_table(table_name)
            for record in records:
                pk_value = record.get(schema.primary_key)
                page_id = record.get('_page_id')
                slot_id = record.get('_slot_id')
                index.insert(pk_value, (page_id, slot_id))
```

### 3. 호출 시점

```python
# CREATE TABLE 시 저장
def _execute_modification(self, ast):
    if query_type == 'CREATE_TABLE':
        result = self.executor.execute(ast)
        self._save_schemas()  # ✅ 스키마 저장

# 데이터베이스 종료 시 저장
def close(self):
    self._save_schemas()  # ✅ 스키마 저장
    self.storage.flush()
    self.wal.checkpoint()

# 데이터베이스 시작 시 복구
def _recover(self):
    self._load_schemas()  # ✅ 스키마 복구 (WAL 전에!)
    if os.path.exists(wal_log):
        self.wal.replay(self.storage)
```

## 복구 순서

### 올바른 복구 순서 (수정 후)

```
1. 스키마 복구
   ↓
   schemas.json → executor.schemas

2. 인덱스 재구축
   ↓
   기존 데이터 스캔 → B-Tree 재구축

3. WAL 재생
   ↓
   REDO: 커밋된 트랜잭션
   UNDO: 미완료 트랜잭션
```

### 잘못된 순서 (기존 코드)

```
1. WAL 재생 ❌
   ↓
   데이터는 복구되지만...

2. SELECT 실행
   ↓
   schemas가 없어서 에러! ❌
```

## 테스트 결과

### Before (에러 발생)

```
3. Restarting database (WAL recovery)
4. Checking data after recovery
Traceback (most recent call last):
  ...
ValueError: Table users does not exist
```

### After (정상 작동)

```
3. Restarting database (WAL recovery)
Recovering from WAL...
  REDO: INSERT into users
  REDO: INSERT into users
Recovery complete: REDO 2, UNDO 2

4. Checking data after recovery
   Found 2 users:
   - ID 1: Alice (active)
   - ID 2: Bob (active)

   => WAL Recovery successful! ✅
```

## 실제 DBMS의 메타데이터 관리

### MySQL

```
mydb/
├── users.ibd        # 데이터 + 인덱스 (InnoDB 파일)
├── users.frm        # 스키마 정의 (MySQL 5.7)
└── ib_logfile0      # InnoDB Redo Log
```

MySQL은 `.frm` 파일에 테이블 구조 저장

### PostgreSQL

```
base/12345/          # Database OID
├── 16384            # Table file (pg_class)
├── 16384_fsm        # Free Space Map
└── pg_control       # 시스템 메타데이터
```

PostgreSQL은 시스템 카탈로그에 메타데이터 저장

### SQLite

```
mydb.sqlite
```

SQLite는 `sqlite_master` 테이블에 스키마 저장 (데이터 파일 내부)

## 우리의 선택

**별도의 schemas.json 파일 사용**

### 장점
- 구현 간단
- 읽기 쉬움 (JSON)
- 독립적으로 관리 가능

### 단점
- 파일 분리로 인한 일관성 문제 가능성
- 실제 DBMS보다 단순함

### 개선 가능성

더 나은 방법:
1. **System Catalog 테이블** (PostgreSQL 방식)
   - 스키마도 테이블로 저장
   - WAL로 관리

2. **데이터 파일 헤더** (SQLite 방식)
   - 스키마를 데이터 파일에 포함
   - 파일 하나로 관리

## 배운 점

1. **메타데이터도 영속성이 필요하다**
   - 데이터만 저장하면 안 됨
   - 스키마, 인덱스 정보도 중요

2. **복구 순서가 중요하다**
   - 스키마 → 인덱스 → 데이터
   - 순서를 지켜야 함

3. **실제 DBMS는 더 복잡하다**
   - System Catalog
   - Dictionary Cache
   - 버전 관리

## 추가 개선 사항

### 현재 구현의 한계

1. **인덱스 재구축 비용**
   - 매번 전체 스캔하여 재구축
   - 대량 데이터에서 느림

2. **스키마 변경 미지원**
   - ALTER TABLE 없음
   - DROP TABLE도 스키마 파일 수동 관리 필요

3. **일관성 보장 부족**
   - schemas.json과 실제 데이터 불일치 가능

### 개선 방법

```python
# 1. 인덱스 저장 (직렬화)
def _save_indexes(self):
    # B-Tree를 pickle로 저장
    # 재구축 불필요

# 2. System Catalog 테이블
CREATE TABLE __system_tables (
    table_name TEXT,
    schema_json TEXT
)
# 스키마도 테이블로 관리

# 3. 트랜잭션 로깅
# CREATE TABLE도 WAL에 기록
LogRecord(tx_id, LogRecordType.CREATE_TABLE, {...})
```

## 결론

**메타데이터 관리는 DBMS의 핵심**

- ✅ 데이터 복구: WAL
- ✅ 메타데이터 복구: schemas.json
- ✅ 인덱스 복구: 재구축

모든 부분이 함께 작동해야 완전한 복구가 가능합니다! 🎯

---

**수정일:** 2026-01-16
**영향 범위:** database.py
**테스트:** 모든 예제 정상 작동 확인
