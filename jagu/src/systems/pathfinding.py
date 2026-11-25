"""BFS(너비 우선 탐색) 길찾기.  — 담당: 양다니엘

왜 BFS인가?
- 격자에서 한 칸 이동 비용이 모두 1로 같다.
- 이럴 때 BFS는 '가장 먼저 도착한 경로 = 최단 경로'를 보장한다.
- A*도 최단 경로를 찾지만 휴리스틱이 필요하고 코드가 길다.
  맵이 30×20 정도로 작아서 BFS로도 충분히 빠르다.

동작 원리
1. 시작 칸을 큐에 넣는다.
2. 큐 맨 앞 칸을 꺼내 상하좌우 이웃을 본다.
3. 아직 안 가 봤고 지나갈 수 있는 이웃이면
   '어디서 왔는지(came_from)'를 기록하고 큐 뒤에 넣는다.
4. 목표 칸을 꺼내면 came_from을 거꾸로 따라가 경로를 만든다.
"""
from collections import deque

# 상, 하, 좌, 우 (대각선 이동은 벽 모서리를 뚫고 지나가는 버그가 생겨서 쓰지 않음)
DIRECTIONS = ((0, -1), (0, 1), (-1, 0), (1, 0))


def bfs_path(start, goal, passable):
    """start에서 goal까지 최단 경로를 칸 좌표 리스트로 돌려준다.

    start, goal : (x, y) 칸 좌표
    passable    : passable(x, y) -> 그 칸을 지나갈 수 있으면 True
    반환        : [start 다음 칸, ..., goal]  /  start == goal 이면 []
                  갈 수 없으면 None
    """
    if start == goal:
        return []
    if not passable(*goal):
        return None

    queue = deque([start])
    came_from = {start: None}  # 방문 표시 겸 '이전 칸' 기록

    while queue:
        current = queue.popleft()
        if current == goal:
            break
        cx, cy = current
        for dx, dy in DIRECTIONS:
            nxt = (cx + dx, cy + dy)
            if nxt in came_from:
                continue
            if not passable(*nxt):
                continue
            came_from[nxt] = current
            queue.append(nxt)

    if goal not in came_from:
        return None

    # 목표에서 시작까지 거꾸로 따라간 뒤 뒤집는다
    path = []
    node = goal
    while node != start:
        path.append(node)
        node = came_from[node]
    path.reverse()
    return path


def bfs_distances(start, passable, max_dist=None):
    """start에서 갈 수 있는 모든 칸까지의 걸음 수를 {칸: 거리}로 돌려준다.

    max_dist를 주면 그 거리까지만 퍼진다.
    (소음 전파, 레벨 검사에서 같이 쓴다)
    """
    dist = {start: 0}
    queue = deque([start])
    while queue:
        cx, cy = queue.popleft()
        d = dist[(cx, cy)]
        if max_dist is not None and d >= max_dist:
            continue
        for dx, dy in DIRECTIONS:
            nxt = (cx + dx, cy + dy)
            if nxt in dist or not passable(*nxt):
                continue
            dist[nxt] = d + 1
            queue.append(nxt)
    return dist


def nearest_reachable(start, targets, passable):
    """targets 중 start에서 걸어서 가장 가까운 칸을 고른다. 없으면 None.
    (간수가 순찰로 돌아갈 때 가장 가까운 순찰 지점을 찾는 데 사용)"""
    if not targets:
        return None
    dist = bfs_distances(start, passable)
    best = None
    for t in targets:
        if t in dist and (best is None or dist[t] < dist[best]):
            best = t
    return best
