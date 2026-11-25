"""메뉴형 장면들: 타이틀 배경, 일시정지, 설정, 저장·불러오기, 업적·랭킹, 조작법, 확인 창."""

import math

import pygame

from src import achievements as ACH
from src import settings as S
from src.cards import CARD_ORDER, CARDS
from src.levels import STAGE_COUNT, load_stage, stage_info
from src.scenes.base import Scene
from src.skills import SKILLS
from src.systems.save_load import default_save
from src.systems.scoring import format_time
from src.ui import text, widgets

W, H = S.WINDOW_WIDTH, S.WINDOW_HEIGHT
OUT = (8, 9, 18)


def back_key(event):
    return event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE)


_GLOW = None


def draw_backdrop(surface, t):
    """메뉴 공통 배경: 어두운 남색 + 석벽 무늬 + 양쪽 횃불."""
    surface.fill((14, 16, 32))
    for y in range(0, H, 32):
        off = 32 if (y // 32) % 2 else 0
        for x in range(-64, W, 64):
            pygame.draw.rect(surface, (20, 23, 44), (x + off, y, 62, 30))
    global _GLOW
    if _GLOW is None:
        _GLOW = pygame.Surface((W, H), pygame.SRCALPHA)
        for cx in (110, W - 110):
            for r in range(220, 0, -12):
                pygame.draw.circle(_GLOW, (255, 130, 40, 6), (cx, 300), r)
    surface.blit(_GLOW, (0, 0))
    for i in range(18):   # 횃불에서 피어오르는 불티
        speed = 30 + (i * 37) % 40
        k = ((t * speed + i * 97) % 380) / 380
        cx = (110 if i % 2 else W - 110) + math.sin(t * 2 + i) * (10 + 30 * k) + (i % 5 - 2) * 6
        cy = 280 - k * 300
        a = int(255 * (1 - k))
        if a > 0:
            dot = pygame.Surface((4, 4), pygame.SRCALPHA)
            dot.fill((255, 170 + (i * 13) % 80, 60, a))
            surface.blit(dot, (cx, cy))
    for cx in (110, W - 110):
        pygame.draw.rect(surface, OUT, (cx - 8, 330, 16, 60))
        pygame.draw.rect(surface, (122, 74, 42), (cx - 5, 332, 10, 56))
        pygame.draw.rect(surface, (60, 62, 78), (cx - 14, 318, 28, 14))
        widgets.flame(surface, cx - 14, 270, t + cx)


class ConfirmScene(Scene):
    """예/아니오 확인 창 (overlay)."""
    overlay = True

    def __init__(self, app, message, on_yes):
        super().__init__(app)
        self.message = message
        self.on_yes = on_yes
        self.menu = widgets.Menu([("no", "아니오", True), ("yes", "예", True)], 260, 52, 12, app.audio)

    def handle_event(self, event):
        if back_key(event):
            self.app.pop()
            return
        choice = self.menu.handle_event(event)
        if choice == "yes":
            self.app.pop()
            self.on_yes()
        elif choice == "no":
            self.app.pop()

    def draw(self, surface):
        widgets.dim(surface, 170)
        panel = widgets.stone_panel(620, 300)
        r = panel.get_rect(center=(W // 2, H // 2))
        surface.blit(panel, r)
        for i, line in enumerate(self.message.split("\n")):
            text.draw(surface, line, (W // 2, r.y + 50 + i * 32), "b", S.UI_TEXT, 2, "midtop")
        self.menu.draw(surface, W // 2, r.y + 150, self.t)


class PauseScene(Scene):
    """ESC 일시정지 메뉴 (석벽 패널 + 나무 간판)."""
    overlay = True

    def __init__(self, app, play):
        super().__init__(app)
        self.play = play
        app.audio.stop_loops()  # TV 치지직 소리는 일시정지 중엔 끔
        self.menu = widgets.Menu([
            ("resume", "계속하기", True),
            ("retry", "다시 하기", True),
            ("options", "설정", True),
            ("save", "저장 / 불러오기", True),
            ("records", "업적 · 랭킹", True),
            ("select", "스테이지 선택", True),
            ("title", "타이틀로", True),
        ], 380, 50, 10, app.audio)

    def handle_event(self, event):
        if back_key(event):
            self.app.pop()
            return
        choice = self.menu.handle_event(event)
        app = self.app
        if choice == "resume":
            app.pop()
        elif choice == "retry":
            from src.scenes.play import PlayScene
            app.pop()
            app.replace(PlayScene(app, self.play.stage_id))
        elif choice == "options":
            app.push(OptionsScene(app))
        elif choice == "save":
            app.push(SaveScene(app))
        elif choice == "records":
            app.push(RecordsScene(app))
        elif choice == "select":
            from src.scenes.stage_select import StageSelectScene
            app.reset_to(StageSelectScene(app))
        elif choice == "title":
            from src.scenes.title import TitleScene
            app.reset_to(TitleScene(app))

    def draw(self, surface):
        widgets.dim(surface, 150)
        panel = widgets.stone_panel(480, 520)
        r = panel.get_rect(center=(W // 2, H // 2 + 22))
        for cx in (r.x - 40, r.right + 26):
            pygame.draw.rect(surface, OUT, (cx, r.y + 250, 14, 60))
            pygame.draw.rect(surface, (122, 74, 42), (cx + 3, r.y + 252, 8, 56))
            widgets.flame(surface, cx - 7, r.y + 196, self.t + cx)
        surface.blit(panel, r)
        widgets.plank(surface, W // 2, r.y - 34, "일시정지", 280)
        self.menu.draw(surface, W // 2, r.y + 50, self.t)
        widgets.key_hints(surface, W // 2, r.bottom - 44, [("W S", "이동"), ("E", "선택"), ("ESC", "계속하기")])


class OptionsScene(Scene):
    """설정: 효과음·배경음 크기, 화면 흔들림, 조명 효과."""
    overlay = True

    def __init__(self, app):
        super().__init__(app)
        self.index = 0
        self.items = ["sfx", "bgm", "shake", "lighting", "back"]
        self.rects = []

    def _settings(self):
        return self.app.save["settings"]

    def _change(self, item, d):
        s = self._settings()
        if item in ("sfx", "bgm"):
            s[item] = round(max(0.0, min(1.0, s.get(item, 0.5) + 0.1 * d)), 1)
            self.app.audio.set_volumes(s["sfx"], s["bgm"])
            self.app.audio.play("ui_move")
        elif item in ("shake", "lighting"):
            s[item] = not s.get(item, True)
            self.app.audio.play("ui_select")

    def handle_event(self, event):
        if back_key(event):
            self.app.save_game()
            self.app.pop()
            return
        item = self.items[self.index]
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_w, pygame.K_UP):
                self.index = (self.index - 1) % len(self.items)
                self.app.audio.play("ui_move")
            elif event.key in (pygame.K_s, pygame.K_DOWN):
                self.index = (self.index + 1) % len(self.items)
                self.app.audio.play("ui_move")
            elif event.key in (pygame.K_a, pygame.K_LEFT):
                self._change(item, -1)
            elif event.key in (pygame.K_d, pygame.K_RIGHT):
                self._change(item, 1)
            elif event.key in (pygame.K_e, pygame.K_RETURN, pygame.K_SPACE):
                if item == "back":
                    self.app.save_game()
                    self.app.pop()
                else:
                    self._change(item, 1)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, r in enumerate(self.rects):
                if r.collidepoint(event.pos):
                    self.index = i
                    if self.items[i] == "back":
                        self.app.save_game()
                        self.app.pop()
                    else:
                        self._change(self.items[i], 1 if event.pos[0] > r.centerx else -1)

    def draw(self, surface):
        widgets.dim(surface, 170)
        panel = widgets.stone_panel(640, 500)
        r = panel.get_rect(center=(W // 2, H // 2 + 20))
        surface.blit(panel, r)
        widgets.plank(surface, W // 2, r.y - 34, "설정", 220)
        s = self._settings()
        labels = {
            "sfx": ("효과음", f"{int(s.get('sfx', 0.7) * 100)}%"),
            "bgm": ("배경음", f"{int(s.get('bgm', 0.5) * 100)}%"),
            "shake": ("화면 흔들림", "켬" if s.get("shake", True) else "끔"),
            "lighting": ("조명 효과 (끄면 가벼워짐)", "켬" if s.get("lighting", True) else "끔"),
            "back": ("돌아가기", ""),
        }
        self.rects = []
        for i, item in enumerate(self.items):
            br = pygame.Rect(r.x + 60, r.y + 56 + i * 72, r.w - 120, 56)
            self.rects.append(br)
            name, value = labels[item]
            widgets.button(surface, br, name, i == self.index, hint=None)
            if value:
                text.draw(surface, f"◀ {value} ▶", (br.right - 18, br.centery), "b", S.UI_GOLD, 2, "midright")
        widgets.key_hints(surface, W // 2, r.bottom - 40, [("W S", "고르기"), ("A D", "바꾸기"), ("ESC", "닫기")])


class SaveScene(Scene):
    """저장·불러오기·초기화. 진행 상황은 스테이지 클리어 때 자동 저장된다."""
    overlay = True

    def __init__(self, app):
        super().__init__(app)
        self.menu = widgets.Menu([("save", "지금 저장하기", True), ("load", "저장 파일 불러오기", True),
                                  ("reset", "진행 초기화", True), ("back", "돌아가기", True)], 400, 52, 12, app.audio)
        self.msg = ""

    def handle_event(self, event):
        if back_key(event):
            self.app.pop()
            return
        choice = self.menu.handle_event(event)
        if choice == "save":
            self.msg = "저장했어요" if self.app.save_game() else "저장 실패 (폴더 권한 확인)"
        elif choice == "load":
            self.app.reload_game()
            self.msg = "불러왔어요"
        elif choice == "reset":
            def do_reset():
                keep = {k: self.app.save[k] for k in ("settings", "rankings", "achievements", "stats", "name")}
                self.app.save.clear()
                self.app.save.update(default_save())
                self.app.save.update(keep)
                self.app.save_game()
                self.msg = "진행 상황을 초기화했어요"
            self.app.push(ConfirmScene(self.app, "스테이지·밈 능력 진행이 지워져요.\n(랭킹·업적·설정은 남아요)", do_reset))
        elif choice == "back":
            self.app.pop()

    def draw(self, surface):
        widgets.dim(surface, 170)
        panel = widgets.stone_panel(640, 520)
        r = panel.get_rect(center=(W // 2, H // 2 + 20))
        surface.blit(panel, r)
        widgets.plank(surface, W // 2, r.y - 34, "저장 / 불러오기", 360)
        sv = self.app.save
        info = [f"열린 스테이지: {sv.get('unlocked', 1)} / {STAGE_COUNT}",
                f"밈 능력: {len(sv.get('skills', []))} / {len(SKILLS)}종",
                f"별: {sum(sv.get('stars', {}).values())} / {STAGE_COUNT * 3}개",
                "클리어할 때마다 자동 저장돼요"]
        for i, line in enumerate(info):
            text.draw(surface, line, (W // 2, r.y + 48 + i * 30), "m", S.UI_TEXT if i < 3 else S.UI_DIM, 2, "midtop")
        self.menu.draw(surface, W // 2, r.y + 186, self.t)
        if self.msg:
            text.draw(surface, self.msg, (W // 2, r.bottom - 50), "b", S.UI_GREEN, 2, "midtop")


class RecordsScene(Scene):
    """업적 · 랭킹 (A/D로 탭 바꾸기)."""
    overlay = True
    TABS = ["업적", "짤 도감"] + [f"STAGE {i}" for i in range(1, STAGE_COUNT + 1)] + ["전체"]

    def __init__(self, app):
        super().__init__(app)
        self.tab = 0

    def handle_event(self, event):
        if back_key(event) or (event.type == pygame.KEYDOWN and event.key in (pygame.K_e, pygame.K_RETURN)):
            self.app.pop()
        elif event.type == pygame.KEYDOWN and event.key in (pygame.K_a, pygame.K_LEFT):
            self.tab = (self.tab - 1) % len(self.TABS)
            self.app.audio.play("ui_move")
        elif event.type == pygame.KEYDOWN and event.key in (pygame.K_d, pygame.K_RIGHT):
            self.tab = (self.tab + 1) % len(self.TABS)
            self.app.audio.play("ui_move")
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.tab = (self.tab + (1 if event.pos[0] > W // 2 else -1)) % len(self.TABS)

    def draw(self, surface):
        widgets.dim(surface, 170)
        panel = widgets.stone_panel(820, 620)
        r = panel.get_rect(center=(W // 2, H // 2 + 30))
        surface.blit(panel, r)
        widgets.plank(surface, W // 2, r.y - 34, "업적 · 랭킹", 320)
        text.draw(surface, f"◀  {self.TABS[self.tab]}  ▶", (W // 2, r.y + 40), "b", S.UI_GOLD, 2, "midtop")
        sv = self.app.save
        if self.tab == 0:
            got = sv.get("achievements", [])
            for i, (aid, name, desc) in enumerate(ACH.ACHIEVEMENTS):
                y = r.y + 84 + i * 47
                ok = aid in got
                pygame.draw.rect(surface, (255, 200, 60) if ok else (60, 62, 80), (r.x + 60, y + 4, 22, 22))
                text.draw(surface, name, (r.x + 98, y), "b", S.UI_TEXT if ok else (120, 122, 140), 2)
                text.draw(surface, desc, (r.x + 98, y + 26), "s", S.UI_DIM if ok else (90, 92, 110), 2)
        elif self.tab == 1:
            self._draw_cards(surface, r)
        else:
            key = "total" if self.tab == len(self.TABS) - 1 else str(self.tab - 1)
            recs = sv.get("rankings", {}).get(key, [])
            if key != "total":
                info = stage_info(int(key))
                text.draw(surface, f"{info['name']} · 기준 시간 {format_time(info['par_time'])}",
                          (W // 2, r.y + 80), "m", S.UI_DIM, 2, "midtop")
            else:
                text.draw(surface, f"{STAGE_COUNT}개 스테이지 최고 기록 합계", (W // 2, r.y + 80), "m", S.UI_DIM, 2, "midtop")
            if not recs:
                text.draw(surface, "아직 기록이 없어요", (W // 2, r.y + 220), "b", (120, 122, 140), 2, "midtop")
            for i, rec in enumerate(recs):
                y = r.y + 130 + i * 56
                col = [S.UI_GOLD, (220, 224, 240), (230, 160, 100)][i] if i < 3 else S.UI_TEXT
                text.draw(surface, f"{i + 1}위", (r.x + 120, y), "l", col, 2)
                text.draw(surface, rec.get("name", "???"), (r.x + 240, y), "l", col, 2)
                text.draw(surface, format_time(rec["time"]), (r.x + 420, y), "l", col, 2)
                if "hp" in rec:
                    text.draw(surface, f"HP {rec['hp']}", (r.x + 620, y + 4), "b", S.UI_DIM, 2)
        widgets.key_hints(surface, W // 2, r.bottom - 44, [("A D", "탭 바꾸기"), ("ESC", "닫기")])

    def _draw_cards(self, surface, r):
        """짤 도감: 모은 카드는 그림·이름·설명, 못 모은 카드는 ? 와 어느 스테이지에 있는지."""
        owned = self.app.save.get("cards", [])
        text.draw(surface, f"모은 카드 {sum(c in owned for c in CARD_ORDER)} / {len(CARD_ORDER)}",
                  (W // 2, r.y + 80), "m", S.UI_DIM, 2, "midtop")
        where = {cid: sid for sid in range(1, STAGE_COUNT + 1) for _, _, cid in load_stage(sid).cards}
        for i, cid in enumerate(CARD_ORDER):
            cx = r.x + 150 + (i % 3) * 260
            cy = r.y + 130 + (i // 3) * 200
            box = pygame.Rect(cx - 110, cy, 220, 180)
            pygame.draw.rect(surface, (10, 10, 16), box.inflate(4, 4))
            pygame.draw.rect(surface, (52, 56, 86) if cid in owned else (30, 32, 46), box)
            if cid in owned:
                img = self.app.assets.card_big
                bob = int(math.sin(self.t * 3 + i) * 4)
                surface.blit(img, img.get_rect(midtop=(cx, cy + 12 + bob)))
                name, desc = CARDS[cid]
                text.draw(surface, name, (cx, cy + 92), "b", S.UI_GOLD, 2, "midtop")
                for j, part in enumerate(_wrap(desc, 10)):
                    text.draw(surface, part, (cx, cy + 124 + j * 24), "s", S.UI_TEXT, 2, "midtop")
            else:
                text.draw(surface, "?", (cx, cy + 22), "l", (90, 92, 120), 4, "midtop")
                text.draw(surface, f"STAGE {where.get(cid, '?')} 어딘가", (cx, cy + 120), "s", (110, 112, 130), 2, "midtop")


def _wrap(line, width):
    """띄어쓰기 기준으로 width 글자쯤에서 줄바꿈."""
    out, cur = [], ""
    for word in line.split(" "):
        if cur and len(cur) + 1 + len(word) > width:
            out.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    if cur:
        out.append(cur)
    return out


class HowToScene(Scene):
    def __init__(self, app):
        super().__init__(app)

    def handle_event(self, event):
        if back_key(event) or (event.type == pygame.KEYDOWN and event.key in (pygame.K_e, pygame.K_RETURN, pygame.K_SPACE)):
            self.app.pop()
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self.app.pop()

    def draw(self, surface):
        draw_backdrop(surface, self.t)
        panel = widgets.stone_panel(1200, 600)
        r = panel.get_rect(center=(W // 2, H // 2 + 26))
        surface.blit(panel, r)
        widgets.plank(surface, W // 2, r.y - 34, "조작법 · 규칙", 340)
        keys = [("W A S D", "이동"), ("Shift", "달리기 (발소리 남!)"), ("마우스", "능력·그물 방향"),
                ("E", "줍기 · 문 · TV · 숨기"), ("Space", "주먹 / 등 뒤 무전기 탈취"), ("1 2 3", "밈 능력"),
                ("ESC", "일시정지 메뉴"), ("F3", "알고리즘 보기")]
        for i, (k, desc) in enumerate(keys):
            y = r.y + 52 + i * 50
            widgets.keycap(surface, r.x + 50, y, k)
            text.draw(surface, desc, (r.x + 200, y + 13), "m", S.UI_TEXT, 2, "midleft")
        rules = [
            ("간수 시야(부채꼴)에 들어가면", S.UI_TEXT), ("? 의심 → ! 추격. 잡히면 즉시 검거!", S.UI_RED),
            ("벽 뒤에 숨으면 시야가 막힌다", S.UI_TEXT),
            ("등 뒤에서 Space = 무전기 탈취", S.UI_GREEN), ("정면 공격 = 무전기로 동료 호출", S.UI_RED),
            ("간수 HP 200 — 밈 능력으로 처치", S.UI_GOLD), ("TV = 랜덤 밈 능력 (가짜 TV 주의)", S.UI_GOLD),
            ("바구니에서 E = 숨기 · 환풍구는 흑곰만", S.UI_GREEN), ("CCTV에 1초 찍히면 경보!", S.UI_RED),
            ("열쇠로 문을 열고 출구로! 짤 카드도 찾자", S.UI_TEXT),
        ]
        for i, (line, col) in enumerate(rules):
            text.draw(surface, line, (r.x + 540, r.y + 46 + i * 50), "m", col, 2)
        text.draw(surface, "아무 키나 누르면 돌아가요", (W // 2, r.bottom - 40), "s", S.UI_DIM, 2, "midtop")
