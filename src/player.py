import math

import pygame

from src import anim
from src.mathutil import turn_toward
from src.settings import (
    HITBOX_HEIGHT,
    HITBOX_WIDTH,
    IDLE_ANIM_FPS,
    PLAYER_HEIGHT,
    PLAYER_INVULN_TIME,
    PLAYER_MAX_HP,
    PLAYER_RUN_SPEED,
    PLAYER_WALK_SPEED,
    RUN_ANIM_FPS,
    KNOCK_HOP,
    KNOCK_TIME,
    SLIP_DISTANCE,
    SLIP_STUN_TIME,
    SLIP_TIME,
    CRAWL_SPEED_K,
    TILE_SIZE,
    VISION_TURN_SPEED,
    WALK_ANIM_FPS,
)

DOWN, RIGHT, UP, LEFT = 0, 1, 2, 3
DIR_VECTORS = {DOWN: (0, 1), RIGHT: (1, 0), UP: (0, -1), LEFT: (-1, 0)}

_SHADOW = None


def _shadow_image():
    global _SHADOW
    if _SHADOW is None:
        small = pygame.Surface((17, 6), pygame.SRCALPHA)     # 반 해상도로 그려 2배 → 도트 그림자
        pygame.draw.ellipse(small, (0, 0, 8, 130), small.get_rect())
        _SHADOW = pygame.transform.scale(small, (34, 12))
    return _SHADOW


class FrameAnimation:
    def __init__(self, indices, fps):
        self.indices = indices
        self.fps = fps
        self.timer = 0.0
        self.index = 0

    def update(self, dt):
        if len(self.indices) <= 1:
            return
        self.timer += dt * self.fps
        while self.timer >= 1.0:
            self.timer -= 1.0
            self.index = (self.index + 1) % len(self.indices)

    def current(self):
        return self.indices[self.index]

    def reset(self):
        self.timer = 0.0
        self.index = 0


