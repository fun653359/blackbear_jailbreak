"""간수 종류(약점+강점)와 자연스러운 감지 테스트."""
import pygame

from src import settings as S
from src.systems import guard_fsm as F
from tests.test_gameplay import make_world, place, put_guard, step

T = S.TILE_SIZE


def _guard(w, kind, tile=(14, 8), facing=(1, 0)):
    g = put_guard(w, 0, tile, facing)
    g.set_kind(kind)
    for other in w.guards[1:]:                 # 다른 간수는 멀리 치워 둔다
        other.pos = pygame.Vector2(2.5 * T, 15.5 * T)
        other.route = [(2, 15)]
        other.set_kind("normal")
    return g


# ── 자연스러운 감지 ──
def test_one_small_noise_only_turns_head(assets, audio):
    w = make_world(assets, audio, 2)
    g = _guard(w, "normal")
    place(w, (3, 3))
    w.emit_noise((11, 8), S.NOISE_RUN, "step")
    assert g.state == F.PATROL and g.look_t > 0          # 고개만 돌려 '응?'
    step(w, 30)
    assert g.facing.x < 0                                 # 소리 난 쪽(왼쪽)을 본다
    w.emit_noise((11, 8), S.NOISE_RUN, "step")           # 또 들리면 확인하러 간다
    assert g.state == F.SUSPICIOUS


def test_loud_noise_investigates_at_once(assets, audio):
    w = make_world(assets, audio, 2)
    g = _guard(w, "normal")
    place(w, (3, 3))
    w.emit_noise((11, 8), S.NOISE_SLIP, "slip")
    assert g.state == F.SUSPICIOUS


def test_glimpse_makes_guard_pause_before_moving(assets, audio):
    w = make_world(assets, audio, 2)
    g = _guard(w, "normal", (10, 8), (1, 0))
    place(w, (14, 8))
    for _ in range(120):
        step(w)
        if g.state == F.SUSPICIOUS:
            break
    assert g.state == F.SUSPICIOUS and g.react_t > 0     # 멈칫


def test_sight_rate_is_human_like(assets, audio):
    w = make_world(assets, audio, 2)
    g = _guard(w, "normal", (10, 8), (1, 0))
    place(w, (13, 8))
    p = w.player
    p.moving, p.running = True, False
    center = g._sight_rate(w)
    p.moving = False
    still = g._sight_rate(w)
    p.moving, p.running = True, True
    run = g._sight_rate(w)
    assert still < center < run
    p.running = False
    g.facing = pygame.Vector2(1, 0).rotate(30)            # 시야 가장자리 쪽
    edge = g._sight_rate(w)
    assert edge < center


def test_search_checks_nearby_spots_then_stays_alert(assets, audio):
    w = make_world(assets, audio, 2)
    g = _guard(w, "normal")
    w.player.invisible = 99
    place(w, (3, 3))
    g.last_seen = (14, 8)
    g.event(F.RADIO_CALL, w)
    g.event(F.LOST_PLAYER, w)
    assert g.state == F.SEARCH and g.search_spots
    for _ in range(60 * 30):
        step(w)
        if g.state in (F.RETURN, F.PATROL):
            break
    assert g.alertness > 0.5


# ── 종류 ──
def test_blind_guard_cannot_see_but_hears_twice_as_far(assets, audio):
    w = make_world(assets, audio, 2)
    g = _guard(w, "blind", (14, 8), (-1, 0))
    place(w, (11, 8))                                     # 정면 3칸
    step(w, 120)
    assert g.state == F.PATROL                            # 정면에 있어도 못 본다
    assert not g.shows_cone and g.speed_k > 1
    far = (6, 7)                                          # 9걸음 떨어진 소리: 보통 간수(5걸음)는 못 듣는 거리
    w.emit_noise(far, S.NOISE_RUN, "step")
    assert g.state in (F.SUSPICIOUS, F.CHASE)


def test_blind_guard_pounces_on_close_noise(assets, audio):
    w = make_world(assets, audio, 2)
    g = _guard(w, "blind", (14, 8), (1, 0))
    place(w, (12, 8))
    w.emit_noise((12, 8), S.NOISE_RUN, "step")
    assert g.state == F.CHASE


