"""TV 방송 장면: TV를 보는 동안 화면 오른쪽 위에 크게 뜨는 브라운관 TV.

원본 110×82 픽셀에 그린 뒤 4배로 키워서, 게임의 도트 그림과 같은 느낌을 유지한다.
시간 순서 (TV_WATCH_TIME 동안)
  0.00~0.25초  전원 켜짐: 가운데 가로줄이 위아래로 펼쳐짐
  0.25~0.70초  채널 맞추는 중: 지지직 + "CH 07"
  0.70초~      방송: 능력마다 다른 채널(제목·색), 아이콘이 통통, 아래 자막이 흘러감, 끝에 "획득!"
가짜 TV는 0.7초부터 '방송 사고' (화면 찢어짐·빨간 지지직).
게임 규칙에는 영향 없음 — 무엇을 얻는지는 world가 시청 시작 때 정해 둔다(outcome).
"""
import math
import random

import pygame

from src import anim
from src.skills import SKILLS
from src.ui import text

# 능력별 채널: (번호, 프로그램 이름, 배경색, 자막)
CHANNELS = {
    "cat": ("CH 03", "냥냥 TV", (236, 120, 150), "오늘의 강좌: 앞발로 간수 혼내기"),
    "capture": ("CH 05", "그물 낚시", (70, 150, 220), "월척! 무전기 없는 간수는 한 번에"),
    "lights": ("CH 09", "심야 괴담", (54, 44, 96), "불 좀 꺼줄래…? 간수가 앞을 못 본다"),
    "dash": ("CH 11", "가즈아 경제", (210, 64, 64), "떡상 가즈아!! 앞으로 3칸 돌진"),
    "invis": ("CH 13", "아싸 다큐", (110, 112, 130), "아무도 날 못 본다 — 4초 투명"),
    "freeze": ("CH 15", "얼음땡 기상청", (110, 190, 240), "전국 한파 특보: 주변 간수 꽁꽁"),
    "confuse": ("CH 17", "어쩔 홈쇼핑", (230, 180, 60), "어쩔티비 저쩔티비 오늘만 특가"),
}
RERUN = ("CH 01", "재방송", (90, 96, 110), "이미 본 방송입니다 — 대신 쉬어 가기")

NATIVE = (110, 88)
SCREEN = pygame.Rect(6, 6, 78, 64)     # 원본 기준 화면 자리
SCALE = 4
_cache = {}


