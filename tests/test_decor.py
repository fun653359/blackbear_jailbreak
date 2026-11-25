"""스테이지 가구 찾기 (BFS로 벽 덩어리 묶기) 테스트 — 그림만 바꾸고 규칙은 안 바뀌는지."""
from src.decor import MAX_PIECE, find_furniture
from src.levels import load_stage
from src.tiles import WALL


def _grid(rows):
    return [[WALL if c == "#" else 0 for c in row] for row in rows]


def test_small_inner_block_is_furniture_but_border_wall_is_not():
    tiles = _grid(["#######",
                   "#.....#",
                   "#.##..#",
                   "#.....#",
                   "#######"])
    f = find_furniture(tiles)
    assert set(f) == {(2, 2), (3, 2)}
    assert f[(2, 2)] == (True, True, True, False)       # 위·아래·왼쪽 열림, 오른쪽은 같은 덩어리
    assert f[(3, 2)] == (True, True, False, True)


def test_big_block_stays_a_wall():
    rows = ["#" * 8] + ["#." + "#" * 4 + ".#"] * 3 + ["#" + "." * 6 + "#", "#" * 8]
    tiles = _grid(rows)                                   # 안쪽 덩어리가 위 테두리에 붙어 있음
    assert find_furniture(tiles) == {}
    inner = _grid(["#########", "#.......#", "#.#####.#", "#.#####.#", "#.......#", "#########"])
    assert 10 > MAX_PIECE and find_furniture(inner) == {}  # 10칸 덩어리는 가구가 아니라 방 벽


def test_laundry_has_two_rows_of_washers():
    st = load_stage(3)
    f = find_furniture(st.tiles)
    assert len(f) == 8                                    # 세탁기 4대 × 2줄
    assert all(st.tiles[y][x] == WALL for x, y in f)      # 타일 번호는 그대로 벽 (못 지나가고 시야 가림)
