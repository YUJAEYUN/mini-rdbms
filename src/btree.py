"""
B-Tree Index Implementation

전통적인 RDBMS에서 사용하는 B-Tree 인덱스 구현
- 균형 잡힌 트리 구조
- O(log n) 검색/삽입/삭제
- 범위 검색 지원
"""

class BTreeNode:
    """B-Tree 노드"""

    def __init__(self, leaf=True):
        self.leaf = leaf
        self.keys = []      # 키 목록
        self.values = []    # 값 목록 (leaf node만)
        self.children = []  # 자식 노드 (internal node만)

    def __repr__(self):
        return f"BTreeNode(leaf={self.leaf}, keys={self.keys})"


class BTree:
    """
    B-Tree 인덱스

    특징:
    - 모든 leaf node가 같은 depth
    - 각 노드는 최소 t-1, 최대 2t-1개의 키
    - 정렬된 순서 유지
    """

    def __init__(self, t=3):
        """
        Args:
            t: 최소 degree (각 노드의 최소 자식 수)
        """
        self.root = BTreeNode(leaf=True)
        self.t = t  # minimum degree

    def search(self, key, node=None):
        """
        키 검색

        Returns:
            값 또는 None
        """
        if node is None:
            node = self.root

        # 현재 노드에서 키 찾기
        i = 0
        while i < len(node.keys) and key > node.keys[i]:
            i += 1

        # 키를 찾았으면
        if i < len(node.keys) and key == node.keys[i]:
            if node.leaf:
                return node.values[i]
            else:
                # Internal node에서는 자식으로 내려감
                return self.search(key, node.children[i])

        # Leaf node에 도달했는데 못 찾음
        if node.leaf:
            return None

        # 자식 노드에서 계속 찾기
        return self.search(key, node.children[i])

    def insert(self, key, value):
        """키-값 삽입"""
        root = self.root

        # Root가 가득 찼으면 분할
        if len(root.keys) == (2 * self.t - 1):
            new_root = BTreeNode(leaf=False)
            new_root.children.append(self.root)
            self._split_child(new_root, 0)
            self.root = new_root

        self._insert_non_full(self.root, key, value)

    def _insert_non_full(self, node, key, value):
        """가득 차지 않은 노드에 삽입"""
        i = len(node.keys) - 1

        if node.leaf:
            # Leaf node: 적절한 위치에 삽입
            node.keys.append(None)
            node.values.append(None)

            while i >= 0 and key < node.keys[i]:
                node.keys[i + 1] = node.keys[i]
                node.values[i + 1] = node.values[i]
                i -= 1

            node.keys[i + 1] = key
            node.values[i + 1] = value
        else:
            # Internal node: 적절한 자식 찾기
            while i >= 0 and key < node.keys[i]:
                i -= 1
            i += 1

            # 자식이 가득 찼으면 분할
            if len(node.children[i].keys) == (2 * self.t - 1):
                self._split_child(node, i)
                if key > node.keys[i]:
                    i += 1

            self._insert_non_full(node.children[i], key, value)

    def _split_child(self, parent, index):
        """자식 노드 분할"""
        t = self.t
        full_child = parent.children[index]
        new_child = BTreeNode(leaf=full_child.leaf)

        # 중간 키를 parent로 올림
        mid_key = full_child.keys[t - 1]

        # 새 노드에 오른쪽 절반 복사
        new_child.keys = full_child.keys[t:]
        full_child.keys = full_child.keys[:t - 1]

        if full_child.leaf:
            new_child.values = full_child.values[t:]
            full_child.values = full_child.values[:t - 1]
        else:
            new_child.children = full_child.children[t:]
            full_child.children = full_child.children[:t]

        # Parent에 중간 키 삽입
        parent.keys.insert(index, mid_key)
        parent.children.insert(index + 1, new_child)

    def delete(self, key):
        """키 삭제"""
        self._delete(self.root, key)

        # Root가 비었으면 조정
        if len(self.root.keys) == 0:
            if not self.root.leaf and len(self.root.children) > 0:
                self.root = self.root.children[0]

    def _delete(self, node, key):
        """재귀적으로 키 삭제"""
        i = 0
        while i < len(node.keys) and key > node.keys[i]:
            i += 1

        if node.leaf:
            if i < len(node.keys) and key == node.keys[i]:
                node.keys.pop(i)
                node.values.pop(i)
        else:
            if i < len(node.keys) and key == node.keys[i]:
                self._delete_from_internal(node, i)
            else:
                if i < len(node.children):
                    self._delete(node.children[i], key)

    def _delete_from_internal(self, node, index):
        """Internal node에서 삭제"""
        key = node.keys[index]

        if len(node.children[index].keys) >= self.t:
            # 왼쪽 자식에서 predecessor 가져오기
            predecessor = self._get_predecessor(node, index)
            node.keys[index] = predecessor[0]
            self._delete(node.children[index], predecessor[0])
        elif len(node.children[index + 1].keys) >= self.t:
            # 오른쪽 자식에서 successor 가져오기
            successor = self._get_successor(node, index)
            node.keys[index] = successor[0]
            self._delete(node.children[index + 1], successor[0])
        else:
            # 병합
            self._merge(node, index)
            self._delete(node.children[index], key)

    def _get_predecessor(self, node, index):
        """Predecessor 찾기"""
        current = node.children[index]
        while not current.leaf:
            current = current.children[-1]
        return (current.keys[-1], current.values[-1] if current.leaf else None)

    def _get_successor(self, node, index):
        """Successor 찾기"""
        current = node.children[index + 1]
        while not current.leaf:
            current = current.children[0]
        return (current.keys[0], current.values[0] if current.leaf else None)

    def _merge(self, node, index):
        """자식 노드 병합"""
        child = node.children[index]
        sibling = node.children[index + 1]

        # Parent의 키를 child로 내림
        child.keys.append(node.keys[index])

        # Sibling의 모든 키를 child로 병합
        child.keys.extend(sibling.keys)

        if child.leaf:
            child.values.extend(sibling.values)
        else:
            child.children.extend(sibling.children)

        # Parent에서 키와 sibling 제거
        node.keys.pop(index)
        node.children.pop(index + 1)

    def range_search(self, start_key, end_key):
        """
        범위 검색

        Returns:
            [(key, value), ...] 정렬된 리스트
        """
        result = []
        self._range_search(self.root, start_key, end_key, result)
        return result

    def _range_search(self, node, start_key, end_key, result):
        """재귀적으로 범위 검색"""
        i = 0

        while i < len(node.keys):
            # 왼쪽 자식 탐색
            if not node.leaf and node.keys[i] >= start_key:
                self._range_search(node.children[i], start_key, end_key, result)

            # 현재 키 확인
            if start_key <= node.keys[i] <= end_key:
                if node.leaf:
                    result.append((node.keys[i], node.values[i]))

            i += 1

        # 마지막 자식 탐색
        if not node.leaf and i < len(node.children):
            if i == 0 or node.keys[i - 1] <= end_key:
                self._range_search(node.children[i], start_key, end_key, result)

    def traverse(self):
        """전체 순회 (디버깅용)"""
        result = []
        self._traverse(self.root, result)
        return result

    def _traverse(self, node, result):
        """In-order 순회"""
        i = 0
        for i in range(len(node.keys)):
            if not node.leaf:
                self._traverse(node.children[i], result)

            if node.leaf:
                result.append((node.keys[i], node.values[i]))

        if not node.leaf:
            self._traverse(node.children[i + 1], result)


# 테스트
if __name__ == '__main__':
    print("=== B-Tree Index Test ===\n")

    btree = BTree(t=3)

    # 삽입
    print("1. 데이터 삽입")
    data = [(10, 'ten'), (20, 'twenty'), (5, 'five'), (6, 'six'),
            (12, 'twelve'), (30, 'thirty'), (7, 'seven'), (17, 'seventeen')]

    for key, value in data:
        btree.insert(key, value)
        print(f"   INSERT {key}: {value}")

    # 검색
    print("\n2. 검색")
    for key in [6, 12, 100]:
        result = btree.search(key)
        print(f"   SEARCH {key}: {result}")

    # 범위 검색
    print("\n3. 범위 검색 (5 ~ 15)")
    result = btree.range_search(5, 15)
    for key, value in result:
        print(f"   {key}: {value}")

    # 전체 순회
    print("\n4. 전체 순회 (정렬된 순서)")
    result = btree.traverse()
    for key, value in result:
        print(f"   {key}: {value}")

    # 삭제
    print("\n5. 삭제")
    btree.delete(6)
    print("   DELETE 6")
    result = btree.traverse()
    for key, value in result:
        print(f"   {key}: {value}")
