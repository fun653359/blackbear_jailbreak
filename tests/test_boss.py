"""택시기사 보스 (3페이즈) 테스트."""
import random
from collections import deque

import pygame

from src import settings as S
from src.entities.taxi import LASTCALL_TIME, PHASE_START_HP, GhostLane
from src.levels import STAGE_COUNT
from tests.test_gameplay import make_world, place, step

T = S.TILE_SIZE


def _boss(assets, audio, phase=1):
    w = make_world(assets, audio, STAGE_COUNT)
    if phase > 1:
        w.taxi.start_at_phase(phase)
    w.taxi._set("roam", 99)
    return w, w.taxi


def _put_taxi(taxi, tile):
    taxi.rect.center = ((tile[0] + 0.5) * T, (tile[1] + 0.5) * T)
    taxi._origin = pygame.Vector2(taxi.rect.topleft)


def test_phases_follow_hp(assets, audio):
    w, taxi = _boss(assets, audio)
    assert taxi.phase == 1 and taxi.hp == S.TAXI_HP
    seen = []
    while taxi.hp > 0:
        taxi._set("crashed", 2.0)
        taxi.stun_hits = 0
        taxi.hit(w)
        seen.append(taxi.phase)
    assert seen.index(2) == S.TAXI_HP - PHASE_START_HP[2] - 1
    assert seen.index(3) == S.TAXI_HP - PHASE_START_HP[3] - 1
    assert taxi.state == "defeated"


def test_phase_change_starts_shift_shockwave(assets, audio):
    w, taxi = _boss(assets, audio)
    taxi.hp = PHASE_START_HP[2] + 1
    taxi._set("crashed", 2.0)
    taxi.hit(w)
    assert taxi.phase == 2 and taxi.state == "shift"
    place(w, taxi.tile)                      # 충격파 범위 한가운데 서 있으면
    hp = w.player.hp
    step(w, 120)
    assert w.player.hp < hp


def test_greedy_third_hit_is_punished_by_honk(assets, audio):
    w, taxi = _boss(assets, audio)
    taxi._set("crashed", 2.0)
    taxi.hit(w)
    assert taxi.state == "crashed"           # 한 대는 괜찮다
    taxi.hit(w)
    assert taxi.state == "honk"              # 두 대째: 경적으로 밀쳐낸다


def test_phase1_any_wall_crash_stuns(assets, audio):
    random.seed(1)
    w, taxi = _boss(assets, audio)
    _put_taxi(taxi, (12, 6))
    taxi._set_dir(pygame.Vector2(1, 0))
    taxi._set("charge", 99)
    place(w, (3, 9))
    for _ in range(240):
        w.player.hp = 5
        step(w)
        if taxi.state != "charge":
            break
    assert taxi.state == "crashed" and taxi.vulnerable


def test_phase2_wall_bump_continues_combo_then_overheats(assets, audio):
    random.seed(2)
    w, taxi = _boss(assets, audio, phase=2)
    _put_taxi(taxi, (12, 9))
    taxi._set_dir(pygame.Vector2(1, 0))
    taxi._start_charge()                     # 진짜 돌진: 콤보 큐가 채워진다
    states = []
    for _ in range(60 * 8):
        w.player.hp = 5
        w.player.invuln = 9                  # 이 테스트는 택시 동작만 본다
        step(w)
        if not states or states[-1] != taxi.state:
            states.append(taxi.state)
        if taxi.state == "crashed":
            break
    assert "drift" in states or "rev_wind" in states   # 콤보 큐: 드리프트·후진으로 이어 간다
    assert taxi.state == "crashed" and taxi.stun_kind in ("overheat", "barrier")


def test_barrier_crash_stuns_in_phase2(assets, audio):
    w, taxi = _boss(assets, audio, phase=2)
    # 1페이즈 지도: 4번째 줄 x=5..7 이 방벽(=). 그 오른쪽에서 왼쪽으로 돌진
    _put_taxi(taxi, (11, 4))
    taxi._set_dir(pygame.Vector2(-1, 0))
    taxi._set("charge", 99)
    place(w, (20, 13))
    for _ in range(120):
        step(w)
        if taxi.state != "charge":
            break
    assert taxi.state == "crashed" and taxi.stun_kind == "barrier"


def test_feint_then_real_charge(assets, audio):
    random.seed(4)
    w, taxi = _boss(assets, audio, phase=3)
    taxi.cfg["feint"], saved = 1.0, taxi.cfg["feint"]
    try:
        place(w, (4, 9))
        _put_taxi(taxi, (14, 9))
        taxi.charge_cd = 0
        taxi.close_t = 0
        taxi._start_windup(w, pygame.Vector2(-1, 0))
        assert taxi.feint
        states = []
        for _ in range(120):
            w.player.invuln = 9
            step(w)
            if not states or states[-1] != taxi.state:
                states.append(taxi.state)
        assert states[:4] == ["windup", "feint", "windup", "charge"]
    finally:
        taxi.cfg["feint"] = saved


