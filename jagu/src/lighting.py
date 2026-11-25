import pygame

from src.settings import (
    AMBIENT_LIGHT,
    PLAYER_LIGHT_COLOR,
    PLAYER_LIGHT_RADIUS,
    TORCH_CORE_COLOR,
    TORCH_CORE_RADIUS,
    TORCH_HIDDEN_STRENGTH,
    TORCH_LIGHT_COLOR,
    TORCH_LIGHT_RADIUS,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from src.settings import VISION_SIGHT_COLOR, VISION_SIGHT_PLATEAU, VISION_SIGHT_RADIUS
from src.vision import make_soft_light


def _make_light(radius, color):
    size = radius * 2
    surf = pygame.Surface((size, size))
    surf.fill((0, 0, 0))
    pixels = pygame.PixelArray(surf)
    cr, cg, cb = color
    radius_sq = float(radius * radius)
    for y in range(size):
        dy = y - radius
        dy_sq = dy * dy
        for x in range(size):
            dx = x - radius
            dist_sq = dx * dx + dy_sq
            if dist_sq >= radius_sq:
                continue
            falloff = 1.0 - (dist_sq ** 0.5) / radius
            falloff *= falloff
            pixels[x, y] = (int(cr * falloff), int(cg * falloff), int(cb * falloff))
    del pixels
    return surf.convert()


def _with_strength(source, strength):
    image = source.copy()
    value = max(0, min(255, int(255 * strength)))
    image.fill((value, value, value), special_flags=pygame.BLEND_RGB_MULT)
    return image


class Lighting:
    def __init__(self):
        torch_base = _make_light(TORCH_LIGHT_RADIUS, TORCH_LIGHT_COLOR)
        self.torch_core = _make_light(TORCH_CORE_RADIUS, TORCH_CORE_COLOR)
        self.player_light = _make_light(PLAYER_LIGHT_RADIUS, PLAYER_LIGHT_COLOR)
        self.torch_frames = [
            _with_strength(torch_base, strength)
            for strength in (0.70, 0.78, 0.86, 0.93, 1.0)
        ]
        self.torch_dim_frames = [
            _with_strength(frame, TORCH_HIDDEN_STRENGTH) for frame in self.torch_frames
        ]
        self.sight = make_soft_light(VISION_SIGHT_RADIUS, VISION_SIGHT_COLOR, VISION_SIGHT_PLATEAU)
        self._lightmap = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))

    def build(self, camera, torches, player, time_sec, ambient=AMBIENT_LIGHT, visible=None, tile_size=64):
        lightmap = self._lightmap
        lightmap.fill(ambient)
        # 캐릭터 시점: 방향 상관없이 캐릭터 둘레를 비춘다 (벽 뒤는 아래 _shadow_hidden_tiles가 지움)
        self._blit_light(lightmap, camera, self.sight, player.pos)
        self._blit_light(lightmap, camera, self.player_light, player.pos)

        last = len(self.torch_frames) - 1
        for torch in torches:
            if not self._on_screen(camera, torch.pos, TORCH_LIGHT_RADIUS):
                continue
            flicker = torch.flicker(time_sec)
            idx = max(0, min(last, int(flicker * last)))
            tile = (int(torch.pos.x // tile_size), int(torch.pos.y // tile_size))
            seen = visible is None or tile in visible   # 캐릭터 눈에 보이는 횃불만 환하게
            frames = self.torch_frames if seen else self.torch_dim_frames
            self._blit_light(lightmap, camera, frames[idx], torch.pos)
            if frames is self.torch_frames:
                self._blit_light(lightmap, camera, self.torch_core, torch.pos)
        if visible is not None:
            self._shadow_hidden_tiles(lightmap, camera, visible, tile_size)
        return lightmap

    def _shadow_hidden_tiles(self, lightmap, camera, visible, tile_size):
        """플레이어 자리에서 벽에 가려 안 보이는 칸은 완전히 어둡게.
        (원래는 시선 빛이 벽을 뚫고 벽 너머 방까지 비췄다)"""
        view = camera.view_rect()
        x0, y0 = view.left // tile_size, view.top // tile_size
        x1, y1 = view.right // tile_size + 1, view.bottom // tile_size + 1
        for ty in range(y0, y1 + 1):
            for tx in range(x0, x1 + 1):
                if (tx, ty) not in visible:
                    sx, sy = camera.world_to_screen(tx * tile_size, ty * tile_size)
                    lightmap.fill((0, 0, 0), (round(sx), round(sy), tile_size, tile_size))

    def _on_screen(self, camera, pos, radius):
        sx = pos.x - camera.pos.x
        sy = pos.y - camera.pos.y
        return (
            -radius <= sx <= camera.view_w + radius
            and -radius <= sy <= camera.view_h + radius
        )

    def _blit_light(self, lightmap, camera, image, world_pos):
        rect = image.get_rect(center=(world_pos.x, world_pos.y))
        sx, sy = camera.world_to_screen(rect.x, rect.y)
        lightmap.blit(image, (round(sx), round(sy)), special_flags=pygame.BLEND_RGB_ADD)
