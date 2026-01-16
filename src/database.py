"""
Mini RDBMS - Main Database Interface

전통적인 RDBMS의 모든 컴포넌트 통합

사용법:
    db = MiniRDBMS("./data")
    db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER)")
    db.execute("INSERT INTO users VALUES (1, 'Alice', 25)")
    result = db.execute("SELECT * FROM users")
    db.close()
"""

import os
import json
from typing import Any, List, Dict, Optional

from storage import StorageEngine
from parser import parse_sql
from executor import QueryExecutor, TableSchema
from transaction import TransactionManager, Transaction
from wal import WAL, LogRecord, LogRecordType


class MiniRDBMS:
    """
    미니 RDBMS

    특징:
    - B-Tree 인덱스
    - 페이지 기반 스토리지
    - SQL 지원
    - ACID 트랜잭션
    - WAL 크래시 복구
    """

    def __init__(self, db_dir: str = "./data", auto_commit: bool = True):
        """
        Args:
            db_dir: 데이터베이스 디렉토리
            auto_commit: 자동 커밋 여부
        """
        self.db_dir = db_dir
        self.auto_commit = auto_commit

        # 디렉토리 생성
        os.makedirs(db_dir, exist_ok=True)

        # 컴포넌트 초기화
        self.storage = StorageEngine(db_dir)
        self.executor = QueryExecutor(self.storage)
        self.tx_manager = TransactionManager()
        self.wal = WAL(os.path.join(db_dir, "wal.log"))

        # 현재 트랜잭션
        self.current_tx = None

        # WAL 복구
        self._recover()

        print(f"MiniRDBMS initialized at {db_dir}")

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

    def _load_schemas(self):
        """스키마 메타데이터 복구"""
        schema_file = os.path.join(self.db_dir, "schemas.json")

        if not os.path.exists(schema_file):
            return

        with open(schema_file, 'r') as f:
            schema_data = json.load(f)

        for table_name, data in schema_data.items():
            schema = TableSchema(
                table_name=table_name,
                columns=data['columns'],
                primary_key=data.get('primary_key')
            )
            self.executor.schemas[table_name] = schema

            # 인덱스도 복구
            if schema.primary_key:
                from btree import BTree
                if table_name not in self.executor.indexes:
                    self.executor.indexes[table_name] = {}
                self.executor.indexes[table_name][schema.primary_key] = BTree()

                # 기존 데이터로 인덱스 재구축
                records = self.storage.scan_table(table_name)
                for record in records:
                    pk_value = record.get(schema.primary_key)
                    page_id = record.get('_page_id')
                    slot_id = record.get('_slot_id')
                    if pk_value is not None and page_id is not None and slot_id is not None:
                        self.executor.indexes[table_name][schema.primary_key].insert(
                            pk_value, (page_id, slot_id)
                        )

    def _recover(self):
        """크래시 복구"""
        # 스키마 메타데이터 복구
        self._load_schemas()

        # WAL 복구
        if os.path.exists(os.path.join(self.db_dir, "wal.log")):
            print("Recovering from WAL...")
            stats = self.wal.replay(self.storage)
            print(f"Recovery complete: {stats}")

    def execute(self, sql: str) -> Any:
        """
        SQL 실행

        Returns:
            SELECT: List[Dict]
            INSERT/UPDATE/DELETE: str (메시지)
            CREATE TABLE: str (메시지)
            BEGIN/COMMIT/ROLLBACK: str (메시지)
        """
        # 공백 제거
        sql = sql.strip()
        if not sql:
            return None

        # 세미콜론 제거
        if sql.endswith(';'):
            sql = sql[:-1]

        # SQL 파싱
        try:
            ast = parse_sql(sql)
        except Exception as e:
            raise SyntaxError(f"SQL parse error: {e}")

        # 쿼리 타입별 처리
        query_type = ast['type']

        if query_type == 'BEGIN':
            return self._begin_transaction()
        elif query_type == 'COMMIT':
            return self._commit_transaction()
        elif query_type == 'ROLLBACK':
            return self._rollback_transaction()
        elif query_type == 'SELECT':
            return self._execute_query(ast)
        else:
            # DML (INSERT/UPDATE/DELETE) 또는 DDL (CREATE TABLE)
            return self._execute_modification(ast)

    def _begin_transaction(self) -> str:
        """트랜잭션 시작"""
        if self.current_tx:
            raise ValueError("Transaction already active")

        self.current_tx = self.tx_manager.begin_transaction()

        # WAL 기록
        self.wal.write_log(LogRecord(self.current_tx.tx_id, LogRecordType.BEGIN))

        return f"Transaction {self.current_tx.tx_id} started"

    def _commit_transaction(self) -> str:
        """트랜잭션 커밋"""
        if not self.current_tx:
            raise ValueError("No active transaction")

        tx_id = self.current_tx.tx_id

        # WAL 기록
        self.wal.write_log(LogRecord(tx_id, LogRecordType.COMMIT))

        # 트랜잭션 커밋
        self.tx_manager.commit_transaction(self.current_tx)

        self.current_tx = None

        return f"Transaction {tx_id} committed"

    def _rollback_transaction(self) -> str:
        """트랜잭션 롤백"""
        if not self.current_tx:
            raise ValueError("No active transaction")

        tx_id = self.current_tx.tx_id

        # WAL 기록
        self.wal.write_log(LogRecord(tx_id, LogRecordType.ABORT))

        # 트랜잭션 롤백
        self.tx_manager.rollback_transaction(self.current_tx, self.storage)

        self.current_tx = None

        return f"Transaction {tx_id} rolled back"

    def _execute_query(self, ast: Dict[str, Any]) -> List[Dict[str, Any]]:
        """SELECT 쿼리 실행 (읽기 전용)"""
        return self.executor.execute(ast)

    def _execute_modification(self, ast: Dict[str, Any]) -> str:
        """DML/DDL 실행 (데이터 변경)"""
        query_type = ast['type']

        # 자동 커밋 모드에서 트랜잭션 시작
        auto_tx = False
        if self.auto_commit and not self.current_tx:
            self.current_tx = self.tx_manager.begin_transaction()
            self.wal.write_log(LogRecord(self.current_tx.tx_id, LogRecordType.BEGIN))
            auto_tx = True

        tx_id = self.current_tx.tx_id if self.current_tx else 0

        try:
            # WAL 기록 + 실행
            if query_type == 'INSERT':
                result = self._execute_insert_with_wal(ast, tx_id)
            elif query_type == 'UPDATE':
                result = self._execute_update_with_wal(ast, tx_id)
            elif query_type == 'DELETE':
                result = self._execute_delete_with_wal(ast, tx_id)
            elif query_type == 'CREATE_TABLE':
                result = self.executor.execute(ast)
                # 스키마 저장
                self._save_schemas()
            else:
                result = self.executor.execute(ast)

            # 자동 커밋
            if auto_tx:
                self.wal.write_log(LogRecord(tx_id, LogRecordType.COMMIT))
                self.tx_manager.commit_transaction(self.current_tx)
                self.current_tx = None

            return result

        except Exception as e:
            # 에러 발생 시 롤백
            if auto_tx and self.current_tx:
                self.wal.write_log(LogRecord(tx_id, LogRecordType.ABORT))
                self.tx_manager.rollback_transaction(self.current_tx, self.storage)
                self.current_tx = None
            raise e

    def _execute_insert_with_wal(self, ast: Dict[str, Any], tx_id: int) -> str:
        """INSERT + WAL"""
        table_name = ast['table']
        values = ast['values']

        # 스키마 확인
        schema = self.executor.schemas.get(table_name)
        if not schema:
            raise ValueError(f"Table {table_name} does not exist")

        # 레코드 생성
        record = schema.validate_record(values)

        # 스토리지에 삽입
        page_id, slot_id = self.storage.insert_record(table_name, record)

        # WAL 기록
        self.wal.write_log(LogRecord(tx_id, LogRecordType.INSERT, {
            'table': table_name,
            'record': record,
            'page_id': page_id,
            'slot_id': slot_id
        }))

        # Undo Log (트랜잭션 있으면)
        if self.current_tx:
            self.current_tx.add_undo_log('INSERT', {
                'table': table_name,
                'page_id': page_id,
                'slot_id': slot_id
            })

        # Primary Key 인덱스 업데이트
        if schema.primary_key:
            pk_value = record[schema.primary_key]
            index = self.executor.indexes[table_name][schema.primary_key]
            index.insert(pk_value, (page_id, slot_id))

        return "1 row inserted"

    def _execute_update_with_wal(self, ast: Dict[str, Any], tx_id: int) -> str:
        """UPDATE + WAL"""
        table_name = ast['table']
        updates = ast['updates']
        where_clause = ast.get('where')

        # 대상 레코드 찾기
        records = self.storage.scan_table(table_name)

        if where_clause:
            records = [r for r in records if self.executor._evaluate_where(r, where_clause)]

        # 업데이트 실행
        updated_count = 0
        for record in records:
            page_id = record['_page_id']
            slot_id = record['_slot_id']

            # 이전 값 저장
            old_record = {k: v for k, v in record.items() if not k.startswith('_')}

            # 업데이트 적용
            for col, value in updates.items():
                record[col] = value

            new_record = {k: v for k, v in record.items() if not k.startswith('_')}

            # WAL 기록
            self.wal.write_log(LogRecord(tx_id, LogRecordType.UPDATE, {
                'table': table_name,
                'page_id': page_id,
                'slot_id': slot_id,
                'old_record': old_record,
                'new_record': new_record
            }))

            # Undo Log
            if self.current_tx:
                self.current_tx.add_undo_log('UPDATE', {
                    'table': table_name,
                    'page_id': page_id,
                    'slot_id': slot_id,
                    'old_record': old_record
                })

            # 스토리지 업데이트
            self.storage.update_record(table_name, page_id, slot_id, new_record)
            updated_count += 1

        return f"{updated_count} row(s) updated"

    def _execute_delete_with_wal(self, ast: Dict[str, Any], tx_id: int) -> str:
        """DELETE + WAL"""
        table_name = ast['table']
        where_clause = ast.get('where')

        # 대상 레코드 찾기
        records = self.storage.scan_table(table_name)

        if where_clause:
            records = [r for r in records if self.executor._evaluate_where(r, where_clause)]

        # 삭제 실행
        deleted_count = 0
        for record in records:
            page_id = record['_page_id']
            slot_id = record['_slot_id']

            old_record = {k: v for k, v in record.items() if not k.startswith('_')}

            # WAL 기록
            self.wal.write_log(LogRecord(tx_id, LogRecordType.DELETE, {
                'table': table_name,
                'page_id': page_id,
                'slot_id': slot_id,
                'old_record': old_record
            }))

            # Undo Log
            if self.current_tx:
                self.current_tx.add_undo_log('DELETE', {
                    'table': table_name,
                    'old_record': old_record
                })

            # 스토리지 삭제
            self.storage.delete_record(table_name, page_id, slot_id)
            deleted_count += 1

        return f"{deleted_count} row(s) deleted"

    def close(self):
        """데이터베이스 종료"""
        # 활성 트랜잭션 커밋
        if self.current_tx:
            self._commit_transaction()

        # 스키마 저장
        self._save_schemas()

        # Buffer Pool flush
        self.storage.flush()

        # Checkpoint
        self.wal.checkpoint()

        print("MiniRDBMS closed")