def test_ghost_lane_warns_then_hits_only_inside(assets, audio):
    w, taxi = _boss(assets, audio, phase=2)
    taxi.lane_cd = 99
    place(w, (10, 9))
    row = w.player.tile[1]
    taxi.lanes.append(GhostLane("row", row, 1, 0.8, (w.tilemap.width, w.tilemap.height)))
    hp = w.player.hp
    step(w, 30)                              # 예고 중에는 안 맞는다
    assert w.player.hp == hp
    step(w, 90)
    assert w.player.hp < hp
    w2, taxi2 = _boss(assets, audio, phase=2)
    taxi2.lane_cd = 99
    place(w2, (10, 6))                       # 다른 줄에 있으면 안전
    taxi2.lanes.append(GhostLane("row", 9, 1, 0.5, (w2.tilemap.width, w2.tilemap.height)))
    hp2 = w2.player.hp
    _put_taxi(taxi2, (20, 13))
    step(w2, 120)
    assert w2.player.hp == hp2 and not taxi2.lanes


def test_phase3_charge_hits_for_two(assets, audio):
    w, taxi = _boss(assets, audio, phase=3)
    place(w, (6, 9))
    _put_taxi(taxi, (12, 9))
    taxi._set_dir(pygame.Vector2(-1, 0))
    taxi._set("charge", 99)
    hp = w.player.hp
    step(w, 40)
    assert w.player.hp == hp - 2


def test_checkpoint_starts_at_phase(assets, audio):
    w, taxi = _boss(assets, audio, phase=3)
    assert taxi.phase == 3 and taxi.hp == PHASE_START_HP[3]


def test_skills_are_resisted_in_later_phases(assets, audio):
    w1, t1 = _boss(assets, audio, 1)
    w3, t3 = _boss(assets, audio, 3)
    t1.freeze()
    t3.freeze()
    assert t3.timer < t1.timer


def test_combo_queue_runs_in_order_then_overheats(assets, audio):
    """콤보 큐(deque): 벽에 박을 때마다 앞에서 하나씩 꺼내고, 비면 엔진 과열로 기절."""
    from collections import deque
    w, taxi = _boss(assets, audio, phase=3)
    _put_taxi(taxi, (12, 9))
    taxi._set_dir(pygame.Vector2(1, 0))
    taxi._start_charge()
    taxi.queue = deque(["reverse", "drift"])
    taxi.combo_total = 3
    states = []
    for _ in range(60 * 10):
        w.player.hp = 5
        w.player.invuln = 9
        place(w, (3, 2))
        step(w)
        if not states or states[-1] != taxi.state:
            states.append(taxi.state)
        if taxi.state == "crashed":
            break
    assert states.index("rev_wind") < states.index("reverse") < states.index("drift")
    assert taxi.state == "crashed" and taxi.stun_kind in ("overheat", "barrier")


def test_luggage_lands_on_warned_circle(assets, audio):
    w, taxi = _boss(assets, audio, phase=1)
    place(w, (20, 12))
    _put_taxi(taxi, (5, 6))
    taxi._start_trunk(w)
    hp = w.player.hp
    step(w, 45)                                                          # 트렁크 열림(0.6초) 뒤 발사
    assert taxi.bags, "트렁크가 열리면 가방이 날아간다"
    zones = taxi.danger_zones(w.tilemap)[1]
    assert any(c.distance_to(w.player.feet) < 5 for c, r in zones)     # 발밑에 경고 원
    assert w.player.hp == hp                                             # 원이 다 차기 전엔 안 맞는다
    step(w, 90)
    assert w.player.hp < hp


def test_door_slam_hits_only_the_sides(assets, audio):
    w, taxi = _boss(assets, audio, phase=2)
    _put_taxi(taxi, (12, 9))
    top = taxi.door_rects()[0]
    p = w.player                                          # 옆구리(위)에 붙어 있음
    p.hitbox.midbottom = (top.centerx, top.bottom - 4)
    p._origin = pygame.Vector2(p.hitbox.topleft)
    assert taxi._beside(w)
    taxi._start_door(w)
    hp = w.player.hp
    step(w, 40)
    assert w.player.hp < hp
    w2, t2 = _boss(assets, audio, phase=2)
    _put_taxi(t2, (12, 9))
    place(w2, (20, 3))                                    # 멀리 있으면 안전
    t2._start_door(w2)
    hp2 = w2.player.hp
    step(w2, 40)
    assert w2.player.hp == hp2


def test_phase3_charge_leaves_fire(assets, audio):
    w, taxi = _boss(assets, audio, phase=3)
    _put_taxi(taxi, (4, 9))
    place(w, (20, 3))
    taxi._set_dir(pygame.Vector2(1, 0))
    taxi._start_charge()
    step(w, 30)
    assert taxi.fires


def test_last_stand_at_two_hp(assets, audio):
    w, taxi = _boss(assets, audio, phase=3)
    taxi.hp = 3
    taxi._set("crashed", 2.0)
    taxi.hit(w)
    # 크리에이터 r2: 막차 전 숨 돌릴 틈(lastcall)을 지나 큰 충격파(shift)
    assert taxi.last_stand and taxi.state == "lastcall" and taxi.phase_name == "막차"
    step(w, int(LASTCALL_TIME * 60) + 2)
    assert taxi.state == "shift"


