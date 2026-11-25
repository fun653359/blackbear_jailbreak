"""석벽 패널·버튼·메뉴 (일시정지 메뉴 시안 A '감옥 석벽 + 횃불' 스타일).

모든 장식은 도트 한 칸 = PIXEL(2)화면 픽셀로 그려 타일과 픽셀 크기를 맞춘다.
"""
import math

import pygame

from src import anim
from src.settings import PIXEL, UI_DIM, UI_GOLD, UI_TEXT
from src.ui import text

OUT = (8, 9, 18)
MORTAR = (24, 27, 46)
STONES = [(74, 79, 110), (86, 91, 122), (66, 71, 100)]
_panel_cache = {}


def _shade(c, d):
    return tuple(max(0, min(255, v + d)) for v in c)


def _stone(lx, ly):
    row = ly // 6
    off = 6 if row % 2 else 0
    bx = (lx + off) // 12
    ix, iy = (lx + off) % 12, ly % 6
    h = (row * 73856093 ^ bx * 19349663) & 0xFFFF
    tone = STONES[h % 3]
    if iy == 5 or ix == 11:
        return MORTAR
    if iy == 0 or ix == 0:
        return _shade(tone, 20)
    if iy == 4:
        return _shade(tone, -14)
    return tone


def stone_panel(w, h, frame=12):
    """w×h(화면 픽셀) 석벽 패널. 크기별로 한 번만 만들어 캐시."""
    key = (w, h, frame)
    if key in _panel_cache:
        return _panel_cache[key]
    nw, nh = w // PIXEL, h // PIXEL
    native = pygame.Surface((nw, nh), pygame.SRCALPHA)
    native.fill((20, 24, 46))
    px = pygame.PixelArray(native)
    for y in range(nh):
        for x in range(nw):
            d = min(x, y, nw - 1 - x, nh - 1 - y)
            if d == 0 or d == frame - 1:
                px[x, y] = OUT
            elif d < frame - 1:
                px[x, y] = _stone(x, y)
            elif d in (frame, frame + 1):
                px[x, y] = (12, 14, 30) if (x < frame + 2 or y < frame + 2) else (31, 36, 68)
    del px
    # 쇠 모서리 리벳
    for cx, cy in ((3, 3), (nw - 6, 3), (3, nh - 6), (nw - 6, nh - 6)):
        pygame.draw.rect(native, OUT, (cx - 1, cy - 1, 5, 5))
        pygame.draw.rect(native, (141, 146, 168), (cx, cy, 3, 3))
        native.set_at((cx, cy), (214, 218, 236))
    surf = pygame.transform.scale(native, (nw * PIXEL, nh * PIXEL))
    _panel_cache[key] = surf
    return surf


