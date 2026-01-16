"""
Write-Ahead Logging (WAL)

크래시 복구를 위한 WAL 구현

원리:
1. 데이터 변경 전에 로그에 먼저 기록
2. 로그가 디스크에 쓰여진 후 데이터 변경
3. 크래시 발생 시 로그를 재생(replay)하여 복구

REDO vs UNDO:
- REDO: 커밋된 트랜잭션 재실행
- UNDO: 커밋 안 된 트랜잭션 취소
"""

import os
import json
import time
from typing import Dict, List, Any, Optional
from enum import Enum


class LogRecordType(Enum):
    """로그 레코드 타입"""
    BEGIN = 'BEGIN'
    COMMIT = 'COMMIT'
    ABORT = 'ABORT'
    INSERT = 'INSERT'
    UPDATE = 'UPDATE'
    DELETE = 'DELETE'
    CHECKPOINT = 'CHECKPOINT'


class LogRecord:
    """로그 레코드"""

    def __init__(self, tx_id: int, record_type: LogRecordType, data: Optional[Dict[str, Any]] = None):
        self.tx_id = tx_id
        self.record_type = record_type
        self.data = data or {}
        self.lsn = None  # Log Sequence Number (나중에 할당)
        self.timestamp = time.time()

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환"""
        return {
            'lsn': self.lsn,
            'tx_id': self.tx_id,
            'type': self.record_type.value,
            'data': self.data,
            'timestamp': self.timestamp
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> 'LogRecord':
        """딕셔너리에서 복원"""
        record = LogRecord(
            tx_id=d['tx_id'],
            record_type=LogRecordType(d['type']),
            data=d.get('data', {})
        )
        record.lsn = d.get('lsn')
        record.timestamp = d.get('timestamp', time.time())
        return record

    def __repr__(self):
        return f"LogRecord(lsn={self.lsn}, tx={self.tx_id}, type={self.record_type.value})"


class WAL:
    """
    Write-Ahead Log

    기능:
    - 로그 기록
    - 로그 재생 (REDO)
    - 체크포인트
    """

    def __init__(self, log_file: str):
        self.log_file = log_file
        self.next_lsn = 1
        self.active_transactions = set()  # 활성 트랜잭션 목록

        # 로그 파일이 있으면 LSN 복구
        if os.path.exists(log_file):
            self._recover_lsn()

    def _recover_lsn(self):
        """마지막 LSN 복구"""
        if not os.path.exists(self.log_file):
            return

        with open(self.log_file, 'r') as f:
            for line in f:
                if line.strip():
                    record_dict = json.loads(line)
                    lsn = record_dict.get('lsn', 0)
                    if lsn >= self.next_lsn:
                        self.next_lsn = lsn + 1

    def write_log(self, record: LogRecord) -> int:
        """
        로그 기록

        Returns:
            LSN (Log Sequence Number)
        """
        # LSN 할당
        record.lsn = self.next_lsn
        self.next_lsn += 1

        # 파일에 기록
        with open(self.log_file, 'a') as f:
            f.write(json.dumps(record.to_dict()) + '\n')
            f.flush()  # 즉시 디스크에 쓰기 (Durability)
            os.fsync(f.fileno())  # 확실한 디스크 쓰기

        # 활성 트랜잭션 관리
        if record.record_type == LogRecordType.BEGIN:
            self.active_transactions.add(record.tx_id)
        elif record.record_type in [LogRecordType.COMMIT, LogRecordType.ABORT]:
            self.active_transactions.discard(record.tx_id)

        return record.lsn

    def read_logs(self) -> List[LogRecord]:
        """모든 로그 읽기"""
        if not os.path.exists(self.log_file):
            return []

        logs = []
        with open(self.log_file, 'r') as f:
            for line in f:
                if line.strip():
                    record_dict = json.loads(line)
                    logs.append(LogRecord.from_dict(record_dict))

        return logs

    def replay(self, storage) -> Dict[str, Any]:
        """
        로그 재생 (크래시 복구)

        REDO: 커밋된 트랜잭션 재실행
        UNDO: 커밋 안 된 트랜잭션 취소

        Returns:
            복구 통계
        """
        print("=== WAL Recovery Started ===")

        logs = self.read_logs()

        if not logs:
            print("No logs to replay")
            return {'redo_count': 0, 'undo_count': 0}

        # 트랜잭션 상태 추적
        tx_status = {}  # {tx_id: 'COMMITTED' | 'ACTIVE'}

        # 1단계: 트랜잭션 상태 파악
        for log in logs:
            if log.record_type == LogRecordType.BEGIN:
                tx_status[log.tx_id] = 'ACTIVE'
            elif log.record_type == LogRecordType.COMMIT:
                tx_status[log.tx_id] = 'COMMITTED'
            elif log.record_type == LogRecordType.ABORT:
                tx_status[log.tx_id] = 'ABORTED'

        # 2단계: REDO - 커밋된 트랜잭션 재실행
        redo_count = 0
        for log in logs:
            if log.tx_id in tx_status and tx_status[log.tx_id] == 'COMMITTED':
                if log.record_type in [LogRecordType.INSERT, LogRecordType.UPDATE, LogRecordType.DELETE]:
                    self._redo_operation(log, storage)
                    redo_count += 1

        # 3단계: UNDO - 커밋 안 된 트랜잭션 취소
        undo_count = 0
        for log in reversed(logs):
            if log.tx_id in tx_status and tx_status[log.tx_id] == 'ACTIVE':
                if log.record_type in [LogRecordType.INSERT, LogRecordType.UPDATE, LogRecordType.DELETE]:
                    self._undo_operation(log, storage)
                    undo_count += 1

        print(f"Recovery complete: REDO {redo_count}, UNDO {undo_count}")

        return {'redo_count': redo_count, 'undo_count': undo_count}

    def _redo_operation(self, log: LogRecord, storage):
        """REDO 작업"""
        data = log.data

        if log.record_type == LogRecordType.INSERT:
            table_name = data['table']
            record = data['record']
            storage.insert_record(table_name, record)
            print(f"  REDO: INSERT into {table_name}")

        elif log.record_type == LogRecordType.UPDATE:
            table_name = data['table']
            page_id = data['page_id']
            slot_id = data['slot_id']
            new_record = data['new_record']
            storage.update_record(table_name, page_id, slot_id, new_record)
            print(f"  REDO: UPDATE {table_name} page={page_id} slot={slot_id}")

        elif log.record_type == LogRecordType.DELETE:
            table_name = data['table']
            page_id = data['page_id']
            slot_id = data['slot_id']
            storage.delete_record(table_name, page_id, slot_id)
            print(f"  REDO: DELETE from {table_name} page={page_id} slot={slot_id}")

    def _undo_operation(self, log: LogRecord, storage):
        """UNDO 작업"""
        data = log.data

        if log.record_type == LogRecordType.INSERT:
            # INSERT 취소 -> DELETE
            table_name = data['table']
            page_id = data.get('page_id')
            slot_id = data.get('slot_id')
            if page_id is not None and slot_id is not None:
                storage.delete_record(table_name, page_id, slot_id)
                print(f"  UNDO: DELETE from {table_name} (rollback INSERT)")

        elif log.record_type == LogRecordType.UPDATE:
            # UPDATE 취소 -> 이전 값으로 복원
            table_name = data['table']
            page_id = data['page_id']
            slot_id = data['slot_id']
            old_record = data.get('old_record')
            if old_record:
                storage.update_record(table_name, page_id, slot_id, old_record)
                print(f"  UNDO: Restore {table_name} page={page_id} slot={slot_id}")

        elif log.record_type == LogRecordType.DELETE:
            # DELETE 취소 -> INSERT
            table_name = data['table']
            old_record = data.get('old_record')
            if old_record:
                storage.insert_record(table_name, old_record)
                print(f"  UNDO: INSERT into {table_name} (rollback DELETE)")

    def checkpoint(self):
        """체크포인트 생성"""
        record = LogRecord(
            tx_id=0,
            record_type=LogRecordType.CHECKPOINT,
            data={'active_transactions': list(self.active_transactions)}
        )
        self.write_log(record)
        print(f"Checkpoint created at LSN {record.lsn}")

    def truncate(self):
        """로그 파일 정리 (체크포인트 이후)"""
        # 실제로는 체크포인트 이전 로그만 삭제
        # 여기서는 간단히 전체 삭제
        if os.path.exists(self.log_file):
            os.remove(self.log_file)
        self.next_lsn = 1
        print("WAL truncated")


# 테스트
if __name__ == '__main__':
    import shutil
    from storage import StorageEngine

    print("=== WAL Test ===\n")

    # 테스트 디렉토리
    if os.path.exists('./test_wal'):
        shutil.rmtree('./test_wal')

    os.makedirs('./test_wal', exist_ok=True)

    storage = StorageEngine('./test_wal')
    storage.create_table('users')

    wal = WAL('./test_wal/wal.log')

    # 1. 트랜잭션 시작
    print("1. 트랜잭션 시작")
    tx_id = 1
    wal.write_log(LogRecord(tx_id, LogRecordType.BEGIN))

    # 2. INSERT 로그 + 실행
    print("\n2. INSERT")
    record = {'id': 1, 'name': 'Alice', 'age': 25}
    page_id, slot_id = storage.insert_record('users', record)

    wal.write_log(LogRecord(tx_id, LogRecordType.INSERT, {
        'table': 'users',
        'record': record,
        'page_id': page_id,
        'slot_id': slot_id
    }))

    # 3. 커밋
    print("\n3. COMMIT")
    wal.write_log(LogRecord(tx_id, LogRecordType.COMMIT))

    # 4. 크래시 시뮬레이션
    print("\n4. 크래시 시뮬레이션 (스토리지 삭제)")
    storage2 = StorageEngine('./test_wal')
    storage2.create_table('users')

    print("\n5. WAL 재생")
    stats = wal.replay(storage2)
    print(f"   Stats: {stats}")

    # 데이터 확인
    records = storage2.scan_table('users')
    print(f"\n6. 복구된 데이터 ({len(records)} rows):")
    for r in records:
        print(f"   {r}")

    # 7. Checkpoint
    print("\n7. Checkpoint")
    wal.checkpoint()

    # 8. 로그 읽기
    print("\n8. 모든 로그 읽기")
    logs = wal.read_logs()
    for log in logs:
        print(f"   {log}")
