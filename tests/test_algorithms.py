"""알고리즘 단위 테스트 — pygame 없이 실행된다.  실행: python -m pytest -q"""
import os
import tempfile

from src.systems import guard_fsm as F
from src.systems.noise import listeners_in_range, noise_reach
from src.systems.pathfinding import bfs_distances, bfs_path, nearest_reachable
from src.systems.ranking import add_record, merge_sort
from src.systems.save_load import default_save, load, save
from src.systems.scoring import format_time, stars_for
from src.systems.sight import (bresenham, can_detect, cast_ray, has_line_of_sight,
                               in_view_cone, is_behind, visible_tiles)

MAP = [
    "#########",
    "#...#...#",
    "#.#.#.#.#",
    "#.#...#.#",
    "#########",
]


def passable(x, y):
    return 0 <= y < len(MAP) and 0 <= x < len(MAP[0]) and MAP[y][x] != "#"


def blocks(x, y):
    return not passable(x, y)


# ── BFS ──
def test_bfs_goes_around_walls():
    path = bfs_path((1, 1), (7, 1), passable)
    assert path[-1] == (7, 1)
    assert all(passable(*p) for p in path)
    # 붙어 있는 칸끼리만 이어져야 함
    prev = (1, 1)
    for p in path:
        assert abs(p[0] - prev[0]) + abs(p[1] - prev[1]) == 1
        prev = p
    assert len(path) == 10  # 최단 경로 걸음 수


def test_bfs_unreachable_and_same():
    assert bfs_path((1, 1), (0, 0), passable) is None
    assert bfs_path((1, 1), (1, 1), passable) == []


def test_bfs_distances_and_nearest():
    d = bfs_distances((1, 1), passable, max_dist=2)
    assert d[(1, 1)] == 0 and d[(1, 3)] == 2 and d[(3, 1)] == 2 and (3, 2) not in d
    assert nearest_reachable((1, 1), [(7, 3), (3, 1)], passable) == (3, 1)


# ── 시야 ──
def test_bresenham_endpoints_and_continuity():
    cells = bresenham(0, 0, 5, 2)
    assert cells[0] == (0, 0) and cells[-1] == (5, 2)
    for a, b in zip(cells, cells[1:]):
        assert max(abs(a[0] - b[0]), abs(a[1] - b[1])) == 1


def test_line_of_sight_blocked_by_wall():
    assert has_line_of_sight((1, 1), (3, 1), blocks)
    assert not has_line_of_sight((3, 1), (5, 1), blocks)  # (4,1)이 벽


def test_view_cone_angle_and_range():
    assert in_view_cone((0, 0), (1, 0), (5, 1), 90, 10)
    assert not in_view_cone((0, 0), (1, 0), (-5, 0), 90, 10)   # 뒤쪽
    assert not in_view_cone((0, 0), (1, 0), (20, 0), 90, 10)   # 너무 멂


def test_can_detect_respects_walls():
    T = 10
    guard = (1.5 * T, 1.5 * T)
    assert can_detect(guard, (1, 0), (3.5 * T, 1.5 * T), T, blocks, 90, 100)
    assert not can_detect(guard, (1, 0), (5.5 * T, 1.5 * T), T, blocks, 90, 100)  # 벽 뒤
    assert not can_detect(guard, (-1, 0), (3.5 * T, 1.5 * T), T, blocks, 90, 100)  # 등 뒤


def test_is_behind_for_takedown():
    assert is_behind((0, 0), (1, 0), (-8, 0), 10)
    assert not is_behind((0, 0), (1, 0), (8, 0), 10)
    assert not is_behind((0, 0), (1, 0), (-30, 0), 10)


def test_cast_ray_stops_at_wall():
    T = 10
    d = cast_ray((1.5 * T, 1.5 * T), 0.0, 100, T, blocks)
    assert 15 <= d <= 26  # (4,1) 벽 앞에서 멈춤


def test_visible_tiles():
    seen = visible_tiles((1, 1), 6, blocks, len(MAP[0]), len(MAP))
    assert (3, 1) in seen and (4, 1) in seen       # 벽 표면은 보임
    assert (5, 1) not in seen                      # 벽 너머는 안 보임