def _noise_frames():
    if "noise" not in _cache:
        rnd = random.Random(21)
        frames = []
        for red in (False, True):
            for _ in range(6):
                s = pygame.Surface(SCREEN.size)
                for y in range(SCREEN.h):
                    for x in range(SCREEN.w):
                        v = rnd.randint(30, 235)
                        s.set_at((x, y), (min(255, v + 70), v // 5, v // 5) if red else (v, v, min(255, v + 12)))
                frames.append(s)
        _cache["noise"], _cache["red"] = frames[:6], frames[6:]
    return _cache["noise"], _cache["red"]


def _cabinet():
    """나무 캐비닛 + 오른쪽 조작판 (한 번만 그림)."""
    if "cab" in _cache:
        return _cache["cab"]
    w, h = NATIVE
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    wood, hi, lo, grain = (136, 84, 46), (178, 116, 66), (94, 56, 30), (112, 68, 36)
    pygame.draw.rect(s, (14, 12, 20), (0, 0, w, h), border_radius=7)
    pygame.draw.rect(s, wood, (1, 1, w - 2, h - 2), border_radius=6)
    pygame.draw.line(s, hi, (6, 1), (w - 7, 1))
    pygame.draw.line(s, lo, (6, h - 2), (w - 7, h - 2))
    rnd = random.Random(3)
    for y in range(4, h - 4, 5):
        x = 87
        while x < w - 3:
            if rnd.random() < 0.7:
                s.set_at((x, y), grain)
            x += 1
    pygame.draw.rect(s, (34, 34, 42), SCREEN.inflate(6, 6), border_radius=6)        # 베젤
    pygame.draw.rect(s, (58, 58, 70), SCREEN.inflate(6, 6), 1, border_radius=6)
    for ky in (10, 26):                                                               # 다이얼
        pygame.draw.circle(s, (40, 38, 46), (97, ky + 5), 6)
        pygame.draw.circle(s, (130, 128, 140), (97, ky + 5), 4)
        pygame.draw.line(s, (230, 230, 240), (97, ky + 5), (97, ky + 1))
    for y in range(44, 64, 3):                                                        # 스피커 망
        pygame.draw.line(s, (70, 44, 24), (89, y), (104, y))
    pygame.draw.rect(s, (90, 230, 120), (101, 70, 3, 3))                              # 전원 불빛
    label = text.render("흑곰전자", "s", (210, 180, 120), 1)
    s.blit(label, label.get_rect(midbottom=(SCREEN.centerx, h - 1)))
    _cache["cab"] = s
    return s


def _gradient(color):
    key = ("grad", color)
    if key not in _cache:
        s = pygame.Surface(SCREEN.size)
        for y in range(SCREEN.h):
            k = 1.15 - 0.5 * y / SCREEN.h
            s.fill(tuple(min(255, int(c * k)) for c in color), (0, y, SCREEN.w, 1))
        _cache[key] = s
    return _cache[key]


def _program(screen, outcome, e, total, t, assets):
    """방송 내용 (원본 크기 화면에 그림)."""
    kind, sid = outcome
    ch, title, color, ticker = (CHANNELS.get(sid) if kind == "skill" and sid else RERUN)
    screen.blit(_gradient(color), (0, 0))
    w, h = SCREEN.size
    # 배경 무늬: 비스듬한 줄무늬가 흘러감
    for i in range(-h, w, 12):
        x = i + int(t * 20) % 12
        pygame.draw.line(screen, tuple(min(255, c + 22) for c in color), (x, h), (x + h, 0), 3)
    # 위: 프로그램 이름 띠 + LIVE
    pygame.draw.rect(screen, (12, 12, 20), (0, 0, w, 13))
    screen.blit(text.render(title, "s", (255, 255, 255), 1), (7, 1))
    if int(t * 3) % 2 == 0:              # 생방송 빨간 불
        pygame.draw.circle(screen, (255, 50, 50), (w - 5, 6), 2)
    # 가운데: 능력 아이콘이 통통 (주인공)
    icon = assets.skill_icons_small.get(sid) if sid else None
    cy = 34 + int(math.sin(t * 7) * 3)
    if icon is not None:
        pic = anim.scaled(icon, 1.0 if kind == "skill" else 0.75)
        if kind == "seal":
            pic = anim.tinted(pic, (110, 110, 110), "mult")
        screen.blit(pic, pic.get_rect(center=(w // 2, cy)))
        if kind == "seal":
            r = pic.get_rect(center=(w // 2, cy))
            pygame.draw.line(screen, (255, 40, 40), r.topleft, r.bottomright, 3)
            pygame.draw.line(screen, (255, 40, 40), r.topright, r.bottomleft, 3)
    else:
        pygame.draw.circle(screen, (240, 240, 250), (w // 2, cy), 9)      # 재방송: 커피잔 대신 시계
        pygame.draw.line(screen, (40, 40, 50), (w // 2, cy), (w // 2, cy - 6), 2)
        pygame.draw.line(screen, (40, 40, 50), (w // 2, cy), (w // 2 + 4, cy), 2)
    # 아래: 흘러가는 자막
    pygame.draw.rect(screen, (12, 12, 20), (0, h - 12, w, 12))
    tag = text.render("속보", "s", (255, 255, 255), 1)
    pygame.draw.rect(screen, (220, 40, 40), (0, h - 12, tag.get_width() + 4, 12))
    screen.blit(tag, (2, h - 11))
    left = tag.get_width() + 6
    msg = ticker + "   ▶   " + ticker
    lab = text.render(msg, "s", (255, 240, 170), 1)
    x = left - int((e - 0.7) * 34) % max(1, lab.get_width() // 2)
    clip = screen.get_clip()
    screen.set_clip(pygame.Rect(left, h - 12, w - left, 12))
    screen.blit(lab, (x, h - 11))
    screen.set_clip(clip)
    # 끝 무렵: "획득!" 도장
    stamp_t = e - total * 0.62
    if stamp_t > 0 and kind in ("skill", "seal"):
        col = (255, 214, 92) if kind == "skill" else (255, 90, 90)
        lines = [SKILLS[sid].name, "획득!" if kind == "skill" else "봉인!"]
        k = anim.pop(stamp_t, 0.3, 2.2)
        for i, word in enumerate(lines):          # 이름 / 획득! 두 줄, 화면 폭에 맞게 줄임
            lab = text.render(word, "b", col, 1, outline=(20, 12, 4))
            fit = min(1.0, (w - 6) / lab.get_width())
            lab = anim.scaled(lab, fit * k)
            screen.blit(lab, lab.get_rect(center=(w // 2, 28 + i * 14)))


def _accident(screen, e, t):
    """가짜 TV: 방송 사고. 빨간 지지직이 가로로 찢어지고 경고 글자가 깜빡."""
    _, red = _noise_frames()
    src = red[int(t * 20) % len(red)]
    w, h = SCREEN.size
    for y in range(0, h, 4):        # 줄마다 옆으로 밀림 = 화면 찢어짐
        shift = int(math.sin(y * 0.7 + t * 40) * 6 * min(1.0, (e - 0.7) * 3))
        screen.blit(src, (shift, y), (0, y, w, 4))
    if int(t * 6) % 2 == 0:
        pygame.draw.rect(screen, (0, 0, 0), (0, h // 2 - 9, w, 18))
        lab = text.render("방송 사고", "b", (255, 230, 230), 1)
        screen.blit(lab, lab.get_rect(center=(w // 2, h // 2)))
    else:
        lab = text.render("치지직!!", "b", (255, 255, 120), 1, outline=(60, 0, 0))
        screen.blit(lab, lab.get_rect(center=(w // 2 + int(math.sin(t * 60) * 2), h // 2)))


def draw(surface, outcome, elapsed, total, t, assets, avoid_x=None):
    """outcome: ("skill", 능력) / ("rerun", None) / ("zap", None) / ("seal", 능력).
    avoid_x: 플레이어의 화면 x. 플레이어가 오른쪽에 있으면 TV를 왼쪽에 띄워 가리지 않는다."""
    noise, _ = _noise_frames()
    screen = pygame.Surface(SCREEN.size)
    e = elapsed
    kind = outcome[0]
    if e < 0.25:                                    # 전원 켜짐
        screen.fill((4, 6, 8))
        k = anim.ease_out_cubic(e / 0.25)
        hh = max(1, int(SCREEN.h * k))
        screen.fill((230, 255, 240), (0, SCREEN.h // 2 - hh // 2, SCREEN.w, hh))
        if k > 0.6:
            screen.blit(noise[int(t * 20) % 6], (0, SCREEN.h // 2 - hh // 2), (0, 0, SCREEN.w, hh))
    elif e < 0.7:                                   # 채널 맞추는 중
        screen.blit(noise[int(t * 20) % 6], (0, 0))
        osd = text.render("CH 07" if kind != "skill" else CHANNELS.get(outcome[1], RERUN)[0], "s", (90, 255, 120), 1,
                          outline=(0, 30, 0))
        screen.blit(osd, (SCREEN.w - osd.get_width() - 3, 3))
    elif kind in ("zap",) or (kind == "seal" and e < total * 0.55):
        _accident(screen, e, t)
    else:
        _program(screen, outcome, e, total, t, assets)
    # 브라운관 느낌: 주사선, 모서리 어둡게, 유리 반사
    for y in range(1, SCREEN.h, 2):
        screen.fill((200, 200, 200), (0, y, SCREEN.w, 1), special_flags=pygame.BLEND_RGB_MULT)
    tv = _cabinet().copy()
    tv.blit(screen, SCREEN.topleft)
    glare = pygame.Surface((8, 8), pygame.SRCALPHA)          # 유리 반사 (글자를 가리지 않게 옅게)
    for i in range(4):
        pygame.draw.line(glare, (255, 255, 255, 90 - i * 18), (2 + i, 0), (0, 2 + i))
    tv.blit(glare, (SCREEN.x + 1, SCREEN.y + 14))
    big = pygame.transform.scale(tv, (NATIVE[0] * SCALE, NATIVE[1] * SCALE))
    # 나타날 때 톡, 끝날 때 쏙
    k = anim.ease_out_back(elapsed / 0.22, 2.0) if elapsed < 0.22 else anim.clamp01((total - elapsed) / 0.15)
    k = max(0.05, k)
    if k != 1.0:
        big = pygame.transform.scale(big, (max(1, int(big.get_width() * k)), max(1, int(big.get_height() * k))))
    shake = int(math.sin(t * 70) * 3) if kind == "zap" and e > 0.7 else 0
    bw, bh = NATIVE[0] * SCALE, NATIVE[1] * SCALE
    if avoid_x is not None and avoid_x > surface.get_width() // 2:
        center = (20 + bw // 2 + shake, 124 + bh // 2)          # 왼쪽 (위쪽 HP·목표 글자 아래)
    else:
        center = (surface.get_width() - 20 - bw // 2 + shake, 64 + bh // 2)
    shadow = pygame.Surface((big.get_width(), big.get_height()), pygame.SRCALPHA)
    shadow.fill((0, 0, 0, 110))
    surface.blit(shadow, shadow.get_rect(center=(center[0] + 8, center[1] + 8)))
    surface.blit(big, big.get_rect(center=center))
