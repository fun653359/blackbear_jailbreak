"""택시기사 보스.

상태: 등장 → 배회 → (같은 줄에 플레이어가 있으면) 예고 → 돌진 → 방벽에 박음(공격 기회)
얼음땡에 얼고, 어쩔티비에 헷갈리고, 포획 그물에 잠깐 걸리고, 불을 끄면 조준을 못 한다.
HP가 2 이하면 더 빨라진다(분노).
"""
import random

import pygame

from src import anim
from src import settings as S
from src.systems.sight import has_line_of_sight

T = S.TILE_SIZE
DIRS = [pygame.Vector2(1, 0), pygame.Vector2(-1, 0), pygame.Vector2(0, 1), pygame.Vector2(0, -1)]


class Taxi:
    def __init__(self, tile, frames_right, frames_left):
        self.frames_right = frames_right
        self.frames_left = frames_left
        w, h = S.TAXI_HITBOX
        self.rect = pygame.Rect(0, 0, w, h)
        self.rect.center = ((tile[0] + 0.5) * T, (tile[1] + 0.5) * T)
        self._origin = pygame.Vector2(self.rect.topleft)
        self.hp = S.TAXI_HP
        self.state = "intro"
        self.timer = 1.6
        self.dir = pygame.Vector2(1, 0)
        self.right = True
        self.anim_t = 0.0
        self.line_timer = 1.0
        self.charge_cd = 1.5
        self.flash = 0.0
        self.blind = 0.0  # '불 좀 꺼줄래' — 플레이어를 조준하지 못함

    @property
    def pos(self):
        return pygame.Vector2(self.rect.center)

    @property
    def tile(self):
        return (self.rect.centerx // T, self.rect.centery // T)

    @property
    def vulnerable(self):
        return self.state in ("crashed", "frozen")

    @property
    def moving(self):
        return self.state in ("roam", "charge", "confused")

    @property
    def rage(self):
        return self.hp <= 2

    def _move(self, tilemap, dx, dy):
        hit = False                     # 플레이어와 같은 방식: 막혔을 때만 소수점 위치를 맞춘다
        self._origin.x += dx
        self.rect.x = round(self._origin.x)
        if tilemap.collide_x(self.rect, dx):
            hit = True
            self._origin.x = self.rect.x
        self._origin.y += dy
        self.rect.y = round(self._origin.y)
        if tilemap.collide_y(self.rect, dy):
            hit = True
            self._origin.y = self.rect.y
        return hit

    def _set_dir(self, d):
        self.dir = pygame.Vector2(d)
        if d.x > 0:
            self.right = True
        elif d.x < 0:
            self.right = False

    def _aligned(self, world):
        """플레이어가 같은 가로줄/세로줄에 있고 사이가 트여 있으면 그쪽 방향."""
        p = world.player.feet
        c = self.pos
        tol = S.TAXI_ALIGN_TOLERANCE * T
        if world.player.invisible > 0 or self.blind > 0:
            return None
        if abs(p.y - c.y) < tol and abs(p.x - c.x) < S.TAXI_CHARGE_RANGE * T:
            d = pygame.Vector2(1 if p.x > c.x else -1, 0)
        elif abs(p.x - c.x) < tol and abs(p.y - c.y) < S.TAXI_CHARGE_RANGE * T:
            d = pygame.Vector2(0, 1 if p.y > c.y else -1)
        else:
            return None
        if not has_line_of_sight(self.tile, world.player.tile, world.blocks_sight):
            return None
        return d

    def freeze(self):
        if self.state != "defeated":
            self.state, self.timer = "frozen", S.FREEZE_TIME

    def confuse(self):
        if self.state != "defeated":
            self.state, self.timer = "confused", S.CONFUSE_TIME
            self._set_dir(random.choice(DIRS))

    def net(self):
        """포획 그물에 걸림 → 잠깐 멈춤 (공격 기회)."""
        if self.state != "defeated":
            self.state, self.timer = "crashed", 1.5

    def hit(self):
        """플레이어에게 맞음. 쓰러졌으면 True."""
        self.hp -= 1
        self.flash = 0.25
        if self.hp <= 0:
            self.state = "defeated"
            self.timer = 0
            return True
        self.state, self.timer = "roam", 0.8  # 맞으면 바로 도망치듯 출발
        self._set_dir(random.choice(DIRS))
        return False

    def update(self, dt, world):
        self.anim_t += dt
        self.flash = max(0.0, self.flash - dt)
        self.blind = max(0.0, self.blind - dt)
        self.timer -= dt
        self.charge_cd -= dt
        tm = world.tilemap
        st = self.state

        if st != "defeated":
            self.line_timer -= dt
            if self.line_timer <= 0:
                world.say(self, random.choice(S.TAXI_LINES))
                self.line_timer = random.uniform(4.0, 7.0)

        if st == "intro":
            if self.timer <= 0:
                self.state, self.timer = "roam", 1.0
                world.audio.play("honk")
        elif st == "roam":
            speed = S.TAXI_ROAM_SPEED * (1.3 if self.rage else 1.0)
            hit = self._move(tm, self.dir.x * speed * dt, self.dir.y * speed * dt)
            if hit or self.timer <= 0:
                self._set_dir(random.choice([d for d in DIRS if d != self.dir] or DIRS))
                self.timer = random.uniform(1.0, 2.4)
            if self.charge_cd <= 0:
                d = self._aligned(world)
                if d is not None:
                    self._set_dir(d)
                    self.state, self.timer = "windup", S.TAXI_WINDUP_TIME * (0.7 if self.rage else 1.0)
                    world.audio.play("honk")
                    world.say(self, "빵빵!")
        elif st == "windup":
            if self.timer <= 0:
                self.state = "charge"
        elif st == "charge":
            speed = S.TAXI_CHARGE_SPEED_RAGE if self.rage else S.TAXI_CHARGE_SPEED
            if self._move(tm, self.dir.x * speed * dt, self.dir.y * speed * dt):
                self.state, self.timer = "crashed", S.TAXI_CRASH_TIME
                self.charge_cd = 1.2
                world.on_taxi_crash(self)
        elif st == "crashed":
            if self.timer <= 0:
                self.state, self.timer = "roam", 0.6
                self._set_dir(-self.dir)
        elif st == "frozen":
            if self.timer <= 0:
                self.state, self.timer = "roam", 0.5
        elif st == "confused":
            if self._move(tm, self.dir.x * 110 * dt, self.dir.y * 110 * dt) or random.random() < dt * 1.5:
                self._set_dir(random.choice(DIRS))
            if self.timer <= 0:
                self.state, self.timer = "roam", 0.5

        # 플레이어와 부딪힘
        if self.moving or st == "windup":
            if self.rect.inflate(-10, -6).colliderect(world.player.hitbox):
                world.player_hit_by_taxi(self)

    def draw(self, surface, camera):
        frames = self.frames_right if self.right else self.frames_left
        moving = self.state in ("roam", "charge", "confused")
        i = int(self.anim_t * (14 if self.state == "charge" else 8)) % 4 if moving else 0
        img = frames[i]
        sx, sy = camera.world_to_screen(self.rect.centerx, self.rect.bottom)
        shake, bob = 0, 0
        if self.state == "windup":
            shake = 2 if int(self.anim_t * 30) % 2 else -2
            img = anim.squashed(img, 1.0, 0.95 if int(self.anim_t * 15) % 2 else 1.0)  # 부릉부릉 들썩
        elif self.state == "crashed":
            age = S.TAXI_CRASH_TIME - self.timer
            if age < 0.3:                      # 쾅! 납작해졌다가 돌아옴
                k = 1 - age / 0.3
                img = anim.squashed(img, 1 + 0.18 * k, 1 - 0.18 * k)
        elif moving:
            bob = -2 if int(self.anim_t * 10) % 2 else 0
        rect = img.get_rect(midbottom=(sx + shake, sy + 14 + bob))
        shadow = pygame.Surface((rect.w - 10, 16), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 100), shadow.get_rect())
        surface.blit(shadow, (rect.x + 5, sy + 2))
        if self.state == "frozen":
            img = img.copy()
            img.fill((150, 210, 255), special_flags=pygame.BLEND_RGB_MULT)
        elif self.flash > 0 and int(self.flash * 30) % 2 == 0:
            img = img.copy()
            img.fill((255, 255, 255), special_flags=pygame.BLEND_RGB_ADD)
        elif self.state == "defeated":
            img = img.copy()
            img.fill((120, 110, 100), special_flags=pygame.BLEND_RGB_MULT)
        surface.blit(img, rect)
        if self.state == "windup" and int(self.anim_t * 10) % 2 == 0:
            hx = rect.right - 12 if self.right else rect.left + 12
            pygame.draw.circle(surface, (255, 250, 200), (hx, rect.y + 52), 10)
