"""스테이지 선택 + 밈 능력 장착.

위: 스테이지 카드 (A/D 고르기, E 시작)
아래: 가진 밈 능력 (Tab으로 이동 → A/D 고르기 → 1·2·3으로 그 칸에 장착)
"""
import pygame

from src import settings as S
from src.levels import STAGE_COUNT, load_stage, stage_info
from src.scenes.base import Scene
from src.scenes.menus import back_key, draw_backdrop
from src.skills import SKILLS
from src.systems.scoring import format_time
from src import anim
from src.ui import text, widgets

W, H = S.WINDOW_WIDTH, S.WINDOW_HEIGHT
OUT = (8, 9, 18)


class StageSelectScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        unlocked = app.save.get("unlocked", 1)         # 처음 커서는 실제 진행한 곳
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
        return self.app.owned_skills()          # 개발자 모드면 7개 전부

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
        if self.index + 1 > self.app.unlocked_count():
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

    def _blueprint(self, sid):
        """카드에 들어갈 '탈옥 설계도' 미니맵 (1칸 = 4px, 한 번만 만든다)."""
        cache = self.__dict__.setdefault("_bp", {})
        if sid not in cache:
            st = load_stage(sid)
            k = 4
            img = pygame.Surface((st.width * k, st.height * k))
            img.fill((26, 34, 58))
            from src.tiles import SOLID, VENT
            for y, row in enumerate(st.tiles):
                for x, tid in enumerate(row):
                    if tid in SOLID:
                        img.fill((92, 108, 150), (x * k, y * k, k, k))
                    elif tid == VENT:
                        img.fill((54, 64, 96), (x * k, y * k, k, k))
            for x, y in st.exits:
                img.fill((90, 230, 140), (x * k, y * k, k, k))
            for x, y in st.keys:
                img.fill((255, 214, 80), (x * k, y * k, k, k))
            for x in range(0, img.get_width(), 16):            # 설계도 모눈
                img.fill((32, 42, 70), (x, 0, 1, img.get_height()))
            px, py = st.spawn
            img.fill((255, 255, 255), (px * k - 1, py * k - 1, k + 2, k + 2))
            cache[sid] = img
        return cache[sid]

    def draw(self, surface):
        draw_backdrop(surface, self.t, torches=False)
        widgets.plank(surface, W // 2, 14, "스테이지 선택", 360)
        sv = self.app.save
        unlocked = self.app.unlocked_count()     # 개발자 모드면 전부 열림
        cw, ch, gap = 224, 282, 14          # 5스테이지가 한 줄에 들어가게
        x0 = W // 2 - (STAGE_COUNT * cw + (STAGE_COUNT - 1) * gap) // 2
        self.card_rects = []
        for i in range(STAGE_COUNT):
            info = stage_info(i + 1)
            r = pygame.Rect(x0 + i * (cw + gap), 92, cw, ch)
            self.card_rects.append(r)
            sel = i == self.index and self.focus == "stage"
            locked = i + 1 > unlocked
            if sel:
                r = r.move(0, -6)                # 고른 카드는 살짝 떠오른다
                widgets.drop_shadow(surface, r, 8, 140)
            surface.blit(widgets.stone_panel(cw, ch, 8), r)
            if sel:
                pygame.draw.rect(surface, S.UI_GOLD, r.inflate(6, 6), 3)
            title = text.render_display(f"STAGE {i + 1}", (255, 236, 160) if not locked else (120, 122, 140),
                                        (232, 160, 60) if not locked else (84, 86, 104), 2)
            surface.blit(title, title.get_rect(midtop=(r.centerx, r.y + 22)))
            bp = self._blueprint(i + 1)
            scale = min(1.0, (cw - 40) / bp.get_width())
            bpi = bp if scale >= 1 else pygame.transform.scale(bp, (int(bp.get_width() * scale), int(bp.get_height() * scale)))
            br = bpi.get_rect(center=(r.centerx, r.y + 158))
            pygame.draw.rect(surface, OUT, br.inflate(6, 6))
            if locked:                              # 잠긴 곳: 설계도를 가리고 '기밀' 도장
                pygame.draw.rect(surface, (20, 22, 40), br)
                stamp = anim.rotated(text.render_display("기밀", (240, 90, 90), (190, 40, 40), 2, outline=(40, 0, 0)), -12)
                surface.blit(stamp, stamp.get_rect(center=br.center))
                text.draw(surface, "앞 스테이지를 깨면 열림", (r.centerx, br.bottom + 26), "s", S.UI_DIM, 2, "midtop")
                continue
            surface.blit(bpi, br)
            text.draw(surface, info["name"], (r.centerx, r.y + 58), "b", S.UI_TEXT, 2, "midtop", shadow=OUT)
            text.draw(surface, info["subtitle"], (r.centerx, r.y + 88), "s", S.UI_DIM, 2, "midtop")
            stars = sv.get("stars", {}).get(str(i + 1), 0)
            for s in range(3):
                img = widgets.star_icon(s < stars)
                surface.blit(img, img.get_rect(center=(r.centerx - 38 + s * 38, r.y + 220)))
            band = pygame.Rect(r.x + 16, r.bottom - 46, r.w - 32, 30)       # 맨 아래 어두운 띠
            pygame.draw.rect(surface, (12, 14, 30), band)
            best = sv.get("best_time", {}).get(str(i + 1))
            text.draw(surface, format_time(best) if best else "기록 없음", (band.x + 10, band.centery), "s",
                      S.UI_TEXT if best else (110, 112, 136), 2, "midleft")
            stage_cards = [cid for _, _, cid in load_stage(i + 1).cards] if i + 1 not in self._no_cards else []
            if stage_cards:
                have = sum(c in sv.get("cards", []) for c in stage_cards)
                text.draw(surface, f"짤 {have}/{len(stage_cards)}", (band.right - 10, band.centery), "s",
                          S.UI_GOLD if have == len(stage_cards) else (110, 112, 136), 2, "midright")
        # 밈 능력 장착: 왼쪽 장착 칸 3개 | 오른쪽 가진 능력 | 아래 설명
        panel = widgets.stone_panel(1000, 250, 8)
        pr = panel.get_rect(midtop=(W // 2, 400))
        surface.blit(panel, pr)
        text.draw(surface, "장착", (pr.x + 30, pr.y + 22), "b", S.UI_GOLD, 2)
        eq = sv.setdefault("equipped", [None, None, None])
        self.slot_rects = []
        for i in range(3):
            r = pygame.Rect(pr.x + 34 + i * 90, pr.y + 60, 76, 76)
            self.slot_rects.append(r)
            pygame.draw.rect(surface, OUT, r.inflate(6, 6))
            pygame.draw.rect(surface, (22, 24, 46), r)
            pygame.draw.rect(surface, (10, 12, 26), (r.x, r.y, r.w, 4))
            if eq[i]:
                icon = self.app.assets.skill_icons[eq[i]]
                surface.blit(icon, icon.get_rect(center=r.center))
            badge = pygame.Rect(r.x - 6, r.y - 6, 24, 26)
            pygame.draw.rect(surface, OUT, badge)
            pygame.draw.rect(surface, (64, 70, 104), badge.inflate(-4, -4))
            text.draw(surface, str(i + 1), badge.center, "s", S.UI_TEXT, 2, "center")
        div = pr.x + 330
        pygame.draw.rect(surface, (10, 12, 26), (div, pr.y + 24, 2, 110))
        pygame.draw.rect(surface, (58, 64, 102), (div + 2, pr.y + 24, 2, 110))
        text.draw(surface, "가진 능력", (div + 24, pr.y + 22), "b", S.UI_GOLD, 2)
        owned = self.owned
        self.skill_rects = []
        if not owned:
            text.draw(surface, "TV를 시청하면 밈 능력을 얻어요", (div + 24, pr.y + 70), "m", S.UI_DIM, 2)
        for i, sid in enumerate(owned):
            r = pygame.Rect(div + 24 + i * 80, pr.y + 66, 64, 64)
            self.skill_rects.append(r)
            sel = i == self.skill_i % max(1, len(owned))
            pygame.draw.rect(surface, OUT, r.inflate(6, 6))
            pygame.draw.rect(surface, (22, 24, 46), r)
            if sel:
                pygame.draw.rect(surface, S.UI_GOLD if self.focus == "skill" else (120, 110, 80), r.inflate(10, 10), 3)
            icon = self.app.assets.skill_icons[sid]
            surface.blit(icon, icon.get_rect(center=r.center))
            if sid in eq:
                tick = widgets.pixel_icon(["......O", ".....O#", "O...O#O", "#O.O#O.", "O#O#O..", ".O#O...", "..O...."],
                                          {"O": (6, 24, 34), "#": (120, 220, 240)}, 3)   # 장착 표시 = 하늘색 (초록은 '획득' 전용)
                surface.blit(tick, (r.right - 16, r.bottom - 16))
        pygame.draw.rect(surface, (10, 12, 26), (pr.x + 30, pr.y + 154, pr.w - 60, 2))
        if owned:
            sk = SKILLS[owned[self.skill_i % len(owned)]]
            nr = text.draw(surface, sk.name, (pr.x + 30, pr.y + 168), "b", S.UI_GOLD, 2)
            text.draw(surface, f"쿨타임 {sk.cooldown:.0f}초", (nr.right + 18, nr.y + 4), "s", S.UI_DIM, 2)
            text.draw(surface, sk.desc, (pr.x + 30, pr.y + 200), "m", S.UI_TEXT, 2)
        hints = [("A D · ←→", "능력 고르기" if self.focus == "skill" else "스테이지 고르기"), ("E", "시작")]
        if owned:
            hints += [("W S · Tab", "스테이지 ↔ 능력"), ("1 2 3", "그 칸에 장착")]
        hints.append(("ESC", "타이틀"))
        widgets.key_hints(surface, W // 2, H - 36, hints)
