"""보스 무대 분위기 (크리에이터 r2) — 페이즈마다 화면이 달라 보이게. 외부 그림 없이 코드로만 그린다.

1페이즈 '영업 중'      그대로 (밤거리)
2페이즈 '할증'         호박색(미터기 불빛) 색감 + 택시 지붕에 빨간 '할증' 표시등
3페이즈 '총알택시'     비 + 네온(자홍·청록) 색감, 빗줄기
막차                    붉은 색감 + 굵은 비 + 화면 가장자리가 심장 박동처럼 붉게 + 택시 지붕 '막차' 표시등과 붉은 바닥 불빛

공정성: 색감은 조명(곱하기) 단계에서만 바꾸고, 빗줄기는 '조명 뒤 · 예고 테두리 앞'에 아주 옅게 그린다.
예고 테두리(draw_overlay)·패리 원·콤보 표는 그 위에 다시 그려지므로 어두워도, 비가 와도 그대로 보인다.
"""
import math

import pygame

# 무대 색감 (곱하기 — 255면 그대로). 막차 준비(lastcall) 동안 천천히 바뀐다
GRADES = {"p1": (255, 255, 255), "p2": (255, 236, 206), "p3": (226, 214, 255), "last": (255, 196, 200)}
RAIN = {"p1": 0, "p2": 0, "p3": 70, "last": 130}          # 빗줄기 개수 (화면 전체)
SIGNS = {"p2": ("주행", (150, 120, 40)), "p3": ("주행", (150, 120, 40)), "last": ("막차", (255, 40, 40))}   # 택시 지붕 표시등 글자·색
SURCHARGE_SIGN = (255, 80, 60)   # 흑곰이 맞아 할증이 붙은 직후에만 "할증 +N" (평소엔 차분한 "주행")
MOOD_EASE = 1.2            # 색감이 바뀌는 속도 (초당 비율) — 막차 준비 2.2초 동안 거의 다 바뀐다

_edge_cache = {}


def mood_of(taxi):
    """택시 상태 → 무대 이름. 막차 준비(lastcall)부터 '막차' 분위기로 넘어간다 (컷인 뒤에도 계속 달라 보이게)."""
    if taxi is None or taxi.state == "defeated":
        return None
    if taxi.last_stand:
        return "last"
    return {1: "p1", 2: "p2", 3: "p3"}.get(taxi.phase, "p1")


class Mood:
    """지금 무대 색감을 목표 색감 쪽으로 조금씩 옮긴다 (갑자기 바뀌면 예고를 읽던 눈이 놀란다)."""

    def __init__(self):
        self.grade = [255.0, 255.0, 255.0]
        self.rain = 0.0

    def update(self, dt, name):
        """name 쪽으로 색감·비 양을 지수적으로 다가가게 한다 (k = 1 - e^(-속도·dt))."""
        if name is None:
            name = "p1"
        k = 1.0 - math.exp(-MOOD_EASE * 2.0 * dt)
        target = GRADES[name]
        for i in range(3):                                   # 색 성분마다 선형 보간
            self.grade[i] += (target[i] - self.grade[i]) * k
        self.rain += (RAIN[name] - self.rain) * k

    def apply_grade(self, surface):
        """곱하기 색감 (조명과 같은 단계)."""
        g = tuple(int(round(c)) for c in self.grade)
        if g != (255, 255, 255):
            surface.fill(g, special_flags=pygame.BLEND_RGB_MULT)

    def draw_rain(self, surface, t, cam_pos):
        """빗줄기: 상태 없이 시간으로만 계산하는 사선 (n번째 줄의 위치 = 해시 + 시간 × 속도, 화면 크기로 나머지).
        카메라가 움직이면 비도 조금 따라 흘러 '땅에 내리는 비'처럼 보인다."""
        n = int(self.rain)
        if n <= 0:
            return
        w, h = surface.get_size()
        layer = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(n):
            seed = (i * 7919) % 1009 / 1009.0                 # 줄마다 다른 고정 난수 (소수 곱 해시)
            speed = 900 + 500 * seed
            x = (i * 97.3 + seed * w - cam_pos.x * 0.3 - t * 220) % (w + 60) - 30
            y = (seed * 3000 + t * speed - cam_pos.y * 0.3) % (h + 80) - 40
            pygame.draw.line(layer, (190, 200, 255, 70), (x, y), (x - 7, y + 22), 2)
        surface.blit(layer, (0, 0))

    def draw_edge(self, surface, t, name):
        """막차: 화면 가장자리가 심장 박동(1.1초 주기, 두 번 쿵쿵)처럼 붉게. 가운데는 건드리지 않는다."""
        if name != "last":
            return
        w, h = surface.get_size()
        edge = _edge_cache.get((w, h))
        if edge is None:
            edge = pygame.Surface((w, h), pygame.SRCALPHA)
            for i in range(24):                              # 바깥일수록 진한 붉은 테 (4px 계단)
                a = int(150 * (1 - i / 24) ** 2)
                pygame.draw.rect(edge, (200, 0, 20, a), (i * 4, i * 4, w - i * 8, h - i * 8), 4)
            _edge_cache[(w, h)] = edge
        ph = (t % 1.1) / 1.1
        beat = max(math.exp(-((ph - 0.0) / 0.06) ** 2), 0.7 * math.exp(-((ph - 0.22) / 0.06) ** 2))
        edge.set_alpha(int(90 + 120 * beat))
        surface.blit(edge, (0, 0))


