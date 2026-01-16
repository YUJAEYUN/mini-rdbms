"""
Transaction Manager

ACID 속성을 보장하는 트랜잭션 관리

기능:
- BEGIN, COMMIT, ROLLBACK
- Undo Log (Rollback 지원)
- Lock Manager (간단한 구현)
"""

import time
from typing import Dict, List, Any, Optional
from enum import Enum
import copy


class TransactionState(Enum):
    """트랜잭션 상태"""
    ACTIVE = 'ACTIVE'
    COMMITTED = 'COMMITTED'
    ABORTED = 'ABORTED'


class Transaction:
    """트랜잭션"""

    def __init__(self, tx_id: int):
        self.tx_id = tx_id
        self.state = TransactionState.ACTIVE
        self.start_time = time.time()
        self.undo_log = []  # [(operation, data), ...]
        self.locks = set()  # {(table, record_id), ...}

    def add_undo_log(self, operation: str, data: Dict[str, Any]):
        """Undo Log 추가"""
        self.undo_log.append({
            'operation': operation,
            'data': data,
            'timestamp': time.time()
        })

    def __repr__(self):
        return f"Transaction(id={self.tx_id}, state={self.state.value})"


class LockManager:
    """
    잠금 관리자 (간단한 구현)

    실제 DBMS에서는 더 복잡한 Lock Manager 사용:
    - Row-level locks
    - Table-level locks
    - Deadlock detection
    - Lock escalation
    """

    def __init__(self):
        self.locks = {}  # {resource_id: tx_id}

    def acquire_lock(self, tx_id: int, resource_id: tuple) -> bool:
        """잠금 획득"""
        if resource_id in self.locks:
            # 이미 잠긴 리소스
            if self.locks[resource_id] == tx_id:
                return True  # 같은 트랜잭션이면 OK
            else:
                return False  # 다른 트랜잭션이 잠금
        else:
            # 잠금 획득
            self.locks[resource_id] = tx_id
            return True

    def release_locks(self, tx_id: int):
        """트랜잭션의 모든 잠금 해제"""
        to_remove = [rid for rid, tid in self.locks.items() if tid == tx_id]
        for rid in to_remove:
            del self.locks[rid]


class TransactionManager:
    """
    트랜잭션 관리자

    ACID 보장:
    - Atomicity: Undo Log를 통한 Rollback
    - Consistency: 애플리케이션 레벨에서 보장
    - Isolation: Lock Manager
    - Durability: WAL (별도 모듈)
    """

    def __init__(self):
        self.transactions = {}  # {tx_id: Transaction}
        self.next_tx_id = 1
        self.lock_manager = LockManager()
        self.snapshot = {}  # {table_name: [records]} - Snapshot Isolation

    def begin_transaction(self) -> Transaction:
        """트랜잭션 시작"""
        tx_id = self.next_tx_id
        self.next_tx_id += 1

        tx = Transaction(tx_id)
        self.transactions[tx_id] = tx

        print(f"[TX-{tx_id}] BEGIN")
        return tx

    def commit_transaction(self, tx: Transaction):
        """트랜잭션 커밋"""
        if tx.state != TransactionState.ACTIVE:
            raise ValueError(f"Transaction {tx.tx_id} is not active")

        # 상태 변경
        tx.state = TransactionState.COMMITTED

        # 잠금 해제
        self.lock_manager.release_locks(tx.tx_id)

        # Undo Log 정리
        tx.undo_log.clear()

        print(f"[TX-{tx.tx_id}] COMMIT")

    def rollback_transaction(self, tx: Transaction, storage):
        """트랜잭션 롤백"""
        if tx.state != TransactionState.ACTIVE:
            raise ValueError(f"Transaction {tx.tx_id} is not active")

        print(f"[TX-{tx.tx_id}] ROLLBACK - Undoing {len(tx.undo_log)} operations")

        # Undo Log 역순으로 실행
        for log_entry in reversed(tx.undo_log):
            self._undo_operation(log_entry, storage)

        # 상태 변경
        tx.state = TransactionState.ABORTED

        # 잠금 해제
        self.lock_manager.release_locks(tx.tx_id)

        # Undo Log 정리
        tx.undo_log.clear()

        print(f"[TX-{tx.tx_id}] ROLLBACK complete")

    def _undo_operation(self, log_entry: Dict[str, Any], storage):
        """Undo 작업 수행"""
        operation = log_entry['operation']
        data = log_entry['data']

        if operation == 'INSERT':
            # INSERT 취소 -> DELETE
            table_name = data['table']
            page_id = data['page_id']
            slot_id = data['slot_id']
            storage.delete_record(table_name, page_id, slot_id)

        elif operation == 'UPDATE':
            # UPDATE 취소 -> 이전 값으로 복원
            table_name = data['table']
            page_id = data['page_id']
            slot_id = data['slot_id']
            old_record = data['old_record']
            storage.update_record(table_name, page_id, slot_id, old_record)

        elif operation == 'DELETE':
            # DELETE 취소 -> INSERT
            table_name = data['table']
            old_record = data['old_record']
            storage.insert_record(table_name, old_record)

    def acquire_lock(self, tx: Transaction, table_name: str, record_id: Any) -> bool:
        """레코드 잠금 획득"""
        resource_id = (table_name, record_id)

        success = self.lock_manager.acquire_lock(tx.tx_id, resource_id)

        if success:
            tx.locks.add(resource_id)

        return success

    def create_snapshot(self, table_name: str, records: List[Dict[str, Any]]):
        """스냅샷 생성 (Snapshot Isolation)"""
        self.snapshot[table_name] = copy.deepcopy(records)

    def get_snapshot(self, table_name: str) -> List[Dict[str, Any]]:
        """스냅샷 조회"""
        return self.snapshot.get(table_name, [])


