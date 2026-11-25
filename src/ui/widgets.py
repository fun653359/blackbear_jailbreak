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
    """나무 간판 + 큰 제목 (두꺼운 2톤 제목 글꼴)."""
    label = text.render_display(title, (255, 240, 196), (240, 196, 120), 3, outline=(42, 22, 12))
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


_warm_cache = {}


def _warm_fill(w, h):
    """고른 버튼 안쪽: 왼쪽에서 횃불빛이 비치는 따뜻한 그라데이션 (4px 계단, 크기별 캐시)."""
    key = (w, h)
    surf = _warm_cache.get(key)
    if surf is None:
        surf = pygame.Surface((w, h))
        for x in range(0, w, 4):
            k = 1 - x / max(1, w)
            col = (int(40 + 86 * k * k), int(34 + 44 * k * k), int(48 + 6 * k))
            surf.fill(col, (x, 0, 4, h))
        _warm_cache[key] = surf
    return surf


def button(surface, rect, label, selected=False, icon=None, enabled=True, hint=None):
    """석벽에 파인 홈 같은 버튼 (패널과 같은 재질).
    고르면: 안쪽에 횃불빛이 번지고 글자가 금색, 모서리에 금색 괄호 — 크기·자리는 그대로."""
    x, y, w, h = rect
    r = pygame.Rect(rect)
    pygame.draw.rect(surface, OUT, r.inflate(4, 4))
    if selected and enabled:
        surface.blit(_warm_fill(w, h), r)
    else:
        pygame.draw.rect(surface, (24, 27, 50) if enabled else (20, 21, 34), r)
    pygame.draw.rect(surface, (10, 12, 26), (x, y, w, 4))              # 위쪽 그늘 (움푹 파인 느낌)
    pygame.draw.rect(surface, (58, 64, 102) if not selected else (170, 120, 70), (x, y + h - 2, w, 2))  # 아래 턱 빛
    if selected and enabled:                                          # 금색 모서리 괄호
        L = 12
        for cx, cy, sx, sy in ((x - 2, y - 2, 1, 1), (x + w + 1, y - 2, -1, 1),
                               (x - 2, y + h + 1, 1, -1), (x + w + 1, y + h + 1, -1, -1)):
            pygame.draw.rect(surface, UI_GOLD, (min(cx, cx + sx * L), cy - (2 if sy < 0 else 0), L, 4))
            pygame.draw.rect(surface, UI_GOLD, (cx - (2 if sx < 0 else 0), min(cy, cy + sy * L), 4, L))
    tx = x + 20
    if icon is not None:
        box = pygame.Rect(x + 12, y + (h - 40) // 2, 40, 40)
        pygame.draw.rect(surface, OUT, box)
        pygame.draw.rect(surface, (28, 32, 56), box.inflate(-4, -4))
        surface.blit(icon, icon.get_rect(center=box.center))
        tx = box.right + 14
    color = (255, 227, 107) if selected else (UI_TEXT if enabled else (92, 96, 120))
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

    def __init__(self, items, width=420, height=58, gap=14, audio=None, icons=None, style="text"):
        self.style = style            # "text" = 상자 없는 가운데 정렬 글자 + 발바닥 커서 (기본), "button" = 석판 버튼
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
            shown = r.move(-int((1 - anim.ease_out_back(appear)) * 80), 0)   # 들어올 때만 미끄러짐, 고르면 제자리
            if self.style == "text":
                col = UI_GOLD if sel else ((150, 154, 182) if enabled else (78, 80, 100))
                if sel:                                      # 고른 줄: 글자 뒤 반투명 띠가 양옆으로 사라진다
                    surface.blit(_select_band(self.width, min(self.height, 40)), _select_band(self.width, min(self.height, 40)).get_rect(center=shown.center))
                lab = text.render(label, "b", col, 2, outline=OUT)
                lr = lab.get_rect(center=shown.center)
                surface.blit(lab, lr)
                if sel:
                    bob = int(math.sin(t * 8) * 2)
                    p = paw(True, scale=2)
                    surface.blit(p, p.get_rect(midright=(lr.x - 14 - bob, lr.centery)))
                    surface.blit(p, p.get_rect(midleft=(lr.right + 14 + bob, lr.centery)))
                continue
            button(surface, shown, label, sel, self.icons.get(item_id), enabled)
            if sel:
                bob = int(math.sin(t * 8) * 2)
                self._cursor(surface, shown.x - 30 + bob, shown.centery)

    @staticmethod
    def _cursor(surface, x, cy):
        pts = [(x, cy - 9), (x + 16, cy), (x, cy + 9)]
        pygame.draw.polygon(surface, OUT, [(px + 2, py + 2) for px, py in pts])
        pygame.draw.polygon(surface, UI_GOLD, pts)


def pixel_icon(rows, palette, scale=3):
    """문자열 도트 그림 → Surface (캐시). rows: ['..#O..'], palette: {'#': 색, ...}, '.'은 투명."""
    key = (tuple(rows), tuple(sorted(palette.items())), scale)
    surf = _icon_cache.get(key)
    if surf is None:
        w, h = max(len(r) for r in rows), len(rows)
        native = pygame.Surface((w, h), pygame.SRCALPHA)
        for yy, row in enumerate(rows):
            for xx, ch in enumerate(row):
                if ch in palette:
                    native.set_at((xx, yy), palette[ch])
        surf = pygame.transform.scale(native, (w * scale, h * scale))
        _icon_cache[key] = surf
    return surf


_icon_cache = {}
PAW = ["..OO..OO..",
       ".O##OO##O.",
       "OO##OO##OO",
       "O#OO##OO#O",
       "OO.O##O.OO",
       ".O######O.",
       "O########O",
       "O########O",
       ".O######O.",
       "..OOOOOO.."]
STOPWATCH = ["..OOO..",
             "...O...",
             ".OOOOO.",
             "O#####O",
             "O###.#O",
             "O##..#O",
             "O#####O",
             ".OOOOO."]


def paw(full=True, flash=False, scale=3):
    """체력 한 칸 = 흑곰 발바닥 (꽉 참 / 빈 홈)."""
    if flash:
        pal = {"O": (40, 10, 14), "#": (255, 255, 255)}
    elif full:
        pal = {"O": (24, 8, 12), "#": (226, 64, 82)}
    else:
        pal = {"O": (16, 8, 12), "#": (58, 34, 44)}
    return pixel_icon(PAW, pal, scale)


def stopwatch(scale=3):
    return pixel_icon(STOPWATCH, {"O": (14, 14, 22), "#": (232, 226, 210)}, scale)


def callout(surface, rect, alpha=220):
    """알림·안내 상자 공통 모양: 짙은 남색 + 2px 외곽선 + 위쪽 빛 한 줄."""
    r = pygame.Rect(rect)
    box = pygame.Surface(r.size, pygame.SRCALPHA)
    box.fill((14, 16, 34, alpha))
    pygame.draw.rect(box, (8, 9, 18, alpha), box.get_rect(), 2)
    pygame.draw.rect(box, (72, 80, 124, alpha), (2, 2, r.w - 4, 2))
    surface.blit(box, r)


def drop_shadow(surface, rect, offset=6, alpha=120):
    """패널 아래 단단한 그림자 (오른쪽 아래로 offset px)."""
    sh = pygame.Surface(pygame.Rect(rect).size, pygame.SRCALPHA)
    sh.fill((0, 0, 8, alpha))
    surface.blit(sh, pygame.Rect(rect).move(offset, offset))


STAR = ["....O....",
        "...O#O...",
        "...O#O...",
        "OOOO##OOO",
        "O#######O",
        ".O#####O.",
        "..O###O..",
        ".O##O##O.",
        ".O#O.O#O.",
        ".OO...OO."]


def star_icon(full=True, scale=3):
    """도트 별 (다각형 대신 픽셀로: 다른 그림과 같은 굵기)."""
    pal = {"O": (40, 26, 6), "#": (255, 212, 70)} if full else {"O": (20, 20, 32), "#": (56, 58, 80)}
    return pixel_icon(STAR, pal, scale)


_band_cache = {}


def _select_band(w, h):
    """메뉴에서 고른 줄 뒤의 어두운 띠: 가운데 진하고 양 끝으로 사라진다 (4px 계단)."""
    key = (w, h)
    surf = _band_cache.get(key)
    if surf is None:
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        for x in range(0, w, 4):
            d = abs((x + 2) - w / 2) / (w / 2)
            a = int(150 * max(0.0, 1 - d * d))
            surf.fill((40, 30, 8, a), (x, 0, 4, h))
        surf.fill((255, 212, 90, 70), (w // 6, 0, w * 2 // 3, 2))
        surf.fill((255, 212, 90, 70), (w // 6, h - 2, w * 2 // 3, 2))
        _band_cache[key] = surf
    return surf


_BANDS = {}


def soft_band(surface, y, h, alpha, color=(0, 0, 0), fade=28):
    """가로 띠 — 위아래 가장자리가 4px 계단으로 스르르 사라진다 (딱 잘린 검은 상자 대신)."""
    key = (h, alpha, color, fade)
    img = _BANDS.get(key)
    if img is None:
        img = pygame.Surface((surface.get_width(), h), pygame.SRCALPHA)
        for yy in range(0, h, 4):
            edge = min(yy, h - 4 - yy)
            k = min(1.0, (edge + 4) / fade)
            img.fill((*color, int(alpha * k)), (0, yy, img.get_width(), 4))
        _BANDS[key] = img
    surface.blit(img, (0, y))
