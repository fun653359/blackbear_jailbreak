"""발소리·소음 전파 (거리 제한 플러드 필).  — 담당: 김태건 (감지 시스템)

소리는 직선이 아니라 '복도를 따라 돌아서' 퍼진다.
그래서 직선 거리 대신 BFS 걸음 수로 거리를 잰다.
- 같은 방 반대편 간수 → 걸음 수가 짧아서 들림
- 벽 너머 바로 옆방 간수 → 벽을 돌아가야 해서 걸음 수가 길면 안 들림

플러드 필 = 시작 칸에서 이웃으로 물감이 번지듯 퍼지는 탐색.
여기서는 BFS로 퍼지고, radius 걸음에서 멈춘다.
"""
from src.systems.pathfinding import bfs_distances


def noise_reach(source, radius, passable):
    """source 칸에서 radius 걸음 안에 소리가 닿는 칸 {칸: 걸음 수}."""
    return bfs_distances(source, passable, max_dist=radius)


def listeners_in_range(source, radius, passable, listener_tiles):
    """소리를 들은 청자의 인덱스 목록. listener_tiles: [(x, y), ...]"""
    reach = noise_reach(source, radius, passable)
    return [i for i, t in enumerate(listener_tiles) if t in reach]