# 테스트
if __name__ == '__main__':
    import os
    import shutil
    from storage import StorageEngine

    print("=== Transaction Manager Test ===\n")

    # 테스트 디렉토리
    if os.path.exists('./test_transaction'):
        shutil.rmtree('./test_transaction')

    storage = StorageEngine('./test_transaction')
    storage.create_table('accounts')

    tx_manager = TransactionManager()

    # 초기 데이터
    print("1. 초기 데이터 삽입")
    storage.insert_record('accounts', {'id': 1, 'name': 'Alice', 'balance': 1000})
    storage.insert_record('accounts', {'id': 2, 'name': 'Bob', 'balance': 500})

    records = storage.scan_table('accounts')
    for r in records:
        print(f"   {r}")

    # 2. 트랜잭션 시작
    print("\n2. 트랜잭션 시작")
    tx1 = tx_manager.begin_transaction()

    # 3. 업데이트 (Undo Log 기록)
    print("\n3. 업데이트")
    record = storage.get_record('accounts', 0, 0)
    old_record = copy.deepcopy(record)

    # Undo Log 추가
    tx1.add_undo_log('UPDATE', {
        'table': 'accounts',
        'page_id': 0,
        'slot_id': 0,
        'old_record': old_record
    })

    # 업데이트 실행
    record['balance'] = 1500
    storage.update_record('accounts', 0, 0, record)

    records = storage.scan_table('accounts')
    print("   After update:")
    for r in records:
        print(f"   {r}")

    # 4. 롤백
    print("\n4. 롤백")
    tx_manager.rollback_transaction(tx1, storage)

    records = storage.scan_table('accounts')
    print("   After rollback:")
    for r in records:
        print(f"   {r}")

    # 5. 새 트랜잭션 + 커밋
    print("\n5. 새 트랜잭션 + 커밋")
    tx2 = tx_manager.begin_transaction()

    # 업데이트
    record = storage.get_record('accounts', 0, 0)
    old_record = copy.deepcopy(record)

    tx2.add_undo_log('UPDATE', {
        'table': 'accounts',
        'page_id': 0,
        'slot_id': 0,
        'old_record': old_record
    })

    record['balance'] = 1200
    storage.update_record('accounts', 0, 0, record)

    # 커밋
    tx_manager.commit_transaction(tx2)

    records = storage.scan_table('accounts')
    print("   After commit:")
    for r in records:
        print(f"   {r}")

    # 6. Lock Manager 테스트
    print("\n6. Lock Manager 테스트")
    tx3 = tx_manager.begin_transaction()
    tx4 = tx_manager.begin_transaction()

    # TX3이 먼저 잠금
    success = tx_manager.acquire_lock(tx3, 'accounts', 1)
    print(f"   TX-{tx3.tx_id} acquire lock: {success}")

    # TX4가 같은 리소스 잠금 시도 (실패해야 함)
    success = tx_manager.acquire_lock(tx4, 'accounts', 1)
    print(f"   TX-{tx4.tx_id} acquire lock: {success}")

    # TX3 커밋 후 잠금 해제
    tx_manager.commit_transaction(tx3)

    # TX4가 다시 잠금 시도 (성공해야 함)
    success = tx_manager.acquire_lock(tx4, 'accounts', 1)
    print(f"   TX-{tx4.tx_id} acquire lock after TX3 commit: {success}")
