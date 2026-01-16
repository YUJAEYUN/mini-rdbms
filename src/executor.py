"""
Query Executor

AST를 실행하여 실제 데이터 조작 수행

기능:
- CREATE TABLE
- INSERT
- SELECT (with WHERE, ORDER BY, LIMIT)
- UPDATE
- DELETE
"""

from typing import Dict, List, Any, Optional
from storage import StorageEngine
from btree import BTree


class TableSchema:
    """테이블 스키마"""

    def __init__(self, table_name: str, columns: List[Dict[str, Any]], primary_key: Optional[str] = None):
        self.table_name = table_name
        self.columns = columns
        self.column_names = [col['name'] for col in columns]
        self.column_types = {col['name']: col['type'] for col in columns}
        self.primary_key = primary_key

    def validate_record(self, values: List[Any]) -> Dict[str, Any]:
        """값 목록을 레코드로 변환 및 검증"""
        if len(values) != len(self.columns):
            raise ValueError(f"Expected {len(self.columns)} values, got {len(values)}")

        record = {}
        for col, value in zip(self.columns, values):
            # 타입 검증 (간단히)
            if col['type'] == 'INTEGER' and not isinstance(value, int):
                raise TypeError(f"Column {col['name']} expects INTEGER, got {type(value)}")
            if col['type'] == 'TEXT' and not isinstance(value, str):
                raise TypeError(f"Column {col['name']} expects TEXT, got {type(value)}")

            record[col['name']] = value

        return record


class QueryExecutor:
    """쿼리 실행기"""

    def __init__(self, storage: StorageEngine):
        self.storage = storage
        self.schemas = {}  # {table_name: TableSchema}
        self.indexes = {}  # {table_name: {column_name: BTree}}

    def execute(self, ast: Dict[str, Any]) -> Any:
        """AST 실행"""
        query_type = ast['type']

        if query_type == 'CREATE_TABLE':
            return self._execute_create_table(ast)
        elif query_type == 'INSERT':
            return self._execute_insert(ast)
        elif query_type == 'SELECT':
            return self._execute_select(ast)
        elif query_type == 'UPDATE':
            return self._execute_update(ast)
        elif query_type == 'DELETE':
            return self._execute_delete(ast)
        else:
            raise NotImplementedError(f"Query type {query_type} not implemented")

    def _execute_create_table(self, ast: Dict[str, Any]) -> str:
        """CREATE TABLE 실행"""
        table_name = ast['table']
        columns = ast['columns']
        primary_key = ast.get('primary_key')

        # 스키마 저장
        schema = TableSchema(table_name, columns, primary_key)
        self.schemas[table_name] = schema

        # 스토리지에 테이블 생성
        self.storage.create_table(table_name)

        # Primary Key 인덱스 생성
        if primary_key:
            if table_name not in self.indexes:
                self.indexes[table_name] = {}
            self.indexes[table_name][primary_key] = BTree()

        return f"Table {table_name} created"

    def _execute_insert(self, ast: Dict[str, Any]) -> str:
        """INSERT 실행"""
        table_name = ast['table']
        values = ast['values']

        # 스키마 확인
        if table_name not in self.schemas:
            raise ValueError(f"Table {table_name} does not exist")

        schema = self.schemas[table_name]

        # 레코드 검증
        record = schema.validate_record(values)

        # 스토리지에 삽입
        page_id, slot_id = self.storage.insert_record(table_name, record)

        # Primary Key 인덱스 업데이트
        if schema.primary_key:
            pk_value = record[schema.primary_key]
            index = self.indexes[table_name][schema.primary_key]
            index.insert(pk_value, (page_id, slot_id))

        return f"1 row inserted"

    def _execute_select(self, ast: Dict[str, Any]) -> List[Dict[str, Any]]:
        """SELECT 실행"""
        table_name = ast['table']
        columns = ast['columns']
        where_clause = ast.get('where')
        order_by = ast.get('order_by')
        limit = ast.get('limit')

        # 스키마 확인
        if table_name not in self.schemas:
            raise ValueError(f"Table {table_name} does not exist")

        schema = self.schemas[table_name]

        # 인덱스 사용 가능 여부 확인
        records = self._get_records_with_index(table_name, where_clause, schema)

        # WHERE 필터링 (인덱스를 사용하지 않은 경우)
        if where_clause and not self._used_index(table_name, where_clause, schema):
            records = [r for r in records if self._evaluate_where(r, where_clause)]

        # 컬럼 선택
        if columns != ['*']:
            records = [{col: r.get(col) for col in columns} for r in records]

        # ORDER BY
        if order_by:
            records = sorted(records, key=lambda r: r.get(order_by, 0))

        # LIMIT
        if limit:
            records = records[:limit]

        return records

    def _get_records_with_index(self, table_name: str, where_clause: Optional[Dict],
                                schema: TableSchema) -> List[Dict[str, Any]]:
        """인덱스를 사용한 레코드 조회"""
        # 인덱스 사용 가능 여부 확인
        if (where_clause and
            where_clause['type'] == 'comparison' and
            where_clause['left'] == schema.primary_key and
            where_clause['operator'] == '='):

            # Primary Key 인덱스 사용
            pk_value = where_clause['right']
            index = self.indexes[table_name][schema.primary_key]
            location = index.search(pk_value)

            if location:
                page_id, slot_id = location
                record = self.storage.get_record(table_name, page_id, slot_id)
                return [record] if record else []

        # Full Table Scan
        return self.storage.scan_table(table_name)

    def _used_index(self, table_name: str, where_clause: Dict, schema: TableSchema) -> bool:
        """인덱스 사용 여부 확인"""
        return (where_clause['type'] == 'comparison' and
                where_clause['left'] == schema.primary_key and
                where_clause['operator'] == '=')

    def _execute_update(self, ast: Dict[str, Any]) -> str:
        """UPDATE 실행"""
        table_name = ast['table']
        updates = ast['updates']
        where_clause = ast.get('where')

        # 스키마 확인
        if table_name not in self.schemas:
            raise ValueError(f"Table {table_name} does not exist")

        # 대상 레코드 찾기
        records = self.storage.scan_table(table_name)

        if where_clause:
            records = [r for r in records if self._evaluate_where(r, where_clause)]

        # 업데이트 실행
        updated_count = 0
        for record in records:
            page_id = record['_page_id']
            slot_id = record['_slot_id']

            # 업데이트 적용
            for col, value in updates.items():
                record[col] = value

            # 내부 메타데이터 제거
            clean_record = {k: v for k, v in record.items()
                           if not k.startswith('_')}

            # 스토리지 업데이트
            self.storage.update_record(table_name, page_id, slot_id, clean_record)
            updated_count += 1

        return f"{updated_count} row(s) updated"

    def _execute_delete(self, ast: Dict[str, Any]) -> str:
        """DELETE 실행"""
        table_name = ast['table']
        where_clause = ast.get('where')

        # 스키마 확인
        if table_name not in self.schemas:
            raise ValueError(f"Table {table_name} does not exist")

        # 대상 레코드 찾기
        records = self.storage.scan_table(table_name)

        if where_clause:
            records = [r for r in records if self._evaluate_where(r, where_clause)]

        # 삭제 실행
        deleted_count = 0
        for record in records:
            page_id = record['_page_id']
            slot_id = record['_slot_id']

            self.storage.delete_record(table_name, page_id, slot_id)
            deleted_count += 1

        return f"{deleted_count} row(s) deleted"

    def _evaluate_where(self, record: Dict[str, Any], where_clause: Dict[str, Any]) -> bool:
        """WHERE 조건 평가"""
        if where_clause['type'] != 'comparison':
            raise NotImplementedError("Only comparison supported")

        left_value = record.get(where_clause['left'])
        operator = where_clause['operator']
        right_value = where_clause['right']

        if operator == '=':
            return left_value == right_value
        elif operator == '>':
            return left_value > right_value
        elif operator == '<':
            return left_value < right_value
        elif operator == '>=':
            return left_value >= right_value
        elif operator == '<=':
            return left_value <= right_value
        elif operator == '!=':
            return left_value != right_value
        else:
            raise NotImplementedError(f"Operator {operator} not supported")