def plank(surface, center_x, top, title, width=None):
    """나무 간판 + 큰 제목."""
    label = text.render(title, "l", (255, 233, 176), 3, outline=(42, 22, 12))
    w = width or label.get_width() + 64
    h = label.get_height() + 22
    r = pygame.Rect(0, 0, w, h)
    r.midtop = (center_x, top)
    pygame.draw.rect(surface, (42, 22, 12), r)
    inner = r.inflate(-4, -4)
    pygame.draw.rect(surface, (122, 74, 42), inner)
    pygame.draw.rect(surface, (168, 108, 62), (inner.x, inner.y, inner.w, 2))
    pygame.draw.rect(surface, (86, 50, 27), (inner.x, inner.bottom - 4, inner.w, 4))
    for i in range(inner.x + 10, inner.right - 10, 26):
        pygame.draw.rect(surface, (98, 57, 32), (i, inner.y + 10 + (i // 26) % 3 * 6, 14, 2))
    for nx in (r.x + 12, r.right - 18):
        pygame.draw.rect(surface, (141, 146, 168), (nx, r.centery - 3, 6, 6))
    surface.blit(label, label.get_rect(center=(r.centerx, r.centery)))
    return r


def button(surface, rect, label, selected=False, icon=None, enabled=True, hint=None):
    """돌판 버튼. selected면 횃불색 테두리."""
    x, y, w, h = rect
    if selected:
        glow = pygame.Rect(rect).inflate(10, 10)
        pygame.draw.rect(surface, (255, 106, 0), glow, 2)
        pygame.draw.rect(surface, (255, 176, 46), pygame.Rect(rect).inflate(4, 4))
        face, hi, lo = (78, 84, 128), (112, 120, 172), (48, 52, 84)
    else:
        pygame.draw.rect(surface, OUT, pygame.Rect(rect).inflate(2, 2))
        face, hi, lo = (54, 59, 92), (80, 86, 128), (34, 38, 62)
    if not enabled:
        face, hi, lo = (40, 42, 58), (52, 54, 72), (30, 30, 44)
    pygame.draw.rect(surface, face, rect)
    pygame.draw.rect(surface, hi, (x, y, w, 4))
    pygame.draw.rect(surface, lo, (x, y + h - 6, w, 6))
    tx = x + 20
    if icon is not None:
        box = pygame.Rect(x + 12, y + (h - 40) // 2, 40, 40)
        pygame.draw.rect(surface, OUT, box)
        pygame.draw.rect(surface, (28, 32, 56), box.inflate(-4, -4))
        surface.blit(icon, icon.get_rect(center=box.center))
        tx = box.right + 14
    color = (255, 227, 107) if selected else (UI_TEXT if enabled else (110, 112, 130))
    text.draw(surface, label, (tx, y + h // 2 - 1), "m", color, 2, "midleft", shadow=OUT)
    if hint:
        text.draw(surface, hint, (x + w - 16, y + h // 2), "s", UI_DIM, 2, "midright")


def keycap(surface, x, y, label):
    """작은 키보드 키 모양. 오른쪽 끝 x를 돌려준다."""
    t = text.render(label, "s", (230, 232, 244), 2)
    w = max(26, t.get_width() + 14)
    r = pygame.Rect(x, y, w, 26)
    pygame.draw.rect(surface, OUT, r)
    pygame.draw.rect(surface, (64, 70, 104), r.inflate(-4, -4))
    pygame.draw.rect(surface, (98, 105, 146), (r.x + 2, r.y + 2, r.w - 4, 2))
    surface.blit(t, t.get_rect(center=(r.centerx, r.centery)))
    return r.right


def key_hints(surface, center_x, y, pairs):
    """[(키, 설명), ...]를 가운데 정렬로 그린다."""
    parts = []
    total = 0
    for k, desc in pairs:
        kw = max(26, text.size(k, "s")[0] + 14)
        dw = text.size(desc, "s")[0]
        parts.append((k, desc, kw, dw))
        total += kw + 8 + dw + 24
    x = center_x - total // 2
    for k, desc, kw, dw in parts:
        keycap(surface, x, y, k)
        text.draw(surface, desc, (x + kw + 8, y + 13), "s", UI_DIM, 2, "midleft")
        x += kw + 8 + dw + 24


def dim(surface, alpha=150):
    shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    shade.fill((0, 0, 0, alpha))
    surface.blit(shade, (0, 0))


def flame(surface, x, y, t, scale=PIXEL):
    """횃불 불꽃 (절차적 도트, 시안 A와 같은 모양)."""
    w, h = 14, 22
    for j in range(h):
        tt = j / (h - 1)
        r = 6.8 * (tt ** 0.7) * (1 - max(0, tt - 0.78) * 2.6)
        sway = round(math.sin(tt * 6.0 + t * 9) * 1.4 * (1 - tt))
        for i in range(w):
            d = abs(i + 0.5 - w / 2 - sway)
            if d < r * 0.38 and tt > 0.45:
                c = (255, 241, 168)
            elif d < r * 0.7 and tt > 0.22:
                c = (255, 176, 46)
            elif d < r:
                c = (255, 106, 0)
            else:
                continue
            surface.fill(c, (x + i * scale, y + j * scale, scale, scale))


class Menu:
    """세로 버튼 메뉴. W/S·↑/↓ 이동, E·Enter·Space 선택, 마우스 클릭도 됨.

    items: [(id, 글자, 사용가능)]  → handle_event가 고른 id를 돌려준다.
    """

    def __init__(self, items, width=420, height=58, gap=14, audio=None, icons=None):
        self.items = items
        self.index = next((i for i, it in enumerate(items) if it[2]), 0)
        self.width, self.height, self.gap = width, height, gap
        self.rects = []
        self.audio = audio
        self.icons = icons or {}
        self._k = [0.0] * len(items)   # 고른 버튼이 오른쪽으로 살짝 나오는 정도 (0~1)
        self._born = None              # 처음 그린 시각: 버튼이 하나씩 미끄러져 들어온다
        self._last_t = None

    def _move(self, d):
        n = len(self.items)
        for _ in range(n):
            self.index = (self.index + d) % n
            if self.items[self.index][2]:
                break
        if self.audio:
            self.audio.play("ui_move")

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_w, pygame.K_UP):
                self._move(-1)
            elif event.key in (pygame.K_s, pygame.K_DOWN):
                self._move(1)
            elif event.key in (pygame.K_e, pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                return self._choose()
        elif event.type == pygame.MOUSEMOTION:
            for i, r in enumerate(self.rects):
                if r.collidepoint(event.pos) and self.items[i][2] and i != self.index:
                    self.index = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, r in enumerate(self.rects):
                if r.collidepoint(event.pos) and self.items[i][2]:
                    self.index = i
                    return self._choose()
        return None

    def _choose(self):
        if self.audio:
            self.audio.play("ui_select")
        return self.items[self.index][0]

    def total_height(self):
        return len(self.items) * (self.height + self.gap) - self.gap

    def draw(self, surface, center_x, top, t=0.0):
        if self._born is None:
            self._born = t
        dt = 0.0 if self._last_t is None else max(0.0, min(0.1, t - self._last_t))
        self._last_t = t
        if len(self._k) != len(self.items):
            self._k = [0.0] * len(self.items)
        self.rects = []
        x = center_x - self.width // 2
        for i, (item_id, label, enabled) in enumerate(self.items):
            r = pygame.Rect(x, top + i * (self.height + self.gap), self.width, self.height)
            self.rects.append(r)          # 클릭 판정은 원래 자리로
            sel = i == self.index
            self._k[i] += ((1.0 if sel else 0.0) - self._k[i]) * min(1.0, dt * 16)
            appear = (t - self._born - i * 0.05) / 0.35
            if appear <= 0:
                continue
            shown = r.move(int(12 * self._k[i]) - int((1 - anim.ease_out_back(appear)) * 80), 0)
            button(surface, shown, label, sel, self.icons.get(item_id), enabled)
            if sel:
                bob = int(math.sin(t * 8) * 3)
                self._cursor(surface, shown.x - 34 + bob, shown.centery)

    @staticmethod
    def _cursor(surface, x, cy):
        pts = [(x, cy - 9), (x + 16, cy), (x, cy + 9)]
        pygame.draw.polygon(surface, OUT, [(px + 2, py + 2) for px, py in pts])
        pygame.draw.polygon(surface, UI_GOLD, pts)
