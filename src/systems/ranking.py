"""랭킹 정렬 (병합 정렬 직접 구현).  — 담당: 이예나

과제 규칙: 정렬은 sorted()/list.sort() 같은 내장 기능을 쓰지 않고 직접 구현.

왜 병합 정렬인가?
- 항상 O(n log n)이라 기록이 늘어나도 느려지지 않는다.
- '안정 정렬'이다: 클리어 시간이 같으면 먼저 세운 기록이 앞에 남는다.
  (삽입 정렬도 안정적이지만 기록이 많아지면 O(n²)이 된다)

동작 원리 (분할 정복)
1. 리스트를 반으로 계속 쪼갠다 (길이 1이 되면 이미 정렬된 것).
2. 정렬된 두 리스트를 앞에서부터 하나씩 비교하며 작은 것부터 합친다.
"""


def merge_sort(items, key=lambda x: x):
    """새로 정렬된 리스트를 돌려준다 (원본은 그대로)."""
    if len(items) <= 1:
        return list(items)
    mid = len(items) // 2
    left = merge_sort(items[:mid], key)
    right = merge_sort(items[mid:], key)
    return _merge(left, right, key)


def _merge(left, right, key):
    merged = []
    i = j = 0
    while i < len(left) and j < len(right):
        # <= 를 써야 같은 값일 때 왼쪽(먼저 온 기록)이 앞에 온다 → 안정 정렬
        if key(left[i]) <= key(right[j]):
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    while i < len(left):
        merged.append(left[i])
        i += 1
    while j < len(right):
        merged.append(right[j])
        j += 1
    return merged


def record_key(record):
    """랭킹 기준: 클리어 시간이 짧을수록, 같으면 남은 HP가 많을수록 위."""
    return (record["time"], -record.get("hp", 0))


def add_record(records, new_record, limit=5):
    """기록을 넣고 정렬해서 상위 limit개만 남긴다. (새 리스트, 새 기록의 등수 or None)"""
    ranked = merge_sort(list(records) + [new_record], key=record_key)[:limit]
    for i, r in enumerate(ranked):
        if r is new_record:
            return ranked, i + 1
    return ranked, None
