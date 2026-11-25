"""게임 규칙 통합 테스트: 실제 World를 화면 없이 돌린다.

- 자동 플레이 봇이 스테이지를 끝까지 깰 수 있는지 (진행 불가 버그 잡기)
- 간수 AI: 발견 → 추격 → 검거 / 소리 → 의심 / 기습 → 제압 / 정면 공격 → 무전
- 밈 능력 7종, 함정 3종, 가짜 TV
- 무작위 입력을 마구 넣어도 오류가 안 나는지 (실행 안정성)
"""
import random

import pygame
import pytest

from src import settings as S
from src.systems import guard_fsm as F
from src.systems.pathfinding import bfs_path
from src.systems.save_load import default_save
from src.levels import STAGE_COUNT
from src.world import World

T = S.TILE_SIZE
DT = 1 / 60


def make_world(assets, audio, stage_id, guards=True, save=None):
    w = World(stage_id, assets, audio, save or default_save(), lighting=False)
    if not guards:
        for g in w.guards:
            g.fsm.state = F.KO
    return w


def step(w, n=1, move=(0, 0), run=False):
    for _ in range(n):
        w.update(DT, None, move_override=(move, run))


def place(w, tile):
    """플레이어를 칸 가운데로 순간이동 (테스트용)."""
    p = w.player
    p.hitbox.center = (int((tile[0] + 0.5) * T), int((tile[1] + 0.5) * T))
    p._origin = pygame.Vector2(p.hitbox.topleft)
    w._update_visible()


def walk_to(w, goal, max_frames=4000):
    """BFS 경로를 따라 실제로 걸어간다. 도착하면 True."""
    frames = 0
    while frames < max_frames and w.status == "playing":
        center = pygame.Vector2((goal[0] + 0.5) * T, (goal[1] + 0.5) * T)
        if w.player.tile == goal and (w.player.feet - center).length() < 6:
            return True
        path = bfs_path(w.player.tile, goal, w.passable)
        if path is None:
            return False
        nxt = path[0] if path else goal
        target = pygame.Vector2((nxt[0] + 0.5) * T, (nxt[1] + 0.5) * T)
        d = target - w.player.feet
        if d.length() < 3:
            step(w)
        else:
            step(w, move=(d.x / d.length(), d.y / d.length()))
        frames += 1
    return w.player.tile == goal


def neighbors_of(w, tiles):
    out = []
    for x, y in tiles:
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if w.passable(*n) and n not in out:
                out.append(n)
    return out


def bot_clear(w, max_tasks=30):
    """열쇠 → 문 → TV → 출구 순으로 할 수 있는 일을 반복하는 봇."""
    for _ in range(max_tasks):
        if w.status != "playing":
            break
        here = w.player.tile
        keys = [k for k in w.keys if not k.taken and bfs_path(here, k.tile, w.passable) is not None]
        if keys:
            k = keys[0]
            assert walk_to(w, k.tile)
            w.interact()
            continue
        doors = [d for d in w.doors if not d.opened]
        if w.keys_held and doors:
            done = False
            for d in doors:
                for n in neighbors_of(w, d.tiles):
                    if bfs_path(here, n, w.passable) is not None:
                        assert walk_to(w, n)
                        w.interact()
                        done = d.opened
                        break
                if done:
                    break
            if done:
                continue
        tvs = [tv for tv in w.tvs if not tv.used and not tv.fake]
        tv_done = False
        for tv in tvs:
            for n in neighbors_of(w, [tv.tile]):
                if bfs_path(here, n, w.passable) is not None:
                    assert walk_to(w, n)
                    w.interact()
                    step(w, int(S.TV_WATCH_TIME * 60) + 10)
                    tv_done = tv.used
                    break
            if tv_done:
                break
        if tv_done:
            continue
        exit_tile = w.stage.exits[0]
        assert walk_to(w, exit_tile), "출구로 갈 수 없음"
        step(w, 2)
    return w.status


@pytest.mark.parametrize("stage_id", [1, 2, 3, 4])
def test_bot_can_clear_stage_without_guards(assets, audio, stage_id):
    w = make_world(assets, audio, stage_id, guards=False)
    assert bot_clear(w) == "cleared"
    assert all(tv.used for tv in w.tvs if not tv.fake)  # 진짜 TV까지 들렀는지
    assert w.stats["skills_gained"], "TV에서 밈 능력을 얻어야 함"


