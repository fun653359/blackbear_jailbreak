"""열쇠·TV·함정·안내판.  — 담당: 양다니엘 (함정 로직, 사물 상호작용)

각 물체는 칸 좌표(tile)와 화면 그리기(draw)를 가진다.
플레이어와의 규칙(줍기, 밟기)은 src/world.py 에서 처리한다.
"""
import math
import random

import pygame

from src import anim
from src.settings import SPIKE_DOWN_TIME, SPIKE_UP_TIME, SPIKE_WARN_TIME, TILE_SIZE
from src.ui import text


def tile_center(tile):
    return pygame.Vector2((tile[0] + 0.5) * TILE_SIZE, (tile[1] + 0.5) * TILE_SIZE)


class KeyItem:
    label = "열쇠 줍기"

    def __init__(self, tile, image):
        self.tile = tile
        self.pos = tile_center(tile)
        self.image = image
        self.taken = False

    def draw(self, surface, camera, t):
        if self.taken:
            return
        bob = math.sin(t * 4 + self.tile[0]) * 4
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y + bob)
        r = int(19 + 4 * math.sin(t * 3))
        glow = pygame.Surface((56, 56), pygame.SRCALPHA)
        pygame.draw.circle(glow, (255, 220, 120, 60), (28, 28), r)
        surface.blit(glow, (sx - 28, sy - 28))
        img = anim.rotated(self.image, math.sin(t * 2.5) * 10)   # 살랑살랑
        surface.blit(img, img.get_rect(center=(sx, sy)))
        k = (t * 0.7 + self.tile[0] * 0.13) % 1.0                 # 가끔 반짝
        if k < 0.18:
            s = int(8 * math.sin(k / 0.18 * math.pi))
            px, py = sx + 12, sy - 10
            pygame.draw.line(surface, (255, 255, 230), (px - s, py), (px + s, py), 2)
            pygame.draw.line(surface, (255, 255, 230), (px, py - s), (px, py + s), 2)


class DoorGroup:
    """붙어 있는 잠긴 문 칸 묶음. 열쇠 1개로 한 번에 열린다."""
    label = "문 열기 (열쇠 1개)"

    def __init__(self, tiles):
        self.tiles = list(tiles)
        self.opened = False
        cx = sum(t[0] for t in tiles) / len(tiles)
        cy = sum(t[1] for t in tiles) / len(tiles)
        self.pos = pygame.Vector2((cx + 0.5) * TILE_SIZE, (cy + 0.5) * TILE_SIZE)

    def distance_to(self, point):
        return min(tile_center(t).distance_to(point) for t in self.tiles)


# ── TV 화면 그림: 원본 16×13 픽셀로 만들어 2배로 키운다 (그림의 화면 자리와 같은 크기) ──
SCREEN_RECT = (10, 22, 32, 26)    # TV 그림(64×64) 안의 화면 자리 (tools/make_art.py TV_SCREEN × 2)
_SCREENS = {}


def _scanlined(native):
    """홀수 줄을 어둡게 (브라운관 주사선) 하고 2배 확대."""
    for y in range(1, native.get_height(), 2):
        dark = pygame.Surface((native.get_width(), 1))
        dark.fill((150, 150, 150))
        native.blit(dark, (0, y), special_flags=pygame.BLEND_RGB_MULT)
    return pygame.transform.scale(native, (native.get_width() * 2, native.get_height() * 2))


