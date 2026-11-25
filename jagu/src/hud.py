"""게임 중 화면 정보 (피그마 2스테이지 화면 배치 기준).

위 왼쪽: HP 막대 · 목표 · 열쇠      위 오른쪽: 메뉴 버튼
아래 바: 밈 능력 1·2·3 | 플레이 기록(플레이한 시간) | 스테이지

애니메이션: 맞으면 HP 막대가 흔들리고 잃은 칸이 번쩍, 능력이 준비되면 칸이 반짝,
새 능력은 톡 튀어나오고, 알림은 위에서 미끄러져 내려온다. 보스 HP는 줄어든 만큼 흰 잔상이 천천히 따라온다.
"""
import math

import pygame

from src import anim
from src import settings as S
from src.settings import HP_BAR_HEIGHT, HP_BAR_WIDTH, WINDOW_HEIGHT, WINDOW_WIDTH
from src.skills import SKILLS
from src.systems.scoring import format_time
from src.ui import text

OUT = (10, 10, 16)


class HUD:
    def __init__(self):
        self.vignette = _make_vignette(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.menu_rect = pygame.Rect(WINDOW_WIDTH - 150, 14, 134, 40)
        self.bar_h = 104
        # 애니메이션 상태 (이전 프레임 값과 비교해서 변화가 생기면 연출 시작)
        self._last_t = None
        self._prev_hp = None
        self._hp_fx = 0.0
        self._lost = range(0)
        self._heal_fx = 0.0
        self._prev_keys = 0
        self._key_fx = 0.0
        self._slot_prev = [(None, False)] * 3
        self._slot_fx = [[0.0, ""] for _ in range(3)]
        self._prev_alert = 0
        self._alert_fx = 0.0
        self._boss_ghost = None
        self._dt = 0.0

    def _track(self, world, dt):
        p = world.player
        if self._prev_hp is not None:
            if p.hp < self._prev_hp:
                self._hp_fx, self._lost = 0.45, range(p.hp, self._prev_hp)
            elif p.hp > self._prev_hp:
                self._heal_fx = 0.4
        self._prev_hp = p.hp
        if world.keys_held > self._prev_keys:
            self._key_fx = 0.35
        self._prev_keys = world.keys_held
        for i in range(3):
            sid = world.equipped[i] if i < len(world.equipped) else None
            ready = bool(sid) and world.cooldowns.get(sid, 0) <= 0 and sid not in world.sealed
            old_sid, old_ready = self._slot_prev[i]
            if sid and sid != old_sid:
                self._slot_fx[i] = [0.45, "new"]
            elif sid and old_ready and not ready:
                self._slot_fx[i] = [0.15, "press"]
            elif sid and not old_ready and ready:
                self._slot_fx[i] = [0.35, "ready"]
            self._slot_prev[i] = (sid, ready)
        lvl = world.alert_level()
        if lvl > self._prev_alert:
            self._alert_fx = 0.4
        self._prev_alert = lvl
        self._hp_fx = max(0.0, self._hp_fx - dt)
        self._heal_fx = max(0.0, self._heal_fx - dt)
        self._key_fx = max(0.0, self._key_fx - dt)
        self._alert_fx = max(0.0, self._alert_fx - dt)
        for fx in self._slot_fx:
            fx[0] = max(0.0, fx[0] - dt)

    def draw(self, surface, world, assets, t):
        dt = 0.0 if self._last_t is None else max(0.0, min(0.1, t - self._last_t))
        self._last_t = t
        self._dt = dt
        self._track(world, dt)
        surface.blit(self.vignette, (0, 0))
        self._hp(surface, world)
        self._objective(surface, world, assets)
        self._menu(surface)
        self._bottom_bar(surface, world, assets)
        self._alert(surface, world, t)
        self._toasts(surface, world)
        if world.taxi:
            self._boss_bar(surface, world)

    def _hp(self, surface, world):
        p = world.player
        bar = pygame.Rect(16, 14, HP_BAR_WIDTH, HP_BAR_HEIGHT)
        if self._hp_fx > 0:                           # 맞으면 막대가 덜덜
            bar.x += int(math.sin(self._hp_fx * 70) * 6 * (self._hp_fx / 0.45))
        pygame.draw.rect(surface, (28, 8, 10), bar.move(0, 2))
        pygame.draw.rect(surface, (60, 14, 18), bar)
        seg_w = (bar.w - 6) / p.max_hp
        for i in range(p.max_hp):
            r = pygame.Rect(bar.x + 3 + int(i * seg_w), bar.y + 3, int(seg_w) - 3, bar.h - 6)
            if i < p.hp:
                if self._heal_fx > 0 and i == p.hp - 1:   # 회복한 칸이 톡 커짐
                    r = r.inflate(int(8 * self._heal_fx / 0.4), int(8 * self._heal_fx / 0.4))
                pygame.draw.rect(surface, (214, 32, 38), r)
                pygame.draw.rect(surface, (255, 96, 96), (r.x, r.y, r.w, 4))
            elif self._hp_fx > 0 and i in self._lost:      # 방금 잃은 칸: 하얗게 번쩍이다 사라짐
                k = self._hp_fx / 0.45
                pygame.draw.rect(surface, (40, 10, 14), r)
                pygame.draw.rect(surface, (255, 255, 255) if int(k * 10) % 2 else (255, 140, 140),
                                 r.inflate(-int(r.w * (1 - k)), -int(r.h * (1 - k) * 0.5)))
            else:
                pygame.draw.rect(surface, (40, 10, 14), r)
        pygame.draw.rect(surface, (92, 16, 20), bar, 2)
        text.draw(surface, f"HP {p.hp}/{p.max_hp}", bar.center, "b", (255, 255, 255), 2, "center", outline=(60, 0, 0))

    def _objective(self, surface, world, assets):
        text.draw(surface, world.stage.objective, (18, 60), "m", S.UI_DIM, 2, outline=OUT)
        x = 18
        for i in range(world.keys_held):
            icon = assets.key_icon
            if self._key_fx > 0 and i == world.keys_held - 1:   # 방금 얻은 열쇠가 톡
                icon = anim.scaled(icon, anim.pop(0.35 - self._key_fx, 0.35, 1.7))
            surface.blit(icon, icon.get_rect(center=(x + assets.key_icon.get_width() // 2,
                                                     88 + assets.key_icon.get_height() // 2)))
            x += 30
        if world.keys_held:
            text.draw(surface, f"열쇠 ×{world.keys_held}", (x + 6, 94), "m", S.UI_GOLD, 2, outline=OUT)

    def _menu(self, surface):
        r = self.menu_rect
        hover = r.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(surface, OUT, r.inflate(4, 4))
        pygame.draw.rect(surface, (78, 84, 128) if hover else (54, 59, 92), r)
        pygame.draw.rect(surface, (80, 86, 128), (r.x, r.y, r.w, 3))
        for i in range(3):
            pygame.draw.rect(surface, S.UI_TEXT, (r.x + 12, r.y + 11 + i * 8, 18, 3))
        text.draw(surface, "메뉴", (r.x + 40, r.centery), "b", S.UI_TEXT, 2, "midleft")

    def _box(self, surface, rect, label, value, color=S.UI_TEXT):
        pygame.draw.rect(surface, OUT, rect.inflate(4, 4))
        pygame.draw.rect(surface, (58, 60, 76), rect)
        pygame.draw.rect(surface, (84, 88, 108), (rect.x, rect.y, rect.w, 3))
        text.draw(surface, label, (rect.x + 14, rect.y + 8), "s", S.UI_DIM, 2)
        text.draw(surface, value, (rect.x + 14, rect.bottom - 8), "b", color, 2, "bottomleft")

    def _bottom_bar(self, surface, world, assets):
        top = WINDOW_HEIGHT - self.bar_h
        bar = pygame.Surface((WINDOW_WIDTH, self.bar_h), pygame.SRCALPHA)
        bar.fill((30, 32, 42, 230))
        surface.blit(bar, (0, top))
        pygame.draw.rect(surface, (70, 74, 96), (0, top, WINDOW_WIDTH, 3))
        size, gap = 64, 22
        x0, y = 24, top + 6
        for i in range(3):
            r = pygame.Rect(x0 + i * (size + gap), y, size, size)
            fx_t, fx_kind = self._slot_fx[i]
            if fx_kind == "press" and fx_t > 0:            # 쓰면 칸이 꾹 눌림
                r.y += int(5 * fx_t / 0.15)
            pygame.draw.rect(surface, OUT, r.inflate(6, 6))
            pygame.draw.rect(surface, (64, 66, 80), r)
            sid = world.equipped[i] if i < len(world.equipped) else None
            if sid:
                icon = assets.skill_icons[sid]
                if fx_kind == "new" and fx_t > 0:          # 새 능력: 톡 튀어나옴
                    icon = anim.scaled(icon, anim.pop(0.45 - fx_t, 0.45, 1.8))
                surface.blit(icon, icon.get_rect(center=r.center))
                cd = world.cooldowns.get(sid, 0)
                if sid in world.sealed:
                    pygame.draw.line(surface, S.UI_RED, r.topleft, r.bottomright, 5)
                    pygame.draw.line(surface, S.UI_RED, r.topright, r.bottomleft, 5)
                elif cd > 0:
                    k = cd / SKILLS[sid].cooldown
                    shade = pygame.Surface((r.w, int(r.h * k)), pygame.SRCALPHA)
                    shade.fill((0, 0, 0, 170))
                    surface.blit(shade, (r.x, r.bottom - shade.get_height()))
                    text.draw(surface, f"{cd:.0f}", r.center, "l", (255, 255, 255), 2, "center", outline=OUT)
            if fx_kind in ("ready", "new") and fx_t > 0:   # 준비 완료: 하얗게 반짝 + 금테
                k = fx_t / (0.35 if fx_kind == "ready" else 0.45)
                flash = pygame.Surface(r.size, pygame.SRCALPHA)
                flash.fill((255, 255, 255, int(150 * k)))
                surface.blit(flash, r)
                pygame.draw.rect(surface, S.UI_GOLD, r.inflate(10 + int(10 * (1 - k)), 10 + int(10 * (1 - k))), 3)
            text.draw(surface, str(i + 1), (r.x + 4, r.y + 2), "b", S.UI_TEXT, 2, outline=OUT)
        names = [SKILLS[s].name if s else "빈 칸" for s in world.equipped[:3]]
        r_names = text.draw(surface, " · ".join(names), (x0, top + 74), "s", S.UI_DIM, 2, "topleft")
        # 능력 이름 줄이 길면 옆 상자를 그만큼 오른쪽으로 (겹쳐서 글자가 깨지던 문제)
        bx = max(x0 + 3 * (size + gap) + 30, r_names.right + 24)
        self._box(surface, pygame.Rect(bx, top + 16, 300, 70), "플레이 기록 (플레이한 시간)", format_time(world.time))
        st = world.stage
        self._box(surface, pygame.Rect(bx + 330, top + 16, 330, 70), f"STAGE {st.id}", st.name, S.UI_GOLD)
        p = world.player
        if p.invisible > 0:
            text.draw(surface, f"아싸 모드 {p.invisible:.1f}", (bx + 690, top + 40), "b", (150, 230, 255), 2, outline=OUT)

    def _alert(self, surface, world, t):
        lvl = world.alert_level()
        if lvl == 0:
            return
        if lvl == 2:
            k = 0.5 + 0.5 * math.sin(t * 10)
            edge = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            pygame.draw.rect(edge, (255, 40, 40, int(70 + 60 * k)), edge.get_rect(), 14)
            surface.blit(edge, (0, 0))
            label = text.render("!! 발각 — 도망쳐 !!", "b", S.UI_RED, 3, outline=OUT)
            k = anim.pop(0.4 - self._alert_fx, 0.4, 1.6) * (1 + 0.05 * math.sin(t * 12))   # 쿵쿵 맥박
            label = anim.scaled(label, k)
            jx = int(math.sin(t * 50) * 2)
            surface.blit(label, label.get_rect(midtop=(WINDOW_WIDTH // 2 + jx, 16)))
        else:
            label = text.render("? 간수가 의심하는 중", "b", S.UI_GOLD, 2, outline=OUT)
            label = anim.rotated(anim.scaled(label, anim.pop(0.4 - self._alert_fx, 0.4, 1.4)), math.sin(t * 5) * 2)
            surface.blit(label, label.get_rect(midtop=(WINDOW_WIDTH // 2, 18)))

    def _toasts(self, surface, world):
        y = 120
        for msg, color, life, start in world.toasts:
            age = start - life
            slide = (1 - anim.ease_out_back(age / 0.3)) * -36     # 위에서 톡 내려옴
            fade = anim.clamp01(life / 0.3)                        # 끝날 때 흐려짐
            label = text.render(msg, "b", color, 2, outline=OUT)
            r = label.get_rect(midtop=(WINDOW_WIDTH // 2, y + slide))
            box = pygame.Surface((r.w + 28, r.h + 12), pygame.SRCALPHA)
            box.fill((8, 10, 22, int(200 * fade)))
            surface.blit(box, (r.x - 14, r.y - 6))
            anim.blit_alpha(surface, label, r, 255 * fade)
            y += r.h + 18

    def _boss_bar(self, surface, world):
        taxi = world.taxi
        w = 340
        r = pygame.Rect(WINDOW_WIDTH // 2 - w // 2, 40, w, 20)
        pygame.draw.rect(surface, OUT, r.inflate(6, 6))
        pygame.draw.rect(surface, (50, 40, 10), r)
        k = max(0, taxi.hp) / S.TAXI_HP
        if self._boss_ghost is None or self._boss_ghost < k:
            self._boss_ghost = k
        hit = self._boss_ghost - k
        self._boss_ghost = max(k, self._boss_ghost - 0.7 * self._dt)   # 흰 잔상이 천천히 줄어든다
        pygame.draw.rect(surface, (255, 255, 255), (r.x, r.y, int(r.w * self._boss_ghost), r.h))
        if hit > 0.05:
            r = r.move(int(math.sin(self._last_t * 60) * 3), 0)  # 맞은 직후 덜덜
        pygame.draw.rect(surface, (255, 200, 40), (r.x, r.y, int(r.w * k), r.h))
        text.draw(surface, "택시기사", (r.centerx, r.y - 4), "b", (255, 230, 140), 2, "midbottom", outline=OUT)


def _make_vignette(width, height):
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    depth = 110
    for i in range(depth):
        t = (depth - i) / depth
        alpha = int(70 * t * t)
        pygame.draw.rect(surf, (0, 0, 0, alpha), (i, i, width - 2 * i, height - 2 * i), 1)
    return surf