def test_honk_flings_player_over_time_instead_of_teleporting(assets, audio):
    """경적에 맞으면 순간이동이 아니라 KNOCK_TIME 동안 붕 날아가고, 거리는 예전과 같다(120px). 공중에선 공격 불가."""
    w, taxi = _boss(assets, audio)
    p = w.player
    p.hitbox.midbottom = (int(taxi.rect.centerx), int(taxi.rect.bottom + 70))
    p._origin = pygame.Vector2(p.hitbox.topleft)
    start = pygame.Vector2(p.hitbox.midbottom)
    w.taxi_honk(taxi, 3.0, 1)
    assert p.knocked and pygame.Vector2(p.hitbox.midbottom) == start     # 맞은 그 프레임엔 아직 그 자리
    assert p.stunned                                                     # 날아가는 중엔 공격·능력 불가
    heights = []
    for _ in range(int(S.KNOCK_TIME * 60) + 10):
        heights.append(p.knock_pose()[0])
        step(w)
    moved = pygame.Vector2(p.hitbox.midbottom).distance_to(start)
    assert not p.knocked and 110 <= moved <= 125                          # 밀리는 거리는 그대로
    assert max(heights) > 15                                             # 붕 떴다가
    assert p.land_t < 0.4 and heights[-1] == 0                           # 내려앉음 (착지 먼지)


def test_every_honk_is_escapable_by_reading_it(assets, audio):
    """공정성: 어떤 경적이든 예고 시간 ≥ 반응 0.25초 + 원 밖까지 달리는 시간 (밀쳐내기·붙어 있기·콤보·깨어날 때 모두)."""
    from src.entities.taxi import FAIR_GAP, FAIR_REACT
    for phase in (1, 2, 3):
        w, taxi = _boss(assets, audio, phase)
        for windup, radius in ((0.1, 2.2), (0.35, 2.0), (0.5, taxi.cfg["honk_r"]), (0.45, 2.2)):
            taxi._start_honk("honk", windup, radius)
            need = FAIR_REACT + (radius * S.TILE_SIZE - FAIR_GAP) / S.PLAYER_RUN_SPEED
            assert taxi.timer >= need - 1e-9


def test_combo_graph_walk_starts_and_ends_with_a_crash_move():
    """콤보 그래프 걷기: 첫 동작·마지막 동작은 벽에 박는 동작(드리프트/후진), 가방·콜·경적은 한 번씩만."""
    from src.entities.taxi import COMBO_LEN, CRASH_MOVES, Taxi
    random.seed(7)
    taxi = Taxi.__new__(Taxi)
    for phase in (2, 3):
        for last in (False, True):
            taxi.phase, taxi.last_stand = phase, last
            for _ in range(500):
                combo = taxi._walk_combo()
                if not combo:
                    continue
                assert combo[0] in CRASH_MOVES and combo[-1] in CRASH_MOVES
                assert all(combo.count(x) <= 1 for x in ("trunk", "call", "honk"))
                assert len(combo) <= COMBO_LEN[phase] + 1 + (1 if last else 0)


def test_l_turn_charge_turns_at_the_fixed_corner(assets, audio):
    """ㄱ자 꺾기: 예고 때 정한 모퉁이에서 정확히 90° 꺾고, 꺾은 뒤 길도 위험 지역(예고)에 들어 있다."""
    random.seed(3)
    w, taxi = _boss(assets, audio, phase=3)
    _put_taxi(taxi, (4, 9))
    place(w, (16, 5))                                    # 줄을 피해 서 있다
    first = taxi._plan_turn(w)
    assert first is not None and taxi.turn is not None
    corner, second, path2 = taxi.turn
    rects, _ = taxi.danger_zones(w.tilemap)
    taxi._start_windup(w, first, feint_ok=False)
    taxi.timer = 0.01
    rects, _ = taxi.danger_zones(w.tilemap)
    assert any(r == path2 for r in rects)                 # 두 번째 구간도 미리 예고
    turned = False
    for _ in range(240):
        w.player.invuln = 9
        step(w)
        if taxi.state == "skid":
            assert taxi.pos.distance_to(corner) < 2 and taxi.dir == second
            turned = True
            break
    assert turned


def test_rush_hour_is_ordered_by_heap_and_always_leaves_a_safe_row(assets, audio):
    """막차 러시아워: 5줄이 우선순위 큐 순서(먼 줄 → 내 줄)로 출발하고, 다른 차선을 안 건너고 닿는 안전 칸이 있다."""
    from src.systems.pathfinding import bfs_distances
    for seed in range(20):
        random.seed(seed)
        w, taxi = _boss(assets, audio, phase=3)
        taxi.last_stand = True
        place(w, (random.randrange(3, 22), random.randrange(2, 14)))
        assert taxi._rush_hour(w)
        times = sorted(taxi.timeline)
        rows = [r for _, _, r in times]
        me = w.player.tile[1]
        assert len(rows) == 5 and rows[-1] == me                       # 내 줄이 마지막
        assert [abs(r - me) for r in rows] == sorted((abs(r - me) for r in rows), reverse=True)
        picked = set(rows)
        ok = lambda x, y: w.passable(x, y) and (y not in picked or y == me)
        assert any(t[1] not in picked for t in bfs_distances(w.player.tile, ok, max_dist=3))


def test_punish_honk_cannot_be_broken_by_skills(assets, audio):
    """[재현된 버그] '비키세요!' 밀쳐내기 경적을 그물·얼음으로 끊어 한 번 기절에 더 때리던 것 → 못 끊는다."""
    w, taxi = _boss(assets, audio, phase=2)
    taxi._set("crashed", 2.0)
    taxi.stun_kind, taxi.stun_hits = "wall", 0
    for _ in range(taxi.hit_limit()):
        taxi.hit(w)
    assert taxi.state == "honk" and taxi.punish
    assert not taxi.net() and not taxi.freeze() and not taxi.confuse()
    assert taxi.state == "honk"


