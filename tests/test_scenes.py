"""화면 흐름 테스트: 타이틀 → 플레이 → 결과/게임오버 → 다시 하기, 그리고 무작위 키 입력."""
import random

import pygame
import pytest

import src.game as game_module
from src import settings as S


@pytest.fixture
def app(tmp_path, monkeypatch, assets):
    monkeypatch.setattr(game_module, "SAVE_PATH", tmp_path / "save.json")
    a = game_module.App()
    a.audio.ok = False
    return a


def press(app, key, frames=2):
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0))
    for _ in range(frames):
        app.step(1 / 60)


def test_full_flow_title_to_result_and_retry(app):
    from src.scenes.play import PlayScene
    from src.scenes.result import GameOverScene, ResultScene
    assert type(app.top).__name__ == "TitleScene"
    press(app, pygame.K_e)                         # 새 게임
    assert type(app.top).__name__ == "IntroScene"
    press(app, pygame.K_SPACE)
    press(app, pygame.K_SPACE)
    assert isinstance(app.top, PlayScene)
    play = app.top
    play.world.status = "cleared"                  # 클리어 처리
    from src.scenes.play import CLEAR_TIME
    for _ in range(int(CLEAR_TIME * 60) + 40):     # 탈출 연출이 끝나고 결과 화면으로
        app.step(1 / 60)
    assert isinstance(app.top, ResultScene)
    for _ in range(4):
        press(app, pygame.K_e)                     # 이니셜 확정 → 메뉴
    assert app.save["unlocked"] == 2 and app.save["rankings"]["1"]
    app.reset_to(PlayScene(app, 2))
    app.top.world.fail("간수에게 검거됐다!")
    for _ in range(200):                           # 쓰러지는 슬로우 모션 2.6초
        app.step(1 / 60)
    assert isinstance(app.top, GameOverScene)
    for _ in range(60):
        app.step(1 / 60)
    press(app, pygame.K_e)                         # 다시 하기
    assert isinstance(app.top, PlayScene) and app.top.stage_id == 2


def test_pause_menu_and_options(app):
    from src.scenes.menus import OptionsScene, PauseScene
    from src.scenes.play import PlayScene
    app.reset_to(PlayScene(app, 1))
    press(app, pygame.K_ESCAPE)
    assert isinstance(app.top, PauseScene)
    press(app, pygame.K_s)
    press(app, pygame.K_s)
    press(app, pygame.K_e)                         # 설정
    assert isinstance(app.top, OptionsScene)
    vol = app.save["settings"]["sfx"]
    press(app, pygame.K_a)
    assert app.save["settings"]["sfx"] < vol
    press(app, pygame.K_ESCAPE)
    press(app, pygame.K_ESCAPE)
    assert isinstance(app.top, PlayScene)


KEYS = [pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d, pygame.K_e, pygame.K_SPACE, pygame.K_ESCAPE,
        pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_TAB, pygame.K_RETURN, pygame.K_F1, pygame.K_F2,
        pygame.K_F3, pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_q]


def test_random_keys_and_clicks_never_crash(app):
    rnd = random.Random(42)
    seen = set()
    for i in range(6000):
        r = rnd.random()
        if r < 0.25:
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=rnd.choice(KEYS), mod=0, unicode="", scancode=0))
        elif r < 0.30:
            pos = (rnd.randrange(S.WINDOW_WIDTH), rnd.randrange(S.WINDOW_HEIGHT))
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
        elif r < 0.32:
            pos = (rnd.randrange(S.WINDOW_WIDTH), rnd.randrange(S.WINDOW_HEIGHT))
            pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        app.step(1 / 60)
        seen.add(type(app.top).__name__)
        if not app.running:              # '종료'를 눌렀으면 다시 켠다
            app.running = True
    assert len(seen) >= 5, seen


def test_escape_cutscene_hides_hud_locks_input_then_shows_result(app):
    """탈출하면: 연출 동안 조작이 잠기고(흑곰이 안 움직임) 끝나면 결과 화면. 쓰러짐(WASTED)과 짝."""
    from src.scenes.play import CLEAR_TIME, PlayScene
    from src.scenes.result import ResultScene
    app.reset_to(PlayScene(app, 1))
    play = app.top
    w = play.world
    play.world.status = "cleared"
    app.step(1 / 60)
    assert play.clear_t is not None
    before = pygame.Vector2(w.player.hitbox.center)
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_d))
    for _ in range(int(CLEAR_TIME * 60) - 10):
        app.step(1 / 60)
        assert app.top is play
    assert pygame.Vector2(w.player.hitbox.center) == before       # 연출 중엔 안 움직임
    for _ in range(60):
        app.step(1 / 60)
    assert isinstance(app.top, ResultScene)
