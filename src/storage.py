"""
Page-Based Storage Engine

MySQL InnoDB 스타일의 페이지 기반 스토리지
- 고정 크기 페이지 (4KB)
- 페이지 내 슬롯 기반 레코드 저장
- Free Space 관리
"""

import os
import json
import struct
from typing import Dict, List, Any, Optional

# 페이지 크기 (4KB - MySQL InnoDB와 동일)
PAGE_SIZE = 4096

# 페이지 헤더 크기
PAGE_HEADER_SIZE = 32


class Page:
    """
    고정 크기 페이지 (4KB)

    구조:
    - Header (32 bytes): page_id, slot_count, free_offset, etc.
    - Slot Directory: 레코드 오프셋 목록
    - Free Space
    - Records: 실제 데이터 (역순으로 저장)
    """

    def __init__(self, page_id: int):
        self.page_id = page_id
        self.slots = []  # [(offset, size), ...]
        self.records = {}  # {slot_id: record_data}
        self.free_offset = PAGE_SIZE  # 레코드는 뒤에서부터 저장

    def insert_record(self, record: Dict[str, Any]) -> Optional[int]:
        """
        레코드 삽입

        Returns:
            slot_id 또는 None (공간 부족)
        """
        # 레코드 직렬화
        record_data = json.dumps(record).encode('utf-8')
        record_size = len(record_data)

        # 공간 확인
        used_space = PAGE_HEADER_SIZE + len(self.slots) * 8  # 각 슬롯 8바이트
        available_space = self.free_offset - used_space

        if available_space < record_size + 8:  # 슬롯 공간 포함
            return None  # 공간 부족

        # 레코드 저장 (뒤에서부터)
        self.free_offset -= record_size
        slot_id = len(self.slots)
        self.slots.append((self.free_offset, record_size))
        self.records[slot_id] = record_data

        return slot_id

    def get_record(self, slot_id: int) -> Optional[Dict[str, Any]]:
        """레코드 조회"""
        if slot_id not in self.records:
            return None

        record_data = self.records[slot_id]
        return json.loads(record_data.decode('utf-8'))

    def update_record(self, slot_id: int, record: Dict[str, Any]) -> bool:
        """레코드 수정"""
        if slot_id not in self.records:
            return False

        # 기존 레코드 삭제 후 재삽입
        self.delete_record(slot_id)

        # 새 레코드 삽입 (같은 slot_id 유지)
        record_data = json.dumps(record).encode('utf-8')
        record_size = len(record_data)

        # 공간 확인 (간단히 구현)
        self.free_offset -= record_size
        self.slots[slot_id] = (self.free_offset, record_size)
        self.records[slot_id] = record_data

        return True

    def delete_record(self, slot_id: int) -> bool:
        """레코드 삭제 (삭제 마커)"""
        if slot_id not in self.records:
            return False

        del self.records[slot_id]
        self.slots[slot_id] = None  # 삭제 마커
        return True

    def get_all_records(self) -> List[Dict[str, Any]]:
        """모든 레코드 조회"""
        result = []
        for slot_id in sorted(self.records.keys()):
            record = self.get_record(slot_id)
            if record:
                result.append({'_slot_id': slot_id, **record})
        return result

    def to_bytes(self) -> bytes:
        """페이지를 바이트로 직렬화"""
        data = {
            'page_id': self.page_id,
            'slots': self.slots,
            'records': {k: v.decode('utf-8') for k, v in self.records.items()},
            'free_offset': self.free_offset
        }

        serialized = json.dumps(data).encode('utf-8')

        # 페이지 크기에 맞춰 패딩
        if len(serialized) > PAGE_SIZE:
            raise ValueError(f"Page size exceeds {PAGE_SIZE} bytes")

        return serialized + b'\x00' * (PAGE_SIZE - len(serialized))

    @staticmethod
    def from_bytes(data: bytes) -> 'Page':
        """바이트에서 페이지 복원"""
        # NULL 바이트 제거
        data = data.rstrip(b'\x00')
        page_data = json.loads(data.decode('utf-8'))

        page = Page(page_data['page_id'])
        page.slots = [tuple(s) if s else None for s in page_data['slots']]
        page.records = {int(k): v.encode('utf-8') for k, v in page_data['records'].items()}
        page.free_offset = page_data['free_offset']

        return page


