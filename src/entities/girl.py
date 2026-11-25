"""여자친구 — 택시기사를 쓰러뜨리면 택시 문이 열리고 내려서 흑곰에게 달려온다 (엔딩 연출).

door → pop(톡 튀어나옴) → run(달려옴) → hug(하트) → done 순서로만 진행되는 작은 상태 기계.
"""
import math

import pygame

from src import anim
from src.entities.effects import Bubble, Heart, Sparkle

RUN_SPEED = 230
HUG_DIST = 46
DOOR_TIME = 0.6      # 택시 문이 열리는 동안
HUG_TIME = 1.9       # 안고 하트가 피어오르는 시간


class Girl:
    def __init__(self, frames, taxi):
        self.frames = frames
        self.taxi = taxi
        door = taxi.door_rects()[1]                                           # 아래쪽(앞쪽) 문 옆에서 내린다
        self.pos = pygame.Vector2(door.right + 18, taxi.rect.bottom + 30)
        self.state = "door"
        self.t = 0.0
        self.anim_t = 0.0
        self.heart_t = 0.0
        self.right = True

    @property
    def done(self):
        return self.state == "done"

    def _go(self, state):
        self.state, self.t = state, 0.0

    def update(self, dt, world):
        self.t += dt
        self.anim_t += dt
        p = world.player
        if self.state == "door":
            if self.t >= DOOR_TIME:
                self._go("pop")
                world.effects.append(Sparkle(self.pos + pygame.Vector2(0, -40), (255, 170, 200), 10, 40, 0.7))
                world.effects.append(Bubble(self, "자기야!!", 1.6, (200, 40, 90), offset=96))
                world.audio.play("pickup")
        elif self.state == "pop":
            if self.t >= 0.35:
                self._go("run")
        elif self.state == "run":
            d = p.feet - self.pos
            if d.length() <= HUG_DIST:
                self._go("hug")
                world.effects.append(Bubble(p, "보고 싶었어…!", 1.6, (40, 40, 60), offset=104))
                world.audio.play("clear", 0.6)
                return
            self.right = d.x >= 0
            self.pos += d.normalize() * min(RUN_SPEED * dt, d.length() - HUG_DIST + 1)
        elif self.state == "hug":
            self.heart_t -= dt
            if self.heart_t <= 0:                       # 둘 사이에서 하트가 퐁퐁
                self.heart_t = 0.22
                mid = (self.pos + p.feet) / 2 + pygame.Vector2(0, -70)
                world.effects.append(Heart(mid))
            if self.t >= HUG_TIME:
                self._go("done")

    def draw(self, surface, camera):
        if self.state == "door":
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        from src.player import _shadow_image
        shadow = _shadow_image()                        # 흑곰과 같은 도트 그림자
        surface.blit(shadow, shadow.get_rect(center=(sx, sy - 2)))
        # 그림: 0·1 정면(숨쉬기), 2·3 오른쪽으로 걷기 — 왼쪽으로 갈 땐 뒤집음
        if self.state == "run":
            step = int(self.anim_t * 8) % 2
            img = self.frames[2 + step]
            lift = 2 if step else 0
        else:
            img = self.frames[int(self.anim_t * 2) % 2]
            lift = 0
        if not self.right and self.state == "run":
            img = anim.flipped(img) if hasattr(anim, "flipped") else pygame.transform.flip(img, True, False)
        if self.state == "pop":                         # 문에서 톡 튀어나옴
            k = anim.pop(self.t, 0.35, 1.4)
            img = anim.squashed(img, 1 / k, k)
            lift = int(30 * math.sin(math.pi * min(1.0, self.t / 0.35)))
        elif self.state in ("hug", "done"):             # 제자리 콩콩
            lift = int(abs(math.sin(self.anim_t * 7)) * 8)
        surface.blit(img, img.get_rect(midbottom=(sx, sy - lift)))
