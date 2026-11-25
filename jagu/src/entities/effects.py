"""잠깐 나타났다 사라지는 연출: 소음 파문, 떠오르는 글자, 별, 그물, 발톱 자국, 어둠, 말풍선,
잔상, 반짝이, 날아가는 물건, 문 열림, 감전, TV 꺼짐, 충격파, 꽃가루.

모든 연출은 update(dt, world)로 시간을 흘리고, alive가 False가 되면 world가 지운다.
게임 규칙에는 영향을 주지 않는다 (NetThrow만 예외: 떨어질 때 포획 판정).
"""
import math
import random

import pygame

from src import anim
from src.settings import TILE_SIZE
from src.ui import text


_RADIO = None


def radio_image():
    """뺏은 무전기 그림 (도트 18×26, 처음 한 번만 그림)."""
    global _RADIO
    if _RADIO is None:
        img = pygame.Surface((18, 26), pygame.SRCALPHA)
        pygame.draw.rect(img, (12, 12, 18), (0, 6, 18, 20))
        pygame.draw.rect(img, (90, 96, 120), (2, 8, 14, 16))
        pygame.draw.rect(img, (150, 230, 160), (4, 10, 10, 5))
        pygame.draw.rect(img, (40, 44, 60), (4, 17, 4, 4))
        pygame.draw.rect(img, (40, 44, 60), (10, 17, 4, 4))
        pygame.draw.line(img, (180, 184, 200), (13, 7), (15, 0), 2)
        _RADIO = img
    return _RADIO


class Effect:
    alive = True

    def update(self, dt, world):
        pass

    def draw(self, surface, camera):
        pass


class NoiseRipple(Effect):
    """소리가 퍼지는 동그라미. reach(플러드 필 결과)는 알고리즘 보기에서 칸으로 표시."""

    def __init__(self, pos, radius_tiles, color=(255, 230, 160), reach=None):
        self.pos = pygame.Vector2(pos)
        self.radius = radius_tiles * TILE_SIZE
        self.color = color
        self.t = 0.0
        self.life = 0.7
        self.reach = reach or {}

    def update(self, dt, world):
        self.t += dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        k = self.t / self.life
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        r = max(2, int(self.radius * (0.25 + 0.75 * k)))
        alpha = max(0, int(200 * (1 - k)))
        layer = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(layer, self.color + (alpha,), (r + 2, r + 2), r, 3)
        surface.blit(layer, (sx - r - 2, sy - r - 2))

    def draw_reach(self, surface, camera):
        if not self.reach:
            return
        k = self.t / self.life
        layer = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
        for (tx, ty), d in self.reach.items():
            a = int(110 * (1 - k) * (1 - d / (max(self.reach.values()) + 1)))
            if a <= 0:
                continue
            layer.fill((255, 220, 120, a))
            sx, sy = camera.world_to_screen(tx * TILE_SIZE, ty * TILE_SIZE)
            surface.blit(layer, (sx, sy))


class FloatText(Effect):
    def __init__(self, pos, msg, color=(255, 255, 255), life=1.1, style="b"):
        self.pos = pygame.Vector2(pos)
        self.msg = msg
        self.color = color
        self.t = 0.0
        self.life = life
        self.style = style

    def update(self, dt, world):
        self.t += dt
        self.pos.y -= (70 if self.t < 0.15 else 26) * dt   # 처음엔 톡 튀어 오르고 천천히 뜬다
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        label = anim.scaled(text.render(self.msg, self.style, self.color, 2, outline=(10, 10, 16)),
                            anim.pop(self.t, 0.25, 1.35))
        fade = anim.clamp01((self.life - self.t) / 0.3)
        anim.blit_alpha(surface, label, label.get_rect(midbottom=(sx, sy)), 255 * fade)


