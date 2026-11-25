"""타이틀 화면과 첫 이야기(인트로)."""
import math

import pygame

from src import anim
from src import settings as S
from src.scenes.base import Scene
from src.scenes.menus import ConfirmScene, HowToScene, OptionsScene, RecordsScene
from src.systems.save_load import default_save
from src.ui import text, widgets

W, H = S.WINDOW_WIDTH, S.WINDOW_HEIGHT


class TitleScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        has_progress = app.save.get("unlocked", 1) > 1 or bool(app.save.get("skills"))
        self.has_progress = has_progress
        items = [("continue", "이어하기", True)] if has_progress else []     # 기록이 없으면 아예 안 보이게
        self.menu = widgets.Menu(items + [
            ("new", "새 게임", True),
            ("howto", "조작법 · 규칙", True),
            ("records", "업적 · 랭킹", True),
            ("options", "설정", True),
            ("quit", "종료", True),
        ], 440, 40, 4, app.audio)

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
        self._scene(surface)
        bob = math.sin(self.t * 2) * 4
        drop = (1 - anim.ease_out_bounce(self.t / 0.9)) * -160      # 처음 켤 때 제목이 위에서 쿵 떨어짐
        sub = text.render_display("흑곰의", (236, 232, 250), (176, 170, 210), 3, outline=(8, 9, 18))
        surface.blit(sub, sub.get_rect(midtop=(W // 2, 26 + bob + drop)))
        self._wave_title(surface, 80 + bob + drop)
        text.draw(surface, "억울한 누명, 16년 형, 그리고 납치된 여자친구", (W // 2, 204), "m", (186, 190, 214), 2, "midtop",
                  shadow=(8, 9, 18))
        self._parade(surface)
        self.menu.draw(surface, W // 2, 244, self.t)
        widgets.key_hints(surface, W // 2, H - 30, [("W S · ↑↓", "메뉴 고르기"), ("E", "선택")])
        text.draw(surface, "선린인터넷고 자료구조 팀 프로젝트", (16, 14), "s", (70, 74, 104), 2)

    def _scene(self, surface):
        """밤하늘·달·별 / 감옥 담장과 감시탑 / 땅 — 굽어 둔 한 장 위에 탐조등과 반짝이는 별만 매 프레임."""
        global _TITLE_BG
        if _TITLE_BG is None:
            _TITLE_BG = _build_title_bg()
        surface.blit(_TITLE_BG, (0, 0))
        for k, (x, y) in enumerate(_STARS):                      # 별 반짝
            if (int(self.t * 3) + k) % 7 == 0:
                surface.fill((255, 255, 230), (x - 2, y, 6, 2))
                surface.fill((255, 255, 230), (x, y - 2, 2, 6))
        # 감시탑 탐조등: 좌우로 천천히 훑는 빛줄기 (가산 합성, 3단)
        src = pygame.Vector2(196, 316)
        ang = math.radians(-58 + 34 * math.sin(self.t * 0.6))
        layer = pygame.Surface((W, H))
        layer.fill((0, 0, 0))
        for k, col in ((1.0, (26, 26, 18)), (0.7, (34, 34, 24)), (0.42, (44, 44, 30))):
            half = math.radians(7) * k
            far = 1100 * k + 200
            pts = [src, src + pygame.Vector2(math.cos(ang - half), math.sin(ang - half)) * far,
                   src + pygame.Vector2(math.cos(ang + half), math.sin(ang + half)) * far]
            pygame.draw.polygon(layer, col, pts)
        surface.blit(layer, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.rect(surface, (255, 246, 190), (190, 310, 12, 10))      # 탐조등 불빛

    def _wave_title(self, surface, y):
        """'감옥탈출' 글자가 한 자씩 물결처럼 출렁인다 (두꺼운 2톤 제목 글꼴)."""
        chars = [text.render_display(c, (255, 226, 110), (236, 132, 36), 6, outline=(42, 22, 12)) for c in "감옥탈출"]
        total = sum(c.get_width() for c in chars) - 12 * (len(chars) - 1)
        x = W // 2 - total // 2
        for i, img in enumerate(chars):
            dy = math.sin(self.t * 4 - i * 0.8) * 7
            surface.blit(img, (x, y + dy))
            x += img.get_width() - 12

    def _parade(self, surface):
        """땅 위로 흑곰이 달아나고, 손전등을 비추는 간수가 '!' 띄우고 쫓아간다. 가끔 택시가 반대로 지나감."""
        a = self.app.assets
        floor = H - 46
        frame = int(self.t * 10) % 4
        span = W + 500
        x = (self.t * 170) % span - 150
        bear = a.player_frames[1][frame]
        guard = a.guard_frames[1][frame]
        hop = -3 if frame in (1, 3) else 0
        gx = x - 150
        lane = floor - 34                                          # 택시는 뒤쪽 차선 (먼저 그려서 사람들 뒤로)
        tx = W + 200 - ((self.t * 260 + 700) % (span + 400))
        car = a.taxi_left[int(self.t * 12) % 4]
        head = pygame.Surface((W, H))                              # 택시 전조등
        head.fill((0, 0, 0))
        hx = tx - car.get_width() // 2 + 40
        pygame.draw.polygon(head, (46, 42, 24), [(hx, lane - 30), (hx - 220, lane - 60), (hx - 220, lane + 2)])
        surface.blit(head, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        surface.blit(car, car.get_rect(midbottom=(tx, lane - (2 if int(self.t * 10) % 2 else 0))))
        beam = pygame.Surface((W, H))                              # 간수 손전등 빛 (흑곰 쪽으로)
        beam.fill((0, 0, 0))
        o = pygame.Vector2(gx + 14, floor - 52)
        pygame.draw.polygon(beam, (44, 40, 20), [o, (gx + 170, floor - 96), (gx + 170, floor + 4)])
        pygame.draw.polygon(beam, (30, 28, 14), [o, (gx + 110, floor - 80), (gx + 110, floor - 12)])
        surface.blit(beam, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        from src.player import _shadow_image
        sh = _shadow_image()
        for cx in (x, gx):
            surface.blit(sh, sh.get_rect(center=(cx, floor - 2)))
        surface.blit(bear, bear.get_rect(midbottom=(x, floor + hop)))
        surface.blit(guard, guard.get_rect(midbottom=(gx, floor + hop)))
        excl = text.render_display("!", (255, 120, 110), (220, 40, 40), 3, outline=(30, 0, 0))
        surface.blit(excl, excl.get_rect(midbottom=(gx, floor - 104 + math.sin(self.t * 12) * 3)))


_TITLE_BG = None
_STARS = [((i * 197) % W, 20 + (i * 131) % 380) for i in range(46)]


def _build_title_bg():
    """타이틀 배경 한 장 굽기 (4px 계단 그라데이션, 도트 달, 담장·철조망·감시탑, 땅)."""
    bg = pygame.Surface((W, H))
    horizon = 520
    for y in range(0, horizon, 4):                       # 밤하늘
        k = y / horizon
        bg.fill((int(8 + 18 * k), int(10 + 18 * k), int(26 + 30 * k)), (0, y, W, 4))
    for x, y in _STARS:
        bg.fill((150, 156, 190), (x, y, 2, 2))
    cx, cy, r = 1060, 118, 40                            # 달 (도트)
    for yy in range(-r, r + 1, 4):
        for xx in range(-r, r + 1, 4):
            if xx * xx + yy * yy <= r * r:
                shade = 228 if (xx + yy) < r * 0.6 else 200
                bg.fill((shade, shade, shade - 18), (cx + xx, cy + yy, 4, 4))
    for (mx, my, mr) in ((1048, 104, 8), (1078, 132, 6), (1052, 140, 4)):
        for yy in range(-mr, mr + 1, 4):
            for xx in range(-mr, mr + 1, 4):
                if xx * xx + yy * yy <= mr * mr:
                    bg.fill((184, 184, 168), (mx + xx, my + yy, 4, 4))
    wall_top = horizon                                   # 감옥 담장 (벽돌 무늬)
    bg.fill((30, 32, 56), (0, wall_top, W, 80))
    for y in range(wall_top, wall_top + 80, 16):
        off = 16 if (y // 16) % 2 else 0
        for x in range(-32, W, 32):
            bg.fill((24, 26, 46), (x + off, y + 14, 32, 2))
            bg.fill((24, 26, 46), (x + off + 30, y, 2, 16))
    bg.fill((48, 52, 86), (0, wall_top, W, 4))
    for x in range(0, W, 16):                            # 철조망
        y = wall_top - 14 + (6 if (x // 16) % 2 else 0)
        pygame.draw.line(bg, (74, 78, 104), (x, y), (x + 16, wall_top - 14 + (0 if (x // 16) % 2 else 6)), 2)
    for x in range(0, W, 64):
        bg.fill((60, 62, 84), (x, wall_top - 22, 4, 22))
    tx = 156                                             # 감시탑
    bg.fill((22, 24, 42), (tx, 300, 80, wall_top - 300 + 80))
    bg.fill((40, 44, 72), (tx - 12, 290, 104, 14))
    bg.fill((14, 16, 30), (tx + 8, 304, 64, 24))
    pygame.draw.polygon(bg, (34, 36, 62), [(tx - 16, 290), (tx + 40, 254), (tx + 96, 290)])
    ground = wall_top + 80                               # 땅
    bg.fill((16, 16, 28), (0, ground, W, H - ground))
    bg.fill((46, 48, 78), (0, ground, W, 2))
    for x in range(0, W, 96):
        bg.fill((24, 24, 40), (x, ground + 60, 48, 4))
    return bg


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