def test_vertical_ghost_lane_does_not_hit_the_next_column():
    """[재현된 버그] 세로 콜 택시 판정이 116px라 옆 칸 가운데도 맞던 것 → 판정·예고 모두 택시 폭(52px)."""
    from src.entities.taxi import GhostLane
    lane = GhostLane("col", 5, 1, 0.0, (20, 12))
    r = lane.danger_rect(20 * S.TILE_SIZE, 12 * S.TILE_SIZE)
    assert r.w == S.TAXI_HITBOX[1] and lane.rect().w == S.TAXI_HITBOX[1]
    next_col_center = (6 + 0.5) * S.TILE_SIZE
    assert not r.collidepoint(next_col_center, 300)


def test_line_attacks_always_have_a_readable_windup(assets, audio):
    """막차에서도 돌진·드리프트·후진·가짜 뒤 진짜 예고는 LINE_FAIR(0.4초) 이상."""
    from src.entities.taxi import LINE_FAIR
    random.seed(5)
    w, taxi = _boss(assets, audio, phase=3)
    taxi.last_stand = True
    for nxt in ("drift", "reverse"):
        taxi.queue = deque([nxt])
        taxi._next_in_combo(w, bump=False)
        assert taxi.timer >= LINE_FAIR - 1e-9
    for _ in range(50):
        taxi._start_windup(w, pygame.Vector2(1, 0))
        assert taxi.timer >= LINE_FAIR - 1e-9


# ── 크리에이터 r1: 기절 도달 보장 · 캐리어 반격 · 정면 승부 · 컷인 ──
def test_far_stun_lasts_long_enough_to_reach(assets, audio):
    """기절 도달 보장: 멀리서 기절해도 '흑곰이 BFS 최단 거리로 달려와 한 대 칠' 시간은 남는다 (상한까지)."""
    from src.entities.taxi import STUN_REACH_MAX, STUN_REACH_SPARE
    w, taxi = _boss(assets, audio, phase=3)
    _put_taxi(taxi, (20, 9))
    place(w, (3, 9))
    taxi._set("crashed", 0.5)
    travel = taxi._reach_time(w)
    taxi._guarantee_reach(w)
    assert travel > 2.0                                        # 진짜 먼 곳
    assert taxi.timer >= min(STUN_REACH_MAX, travel + STUN_REACH_SPARE) - 1e-9
    place(w, (19, 9))                                          # 바로 옆이면 늘리지 않는다
    taxi._set("crashed", 1.0)
    taxi._guarantee_reach(w)
    assert taxi.timer == 1.0


def test_dodged_luggage_stays_and_is_picked_into_a_stack(assets, audio):
    """피한 가방은 바닥에 남고, 지나가면 스택에 쌓인다 (최대 BAG_CARRY_MAX, 마지막에 주운 것부터 던짐)."""
    from src.entities.taxi import BAG_CARRY_MAX, Luggage
    w, taxi = _boss(assets, audio, phase=1)
    taxi.bag_cd = 99
    _put_taxi(taxi, (20, 13))
    place(w, (5, 9))
    spots = [pygame.Vector2((x + 0.5) * T, 9.5 * T) for x in (8, 10, 12)]
    colors = [(1, 2, 3), (4, 5, 6), (7, 8, 9)]
    for spot, col in zip(spots, colors):
        bag = Luggage(taxi.pos, spot, 0.0, 0.1)
        bag.color = col
        taxi.bags.append(bag)
    step(w, 20)
    assert len(taxi.ground_bags) == 3 and w.player.hp == S.PLAYER_MAX_HP
    for _ in range(200):                                       # 오른쪽으로 걸어가며 줍기
        step(w, 1, move=(1, 0), run=True)
    assert len(w.bag_stack) == BAG_CARRY_MAX                   # 꽉 차면 더 안 줍는다
    assert w.bag_stack == colors[:BAG_CARRY_MAX]               # 주운 순서대로 쌓임 → 맨 위(pop)는 마지막 것
    assert len(taxi.ground_bags) == 1


def test_bag_counter_during_windup_then_taxi_is_wary(assets, audio):
    """예고 중(서서 준비)에 캐리어가 닿으면 카운터 기절. 그 뒤 경계 중엔 받아서 흑곰 발밑으로 되던진다(예고 원)."""
    from src.entities.taxi import BAG_THROW_FLIGHT, COUNTER_HITS
    w, taxi = _boss(assets, audio, phase=2)
    _put_taxi(taxi, (8, 9))
    place(w, (11, 7))                                          # 크리에이터 r2: 카운터는 COUNTER_RANGE(4칸) 안에서
    w.bag_stack = [(200, 0, 0), (0, 0, 200)]
    taxi._start_windup(w, pygame.Vector2(1, 0), feint_ok=False)
    taxi.timer = taxi.total = 5.0                              # 이 테스트는 예고가 길게 이어진다고 친다
    w.attack()
    assert w.bag_stack == [(200, 0, 0)] and taxi.thrown       # 스택 pop: 마지막에 주운 파란 가방이 날아감
    step(w, int(BAG_THROW_FLIGHT * 60) + 2)
    assert taxi.state == "crashed" and taxi.stun_kind == "counter"
    assert taxi.hit_limit() == COUNTER_HITS[2] and taxi.wary > 0
    taxi._set("windup", 5.0)                                   # 경계 중에 또 던지면
    n_bags = len(taxi.bags)
    w.attack_cd = 0                                            # 공격 쿨타임은 이 테스트와 상관없음
    w.attack()
    step(w, int(BAG_THROW_FLIGHT * 60) + 2)
    assert taxi.state == "windup"                              # 안 통하고
    assert len(taxi.bags) == n_bags + 1                        # 가방이 흑곰 쪽으로 되돌아온다 (바닥 원 예고)
    assert taxi.bags[-1].target.distance_to(w.player.feet) < 4


