"""레벨 클리어 가능 검사 (상태 공간 BFS).  — 담당: 김태건 (레벨 설계·QA)

'열쇠를 어디서 줍고 어느 문을 여느냐'까지 상태에 넣어 BFS를 돌린다.
상태 = (현재 칸, 주운 열쇠 집합, 연 문 집합)
→ 시작에서 출구까지 가는 방법이 하나라도 있으면 클리어 가능.

기획 단계에서 지도를 고쳤을 때 '열쇠 없이 갇히는 지도'를
게임을 직접 해 보지 않고도 테스트로 바로 잡아낸다.
(간수·함정은 피해서 지나갈 수 있다고 보고 무시)
"""
from collections import deque

from src.tiles import SOLID, LOCKED


def check(stage):
    """(클리어 가능 여부, 최소 걸음 수 or None)"""
    tiles = stage.tiles
    h, w = len(tiles), len(tiles[0])
    door_of = {}
    for i, group in enumerate(stage.doors):
        for cell in group:
            door_of[cell] = i
    key_index = {k: i for i, k in enumerate(stage.keys)}
    goals = set(stage.exits)
    if not goals:  # 보스 스테이지: 택시 근처까지 갈 수 있으면 OK
        if stage.taxi is None:
            return False, None
        goals = {stage.taxi}

    def walkable(x, y, opened):
        if not (0 <= x < w and 0 <= y < h):
            return False
        t = tiles[y][x]
        if t == LOCKED:
            return door_of[(x, y)] in opened
        return t not in SOLID

    start = (stage.spawn, frozenset(), frozenset())
    if stage.spawn in key_index:
        start = (stage.spawn, frozenset({key_index[stage.spawn]}), frozenset())
    seen = {start}
    queue = deque([(start, 0)])
    while queue:
        (pos, keys, opened), steps = queue.popleft()
        if pos in goals:
            return True, steps
        x, y = pos
        nexts = []
        # 1) 걸어서 이동
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if walkable(nx, ny, opened):
                nk = keys | {key_index[(nx, ny)]} if (nx, ny) in key_index else keys
                nexts.append(((nx, ny), nk, opened))
            # 2) 옆 칸이 잠긴 문이고 남은 열쇠가 있으면 연다
            cell = (nx, ny)
            if cell in door_of and door_of[cell] not in opened and len(keys) > len(opened):
                nexts.append((pos, keys, opened | {door_of[cell]}))
        for state in nexts:
            if state not in seen:
                seen.add(state)
                queue.append((state, steps + 1))
    return False, None
