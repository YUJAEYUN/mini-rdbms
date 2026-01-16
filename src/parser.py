"""
SQL Parser

Tokenizer + Parser를 통해 SQL을 AST로 변환

지원 SQL:
- CREATE TABLE
- INSERT INTO
- SELECT (WHERE, ORDER BY, LIMIT)
- UPDATE
- DELETE
- BEGIN, COMMIT, ROLLBACK
"""

import re
from enum import Enum
from typing import List, Dict, Any, Optional


class TokenType(Enum):
    """토큰 타입"""
    # DDL
    CREATE = 'CREATE'
    TABLE = 'TABLE'
    DROP = 'DROP'

    # DML
    SELECT = 'SELECT'
    INSERT = 'INSERT'
    UPDATE = 'UPDATE'
    DELETE = 'DELETE'
    FROM = 'FROM'
    WHERE = 'WHERE'
    INTO = 'INTO'
    VALUES = 'VALUES'
    SET = 'SET'
    ORDER = 'ORDER'
    BY = 'BY'
    LIMIT = 'LIMIT'

    # 트랜잭션
    BEGIN = 'BEGIN'
    COMMIT = 'COMMIT'
    ROLLBACK = 'ROLLBACK'

    # 타입
    INTEGER = 'INTEGER'
    TEXT = 'TEXT'
    PRIMARY = 'PRIMARY'
    KEY = 'KEY'

    # 데이터
    IDENTIFIER = 'IDENTIFIER'
    NUMBER = 'NUMBER'
    STRING = 'STRING'

    # 연산자
    OPERATOR = 'OPERATOR'
    COMMA = 'COMMA'
    STAR = 'STAR'
    LPAREN = 'LPAREN'
    RPAREN = 'RPAREN'
    SEMICOLON = 'SEMICOLON'

    # 논리 연산자
    AND = 'AND'
    OR = 'OR'

    # 기타
    EOF = 'EOF'


class Token:
    """토큰"""
    def __init__(self, type: TokenType, value: Any):
        self.type = type
        self.value = value

    def __repr__(self):
        return f"Token({self.type.name}, {self.value!r})"


class Tokenizer:
    """SQL Tokenizer (Lexer)"""

    def __init__(self, sql: str):
        self.sql = sql
        self.tokens = []

    def tokenize(self) -> List[Token]:
        """SQL 문자열을 토큰 목록으로 변환"""
        patterns = [
            # DDL
            (TokenType.CREATE, r'\bCREATE\b'),
            (TokenType.TABLE, r'\bTABLE\b'),
            (TokenType.DROP, r'\bDROP\b'),

            # DML
            (TokenType.SELECT, r'\bSELECT\b'),
            (TokenType.INSERT, r'\bINSERT\b'),
            (TokenType.UPDATE, r'\bUPDATE\b'),
            (TokenType.DELETE, r'\bDELETE\b'),
            (TokenType.FROM, r'\bFROM\b'),
            (TokenType.WHERE, r'\bWHERE\b'),
            (TokenType.INTO, r'\bINTO\b'),
            (TokenType.VALUES, r'\bVALUES\b'),
            (TokenType.SET, r'\bSET\b'),
            (TokenType.ORDER, r'\bORDER\b'),
            (TokenType.BY, r'\bBY\b'),
            (TokenType.LIMIT, r'\bLIMIT\b'),

            # 트랜잭션
            (TokenType.BEGIN, r'\bBEGIN\b'),
            (TokenType.COMMIT, r'\bCOMMIT\b'),
            (TokenType.ROLLBACK, r'\bROLLBACK\b'),

            # 타입
            (TokenType.INTEGER, r'\bINTEGER\b'),
            (TokenType.TEXT, r'\bTEXT\b'),
            (TokenType.PRIMARY, r'\bPRIMARY\b'),
            (TokenType.KEY, r'\bKEY\b'),

            # 논리 연산자
            (TokenType.AND, r'\bAND\b'),
            (TokenType.OR, r'\bOR\b'),

            # 데이터
            (TokenType.NUMBER, r'\d+'),
            (TokenType.STRING, r"'[^']*'"),

            # 연산자
            (TokenType.OPERATOR, r'>=|<=|!=|=|>|<'),
            (TokenType.COMMA, r','),
            (TokenType.STAR, r'\*'),
            (TokenType.LPAREN, r'\('),
            (TokenType.RPAREN, r'\)'),
            (TokenType.SEMICOLON, r';'),

            # 식별자 (마지막에)
            (TokenType.IDENTIFIER, r'[a-zA-Z_][a-zA-Z0-9_]*'),
        ]

        # 정규식 결합
        pattern = '|'.join(f'(?P<{name.name}>{pat})' for name, pat in patterns)

        for match in re.finditer(pattern, self.sql, re.IGNORECASE):
            token_type = TokenType[match.lastgroup]
            token_value = match.group()

            # 문자열에서 따옴표 제거
            if token_type == TokenType.STRING:
                token_value = token_value[1:-1]
            elif token_type == TokenType.NUMBER:
                token_value = int(token_value)

            self.tokens.append(Token(token_type, token_value))

        self.tokens.append(Token(TokenType.EOF, None))
        return self.tokens