class Player:
    """흑곰. 이동·달리기·체력·특수 이동(돌진, 미끄러짐)."""

    def __init__(self, frames, x, y):
        self.frames = frames
        self.direction = DOWN
        self.facing = pygame.Vector2(0, 1)       # 마우스 쪽 = 몸이 향한 방향 (능력 방향, 시야는 360°)
        self.move_dir = pygame.Vector2(0, 1)     # 마지막으로 움직인 방향
        self.state = "idle"
        self.hitbox = pygame.Rect(0, 0, HITBOX_WIDTH, HITBOX_HEIGHT)
        self.hitbox.midbottom = (round(x), round(y))
        self._origin = pygame.Vector2(self.hitbox.topleft)
        self.anims = {
            "idle": FrameAnimation([0, 2], IDLE_ANIM_FPS),
            "walk": FrameAnimation([0, 1, 2, 3], WALK_ANIM_FPS),
            "run": FrameAnimation([0, 1, 2, 3], RUN_ANIM_FPS),
        }
        self.max_hp = PLAYER_MAX_HP
        self.hp = PLAYER_MAX_HP
        self.invuln = 0.0
        self.invisible = 0.0     # 아싸 모드 남은 시간
        self.busy = 0.0          # TV 시청 등 조작 불가 시간
        self._forced = None      # (속도 벡터, 남은 시간, 종류) 돌진·미끄러짐
        self._knock = None       # [방향, 거리, 흐른 시간] 맞고 붕 날아가는 중
        self.just_landed = 0.0   # 날아갔다 착지한 순간 > 0 (World가 먼지를 피우고 0으로)
        self.land_t = 9.0        # 착지한 뒤 흐른 시간 (찌그러짐 연출)
        self.stun = 0.0          # 바나나 기절: 남은 시간 (0보다 크면 못 움직임)
        self.stun_total = 0.0
        self._stun_after_slip = 0.0
        self.running = False
        self.moving = False
        self.clock = 0.0         # 애니메이션용 시계 (숨쉬기·반짝임)
        self.crawl = False       # 환풍구 안: 기어서 천천히, 못 달림 (world가 매 프레임 정함)
        self.hidden = False      # 빨래 바구니 속 (안 그림)
        self.dead_t = None       # 쓰러진 뒤 흐른 시간 → 쓰러지는 프레임 (PlayScene이 정함)
        self.death_frames = None

    @property
    def anim(self):
        return self.anims[self.state]

    @property
    def image(self):
        return self.frames[self.direction][self.anim.current()]

    @property
    def pos(self):
        return pygame.Vector2(self.hitbox.centerx, self.hitbox.bottom - PLAYER_HEIGHT * 0.45)

    @property
    def feet(self):
        return pygame.Vector2(self.hitbox.center)

    @property
    def tile(self):
        return (int(self.hitbox.centerx // TILE_SIZE), int(self.hitbox.centery // TILE_SIZE))

    @property
    def dashing(self):
        return self._forced is not None and self._forced[2] == "dash"

    @property
    def sliding(self):
        return self._forced is not None and self._forced[2] == "slip"

    def _read_input(self):
        keys = pygame.key.get_pressed()
        move = pygame.Vector2(0, 0)
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            move.x -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            move.x += 1
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            move.y -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            move.y += 1
        running = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
        return move, running

    def _set_state(self, name):
        if self.state != name:
            self.state = name
            self.anim.reset()

    def _face(self, move):
        if move.x == 0 and move.y == 0:
            return
        if abs(move.x) >= abs(move.y):
            self.direction = RIGHT if move.x > 0 else LEFT
        else:
            self.direction = DOWN if move.y > 0 else UP

    def update(self, dt, tilemap, controls=True, move_override=None):
        """move_override: (이동벡터, 달리기) — 자동 플레이 테스트용 입력."""
        self.clock += dt
        for name in ("invuln", "invisible", "busy", "stun"):
            setattr(self, name, max(0.0, getattr(self, name) - dt))

        self.land_t += dt
        if self._knock is not None:                 # 맞고 날아가는 중: 처음 빠르고 점점 느려짐 (조작 불가)
            d, dist, t = self._knock
            t2 = min(KNOCK_TIME, t + dt)
            f = lambda x: 1 - (1 - x / KNOCK_TIME) ** 2      # ease-out: 나간 거리 비율
            step = dist * (f(t2) - f(t))
            hit = False
            parts = max(1, int(step // 20) + 1)              # 빠를 땐 나눠서 (벽 뚫기 방지)
            for _ in range(parts):
                hit = self._move(tilemap, d.x * step / parts, d.y * step / parts) or hit
            if hit:
                dist = dist * f(t2)                          # 벽에 막히면 더는 안 나가고 떨어지기만
            self._knock = None if t2 >= KNOCK_TIME else [d, dist, t2]
            if self._knock is None:
                self.just_landed = dist
                self.land_t = 0.0
            self.moving, self.running = False, False
            self._set_state("idle")
            self.anim.update(dt)
            return

        if self._forced is not None:
            vel, left, kind = self._forced
            step = min(dt, left)
            hit = self._move(tilemap, vel.x * step, vel.y * step)
            left -= step
            self._forced = None if (left <= 0 or hit) else (vel, left, kind)
            if self._forced is None and kind == "slip" and self._stun_after_slip > 0:
                self.stun = self.stun_total = self._stun_after_slip      # 미끄러진 끝에 꽈당 → 기절
                self._stun_after_slip = 0.0
            self.moving, self.running = True, False
            self._set_state("run")
            self.anim.update(dt)
            return

        if self.stun > 0:                    # 기절: 입력을 안 받고 엎어져 있다
            self._set_state("idle")
            self.moving, self.running = False, False
            self.anim.update(dt)
            return
        if move_override is not None:
            move, running = move_override
            move = pygame.Vector2(move)
        elif controls and self.busy <= 0:
            move, running = self._read_input()
        else:
            move, running = pygame.Vector2(0, 0), False
        if self.busy > 0:
            move, running = pygame.Vector2(0, 0), False

        if move.length_squared() > 0:
            move = move.normalize()
            self._face(move)
            self.move_dir = pygame.Vector2(move)
            if self.crawl:
                running = False
            speed = PLAYER_RUN_SPEED if running else PLAYER_WALK_SPEED
            if self.crawl:
                speed *= CRAWL_SPEED_K
            self._set_state("run" if running else "walk")
            self._move(tilemap, move.x * speed * dt, move.y * speed * dt)
            self.moving, self.running = True, running
        else:
            self._set_state("idle")
            self.moving, self.running = False, False
        self.anim.update(dt)

    def start_forced(self, direction, distance_tiles, duration, kind):
        """돌진(dash)·미끄러짐(slip): 정해진 시간 동안 한 방향으로 밀려 간다."""
        d = pygame.Vector2(direction)
        if d.length_squared() == 0:
            d = pygame.Vector2(DIR_VECTORS[self.direction])
        d = d.normalize()
        speed = distance_tiles * TILE_SIZE / duration
        self._forced = (d * speed, duration, kind)
        self._face(d)

    def slip(self, stun=SLIP_STUN_TIME):
        """바나나: 이동 방향으로 쭉 미끄러진 뒤 꽈당 넘어져 stun초 동안 기절."""
        self.start_forced(self.move_dir, SLIP_DISTANCE, SLIP_TIME, "slip")
        self._stun_after_slip = stun

    @property
    def stunned(self):
        """기절했거나, 미끄러지는 중이거나, 맞고 날아가는 중 — 공격·능력·상호작용 불가."""
        return self.stun > 0 or self._stun_after_slip > 0 or self._knock is not None

    @property
    def stars_anchor(self):
        """기절 별이 도는 자리: 엎어져 있으면 바닥 근처 머리 위, 아니면 평소 머리 위."""
        if self.stun > 0:
            return pygame.Vector2(self.hitbox.centerx, self.hitbox.bottom - 46)
        return self.pos - pygame.Vector2(0, 96)

    def take_damage(self, amount=1, knock=None, tilemap=None, power=40):
        """맞았으면 True. 무적 시간 중이거나 돌진 중이면 무시."""
        if self.invuln > 0 or self.dashing:
            return False
        self.hp = max(0, self.hp - amount)
        self.invuln = PLAYER_INVULN_TIME
        if knock is not None and tilemap is not None:
            k = pygame.Vector2(knock)
            if k.length_squared() > 0:                     # 순간이동 대신 KNOCK_TIME 동안 붕 날아간다 (거리는 같음)
                self._forced = None                         # 미끄러지던 중이면 끊고 날아감
                self._knock = [k.normalize(), float(power), 0.0]
        return True

    @property
    def knocked(self):
        return self._knock is not None

    def knock_pose(self):
        """(뜬 높이 px, 기울기 도) — 날아가는 동안 포물선으로 붕, 맞은 반대쪽으로 젖혀진다."""
        if self._knock is None:
            return 0.0, 0.0
        d, dist, t = self._knock
        x = t / KNOCK_TIME
        height = dist * KNOCK_HOP * math.sin(math.pi * x)
        lean = 28 * math.sin(math.pi * min(1.0, x * 1.4))
        side = -1 if d.x > 0.3 else 1 if d.x < -0.3 else (1 if d.y > 0 else -1)
        return height, side * lean

    def heal(self, amount=1):
        before = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp > before

    def aim_light(self, world_pos, dt):
        delta = pygame.Vector2(world_pos) - self.pos
        if delta.length_squared() < 16:
            return
        # 원래 lerp라서 마우스를 정반대로 옮기면 시선이 안 돌아가고 멈췄음 → 각도 회전으로 수정
        self.facing = turn_toward(self.facing, delta, VISION_TURN_SPEED * 50 * dt)

    def _move(self, tilemap, dx, dy):
        """충돌 처리하며 이동. 벽에 부딪혔으면 True."""
        # 소수점 위치(_origin)는 벽에 막혔을 때만 맞춘다. 예전엔 매 프레임 반올림한 값으로 덮어써서
        # 속도가 프레임 수에 따라 달라졌다 (60FPS에서 걷기 165 → 실제 180px/s, 30FPS에서는 또 다름).
        hit = False
        self._origin.x += dx
        self.hitbox.x = round(self._origin.x)
        if tilemap.collide_x(self.hitbox, dx):
            hit = True
            self._origin.x = self.hitbox.x

        self._origin.y += dy
        self.hitbox.y = round(self._origin.y)
        if tilemap.collide_y(self.hitbox, dy):
            hit = True
            self._origin.y = self.hitbox.y
        return hit

    def draw(self, surface, camera):
        if self.dead_t is not None and self.death_frames:
            self._draw_dying(surface, camera)
            return
        if self.stun > 0 and self.death_frames:
            self._draw_stunned(surface, camera)
            return
        if self.hidden:
            return                 # 빨래 바구니 속 (바구니가 눈을 그린다)
        if self.crawl:
            self._draw_in_vent(surface, camera)
            return
        shadow = _shadow_image()
        shadow_rect = shadow.get_rect()
        shadow_rect.center = (self.hitbox.centerx, self.hitbox.bottom - 3)
        sx, sy = camera.world_to_screen(shadow_rect.x, shadow_rect.y)
        surface.blit(shadow, (round(sx), round(sy)))

        hurt_age = PLAYER_INVULN_TIME - self.invuln
        if self.invuln > 0 and hurt_age > 0.12 and self._knock is None and self.land_t > 0.2 \
                and int(self.invuln * 14) % 2 == 0:              # 날아가는 중·착지 직후엔 안 깜빡임 (모션이 보이게)
            return  # 맞은 직후 깜빡임
        image = self.image
        if self.invuln > 0 and hurt_age <= 0.12:
            image = anim.tinted(image, (220, 90, 90))        # 맞은 순간 빨갛게 번쩍
        if self.dashing:
            image = anim.squashed(image, 1.2, 0.85)          # 돌진: 납작하게 쭉
        elif self.sliding:
            image = anim.rotated(image, math.sin(self.clock * 30) * 25)  # 미끄덩: 휘청휘청
        lift = 0
        if self._knock is not None:                          # 날아가는 중: 붕 떠서 뒤로 젖혀짐 (그림자는 바닥에)
            lift, lean = self.knock_pose()
            image = anim.rotated(image, lean)
        elif self.land_t < 0.12:                             # 착지: 납작 → 원래대로
            k = 1 - self.land_t / 0.12
            image = anim.squashed(image, 1 + 0.18 * k, 1 - 0.18 * k)
        rect = image.get_rect()
        rect.midbottom = (self.hitbox.centerx, self.hitbox.bottom + self._bob() - round(lift))
        sx, sy = camera.world_to_screen(rect.x, rect.y)
        if self.invisible > 0:   # 아싸 모드: 일렁이는 반투명 + 푸른빛
            alpha = 70 + 40 * math.sin(self.clock * 9)
            anim.blit_alpha(surface, anim.tinted(image, (40, 90, 140)), (round(sx), round(sy)), alpha)
            return
        surface.blit(image, (round(sx), round(sy)))

    def _draw_stunned(self, surface, camera):
        """바나나 기절: 팀이 그린 쓰러지는 그림을 다시 써서 엎어짐 → 마지막 0.35초는 무릎 짚고 일어남."""
        i = 2 if self.stun < 0.35 else 3
        image = self.death_frames[i]
        if i == 3 and self.stun_total - self.stun < 0.12:          # 꽈당! 하는 순간 납작
            image = anim.squashed(image, 1.15, 0.85)
        rect = image.get_rect(midbottom=(self.hitbox.centerx, self.hitbox.bottom))
        shadow = _shadow_image()
        sx, sy = camera.world_to_screen(self.hitbox.centerx - shadow.get_width() // 2, self.hitbox.bottom - 6)
        surface.blit(shadow, (round(sx), round(sy)))
        sx, sy = camera.world_to_screen(rect.x, rect.y)
        surface.blit(image, (round(sx), round(sy)))

    def _draw_dying(self, surface, camera):
        """팀이 그린 쓰러지는 4프레임: 맞음 → 휘청 → 무릎 → 엎어짐 (실제 시간 기준)."""
        t = self.dead_t
        i = 0 if t < 0.25 else 1 if t < 0.6 else 2 if t < 1.0 else 3
        image = self.death_frames[i]
        if t < 0.15:
            image = anim.tinted(image, (220, 90, 90))     # 맞은 순간 빨갛게
        rect = image.get_rect(midbottom=(self.hitbox.centerx, self.hitbox.bottom))
        shadow = _shadow_image()
        sx, sy = camera.world_to_screen(self.hitbox.centerx - shadow.get_width() // 2, self.hitbox.bottom - 6)
        surface.blit(shadow, (round(sx), round(sy)))
        sx, sy = camera.world_to_screen(rect.x, rect.y)
        surface.blit(image, (round(sx), round(sy)))

    def _draw_in_vent(self, surface, camera):
        """환풍구 속: 어둡게, 납작하게(기어감), 위에 창살 그림자."""
        image = anim.tinted(anim.squashed(self.image, 1.1, 0.7), (170, 170, 190), "mult")
        rect = image.get_rect(midbottom=(self.hitbox.centerx, self.hitbox.bottom + (1 if self.moving and self.anim.index % 2 else 0)))
        sx, sy = camera.world_to_screen(rect.x, rect.y)
        anim.blit_alpha(surface, image, (round(sx), round(sy)), 200)
        for i in range(0, rect.h, 9):
            pygame.draw.line(surface, (60, 62, 74), (sx, sy + i), (sx + rect.w, sy + i), 3)

    def _bob(self):
        """걸을 때 발 디딜 때마다 통통, 서 있으면 숨쉬듯 1픽셀."""
        if self._forced is not None or self._knock is not None:
            return 0
        if self.state == "idle":
            return -1 if math.sin(self.clock * 3) > 0.4 else 0
        frame = self.anim.index
        return -(3 if self.state == "run" else 2) if frame in (1, 3) else 0

    def draw_debug(self, surface, camera):
        sx, sy = camera.world_to_screen(self.hitbox.x, self.hitbox.y)
        pygame.draw.rect(
            surface,
            (80, 220, 120),
            pygame.Rect(round(sx), round(sy), self.hitbox.w, self.hitbox.h),
            1,
        )
