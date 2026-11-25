import pygame

from src.decor import find_furniture
from src.decor import sprite as decor_sprite
from src.settings import TILE_SIZE
from src.tiles import (ASPHALT, BARRIER, BARS, DOOR, EXIT, GUARD_BLOCKED, LINE, LOCKED, OPAQUE, OPENED,
                       SOLID, VENT, WALL)


class TileMap:
    """타일 2차원 배열 + 충돌·그리기.  — 담당: 양다니엘 (맵·이동·충돌)"""

    def __init__(self, tiles, assets, theme="prison", decor=None):
        self.tiles = [list(row) for row in tiles]  # 문이 열리면 바뀌므로 복사본
        self.height = len(tiles)
        self.width = len(tiles[0]) if tiles else 0
        self.world_width = self.width * TILE_SIZE
        self.world_height = self.height * TILE_SIZE
        self.assets = assets
        self.theme = theme
        self.decor = decor                                     # 이 스테이지의 가구 종류 (src/decor.py)
        self.furniture = find_furniture(self.tiles) if decor else {}
        self.floor_variants = self._build_floor_variants(assets.floor)
        self._door_shade = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
        self._door_shade.fill((0, 0, 0, 55))
        self._outdoor_wall = assets.barrier.copy()
        self._outdoor_wall.fill((120, 120, 130), special_flags=pygame.BLEND_RGB_MULT)

    def _build_floor_variants(self, floor):
        variants = []
        for angle in (0, 90, 180, 270):
            rotated = pygame.transform.rotate(floor, angle)
            if rotated.get_size() != (TILE_SIZE, TILE_SIZE):
                rotated = pygame.transform.scale(rotated, (TILE_SIZE, TILE_SIZE))
            variants.append(rotated.convert())
            variants.append(pygame.transform.flip(rotated, True, False).convert())
        return tuple(variants)

    def _hash(self, x, y):
        return x * 73856093 ^ y * 19349663 ^ (x + 13) * 83492791

    def _floor_image(self, x, y):
        # 타일마다 방향/각도가 달라 보이게 좌표 해시로 고정.
        if self.theme == "outdoor":
            return self.assets.asphalt[self._hash(x, y) % 2]
        return self.floor_variants[self._hash(x, y) % len(self.floor_variants)]

    # ── 규칙 ──
    def in_bounds(self, tile_x, tile_y):
        return 0 <= tile_x < self.width and 0 <= tile_y < self.height

    def get(self, tile_x, tile_y):
        return self.tiles[tile_y][tile_x] if self.in_bounds(tile_x, tile_y) else WALL

    def set_tile(self, tile_x, tile_y, value):
        if self.in_bounds(tile_x, tile_y):
            self.tiles[tile_y][tile_x] = value

    def is_solid(self, tile_x, tile_y):
        if not self.in_bounds(tile_x, tile_y):
            return True
        return self.tiles[tile_y][tile_x] in SOLID

    def passable(self, tile_x, tile_y):
        return not self.is_solid(tile_x, tile_y)

    def guard_passable(self, tile_x, tile_y):
        """간수가 걸을 수 있는 칸 (환풍구는 못 들어감). 같은 BFS에 이 함수를 주면 간수 길이 된다."""
        return self.passable(tile_x, tile_y) and self.tiles[tile_y][tile_x] not in GUARD_BLOCKED

    def is_opaque(self, tile_x, tile_y):
        if not self.in_bounds(tile_x, tile_y):
            return True
        return self.tiles[tile_y][tile_x] in OPAQUE

    def _is_open(self, tile_x, tile_y):
        if tile_x < 0 or tile_y < 0 or tile_x >= self.width or tile_y >= self.height:
            return False
        t = self.tiles[tile_y][tile_x]
        return t not in SOLID and t != VENT       # 환풍구는 벽처럼 보이게

    def solids_near(self, rect):
        left = max(0, rect.left // TILE_SIZE)
        right = min(self.width - 1, rect.right // TILE_SIZE)
        top = max(0, rect.top // TILE_SIZE)
        bottom = min(self.height - 1, rect.bottom // TILE_SIZE)
        for ty in range(top, bottom + 1):
            for tx in range(left, right + 1):
                if self.tiles[ty][tx] in SOLID:
                    yield pygame.Rect(
                        tx * TILE_SIZE, ty * TILE_SIZE, TILE_SIZE, TILE_SIZE
                    )

    def rect_hits_solid(self, rect):
        if rect.left < 0 or rect.top < 0 or rect.right > self.world_width or rect.bottom > self.world_height:
            return True
        return any(rect.colliderect(s) for s in self.solids_near(rect))

    def collide_x(self, rect, vx):
        if vx == 0:
            return False
        hit = False
        for solid in self.solids_near(rect):
            if rect.colliderect(solid):
                hit = True
                if vx > 0:
                    rect.right = solid.left
                else:
                    rect.left = solid.right
        return hit

    def collide_y(self, rect, vy):
        if vy == 0:
            return False
        hit = False
        for solid in self.solids_near(rect):
            if rect.colliderect(solid):
                hit = True
                if vy > 0:
                    rect.bottom = solid.top
                else:
                    rect.top = solid.bottom
        return hit

    # ── 그리기 ──
    def draw(self, surface, camera, time_sec=0.0):
        view = camera.view_rect()
        start_x = max(0, view.left // TILE_SIZE - 1)
        end_x = min(self.width, view.right // TILE_SIZE + 2)
        start_y = max(0, view.top // TILE_SIZE - 1)
        end_y = min(self.height, view.bottom // TILE_SIZE + 2)
        a = self.assets
        exit_frame = int(time_sec * 3) % 2

        for ty in range(start_y, end_y):
            for tx in range(start_x, end_x):
                tile = self.tiles[ty][tx]
                px, py = camera.world_to_screen(tx * TILE_SIZE, ty * TILE_SIZE)
                dest = (round(px), round(py))
                if tile == VENT:          # 벽 속 환풍구: 벽 그림 위에 쇠창살 덮개
                    surface.blit(a.wall, dest)
                    surface.blit(a.vent, dest)
                elif tile == WALL and (tx, ty) in self.furniture:      # 방 가운데 가구 (규칙은 벽 그대로)
                    surface.blit(self._floor_image(tx, ty), dest)
                    frame = int(time_sec * 6 + tx) % 4 if self.decor in ("washer", "console") else 0
                    surface.blit(decor_sprite(self.decor, self.furniture[(tx, ty)], self._hash(tx, ty), frame), dest)
                elif tile == WALL:
                    if self.theme == "outdoor":
                        surface.blit(self._outdoor_wall, dest)
                    else:
                        surface.blit(a.wall, dest)
                        self._draw_wall_lip(surface, dest, tx, ty)
                elif tile == BARRIER:
                    surface.blit(self._floor_image(tx, ty), dest)
                    surface.blit(a.barrier, dest)
                elif tile == BARS:
                    surface.blit(self._floor_image(tx, ty), dest)
                    surface.blit(a.bars, dest)
                else:
                    surface.blit(self._floor_image(tx, ty), dest)
                    if self.theme != "outdoor":
                        self._draw_ao(surface, dest, tx, ty)
                    if tile == DOOR:
                        surface.blit(self._door_shade, dest)
                    elif tile == LOCKED:
                        surface.blit(a.door_locked, dest)
                    elif tile == OPENED:
                        surface.blit(a.door_open, dest)
                    elif tile == EXIT:
                        surface.blit(a.exit[exit_frame], dest)
                    elif tile == LINE:
                        surface.blit(a.parking_line, dest)
                    elif tile == ASPHALT:
                        pass

    def _draw_wall_lip(self, surface, dest, tx, ty):
        x, y = dest
        if self._is_open(tx, ty + 1):
            pygame.draw.rect(surface, (22, 18, 18), (x, y + TILE_SIZE - 6, TILE_SIZE, 6))
        if self._is_open(tx, ty - 1):                       # 벽 윗면 가장자리: 빛 받는 2px 선 + 그 위 어두운 턱
            pygame.draw.rect(surface, (16, 14, 14), (x, y, TILE_SIZE, 4))
            surface.blit(_wall_top_light(), (x, y + 4))

    def _draw_ao(self, surface, dest, tx, ty):
        """벽 바로 옆 바닥에 드리운 그림자 (벽이 솟아 보이게). 4px 계단 그라데이션."""
        north = self.get(tx, ty - 1) in (WALL, VENT, LOCKED)
        west = self.get(tx - 1, ty) in (WALL, VENT, LOCKED)
        east = self.get(tx + 1, ty) in (WALL, VENT, LOCKED)
        if north:
            surface.blit(_ao("n"), dest)
        if west:
            surface.blit(_ao("w"), dest)
        if east:
            surface.blit(_ao("e"), dest)


_AO = {}
_TOP_LIGHT = None


def _ao(side):
    """바닥 그림자 조각 (방향별로 한 번만 만든다): 북쪽 벽 16px, 옆 벽 8px."""
    img = _AO.get(side)
    if img is None:
        img = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
        if side == "n":
            for i, a in enumerate((110, 74, 44, 20)):
                img.fill((0, 0, 6, a), (0, i * 4, TILE_SIZE, 4))
        else:
            for i, a in enumerate((70, 30)):
                x = i * 4 if side == "w" else TILE_SIZE - 4 - i * 4
                img.fill((0, 0, 6, a), (x, 0, 4, TILE_SIZE))
        _AO[side] = img
    return img


def _wall_top_light():
    global _TOP_LIGHT
    if _TOP_LIGHT is None:
        _TOP_LIGHT = pygame.Surface((TILE_SIZE, 2), pygame.SRCALPHA)
        _TOP_LIGHT.fill((255, 230, 200, 46))
    return _TOP_LIGHT