# ── 소음 ──
def test_noise_goes_around_walls():
    reach = noise_reach((1, 1), 4, passable)
    assert (3, 1) in reach and (5, 1) not in reach
    assert listeners_in_range((1, 1), 4, passable, [(3, 3), (7, 3)]) == [0]


# ── FSM ──
def test_fsm_main_loop():
    g = F.GuardFSM()
    assert g.handle(F.GLIMPSE) == (True, F.SUSPICIOUS)
    assert g.handle(F.SAW_PLAYER)[1] == F.CHASE
    assert g.handle(F.LOST_PLAYER)[1] == F.SEARCH
    assert g.handle(F.SEARCH_DONE)[1] == F.RETURN
    assert g.handle(F.BACK_ON_ROUTE)[1] == F.PATROL


def test_fsm_ko_is_final_and_unknown_event_ignored():
    g = F.GuardFSM()
    assert g.handle(F.ARRIVED) == (False, F.PATROL)
    g.handle(F.TAKEDOWN)
    assert g.state == F.KO
    assert g.handle(F.RADIO_CALL) == (False, F.KO)


def test_fsm_freeze_and_stun():
    g = F.GuardFSM(F.CHASE)
    g.handle(F.FREEZE)
    assert g.disabled
    g.handle(F.TIMER_DONE)
    assert g.state == F.SEARCH
    g.handle(F.HIT_FRONT)
    assert g.state == F.STUNNED
    g.handle(F.TIMER_DONE)
    assert g.state == F.CHASE


# ── 정렬·랭킹 ──
def test_merge_sort_matches_expected_and_is_stable():
    data = [5, 3, 9, 1, 3, 7, 0, -2]
    assert merge_sort(data) == [-2, 0, 1, 3, 3, 5, 7, 9]
    recs = [{"n": "a", "t": 2}, {"n": "b", "t": 1}, {"n": "c", "t": 2}]
    out = merge_sort(recs, key=lambda r: r["t"])
    assert [r["n"] for r in out] == ["b", "a", "c"]  # 같은 시간이면 먼저 온 a가 앞
    assert merge_sort([]) == []


def test_add_record_rank_and_limit():
    recs = [{"name": "A", "time": t, "hp": 3} for t in (50, 60, 70, 80, 90)]
    new = {"name": "NEW", "time": 65, "hp": 2}
    ranked, rank = add_record(recs, new, limit=5)
    assert rank == 3 and len(ranked) == 5 and ranked[-1]["time"] == 80
    slow = {"name": "S", "time": 999, "hp": 3}
    _, rank2 = add_record(ranked, slow, limit=5)
    assert rank2 is None


# ── 저장 ──
def test_save_roundtrip_and_corrupt_file():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "sub", "save.json")
        data = default_save()
        data["unlocked"] = 3
        data["skills"] = ["freeze"]
        assert save(path, data)
        assert load(path)["unlocked"] == 3
        with open(path, "w", encoding="utf-8") as f:
            f.write("{깨진 파일")
        assert load(path)["unlocked"] == 1  # 기본값으로 복구
        with open(path, "w", encoding="utf-8") as f:
            f.write('{"unlocked": 2}')       # 옛 버전 파일 → 빠진 항목 채움
        loaded = load(path)
        assert loaded["unlocked"] == 2 and "settings" in loaded


# ── 별점 ──
def test_stars_and_time_format():
    assert stars_for(50, 5, 5, 60) == 3
    assert stars_for(70, 5, 5, 60) == 2
    assert stars_for(50, 3, 5, 60) == 2
    assert stars_for(70, 3, 5, 60) == 1
    assert format_time(83.4) == "01:23.4"


def test_turn_toward_handles_opposite_direction():
    import pygame
    from src.mathutil import turn_toward
    v = pygame.Vector2(1, 0)
    for _ in range(30):
        v = turn_toward(v, (-1, 0.0001), 20)
    assert v.x < -0.99   # 정반대 방향으로도 끝까지 돈다 (lerp였으면 멈춤)
