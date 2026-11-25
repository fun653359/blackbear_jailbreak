"""타일 번호와 성질.

SOLID  : 지나갈 수 없음 (충돌)
OPAQUE : 시야를 가림 (창살 BARS는 지나갈 수 없지만 너머가 보인다)
GUARD_BLOCKED : 흑곰은 지나가지만 간수는 못 들어감 (환풍구) → 간수용 BFS에서만 막힌 칸
"""
FLOOR = 0
WALL = 1
BARS = 2
DOOR = 3        # 뚫린 출입구 (장식)
LOCKED = 4      # 잠긴 감옥문 — 열쇠로 연다
OPENED = 5      # 열린 감옥문
EXIT = 6        # 스테이지 출구
ASPHALT = 7     # 4스테이지 바닥
BARRIER = 8     # 4스테이지 콘크리트 방벽
LINE = 9        # 4스테이지 주차선 (바닥)
PROP = 10       # TV처럼 바닥 위에 놓인 물건 (못 지나가지만 시야는 안 가림)
VENT = 11       # 환풍구: 벽 속 통로. 흑곰만 기어서 지나가고, 안에 있으면 간수 눈에 안 보인다

SOLID = frozenset({WALL, BARS, LOCKED, BARRIER, PROP})
OPAQUE = frozenset({WALL, LOCKED, BARRIER, VENT})
GUARD_BLOCKED = frozenset({VENT})
FLOORS = frozenset({FLOOR, DOOR, OPENED, EXIT, ASPHALT, LINE})