class StorageEngine:
    """
    페이지 기반 스토리지 엔진

    기능:
    - 페이지 할당 및 관리
    - 디스크 I/O
    - Buffer Pool (간단한 캐시)
    """

    def __init__(self, db_dir: str):
        self.db_dir = db_dir
        self.table_files = {}  # {table_name: file_path}
        self.buffer_pool = {}  # {(table, page_id): Page} - 간단한 캐시
        self.page_counts = {}  # {table_name: page_count}

        os.makedirs(db_dir, exist_ok=True)

    def create_table(self, table_name: str):
        """테이블 생성 (파일 생성)"""
        file_path = os.path.join(self.db_dir, f"{table_name}.dat")
        self.table_files[table_name] = file_path
        self.page_counts[table_name] = 0

        # 빈 파일 생성
        if not os.path.exists(file_path):
            open(file_path, 'wb').close()

    def drop_table(self, table_name: str):
        """테이블 삭제"""
        if table_name in self.table_files:
            file_path = self.table_files[table_name]
            if os.path.exists(file_path):
                os.remove(file_path)
            del self.table_files[table_name]
            del self.page_counts[table_name]

    def allocate_page(self, table_name: str) -> Page:
        """새 페이지 할당"""
        if table_name not in self.table_files:
            self.create_table(table_name)

        page_id = self.page_counts[table_name]
        self.page_counts[table_name] += 1

        page = Page(page_id)
        self._write_page(table_name, page)

        return page

    def read_page(self, table_name: str, page_id: int) -> Optional[Page]:
        """페이지 읽기 (Buffer Pool 사용)"""
        # Buffer Pool 확인
        cache_key = (table_name, page_id)
        if cache_key in self.buffer_pool:
            return self.buffer_pool[cache_key]

        # 디스크에서 읽기
        if table_name not in self.table_files:
            return None

        file_path = self.table_files[table_name]
        if not os.path.exists(file_path):
            return None

        try:
            with open(file_path, 'rb') as f:
                f.seek(page_id * PAGE_SIZE)
                data = f.read(PAGE_SIZE)

                if len(data) < PAGE_SIZE:
                    return None

                page = Page.from_bytes(data)

                # Buffer Pool에 캐시
                self.buffer_pool[cache_key] = page

                return page
        except Exception as e:
            print(f"Error reading page: {e}")
            return None

    def _write_page(self, table_name: str, page: Page):
        """페이지 쓰기"""
        if table_name not in self.table_files:
            return

        file_path = self.table_files[table_name]

        with open(file_path, 'r+b' if os.path.exists(file_path) else 'wb') as f:
            f.seek(page.page_id * PAGE_SIZE)
            f.write(page.to_bytes())

        # Buffer Pool 업데이트
        cache_key = (table_name, page.page_id)
        self.buffer_pool[cache_key] = page

    def insert_record(self, table_name: str, record: Dict[str, Any]) -> tuple:
        """
        레코드 삽입

        Returns:
            (page_id, slot_id)
        """
        if table_name not in self.table_files:
            self.create_table(table_name)

        # 마지막 페이지에 삽입 시도
        page_count = self.page_counts.get(table_name, 0)

        if page_count > 0:
            page = self.read_page(table_name, page_count - 1)
            slot_id = page.insert_record(record)

            if slot_id is not None:
                self._write_page(table_name, page)
                return (page.page_id, slot_id)

        # 새 페이지 할당
        page = self.allocate_page(table_name)
        slot_id = page.insert_record(record)

        if slot_id is None:
            raise ValueError("Failed to insert record")

        self._write_page(table_name, page)
        return (page.page_id, slot_id)

    def get_record(self, table_name: str, page_id: int, slot_id: int) -> Optional[Dict[str, Any]]:
        """레코드 조회"""
        page = self.read_page(table_name, page_id)
        if not page:
            return None

        return page.get_record(slot_id)

    def scan_table(self, table_name: str) -> List[Dict[str, Any]]:
        """전체 테이블 스캔"""
        if table_name not in self.table_files:
            return []

        result = []
        page_count = self.page_counts.get(table_name, 0)

        for page_id in range(page_count):
            page = self.read_page(table_name, page_id)
            if page:
                records = page.get_all_records()
                for record in records:
                    # 내부 메타데이터 추가
                    record['_page_id'] = page_id
                    result.append(record)

        return result

    def update_record(self, table_name: str, page_id: int, slot_id: int,
                     record: Dict[str, Any]) -> bool:
        """레코드 수정"""
        page = self.read_page(table_name, page_id)
        if not page:
            return False

        success = page.update_record(slot_id, record)
        if success:
            self._write_page(table_name, page)

        return success

    def delete_record(self, table_name: str, page_id: int, slot_id: int) -> bool:
        """레코드 삭제"""
        page = self.read_page(table_name, page_id)
        if not page:
            return False

        success = page.delete_record(slot_id)
        if success:
            self._write_page(table_name, page)

        return success

    def flush(self):
        """Buffer Pool을 디스크에 쓰기"""
        for (table_name, page_id), page in self.buffer_pool.items():
            self._write_page(table_name, page)


# 테스트
if __name__ == '__main__':
    print("=== Storage Engine Test ===\n")

    import shutil
    if os.path.exists('./test_storage'):
        shutil.rmtree('./test_storage')

    storage = StorageEngine('./test_storage')

    # 테이블 생성
    print("1. 테이블 생성")
    storage.create_table('users')

    # 레코드 삽입
    print("\n2. 레코드 삽입")
    users = [
        {'id': 1, 'name': 'Alice', 'age': 25},
        {'id': 2, 'name': 'Bob', 'age': 30},
        {'id': 3, 'name': 'Charlie', 'age': 20},
    ]

    for user in users:
        page_id, slot_id = storage.insert_record('users', user)
        print(f"   INSERT {user} -> Page {page_id}, Slot {slot_id}")

    # 전체 스캔
    print("\n3. 전체 테이블 스캔")
    records = storage.scan_table('users')
    for record in records:
        print(f"   {record}")

    # 레코드 조회
    print("\n4. 레코드 조회")
    record = storage.get_record('users', 0, 0)
    print(f"   Page 0, Slot 0: {record}")

    # 레코드 수정
    print("\n5. 레코드 수정")
    storage.update_record('users', 0, 0, {'id': 1, 'name': 'Alice Updated', 'age': 26})
    record = storage.get_record('users', 0, 0)
    print(f"   Updated: {record}")

    # 레코드 삭제
    print("\n6. 레코드 삭제")
    storage.delete_record('users', 0, 1)
    records = storage.scan_table('users')
    print(f"   After delete: {len(records)} records")

    # 영속성 테스트
    print("\n7. 영속성 테스트 (재시작)")
    storage.flush()

    # 새 인스턴스
    storage2 = StorageEngine('./test_storage')
    storage2.table_files['users'] = './test_storage/users.dat'
    storage2.page_counts['users'] = 1
    records = storage2.scan_table('users')
    print(f"   After restart: {len(records)} records")
    for record in records:
        print(f"   {record}")