def test_tv_gives_random_new_skill_and_equips(assets, audio):
    save = default_save()
    w = make_world(assets, audio, 1, save=save)
    bot_clear(w)
    assert len(save["skills"]) == 1 and save["equipped"][0] == save["skills"][0]


# ── 간수 AI (스테이지 2) ──
def put_guard(w, i, tile, facing):
    g = w.guards[i]
    g.set_kind("normal")                      # 일반 동작 테스트는 보통 간수로
    g.pos = pygame.Vector2((tile[0] + 0.5) * T, (tile[1] + 0.5) * T)
    g.facing = pygame.Vector2(facing)
    g.face_target = pygame.Vector2(facing)
    g.route = [tile]
    g.look = []
    g.path = []
    return g


def test_guard_spots_chases_and_catches(assets, audio):
    w = make_world(assets, audio, 2)
    g = put_guard(w, 0, (10, 8), (1, 0))
    place(w, (13, 8))             # 정면 3칸
    for _ in range(240):
        step(w)
        if g.state == F.CHASE:
            break
    assert g.state == F.CHASE
    assert w.alert_level() == 2 and w.stats["spotted"]
    step(w, 180)                  # 가만히 있으면 잡힘
    assert w.status == "failed" and "검거" in w.fail_reason


def test_hiding_behind_wall_blocks_sight(assets, audio):
    w = make_world(assets, audio, 2)
    g = put_guard(w, 0, (8, 7), (0, -1))
    place(w, (8, 4))              # 6번 줄 벽 너머 방
    step(w, 60)
    assert not g.sees_player and g.state == F.PATROL


def test_guard_loses_player_then_searches_and_returns(assets, audio):
    w = make_world(assets, audio, 2)
    g = next(g for g in w.guards if (2, 7) in g.route)   # 복도 간수
    g.last_seen = (10, 8)
    g.event(F.RADIO_CALL, w)
    assert g.state == F.CHASE
    w.player.invisible = 60
    place(w, (3, 3))
    seen = set()
    for _ in range(60 * 25):
        step(w)
        seen.add(g.state)
        if g.state == F.PATROL:
            break
    assert {F.SEARCH, F.RETURN} <= seen and g.state == F.PATROL


def test_running_noise_alerts_guard(assets, audio):
    w = make_world(assets, audio, 2)
    g = put_guard(w, 0, (14, 8), (1, 0))   # 등을 보이고 있음
    place(w, (10, 8))
    for i in range(30):
        step(w, move=(0, 1) if i % 2 else (0, -1), run=True)
    assert g.state in (F.SUSPICIOUS, F.SEARCH, F.CHASE)


def test_back_attack_steals_radio(assets, audio):
    w = make_world(assets, audio, 2)
    g = put_guard(w, 0, (10, 8), (1, 0))
    place(w, (9, 8))              # 등 뒤
    w.attack()
    assert not g.radio and g.state == F.STUNNED and w.stats["radios"] == 1 and g.hp == S.GUARD_HP


def test_front_attack_radio_call_only_with_radio(assets, audio):
    w = make_world(assets, audio, 2)
    g0 = put_guard(w, 0, (10, 8), (-1, 0))
    g1 = put_guard(w, 1, (15, 8), (1, 0))
    place(w, (9, 8))              # 정면
    w.attack()
    assert g0.state == F.CHASE and g0.hp == S.GUARD_HP - S.PUNCH_DAMAGE   # 정면: 기절 없이 바로 추격
    assert g0.flinch > 0
    assert g1.state == F.CHASE
    w2 = make_world(assets, audio, 2)
    h0 = put_guard(w2, 0, (10, 8), (-1, 0))
    h1 = put_guard(w2, 1, (15, 8), (1, 0))
    h0.radio = False              # 무전기를 뺏긴 간수는 동료를 못 부른다
    place(w2, (9, 8))
    w2.attack()
    assert h1.state == F.PATROL


def give(save, *sids):
    save["skills"] = list(sids)
    save["equipped"] = (list(sids) + [None, None, None])[:3]
    return save


