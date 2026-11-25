"""애니메이션 도우미: 이징(속도 곡선)과 확대·회전 그림 캐시.

이징 함수는 0~1 사이 진행도 t를 받아 0~1(가끔 살짝 넘게) 값을 돌려준다.
- ease_out_cubic : 빠르게 시작해서 부드럽게 멈춤 (날아오는 물체)
- ease_out_back  : 목표를 살짝 넘었다가 돌아옴 (톡 튀어나오는 아이콘)
- ease_out_bounce: 바닥에 떨어져 통통 튐 (쓰러지는 간수)
"""
import math

import pygame


def clamp01(t):
    return 0.0 if t < 0 else (1.0 if t > 1 else t)


def lerp(a, b, t):
    return a + (b - a) * t


def ease_out_cubic(t):
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def ease_in_cubic(t):
    t = clamp01(t)
    return t * t * t


def ease_in_out_sine(t):
    t = clamp01(t)
    return -(math.cos(math.pi * t) - 1) / 2


def ease_out_back(t, s=1.70158):
    t = clamp01(t) - 1
    return t * t * ((s + 1) * t + s) + 1


def ease_out_bounce(t):
    t = clamp01(t)
    n, d = 7.5625, 2.75
    if t < 1 / d:
        return n * t * t
    if t < 2 / d:
        t -= 1.5 / d
        return n * t * t + 0.75
    if t < 2.5 / d:
        t -= 2.25 / d
        return n * t * t + 0.9375
    t -= 2.625 / d
    return n * t * t + 0.984375


def pop(t, duration=0.35, peak=1.35):
    """시작하면 peak 배로 커졌다가 1로 돌아오는 크기 (0초면 peak)."""
    if t >= duration:
        return 1.0
    k = clamp01(t / duration)
    return peak - (peak - 1.0) * ease_out_back(k, 3.0)


# ── 그림 캐시: 매 프레임 transform을 새로 하면 느려서 결과를 저장해 둔다 ──
_cache = {}


def _remember(key, source, make):
    """key에 id(source)가 들어 있으므로, 원본이 같은 객체일 때만 저장된 그림을 쓴다
    (원본이 지워지고 다른 그림이 같은 id를 받는 경우를 막는다)."""
    hit = _cache.get(key)
    if hit is not None and hit[0] is source:
        return hit[1]
    if len(_cache) > 600:
        _cache.clear()
    img = make()
    _cache[key] = (source, img)
    return img


def blit_alpha(surface, image, pos, alpha):
    """투명도를 줘서 그리기 (원본 그림은 건드리지 않음)."""
    alpha = int(alpha)
    if alpha <= 0:
        return
    if alpha < 255:
        image = image.copy()
        image.set_alpha(alpha)
    surface.blit(image, pos)


def scaled(image, k):
    """정수 배가 아니어도 도트가 번지지 않게 가장 가까운 픽셀로 확대 (0.05 단위로 캐시)."""
    k = round(k * 20) / 20
    if k == 1.0:
        return image
    w, h = image.get_size()
    size = (max(1, round(w * k)), max(1, round(h * k)))
    return _remember(("s", id(image), k), image, lambda: pygame.transform.scale(image, size))


def squashed(image, kx, ky):
    kx, ky = round(kx * 20) / 20, round(ky * 20) / 20
    if kx == 1.0 and ky == 1.0:
        return image
    w, h = image.get_size()
    size = (max(1, round(w * kx)), max(1, round(h * ky)))
    return _remember(("q", id(image), kx, ky), image, lambda: pygame.transform.scale(image, size))


def rotated(image, angle):
    """각도는 3도 단위로 반올림해 캐시."""
    angle = round(angle / 3) * 3 % 360
    if angle == 0:
        return image
    return _remember(("r", id(image), angle), image, lambda: pygame.transform.rotate(image, angle))


def tinted(image, color, mode="add"):
    flag = pygame.BLEND_RGB_ADD if mode == "add" else pygame.BLEND_RGB_MULT

    def make():
        img = image.copy()
        img.fill(color, special_flags=flag)
        return img
    return _remember(("t", id(image), color, mode), image, make)
