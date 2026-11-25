"""타이틀 화면과 첫 이야기(인트로)."""
import math

import pygame

from src import anim
from src import settings as S
from src.scenes.base import Scene
from src.scenes.menus import ConfirmScene, HowToScene, OptionsScene, RecordsScene, draw_backdrop
from src.systems.save_load import default_save
from src.ui import text, widgets

W, H = S.WINDOW_WIDTH, S.WINDOW_HEIGHT


class TitleScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        has_progress = app.save.get("unlocked", 1) > 1 or bool(app.save.get("skills"))
        self.has_progress = has_progress
        self.menu = widgets.Menu([
            ("continue", "이어하기 (스테이지 선택)", has_progress),
            ("new", "새 게임", True),
            ("howto", "조작법 · 규칙", True),
            ("records", "업적 · 랭킹", True),
            ("options", "설정", True),
            ("quit", "종료", True),
        ], 440, 52, 10, app.audio)

    def enter(self):
        self.app.audio.music("bgm_title")

    def handle_event(self, event):
        choice = self.menu.handle_event(event)
        app = self.app
        if choice == "continue":
            from src.scenes.stage_select import StageSelectScene
            app.push(StageSelectScene(app))
        elif choice == "new":
            if self.has_progress:
                app.push(ConfirmScene(app, "새로 시작하면 스테이지·밈 능력 진행이\n처음으로 돌아가요. (랭킹·업적은 유지)", self._new_game))
            else:
                self._new_game()
        elif choice == "howto":
            app.push(HowToScene(app))
        elif choice == "records":
            app.push(RecordsScene(app))
        elif choice == "options":
            app.push(OptionsScene(app))
        elif choice == "quit":
            app.quit()

    def _new_game(self):
        sv = self.app.save
        keep = {k: sv[k] for k in ("settings", "rankings", "achievements", "stats", "name") if k in sv}
        sv.clear()
        sv.update(default_save())
        sv.update(keep)
        self.app.save_game()
        self.app.push(IntroScene(self.app))

    def draw(self, surface):
        draw_backdrop(surface, self.t)
        bob = math.sin(self.t * 2) * 4
        drop = (1 - anim.ease_out_bounce(self.t / 0.9)) * -160      # 처음 켤 때 제목이 위에서 쿵 떨어짐
        text.draw(surface, "흑곰의", (W // 2, 54 + bob + drop), "l", (200, 190, 220), 3, "midtop", outline=(8, 9, 18))
        self._wave_title(surface, 98 + bob + drop)
        text.draw(surface, "억울한 누명, 16년 형, 그리고 납치된 여자친구", (W // 2, 214), "m", S.UI_DIM, 2, "midtop")
        self._parade(surface)
        self.menu.draw(surface, W // 2, 262, self.t)
        widgets.key_hints(surface, W // 2, H - 40, [("W S", "이동"), ("E", "선택")])
        text.draw(surface, "2026 1학년 게임개발 프로젝트", (W - 14, H - 14), "s", (90, 94, 120), 2, "bottomright")


    def _wave_title(self, surface, y):
        """'감옥탈출' 글자가 한 자씩 물결처럼 출렁인다."""
        style = ("l", (255, 214, 92), 6)
        chars = [text.render(c, *style, outline=(42, 22, 12), shadow=(90, 40, 10)) for c in "감옥탈출"]
        total = sum(c.get_width() for c in chars)
        x = W // 2 - total // 2
        for i, img in enumerate(chars):
            dy = math.sin(self.t * 4 - i * 0.8) * 7
            surface.blit(img, (x, y + dy))
            x += img.get_width()

    def _parade(self, surface):
        """화면 아래로 흑곰이 달아나고 간수가 '!' 띄우고 쫓아간다. 가끔 택시가 반대로 지나감."""
        a = self.app.assets
        floor = H - 66
        frame = int(self.t * 10) % 4
        span = W + 500
        x = (self.t * 170) % span - 150
        bear = a.player_frames[1][frame]
        guard = a.guard_frames[1][frame]
        hop = -3 if frame in (1, 3) else 0
        surface.blit(bear, bear.get_rect(midbottom=(x, floor + hop)))
        gx = x - 130
        surface.blit(guard, guard.get_rect(midbottom=(gx, floor + hop)))
        text.draw(surface, "!", (gx, floor - 100 + math.sin(self.t * 12) * 3), "l", S.UI_RED, 3, "midbottom",
                  outline=(20, 0, 0))
        tx = W + 200 - ((self.t * 260 + 700) % (span + 400))
        car = a.taxi_left[int(self.t * 12) % 4]
        surface.blit(car, car.get_rect(midbottom=(tx, floor + 8 - (2 if int(self.t * 10) % 2 else 0))))


class IntroScene(Scene):
    """새 게임 첫 이야기 (타자기처럼 한 글자씩)."""
    LINES = [
        "흑곰은 억울한 누명을 쓰고 16년 형을 받았다.",
        "면회 온 여자친구가 수상한 택시기사에게 납치됐다는 소식…",
        "감방 TV에서는 오늘도 이상한 밈이 흘러나온다.",
        "더는 기다릴 수 없다. 오늘 밤, 탈옥한다.",
    ]

    def __init__(self, app):
        super().__init__(app)
        self.chars = 0.0
        self.total = sum(len(l) for l in self.LINES)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1):
            if self.chars < self.total:
                self.chars = self.total
            else:
                self._start()

    def _start(self):
        from src.scenes.play import PlayScene
        self.app.reset_to(PlayScene(self.app, 1))

    def update(self, dt):
        super().update(dt)
        self.chars = min(self.total, self.chars + dt * 24)

    def draw(self, surface):
        surface.fill((6, 7, 14))
        left = int(self.chars)
        for i, line in enumerate(self.LINES):
            shown = line[:max(0, left)]
            left -= len(line)
            if shown:
                text.draw(surface, shown, (W // 2, 200 + i * 70), "l", S.UI_TEXT if i < 3 else S.UI_GOLD, 2, "midtop")
        if self.chars >= self.total and int(self.t * 2) % 2 == 0:
            text.draw(surface, "아무 키나 눌러 시작", (W // 2, H - 90), "b", S.UI_DIM, 2, "midtop")
