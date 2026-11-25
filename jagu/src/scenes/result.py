"""결과 화면 (클리어 시간·남은 HP·별) + 랭킹 이니셜 입력, 게임 오버(WASTED), 엔딩."""
import math
import random

import pygame

from src import achievements as ACH
from src import anim
from src import settings as S
from src.levels import STAGE_COUNT
from src.scenes.base import Scene
from src.scenes.menus import draw_backdrop
from src.cards import CARDS
from src.skills import SKILLS, SKILL_ORDER
from src.systems.ranking import add_record
from src.systems.scoring import format_time, stars_for
from src.ui import text, widgets

W, H = S.WINDOW_WIDTH, S.WINDOW_HEIGHT
OUT = (8, 9, 18)
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def apply_clear(save, stage_id, world):
    """클리어 결과를 저장 데이터에 반영하고 화면에 보여줄 요약을 돌려준다."""
    key = str(stage_id)
    p = world.player
    stars = stars_for(world.time, p.hp, p.max_hp, world.stage.par_time)
    old_stars = save.setdefault("stars", {}).get(key, 0)
    save["stars"][key] = max(old_stars, stars)
    best = save.setdefault("best_time", {}).get(key)
    new_best = best is None or world.time < best
    if new_best:
        save["best_time"][key] = round(world.time, 1)
    save["unlocked"] = max(save.get("unlocked", 1), min(STAGE_COUNT, stage_id + 1))
    stats = save.setdefault("stats", {})
    stats["clears"] = stats.get("clears", 0) + 1
    stats["takedowns"] = stats.get("takedowns", 0) + world.stats["takedowns"]
    stats["radios"] = stats.get("radios", 0) + world.stats["radios"]
    stats["tv_watched"] = stats.get("tv_watched", 0) + world.stats["tv_watched"]
    bonus = None
    if stars == 3 and old_stars < 3:  # 별 3개 처음 달성 → 랜덤 밈 능력 보너스
        left = [s for s in SKILL_ORDER if s not in save.get("skills", [])]
        if left:
            bonus = random.choice(left)
            save.setdefault("skills", []).append(bonus)
            eq = save.setdefault("equipped", [None, None, None])
            if None in eq:
                eq[eq.index(None)] = bonus
    new_ach = ACH.check(save, stage_id, world.stats, cleared=True)
    return {"stars": stars, "time": world.time, "hp": p.hp, "max_hp": p.max_hp, "new_best": new_best,
            "bonus": bonus, "achievements": new_ach, "gained": list(world.stats["skills_gained"]),
            "par": world.stage.par_time, "spotted": world.stats["spotted"], "takedowns": world.stats["takedowns"],
            "cards": list(world.stats.get("cards", []))}


def qualifies(records, time_value, limit=5):
    return len(records) < limit or time_value < records[-1]["time"]


class NameEntry:
    """오락실식 이니셜 3글자 입력 (W/S 글자, A/D 자리, E 확정)."""

    def __init__(self, initial):
        initial = (initial or "TKG").upper()[:3].ljust(3, "A")
        self.idx = [LETTERS.index(c) if c in LETTERS else 0 for c in initial]
        self.pos = 0
        self.done = False

    @property
    def name(self):
        return "".join(LETTERS[i] for i in self.idx)

    def handle_event(self, event, audio):
        if event.type != pygame.KEYDOWN:
            return
        k = event.key
        if k in (pygame.K_w, pygame.K_UP):
            self.idx[self.pos] = (self.idx[self.pos] + 1) % len(LETTERS)
        elif k in (pygame.K_s, pygame.K_DOWN):
            self.idx[self.pos] = (self.idx[self.pos] - 1) % len(LETTERS)
        elif k in (pygame.K_a, pygame.K_LEFT):
            self.pos = (self.pos - 1) % 3
        elif k in (pygame.K_d, pygame.K_RIGHT):
            self.pos = (self.pos + 1) % 3
        elif k in (pygame.K_e, pygame.K_RETURN, pygame.K_SPACE):
            self.done = True
            audio.play("ui_select")
            return
        else:
            return
        audio.play("ui_move")

    def draw(self, surface, cx, y, t):
        for i, li in enumerate(self.idx):
            x = cx - 90 + i * 90
            r = pygame.Rect(x - 34, y, 68, 80)
            pygame.draw.rect(surface, OUT, r.inflate(6, 6))
            pygame.draw.rect(surface, (40, 44, 76) if i != self.pos else (78, 84, 128), r)
            text.draw(surface, LETTERS[li], r.center, "l", S.UI_GOLD if i == self.pos else S.UI_TEXT, 3, "center")
            if i == self.pos and int(t * 3) % 2 == 0:
                text.draw(surface, "▲", (r.centerx, r.y - 6), "b", S.UI_GOLD, 2, "midbottom")
                text.draw(surface, "▼", (r.centerx, r.bottom + 6), "b", S.UI_GOLD, 2, "midtop")


