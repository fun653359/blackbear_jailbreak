import math
import random

import pygame

from src.settings import TILE_SIZE
from src.tiles import SOLID


class Torch:
    def __init__(self, tile_x, tile_y, image, tiles, bob=True):
        self.tile = (tile_x, tile_y)
        self.image = image
        self.bob = bob
        self.phase = random.uniform(0, math.tau)
        offset = _offset_toward_open(tiles, tile_x, tile_y)
        self.pos = pygame.Vector2(
            (tile_x + 0.5) * TILE_SIZE + offset.x,
            (tile_y + 0.5) * TILE_SIZE + offset.y,
        )

    def flicker(self, time_sec):
        wave = 0.55 * math.sin(time_sec * 8.2 + self.phase)
        wave += 0.45 * math.sin(time_sec * 16.4 + self.phase * 2.1)
        return 0.52 + 0.48 * ((wave + 1.0) * 0.5)

    def draw(self, surface, camera):
        rect = self.image.get_rect(center=(self.pos.x, self.pos.y))
        sx, sy = camera.world_to_screen(rect.x, rect.y)
        bob = math.sin(pygame.time.get_ticks() / 150.0 + self.phase) * 1.1 if self.bob else 0
        surface.blit(self.image, (round(sx), round(sy + bob)))


def _offset_toward_open(tiles, tx, ty):
    height = len(tiles)
    width = len(tiles[0])
    for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        nx, ny = tx + dx, ty + dy
        if 0 <= nx < width and 0 <= ny < height and tiles[ny][nx] not in SOLID:
            return pygame.Vector2(dx, dy) * (TILE_SIZE * 0.28)
    return pygame.Vector2(0, 0)
