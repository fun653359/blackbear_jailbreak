"""스테이지 3·4의 새 기믹 (숨는 곳·환풍구·CCTV), 짤 카드, TV 방송."""
import pygame
import pytest

from src import broadcast
from src import settings as S
from src.systems import guard_fsm as F
from src.systems.pathfinding import bfs_path
from src.systems.save_load import default_save
from src.tiles import VENT
from tests.test_gameplay import give, make_world, place, put_guard, step

T = S.TILE_SIZE


# ── 숨는 곳 ──
def test_hiding_in_basket_makes_guard_blind_to_player(assets, audio):
    w = make_world(assets, audio, 3)
    spot = w.hides[0]
    place(w, spot.tile)
    g = put_guard(w, 0, (spot.tile[0] + 3, spot.tile[1]), (-1, 0))   # 바구니를 정면으로 봄
    w.interact()
    assert w.hiding is spot and w.player.hidden
    step(w, 90)
    assert g.state == F.PATROL and g.suspicion == 0
    w.interact()                                     # E 다시 = 나오기
    assert w.hiding is None and not w.player.hidden and w.player.busy == 0
    step(w, 60)
    assert g.state != F.PATROL or g.suspicion > 0    # 나오면 다시 보인다


def test_cannot_move_or_attack_while_hiding(assets, audio):
    w = make_world(assets, audio, 3, guards=False)
    spot = w.hides[0]
    place(w, spot.tile)
    w.interact()
    before = pygame.Vector2(w.player.feet)
    step(w, 30, move=(1, 0))
    assert pygame.Vector2(w.player.feet) == before
    w.attack()
    assert w.attack_cd == 0


# ── 환풍구 ──
def _vent_tiles(w):
    return [(x, y) for y, row in enumerate(w.tilemap.tiles) for x, t in enumerate(row) if t == VENT]


def test_vent_is_player_only_path(assets, audio):
    w = make_world(assets, audio, 3, guards=False)
    storage = w.cards[1].tile                         # 환풍구로만 가는 창고의 짤 카드
    assert bfs_path(w.stage.spawn, storage, w.passable) is not None          # 흑곰은 감
    assert bfs_path(w.stage.spawn, storage, w.guard_passable) is None        # 간수는 못 감


def test_player_in_vent_is_hidden_slow_and_silent(assets, audio):
    w = make_world(assets, audio, 3)
    vent = min(_vent_tiles(w))                        # 탈의실 → 비밀 창고 세로 환풍구 맨 위
    place(w, vent)
    step(w, 1)
    assert w.in_vent() and w.player_hidden and w.player.crawl
    x0 = w.player.feet.y
    step(w, 30, move=(0, 1), run=True)
    moved = abs(w.player.feet.y - x0)
    assert moved < S.PLAYER_WALK_SPEED * 0.5 * 0.7   # 30프레임(0.5초) 동안 걷기보다 느림
    assert not w.player.running


# ── CCTV ──
def _cam_and_spot(w):
    cam = w.cctvs[1]                                  # 감시 복도 왼쪽 카메라
    cam.sweep = 0                                     # 테스트: 정면만 보게
    below = (cam.tile[0], cam.tile[1] + 3)
    return cam, below


def test_cctv_alarm_calls_guards(assets, audio):
    w = make_world(assets, audio, 4)
    cam, spot = _cam_and_spot(w)
    place(w, spot)
    hall_guard = next(g for g in w.guards if (6, 8) in g.route)   # 감시 복도 (덩치)
    step(w, int(S.CCTV_SPOT_TIME * 60) + 5)
    assert cam.alarm > 0 and w.stats["cctv_alarms"] == 1
    assert hall_guard.state == F.CHASE


@pytest.mark.parametrize("sid", ["lights", "freeze", "confuse", "invis"])
def test_skills_stop_cctv(assets, audio, sid):
    w = make_world(assets, audio, 4, save=give(default_save(), sid))
    cam, spot = _cam_and_spot(w)
    place(w, spot)
    w.cast_skill(0, pygame.Vector2(cam.pos))
    step(w, int(S.CCTV_SPOT_TIME * 60) + 10)
    assert cam.alarm == 0 and w.stats["cctv_alarms"] == 0


def test_cctv_cannot_see_through_walls(assets, audio):
    w = make_world(assets, audio, 4)
    cam, _ = _cam_and_spot(w)
    place(w, (cam.tile[0], cam.tile[1] - 3))          # 벽 너머 무기고
    step(w, 120)
    assert w.stats["cctv_alarms"] == 0


# ── 짤 카드 ──
def test_meme_card_is_saved_and_shown_as_owned_next_time(assets, audio):
    save = default_save()
    w = make_world(assets, audio, 1, guards=False, save=save)
    card = w.cards[0]
    place(w, card.tile)
    w.interact()
    assert card.taken and save["cards"] == [card.card_id]
    w2 = make_world(assets, audio, 1, guards=False, save=save)
    assert w2.cards[0].owned


# ── TV 방송: 보여 준 능력 = 실제로 받는 능력 ──
def test_broadcast_shows_the_skill_you_get(assets, audio):
    save = default_save()
    w = make_world(assets, audio, 1, guards=False, save=save)
    tv = next(t for t in w.tvs if not t.fake)
    place(w, (tv.tile[0], tv.tile[1] + 1))
    w.interact()
    kind, sid = w.watching[2]
    assert kind == "skill" and sid
    step(w, int(S.TV_WATCH_TIME * 60) + 5)
    assert save["skills"] == [sid]


@pytest.mark.parametrize("outcome", [("skill", "cat"), ("skill", "confuse"), ("rerun", None), ("zap", None),
                                     ("seal", "freeze")])
def test_broadcast_draws_every_moment(assets, outcome):
    surface = pygame.Surface((S.WINDOW_WIDTH, S.WINDOW_HEIGHT))
    t = 0.0
    while t < S.TV_WATCH_TIME:
        broadcast.draw(surface, outcome, t, S.TV_WATCH_TIME, t, assets, avoid_x=900)
        t += 0.05