def test_bag_bounces_off_a_charging_taxi_and_can_be_picked_again(assets, audio):
    """달리는 택시엔 안 통한다 ('팅!') — 대신 가방이 바닥에 떨어져 다시 주울 수 있다."""
    from src.entities.taxi import ThrownBag
    random.seed(21)
    w, taxi = _boss(assets, audio, phase=2)
    _put_taxi(taxi, (8, 4))
    place(w, (12, 12))
    taxi._set("roam", 99)
    hp = taxi.hp
    taxi.thrown.append(ThrownBag(w.player.feet, (9, 9, 9)))
    step(w, 25)
    assert taxi.hp == hp and taxi.state == "roam"
    assert any(b.color == (9, 9, 9) for b in taxi.ground_bags)


def test_thrown_bag_finishing_blow_keeps_taxi_defeated(assets, audio):
    """[재현된 버그] 던진 캐리어로 마지막 한 대를 치면, 같은 프레임에 기절 상태 처리가 이어져 택시가 다시 돌아다녔다."""
    from src.entities.taxi import ThrownBag
    w, taxi = _boss(assets, audio, phase=3)
    _put_taxi(taxi, (8, 9))
    place(w, (13, 9))
    taxi.hp = 1
    taxi.last_stand = True
    taxi._set("crashed", 0.05)                                  # 가방이 닿는 프레임에 기절도 끝나는 상황
    taxi.stun_kind, taxi.stun_hits = "wall", 0
    taxi.thrown.append(ThrownBag(w.player.feet, (1, 1, 1)))
    taxi.thrown[0].t = 0.29
    step(w, 3)
    assert taxi.hp == 0 and taxi.state == "defeated" and w.girl is not None
    step(w, 60)
    assert taxi.state == "defeated"


def _chicken(assets, audio):
    w, taxi = _boss(assets, audio, phase=3)
    taxi.lane_cd = taxi.bag_cd = taxi.rush_cd = 99
    _put_taxi(taxi, (8, 9))
    place(w, (16, 9))
    random.seed(11)
    taxi.cfg["pincer"], saved = 0.0, taxi.cfg["pincer"]        # 협공 차선 없이 정면 승부만 본다
    taxi._start_chicken(w, pygame.Vector2(1, 0))
    taxi.cfg["pincer"] = saved
    return w, taxi


def test_chicken_parry_in_window_flips_taxi_for_three_hits(assets, audio):
    """정면 승부: 택시 앞코가 패리 창(PARRY_REACH) 안일 때 Space → 택시가 뒤집혀 3대 기절, 그중 1대는 바로."""
    from src.entities.taxi import CHICKEN_WIND, LINE_FAIR
    w, taxi = _chicken(assets, audio)
    assert taxi.chicken and taxi.state == "windup" and taxi.timer >= max(LINE_FAIR, CHICKEN_WIND) - 1e-9
    hp = taxi.hp
    for _ in range(240):
        step(w)
        if taxi.parry_window(w):
            break
    assert taxi.parry_window(w)
    w.attack()
    assert taxi.state == "crashed" and taxi.stun_kind == "parry"
    assert taxi.hp == hp - 1 and taxi.hit_limit() - taxi.stun_hits == 2
    assert w.player.hp == S.PLAYER_MAX_HP


def test_chicken_early_press_whiffs_and_late_stay_hurts(assets, audio):
    """너무 일찍 누르면 헛손질(굳음), 그대로 서 있으면 첫 정면 승부는 2칸 (크리에이터 r2: 첫 실수는 덜 아프게)."""
    from src.entities.taxi import CHICKEN_FIRST_DMG as CHICKEN_DMG, PARRY_WHIFF
    w, taxi = _chicken(assets, audio)
    w.attack()                                                 # 예고 중에 누름 = 너무 일찍
    assert w.player.busy >= PARRY_WHIFF - 1e-9 and taxi.chicken
    hp = w.player.hp
    for _ in range(240):
        step(w)
        if w.player.hp < hp:
            break
    assert w.player.hp == hp - CHICKEN_DMG


def test_dodged_chicken_crashes_without_combo(assets, audio):
    """정면 승부를 비키면 콤보 없이 벽에 박고 기절 (예고는 LINE_FAIR 이상이라 비킬 수 있다)."""
    w, taxi = _chicken(assets, audio)
    place(w, (16, 13))                                         # 줄 밖으로 비킴
    for _ in range(300):
        w.player.hp = 5
        step(w)
        if taxi.state != "windup" and taxi.state != "charge":
            break
    assert taxi.state == "crashed" and taxi.stun_kind in ("wall", "barrier") and not taxi.queue
    assert not taxi.chicken


