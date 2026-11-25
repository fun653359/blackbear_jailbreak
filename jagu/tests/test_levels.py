"""스테이지 데이터 검사: 지도 형식, 물체 개수, 클리어 가능 여부."""
import pytest

from src.levels import STAGE_COUNT, STAGE_DEFS, load_stage
from src.levels.loader import LevelError, parse
from src.systems.level_check import check
from src.tiles import SOLID


@pytest.mark.parametrize("sid", range(1, STAGE_COUNT + 1))
def test_stage_parses_and_is_clearable(sid):
    st = load_stage(sid)
    ok, steps = check(st)
    assert ok, f"스테이지 {sid} 클리어 불가"
    # 테두리는 전부 막혀 있어야 함 (출구 제외)
    for x in range(st.width):
        for y in (0, st.height - 1):
            assert st.tiles[y][x] in SOLID or (x, y) in st.exits
    for y in range(st.height):
        for x in (0, st.width - 1):
            assert st.tiles[y][x] in SOLID or (x, y) in st.exits


def test_stage_progression_adds_one_new_element_each_stage():
    """레벨 디자인: 스테이지마다 새 요소를 하나씩 들이고, 마지막은 택시 보스.
    1=튜토리얼(함정·간수 더미·TV) 2=진짜 간수·가짜 TV 3=숨는 곳·환풍구 4=CCTV(+앞의 것 전부) 5=택시"""
    from src.tiles import VENT
    assert STAGE_COUNT == 5
    s1, s2, s3, s4, s5 = (load_stage(i) for i in range(1, 6))
    has_vent = [any(VENT in row for row in s.tiles) for s in (s1, s2, s3, s4, s5)]
    assert {k for k, _, _ in s1.traps} == {"spikes", "banana", "alarm"}
    assert s1.guards and all(g["dummy"] for g in s1.guards)
    assert any(t[2] for t in s1.tvs) and any(not t[2] for t in s1.tvs)
    assert s2.guards and not any(g["dummy"] for g in s2.guards) and s2.traps
    assert len(s2.doors) == 2 and any(t[2] for t in s2.tvs)
    assert s3.hides and has_vent[2] and not s3.cameras                      # 3에서 처음: 숨기·환풍구
    assert not (s1.hides or s2.hides or has_vent[0] or has_vent[1])
    assert s4.cameras and s4.hides and has_vent[3] and len(s4.guards) >= 3   # 4에서 처음: CCTV + 전부 조합
    assert not (s1.cameras or s2.cameras or s3.cameras)
    assert s5.taxi is not None and all(s.taxi is None for s in (s1, s2, s3, s4))


def test_every_prison_stage_hides_a_meme_card():
    from src.cards import CARD_ORDER
    found = [cid for sid in range(1, STAGE_COUNT + 1) for _, _, cid in load_stage(sid).cards]
    assert sorted(found) == sorted(CARD_ORDER)
    assert all(load_stage(sid).cards for sid in range(1, STAGE_COUNT))


def test_keys_enough_for_doors():
    for sid in range(1, STAGE_COUNT + 1):
        st = load_stage(sid)
        assert len(st.keys) >= len(st.doors)


def test_bad_map_is_rejected():
    bad = dict(STAGE_DEFS[0])
    bad["map"] = ["###", "#P", "###"]
    with pytest.raises(LevelError):
        parse(bad)
    bad["map"] = ["###", "#?#", "###"]
    with pytest.raises(LevelError):
        parse(bad)


def test_play_time_target():
    # 기준 시간 합 ≥ 5분 (과제 조건: 1회 플레이 5분 이상)
    assert sum(d["par_time"] for d in STAGE_DEFS) >= 300


@pytest.mark.parametrize("stage_id", range(1, STAGE_COUNT + 1))
def test_each_guard_starts_on_its_own_route(stage_id):
    """지도의 g와 STAGE["guards"]는 순서로 짝지어진다. 순서가 틀리면 간수끼리 순찰 경로가 뒤바뀌어
    시작하자마자 지도를 가로질러 간다 (실제로 스테이지 2에서 그랬음)."""
    st = load_stage(stage_id)
    for g in st.guards:
        sx, sy = g["start"]
        near = min(((sx - x) ** 2 + (sy - y) ** 2) ** 0.5 for x, y in g["route"])
        assert near <= 2.5, f"간수 시작 {g['start']}가 자기 순찰 경로 {g['route']}에서 멀다"
