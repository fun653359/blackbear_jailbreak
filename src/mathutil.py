"""작은 벡터 도구."""
import pygame


def turn_toward(current, target, max_degrees):
    """current 방향을 target 쪽으로 최대 max_degrees만큼 '회전'시킨 새 벡터.

    두 벡터를 선형 보간(lerp)하면 정반대 방향일 때 서로 상쇄돼서
    방향이 안 바뀌고 멈춘다. 그래서 각도 차이를 구해 회전시킨다.
    """
    target = pygame.Vector2(target)
    if target.length_squared() == 0:
        return pygame.Vector2(current)
    current = pygame.Vector2(current)
    if current.length_squared() == 0:
        return target.normalize()
    diff = (current.angle_to(target) + 180) % 360 - 180   # -180 ~ 180도로 맞춤
    step = max(-max_degrees, min(max_degrees, diff))
    return current.normalize().rotate(step)
