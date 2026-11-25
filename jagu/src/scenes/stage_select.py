"""스테이지 선택 + 밈 능력 장착.

위: 스테이지 카드 (A/D 고르기, E 시작)
아래: 가진 밈 능력 (Tab으로 이동 → A/D 고르기 → 1·2·3으로 그 칸에 장착)
"""
import pygame

from src import settings as S
from src.levels import STAGE_COUNT, load_stage, stage_info
from src.scenes.base import Scene
from src.scenes.menus import back_key, draw_backdrop
from src.skills import SKILLS, SKILL_ORDER
from src.systems.scoring import format_time
from src.ui import text, widgets

W, H = S.WINDOW_WIDTH, S.WINDOW_HEIGHT
OUT = (8, 9, 18)


class StageSelectScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        unlocked = app.save.get("unlocked", 1)
        self.index = min(unlocked, STAGE_COUNT) - 1
        self._no_cards = {i for i in range(1, STAGE_COUNT + 1) if not load_stage(i).cards}
        self.focus = "stage"
        self.skill_i = 0
        self.card_rects = []
        self.skill_rects = []
        self.slot_rects = []

    def enter(self):
        self.app.audio.music("bgm_title")

    @property
    def owned(self):
        return [s for s in SKILL_ORDER if s in self.app.save.get("skills", [])]

    def _equip(self, slot):
        if not self.owned:
            return
        sid = self.owned[self.skill_i % len(self.owned)]
        eq = self.app.save.setdefault("equipped", [None, None, None])
        if sid in eq:
            eq[eq.index(sid)] = eq[slot]  # 이미 다른 칸에 있으면 자리 바꾸기
        eq[slot] = sid
        self.app.audio.play("pickup")
        self.app.save_game()

    def _start(self):
        if self.index + 1 > self.app.save.get("unlocked", 1):
            self.app.audio.play("wrong")
            return
        from src.scenes.play import PlayScene
        self.app.audio.play("ui_select")
        self.app.reset_to(PlayScene(self.app, self.index + 1))

    def handle_event(self, event):
        if back_key(event):
            from src.scenes.title import TitleScene
            self.app.reset_to(TitleScene(self.app))
            return
        if event.type == pygame.KEYDOWN:
            k = event.key
            if k == pygame.K_TAB or k in (pygame.K_w, pygame.K_s, pygame.K_UP, pygame.K_DOWN):
                if self.owned:
                    self.focus = "skill" if self.focus == "stage" else "stage"
                    self.app.audio.play("ui_move")
            elif k in (pygame.K_a, pygame.K_LEFT, pygame.K_d, pygame.K_RIGHT):
                d = -1 if k in (pygame.K_a, pygame.K_LEFT) else 1
                if self.focus == "stage":
                    self.index = (self.index + d) % STAGE_COUNT
                elif self.owned:
                    self.skill_i = (self.skill_i + d) % len(self.owned)
                self.app.audio.play("ui_move")
            elif k in (pygame.K_1, pygame.K_2, pygame.K_3):
                self._equip(k - pygame.K_1)
            elif k in (pygame.K_e, pygame.K_RETURN, pygame.K_SPACE):
                self._start()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, r in enumerate(self.card_rects):
                if r.collidepoint(event.pos):
                    if self.index == i:
                        self._start()
                    else:
                        self.index = i
                        self.focus = "stage"
            for i, r in enumerate(self.skill_rects):
                if r.collidepoint(event.pos):
                    self.skill_i = i
                    self.focus = "skill"
            for i, r in enumerate(self.slot_rects):
                if r.collidepoint(event.pos):
                    self._equip(i)

    def draw(self, surface):
        draw_backdrop(surface, self.t)
        widgets.plank(surface, W // 2, 18, "스테이지 선택", 360)
        sv = self.app.save
        unlocked = sv.get("unlocked", 1)
        cw, ch, gap = 224, 250, 14          # 5스테이지가 한 줄에 들어가게
        x0 = W // 2 - (STAGE_COUNT * cw + (STAGE_COUNT - 1) * gap) // 2
        self.card_rects = []
        for i in range(STAGE_COUNT):
            info = stage_info(i + 1)
            r = pygame.Rect(x0 + i * (cw + gap), 108, cw, ch)
            self.card_rects.append(r)
            sel = i == self.index and self.focus == "stage"
            locked = i + 1 > unlocked
            panel = widgets.stone_panel(cw, ch, 8)
            surface.blit(panel, r)
            if sel:
                pygame.draw.rect(surface, (255, 176, 46), r.inflate(8, 8), 4)
            text.draw(surface, f"STAGE {i + 1}", (r.centerx, r.y + 26), "l", S.UI_GOLD if not locked else (110, 110, 130), 2, "midtop")
            if locked:
                text.draw(surface, "잠김", (r.centerx, r.y + 110), "l", (120, 120, 140), 3, "midtop")
                continue
            text.draw(surface, info["name"], (r.centerx, r.y + 70), "b", S.UI_TEXT, 2, "midtop")
            text.draw(surface, info["subtitle"], (r.centerx, r.y + 98), "s", S.UI_DIM, 2, "midtop")
            stars = sv.get("stars", {}).get(str(i + 1), 0)
            for s in range(3):
                col = (255, 210, 60) if s < stars else (60, 62, 80)
                cx = r.centerx - 44 + s * 44
                pts = [(cx, r.y + 140), (cx + 8, r.y + 156), (cx + 18, r.y + 158), (cx + 10, r.y + 166),
                       (cx + 12, r.y + 178), (cx, r.y + 170), (cx - 12, r.y + 178), (cx - 10, r.y + 166),
                       (cx - 18, r.y + 158), (cx - 8, r.y + 156)]
                pygame.draw.polygon(surface, OUT, [(px + 2, py + 2) for px, py in pts])
                pygame.draw.polygon(surface, col, pts)
            best = sv.get("best_time", {}).get(str(i + 1))
            text.draw(surface, f"최고 {format_time(best)}" if best else "기록 없음", (r.centerx, r.y + 194), "s", S.UI_DIM, 2, "midtop")
            stage_cards = [cid for _, _, cid in load_stage(i + 1).cards] if i + 1 not in self._no_cards else []
            if stage_cards:
                have = sum(c in sv.get("cards", []) for c in stage_cards)
                text.draw(surface, f"짤 카드 {have}/{len(stage_cards)}", (r.centerx, r.y + 218), "s",
                          S.UI_GOLD if have == len(stage_cards) else S.UI_DIM, 2, "midtop")
        # 밈 능력 장착
        panel = widgets.stone_panel(1000, 250, 8)
        pr = panel.get_rect(midtop=(W // 2, 392))
        surface.blit(panel, pr)
        text.draw(surface, "밈 능력 장착", (pr.x + 30, pr.y + 22), "b", S.UI_GOLD, 2)
        eq = sv.setdefault("equipped", [None, None, None])
        self.slot_rects = []
        for i in range(3):
            r = pygame.Rect(pr.right - 300 + i * 92, pr.y + 18, 76, 76)
            self.slot_rects.append(r)
            pygame.draw.rect(surface, OUT, r.inflate(4, 4))
            pygame.draw.rect(surface, (30, 34, 60), r)
            if eq[i]:
                icon = self.app.assets.skill_icons[eq[i]]
                surface.blit(icon, icon.get_rect(center=r.center))
            text.draw(surface, str(i + 1), (r.x + 4, r.y + 2), "b", S.UI_TEXT, 2)
        owned = self.owned
        self.skill_rects = []
        if not owned:
            text.draw(surface, "TV를 시청하면 밈 능력을 얻어요", (pr.x + 30, pr.y + 120), "m", S.UI_DIM, 2)
        for i, sid in enumerate(owned):
            r = pygame.Rect(pr.x + 30 + i * 84, pr.y + 110, 68, 68)
            self.skill_rects.append(r)
            sel = self.focus == "skill" and i == self.skill_i
            pygame.draw.rect(surface, (255, 176, 46) if sel else OUT, r.inflate(6, 6))
            pygame.draw.rect(surface, (40, 44, 76), r)
            icon = self.app.assets.skill_icons[sid]
            surface.blit(icon, icon.get_rect(center=r.center))
        if owned:
            sk = SKILLS[owned[self.skill_i % len(owned)]]
            text.draw(surface, f"{sk.name} — {sk.desc} (쿨타임 {sk.cooldown:.0f}초)", (pr.x + 30, pr.y + 196), "m", S.UI_TEXT, 2)
        hints = [("A D", "고르기"), ("E", "시작")]
        if owned:
            hints += [("Tab", "능력 목록"), ("1 2 3", "그 칸에 장착")]
        hints.append(("ESC", "타이틀"))
        widgets.key_hints(surface, W // 2, H - 40, hints)
