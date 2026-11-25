"""게임 중 화면 정보 (피그마 2스테이지 화면 배치 기준).

위 왼쪽: 체력(흑곰 발바닥 5개) · 지금 할 일 한 줄 · 열쇠      위 오른쪽: 시간 · 메뉴 버튼
왼쪽 아래: 밈 능력 1·2·3 석판 (화면 전체를 덮던 하단 바 대신 — 게임 화면이 넓어짐)
보스전: 위 가운데에 보스 이름과 긴 체력 막대

애니메이션: 맞으면 HP 막대가 흔들리고 잃은 칸이 번쩍, 능력이 준비되면 칸이 반짝,
새 능력은 톡 튀어나오고, 알림은 위에서 미끄러져 내려온다. 보스 HP는 줄어든 만큼 흰 잔상이 천천히 따라온다.
"""
import math

import pygame

from src import anim
from src import settings as S
from src.settings import WINDOW_HEIGHT, WINDOW_WIDTH
from src.skills import SKILLS
from src.systems.scoring import format_time
from src.ui import text, widgets

OUT = (10, 10, 16)


class HUD:
    def __init__(self):
        self.vignette = _make_vignette(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.menu_rect = pygame.Rect(WINDOW_WIDTH - 140, 14, 128, 40)
        self._edge = None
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

    def draw(self, surface, world, assets, t, show_toasts=True, avoid=()):
        dt = 0.0 if self._last_t is None else max(0.0, min(0.1, t - self._last_t))
        self._last_t = t
        self._dt = dt
        self._track(world, dt)
        surface.blit(self.vignette, (0, 0))
        self._hp(surface, world)
        self._objective(surface, world, assets)
        self._menu(surface)
        self._timer(surface, world)
        self._skills(surface, world, assets)
        self._alert(surface, world, t)
        if show_toasts:
            self._toasts(surface, world, avoid)
        if world.taxi:
            self._boss_bar(surface, world)

    # ── 왼쪽 위: 체력(발바닥) · 지금 할 일 · 열쇠 ──
    def _hp(self, surface, world):
        p = world.player
        x0, y0 = 18, 16
        if self._hp_fx > 0:                           # 맞으면 발바닥 줄이 덜덜
            x0 += int(math.sin(self._hp_fx * 70) * 6 * (self._hp_fx / 0.45))
        for i in range(p.max_hp):
            x = x0 + i * 36
            if i < p.hp:
                img = widgets.paw(True)
                if self._heal_fx > 0 and i == p.hp - 1:   # 회복한 칸이 톡 커짐
                    img = anim.scaled(img, 1 + 0.4 * self._heal_fx / 0.4)
            elif self._hp_fx > 0 and i in self._lost:      # 방금 잃은 칸: 하얗게 번쩍이며 쪼그라듦
                k = self._hp_fx / 0.45
                img = anim.scaled(widgets.paw(False, flash=int(k * 10) % 2 == 0), 0.6 + 0.6 * k)
            else:
                img = widgets.paw(False)
            surface.blit(img, img.get_rect(center=(x + 15, y0 + 15)))

    def _objective(self, surface, world, assets):
        goal = world.current_goal()
        label = text.render(goal, "b", S.UI_TEXT, 2, outline=OUT)
        strip = _fade_strip(label.get_width() + 70, label.get_height() + 10)
        surface.blit(strip, (8, 54))
        pin = widgets.pixel_icon([".OOO.", "O###O", "O#O#O", "O###O", ".O#O.", "..O.."],
                                 {"O": (20, 10, 8), "#": S.UI_GOLD}, 3)
        surface.blit(pin, (18, 58))
        surface.blit(label, (42, 59))
        x = 20
        for i in range(world.keys_held):
            icon = assets.key_icon
            if self._key_fx > 0 and i == world.keys_held - 1:   # 방금 얻은 열쇠가 톡
                icon = anim.scaled(icon, anim.pop(0.35 - self._key_fx, 0.35, 1.7))
            surface.blit(icon, icon.get_rect(center=(x + assets.key_icon.get_width() // 2,
                                                     104 + assets.key_icon.get_height() // 2)))
            x += 30
        if world.keys_held:
            text.draw(surface, f"×{world.keys_held}", (x + 4, 108), "b", S.UI_GOLD, 2, outline=OUT)

    # ── 오른쪽 위: 시간 · 메뉴 ──
    def _menu(self, surface):
        """오른쪽 위 작은 'ESC 메뉴' 안내 (마우스로 눌러도 됨). 웹 버튼처럼 보이던 상자 대신."""
        r = self.menu_rect
        hover = r.collidepoint(pygame.mouse.get_pos())
        layer = pygame.Surface(r.size, pygame.SRCALPHA)
        right = widgets.keycap(layer, 0, (r.h - 26) // 2, "ESC")
        text.draw(layer, "메뉴", (right + 8, r.h // 2), "b", S.UI_GOLD if hover else S.UI_TEXT, 2, "midleft", outline=OUT)
        anim.blit_alpha(surface, layer, r, 255 if hover else 170)

    def _timer(self, surface, world):
        label = text.render(format_time(world.time), "b", S.UI_TEXT, 2, outline=OUT)
        surface.blit(label, label.get_rect(midright=(self.menu_rect.x - 14, self.menu_rect.centery)))

    # ── 왼쪽 아래: 밈 능력 석판 ──
    def _skills(self, surface, world, assets):
        """가벼운 반투명 받침 위에 능력 칸 3개 (메뉴용 석벽 틀은 게임 화면엔 무거워서 뺐다)."""
        pitch, size = 116, 60
        pr = pygame.Rect(12, WINDOW_HEIGHT - 116, 3 * pitch + 12, 104)
        widgets.callout(surface, pr, 170)
        for i in range(3):
            cx = pr.x + 6 + pitch * i + pitch // 2
            r = pygame.Rect(0, 0, size, size)
            r.midtop = (cx, pr.y + 12)
            fx_t, fx_kind = self._slot_fx[i]
            if fx_kind == "press" and fx_t > 0:            # 쓰면 칸이 꾹 눌림
                r.y += int(5 * fx_t / 0.15)
            pygame.draw.rect(surface, OUT, r.inflate(6, 6))
            pygame.draw.rect(surface, (22, 24, 46), r)
            pygame.draw.rect(surface, (10, 12, 26), (r.x, r.y, r.w, 4))
            sid = world.equipped[i] if i < len(world.equipped) else None
            if sid:
                icon = assets.skill_icons[sid]
                if fx_kind == "new" and fx_t > 0:          # 새 능력: 톡 튀어나옴
                    icon = anim.scaled(icon, anim.pop(0.45 - fx_t, 0.45, 1.8))
                surface.blit(icon, icon.get_rect(center=r.center))
                cd = world.cooldowns.get(sid, 0)
                if sid in world.sealed:
                    pygame.draw.line(surface, S.UI_RED, r.topleft, r.bottomright, 6)
                    pygame.draw.line(surface, S.UI_RED, r.topright, r.bottomleft, 6)
                elif cd > 0:                                # 쿨타임: 시계 방향으로 걷히는 그늘
                    _pie_shade(surface, r, cd / SKILLS[sid].cooldown)
                    text.draw(surface, f"{cd:.0f}", r.center, "l", (255, 255, 255), 2, "center", outline=OUT)
                name = SKILLS[sid].name
            else:
                name = "빈 칸"
            if fx_kind in ("ready", "new") and fx_t > 0:   # 준비 완료: 하얗게 반짝 + 금테
                k = fx_t / (0.35 if fx_kind == "ready" else 0.45)
                flash = pygame.Surface(r.size, pygame.SRCALPHA)
                flash.fill((255, 255, 255, int(150 * k)))
                surface.blit(flash, r)
                pygame.draw.rect(surface, S.UI_GOLD, r.inflate(10 + int(10 * (1 - k)), 10 + int(10 * (1 - k))), 4)
            badge = pygame.Rect(r.x - 6, r.y - 6, 24, 26)       # 키 번호 배지
            pygame.draw.rect(surface, OUT, badge)
            pygame.draw.rect(surface, (64, 70, 104), badge.inflate(-4, -4))
            text.draw(surface, str(i + 1), badge.center, "s", S.UI_TEXT, 2, "center")
            text.draw(surface, name, (cx, r.bottom + 6), "s", S.UI_TEXT if sid else S.UI_DIM, 2, "midtop", shadow=OUT)
        p = world.player
        if p.invisible > 0:
            text.draw(surface, f"아싸 모드 {p.invisible:.1f}", (pr.right + 14, pr.centery), "b", (150, 230, 255), 2,
                      "midleft", outline=OUT)

    def _alert(self, surface, world, t):
        lvl = world.alert_level()
        if lvl == 0:
            return
        if lvl == 2:
            k = 0.5 + 0.5 * math.sin(t * 10)
            if self._edge is None:
                self._edge = _make_edge(WINDOW_WIDTH, WINDOW_HEIGHT)
            self._edge.set_alpha(int(150 + 100 * k))
            surface.blit(self._edge, (0, 0))
            label = text.render_display("발각! 도망쳐!", (255, 150, 140), (220, 40, 48), 3, outline=OUT)
            k = anim.pop(0.4 - self._alert_fx, 0.4, 1.6) * (1 + 0.05 * math.sin(t * 12))   # 쿵쿵 맥박
            label = anim.scaled(label, k)
            jx = int(math.sin(t * 50) * 2)
            surface.blit(label, label.get_rect(midtop=(WINDOW_WIDTH // 2 + jx, 14)))
        else:
            label = text.render("? 간수가 의심하는 중", "b", S.UI_GOLD, 2, outline=OUT)
            label = anim.rotated(anim.scaled(label, anim.pop(0.4 - self._alert_fx, 0.4, 1.4)), math.sin(t * 5) * 2)
            surface.blit(label, label.get_rect(midtop=(WINDOW_WIDTH // 2, 18)))

    def _toasts(self, surface, world, avoid=()):
        y = 112
        stack = []
        for msg, color, life, start in world.toasts:
            label = text.render(msg, "b", color, 2, outline=OUT)
            stack.append(label.get_rect(midtop=(WINDOW_WIDTH // 2, y)).inflate(28, 14))
            y += label.get_height() + 20
        if any(a.colliderect(b) for a in avoid for b in stack):    # 간수 머리 위 ?/! 를 가리면 화면 아래쪽으로
            y = WINDOW_HEIGHT - 190 - (y - 112)
        else:
            y = 112
        for msg, color, life, start in world.toasts:
            age = start - life
            slide = (1 - anim.ease_out_back(age / 0.3)) * -36     # 위에서 톡 내려옴
            fade = anim.clamp01(life / 0.3)                        # 끝날 때 흐려짐
            label = text.render(msg, "b", color, 2, outline=OUT)
            r = label.get_rect(midtop=(WINDOW_WIDTH // 2, y + slide))
            widgets.callout(surface, r.inflate(28, 14), int(220 * fade))
            anim.blit_alpha(surface, label, r, 255 * fade)
            y += r.h + 20

    # ── 아래 가운데: 보스 (다크소울처럼 화면 아래에 이름과 긴 체력 막대) ──
    def _boss_bar(self, surface, world):
        taxi = world.taxi
        w = 520
        r = pygame.Rect(0, WINDOW_HEIGHT - 40, w, 14)
        r.centerx = (380 + WINDOW_WIDTH) // 2 - 40
        name = text.render_display("택시기사", (255, 236, 200), (220, 200, 170), 2, outline=OUT)
        surface.blit(name, name.get_rect(bottomleft=(r.x, r.y - 6)))
        sub = "운행 종료" if taxi.state == "defeated" else f"{taxi.phase}페이즈 · {taxi.phase_name}"
        text.draw(surface, sub, (r.right, r.y - 8), "b", (220, 190, 170), 2, "bottomright", outline=OUT)
        pygame.draw.rect(surface, OUT, r.inflate(8, 8))
        pygame.draw.rect(surface, (40, 16, 14), r)
        k = max(0, taxi.hp) / S.TAXI_HP
        if self._boss_ghost is None or self._boss_ghost < k:
            self._boss_ghost = k
        hit = self._boss_ghost - k
        self._boss_ghost = max(k, self._boss_ghost - 0.7 * self._dt)   # 흰 잔상이 천천히 줄어든다
        pygame.draw.rect(surface, (255, 255, 255), (r.x, r.y, int(r.w * self._boss_ghost), r.h))
        if hit > 0.05:
            r = r.move(int(math.sin(self._last_t * 60) * 3), 0)  # 맞은 직후 덜덜
        col = {1: (214, 70, 52), 2: (230, 60, 44), 3: (246, 40, 40)}.get(taxi.phase, (214, 70, 52))   # 빨강 = 위험
        pygame.draw.rect(surface, col, (r.x, r.y, int(r.w * k), r.h))
        pygame.draw.rect(surface, tuple(min(255, c + 60) for c in col), (r.x, r.y, int(r.w * k), 4))
        bs = taxi.barrier_status() if taxi.state != "defeated" else None
        if bs and taxi.phase >= 2:                         # 남은 방벽 (서 있음 = 회색 블록, 무너짐 = 빈 칸)
            alive, total = bs
            lab = text.render("방벽", "s", (200, 200, 214), 2, outline=OUT)
            bx = r.x + name.get_width() + 18        # 이름 바로 오른쪽 (오른쪽 끝 페이즈 이름과 안 겹치게)
            by = r.y - 18
            surface.blit(lab, lab.get_rect(midleft=(bx, by)))
            for i in range(total):
                cell = pygame.Rect(bx + lab.get_width() + 8 + i * 16, by - 6, 12, 12)
                pygame.draw.rect(surface, OUT, cell.inflate(4, 4))
                pygame.draw.rect(surface, (176, 176, 190) if i < alive else (46, 40, 44), cell)
        from src.entities.taxi import PHASE_START_HP
        for ph in (2, 3):                                  # 페이즈 경계 눈금
            x = r.x + int(r.w * PHASE_START_HP[ph] / S.TAXI_HP)
            pygame.draw.rect(surface, OUT, (x - 2, r.y - 4, 4, r.h + 8))


_strip_cache = {}


def _fade_strip(w, h):
    """글자 뒤 어두운 띠: 왼쪽은 진하고 오른쪽으로 갈수록 사라진다 (4px 계단)."""
    key = (w, h)
    surf = _strip_cache.get(key)
    if surf is None:
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        for x in range(0, w, 4):
            a = int(170 * (1 - x / w) ** 1.5)
            surf.fill((8, 10, 24, a), (x, 0, 4, h))
        _strip_cache[key] = surf
    return surf


def _pie_shade(surface, r, k):
    """쿨타임 그늘: 남은 비율 k만큼 12시부터 시계 방향 부채꼴."""
    if k <= 0:
        return
    layer = pygame.Surface(r.size, pygame.SRCALPHA)
    c = pygame.Vector2(r.w / 2, r.h / 2)
    R = r.w
    pts = [c]
    steps = max(2, int(24 * k))
    for i in range(steps + 1):
        a = -math.pi / 2 + math.tau * (1 - k) + math.tau * k * i / steps
        pts.append(c + pygame.Vector2(math.cos(a), math.sin(a)) * R)
    pygame.draw.polygon(layer, (0, 0, 0, 170), pts)
    surface.blit(layer, r)


def _make_edge(width, height):
    """발각: 화면 가장자리 빨간 비네트 (한 번만 만들어 둔다)."""
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    for i in range(0, 48, 4):
        a = int(110 * (1 - i / 48) ** 2)
        pygame.draw.rect(surf, (255, 30, 40, a), (i, i, width - 2 * i, height - 2 * i), 4)
    return surf


def _make_vignette(width, height):
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    depth = 110
    for i in range(depth):
        t = (depth - i) / depth
        alpha = int(70 * t * t)
        pygame.draw.rect(surf, (0, 0, 0, alpha), (i, i, width - 2 * i, height - 2 * i), 1)
    return surf