# 테스트
if __name__ == '__main__':
    import os
    import shutil
    from parser import parse_sql

    print("=== Query Executor Test ===\n")

    # 테스트 디렉토리 생성
    if os.path.exists('./test_executor'):
        shutil.rmtree('./test_executor')

    storage = StorageEngine('./test_executor')
    executor = QueryExecutor(storage)

    # 1. CREATE TABLE
    print("1. CREATE TABLE")
    sql = "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER)"
    ast = parse_sql(sql)
    result = executor.execute(ast)
    print(f"   {result}\n")

    # 2. INSERT
    print("2. INSERT")
    test_data = [
        "INSERT INTO users VALUES (1, 'Alice', 25)",
        "INSERT INTO users VALUES (2, 'Bob', 30)",
        "INSERT INTO users VALUES (3, 'Charlie', 20)",
        "INSERT INTO users VALUES (4, 'David', 35)",
    ]

    for sql in test_data:
        ast = parse_sql(sql)
        result = executor.execute(ast)
        print(f"   {sql} -> {result}")

    # 3. SELECT *
    print("\n3. SELECT * FROM users")
    sql = "SELECT * FROM users"
    ast = parse_sql(sql)
    result = executor.execute(ast)
    for row in result:
        print(f"   {row}")

    # 4. SELECT with WHERE
    print("\n4. SELECT name, age FROM users WHERE age > 25")
    sql = "SELECT name, age FROM users WHERE age > 25"
    ast = parse_sql(sql)
    result = executor.execute(ast)
    for row in result:
        print(f"   {row}")

    # 5. SELECT with ORDER BY
    print("\n5. SELECT * FROM users ORDER BY age")
    sql = "SELECT * FROM users ORDER BY age"
    ast = parse_sql(sql)
    result = executor.execute(ast)
    for row in result:
        print(f"   {row}")

    # 6. SELECT with LIMIT
    print("\n6. SELECT * FROM users LIMIT 2")
    sql = "SELECT * FROM users LIMIT 2"
    ast = parse_sql(sql)
    result = executor.execute(ast)
    for row in result:
        print(f"   {row}")

    # 7. UPDATE
    print("\n7. UPDATE users SET age = 26 WHERE id = 1")
    sql = "UPDATE users SET age = 26 WHERE id = 1"
    ast = parse_sql(sql)
    result = executor.execute(ast)
    print(f"   {result}")

    # 확인
    sql = "SELECT * FROM users WHERE id = 1"
    ast = parse_sql(sql)
    result = executor.execute(ast)
    print(f"   Updated record: {result[0]}")

    # 8. DELETE
    print("\n8. DELETE FROM users WHERE age < 25")
    sql = "DELETE FROM users WHERE age < 25"
    ast = parse_sql(sql)
    result = executor.execute(ast)
    print(f"   {result}")

    # 확인
    sql = "SELECT * FROM users"
    ast = parse_sql(sql)
    result = executor.execute(ast)
    print(f"   Remaining records: {len(result)}")
    for row in result:
        print(f"   {row}")