def draw_taxi_mood(surface, taxi, t, name):
    """택시 모습 바꾸기: 지붕 표시등(할증/막차, 스스로 빛남)과 막차의 붉은 바닥 불빛. taxi.draw가 남긴 화면 위치를 쓴다."""
    rect = getattr(taxi, "_screen_rect", None)
    if rect is None or name not in SIGNS or taxi.state == "defeated":
        return
    from src.ui import text
    label, color = SIGNS[name]
    blink = int(t * 6) % 2 == 0 or taxi.state == "lastcall" if name == "last" else True
    if name != "last" and getattr(taxi, "surcharge_sign", 0) > 0:     # 방금 맞았다 → 왜 택시 체력이 찼는지 보이게
        label, color = f"할증 +{max(1, taxi.surcharge_last)}", SURCHARGE_SIGN
        blink = int(t * 8) % 2 == 0
    if name == "last":                                       # 바닥 붉은 불빛 (차 밑에서 번지는 빛)
        glow = pygame.Surface((rect.w - 20, 34), pygame.SRCALPHA)     # 예고(빨간 바닥)와 헷갈리지 않게 작고 옅게, 차체 밑에만
        a = int(30 + 18 * math.sin(t * 9))
        pygame.draw.ellipse(glow, (200, 40, 90, a), glow.get_rect())
        surface.blit(glow, glow.get_rect(center=(rect.centerx, rect.bottom - 14)), special_flags=pygame.BLEND_RGBA_ADD)
    sign = text.render(label, "b", (255, 240, 220) if blink else (120, 60, 50), 2, outline=(40, 0, 0))
    box = sign.get_rect(midbottom=(rect.centerx, rect.top + 30)).inflate(12, 4)
    pygame.draw.rect(surface, (30, 6, 6), box.inflate(4, 4))
    pygame.draw.rect(surface, color if blink else (70, 20, 20), box)
    surface.blit(sign, sign.get_rect(center=box.center))
    if blink and taxi.talk_t <= 0 and label != "주행":        # 표시등 후광 (말풍선과 겹치면 생략, 평소 "주행"은 차분하게)
        halo = pygame.Surface((box.w + 24, box.h + 16), pygame.SRCALPHA)
        pygame.draw.ellipse(halo, color + (36,), halo.get_rect())
        surface.blit(halo, halo.get_rect(center=box.center), special_flags=pygame.BLEND_RGBA_ADD)
