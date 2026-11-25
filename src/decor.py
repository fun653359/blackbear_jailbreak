"""스테이지마다 다른 '가구' — 방 한가운데 홀로 선 작은 벽 덩어리를 그 방에 맞는 물건으로 그린다.

타일 번호는 그대로 WALL(못 지나가고 시야를 가림)이라 게임 규칙은 하나도 안 바뀐다. 그림만 바뀜.
  1 감옥 B동   → 간수 책상 (서류·머그컵)
  2 감시 복도  → 철제 서류함
  3 세탁실     → 드럼 세탁기 (창 안에서 빨래가 돈다)
  4 감시탑     → 감시 모니터 콘솔
팀 타일(32px 그림을 2배)과 같은 도트 크기가 되도록 32px 캔버스에 그리고 2배로 키운다.

어떤 벽이 '가구'인가: 지도 테두리에 닿지 않는 벽 덩어리 중 8칸 이하 (BFS로 덩어리를 찾는다).
"""
from collections import deque

import pygame

from src.settings import TILE_SIZE
from src.tiles import WALL

STAGE_DECOR = {1: "desk", 2: "cabinet", 3: "washer", 4: "console"}
MAX_PIECE = 8


def find_furniture(tiles):
    """테두리에 안 닿은 작은 벽 덩어리 칸들 → {(x, y): (위·아래·왼·오른쪽이 열렸나)}."""
    h, w = len(tiles), len(tiles[0])
    seen = set()
    out = {}
    for sy in range(h):
        for sx in range(w):
            if tiles[sy][sx] != WALL or (sx, sy) in seen:
                continue
            group, edge = [], False
            q = deque([(sx, sy)])
            seen.add((sx, sy))
            while q:                                   # BFS: 붙어 있는 벽을 한 덩어리로
                x, y = q.popleft()
                group.append((x, y))
                if x in (0, w - 1) or y in (0, h - 1):
                    edge = True
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen and tiles[ny][nx] == WALL:
                        seen.add((nx, ny))
                        q.append((nx, ny))
            if edge or len(group) > MAX_PIECE:
                continue
            for x, y in group:
                out[(x, y)] = (tiles[y - 1][x] != WALL, tiles[y + 1][x] != WALL,
                               tiles[y][x - 1] != WALL, tiles[y][x + 1] != WALL)
    return out


_CACHE = {}


def sprite(kind, sides, variant=0, frame=0):
    """sides = (위, 아래, 왼, 오른쪽이 열렸나) — 책상·콘솔은 붙은 칸끼리 한 덩어리로 이어 그린다."""
    key = (kind, sides, variant % 4, frame % 4)
    img = _CACHE.get(key)
    if img is None:
        c = pygame.Surface((32, 32), pygame.SRCALPHA)
        top, bottom, left, right = sides
        _DRAW[kind](c, top, bottom, variant % 4, frame % 4)
        if kind in ("desk", "console"):                        # 바깥 가장자리에만 테두리
            ink = (30, 20, 16) if kind == "desk" else (16, 18, 24)
            if left:
                c.fill(ink, (0, 0, 1, 32))
            if right:
                c.fill(ink, (31, 0, 1, 32))
            if top:
                c.fill(ink, (0, 0, 32, 1))
        img = pygame.transform.scale(c, (TILE_SIZE, TILE_SIZE))
        _CACHE[key] = img
    return img


def _box(c, rect, col):
    c.fill(col, rect)


def _desk(c, top, bottom, v, f):
    wood, wood_d, wood_l, ink = (128, 84, 52), (84, 52, 34), (162, 112, 70), (30, 20, 16)
    face = 12 if bottom else 0
    _box(c, (0, 0, 32, 32 - face), wood)
    for y in range(4, 32 - face, 6):                          # 나뭇결
        _box(c, (0, y, 32, 1), wood_d)
    if top:
        _box(c, (0, 0, 32, 2), wood_l)
    if bottom:                                                 # 앞면 + 서랍 손잡이
        _box(c, (0, 20, 32, 12), wood_d)
        _box(c, (0, 20, 32, 1), ink)
        _box(c, (6, 25, 6, 2), (196, 164, 96))
        _box(c, (20, 25, 6, 2), (196, 164, 96))
    if v == 0:                                                 # 서류 뭉치
        _box(c, (5, 5, 12, 9), (226, 222, 206))
        _box(c, (7, 3, 12, 9), (240, 238, 226))
        for y in (5, 7, 9):
            _box(c, (9, y, 8, 1), (150, 150, 160))
    elif v == 2:                                               # 머그컵
        _box(c, (12, 6, 7, 7), (200, 60, 54))
        _box(c, (19, 8, 2, 3), (200, 60, 54))
        _box(c, (13, 7, 5, 2), (60, 34, 20))
    elif v == 3 and bottom:                                    # 열쇠 고리 걸이 (빈 자리)
        _box(c, (8, 6, 14, 6), (70, 70, 80))
        for x in (10, 14, 18):
            _box(c, (x, 8, 2, 4), (200, 180, 90))


