"""결과 화면 (클리어 시간·남은 HP·별) + 랭킹 이니셜 입력, 게임 오버(WASTED), 엔딩."""
import copy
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
            letter = text.render_display(LETTERS[li], (255, 236, 160) if i == self.pos else (240, 240, 250),
                                         (232, 160, 60) if i == self.pos else (170, 174, 200), 4)
            surface.blit(letter, letter.get_rect(center=r.center))
            if i == self.pos and int(t * 3) % 2 == 0:
                text.draw(surface, "▲", (r.centerx, r.bottom + 6), "b", S.UI_GOLD, 2, "midtop")   # 고르는 자리


class ResultScene(Scene):
    def __init__(self, app, stage_id, world):
        super().__init__(app)
        self.stage_id = stage_id
        self.world = world
        cheated = getattr(world, "cheated", False)
        # 개발자 모드 치트를 쓴 판: 결과는 보여 주되 저장 데이터는 복사본에만 반영 (진짜 기록은 그대로)
        self.summary = apply_clear(copy.deepcopy(app.save) if cheated else app.save, stage_id, world)
        self.summary["cheated"] = cheated
        recs = app.save.setdefault("rankings", {}).get(str(stage_id), [])
        self.entry = NameEntry(app.save.get("name")) if qualifies(recs, world.time) and not cheated else None
        self.rank = None
        self._star_sounds = set()   # 별마다 '딩' 소리는 한 번만
        last = stage_id >= STAGE_COUNT
        items = []
        if last:
            items.append(("ending", "엔딩 보기", True))
        else:
            items.append(("next", "다음 스테이지", True))
        items += [("retry", "다시 하기", True), ("select", "스테이지 선택", True)]
        self.menu = widgets.Menu(items, 360, 40, 4, app.audio)
        self._rank_total = 0
        app.save_game()

    def enter(self):
        self.app.audio.music("bgm_title")

    def _submit_name(self):
        sv = self.app.save
        sv["name"] = self.entry.name
        record = {"name": self.entry.name, "time": round(self.world.time, 1), "hp": self.world.player.hp}
        ranked, self.rank = add_record(sv["rankings"].get(str(self.stage_id), []), record)
        self._rank_total = len(ranked)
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

    def _rewards(self):
        """보상 칩 목록: (아이콘, 작은 분류, 이름, 색)."""
        s = self.summary
        a = self.app.assets
        out = []
        for g in s["gained"]:
            out.append((a.skill_icons[g], "새 밈 능력", SKILLS[g].name, S.UI_GOLD))
        if s["bonus"]:
            out.append((a.skill_icons[s["bonus"]], "별 3개 보너스 능력", SKILLS[s["bonus"]].name, S.UI_GOLD))
        card = anim.scaled(a.card_big, 0.5)
        for cid in s.get("cards", []):
            out.append((card, "밈 짤 카드 (수집품)", CARDS[cid][0], (255, 160, 205)))
        medal = widgets.pixel_icon([".OO.OO.", ".O#O#O.", "..O#O..", ".OOOOO.", "O#####O", "O##O##O", "O#####O", ".OOOOO."],
                                   {"O": (30, 20, 4), "#": (255, 210, 70)}, 4)
        for aid in s["achievements"]:
            out.append((medal, "업적 달성", ACH.NAMES[aid], S.UI_GREEN))
        return out

    def draw(self, surface):
        """위에서부터: 별 → 시간(가운데 고정) → 작은 정보 한 줄 → 보상 칩 2칸 격자 → (패널 바닥에 붙은) 이니셜 입력 / 메뉴.
        보상이 몇 개든 패널 밖으로 넘치지 않게 칸을 고정해 둔다."""
        draw_backdrop(surface, self.t)
        s = self.summary
        panel = widgets.stone_panel(780, 590)
        r = panel.get_rect(center=(W // 2, H // 2 + 12))
        widgets.drop_shadow(surface, r)
        surface.blit(panel, r)
        widgets.plank(surface, W // 2, r.y - 34, f"STAGE {self.stage_id} 클리어!", 440)
        self._draw_stars(surface, r.y + 82, s["stars"])
        # 1) 클리어 시간: 크게, 화면 가운데에 고정 (글자끼리 안 붙게 한 자씩)
        k = anim.ease_out_back((self.t - 1.1) / 0.35)
        if k > 0:
            big = anim.scaled(_spaced_display(format_time(s["time"]), (255, 255, 255), (196, 200, 220), 4), min(1.0, k))
            br = big.get_rect(center=(W // 2, r.y + 162))
            surface.blit(big, br)
            if s["new_best"] and self.t > 1.35:            # 최고 기록: 시간 오른쪽에 작게 비스듬한 도장 (시간은 가운데 그대로)
                rib = text.render("최고 기록!", "s", (40, 24, 0), 2)
                tag = pygame.Surface((rib.get_width() + 16, rib.get_height() + 10), pygame.SRCALPHA)
                tag.fill(OUT)
                tag.fill(S.UI_GOLD, tag.get_rect().inflate(-4, -4))
                tag.blit(rib, rib.get_rect(center=tag.get_rect().center))
                tag = anim.rotated(anim.scaled(tag, anim.pop(self.t - 1.35, 0.25, 1.6)), 10)
                surface.blit(tag, tag.get_rect(midleft=(br.right + 14, br.centery - 10)))
        # 2) 작은 정보 한 줄 (랭킹은 기록이 2개 이상일 때만 — 첫 판 '1위'는 당연해서 뺌)
        if self.t > 1.3:
            info = [f"남은 HP  {s['hp']}/{s['max_hp']}", f"기준 시간  {format_time(s['par'])}"]
            if self.rank and self._rank_total > 1:
                info.append(f"랭킹  {self.rank}위 / {self._rank_total}")
            self._info_line(surface, r.y + 216, info)
        pygame.draw.rect(surface, (10, 12, 26), (r.x + 40, r.y + 242, r.w - 80, 2))
        # 3) 보상 칩: 같은 크기 칸, 2칸씩 (최대 4칸, 넘치면 마지막 칸에 '그 밖에 n개')
        chips = self._rewards()
        if len(chips) > 4:
            more = len(chips) - 3
            chips = chips[:3] + [(None, "그 밖에", f"{more}개 더 (업적 화면)", S.UI_TEXT)]
        cw, ch, gap = 330, 54, 14
        for i, (icon, cat, label, col) in enumerate(chips):
            kk = anim.ease_out_back((self.t - 1.5 - i * 0.15) / 0.3)
            if kk <= 0:
                continue
            row, colm = divmod(i, 2)
            alone = (i == len(chips) - 1 and len(chips) % 2 == 1)      # 홀수 개면 마지막 칸은 가운데
            x = W // 2 - cw // 2 if alone else W // 2 - cw - gap // 2 + colm * (cw + gap)
            cr = pygame.Rect(x, r.y + 256 + row * (ch + 8), cw, ch).move(0, int((1 - min(1.0, kk)) * 14))
            widgets.callout(surface, cr, 235)
            tx = cr.x + 16
            if icon is not None:
                ic = anim.scaled(icon, min(1.0, 36 / max(icon.get_height(), 1)))
                surface.blit(ic, ic.get_rect(center=(cr.x + 32, cr.centery)))
                tx = cr.x + 60
            text.draw(surface, cat, (tx, cr.y + 7), "s", (150, 154, 182), 2)          # 위: 작은 분류
            text.draw(surface, label, (tx, cr.y + 25), "b", col, 2, shadow=OUT)      # 아래: 이름 크게
        if s.get("cheated"):
            text.draw(surface, "개발자 모드로 한 판 — 기록은 저장하지 않았어요", (W // 2, r.y + 372), "s", S.UI_GOLD, 2, "midtop")
        # 4) 패널 바닥에 붙은 아래 칸: 이니셜 입력 또는 메뉴
        if self.entry is not None:
            top = r.bottom - 178
            text.draw(surface, "랭킹 진입! 이니셜을 입력하세요", (W // 2, top), "b", S.UI_GOLD, 2, "midtop")
            self.entry.draw(surface, W // 2, top + 38, self.t)
            widgets.key_hints(surface, W // 2, H - 36, [("W S · ↑↓", "글자"), ("A D · ←→", "자리"), ("E", "확정")])
        else:
            self.menu.draw(surface, W // 2, r.bottom - 34 - self.menu.total_height(), self.t)
            widgets.key_hints(surface, W // 2, H - 36, [("W S · ↑↓", "메뉴 고르기"), ("E", "선택")])

    def _info_line(self, surface, y, parts):
        """'남은 HP | 기준 시간 | 랭킹'을 가운데 정렬로, 사이에 얇은 세로줄."""
        imgs = [text.render(p, "s", S.UI_DIM, 2) for p in parts]
        total = sum(im.get_width() for im in imgs) + 40 * (len(imgs) - 1)
        x = W // 2 - total // 2
        for n, im in enumerate(imgs):
            surface.blit(im, im.get_rect(midleft=(x, y)))
            x += im.get_width()
            if n < len(imgs) - 1:
                pygame.draw.rect(surface, (60, 64, 96), (x + 19, y - 10, 2, 20))
                x += 40

    STAR = [(0, -26), (8, -8), (28, -6), (13, 7), (17, 27), (0, 16), (-17, 27), (-13, 7), (-28, -6), (-8, -8)]

    def _draw_stars(self, surface, cy, earned):
        """별 3개(도트): 받은 별은 하나씩 크게 튀어나오며 '딩' 소리와 반짝이."""
        for i in range(3):
            cx = W // 2 - 96 + i * 96
            empty = widgets.star_icon(False, 6)
            surface.blit(empty, empty.get_rect(center=(cx, cy)))
            if i >= earned:
                continue
            start = 0.35 + i * 0.32
            age = self.t - start
            if age <= 0:
                continue
            if i not in self._star_sounds:
                self._star_sounds.add(i)
                self.app.audio.play("pickup")
            k = anim.ease_out_back(age / 0.3, 2.5) * (1 + 0.05 * math.sin(self.t * 5 + i))  # 튀어나온 뒤 숨쉬듯
            star = anim.scaled(widgets.star_icon(True, 6), max(0.05, k))
            surface.blit(star, star.get_rect(center=(cx, cy)))
            if 0.2 < age < 0.65:   # 반짝이 줄기 (4px 굵기)
                f = (age - 0.2) / 0.45
                for j in range(8):
                    a = j * math.tau / 8
                    r0, r1 = 34 + 30 * f, 42 + 40 * f
                    pygame.draw.line(surface, (255, 240, 160),
                                     (cx + math.cos(a) * r0, cy + math.sin(a) * r0),
                                     (cx + math.cos(a) * r1, cy + math.sin(a) * r1), 4)


class GameOverScene(Scene):
    """WASTED: 화면을 흑백으로 바꾸고 다시 하기."""

    def __init__(self, app, stage_id, reason, snapshot, from_death=False, boss_phase=1):
        super().__init__(app)
        self.stage_id = stage_id
        self.reason = reason
        self.from_death = from_death      # 플레이 화면에서 이미 WASTED가 떠 있음 → 이어서 보여 주기만
        if from_death or not hasattr(pygame.transform, "grayscale"):
            self.snapshot = snapshot          # 이미 흑백 + 빨간 WASTED
        else:
            self.snapshot = pygame.transform.grayscale(snapshot)
        stats = app.save.setdefault("stats", {})
        stats["deaths"] = stats.get("deaths", 0) + 1
        self.new_ach = ACH.check(app.save)
        app.save_game()
        self.boss_phase = boss_phase
        items = [("retry", "다시 하기", True)]
        if boss_phase > 1:        # 보스 체크포인트: 도달한 페이즈부터 (다크소울의 화톳불 느낌)
            items = [("checkpoint", f"{boss_phase}페이즈부터 다시", True), ("retry", "처음부터 다시", True)]
        many = len(items) > 1
        self.menu = widgets.Menu(items + [("select", "스테이지 선택", True), ("title", "타이틀로", True)],
                                 340, 40, 4, app.audio, style="text")    # 흑백 화면엔 상자 없는 글자 목록
        self.menu_top = 430 if many else 450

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
        elif choice == "checkpoint":
            from src.scenes.play import PlayScene
            app.reset_to(PlayScene(app, self.stage_id, boss_phase=self.boss_phase))
        elif choice == "select":
            from src.scenes.stage_select import StageSelectScene
            app.reset_to(StageSelectScene(app))
        elif choice == "title":
            from src.scenes.title import TitleScene
            app.reset_to(TitleScene(app))

    def draw(self, surface):
        surface.blit(self.snapshot, (0, 0))
        if self.from_death:   # 플레이 화면의 마지막 장면(흑백 + WASTED)을 그대로 이어서 메뉴만 띄움
            widgets.soft_band(surface, 300, 320, int(150 * anim.clamp01(self.t / 0.3)) // 10 * 10)   # 메뉴 뒤만 살짝 더 어둡게
            reason = text.render(self.reason, "b", S.UI_TEXT, 2, outline=OUT)
            anim.blit_alpha(surface, reason, reason.get_rect(midtop=(W // 2, 318)), 255 * anim.clamp01(self.t / 0.3))
            for i, aid in enumerate(self.new_ach):
                text.draw(surface, f"업적 달성: {ACH.NAMES[aid]}", (W // 2, 352 + i * 26), "b", S.UI_GREEN, 2, "midtop")
            if self.t >= 0.6:
                self.menu.draw(surface, W // 2, self.menu_top + 26 * len(self.new_ach), self.t)
            return
        widgets.dim(surface, 120)
        widgets.soft_band(surface, 124, 202, 180)
        # WASTED: 크게 쾅 찍히며 줄어들고, 처음 잠깐 흔들린다
        k = anim.ease_out_cubic(self.t / 0.35)
        label = anim.scaled(text.render_display("WASTED", (236, 56, 60), (150, 16, 24), 6, outline=(10, 0, 0)),
                            2.2 - 1.2 * k)
        shake = int(math.sin(self.t * 70) * 8 * (1 - anim.clamp01((self.t - 0.3) / 0.3))) if self.t > 0.3 else 0
        anim.blit_alpha(surface, label, label.get_rect(center=(W // 2 + shake, 225)), 255 * anim.clamp01(self.t / 0.15))
        reason = text.render(self.reason, "b", S.UI_TEXT, 2, outline=OUT)
        anim.blit_alpha(surface, reason, reason.get_rect(midtop=(W // 2, 330)), 255 * anim.clamp01((self.t - 0.4) / 0.3))
        for i, aid in enumerate(self.new_ach):
            text.draw(surface, f"업적 달성: {ACH.NAMES[aid]}", (W // 2, 370 + i * 28), "b", S.UI_GREEN, 2, "midtop")
        if self.t >= 0.6:
            self.menu.draw(surface, W // 2, self.menu_top, self.t)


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
        surface.blit(a.girl_frames[int(self.t * 2) % 2], (W // 2 + 22, 120))     # 정면 2장으로 숨쉬기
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


def _spaced_display(s, top, bottom, scale):
    """두꺼운 제목 글자를 한 자씩 찍어 붙인다 (통째로 그리면 외곽선끼리 붙어 '00:20.1'이 한 덩어리로 보임)."""
    imgs = [text.render_display(c, top, bottom, scale) for c in s]
    gap = -scale * 3                                   # 글자 여백(pad)만큼 겹치되 외곽선은 1칸 떨어지게
    w = sum(im.get_width() for im in imgs) + gap * (len(imgs) - 1)
    out = pygame.Surface((w, max(im.get_height() for im in imgs)), pygame.SRCALPHA)
    x = 0
    for im in imgs:
        out.blit(im, (x, 0))
        x += im.get_width() + gap
    return out
