"""플레이어 시야 = 캐릭터 시점.

캐릭터 둘레 360°를 비춘다. 벽에 가린 칸은 lighting.py가 visible_tiles(브레젠험)로 완전히 어둡게 지운다.
(원래는 마우스로 돌리는 85° 부채꼴 손전등이라 옆·뒤가 안 보였다.)
"""
import pygame

from src.settings import VISION_SEE_RANGE


def make_soft_light(radius, color, plateau):
    """안쪽(plateau 비율)은 밝기 그대로, 바깥으로 갈수록 부드럽게 어두워지는 원.

    바깥 원부터 안쪽으로 겹쳐 그려서, 한 점씩 칠하는 것보다 훨씬 빠르다.
    """
    size = radius * 2
    surf = pygame.Surface((size, size))
    surf.fill((0, 0, 0))
    inner = radius * plateau
    cr, cg, cb = color
    for r in range(radius, 0, -2):
        if r <= inner:
            k = 1.0
        else:
            t = (radius - r) / (radius - inner)  # 가장자리 0 → 안쪽 1
            k = t * t * (3 - 2 * t)              # smoothstep: 끝이 딱 끊기지 않게
        pygame.draw.circle(surf, (int(cr * k), int(cg * k), int(cb * k)), (radius, radius), r)
        if r <= inner:
            break  # 이 원이 안쪽을 전부 채웠다
    return surf.convert()


def can_see(origin, target, max_range=VISION_SEE_RANGE):
    """벽 가림은 따로 검사하고, 여기서는 거리만 본다 (방향 상관없음)."""
    return pygame.Vector2(target).distance_to(origin) <= max_range
