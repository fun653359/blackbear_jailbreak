"""앱 본체: 창·시계·저장 데이터·소리를 들고, 장면 스택을 돌린다.

데스크톱: run() 이 while 루프를 돈다.
웹(pygbag): web/main.py 가 step()을 한 프레임씩 부른다.
"""
import random

import sys

import pygame

from src import anim
from src.audio import Audio
from src.cursor import FingerCursor
from src.resources import load_assets
from src.settings import FPS, SAVE_PATH, WINDOW_HEIGHT, WINDOW_TITLE, WINDOW_WIDTH
from src.systems import save_load


class BlockDissolve:
    """장면 전환: 이전 화면을 32px 네모로 잘라 왼쪽 위부터 대각선으로 흩어지듯 지운다 (도트 게임다운 전환)."""
    CELL = 32

    def __init__(self, snapshot, duration=0.45):
        self.snap = snapshot
        self.t = 0.0
        self.duration = duration
        rnd = random.Random(7)   # 게임 쪽 random 순서를 건드리지 않게 따로 씀
        cols = -(-WINDOW_WIDTH // self.CELL)
        rows = -(-WINDOW_HEIGHT // self.CELL)
        cells = [(x, y) for y in range(rows) for x in range(cols)]
        self.cells = sorted(cells, key=lambda c: c[0] * 0.55 + c[1] + rnd.random() * 5)

    def draw(self, screen, dt):
        """아직 안 지워진 네모만 덮어 그린다. 끝나면 False."""
        self.t += dt
        k = anim.ease_in_out_sine(self.t / self.duration)
        start = int(len(self.cells) * k)
        c = self.CELL
        for x, y in self.cells[start:]:
            screen.blit(self.snap, (x * c, y * c), (x * c, y * c, c, c))
        return self.t < self.duration


class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption(WINDOW_TITLE)
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        self._disable_ime()
        self.clock = pygame.time.Clock()
        self.assets = load_assets()
        self.save = save_load.load(SAVE_PATH)
        s = self.save["settings"]
        self.audio = Audio(s.get("sfx", 0.7), s.get("bgm", 0.5))
        self.cursor = FingerCursor()
        self.scenes = []
        self.running = True
        self.transition = None        # 장면 바뀔 때 전환 연출
        self._frame_dt = 0.0
        self._overlay_layer = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        self.show_algorithms = False  # F3: 알고리즘 보기 (시연용)
        from src.dev import DevTools
        self.dev = bool(s.get("dev", False)) or "--dev" in sys.argv   # F12: 개발자 모드
        self.devtools = DevTools()
        from src.scenes.title import TitleScene
        self.push(TitleScene(self))

    @staticmethod
    def _disable_ime():
        """한글 입력기(IME)가 켜져 있으면 W·A·S·D가 'ㅈ·ㅁ·ㄴ·ㅇ' 글자 조합으로 빨려 들어가
        키가 씹힌다. 게임에서는 글자 입력이 필요 없으므로 텍스트 입력 모드를 끈다."""
        try:
            pygame.key.stop_text_input()
        except (AttributeError, pygame.error):
            pass

    # ── 개발자 모드 ──
    def toggle_dev(self):
        self.dev = not self.dev
        self.save["settings"]["dev"] = self.dev
        self.save_game()
        self.audio.play("ui_select")

    def unlocked_count(self):
        """열린 스테이지 수 (개발자 모드면 전부)."""
        from src.levels import STAGE_COUNT
        return STAGE_COUNT if self.dev else self.save.get("unlocked", 1)

    def owned_skills(self):
        """장착할 수 있는 밈 능력 (개발자 모드면 7개 전부)."""
        from src.skills import SKILL_ORDER
        return list(SKILL_ORDER) if self.dev else [s for s in SKILL_ORDER if s in self.save.get("skills", [])]

    # ── 장면 스택 ──
    def _begin_transition(self):
        """지금 화면을 찍어 두고, 다음 프레임부터 네모 조각으로 흩어지며 새 장면이 드러나게."""
        if self.scenes:
            self.transition = BlockDissolve(self.screen.copy())

    def push(self, scene):
        if not scene.overlay:
            self._begin_transition()
        self.scenes.append(scene)
        scene.enter()

    def pop(self):
        if self.scenes:
            if not self.scenes[-1].overlay:
                self._begin_transition()
            self.scenes.pop().exit()
        if self.scenes:
            self.scenes[-1].enter()

    def replace(self, scene, transition=True):
        if self.scenes:
            if transition and (not scene.overlay or not self.scenes[-1].overlay):
                self._begin_transition()
            self.scenes.pop().exit()
        self.scenes.append(scene)
        scene.enter()

    def reset_to(self, scene):
        self._begin_transition()
        while self.scenes:
            self.scenes.pop().exit()
        self.scenes.append(scene)
        scene.enter()

    @property
    def top(self):
        return self.scenes[-1]

    # ── 저장 ──
    def save_game(self):
        return save_load.save(str(SAVE_PATH), self.save)

    def reload_game(self):
        self.save = save_load.load(str(SAVE_PATH))
        s = self.save["settings"]
        self.audio.set_volumes(s["sfx"], s["bgm"])

    def quit(self):
        self.save_game()
        self.running = False

    # ── 루프 ──
    def step(self, dt):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit()
                return
            if event.type == pygame.WINDOWFOCUSGAINED:
                self._disable_ime()  # 다른 창에 갔다 오면 입력기가 다시 켜질 수 있음
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F3:
                self.show_algorithms = not self.show_algorithms
                continue
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F12:
                self.toggle_dev()
                continue
            self.top.handle_event(event)
            if not self.running:
                return
        self.top.update(dt)
        self._frame_dt = dt
        self.draw()

    def draw(self):
        # 맨 위에서부터 내려가며 overlay가 아닌 첫 장면을 찾아 거기서부터 그린다
        start = len(self.scenes) - 1
        while start > 0 and self.scenes[start].overlay:
            start -= 1
        for i, scene in enumerate(self.scenes[start:]):
            if i > 0 and scene.overlay and scene.t < 0.15:
                # 일시정지 같은 겹쳐 뜨는 창은 0.15초 동안 스르륵 나타난다
                layer = self._overlay_layer
                layer.fill((0, 0, 0, 0))
                scene.draw(layer)
                anim.blit_alpha(self.screen, layer, (0, 0), 255 * anim.ease_out_cubic(scene.t / 0.15))
            else:
                scene.draw(self.screen)
        if self.transition is not None and not self.transition.draw(self.screen, self._frame_dt):
            self.transition = None
        if self.dev:                                       # 개발자 모드 표시
            from src.dev import draw_badge
            from src.scenes.play import PlayScene
            draw_badge(self.screen, self.devtools, isinstance(self.top, PlayScene))
        self.cursor.draw(self.screen)
        pygame.display.flip()

    def run(self):
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            self.step(dt)
        pygame.quit()


# 예전 이름 호환 (main.py, web/main.py)
Game = App


def run_game():
    App().run()