def test_chicken_backs_up_for_a_run_up(assets, audio):
    """가까이서 정면 승부를 걸면 예고 동안 뒤로 물러나 거리를 벌린다 (패리 원이 읽힐 시간)."""
    w, taxi = _boss(assets, audio, phase=3)
    _put_taxi(taxi, (13, 9))
    place(w, (16, 9))
    before = taxi.pos.distance_to(w.player.feet)
    taxi._start_chicken(w, pygame.Vector2(1, 0))
    step(w, 30)
    assert taxi.state == "windup" and taxi.pos.distance_to(w.player.feet) > before + 80


def test_phase3_chicken_signal_does_not_loop_forever_behind_a_barrier(assets, audio):
    """[재현된 버그] 방벽 뒤에 숨어 있으면 '깜빡이 → 시야 막힘 → 깜빡이'가 영원히 반복되던 것 → 재시도 간격."""
    from src.tiles import BARRIER
    w, taxi = _boss(assets, audio, phase=3)
    taxi.lane_cd = taxi.bag_cd = 99
    tm = w.tilemap
    bx = next(x for x in range(tm.width) if tm.get(x, 4) == BARRIER)   # 4번째 줄 방벽 바로 아래에 숨음
    place(w, (bx, 5))
    _put_taxi(taxi, (bx + 1, 1))
    taxi._set("roam", 0.5)
    taxi.chicken_cd = 0
    signals = 0
    prev = taxi.state
    for _ in range(60 * 8):
        w.player.hp = 5
        w.player.invuln = 9
        step(w)
        if taxi.state == "signal" and prev != "signal":
            signals += 1
        prev = taxi.state
    assert signals <= 5                                        # 예전엔 8초에 11번 넘게 깜빡였다


def test_phase_change_and_counter_start_cutins(assets, audio):
    """페이즈 전환·막차는 큰 컷인, 패리는 작은 컷인. 컷인은 정해진 시간 뒤 사라진다."""
    from src.world import CUTIN_TIME
    w, taxi = _boss(assets, audio)
    taxi.hp = PHASE_START_HP[2] + 1
    taxi._set("crashed", 2.0)
    taxi.hit(w)
    assert w.cutin[0] == "phase" and w.cutin[2] == 2
    step(w, int(CUTIN_TIME["phase"] * 60) + 5)
    assert w.cutin is None or w.cutin[0] != "phase"
    w3, t3 = _boss(assets, audio, phase=3)
    t3.hp = 4
    t3._set("crashed", 2.0)
    t3.hit(w3)
    assert w3.cutin[0] == "last"


def test_space_during_chicken_windup_throws_a_held_bag_instead_of_whiffing(assets, audio):
    """화면에 'Space 카운터!'가 뜬 그대로: 정면 승부 예고 중에 캐리어를 들고 Space → 던진다 (헛손질 아님)."""
    w, taxi = _chicken(assets, audio)
    place(w, (13, 9))                                          # 던질 수 있는 거리(6.5칸) 안
    w.bag_stack = [(5, 5, 5)]
    w.attack()
    from src.entities.taxi import PARRY_WHIFF
    assert not w.bag_stack and taxi.thrown and w.player.busy < PARRY_WHIFF   # 던지는 동작(0.12초)일 뿐, 헛손질 아님


# ── 크리에이터 r2: 할증 · 콤보 미리보기 · 가방 받기 · 카운터 거리 · 계열 섞기 · 뒤차 콜 · 막차 숨 고르기 · 피니시 ──

def test_surcharge_heals_taxi_when_player_is_hit_but_never_crosses_a_phase(assets, audio):
    """할증: 2페이즈부터 흑곰이 맞으면 택시 체력이 찬다 (2페이즈 1칸, 3페이즈 2칸). 페이즈 시작 체력은 넘지 않는다. 1페이즈는 없음."""
    from src.entities.taxi import SURCHARGE_HEAL
    w, taxi = _boss(assets, audio)                         # 1페이즈: 할증 없음
    taxi.hp = S.TAXI_HP - 2
    assert w.damage_player(1) and taxi.hp == S.TAXI_HP - 2
    w, taxi = _boss(assets, audio, phase=2)
    taxi.hp = PHASE_START_HP[2] - 3
    assert w.damage_player(1) and taxi.hp == PHASE_START_HP[2] - 3 + SURCHARGE_HEAL[2] and w.surcharges == 1
    w, taxi = _boss(assets, audio, phase=3)
    taxi.hp = PHASE_START_HP[3] - 1                        # 3페이즈는 2칸이지만 시작 체력(8)에서 멈춘다
    assert w.damage_player(1) and taxi.hp == PHASE_START_HP[3]


def test_phase_two_small_hits_cost_two(assets, audio):
    """'미터기 두 배요~': 2페이즈부터 가방·문짝·몸통도 2칸."""
    from src.entities.taxi import Luggage
    w, taxi = _boss(assets, audio, phase=2)
    assert taxi.small_dmg == 2
    hp = w.player.hp
    bag = Luggage(taxi.pos, w.player.feet, 0.0, 0.1)
    w.taxi_bag_land(taxi, bag)
    assert w.player.hp == hp - 2