def screen_frames():
    """지지직(8장), 빨간 지지직(가짜 단서, 4장), 컬러바(1장). 처음 한 번만 만든다."""
    if _SCREENS:
        return _SCREENS
    rnd = random.Random(11)
    w, h = 16, 13

    def noise(red=False):
        s = pygame.Surface((w, h))
        for y in range(h):
            for x in range(w):
                v = rnd.randint(40, 230)
                s.set_at((x, y), (min(255, v + 60), v // 4, v // 4) if red else (v, v, min(255, v + 14)))
        return _scanlined(s)

    _SCREENS["noise"] = [noise() for _ in range(8)]
    _SCREENS["red"] = [noise(True) for _ in range(4)]
    bars = pygame.Surface((w, h))
    cols = [(230, 230, 230), (230, 220, 40), (40, 220, 230), (40, 210, 60), (220, 40, 220), (220, 40, 40), (40, 40, 220)]
    for i, c in enumerate(cols):
        bars.fill(c, (i * w // len(cols), 0, w // len(cols) + 1, h - 3))
    for i in range(4):
        bars.fill((20 + i * 60,) * 3, (i * 4, h - 3, 4, 3))
    _SCREENS["bars"] = _scanlined(bars)
    glare = pygame.Surface((32, 26), pygame.SRCALPHA)
    for i in range(8):                      # 유리 반사: 왼쪽 위 비스듬한 빛줄기
        pygame.draw.line(glare, (255, 255, 255, 70 - i * 7), (4 + i, 2), (2, 4 + i))
    _SCREENS["glare"] = glare
    return _SCREENS


class TV:
    """진짜/가짜 TV. 가짜는 안테나가 꺾여 있고 캐비닛에 금·테이프, 화면이 가끔 빨갛게 번쩍 (관찰 단서).

    화면 내용은 매 프레임 그린다: 평소엔 지지직 ↔ 컬러바(채널 돌리는 중), 보는 중엔 채널 색으로 밝게,
    다 보고 나면 꺼짐. 크게 보이는 방송 장면은 src/broadcast.py.
    """

    def __init__(self, tile, fake, skill, frames, off_image):
        self.tile = tile
        self.pos = tile_center(tile)
        self.fake = fake
        self.skill = skill
        self.body = frames[0]
        self.off_image = off_image
        self.used = False
        self.watching = False   # 플레이어가 보는 중 (world가 켜고 끔)
        self.channel_color = (60, 255, 140)
        self.phase = (tile[0] * 0.37 + tile[1] * 0.71) % 1.0   # TV마다 채널 바뀌는 박자를 다르게

    @property
    def label(self):
        return "TV 시청"

    def _screen(self, t):
        sc = screen_frames()
        if self.watching:
            if self.fake:
                return sc["red"][int(t * 24) % 4]
            return None                               # 채널 색으로 직접 칠함
        k = (t * 0.25 + self.phase) % 1.0
        if self.fake and int(t * 1.3) % 3 == 0 and int(t * 10) % 2 == 0:
            return sc["red"][int(t * 12) % 4]         # 가짜만 가끔 빨갛게
        if 0.55 < k < 0.75:
            return sc["bars"]                         # 채널 돌리다 컬러바
        return sc["noise"][int(t * 14) % 8]

    def draw(self, surface, camera, t):
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        jitter = 0
        if not self.used:
            strength = 40 + 18 * math.sin(t * 7) + 10 * math.sin(t * 23)
            size = (90, 70)
            if self.watching:
                strength, size = 110 + 40 * math.sin(t * 20), (130, 100)
                jitter = 2 if int(t * 30) % 2 else -2
            glow = pygame.Surface(size, pygame.SRCALPHA)
            color = (255, 80, 80) if (self.watching and self.fake) else self.channel_color if self.watching \
                else (120, 230, 200)
            pygame.draw.ellipse(glow, color + (int(max(0, strength)),), glow.get_rect())
            surface.blit(glow, glow.get_rect(center=(sx, sy - 6)))
        img = self.off_image if self.used else self.body
        rect = img.get_rect(center=(sx + jitter, sy - 6))
        surface.blit(img, rect)
        if self.used:
            return
        ox, oy, w, h = SCREEN_RECT
        dest = (rect.x + ox, rect.y + oy)
        scr = self._screen(t)
        if scr is None:      # 보는 중: 채널 색 + 굴러가는 밝은 띠
            base = pygame.Surface((w, h))
            base.fill(self.channel_color)
            band = int((t * 40) % (h + 8)) - 4
            base.fill((255, 255, 255), (0, band, w, 4), special_flags=pygame.BLEND_RGB_ADD)
            for y in range(1, h, 2):
                base.fill((170, 170, 170), (0, y, w, 1), special_flags=pygame.BLEND_RGB_MULT)
            scr = base
        else:                # 굴러가는 밝은 띠 (옛날 TV 느낌)
            band = int((t * 30 + self.phase * 40) % (h + 10)) - 5
            scr = scr.copy()
            scr.fill((40, 40, 40), (0, band, w, 3), special_flags=pygame.BLEND_RGB_ADD)
        corner = pygame.Rect(0, 0, w, h)
        surface.blit(scr, dest, corner)
        for cx, cy in ((0, 0), (w - 2, 0), (0, h - 2), (w - 2, h - 2)):   # 둥근 모서리
            surface.fill((34, 34, 42), (dest[0] + cx, dest[1] + cy, 2, 2))
        surface.blit(screen_frames()["glare"], dest)


class HideSpot:
    """숨는 곳 (빨래 바구니). 칸 위에서 E → 쏙 들어가 간수 눈에 안 보인다. 다시 E로 나옴.
    들어가는 걸 쫓던 간수가 바로 앞까지 오면 들킨다 (추격 중인 간수는 마지막 본 자리로 오니까)."""
    label = "숨기"

    def __init__(self, tile, image):
        self.tile = tile
        self.pos = tile_center(tile)
        self.image = image
        self.occupied = False
        self.t_in = 0.0          # 들어간 지 몇 초 (들어갈 때 출렁)

    def draw(self, surface, camera, t):
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        img = self.image
        if self.occupied:
            wob = math.sin(self.t_in * 30) * 8 * max(0.0, 1 - self.t_in / 0.4)   # 쏙 들어간 직후 출렁
            if int(t * 0.5) % 4 == 0:
                wob += math.sin(t * 20) * 2                                    # 가끔 꼼지락
            img = anim.rotated(img, wob)
        rect = img.get_rect(midbottom=(sx, sy + TILE_SIZE // 2))
        surface.blit(img, rect)
        if self.occupied and int(t * 0.8) % 3 != 0:      # 바구니 틈으로 눈이 빼꼼
            ex, ey = rect.centerx, rect.y + 26
            look = int(math.sin(t * 1.7) * 3)
            for dx in (-6, 6):
                pygame.draw.rect(surface, (250, 250, 250), (ex + dx - 3, ey - 2, 6, 5))
                pygame.draw.rect(surface, (10, 10, 16), (ex + dx - 1 + look, ey - 1, 3, 3))


class MemeCard:
    """밈 짤 카드 (수집품). 줍으면 저장되고 업적·랭킹 화면의 '짤 도감'에 채워진다."""
    label = "짤 카드 줍기"

    def __init__(self, tile, card_id, image, owned=False):
        self.tile = tile
        self.pos = tile_center(tile)
        self.card_id = card_id
        self.image = image
        self.taken = False
        self.owned = owned       # 예전에 이미 모은 카드면 흐리게

    def draw(self, surface, camera, t):
        if self.taken:
            return
        bob = math.sin(t * 3 + self.tile[0]) * 5
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y + bob)
        spin = abs(math.cos(t * 2.2))                    # 빙글 도는 카드 (가로로 좁아졌다 넓어짐)
        img = anim.squashed(self.image, max(0.15, spin), 1.0)
        if not self.owned:
            glow = pygame.Surface((60, 60), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 214, 92, 50 + int(30 * math.sin(t * 5))), (30, 30), 26)
            surface.blit(glow, (sx - 30, sy - 30))
            anim.blit_alpha(surface, img, img.get_rect(center=(sx, sy)), 255)
        else:
            anim.blit_alpha(surface, img, img.get_rect(center=(sx, sy)), 120)


class Spikes:
    """가시 함정: 정해진 박자로 솟았다 들어간다. 솟기 직전 깜빡여 예고."""
    kind = "spikes"

    def __init__(self, tile, images):
        self.tile = tile
        self.pos = tile_center(tile)
        self.images = images
        self.period = SPIKE_UP_TIME + SPIKE_DOWN_TIME
        self.phase = ((tile[0] + tile[1]) % 2) * (self.period / 2)  # 지그재그로 엇갈림

    def state(self, t):
        x = (t + self.phase) % self.period
        if x < SPIKE_UP_TIME:
            return "up"
        if x > self.period - SPIKE_WARN_TIME:
            return "warn"
        return "down"

    def draw(self, surface, camera, t):
        s = self.state(t)
        sx, sy = camera.world_to_screen(self.tile[0] * TILE_SIZE, self.tile[1] * TILE_SIZE)
        surface.blit(self.images[0], (sx, sy))
        if s == "up":
            x = (t + self.phase) % self.period
            rise = min(1.0, x / 0.08)                       # 솟는 중
            sink = min(1.0, (SPIKE_UP_TIME - x) / 0.1)      # 들어가는 중
            off = int(TILE_SIZE * 0.6 * (1 - min(rise, sink)))
            surface.blit(self.images[1], (sx, sy + off), pygame.Rect(0, 0, TILE_SIZE, TILE_SIZE - off))
        if s == "warn" and int(t * 16) % 2 == 0:
            flash = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
            flash.fill((255, 60, 60, 70))
            surface.blit(flash, (sx, sy))


class Banana:
    kind = "banana"

    def __init__(self, tile, image):
        self.tile = tile
        self.pos = tile_center(tile)
        self.image = image
        self.active = True

    def draw(self, surface, camera, t):
        if not self.active:
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        img = anim.rotated(self.image, math.sin(t * 2 + self.tile[1]) * 6)
        surface.blit(img, img.get_rect(center=(sx, sy + 8)))


class AlarmPlate:
    kind = "alarm"

    def __init__(self, tile, images):
        self.tile = tile
        self.pos = tile_center(tile)
        self.images = images
        self.cooldown = 0.0

    def draw(self, surface, camera, t):
        sx, sy = camera.world_to_screen(self.tile[0] * TILE_SIZE, self.tile[1] * TILE_SIZE)
        lit = self.cooldown > 0 and int(t * 8) % 2 == 0
        surface.blit(self.images[1 if lit else 0], (sx, sy))
        if self.cooldown > 2.0:   # 밟은 직후 2초: 경광등 빛이 돌며 번쩍
            cx, cy = sx + TILE_SIZE // 2, sy + TILE_SIZE // 2
            layer = pygame.Surface((240, 240), pygame.SRCALPHA)
            a = t * 9
            for side in (0, math.pi):
                p1 = (120 + math.cos(a + side - 0.35) * 120, 120 + math.sin(a + side - 0.35) * 120)
                p2 = (120 + math.cos(a + side + 0.35) * 120, 120 + math.sin(a + side + 0.35) * 120)
                pygame.draw.polygon(layer, (255, 40, 40, 70), [(120, 120), p1, p2])
            pygame.draw.circle(layer, (255, 80, 80, 120 if lit else 60), (120, 120), 26)
            surface.blit(layer, (cx - 120, cy - 120))


class Hint:
    """바닥 안내판: 가까이 가면 글자가 뜬다."""

    def __init__(self, tile, msg):
        self.tile = tile
        self.pos = tile_center(tile)
        self.msg = msg

    def draw(self, surface, camera, player_pos):
        d = self.pos.distance_to(player_pos)
        if d > TILE_SIZE * 3.2:
            return
        alpha_k = max(0.0, min(1.0, (TILE_SIZE * 3.2 - d) / TILE_SIZE))
        label = text.render(self.msg, "m", (255, 240, 200), 2, outline=(12, 10, 16))
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        r = label.get_rect(center=(sx, sy - 70))
        sw = camera.view_w
        r.x = max(16, min(sw - r.w - 16, r.x))  # 화면 밖으로 잘리지 않게
        r.y = max(126, r.y)                      # 위쪽 HP·목표 글자와 겹치지 않게
        box = pygame.Surface((r.w + 20, r.h + 12), pygame.SRCALPHA)
        box.fill((10, 12, 26, int(190 * alpha_k)))
        surface.blit(box, (r.x - 10, r.y - 6))
        label.set_alpha(int(255 * alpha_k))
        surface.blit(label, r)
        label.set_alpha(255)
