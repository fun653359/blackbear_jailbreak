"""게임용 도트 그림 생성기 (개발용 도구, 게임 실행에는 필요 없음).

실행: python tools/make_art.py  →  assets/gen/ 에 PNG 생성
※ 생성형 AI(Claude)가 작성한 그림 생성 코드. CREDITS.md에 기록.

- 간수·여자친구: 팀이 그린 assets/player.png(16×32 원본을 8배 확대한 것)를
  원래 픽셀 크기로 되돌린 뒤 색을 바꾸고 모자·머리카락을 덧그려 같은 화풍을 유지.
- 나머지 소품: 32×32 / 16×16 원본 크기로 직접 찍음. 게임에서 정수 배율로 확대.
"""
import math
import os
import random

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "gen")
os.makedirs(OUT, exist_ok=True)

O = (14, 12, 20)  # 공통 외곽선


def img(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def put(im, x, y, c):
    if 0 <= x < im.width and 0 <= y < im.height:
        im.putpixel((x, y), tuple(c) + (255,) if len(c) == 3 else c)


def rect(im, x, y, w, h, c):
    for j in range(h):
        for i in range(w):
            put(im, x + i, y + j, c)


def grid(im, x0, y0, rows, pal):
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch != ".":
                put(im, x0 + i, y0 + j, pal[ch])


def outline(im, color=O):
    """투명 칸 중 불투명 칸과 맞닿은 곳에 외곽선."""
    src = im.copy()
    for y in range(im.height):
        for x in range(im.width):
            if src.getpixel((x, y))[3]:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < im.width and 0 <= ny < im.height and src.getpixel((nx, ny))[3]:
                    put(im, x, y, color)
                    break
    return im


def save(im, name):
    im.save(os.path.join(OUT, name))


# ═════════════════════════════════════════════════════════════
# 1. 간수 / 여자친구 — 플레이어 그림 재색칠
# ═════════════════════════════════════════════════════════════
def player_native():
    src = Image.open(os.path.join(ROOT, "assets", "player.png")).convert("RGBA")
    px = src.load()
    nat = img(64, 128)
    for y in range(128):
        for x in range(64):
            nat.putpixel((x, y), px[x * 8 + 4, y * 8 + 4])
    return nat


HAIR = {(23, 18, 29), (43, 38, 55), (14, 13, 20)}
GUARD_MAP = {
    (110, 102, 124): (58, 86, 164),   # 줄무늬 밝은색 → 제복 파랑 (줄무늬가 안 보이게 비슷한 색)
    (46, 44, 63): (48, 72, 146),      # 줄무늬 어두운색 → 제복 남색
    (68, 64, 85): (52, 78, 152),
    (27, 37, 46): (30, 44, 96),
    (62, 74, 88): (40, 46, 78),       # 바지
    (45, 54, 69): (30, 34, 60),
}
CAP, CAP_HI, BRIM, BADGE = (26, 34, 84), (54, 70, 140), (10, 12, 34), (255, 204, 64)


def make_guard(nat):
    out = nat.copy()
    for fy in range(4):          # 0 아래, 1 오른쪽, 2 위, 3 왼쪽
        for fx in range(4):
            x0, y0 = fx * 16, fy * 32
            for y in range(32):
                for x in range(16):
                    c = out.getpixel((x0 + x, y0 + y))
                    if c[3] == 0:
                        continue
                    rgb = c[:3]
                    if rgb in GUARD_MAP:
                        put(out, x0 + x, y0 + y, GUARD_MAP[rgb])
                    elif rgb in HAIR and y <= 3:
                        put(out, x0 + x, y0 + y, CAP_HI if y == 1 else CAP)
                    elif rgb in HAIR and y == 4:
                        put(out, x0 + x, y0 + y, BRIM)
            # 모자 배지
            row = [x for x in range(16) if out.getpixel((x0 + x, y0 + 2))[3]]
            if row and fy != 2:
                bx = (row[0] + row[-1]) // 2
                if fy == 1:
                    bx = row[-1] - 2
                elif fy == 3:
                    bx = row[0] + 2
                put(out, x0 + bx, y0 + 2, BADGE)
            # 가슴 배지 (앞·옆)
            if fy == 0:
                put(out, x0 + 5, y0 + 14, BADGE)
            # 진압봉 (오른손 옆)
            if fy in (0, 1, 3):
                hx = x0 + (13 if fy != 3 else 2)
                for k in range(5):
                    put(out, hx, y0 + 17 + k, (20, 20, 26) if k else (90, 90, 110))
    return out


GIRL_MAP = {
    (110, 102, 124): (246, 150, 180),
    (46, 44, 63): (220, 100, 146),
    (68, 64, 85): (232, 124, 162),
    (27, 37, 46): (190, 80, 120),
    (62, 74, 88): (70, 56, 96),
    (45, 54, 69): (54, 42, 76),
}
GIRL_HAIR = {(23, 18, 29): (92, 50, 28), (43, 38, 55): (128, 72, 38), (14, 13, 20): (66, 34, 18)}


def make_girl(nat):
    out = img(64, 32)
    for fx in range(4):
        fr = nat.crop((fx * 16, 0, fx * 16 + 16, 32))
        for y in range(32):
            for x in range(16):
                c = fr.getpixel((x, y))
                if not c[3]:
                    continue
                rgb = c[:3]
                rgb = GIRL_MAP.get(rgb, GIRL_HAIR.get(rgb, rgb))
                put(out, fx * 16 + x, y, rgb)
        # 긴 머리 (어깨 아래까지)
        for y in range(4, 13):
            for x in (2, 3, 12, 13):
                if not out.getpixel((fx * 16 + x, y))[3] or y > 8:
                    put(out, fx * 16 + x, y, (128, 72, 38) if x in (3, 12) else (92, 50, 28))
        put(out, fx * 16 + 11, 3, (255, 120, 160))  # 머리핀
    return out


# ═════════════════════════════════════════════════════════════
# 2. 소품 (32×32)
# ═════════════════════════════════════════════════════════════
def make_key():
    im = img(16, 16)
    rows = [
        "....oooo........",
        "...oYYYYo.......",
        "..oYwoooYo......",
        "..oYo..oYo......",
        "..oYo..oYo......",
        "..oYYooYYo......",
        "...oYYYYDo......",
        "....oYYDo.......",
        ".....oYDo.......",
        ".....oYDooo.....",
        ".....oYYYYo.....",
        ".....oYDooo.....",
        ".....oYYYo......",
        ".....oYDoo......",
        ".....oYDo.......",
        "......oo........",
    ]
    grid(im, 0, 0, rows, {"o": O, "Y": (255, 200, 60), "w": (255, 244, 180), "D": (196, 120, 20)})
    return im


def make_door_locked():
    im = img(32, 32)
    rect(im, 0, 0, 32, 32, (36, 34, 44))
    rect(im, 2, 1, 28, 31, (62, 64, 80))
    for y in range(1, 32):
        put(im, 2, y, (90, 94, 116))
    for x in (10, 21):
        rect(im, x, 1, 1, 31, (40, 42, 54))
    for y in (6, 25):
        rect(im, 3, y, 27, 2, (44, 46, 58))
        rect(im, 3, y, 27, 1, (104, 108, 130))
        for x in (5, 15, 26):
            put(im, x, y, (180, 184, 204))
    # 자물쇠
    rect(im, 12, 12, 8, 9, O)
    rect(im, 13, 13, 6, 7, (255, 196, 60))
    rect(im, 13, 13, 6, 1, (255, 236, 150))
    rect(im, 14, 9, 4, 4, O)
    rect(im, 15, 10, 2, 3, (36, 34, 44))
    put(im, 16, 15, O)
    put(im, 16, 16, O)
    rect(im, 0, 31, 32, 1, (14, 12, 20))
    return im


def make_door_open():
    im = img(32, 32)
    rect(im, 0, 0, 4, 32, (36, 34, 44))
    rect(im, 1, 0, 3, 32, (62, 64, 80))
    rect(im, 1, 0, 1, 32, (90, 94, 116))
    rect(im, 28, 0, 4, 32, (24, 22, 30))
    return im


# TV 화면 자리 (원본 32×32 기준). 게임이 이 자리에 화면 내용을 직접 그린다 (src/entities/items.py)
TV_SCREEN = (5, 11, 16, 13)


def make_tv(fake=False, frame=0, off=False):
    """브라운관 TV: 나무 캐비닛(나뭇결·모서리 둥글게), 유리 테두리, 다이얼 2개, 스피커 망, 토끼귀 안테나.
    화면은 비워 두고(어두운 유리) 게임에서 지지직·컬러바·방송을 그린다.
    가짜 TV 단서: 오른쪽 안테나가 꺾였고 끝이 빨갛다, 캐비닛에 금이 가 있고 테이프가 붙어 있다."""
    im = img(32, 32)
    wood, wood_hi, wood_lo, grain = (136, 84, 46), (178, 116, 66), (94, 56, 30), (112, 68, 36)
    # 다리 (비스듬히 벌어짐)
    for i in range(4):
        put(im, 7 - i // 2, 27 + i, wood_lo)
        put(im, 8 - i // 2, 27 + i, wood_lo)
        put(im, 24 + i // 2, 27 + i, wood_lo)
        put(im, 23 + i // 2, 27 + i, wood_lo)
    rect(im, 5, 31, 3, 1, (60, 34, 18))
    rect(im, 24, 31, 3, 1, (60, 34, 18))
    # 캐비닛: 모서리를 깎은 둥근 상자
    rect(im, 2, 8, 28, 19, wood)
    for x, y in ((2, 8), (29, 8), (2, 26), (29, 26)):
        im.putpixel((x, y), (0, 0, 0, 0))
    rect(im, 3, 8, 26, 1, wood_hi)            # 윗면 빛
    rect(im, 2, 9, 1, 16, wood_hi)            # 왼쪽 빛
    rect(im, 3, 25, 26, 2, wood_lo)           # 아랫면 그림자
    rect(im, 29, 9, 1, 16, wood_lo)
    rnd = random.Random(5)
    for y in (12, 16, 20, 23):                # 나뭇결 (화면 오른쪽 판에만 보임)
        x = 22
        while x < 29:
            if rnd.random() < 0.75:
                put(im, x, y, grain)
            x += 1
    # 화면 테두리(베젤) + 유리
    rect(im, 4, 10, 18, 15, (34, 34, 42))
    rect(im, 4, 10, 18, 1, (58, 58, 70))
    sx, sy, sw, sh = TV_SCREEN
    rect(im, sx, sy, sw, sh, (16, 26, 22) if not off else (10, 14, 13))
    for x, y in ((sx, sy), (sx + sw - 1, sy), (sx, sy + sh - 1), (sx + sw - 1, sy + sh - 1)):
        put(im, x, y, (34, 34, 42))           # 브라운관 둥근 모서리
    # 오른쪽 조작판: 다이얼 2개, 스피커 망, 전원 불빛
    for ky in (11, 16):
        rect(im, 23, ky, 4, 4, (46, 44, 52))
        rect(im, 24, ky + 1, 2, 2, (120, 118, 130))
        put(im, 24, ky + 1, (220, 220, 232))
    for y in range(21, 25):
        rect(im, 23, y, 5, 1, (70, 44, 24) if y % 2 else (150, 100, 58))
    put(im, 27, 11, (90, 230, 120) if not off else (40, 60, 44))
    # 안테나 받침 + 토끼귀
    rect(im, 13, 6, 6, 2, (64, 66, 80))
    rect(im, 14, 5, 4, 1, (90, 92, 108))
    rod = (178, 184, 204)
    for i in range(6):
        put(im, 14 - i, 5 - i, rod)
    put(im, 8, 0, (240, 242, 252))
    put(im, 7, 0, (200, 204, 220))
    if fake:
        for i in range(3):
            put(im, 17 + i, 5 - i, rod)
        for i in range(4):
            put(im, 20 + i, 3 + i // 2, rod)    # 꺾인 안테나
        put(im, 24, 5, (230, 60, 60))
        put(im, 24, 4, (255, 120, 120))
        # 캐비닛 금 + 노란 테이프
        for i, (x, y) in enumerate(((26, 9), (27, 10), (26, 11), (27, 12))):
            put(im, x, y, (60, 34, 18))
        rect(im, 2, 18, 3, 2, (214, 190, 96))
    else:
        for i in range(6):
            put(im, 17 + i, 5 - i, rod)
        put(im, 23, 0, (240, 242, 252))
        put(im, 24, 0, (200, 204, 220))
    return outline(im)


def make_vent():
    """환풍구 덮개 (벽 그림 위에 겹침): 쇠 테두리, 가로 창살, 모서리 나사, 안쪽은 깜깜."""
    im = img(32, 32)
    rect(im, 5, 7, 22, 18, (40, 42, 50))         # 테두리
    rect(im, 5, 7, 22, 1, (110, 114, 128))
    rect(im, 7, 9, 18, 14, (8, 8, 12))           # 안쪽 어둠
    for y in range(10, 22, 3):                   # 창살
        rect(im, 7, y, 18, 2, (92, 96, 110))
        rect(im, 7, y, 18, 1, (140, 144, 160))
    for x, y in ((6, 8), (25, 8), (6, 23), (25, 23)):
        put(im, x, y, (190, 190, 200))           # 나사
    return outline(im)


def make_basket():
    """빨래 바구니 (숨는 곳): 엮은 바구니 + 위로 삐져나온 옷가지."""
    im = img(32, 32)
    # 옷가지 (뒤)
    rect(im, 9, 9, 8, 6, (70, 110, 200))          # 파란 죄수복 윗도리
    rect(im, 9, 9, 8, 1, (120, 160, 240))
    rect(im, 17, 8, 6, 7, (235, 235, 240))         # 흰 수건
    rect(im, 17, 8, 6, 1, (255, 255, 255))
    rect(im, 13, 7, 3, 3, (210, 60, 60))           # 빨간 양말
    # 바구니 몸통 (아래로 갈수록 좁아짐)
    for y in range(13, 30):
        inset = (y - 13) // 6
        for x in range(5 + inset, 27 - inset):
            woven = ((x // 2) + (y // 2)) % 2
            c = (186, 140, 82) if woven else (150, 106, 56)
            if y in (13, 14):
                c = (210, 164, 100) if y == 13 else (120, 82, 42)   # 테두리
            put(im, x, y, c)
    rect(im, 8, 18, 3, 2, (90, 60, 30))            # 손잡이 구멍
    rect(im, 21, 18, 3, 2, (90, 60, 30))
    return outline(im)


def make_card():
    """밈 짤 카드 (수집품): 금테 두른 작은 카드에 ? 무늬."""
    im = img(16, 16)
    rect(im, 3, 1, 10, 14, (255, 214, 92))
    rect(im, 4, 2, 8, 12, (250, 248, 240))
    rect(im, 4, 2, 8, 4, (120, 180, 255))
    grid(im, 6, 6, ["xxx.", "...x", "..x.", "..x.", "....", "..x."], {"x": (230, 60, 90)})
    put(im, 4, 2, (255, 255, 255))
    return outline(im)


def make_exit(frame=0):
    im = img(32, 32)
    # 아래로 내려가는 계단
    for i in range(6):
        c = 70 - i * 10
        rect(im, 3 + i, 4 + i * 4, 26 - i * 2, 4, (c, c, c + 12))
        rect(im, 3 + i, 4 + i * 4, 26 - i * 2, 1, (c + 30, c + 30, c + 44))
    rect(im, 1, 2, 30, 2, (90, 94, 116))
    rect(im, 1, 2, 2, 28, (90, 94, 116))
    rect(im, 29, 2, 2, 28, (60, 62, 78))
    # 초록 비상구 화살표
    g = (60, 255, 140) if frame == 0 else (40, 200, 110)
    arrow = ["...g...", "..ggg..", ".ggggg.", "ggggggg", "..ggg..", "..ggg..", "..ggg.."]
    grid(im, 12, 13, arrow[::-1], {"g": g})
    return im


def make_spikes(up):
    im = img(32, 32)
    rect(im, 3, 3, 26, 26, (52, 54, 66))
    rect(im, 3, 3, 26, 1, (88, 92, 112))
    rect(im, 3, 28, 26, 1, (30, 30, 40))
    for gy in range(3):
        for gx in range(3):
            cx, cy = 8 + gx * 8, 8 + gy * 8
            if up:
                for k in range(5):
                    put(im, cx, cy - k, (220, 224, 236) if k > 1 else (150, 154, 170))
                put(im, cx - 1, cy, (120, 124, 140))
                put(im, cx + 1, cy, (120, 124, 140))
                put(im, cx, cy - 5, (255, 255, 255))
            else:
                rect(im, cx - 1, cy - 1, 3, 2, (20, 20, 26))
    return outline(im)


def make_banana():
    im = img(16, 16)
    rows = [
        "................",
        "......bb........",
        ".....yYYy.......",
        ".....yYYy.......",
        "..y..yYYy..y....",
        "..yy.yYYy.yy....",
        "...yyyYYyyy.....",
        "....yyYYyy......",
        ".....yYYy.......",
        "...yyy..yyy.....",
        "..yy......yy....",
        "................",
    ]
    grid(im, 0, 2, rows, {"y": (255, 222, 70), "Y": (214, 168, 30), "b": (90, 60, 30)})
    return outline(im)


def make_alarm_plate(pressed):
    im = img(32, 32)
    rect(im, 5, 5, 22, 22, (70, 72, 86))
    rect(im, 5, 5, 22, 1, (120, 124, 144))
    for i in range(5, 27, 4):
        put(im, i, 6, (40, 40, 50))
        put(im, i, 25, (40, 40, 50))
    # 노랑·검정 경고 테두리
    for i in range(22):
        for j in (0, 21):
            if (i // 2) % 2 == 0:
                put(im, 5 + i, 5 + j, (240, 200, 40))
                put(im, 5 + j, 5 + i, (240, 200, 40))
    red = (255, 60, 70) if pressed else (170, 30, 40)
    for y in range(-5, 6):
        for x in range(-5, 6):
            if x * x + y * y <= 25:
                put(im, 16 + x, 16 + y, red)
    put(im, 14, 13, (255, 200, 200))
    put(im, 15, 13, (255, 200, 200))
    return outline(im)


# ── 3스테이지 (택시 승강장) 바닥·장애물 ──
def make_asphalt(seed):
    im = img(32, 32)
    rnd = random.Random(seed)
    for y in range(32):
        for x in range(32):
            v = 44 + rnd.randint(-5, 5)
            put(im, x, y, (v, v + 2, v + 10))
    for _ in range(14):
        put(im, rnd.randrange(32), rnd.randrange(32), (64, 66, 78))
    return im


def make_barrier():
    im = img(32, 32)
    rect(im, 0, 0, 32, 32, (110, 112, 120))
    rect(im, 0, 0, 32, 3, (160, 162, 170))
    rect(im, 0, 26, 32, 6, (70, 72, 80))
    for x in range(32):
        for y in range(10, 18):
            if ((x + y) // 4) % 2 == 0:
                put(im, x, y, (240, 196, 40))
            else:
                put(im, x, y, (30, 30, 36))
    rect(im, 0, 31, 32, 1, O)
    return im


def make_parking_line():
    im = img(32, 32)
    rect(im, 0, 14, 32, 3, (230, 230, 220))
    return im


# ── 밈 능력 아이콘 16×16 ──
def make_icons():
    pal = {"o": O, "w": (244, 244, 248), "y": (255, 214, 64), "r": (232, 52, 64), "b": (176, 128, 86), "B": (240, 170, 160),
           "c": (150, 230, 255), "g": (120, 120, 140), "k": (24, 24, 30), "p": (255, 140, 190),
           "G": (90, 220, 120), "s": (238, 188, 148)}
    pal_by_icon = {"capture": {"g": (200, 200, 210), "w": (90, 90, 110), "b": (150, 96, 56)},
                   "dash": {"b": (80, 170, 255)}}
    icons = {
        "dash": [  # 가즈아: 로켓 화살표
            "................",
            "........oo......",
            ".......oyyo.....",
            "......oyyyyo....",
            ".....oyyyyyyo...",
            "....ooooyyoooo..",
            ".......oyyo.....",
            ".......oyyo.....",
            "..rr...oyyo.....",
            ".rrrr..oyyo.....",
            "..rr...oyyo.....",
            ".......oyyo.....",
            "......orrrro....",
            ".....orryyrro...",
            "......oryyro....",
            ".......oyyo.....",
        ],
        "invis": [  # 아싸 모드: 반투명 사람
            "................",
            "......cccc......",
            ".....c....c.....",
            ".....c.k.kc.....",
            ".....c....c.....",
            "......cccc......",
            "....cc....cc....",
            "...c........c...",
            "...c.c....c.c...",
            "...c.c....c.c...",
            ".....c....c.....",
            ".....c.cc.c.....",
            ".....c.c..c.....",
            ".....c.c..c.....",
            ".....cc...cc....",
            "................",
        ],
        "freeze": [  # 얼음땡: 눈꽃
            ".......c........",
            ".....c.c.c......",
            "......ccc.......",
            "..c....c....c...",
            "...c...c...c....",
            "c...c..c..c...c.",
            ".c...c.c.c...c..",
            "..cccccwccccc...",
            ".c...c.c.c...c..",
            "c...c..c..c...c.",
            "...c...c...c....",
            "..c....c....c...",
            "......ccc.......",
            ".....c.c.c......",
            ".......c........",
            "................",
        ],
        "confuse": [  # 어쩔티비: 작은 TV + 물음표
            "....o.....o.....",
            ".....o...o......",
            "......o.o.......",
            "..ooooooooooo...",
            "..oGGGGGGGGGo...",
            "..oGGwwwwGGGo...",
            "..oGGGGGwwGGo...",
            "..oGGGGwwGGGo...",
            "..oGGGGwGGGGo...",
            "..oGGGGGGGGGo...",
            "..oGGGGwGGGGo...",
            "..ooooooooooo...",
            "...o.......o....",
            "................",
            "................",
            "................",
        ],
        "cat": [  # 냥냥펀치: 고양이 얼굴 + 발톱 자국 (직접 그림)
            ".o.........o....",
            "obo.......obo...",
            "obbo.....obbo...",
            "obBbooooobBbo...",
            "obbbbbbbbbbbo...",
            "obwkbbbbbwkbo..r",
            "obkkbbbbbkkbo.r.",
            "obbbbbpbbbbbor..",
            "ow.bbbbbbb.wo...",
            ".obbbwbwbbbo..r.",
            "..obbbbbbbo..r..",
            "...ooooooo..r...",
            "................",
            "................",
            "................",
            "................",
        ],
        "capture": [  # 포획 그물: 손잡이 달린 그물 (공 모양 X)
            "....ooooooo.....",
            "...owgwgwgwo....",
            "..ogwgwgwgwgo...",
            "..owgwgwgwgwo...",
            "..ogwgwgwgwgo...",
            "..owgwgwgwgwo...",
            "...ogwgwgwgo....",
            "....owgwgwo.....",
            ".....ooooo......",
            "......obo.......",
            "......obo.......",
            "......obo.......",
            "......obo.......",
            "......obo.......",
            "......ooo.......",
            "................",
        ],
        "lights": [  # 불 좀 꺼줄래: 꺼진 전구 + 달
            "..........yyy...",
            ".....ooo...yyy..",
            "....ogggo...yy..",
            "...ogggggo..yy..",
            "...ogggggo.yyy..",
            "...ogggggo.yy...",
            "....ogggo.......",
            ".....ogo........",
            ".....ooo........",
            ".....obo........",
            ".....ooo........",
            "................",
            ".k.k.k.k.k.k.k..",
            "................",
            "................",
            "................",
        ],
    }
    out = {}
    for name, rows in icons.items():
        im = img(16, 16)
        grid(im, 0, 0, rows, {**pal, **pal_by_icon.get(name, {})})
        out[name] = im
    return out


# ═════════════════════════════════════════════════════════════
# 3. 택시기사 보스 (32×32, 4프레임)
# ═════════════════════════════════════════════════════════════
TAXI_PAL = {
    "o": (20, 14, 10), "Y": (255, 206, 38), "L": (255, 240, 140), "y": (214, 150, 16), "q": (120, 78, 8),
    "k": (24, 24, 30), "w": (244, 244, 248), "g": (86, 118, 172), "G": (168, 200, 240), "t": (30, 30, 36),
    "h": (150, 156, 184), "H": (220, 224, 238), "a": (255, 244, 180), "r": (232, 52, 64),
    "s": (238, 188, 148), "S": (196, 140, 104), "c": (44, 44, 54), "C": (92, 92, 110), "b": (10, 10, 14),
    "m": (70, 40, 22), "n": (60, 150, 90), "N": (250, 214, 90), "F": (120, 64, 34), "e": (24, 20, 30),
    "p": (220, 96, 120), "x": (150, 156, 170),
}


def _taxi_grid(frame):
    g = [["." for _ in range(32)] for _ in range(32)]

    def fill(x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if 0 <= x < 32 and 0 <= y < 32:
                    g[y][x] = c

    def p(x, y, c):
        if 0 <= x < 32 and 0 <= y < 32:
            g[y][x] = c

    b = frame % 2
    for y in range(14, 23):
        x0, x1 = (3, 28) if y in (14, 22) else (2, 29)
        fill(x0, y + b, x1, y + b, "Y")
    fill(23, 13 + b, 28, 13 + b, "Y")
    fill(3, 13 + b, 6, 13 + b, "Y")
    for y, (x0, x1) in {8: (10, 21), 9: (9, 22), 10: (8, 22), 11: (8, 23), 12: (7, 23), 13: (7, 24)}.items():
        fill(x0, y + b, x1, y + b, "Y")
    fill(10, 8 + b, 21, 8 + b, "L")
    fill(3, 14 + b, 28, 14 + b, "L")
    fill(2, 20 + b, 29, 21 + b, "y")
    fill(3, 22 + b, 28, 22 + b, "y")
    for y in (17, 18):
        for x in range(3, 29):
            p(x, y + b, "k" if ((x // 2) + y) % 2 else "w")
    for y in range(14, 21):
        p(15, y + b, "y")
        p(23, y + b, "y")
    p(12, 15 + b, "y"); p(13, 15 + b, "y")
    fill(28, 15 + b, 29, 16 + b, "a")
    fill(2, 15 + b, 3, 16 + b, "r")
    fill(26, 21 + b, 29, 22 + b, "h")
    fill(2, 21 + b, 5, 22 + b, "h")
    for d in ({9: (9, 13), 10: (9, 13), 11: (9, 13), 12: (8, 13)}, {9: (16, 21), 10: (16, 21), 11: (16, 22), 12: (16, 22)}):
        for y, (x0, x1) in d.items():
            fill(x0, y + b, x1, y + b, "g")
    fill(14, 9 + b, 15, 12 + b, "y")
    fill(11, 5 + b, 15, 6 + b, "w")
    fill(12, 6 + b, 14, 6 + b, "r")
    p(13, 7 + b, "k")
    # 뒷좌석 여자친구
    fill(10, 9 + b, 13, 9 + b, "F")
    for y in (10, 11, 12):
        p(9, y + b, "F"); p(13, y + b, "F")
    fill(10, 10 + b, 12, 12 + b, "s")
    p(10, 10 + b, "F")
    p(10, 11 + b, "e"); p(12, 11 + b, "e")
    p(11, 12 + b, "p")
    p(9, 9 + b, "G")
    # 앞좌석 택시기사
    fill(18, 3 + b, 22, 4 + b, "c"); fill(19, 3 + b, 21, 3 + b, "C")
    fill(19, 5 + b, 25, 5 + b, "c")
    fill(17, 6 + b, 23, 11 + b, "s")
    fill(17, 6 + b, 18, 8 + b, "c")
    p(18, 8 + b, "S")
    fill(20, 7 + b, 23, 7 + b, "b"); fill(21, 8 + b, 23, 8 + b, "b")
    p(22, 7 + b, "w")
    p(24, 9 + b, "s")
    fill(20, 10 + b, 24, 10 + b, "m")
    p(22, 11 + b, "r"); p(23, 11 + b, "r")
    fill(18, 12 + b, 21, 12 + b, "S")
    fill(17, 12 + b, 22, 13 + b, "n")
    p(18, 13 + b, "N"); p(21, 12 + b, "N")
    fill(23, 12 + b, 24, 13 + b, "n")
    p(25, 13 + b, "s"); p(25, 14 + b, "s")
    fill(24, 15 + b, 26, 16 + b, "s")
    p(24, 16 + b, "S"); p(26, 15 + b, "S")
    # 바퀴
    for cx in (8, 24):
        for y in range(18, 23):
            for x in range(cx - 5, cx + 6):
                if math.hypot(x - cx, y - 24) <= 5 and g[y + b][x] in "Yyh":
                    p(x, y + b, "q")
        for y in range(20, 29):
            for x in range(cx - 4, cx + 5):
                d = math.hypot(x - cx, y - 24)
                if d <= 3.6:
                    p(x, y, "t")
                if d <= 1.9:
                    p(x, y, "h")
        p(cx, 24, "H")
        sp = [[(-1, -1), (1, 1)], [(0, -2), (0, 2)], [(1, -1), (-1, 1)], [(-2, 0), (2, 0)]][frame % 4]
        for dx, dy in sp:
            p(cx + dx, 24 + dy, "t")
    if frame % 2:
        for (x, y) in [(0, 21), (1, 20), (1, 21), (0, 22), (1, 22)]:
            if g[y][x] == ".":
                g[y][x] = "x"
    out = [r[:] for r in g]
    for y in range(32):
        for x in range(32):
            if g[y][x] != ".":
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < 32 and 0 <= ny < 32 and g[ny][nx] not in ".x":
                    out[y][x] = "o"
                    break
    return out


def make_taxi():
    sheet = img(128, 32)
    for f in range(4):
        grid(sheet, f * 32, 0, ["".join(r) for r in _taxi_grid(f)], TAXI_PAL)
    return sheet


if __name__ == "__main__":
    nat = player_native()
    save(make_guard(nat), "guard.png")
    save(make_girl(nat), "girl.png")
    save(make_key(), "key.png")
    save(make_door_locked(), "door_locked.png")
    save(make_door_open(), "door_open.png")
    tv = img(32 * 4, 32 * 2)
    for f in range(3):
        tv.alpha_composite(make_tv(False, f), (f * 32, 0))
        tv.alpha_composite(make_tv(True, f), (f * 32, 32))
    tv.alpha_composite(make_tv(False, 0, off=True), (96, 0))
    tv.alpha_composite(make_tv(True, 0, off=True), (96, 32))
    save(tv, "tv.png")
    ex = img(64, 32)
    ex.alpha_composite(make_exit(0), (0, 0))
    ex.alpha_composite(make_exit(1), (32, 0))
    save(ex, "exit.png")
    sp = img(64, 32)
    sp.alpha_composite(make_spikes(False), (0, 0))
    sp.alpha_composite(make_spikes(True), (32, 0))
    save(sp, "spikes.png")
    save(make_banana(), "banana.png")
    ap = img(64, 32)
    ap.alpha_composite(make_alarm_plate(False), (0, 0))
    ap.alpha_composite(make_alarm_plate(True), (32, 0))
    save(ap, "alarm_plate.png")
    fl = img(64, 32)
    fl.alpha_composite(make_asphalt(1), (0, 0))
    fl.alpha_composite(make_asphalt(2), (32, 0))
    save(fl, "asphalt.png")
    save(make_barrier(), "barrier.png")
    save(make_parking_line(), "parking_line.png")
    icons = make_icons()
    order = ["cat", "capture", "lights", "dash", "invis", "freeze", "confuse"]
    ic = img(16 * len(order), 16)
    for i, n in enumerate(order):
        ic.alpha_composite(icons[n], (i * 16, 0))
    save(ic, "skill_icons.png")
    save(make_taxi(), "taxi.png")
    save(make_vent(), "vent.png")
    save(make_basket(), "basket.png")
    save(make_card(), "card.png")
    print("saved to", OUT, sorted(os.listdir(OUT)))