def _cabinet(c, top, bottom, v, f):
    body, dark, light, ink = (88, 104, 112), (60, 72, 80), (124, 142, 150), (22, 28, 34)
    _box(c, (0, 0, 32, 32), body)
    _box(c, (0, 0, 1, 32), ink)
    _box(c, (31, 0, 1, 32), ink)
    _box(c, (15, 0, 2, 32), dark)                              # 두 칸 사이
    if top:
        _box(c, (0, 0, 32, 3), light)
        _box(c, (0, 3, 32, 1), ink)
    for x0 in (2, 18):
        for y0 in (6, 19):
            _box(c, (x0, y0, 12, 11), dark)
            _box(c, (x0 + 1, y0 + 1, 10, 9), body)
            _box(c, (x0 + 3, y0 + 2, 6, 3), (222, 216, 190))   # 이름표
            _box(c, (x0 + 4, y0 + 7, 4, 2), (190, 196, 204))   # 손잡이
    if bottom:
        _box(c, (0, 30, 32, 2), ink)


def _washer(c, top, bottom, v, f):
    body, edge, panel, ink = (204, 210, 218), (150, 158, 172), (168, 176, 190), (40, 44, 58)
    _box(c, (1, 0, 30, 32), body)
    _box(c, (1, 0, 1, 32), edge)
    _box(c, (30, 0, 1, 32), edge)
    _box(c, (0, 0, 1, 32), ink)
    _box(c, (31, 0, 1, 32), ink)
    _box(c, (1, 0, 30, 6), panel)                              # 위 조작판
    _box(c, (1, 6, 30, 1), edge)
    _box(c, (4, 2, 3, 2), (90, 220, 140) if (f + v) % 2 else (40, 120, 80))   # 작동 불빛
    _box(c, (22, 2, 5, 3), (110, 116, 130))                    # 다이얼
    _box(c, (24, 1, 1, 1), (110, 116, 130))
    pygame.draw.circle(c, (110, 118, 134), (16, 19), 10)       # 문 테두리
    pygame.draw.circle(c, (30, 40, 62), (16, 19), 8)           # 창
    pygame.draw.circle(c, (54, 96, 150), (16, 21), 6)          # 물
    spots = ((-3, 0), (0, 3), (3, 0), (0, -3))
    for k in range(2):                                         # 빨래가 빙글빙글 (4프레임)
        dx, dy = spots[(f + k * 2 + v) % 4]
        _box(c, (15 + dx, 20 + dy, 3, 3), ((230, 120, 110) if k == 0 else (240, 230, 170)))
    _box(c, (11, 13, 3, 2), (200, 226, 255))                   # 유리 반짝
    if bottom:
        _box(c, (1, 30, 30, 2), edge)


def _console(c, top, bottom, v, f):
    metal, dark, ink = (58, 62, 78), (38, 40, 52), (16, 18, 24)
    _box(c, (0, 0, 32, 32), metal)
    _box(c, (0, 0, 32, 1), (92, 98, 120))
    for x0 in (2, 17):                                         # 모니터 두 대
        _box(c, (x0, 3, 13, 11), ink)
        glow = (70, 200, 120) if (x0 + f + v) % 3 else (90, 230, 150)
        _box(c, (x0 + 1, 4, 11, 9), (20, 60, 40))
        for y in range(5, 12, 2):                              # 주사선
            _box(c, (x0 + 1, y, 11, 1), (26, 80, 54))
        _box(c, (x0 + 3, 6 + (f + x0) % 4, 5, 2), glow)        # 움직이는 점 (감시 화면)
    _box(c, (0, 16, 32, 2), dark)
    for x in range(3, 30, 4):                                  # 버튼 줄
        col = (220, 70, 60) if (x // 4 + f) % 5 == 0 else (150, 156, 170)
        _box(c, (x, 20, 2, 2), col)
    if bottom:
        _box(c, (0, 25, 32, 7), dark)
        _box(c, (0, 25, 32, 1), ink)


_DRAW = {"desk": _desk, "cabinet": _cabinet, "washer": _washer, "console": _console}


def streetlamp():
    """밖(택시 승강장) 벽에 붙은 가로등 — 감옥 횃불 대신. 32px → 2배."""
    img = _CACHE.get("lamp")
    if img is None:
        c = pygame.Surface((16, 32), pygame.SRCALPHA)
        _box(c, (7, 8, 2, 24), (70, 74, 88))                   # 기둥
        _box(c, (7, 8, 1, 24), (110, 114, 130))
        _box(c, (3, 3, 10, 4), (54, 58, 72))                   # 갓
        _box(c, (4, 7, 8, 2), (255, 236, 170))                 # 불빛
        _box(c, (5, 9, 6, 1), (255, 250, 220))
        _box(c, (5, 29, 6, 3), (54, 58, 72))                   # 받침
        img = pygame.transform.scale(c, (32, 64))
        _CACHE["lamp"] = img
    return img
