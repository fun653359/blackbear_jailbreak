"""CCTV 카메라 (스테이지 4).  — 감지 규칙은 간수와 같은 src/systems/sight.can_detect 를 쓴다.

벽에 달려 좌우로 천천히 고개를 돌린다(사인 곡선).
시야(부채꼴 + 브레젠험 벽 가림)에 흑곰이 CCTV_SPOT_TIME 동안 계속 찍히면 경보 →
주변 간수 모두에게 무전(흑곰 위치)으로 출동시킨다.
막는 법: 불 좀 꺼줄래(화면 꺼짐), 얼음땡(멈춤), 어쩔티비(빙글빙글), 아싸 모드·숨기·환풍구(안 보임).
"""
import math

import pygame

from src import settings as S
from src.systems.sight import can_detect

T = S.TILE_SIZE
BASE_ANGLE = {"down": 90, "up": -90, "left": 180, "right": 0}


class CCTV:
    def __init__(self, cdef):
        self.tile = tuple(cdef["tile"])
        d = cdef["dir"]
        self.base = BASE_ANGLE[d]
        self.sweep = cdef["sweep"]
        self.period = cdef["period"]
        # 카메라는 칸 가운데가 아니라 등 뒤 벽 쪽에 붙어 있다
        back = pygame.Vector2(math.cos(math.radians(self.base)), math.sin(math.radians(self.base)))
        self.pos = pygame.Vector2((self.tile[0] + 0.5) * T, (self.tile[1] + 0.5) * T) - back * (T * 0.42)
        self.t = (self.tile[0] * 0.7 + self.tile[1] * 1.3) % self.period
        self.angle = self.base
        self.suspicion = 0.0
        self.alarm = 0.0        # 경보 불빛 남은 시간
        self.cooldown = 0.0
        self.blind = 0.0        # 불 좀 꺼줄래
        self.frozen = 0.0       # 얼음땡
        self.confused = 0.0     # 어쩔티비
        self.sees_player = False

    @property
    def facing(self):
        a = math.radians(self.angle)
        return pygame.Vector2(math.cos(a), math.sin(a))

    @property
    def disabled(self):
        return self.blind > 0 or self.frozen > 0 or self.confused > 0

    def view_range(self):
        return S.CCTV_RANGE * T

    def update(self, dt, world):
        for name in ("alarm", "cooldown", "blind", "frozen", "confused"):
            setattr(self, name, max(0.0, getattr(self, name) - dt))
        if self.confused > 0:
            self.angle += 540 * dt                      # 빙글빙글
        elif self.frozen <= 0:
            self.t += dt
            self.angle = self.base + self.sweep * math.sin(self.t * math.tau / self.period)
        p = world.player
        self.sees_player = (
            not self.disabled and p.invisible <= 0 and not world.player_hidden
            and can_detect(self.pos, self.facing, p.feet, T, world.blocks_sight, S.CCTV_FOV, self.view_range())
        )
        if self.sees_player:
            self.suspicion = min(1.0, self.suspicion + dt / S.CCTV_SPOT_TIME)
            if self.suspicion >= 1.0 and self.cooldown <= 0:
                self.alarm, self.cooldown = S.CCTV_ALARM_TIME, S.CCTV_COOLDOWN
                world.on_cctv_alarm(self)
        else:
            self.suspicion = max(0.0, self.suspicion - dt * 0.6)

    def cone_color(self):
        if self.alarm > 0:
            return (255, 50, 50, 90)
        if self.suspicion > 0:
            return (255, 190, 60, 80)
        return (120, 190, 255, 50)

    def draw(self, surface, camera, t):
        """벽에 붙은 받침 + 방향 따라 도는 몸통 + 빨간 녹화 불빛."""
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        back = pygame.Vector2(math.cos(math.radians(self.base)), math.sin(math.radians(self.base)))
        mount = (sx - back.x * 10, sy - back.y * 10)
        pygame.draw.line(surface, (14, 12, 20), mount, (sx, sy), 6)
        pygame.draw.line(surface, (90, 92, 106), mount, (sx, sy), 3)
        f = self.facing
        side = pygame.Vector2(-f.y, f.x)
        c = pygame.Vector2(sx, sy) + f * 6
        body = [c - f * 9 + side * 6, c + f * 9 + side * 5, c + f * 9 - side * 5, c - f * 9 - side * 6]
        col = (150, 210, 255) if self.frozen > 0 else (196, 198, 210)
        pygame.draw.polygon(surface, (14, 12, 20), [q + pygame.Vector2(1, 1) for q in body])
        pygame.draw.polygon(surface, col, body)
        lens = c + f * 9
        pygame.draw.circle(surface, (14, 12, 20), lens, 5)
        pygame.draw.circle(surface, (20, 20, 30) if self.blind > 0 else (70, 160, 255), lens, 3)
        rec = c - f * 4 + side * 3
        if self.alarm > 0 or int(t * 2) % 2 == 0:
            pygame.draw.circle(surface, (255, 60, 60), rec, 2)
        if self.alarm > 0 and int(t * 8) % 2 == 0:      # 경보: 빨간 빛이 번쩍
            glow = pygame.Surface((90, 90), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 40, 40, 90), (45, 45), 44)
            surface.blit(glow, (sx - 45, sy - 45))
        if 0 < self.suspicion < 1 and not self.disabled:  # 찍히는 중 게이지
            w = 34
            pygame.draw.rect(surface, (10, 10, 16), (sx - w // 2 - 2, sy - 30, w + 4, 8))
            pygame.draw.rect(surface, (255, 190, 60), (sx - w // 2, sy - 28, int(w * self.suspicion), 4))