def test_steal_radio_then_capture_defeats_guard(assets, audio):
    save = give(default_save(), "capture")
    w = make_world(assets, audio, 2, save=save)
    g = put_guard(w, 0, (10, 8), (1, 0))
    place(w, (9, 8))
    w.attack()                    # 무전기 탈취
    w.cast_skill(0, pygame.Vector2(g.pos))
    step(w, 40)
    assert g.ko and w.stats["takedowns"] == 1


def test_cat_punch_damages_and_net_tears_when_radio_intact(assets, audio):
    save = give(default_save(), "cat", "capture")
    w = make_world(assets, audio, 2, save=save)
    g = put_guard(w, 0, (10, 8), (-1, 0))
    place(w, (9, 8))
    w.player.facing = pygame.Vector2(1, 0)
    w.cast_skill(0, g.pos)
    assert g.hp == S.GUARD_HP - 80
    w.cast_skill(1, pygame.Vector2(g.pos))   # HP 120 > 100, 무전기 있음 → 포획 실패, 40 피해
    step(w, 40)
    assert not g.ko and g.hp == S.GUARD_HP - 120


def test_lights_out_blinds_chasing_guard(assets, audio):
    save = give(default_save(), "lights")
    w = make_world(assets, audio, 2, save=save)
    g = put_guard(w, 0, (10, 8), (1, 0))
    place(w, (13, 8))
    g.last_seen = (13, 8)
    g.event(F.RADIO_CALL, w)
    w.cast_skill(0, g.pos)
    step(w, 2)
    assert g.blind > 0 and not g.sees_player


def test_dummy_guard_only_detects(assets, audio):
    w = make_world(assets, audio, 1)
    g = put_guard(w, 0, (17, 4), (0, 1))
    place(w, (17, 6))
    step(w, 60 * 5)
    assert g.state == F.PATROL and w.status == "playing"
    assert any("연습용" in t[0] for t in w.toasts) or g.dummy_icon > 0 or "alert" in audio.played


def test_guard_footsteps_and_tv_static_are_heard(assets, audio):
    w = make_world(assets, audio, 2)
    place(w, (5, 4))              # 시작 방: 벽 너머 복도 간수 발소리가 들리는 거리, 눈에는 안 보임
    step(w, 120)
    assert "guard_step" in audio.played
    place(w, (2, 13))             # 진짜 TV 옆
    step(w, 2)
    assert "tv_static" in audio.played


@pytest.mark.parametrize("sid", ["cat", "capture", "lights", "dash", "invis", "freeze", "confuse"])
def test_every_skill_can_be_cast(assets, audio, sid):
    save = give(default_save(), sid)
    w = make_world(assets, audio, 2, save=save)
    g = put_guard(w, 0, (10, 8), (1, 0))
    place(w, (9, 8))
    w.player.facing = pygame.Vector2(1, 0)
    w.cast_skill(0, pygame.Vector2(g.pos))
    step(w, 40)
    if sid == "freeze":
        assert g.state == F.FROZEN
    elif sid == "confuse":
        assert g.state == F.CONFUSED
    elif sid == "invis":
        assert w.player.invisible > 0
    elif sid == "lights":
        assert g.blind > 0
    elif sid == "cat":
        assert g.hp < S.GUARD_HP
    assert w.cooldowns.get(sid, 0) > 0


def test_freeze_and_hit_taxi_until_rescue(assets, audio):
    w = make_world(assets, audio, STAGE_COUNT)
    taxi = w.taxi
    for _ in range(S.TAXI_HP):
        taxi.state = "crashed"
        place(w, (taxi.tile[0], taxi.tile[1] + 1))
        w.attack_cd = 0
        w.attack()
    assert taxi.state == "defeated"
    step(w, 60 * 4)
    assert w.status == "cleared"