def test_combo_is_planned_at_windup_and_shown_then_used(assets, audio):
    """콤보 미리보기: 예고 순간 콤보를 정해 택시 밑에 보여 주고(맨 끝 '과열'), 돌진하면 그 순서 그대로 큐에 들어간다."""
    w, taxi = _boss(assets, audio, phase=2)
    _put_taxi(taxi, (6, 9))
    place(w, (13, 9))
    random.seed(4)
    taxi._start_windup(w, pygame.Vector2(1, 0), feint_ok=False)
    preview = taxi.combo_preview()
    assert preview and preview[-1] == "end" and preview[:-1] == taxi.plan
    plan = list(taxi.plan)
    taxi._start_charge(w)
    assert list(taxi.queue) == plan and taxi.plan is None
    assert taxi.combo_preview() == plan + ["end"]


def test_no_three_threats_of_the_same_family_in_a_row():
    """같은 계열 3연속 금지: 직전이 줄 공격이면 돌진(줄) 뒤 콤보는 줄 동작으로 시작하지 않고, 콤보 안에서도 줄이 세 번 잇지 않는다."""
    from src.entities.taxi import MOVE_FAMILY, Taxi
    random.seed(9)
    taxi = Taxi.__new__(Taxi)
    for phase in (2, 3):
        for last in (False, True):
            taxi.phase, taxi.last_stand = phase, last
            for prev in ("line", "area", "lane"):
                taxi.threats = deque([prev], maxlen=2)
                for _ in range(300):
                    fams = [prev, "line"] + [MOVE_FAMILY[m] for m in taxi._walk_combo()]
                    assert all(not (a == b == c) for a, b, c in zip(fams, fams[1:], fams[2:])), fams


def test_choose_switches_family_after_two_line_threats(assets, audio):
    """패턴 고르기: 줄 공격만 두 번 왔으면 줄을 맞춘 상태여도 돌진 대신 다른 계열(콜·가방)을 꺼낸다 (쿨타임 무시)."""
    w, taxi = _boss(assets, audio, phase=2)
    taxi.threats = deque(["line", "line"], maxlen=2)
    taxi.lane_cd = taxi.bag_cd = 99
    for _ in range(30):
        assert taxi._choose(w, pygame.Vector2(1, 0)) in ("lanes", "bags")


def test_catching_a_bag_with_good_timing_stacks_it_and_early_press_gets_hit(assets, audio):
    """가방 받기(2페이즈 새 몸동작): 원 안에서 착지 CATCH_WINDOW초 안에 Space → 안 맞고 스택에. 너무 일찍 누르면 맞는다."""
    from src.entities.taxi import CATCH_WINDOW, Luggage
    w, taxi = _boss(assets, audio, phase=2)
    _put_taxi(taxi, (4, 4))
    place(w, (13, 9))
    taxi.bags.append(Luggage(taxi.trunk_pos(), pygame.Vector2(w.player.feet), 0.0, 0.8))
    hp = w.player.hp
    while taxi.bags and taxi.bags[0].flight - taxi.bags[0].t > CATCH_WINDOW * 0.5:
        step(w)
    assert w.space_action()[0] == "받기"
    w.attack()
    step(w, 30)
    assert w.player.hp == hp and len(w.bag_stack) == 1 and w.catches == 1
    w2, taxi2 = _boss(assets, audio, phase=2)
    _put_taxi(taxi2, (4, 4))
    place(w2, (13, 9))
    taxi2.bags.append(Luggage(taxi2.trunk_pos(), pygame.Vector2(w2.player.feet), 0.0, 0.8))
    while taxi2.bags[0].flight - taxi2.bags[0].t > 0.5:     # 착지 0.5초 전 = 너무 일찍
        step(w2)
    w2.attack()
    step(w2, 40)
    assert w2.player.hp == hp - 2 and not w2.bag_stack


def test_counter_needs_to_be_thrown_from_close(assets, audio):
    """카운터는 COUNTER_RANGE 안에서 던져야 들어간다. 멀리서 던진 가방은 '힘이 없다' — 튕기고 택시는 그대로."""
    from src.entities.taxi import BAG_THROW_FLIGHT, COUNTER_RANGE
    w, taxi = _boss(assets, audio, phase=2)
    _put_taxi(taxi, (6, 9))
    place(w, (12, 6))                                           # 약 6.7칸: 던질 수는 있지만 카운터 거리 밖
    assert taxi.pos.distance_to(w.player.feet) > COUNTER_RANGE * T
    w.bag_stack = [(1, 2, 3)]
    taxi._start_windup(w, pygame.Vector2(1, 0), feint_ok=False)
    taxi.timer = taxi.total = 5.0
    assert not taxi.counter_ready(w.player.feet) and w.space_action() is None   # 화면에도 '카운터' 안내가 안 뜬다
    w.attack()
    step(w, int(BAG_THROW_FLIGHT * 60) + 2)
    assert taxi.state == "windup" and taxi.counters == 0


def test_counter_prompt_only_when_the_bag_can_still_arrive_in_time(assets, audio):
    """'카운터' 안내는 지금 던져도 예고가 끝나기 전에 닿을 때만 (남은 예고 > 날아가는 시간)."""
    from src.entities.taxi import BAG_THROW_FLIGHT
    w, taxi = _boss(assets, audio, phase=2)
    _put_taxi(taxi, (8, 9))
    place(w, (11, 7))
    w.bag_stack = [(1, 2, 3)]
    taxi._start_windup(w, pygame.Vector2(1, 0), feint_ok=False)
    taxi.timer = BAG_THROW_FLIGHT + 0.2
    assert w.space_action() == ("카운터", True)
    taxi.timer = BAG_THROW_FLIGHT - 0.05
    assert w.space_action() != ("카운터", True)


