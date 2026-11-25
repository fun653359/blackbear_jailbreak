"""개발자 모드: 해금·능력·치트 단축키, 그리고 치트 쓴 판은 기록을 안 남기는지."""
import pygame
import pytest

import src.game as game_module
from src.levels import STAGE_COUNT
from src.skills import SKILL_ORDER


@pytest.fixture
def app(tmp_path, monkeypatch, assets):
    monkeypatch.setattr(game_module, "SAVE_PATH", tmp_path / "save.json")
    a = game_module.App()
    a.audio.ok = False
    return a


def key(app, k, frames=2, mod=0):
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=k, mod=mod, unicode="", scancode=0))
    for _ in range(frames):
        app.step(1 / 60)


def play(app, sid):
    from src.scenes.play import PlayScene
    app.reset_to(PlayScene(app, sid))
    for _ in range(3):
        app.step(1 / 60)
    return app.top


def test_f12_toggles_and_unlocks_everything_without_touching_save(app):
    assert not app.dev and app.unlocked_count() == 1
    key(app, pygame.K_F12)
    assert app.dev and app.save["settings"]["dev"]
    assert app.unlocked_count() == STAGE_COUNT
    assert app.owned_skills() == list(SKILL_ORDER)
    assert app.save["unlocked"] == 1 and app.save["skills"] == []      # 진짜 진행 상황은 그대로
    key(app, pygame.K_F12)
    assert not app.dev and app.unlocked_count() == 1


def test_stage_select_can_start_any_stage_in_dev(app):
    from src.scenes.play import PlayScene
    from src.scenes.stage_select import StageSelectScene
    app.dev = True
    sel = StageSelectScene(app)
    app.reset_to(sel)
    sel.index = STAGE_COUNT - 1
    sel._start()
    app.step(1 / 60)
    assert isinstance(app.top, PlayScene) and app.top.stage_id == STAGE_COUNT


def test_god_mode_blocks_damage_and_capture(app):
    app.dev = True
    sc = play(app, 2)
    key(app, pygame.K_F5)
    w = sc.world
    hp = w.player.hp
    w.damage_player(2)
    w.caught_by(w.guards[0])
    app.step(1 / 60)
    assert w.player.hp == hp and w.status == "playing" and w.cheated


def test_keys_knockout_and_clear(app):
    app.dev = True
    sc = play(app, 4)
    w = sc.world
    key(app, pygame.K_F7)
    assert w.keys_held >= len(w.doors)
    key(app, pygame.K_F10)
    assert all(g.ko for g in w.guards if not g.dummy)
    key(app, pygame.K_F8)
    assert w.status == "cleared"


def test_boss_skip_phase(app):
    app.dev = True
    sc = play(app, 5)
    taxi = sc.world.taxi
    key(app, pygame.K_F10)
    assert taxi.phase == 2
    key(app, pygame.K_F10)
    assert taxi.phase == 3
    key(app, pygame.K_F10)
    assert taxi.state == "defeated" and sc.world.girl is not None


def test_speed_cooldown_and_teleport(app):
    from src.dev import dev_teleport
    app.dev = True
    sc = play(app, 2)
    w = sc.world
    key(app, pygame.K_RIGHTBRACKET)
    assert app.devtools.speed == 2.0
    key(app, pygame.K_LEFTBRACKET)
    key(app, pygame.K_F9)
    w.cooldowns["dash"] = 5.0
    app.step(1 / 60)
    assert w.cooldowns["dash"] == 0.0
    assert dev_teleport(w, pygame.Vector2(14.5 * 64, 8.5 * 64)) and w.player.tile == (14, 8)
    assert not dev_teleport(w, pygame.Vector2(0.5 * 64, 0.5 * 64))      # 벽은 안 됨


def test_cheated_clear_saves_nothing(app):
    from src.scenes.result import ResultScene
    app.dev = True
    play(app, 3)
    key(app, pygame.K_F8)                       # 바로 클리어 (치트)
    from src.scenes.play import CLEAR_TIME
    for _ in range(int(CLEAR_TIME * 60) + 40):  # 탈출 연출이 끝나고 결과 화면으로
        app.step(1 / 60)
    assert isinstance(app.top, ResultScene)
    assert app.top.summary["cheated"] and app.top.entry is None
    assert app.save["stars"] == {} and app.save["best_time"] == {} and app.save["unlocked"] == 1


def test_dev_off_unequips_unowned_skills(app):
    app.dev = True
    app.save["equipped"] = ["freeze", None, None]          # 개발자 모드에서 장착
    app.dev = False
    sc = play(app, 2)
    assert sc.world.equipped[0] is None