class ResultScene(Scene):
    def __init__(self, app, stage_id, world):
        super().__init__(app)
        self.stage_id = stage_id
        self.world = world
        self.summary = apply_clear(app.save, stage_id, world)
        recs = app.save.setdefault("rankings", {}).get(str(stage_id), [])
        self.entry = NameEntry(app.save.get("name")) if qualifies(recs, world.time) else None
        self.rank = None
        self._star_sounds = set()   # 별마다 '딩' 소리는 한 번만
        last = stage_id >= STAGE_COUNT
        items = []
        if last:
            items.append(("ending", "엔딩 보기", True))
        else:
            items.append(("next", "다음 스테이지", True))
        items += [("retry", "다시 하기", True), ("select", "스테이지 선택", True)]
        self.menu = widgets.Menu(items, 360, 52, 10, app.audio)
        app.save_game()

    def enter(self):
        self.app.audio.music("bgm_title")

    def _submit_name(self):
        sv = self.app.save
        sv["name"] = self.entry.name
        record = {"name": self.entry.name, "time": round(self.world.time, 1), "hp": self.world.player.hp}
        ranked, self.rank = add_record(sv["rankings"].get(str(self.stage_id), []), record)
        sv["rankings"][str(self.stage_id)] = ranked
        self.app.save_game()
        self.entry = None

    def handle_event(self, event):
        if self.entry is not None:
            self.entry.handle_event(event, self.app.audio)
            if self.entry.done:
                self._submit_name()
            return
        choice = self.menu.handle_event(event)
        app = self.app
        from src.scenes.play import PlayScene
        if choice == "next":
            app.reset_to(PlayScene(app, self.stage_id + 1))
        elif choice == "retry":
            app.reset_to(PlayScene(app, self.stage_id))
        elif choice == "select":
            from src.scenes.stage_select import StageSelectScene
            app.reset_to(StageSelectScene(app))
        elif choice == "ending":
            app.reset_to(EndingScene(app))

    def draw(self, surface):
        draw_backdrop(surface, self.t)
        s = self.summary
        panel = widgets.stone_panel(760, 600)
        r = panel.get_rect(center=(W // 2, H // 2 + 30))
        surface.blit(panel, r)
        widgets.plank(surface, W // 2, r.y - 34, f"STAGE {self.stage_id} 클리어!", 420)
        self._draw_stars(surface, r.y + 84, s["stars"])
        lines = [
            (f"클리어 시간  {format_time(s['time'])}" + ("  (최고 기록!)" if s["new_best"] else ""), S.UI_TEXT),
            (f"남은 HP  {s['hp']} / {s['max_hp']}", S.UI_TEXT),
            (f"기준 시간 {format_time(s['par'])} 안 + HP 그대로 = 별 3개", S.UI_DIM),
        ]
        if s["gained"]:
            lines.append(("새 밈 능력: " + ", ".join(SKILLS[g].name for g in s["gained"]), S.UI_GOLD))
        if s["bonus"]:
            lines.append((f"별 3개 보너스! 밈 능력 '{SKILLS[s['bonus']].name}' 획득", S.UI_GOLD))
        for cid in s.get("cards", []):
            lines.append((f"짤 카드 발견: {CARDS[cid][0]}", (255, 150, 200)))
        for aid in s["achievements"]:
            lines.append((f"업적 달성: {ACH.NAMES[aid]}", S.UI_GREEN))
        for i, (line, col) in enumerate(lines):   # 별 다음에 한 줄씩 아래에서 떠오름
            k = anim.ease_out_cubic((self.t - 1.2 - i * 0.12) / 0.3)
            if k <= 0:
                continue
            label = text.render(line, "m", col, 2)
            anim.blit_alpha(surface, label, label.get_rect(midtop=(W // 2, r.y + 130 + i * 30 + (1 - k) * 14)), 255 * k)
        y = r.y + 142 + len(lines) * 30
        if self.entry is not None:
            text.draw(surface, "랭킹 진입! 이니셜을 입력하세요", (W // 2, y), "b", S.UI_GOLD, 2, "midtop")
            self.entry.draw(surface, W // 2, y + 60, self.t)
            widgets.key_hints(surface, W // 2, r.bottom - 40, [("W S", "글자"), ("A D", "자리"), ("E", "확정")])
        else:
            if self.rank:
                text.draw(surface, f"이 스테이지 랭킹 {self.rank}위!", (W // 2, y), "b", S.UI_GOLD, 2, "midtop")
            self.menu.draw(surface, W // 2, max(y + 40, r.bottom - 200), self.t)


    STAR = [(0, -26), (8, -8), (28, -6), (13, 7), (17, 27), (0, 16), (-17, 27), (-13, 7), (-28, -6), (-8, -8)]

    def _draw_stars(self, surface, cy, earned):
        """별 3개: 받은 별은 하나씩 크게 튀어나오며 '딩' 소리와 반짝이."""
        for i in range(3):
            cx = W // 2 - 90 + i * 90
            back = [(cx + x + 3, cy + y + 3) for x, y in self.STAR]
            pygame.draw.polygon(surface, OUT, back)
            pygame.draw.polygon(surface, (60, 62, 80), [(cx + x, cy + y) for x, y in self.STAR])
            if i >= earned:
                continue
            start = 0.35 + i * 0.32
            age = self.t - start
            if age <= 0:
                continue
            if i not in self._star_sounds:
                self._star_sounds.add(i)
                self.app.audio.play("pickup")
            k = anim.ease_out_back(age / 0.3, 2.5) * (1 + 0.06 * math.sin(self.t * 5 + i))  # 튀어나온 뒤 숨쉬듯
            spin = (1 - anim.clamp01(age / 0.3)) * 90
            pts = []
            for x, y in self.STAR:
                a = math.radians(spin)
                rx, ry = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
                pts.append((cx + rx * k, cy + ry * k))
            pygame.draw.polygon(surface, (255, 210, 60), pts)
            pygame.draw.polygon(surface, (255, 245, 180), pts, 2)
            if 0.2 < age < 0.65:   # 반짝이 줄기
                f = (age - 0.2) / 0.45
                for j in range(8):
                    a = j * math.tau / 8
                    r0, r1 = 30 + 30 * f, 38 + 40 * f
                    pygame.draw.line(surface, (255, 240, 160),
                                     (cx + math.cos(a) * r0, cy + math.sin(a) * r0),
                                     (cx + math.cos(a) * r1, cy + math.sin(a) * r1), 3)


class GameOverScene(Scene):
    """WASTED: 화면을 흑백으로 바꾸고 다시 하기."""

    def __init__(self, app, stage_id, reason, snapshot):
        super().__init__(app)
        self.stage_id = stage_id
        self.reason = reason
        self.snapshot = pygame.transform.grayscale(snapshot) if hasattr(pygame.transform, "grayscale") else snapshot
        stats = app.save.setdefault("stats", {})
        stats["deaths"] = stats.get("deaths", 0) + 1
        self.new_ach = ACH.check(app.save)
        app.save_game()
        self.menu = widgets.Menu([("retry", "다시 하기", True), ("select", "스테이지 선택", True),
                                  ("title", "타이틀로", True)], 340, 52, 10, app.audio)

    def enter(self):
        self.app.audio.stop_music()

    def handle_event(self, event):
        if self.t < 0.6:
            return
        choice = self.menu.handle_event(event)
        app = self.app
        if choice == "retry":
            from src.scenes.play import PlayScene
            app.reset_to(PlayScene(app, self.stage_id))
        elif choice == "select":
            from src.scenes.stage_select import StageSelectScene
            app.reset_to(StageSelectScene(app))
        elif choice == "title":
            from src.scenes.title import TitleScene
            app.reset_to(TitleScene(app))

    def draw(self, surface):
        surface.blit(self.snapshot, (0, 0))
        widgets.dim(surface, 120)
        band = pygame.Surface((W, 150), pygame.SRCALPHA)
        band.fill((0, 0, 0, 200))
        surface.blit(band, (0, 150))
        # WASTED: 크게 쾅 찍히며 줄어들고, 처음 잠깐 흔들린다
        k = anim.ease_out_cubic(self.t / 0.35)
        label = anim.scaled(text.render("WASTED", "l", (200, 30, 40), 7, outline=(20, 0, 0)), 2.2 - 1.2 * k)
        shake = int(math.sin(self.t * 70) * 8 * (1 - anim.clamp01((self.t - 0.3) / 0.3))) if self.t > 0.3 else 0
        anim.blit_alpha(surface, label, label.get_rect(center=(W // 2 + shake, 225)), 255 * anim.clamp01(self.t / 0.15))
        reason = text.render(self.reason, "b", S.UI_TEXT, 2, outline=OUT)
        anim.blit_alpha(surface, reason, reason.get_rect(midtop=(W // 2, 330)), 255 * anim.clamp01((self.t - 0.4) / 0.3))
        for i, aid in enumerate(self.new_ach):
            text.draw(surface, f"업적 달성: {ACH.NAMES[aid]}", (W // 2, 370 + i * 28), "b", S.UI_GREEN, 2, "midtop")
        if self.t >= 0.6:
            self.menu.draw(surface, W // 2, 440, self.t)


class EndingScene(Scene):
    """구출 성공 엔딩 + 전체 기록 + 제작진."""

    def __init__(self, app):
        super().__init__(app)
        sv = app.save
        times = [sv.get("best_time", {}).get(str(i)) for i in range(1, STAGE_COUNT + 1)]
        self.total = sum(times) if all(t is not None for t in times) else None
        self.entry = None
        self.rank = None
        if self.total is not None:
            recs = sv.setdefault("rankings", {}).get("total", [])
            if qualifies(recs, self.total):
                self.entry = NameEntry(sv.get("name"))
        app.save_game()

    def enter(self):
        self.app.audio.music("bgm_title")

    def handle_event(self, event):
        if self.entry is not None:
            self.entry.handle_event(event, self.app.audio)
            if self.entry.done:
                sv = self.app.save
                rec = {"name": self.entry.name, "time": round(self.total, 1)}
                sv["rankings"]["total"], self.rank = add_record(sv["rankings"].get("total", []), rec)
                self.app.save_game()
                self.entry = None
            return
        if self.t > 1.0 and (event.type == pygame.KEYDOWN or event.type == pygame.MOUSEBUTTONDOWN):
            from src.scenes.title import TitleScene
            self.app.reset_to(TitleScene(self.app))

    def draw(self, surface):
        draw_backdrop(surface, self.t)
        a = self.app.assets
        f = int(self.t * 4) % 4
        surface.blit(a.player_frames[0][f if self.t % 4 < 2 else 0], (W // 2 - 70, 120))
        surface.blit(a.girl_frames[f if self.t % 4 < 2 else 0], (W // 2 + 22, 120))
        text.draw(surface, "♥", (W // 2, 130 + int(abs((self.t * 2) % 2 - 1) * 10)), "l", (255, 110, 150), 3, "midtop")
        text.draw(surface, "구출 성공!", (W // 2, 240), "l", S.UI_GOLD, 4, "midtop", outline=(42, 22, 12))
        text.draw(surface, "흑곰과 여자친구는 무사히 감옥을 벗어났다. 택시기사는… 미터기를 껐다.", (W // 2, 320), "m", S.UI_TEXT, 2, "midtop")
        if self.total is not None:
            text.draw(surface, f"전체 최고 기록 합계 {format_time(self.total)}", (W // 2, 360), "b", S.UI_TEXT, 2, "midtop")
        if self.entry is not None:
            text.draw(surface, "전체 랭킹 진입! 이니셜 입력", (W // 2, 400), "b", S.UI_GOLD, 2, "midtop")
            self.entry.draw(surface, W // 2, 444, self.t)
            return
        if self.rank:
            text.draw(surface, f"전체 랭킹 {self.rank}위!", (W // 2, 400), "b", S.UI_GOLD, 2, "midtop")
        credits = ["만든 사람들", "김태건 — 메인 기획 · 간수 감지(시야)", "양다니엘 — 메인 개발 · BFS 추격 · 함정 · 상호작용",
                   "서혜인 — 메인 디자인 · 애니메이션 · 간수 FSM", "이예나 — UI · 사운드 · 저장/랭킹"]
        for i, line in enumerate(credits):
            text.draw(surface, line, (W // 2, 452 + i * 34), "b" if i == 0 else "m", S.UI_GOLD if i == 0 else S.UI_DIM, 2, "midtop")
        if self.t > 1.0:
            text.draw(surface, "아무 키나 눌러 타이틀로", (W // 2, H - 30), "s", S.UI_DIM, 2, "midbottom")