def test_first_chicken_comes_alone_and_costs_two(assets, audio):
    """첫 정면 승부는 혼자: 콜 택시·가방이 남아 있으면 기다리고, 협공 차선도 없고, 맞아도 2칸."""
    from src.entities.taxi import CHICKEN_DMG, CHICKEN_FIRST_DMG
    w, taxi = _boss(assets, audio, phase=3)
    taxi.lanes.append(GhostLane("row", 3, 1, 1.0, (26, 16)))
    assert not taxi._chicken_ready(w)
    taxi.lanes.clear()
    assert taxi._chicken_ready(w)
    _put_taxi(taxi, (8, 9))
    place(w, (16, 9))
    taxi.cfg["pincer"], saved = 1.0, taxi.cfg["pincer"]         # 협공 확률 100%여도
    taxi.dodges.extend([1, 1, 1])
    taxi._start_chicken(w, pygame.Vector2(1, 0))
    taxi.cfg["pincer"] = saved
    assert not taxi.lanes                                         # 첫 번째는 협공 없음
    hp = w.player.hp
    for _ in range(240):
        step(w)
        if w.player.hp < hp:
            break
    assert w.player.hp == hp - CHICKEN_FIRST_DMG and CHICKEN_FIRST_DMG < CHICKEN_DMG


def test_last_stand_gives_a_quiet_breather_before_the_shockwave(assets, audio):
    """막차 직전 숨 돌릴 틈: 남은 위협을 모두 거두고 LASTCALL_TIME(2초 이상) 동안 위험 지역이 하나도 없다."""
    from src.entities.taxi import Fire, Luggage
    w, taxi = _boss(assets, audio, phase=3)
    taxi.lanes.append(GhostLane("row", 3, 1, 1.0, (26, 16)))
    taxi.bags.append(Luggage(taxi.pos, w.player.feet, 0.0, 1.0))
    taxi.fires.append(Fire(pygame.Vector2(200, 200)))
    taxi.hp = 4
    taxi._set("crashed", 2.0)
    taxi.hit(w)
    assert LASTCALL_TIME >= 2.0 and taxi.state == "lastcall"
    for _ in range(int((LASTCALL_TIME - 0.05) * 60)):
        rects, circles = taxi.danger_zones(w.tilemap)
        assert not rects and not circles and taxi.state == "lastcall"
        step(w)


def test_stun_call_runs_along_the_taxi_row_so_the_sides_are_safe(assets, audio):
    """뒤차 콜: 기절한 택시가 마지막으로 달리던 줄에 콜 택시 — 택시 옆구리(위·아래 줄)는 안전."""
    from src.entities.taxi import STUN_CALL_DELAY
    w, taxi = _boss(assets, audio, phase=3)
    _put_taxi(taxi, (10, 9))
    taxi._set_dir(pygame.Vector2(1, 0))
    taxi._set("crashed", 3.0)
    taxi.stun_call = STUN_CALL_DELAY
    place(w, (10, 11))
    step(w, int(STUN_CALL_DELAY * 60) + 2)
    assert len(taxi.lanes) == 1 and taxi.lanes[0].axis == "row" and taxi.lanes[0].index == 9
    rects, _ = taxi.danger_zones(w.tilemap)
    assert not any(r.colliderect(w.player.hitbox) for r in rects)


def test_space_hint_names_what_space_does(assets, audio):
    """Space 안내: 기절한 택시 옆 = 때리기, 정면 승부 길 위 = 막기."""
    w, taxi = _boss(assets, audio, phase=3)
    _put_taxi(taxi, (8, 9))
    place(w, (9, 10))
    taxi._set("crashed", 2.0)
    assert w.space_action() == ("때리기", True)
    w, taxi = _chicken(assets, audio)
    assert w.space_action()[0] == "막기"


def test_final_hit_plays_the_finisher(assets, audio):
    """마지막 한 대: 피니시 컷인('운행 종료!') + 멈칫 + 슬로우 모션."""
    w, taxi = _boss(assets, audio, phase=3)
    _put_taxi(taxi, (8, 9))
    place(w, (9, 10))
    taxi.hp = 1
    taxi.last_stand = True
    taxi._set("crashed", 2.0)
    w.attack()
    assert taxi.state == "defeated" and w.cutin[0] == "defeated" and w.slowmo > 0 and w.hitstop >= 0.3


def test_boss_mood_changes_per_phase_and_draws(assets, audio):
    """무대 분위기: 페이즈 → 무대 이름, 색감은 목표 쪽으로 천천히 바뀌고 그리기가 터지지 않는다."""
    from src import boss_mood
    w, taxi = _boss(assets, audio, phase=2)
    assert boss_mood.mood_of(taxi) == "p2"
    taxi.start_at_phase(3)
    taxi.last_stand = True
    assert boss_mood.mood_of(taxi) == "last"
    m = boss_mood.Mood()
    for _ in range(240):
        m.update(1 / 60, "last")
    assert abs(m.grade[1] - boss_mood.GRADES["last"][1]) < 20 and m.rain > 100
    surf = pygame.Surface((320, 180))
    m.apply_grade(surf)
    m.draw_rain(surf, 1.0, pygame.Vector2(0, 0))
    m.draw_edge(surf, 1.0, "last")
    taxi._screen_rect = pygame.Rect(40, 40, 256, 128)
    boss_mood.draw_taxi_mood(surf, taxi, 1.0, "last")