# 테스트
if __name__ == '__main__':
    import shutil

    print("=== MiniRDBMS Test ===\n")

    # 테스트 디렉토리
    if os.path.exists('./test_db'):
        shutil.rmtree('./test_db')

    db = MiniRDBMS('./test_db')

    # 1. CREATE TABLE
    print("1. CREATE TABLE")
    result = db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER)")
    print(f"   {result}\n")

    # 2. INSERT
    print("2. INSERT")
    db.execute("INSERT INTO users VALUES (1, 'Alice', 25)")
    db.execute("INSERT INTO users VALUES (2, 'Bob', 30)")
    db.execute("INSERT INTO users VALUES (3, 'Charlie', 20)")
    print("   3 rows inserted\n")

    # 3. SELECT
    print("3. SELECT * FROM users")
    result = db.execute("SELECT * FROM users")
    for row in result:
        print(f"   {row}")

    # 4. SELECT with WHERE
    print("\n4. SELECT name, age FROM users WHERE age > 20")
    result = db.execute("SELECT name, age FROM users WHERE age > 20")
    for row in result:
        print(f"   {row}")

    # 5. UPDATE
    print("\n5. UPDATE users SET age = 26 WHERE id = 1")
    result = db.execute("UPDATE users SET age = 26 WHERE id = 1")
    print(f"   {result}")

    # 확인
    result = db.execute("SELECT * FROM users WHERE id = 1")
    print(f"   Updated: {result[0]}")

    # 6. 트랜잭션 테스트
    print("\n6. Transaction Test")
    db.execute("BEGIN")
    db.execute("UPDATE users SET age = 100 WHERE id = 2")
    result = db.execute("SELECT * FROM users WHERE id = 2")
    print(f"   Before rollback: {result[0]}")

    db.execute("ROLLBACK")
    result = db.execute("SELECT * FROM users WHERE id = 2")
    print(f"   After rollback: {result[0]}")

    # 7. DELETE
    print("\n7. DELETE FROM users WHERE age < 25")
    result = db.execute("DELETE FROM users WHERE age < 25")
    print(f"   {result}")

    result = db.execute("SELECT * FROM users")
    print(f"   Remaining: {len(result)} rows")

    # 8. 영속성 테스트
    print("\n8. Persistence Test")
    db.close()

    # 재시작
    print("\n9. Restart Database")
    db2 = MiniRDBMS('./test_db')
    result = db2.execute("SELECT * FROM users")
    print(f"   After restart: {len(result)} rows")
    for row in result:
        print(f"   {row}")

    db2.close()