class Stars(Effect):
    """기절·제압 때 머리 위에서 도는 별."""

    def __init__(self, target, life=1.6):
        self.target = target
        self.t = 0.0
        self.life = life

    def update(self, dt, world):
        self.t += dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        p = self.target.pos
        sx, sy = camera.world_to_screen(p.x, p.y - 96)
        for i in range(3):
            a = self.t * 6 + i * math.tau / 3
            x = sx + math.cos(a) * 18
            y = sy + math.sin(a) * 6
            pygame.draw.rect(surface, (255, 230, 90), (x - 3, y - 3, 6, 6))
            pygame.draw.rect(surface, (255, 255, 220), (x - 1, y - 1, 2, 2))


class Puff(Effect):
    """연기·먼지 알갱이."""

    def __init__(self, pos, color=(160, 160, 170), count=10, speed=60, life=0.7):
        self.parts = []
        for _ in range(count):
            a = random.uniform(0, math.tau)
            v = random.uniform(0.3, 1.0) * speed
            self.parts.append([pygame.Vector2(pos), pygame.Vector2(math.cos(a) * v, math.sin(a) * v - 20)])
        self.color = color
        self.t = 0.0
        self.life = life

    def update(self, dt, world):
        self.t += dt
        for p in self.parts:
            p[0] += p[1] * dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        k = 1 - self.t / self.life
        size = max(2, int(10 * k))
        for p, _ in self.parts:
            sx, sy = camera.world_to_screen(p.x, p.y)
            pygame.draw.rect(surface, self.color, (sx - size // 2, sy - size // 2, size, size))


class NetThrow(Effect):
    """'포획 그물': 포물선으로 날아가 떨어진 자리에서 판정."""

    def __init__(self, start, end_tile):
        self.start = pygame.Vector2(start)
        self.tile = end_tile
        self.end = pygame.Vector2((end_tile[0] + 0.5) * TILE_SIZE, (end_tile[1] + 0.5) * TILE_SIZE)
        self.t = 0.0
        self.flight = 0.35
        self.landed = False
        self.life = self.flight + 0.5

    def update(self, dt, world):
        self.t += dt
        if not self.landed and self.t >= self.flight:
            self.landed = True
            world.net_landed(self.tile, self.end)
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        k = min(1.0, self.t / self.flight)
        p = self.start.lerp(self.end, k)
        p.y -= math.sin(k * math.pi) * 50
        sx, sy = camera.world_to_screen(p.x, p.y)
        r = 10 + int(20 * k) if not self.landed else 30
        alpha = 255 if not self.landed else max(0, int(255 * (1 - (self.t - self.flight) / 0.5)))
        layer = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        for i in range(-r, r + 1, 6):  # 그물 격자
            pygame.draw.line(layer, (220, 220, 230, alpha), (r + 2 + i, 2), (r + 2 + i, r * 2 + 2), 1)
            pygame.draw.line(layer, (220, 220, 230, alpha), (2, r + 2 + i), (r * 2 + 2, r + 2 + i), 1)
        pygame.draw.circle(layer, (240, 240, 250, alpha), (r + 2, r + 2), r, 2)
        mask = pygame.Surface(layer.get_size(), pygame.SRCALPHA)
        pygame.draw.circle(mask, (255, 255, 255, 255), (r + 2, r + 2), r)
        layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surface.blit(layer, (sx - r - 2, sy - r - 2))


class ClawMarks(Effect):
    """'냥냥펀치' 발톱 자국."""

    def __init__(self, pos, direction):
        self.pos = pygame.Vector2(pos)
        self.dir = pygame.Vector2(direction)
        self.t = 0.0
        self.life = 0.35

    def update(self, dt, world):
        self.t += dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        if self.dir.length_squared() == 0:
            return
        d = self.dir.normalize()
        side = pygame.Vector2(-d.y, d.x)
        c = self.pos + d * 48
        k = min(1.0, self.t / 0.12)
        for i in (-1, 0, 1):
            a = c + side * (i * 12) - d * 22 + side * 10
            b = a.lerp(c + side * (i * 12) + d * 22 - side * 10, k)
            pa = camera.world_to_screen(a.x, a.y)
            pb = camera.world_to_screen(b.x, b.y)
            pygame.draw.line(surface, (255, 255, 255), pa, pb, 5)
            pygame.draw.line(surface, (255, 90, 110), pa, pb, 2)


class DarkPulse(Effect):
    """'불 좀 꺼줄래': 주변이 확 어두워졌다가 돌아온다."""

    def __init__(self, pos, radius_tiles):
        self.pos = pygame.Vector2(pos)
        self.radius = radius_tiles * TILE_SIZE
        self.t = 0.0
        self.life = 0.8

    def update(self, dt, world):
        self.t += dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        k = self.t / self.life
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        r = int(self.radius * min(1.0, k * 2.5))
        layer = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        pygame.draw.circle(layer, (0, 0, 10, max(0, int(170 * (1 - k)))), (int(sx), int(sy)), max(2, r))
        surface.blit(layer, (0, 0))


class Bubble(Effect):
    """말풍선 (택시기사 대사, 간수 무전)."""

    def __init__(self, target, msg, life=1.8, color=(30, 24, 20), offset=110):
        self.target = target
        self.msg = msg
        self.t = 0.0
        self.life = life
        self.color = color
        self.offset = offset

    def update(self, dt, world):
        self.t += dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        p = self.target.pos
        sx, sy = camera.world_to_screen(p.x, p.y - self.offset)
        label = text.render(self.msg, "b", self.color, 2)
        r = label.get_rect(midbottom=(sx, sy))
        box = r.inflate(18, 12)
        w, h = box.w + 4, box.h + 14
        layer = pygame.Surface((w, h), pygame.SRCALPHA)
        inner = pygame.Rect(2, 2, box.w, box.h)
        pygame.draw.rect(layer, (10, 10, 16), inner.inflate(4, 4))
        pygame.draw.rect(layer, (250, 248, 240), inner)
        mid = w // 2
        pygame.draw.polygon(layer, (250, 248, 240), [(mid - 8, inner.bottom), (mid + 8, inner.bottom), (mid, inner.bottom + 10)])
        layer.blit(label, label.get_rect(center=inner.center))
        # 나타날 때 톡, 사라질 때 쏙
        k = anim.ease_out_back(self.t / 0.2) if self.t < 0.2 else anim.clamp01((self.life - self.t) / 0.15)
        k = max(0.05, k)
        img = pygame.transform.scale(layer, (max(1, int(w * k)), max(1, int(h * k))))
        surface.blit(img, img.get_rect(midbottom=(sx, sy + 12)))


class Afterimage(Effect):
    """잔상: '가즈아' 돌진할 때 지나간 자리에 남는 파란 그림자."""

    def __init__(self, image, topleft, color=(60, 140, 255), life=0.28):
        self.image = anim.tinted(image, color, "mult")
        self.pos = pygame.Vector2(topleft)
        self.t = 0.0
        self.life = life

    def update(self, dt, world):
        self.t += dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        anim.blit_alpha(surface, self.image, (round(sx), round(sy)), 150 * (1 - self.t / self.life))


class Sparkle(Effect):
    """반짝이: 십자 모양 빛이 퍼졌다가 사라진다 (줍기, 능력 획득, 별)."""

    def __init__(self, pos, color=(255, 230, 120), count=6, spread=34, life=0.55):
        self.parts = []
        for i in range(count):
            a = random.uniform(0, math.tau) if count < 3 else i * math.tau / count + random.uniform(-0.3, 0.3)
            d = random.uniform(0.5, 1.0) * spread
            self.parts.append((pygame.Vector2(math.cos(a), math.sin(a)) * d, random.uniform(0, 0.15)))
        self.pos = pygame.Vector2(pos)
        self.color = color
        self.t = 0.0
        self.life = life

    def update(self, dt, world):
        self.t += dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        for off, delay in self.parts:
            k = anim.clamp01((self.t - delay) / (self.life - delay))
            if k <= 0:
                continue
            p = self.pos + off * anim.ease_out_cubic(k)
            sx, sy = camera.world_to_screen(p.x, p.y)
            r = int(7 * math.sin(k * math.pi)) + 1
            pygame.draw.line(surface, self.color, (sx - r, sy), (sx + r, sy), 2)
            pygame.draw.line(surface, self.color, (sx, sy - r), (sx, sy + r), 2)
            pygame.draw.rect(surface, (255, 255, 255), (sx - 1, sy - 1, 2, 2))


class FlyToHud(Effect):
    """주운 물건이 화면 왼쪽 위(HUD)로 날아간다. 화면 좌표로 움직여서 카메라가 움직여도 HUD에 꽂힌다."""

    def __init__(self, image, start_world, target_screen, life=0.6):
        self.image = image
        self.start_world = pygame.Vector2(start_world)
        self.start = None
        self.target = pygame.Vector2(target_screen)
        self.t = 0.0
        self.life = life

    def update(self, dt, world):
        self.t += dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        if self.start is None:
            self.start = pygame.Vector2(camera.world_to_screen(self.start_world.x, self.start_world.y))
        k = anim.ease_in_out_sine(self.t / self.life)
        p = self.start.lerp(self.target, k)
        p.y -= math.sin(k * math.pi) * 80          # 위로 휘어서 날아감
        img = anim.rotated(anim.scaled(self.image, 1.4 - 0.5 * k), self.t * 720)
        surface.blit(img, img.get_rect(center=(round(p.x), round(p.y))))


class SpinFly(Effect):
    """빙글빙글 돌며 포물선으로 날아가는 물건 (뺏은 무전기, 미끄러진 바나나 껍질)."""

    def __init__(self, image, start, end, life=0.5, height=60, spin=900, fade=True):
        self.image = image
        self.start = pygame.Vector2(start)
        self.end = pygame.Vector2(end)
        self.t = 0.0
        self.life = life
        self.height = height
        self.spin = spin
        self.fade = fade

    def update(self, dt, world):
        self.t += dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        k = self.t / self.life
        p = self.start.lerp(self.end, anim.ease_out_cubic(k))
        p.y -= math.sin(k * math.pi) * self.height
        sx, sy = camera.world_to_screen(p.x, p.y)
        img = anim.rotated(self.image, self.t * self.spin)
        alpha = 255 * (1 - anim.clamp01((k - 0.7) / 0.3)) if self.fade else 255
        anim.blit_alpha(surface, img, img.get_rect(center=(round(sx), round(sy))), alpha)


class DoorOpen(Effect):
    """감옥문이 위로 스르륵 올라가며 열린다 (문 칸 위에 잠긴 문 그림을 밀어 올림)."""

    def __init__(self, image, tiles, life=0.55):
        self.image = image
        self.tiles = list(tiles)
        self.t = 0.0
        self.life = life
        self.dust = []

    def update(self, dt, world):
        if self.t == 0.0:
            for x, y in self.tiles:
                world.effects.append(Puff(((x + 0.5) * TILE_SIZE, (y + 1) * TILE_SIZE - 6),
                                          (170, 160, 150), 6, 50, 0.5))
        self.t += dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        k = anim.ease_in_cubic(self.t / self.life)
        lift = int(TILE_SIZE * k)
        shake = 1 if int(self.t * 40) % 2 else -1
        for x, y in self.tiles:
            sx, sy = camera.world_to_screen(x * TILE_SIZE, y * TILE_SIZE)
            area = pygame.Rect(0, lift, TILE_SIZE, TILE_SIZE - lift)
            if area.h > 0:
                surface.blit(self.image, (round(sx) + shake, round(sy)), area)


class Zap(Effect):
    """감전: 노란 번개가 지지직."""

    def __init__(self, pos, life=0.5, radius=40):
        self.pos = pygame.Vector2(pos)
        self.t = 0.0
        self.life = life
        self.radius = radius
        self.next = 0.0
        self.bolts = []

    def update(self, dt, world):
        self.t += dt
        self.next -= dt
        if self.next <= 0:        # 0.05초마다 번개 모양을 새로 뽑는다
            self.next = 0.05
            self.bolts = []
            for _ in range(3):
                a = random.uniform(0, math.tau)
                pts, p = [], pygame.Vector2(0, 0)
                for i in range(5):
                    p = p + pygame.Vector2(math.cos(a), math.sin(a)) * (self.radius / 5) \
                        + pygame.Vector2(random.uniform(-7, 7), random.uniform(-7, 7))
                    pts.append(pygame.Vector2(p))
                self.bolts.append(pts)
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        for pts in self.bolts:
            line = [(sx, sy)] + [(sx + q.x, sy + q.y) for q in pts]
            pygame.draw.lines(surface, (255, 250, 150), False, line, 3)
            pygame.draw.lines(surface, (255, 255, 255), False, line, 1)


class TVOff(Effect):
    """옛날 TV 꺼지는 장면: 화면이 가로줄로 줄었다가 점이 되어 사라진다."""

    def __init__(self, pos, life=0.4):
        self.pos = pygame.Vector2(pos)
        self.t = 0.0
        self.life = life

    def update(self, dt, world):
        self.t += dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y - 8)
        k = self.t / self.life
        if k < 0.5:
            w, h = 44, max(2, int(30 * (1 - k * 2)))
        else:
            w, h = max(2, int(44 * (1 - (k - 0.5) * 2))), 2
        pygame.draw.rect(surface, (240, 255, 245), (sx - w // 2, sy - h // 2, w, h))


class Ring(Effect):
    """능력 충격파: 빠르게 커지는 고리 + 옅은 원판."""

    def __init__(self, pos, radius_tiles, color=(150, 220, 255), life=0.45, width=6):
        self.pos = pygame.Vector2(pos)
        self.radius = radius_tiles * TILE_SIZE
        self.color = color
        self.t = 0.0
        self.life = life
        self.width = width

    def update(self, dt, world):
        self.t += dt
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        k = anim.clamp01(self.t / self.life)
        r = max(4, int(self.radius * anim.ease_out_cubic(k)))
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        layer = pygame.Surface((r * 2 + 8, r * 2 + 8), pygame.SRCALPHA)
        c = (r + 4, r + 4)
        pygame.draw.circle(layer, self.color + (int(50 * (1 - k)),), c, r)
        pygame.draw.circle(layer, self.color + (int(230 * (1 - k)),), c, r, max(1, int(self.width * (1 - k)) + 1))
        surface.blit(layer, (sx - r - 4, sy - r - 4))


class Confetti(Effect):
    """탈출 성공 꽃가루."""
    COLORS = [(255, 214, 92), (110, 230, 140), (120, 180, 255), (255, 120, 160), (255, 255, 255)]

    def __init__(self, pos, count=40, life=1.4):
        self.parts = []
        for _ in range(count):
            a = random.uniform(-math.pi * 0.9, -math.pi * 0.1)
            v = random.uniform(180, 420)
            self.parts.append([pygame.Vector2(pos), pygame.Vector2(math.cos(a) * v, math.sin(a) * v),
                               random.choice(self.COLORS), random.uniform(0, math.tau)])
        self.t = 0.0
        self.life = life

    def update(self, dt, world):
        self.t += dt
        for p in self.parts:
            p[1].y += 620 * dt           # 중력
            p[1] *= (1 - 1.6 * dt)       # 공기 저항
            p[0] += p[1] * dt
            p[3] += dt * 12
        self.alive = self.t < self.life

    def draw(self, surface, camera):
        for pos, _, color, spin in self.parts:
            sx, sy = camera.world_to_screen(pos.x, pos.y)
            w = max(1, int(abs(math.cos(spin)) * 6))   # 빙글빙글 도는 종이 느낌
            pygame.draw.rect(surface, color, (sx - w // 2, sy - 3, w, 6))
