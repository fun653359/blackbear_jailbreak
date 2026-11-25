"""간수 시야 감지 (광선-충돌체 교차 검사).  — 담당: 김태건

간수가 플레이어를 '본다'의 조건 3가지
1. 거리   : 플레이어가 시야 거리 안에 있다.
2. 시야각 : 간수가 보는 방향과 플레이어 쪽 방향의 각도가 시야각/2 이하.
            → 두 단위벡터의 내적 = cos(사이각). 내적 >= cos(시야각/2) 이면 안쪽.
3. 가림   : 간수 → 플레이어 직선이 벽 칸을 지나지 않는다.
            → 브레젠험 직선 알고리즘으로 두 칸 사이를 한 칸씩 밟으며 벽인지 검사.

브레젠험을 쓰는 이유
- 정수 덧셈·뺄셈만으로 '직선이 지나가는 칸'을 순서대로 구할 수 있다.
- 격자 게임에서 칸 단위로 벽을 판정하기에 딱 맞다.

이 파일은 pygame 없이 (x, y) 튜플만 다룬다.
"""
import math


# ── 1. 브레젠험 직선 ──────────────────────────────────────────
def bresenham(x0, y0, x1, y1):
    """(x0, y0)에서 (x1, y1)까지 직선이 지나가는 칸을 순서대로 돌려준다 (양 끝 포함)."""
    cells = []
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy  # 오차 누적값: 직선에서 얼마나 벗어났는지
    while True:
        cells.append((x0, y0))
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:  # x 쪽으로 한 칸
            err += dy
            x0 += sx
        if e2 <= dx:  # y 쪽으로 한 칸
            err += dx
            y0 += sy
    return cells


def has_line_of_sight(a, b, blocks):
    """칸 a에서 칸 b가 보이는지. 양 끝 칸을 뺀 중간 칸 중 벽이 있으면 False.

    blocks(x, y) -> 그 칸이 시야를 가리면 True
    """
    for cell in bresenham(a[0], a[1], b[0], b[1])[1:-1]:
        if blocks(*cell):
            return False
    return True


# ── 2. 시야각 (내적) ─────────────────────────────────────────
def _normalize(v):
    length = math.hypot(v[0], v[1])
    if length == 0:
        return (0.0, 0.0)
    return (v[0] / length, v[1] / length)


def in_view_cone(origin, facing, target, fov_deg, max_range):
    """target이 origin에서 facing 방향, 시야각 fov_deg, 거리 max_range 안에 있는지 (벽 무시)."""
    dx, dy = target[0] - origin[0], target[1] - origin[1]
    dist = math.hypot(dx, dy)
    if dist > max_range:
        return False
    if dist < 1e-6:
        return True
    f = _normalize(facing)
    if f == (0.0, 0.0):
        return False
    dot = f[0] * dx / dist + f[1] * dy / dist  # = cos(사이각)
    return dot >= math.cos(math.radians(fov_deg / 2))


def can_detect(guard_pos, facing, target_pos, tile_size, blocks, fov_deg, max_range, near_range=0.0):
    """간수가 target을 볼 수 있는지 (거리 + 시야각 + 벽 가림).

    guard_pos, target_pos : 월드 좌표(픽셀)
    near_range           : 이 거리 안이면 시야각과 상관없이 인기척으로 알아챔
    """
    dist = math.hypot(target_pos[0] - guard_pos[0], target_pos[1] - guard_pos[1])
    if dist > max_range:
        return False
    if dist > near_range and not in_view_cone(guard_pos, facing, target_pos, fov_deg, max_range):
        return False
    a = (int(guard_pos[0] // tile_size), int(guard_pos[1] // tile_size))
    b = (int(target_pos[0] // tile_size), int(target_pos[1] // tile_size))
    return has_line_of_sight(a, b, blocks)


def is_behind(guard_pos, facing, player_pos, max_dist, back_angle_deg=110):
    """플레이어가 간수 '등 뒤' 가까이에 있는지 (기습 판정).
    간수 정면과 플레이어 방향 사이 각도가 back_angle_deg 이상이면 등 뒤."""
    dx, dy = player_pos[0] - guard_pos[0], player_pos[1] - guard_pos[1]
    dist = math.hypot(dx, dy)
    if dist > max_dist or dist < 1e-6:
        return False
    f = _normalize(facing)
    dot = f[0] * dx / dist + f[1] * dy / dist
    return dot <= math.cos(math.radians(back_angle_deg))


# ── 3. 광선 쏘기 (시야 부채꼴 그리기용) ──────────────────────
def cast_ray(origin, angle, max_dist, tile_size, blocks, step=None):
    """origin에서 angle 방향으로 광선을 쏴서 벽에 닿는 거리(최대 max_dist)를 돌려준다.
    작은 보폭으로 전진하며 지나가는 칸이 벽인지 확인한다."""
    step = step or tile_size / 4
    ca, sa = math.cos(angle), math.sin(angle)
    d = 0.0
    while d < max_dist:
        d = min(max_dist, d + step)
        x = origin[0] + ca * d
        y = origin[1] + sa * d
        if blocks(int(x // tile_size), int(y // tile_size)):
            return max(0.0, d - step * 0.5)
    return max_dist


def view_polygon(origin, facing, fov_deg, max_dist, tile_size, blocks, rays=24):
    """벽에 잘린 시야 부채꼴의 꼭짓점 목록 [(x, y), ...] (첫 점 = origin)."""
    base = math.atan2(facing[1], facing[0])
    half = math.radians(fov_deg / 2)
    points = [tuple(origin)]
    for i in range(rays + 1):
        a = base - half + (2 * half) * i / rays
        d = cast_ray(origin, a, max_dist, tile_size, blocks)
        points.append((origin[0] + math.cos(a) * d, origin[1] + math.sin(a) * d))
    return points


# ── 4. 플레이어가 볼 수 있는 칸 (어둠 처리용) ─────────────────
def visible_tiles(center, radius, blocks, width, height):
    """center 칸에서 radius 칸 안쪽 중 브레젠험 직선으로 보이는 칸의 집합.
    벽 칸 자체는 '벽 표면이 보이는 것'이므로 포함한다."""
    cx, cy = center
    seen = set()
    r2 = radius * radius
    for y in range(max(0, cy - radius), min(height, cy + radius + 1)):
        for x in range(max(0, cx - radius), min(width, cx + radius + 1)):
            if (x - cx) ** 2 + (y - cy) ** 2 > r2:
                continue
            if has_line_of_sight(center, (x, y), blocks):
                seen.add((x, y))
    return seen
