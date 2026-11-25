import pygame

from src.settings import CAMERA_LERP, CAMERA_LOOK_Y


def _clamp(value, low, high):
    return max(low, min(high, value))


class Camera:
    def __init__(self, view_w, view_h, world_w, world_h):
        self.view_w = view_w
        self.view_h = view_h
        self.world_w = world_w
        self.world_h = world_h
        self.pos = pygame.Vector2(0, 0)

    def _desired(self, target):
        max_x = max(0, self.world_w - self.view_w)
        max_y = max(0, self.world_h - self.view_h)
        return pygame.Vector2(
            _clamp(target.x - self.view_w / 2, 0, max_x),
            _clamp(target.y - self.view_h * CAMERA_LOOK_Y, 0, max_y),
        )

    def snap(self, target):
        self.pos = self._desired(target)

    def follow(self, target, dt):
        desired = self._desired(target)
        self.pos += (desired - self.pos) * min(1.0, CAMERA_LERP * dt)

    def world_to_screen(self, x, y):
        return x - self.pos.x, y - self.pos.y

    def screen_to_world(self, x, y):
        return pygame.Vector2(x + self.pos.x, y + self.pos.y)

    def view_rect(self):
        return pygame.Rect(int(self.pos.x), int(self.pos.y), self.view_w, self.view_h)