def test_taxi_charges_and_crashes(assets, audio):
    random.seed(3)
    w = make_world(assets, audio, STAGE_COUNT)
    states = set()
    for i in range(60 * 40):
        if i % 30 == 0:
            place(w, (3 if (i // 300) % 2 else 22, w.taxi.tile[1]))
        w.player.hp = 5
        step(w)
        states.add(w.taxi.state)
    assert {"windup", "charge", "crashed"} <= states


def test_net_stops_taxi(assets, audio):
    save = give(default_save(), "capture")
    w = make_world(assets, audio, STAGE_COUNT, save=save)
    place(w, (12, 6))
    w.taxi.state, w.taxi.timer = "roam", 99
    w.cast_skill(0, w.taxi.pos)
    step(w, 25)
    assert w.taxi.state == "crashed"


# ── 함정·가짜 TV (스테이지 1) ──
def test_traps(assets, audio):
    w = make_world(assets, audio, 1, guards=False)
    banana = next(t for t in w.traps if t.kind == "banana")
    place(w, (banana.tile[0] - 1, banana.tile[1]))
    walk_to(w, banana.tile, 300)
    step(w, 30)
    assert not banana.active and "slip" in audio.played
    spike = next(t for t in w.traps if t.kind == "spikes")
    place(w, spike.tile)
    hp = w.player.hp
    step(w, 60 * 3)
    assert w.player.hp < hp
    plate = next(t for t in w.traps if t.kind == "alarm")
    place(w, plate.tile)
    step(w, 2)
    assert "alarm" in audio.played


def test_banana_slip_then_stun(assets, audio):
    """바나나: 미끄러진 뒤 꽈당 → SLIP_STUN_TIME 동안 못 움직이고 공격·E도 안 됨 → 다시 움직인다."""
    w = make_world(assets, audio, 1, guards=False)
    banana = next(t for t in w.traps if t.kind == "banana")
    place(w, (banana.tile[0] - 1, banana.tile[1]))
    p = w.player
    for _ in range(120):                           # 바나나 쪽으로 걸어가 밟는다
        w.update(1 / 60, None, move_override=((1, 0), False))
        if not banana.active:
            break
    assert not banana.active and p.stunned
    step(w, int(S.SLIP_TIME * 60) + 3)             # 미끄러짐이 끝나면 기절
    assert p.stun > 0
    here = pygame.Vector2(p.feet)
    for _ in range(30):                            # 기절 중: 키를 눌러도 안 움직인다
        w.update(1 / 60, None, move_override=((1, 0), True))
    assert p.feet.distance_to(here) < 1
    cd = w.attack_cd
    w.attack()
    assert w.attack_cd == cd                       # 공격도 안 나감
    step(w, int(S.SLIP_STUN_TIME * 60) + 5)
    assert p.stun == 0 and not p.stunned
    for _ in range(20):
        w.update(1 / 60, None, move_override=((1, 0), False))
    assert p.feet.distance_to(here) > 10           # 다시 걷는다


def test_fake_tv_hurts_or_seals(assets, audio):
    save = give(default_save(), "dash")
    w = make_world(assets, audio, 1, guards=False, save=save)
    fake = next(tv for tv in w.tvs if tv.fake)
    place(w, (fake.tile[0], fake.tile[1] + 1))
    w.interact()
    step(w, int(S.TV_WATCH_TIME * 60) + 10)
    assert fake.used and (w.player.hp < 5 or "dash" in w.sealed)


# ── 실행 안정성: 무작위 입력 ──
@pytest.mark.parametrize("stage_id", [1, 2, 3, 4, 5])
def test_random_input_never_crashes(assets, audio, stage_id):
    rnd = random.Random(stage_id)
    save = give(default_save(), "cat", "capture", "lights")
    w = make_world(assets, audio, stage_id, save=save)
    restarts = 0
    for i in range(60 * 45):
        move = (rnd.choice([-1, 0, 1]), rnd.choice([-1, 0, 1]))
        w.update(DT, pygame.Vector2(rnd.uniform(0, 2000), rnd.uniform(0, 1400)), move_override=(move, rnd.random() < 0.3))
        r = rnd.random()
        if r < 0.02:
            w.interact()
        elif r < 0.04:
            w.attack()
        elif r < 0.06:
            w.cast_skill(rnd.randrange(3), pygame.Vector2(rnd.uniform(0, 2000), rnd.uniform(0, 1400)))
        if w.status != "playing":
            w = make_world(assets, audio, stage_id, save=save)
            restarts += 1
    assert restarts < 200


@pytest.mark.parametrize("stage_id", [1, 2, 3, 4])
def test_guards_patrol_whole_route_without_getting_stuck(assets, audio, stage_id):
    w = make_world(assets, audio, stage_id)
    w.player.invisible = 10 ** 6
    place(w, w.stage.spawn)
    w.player_hidden = True
    visited = [set() for _ in w.guards]
    for _ in range(60 * 90):
        step(w)
        for i, g in enumerate(w.guards):
            visited[i].add(g.tile)
    for g, seen in zip(w.guards, visited):
        assert all(w.passable(*p) for p in g.route), "순찰 지점이 벽 위에 있음"
        assert set(g.route) <= seen, f"간수 {g.id}가 순찰 지점을 다 못 돎: {set(g.route) - seen}"
        assert g.state == F.PATROL


def test_player_sees_all_around_but_not_through_walls(assets, audio):
    """캐릭터 시점: 등 뒤도 보이지만 벽 너머는 안 보인다 (조명 켠 어두운 스테이지)."""
    w = World(2, assets, audio, default_save(), lighting=True)
    assert w.dark
    place(w, (2, 2))
    w.player.facing = pygame.Vector2(0, 1)          # 아래를 보고 있어도
    w.update(1 / 60, None, move_override=((0, 0), False))
    behind = pygame.Vector2(2.5 * T, 1.5 * T)       # 위(등 뒤) 칸
    side = pygame.Vector2(6.5 * T, 2.5 * T)         # 옆 4칸
    through_wall = pygame.Vector2(2.5 * T, 7.5 * T)  # 5칸 아래지만 사이에 벽 (6번 줄)
    assert w.player_can_see(behind)
    assert w.player_can_see(side)
    assert not w.player_can_see(through_wall)


def test_radio_backup_comes_from_across_the_stage(assets, audio):
    """정면 공격 무전 → 멀리(다른 방) 있는 동료도 흑곰이 안 보여도 실제로 달려와 도착한다."""
    w = make_world(assets, audio, 4)
    caller, others = w.guards[0], [g for g in w.guards[1:] if not g.dummy]
    p = w.player
    p.hitbox.center = (int(caller.pos.x), int(caller.pos.y + T))
    p._origin = pygame.Vector2(p.hitbox.topleft)
    far = max(others, key=lambda g: g.pos.distance_to(caller.pos))
    assert far.pos.distance_to(caller.pos) > caller.radio_range * T      # 예전 9칸 범위로는 못 받던 동료
    assert w.radio(caller, everyone=True) == len(others)
    start = {g: g.pos.distance_to(p.feet) for g in others}
    arrived = set()
    for _ in range(60 * 18):
        p.invisible = 99                                               # 흑곰은 가만히, 잡히지는 않게
        step(w)
        arrived |= {g for g in others if g.pos.distance_to(p.feet) < 2.5 * T}
    assert arrived == set(others), {g.id: (round(start[g] / T), round(g.pos.distance_to(p.feet) / T)) for g in others}


def test_radio_responder_does_not_give_up_on_the_way(assets, audio):
    w = make_world(assets, audio, 2)
    g0 = put_guard(w, 0, (10, 8), (-1, 0))
    g1 = put_guard(w, 1, (15, 8), (1, 0))
    place(w, (9, 8))
    g1.radio_call((3, 8), w)
    p = w.player
    for _ in range(int(60 * (S.GUARD_LOSE_TIME + 0.5))):
        p.invisible = 99
        step(w)
    assert g1.state == F.CHASE and g1.responding == (3, 8)            # 도착 전엔 '놓쳤다'로 안 바뀜
    assert g0.radio_call((3, 8), w) == 1 and w.guards[0].bark_cd > 0


def test_only_back_punch_stuns(assets, audio):
    w = make_world(assets, audio, 2)
    g = put_guard(w, 0, (10, 8), (1, 0))      # 오른쪽을 본다
    g.radio = False
    place(w, (9, 8))                          # 등 뒤
    w.attack()
    assert g.state == F.STUNNED
    w2 = make_world(assets, audio, 2)
    h = put_guard(w2, 0, (10, 8), (-1, 0))    # 흑곰 쪽을 본다
    h.radio = False
    place(w2, (9, 8))                         # 정면
    w2.attack()
    assert h.state == F.CHASE and h.flinch > 0
    step(w2, int(60 * (S.GUARD_FLINCH_TIME + 0.1)))
    assert h.flinch <= 0 and h.state == F.CHASE                      # 움찔이 끝나면 다시 쫓아온다


def test_chasing_guard_is_slightly_faster_than_running_bear():
    assert S.PLAYER_RUN_SPEED < S.GUARD_CHASE_SPEED <= S.PLAYER_RUN_SPEED * 1.1