def test_sleepy_guard_sees_nothing_while_dozing_but_far_when_awake(assets, audio):
    w = make_world(assets, audio, 2)
    g = _guard(w, "sleepy", (10, 8), (1, 0))
    normal = S.GUARD_VIEW_RANGE * T
    assert g.view_range() >= normal * 1.3 and g.fov > S.GUARD_FOV
    g.dozing, g.doze_t = True, 99
    place(w, (13, 8))
    step(w, 90)
    assert g.state == F.PATROL and g.suspicion == 0
    assert g.is_back_to(pygame.Vector2(g.pos) + pygame.Vector2(T, 0))   # 앞에서도 기습 가능
    w.emit_noise((12, 8), S.NOISE_RUN, "step")           # 발소리엔 안 깬다
    assert g.dozing
    w.emit_noise((12, 8), S.NOISE_SLIP, "slip")          # 큰 소리엔 깬다
    assert not g.dozing and g.state == F.SUSPICIOUS


def test_brute_is_slow_tanky_radio_less_and_tears_nets(assets, audio):
    w = make_world(assets, audio, 2)
    g = _guard(w, "brute", (10, 8), (1, 0))
    assert g.max_hp == S.GUARD_HP * 2 and g.hp == g.max_hp and not g.radio and g.speed_k < 1
    w.net_landed(g.tile, pygame.Vector2(g.pos))
    assert not g.ko and g.hp < g.max_hp                  # 그물을 찢고 버틴다


def test_chatty_guard_chatters_and_radios_farther(assets, audio):
    w = make_world(assets, audio, 2)
    g = _guard(w, "chatty", (10, 8), (1, 0))
    assert g.radio_range == S.RADIO_RANGE * 1.5
    from src.entities.effects import Bubble
    place(w, (3, 3))
    step(w, 60 * 7)
    assert any(isinstance(e, Bubble) and e.target is g for e in w.effects) or g.chatter_t > 0
    other = w.guards[1]
    other.pos = pygame.Vector2(g.pos) + pygame.Vector2(12 * T, 0)   # 보통 무전(9칸)으론 안 닿는 거리
    w.radio(g)
    assert other.state == F.CHASE


def test_stages_use_guard_kinds():
    from src.levels import load_stage
    kinds = {sid: [gd.get("kind", "normal") for gd in load_stage(sid).guards] for sid in (2, 3, 4)}
    assert "sleepy" in kinds[2] and "blind" in kinds[3] and {"brute", "chatty"} <= set(kinds[4])



# ── 처치 모션 (팀이 그린 간수 쓰러짐 4프레임) ──
def test_guard_down_plays_team_frames_in_order(assets, audio):
    from src.camera import Camera
    from src.entities.guard import down_frame
    w = make_world(assets, audio, 2)
    g = _guard(w, "normal")
    assert g.death_frames is assets.guard_death and len(g.death_frames) == 4
    step(w, 30)                                    # 순찰 시계가 0.5초쯤 흐른 상태에서
    g.damage(999, w)
    assert g.ko and g.state_t == 0.0              # 맞은 그 순간 0 → 히트스톱 중에 무릎 그림이 먼저 번쩍이지 않음
    frames = [down_frame(n / 60) for n in range(90)]
    order = [k for n, k in enumerate(frames) if n == 0 or frames[n - 1] != k]
    assert order == [0, 1, 2, 3]                  # 맞음 → 휘청 → 무릎 → 엎어짐, 되돌아가지 않음
    cam = Camera(S.WINDOW_WIDTH, S.WINDOW_HEIGHT, 4000, 4000)
    surf = pygame.Surface((S.WINDOW_WIDTH, S.WINDOW_HEIGHT))
    for kind in ("normal", "brute"):              # 덩치도 쓰러지는 그림으로 (그리다가 터지지 않음)
        g.set_kind(kind)
        for _ in range(70):
            step(w)
            g.draw(surf, cam)