class Parser:
    """SQL Parser"""

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    def parse(self) -> Dict[str, Any]:
        """토큰을 AST로 변환"""
        token = self._current_token()

        if token.type == TokenType.CREATE:
            return self._parse_create()
        elif token.type == TokenType.INSERT:
            return self._parse_insert()
        elif token.type == TokenType.SELECT:
            return self._parse_select()
        elif token.type == TokenType.UPDATE:
            return self._parse_update()
        elif token.type == TokenType.DELETE:
            return self._parse_delete()
        elif token.type == TokenType.BEGIN:
            return self._parse_transaction('BEGIN')
        elif token.type == TokenType.COMMIT:
            return self._parse_transaction('COMMIT')
        elif token.type == TokenType.ROLLBACK:
            return self._parse_transaction('ROLLBACK')
        else:
            raise SyntaxError(f"Unexpected token: {token}")

    def _current_token(self) -> Token:
        """현재 토큰"""
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def _expect(self, token_type: TokenType) -> Any:
        """특정 타입의 토큰 확인 및 진행"""
        token = self._current_token()
        if token is None or token.type != token_type:
            raise SyntaxError(f"Expected {token_type}, got {token}")

        self.pos += 1
        return token.value

    def _parse_create(self) -> Dict[str, Any]:
        """CREATE TABLE 파싱"""
        self._expect(TokenType.CREATE)
        self._expect(TokenType.TABLE)
        table_name = self._expect(TokenType.IDENTIFIER)

        self._expect(TokenType.LPAREN)

        # 컬럼 정의
        columns = []
        primary_key = None

        while self._current_token().type != TokenType.RPAREN:
            col_name = self._expect(TokenType.IDENTIFIER)
            col_type = self._current_token().value
            self.pos += 1  # INTEGER or TEXT

            col_def = {'name': col_name, 'type': col_type}

            # PRIMARY KEY 확인
            if (self._current_token().type == TokenType.PRIMARY):
                self._expect(TokenType.PRIMARY)
                self._expect(TokenType.KEY)
                col_def['primary_key'] = True
                primary_key = col_name

            columns.append(col_def)

            # 콤마 확인
            if self._current_token().type == TokenType.COMMA:
                self._expect(TokenType.COMMA)

        self._expect(TokenType.RPAREN)

        return {
            'type': 'CREATE_TABLE',
            'table': table_name,
            'columns': columns,
            'primary_key': primary_key
        }

    def _parse_insert(self) -> Dict[str, Any]:
        """INSERT INTO 파싱"""
        self._expect(TokenType.INSERT)
        self._expect(TokenType.INTO)
        table_name = self._expect(TokenType.IDENTIFIER)

        self._expect(TokenType.VALUES)
        self._expect(TokenType.LPAREN)

        # 값 목록
        values = []
        while self._current_token().type != TokenType.RPAREN:
            token = self._current_token()
            if token.type == TokenType.NUMBER:
                values.append(self._expect(TokenType.NUMBER))
            elif token.type == TokenType.STRING:
                values.append(self._expect(TokenType.STRING))
            else:
                raise SyntaxError(f"Expected value, got {token}")

            if self._current_token().type == TokenType.COMMA:
                self._expect(TokenType.COMMA)

        self._expect(TokenType.RPAREN)

        return {
            'type': 'INSERT',
            'table': table_name,
            'values': values
        }

    def _parse_select(self) -> Dict[str, Any]:
        """SELECT 파싱"""
        self._expect(TokenType.SELECT)

        # 컬럼 목록
        columns = self._parse_columns()

        # FROM
        self._expect(TokenType.FROM)
        table_name = self._expect(TokenType.IDENTIFIER)

        # WHERE (선택)
        where_clause = None
        if (self._current_token() and
            self._current_token().type == TokenType.WHERE):
            self._expect(TokenType.WHERE)
            where_clause = self._parse_where()

        # ORDER BY (선택)
        order_by = None
        if (self._current_token() and
            self._current_token().type == TokenType.ORDER):
            self._expect(TokenType.ORDER)
            self._expect(TokenType.BY)
            order_by = self._expect(TokenType.IDENTIFIER)

        # LIMIT (선택)
        limit = None
        if (self._current_token() and
            self._current_token().type == TokenType.LIMIT):
            self._expect(TokenType.LIMIT)
            limit = self._expect(TokenType.NUMBER)

        return {
            'type': 'SELECT',
            'columns': columns,
            'table': table_name,
            'where': where_clause,
            'order_by': order_by,
            'limit': limit
        }

    def _parse_update(self) -> Dict[str, Any]:
        """UPDATE 파싱"""
        self._expect(TokenType.UPDATE)
        table_name = self._expect(TokenType.IDENTIFIER)

        self._expect(TokenType.SET)

        # SET 절
        updates = {}
        while True:
            col_name = self._expect(TokenType.IDENTIFIER)
            self._expect(TokenType.OPERATOR)  # =

            token = self._current_token()
            if token.type == TokenType.NUMBER:
                value = self._expect(TokenType.NUMBER)
            elif token.type == TokenType.STRING:
                value = self._expect(TokenType.STRING)
            else:
                raise SyntaxError(f"Expected value, got {token}")

            updates[col_name] = value

            if self._current_token().type == TokenType.COMMA:
                self._expect(TokenType.COMMA)
            else:
                break

        # WHERE
        where_clause = None
        if (self._current_token() and
            self._current_token().type == TokenType.WHERE):
            self._expect(TokenType.WHERE)
            where_clause = self._parse_where()

        return {
            'type': 'UPDATE',
            'table': table_name,
            'updates': updates,
            'where': where_clause
        }

    def _parse_delete(self) -> Dict[str, Any]:
        """DELETE 파싱"""
        self._expect(TokenType.DELETE)
        self._expect(TokenType.FROM)
        table_name = self._expect(TokenType.IDENTIFIER)

        # WHERE
        where_clause = None
        if (self._current_token() and
            self._current_token().type == TokenType.WHERE):
            self._expect(TokenType.WHERE)
            where_clause = self._parse_where()

        return {
            'type': 'DELETE',
            'table': table_name,
            'where': where_clause
        }

    def _parse_transaction(self, tx_type: str) -> Dict[str, Any]:
        """트랜잭션 명령 파싱"""
        self.pos += 1  # BEGIN/COMMIT/ROLLBACK
        return {'type': tx_type}

    def _parse_columns(self) -> List[str]:
        """컬럼 목록 파싱"""
        columns = []

        # * 처리
        if self._current_token().type == TokenType.STAR:
            self._expect(TokenType.STAR)
            return ['*']

        # 컬럼 목록
        columns.append(self._expect(TokenType.IDENTIFIER))

        while (self._current_token() and
               self._current_token().type == TokenType.COMMA):
            self._expect(TokenType.COMMA)
            columns.append(self._expect(TokenType.IDENTIFIER))

        return columns

    def _parse_where(self) -> Dict[str, Any]:
        """WHERE 절 파싱"""
        left = self._expect(TokenType.IDENTIFIER)
        operator = self._expect(TokenType.OPERATOR)

        # 값
        token = self._current_token()
        if token.type == TokenType.NUMBER:
            right = self._expect(TokenType.NUMBER)
        elif token.type == TokenType.STRING:
            right = self._expect(TokenType.STRING)
        else:
            raise SyntaxError(f"Expected value, got {token}")

        return {
            'type': 'comparison',
            'left': left,
            'operator': operator,
            'right': right
        }


def parse_sql(sql: str) -> Dict[str, Any]:
    """SQL 파싱 헬퍼 함수"""
    tokenizer = Tokenizer(sql)
    tokens = tokenizer.tokenize()

    parser = Parser(tokens)
    return parser.parse()


# 테스트
if __name__ == '__main__':
    import json

    print("=== SQL Parser Test ===\n")

    test_sqls = [
        "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER)",
        "INSERT INTO users VALUES (1, 'Alice', 25)",
        "SELECT name, age FROM users WHERE age > 20",
        "SELECT * FROM users",
        "UPDATE users SET age = 26 WHERE id = 1",
        "DELETE FROM users WHERE age < 20",
        "BEGIN",
        "COMMIT",
        "SELECT * FROM users ORDER BY age LIMIT 10",
    ]

    for sql in test_sqls:
        print(f"SQL: {sql}")
        try:
            ast = parse_sql(sql)
            print(f"AST: {json.dumps(ast, indent=2)}")
        except Exception as e:
            print(f"Error: {e}")
        print()
