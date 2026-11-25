"""게임용 도트 그림 생성기 (개발용 도구, 게임 실행에는 필요 없음).

실행: python tools/make_art.py  →  assets/gen/ 에 PNG 생성
※ 생성형 AI(Claude)가 작성한 그림 생성 코드. CREDITS.md에 기록.

- 간수·택시·흑곰 쓰러지는 모습·여자친구 원본은 팀이 그린 그림(assets/). 여기서는
  여자친구를 다듬어 걷기 프레임을 만들고, 택시 바퀴·운전석 창문 프레임을 덧붙인다.
- 나머지 소품: 32×32 / 16×16 원본 크기로 직접 찍음. 게임에서 정수 배율로 확대.
"""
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
# 1. 여자친구 — assets/girl_sheet.png (1536×1024, 정면 2 + 옆걸음 2: 이예나 원본 도트를 바탕으로 ChatGPT가 그림)
#    큰 그림이 128×80 도트를 늘린 것이라 → 칸마다 가운데 색(중앙값)으로 128×80 복원
#    → 바깥 검은 배경만 투명 (눈 같은 안쪽 검정은 남김) → 4장으로 자르기
#    → 흑곰(16×32 칸, 키 약 30px)과 도트 크기를 맞추려고 키 30px로 다수결 축소 → 16×32 칸 4개
#    (간수는 팀이 그린 assets/guard.png를 그대로 쓰므로 여기서 만들지 않는다)
# ═════════════════════════════════════════════════════════════
GIRL_GRID = (128, 80)
GIRL_HEIGHT = 30


def _median_grid(src, gw, gh, trim=3):
    """늘려 놓은 도트 그림 → 원래 칸 수로. 칸 가장자리(번짐)는 빼고 가운데 색의 중앙값."""
    W, H = src.size
    px = src.load()
    out = Image.new("RGB", (gw, gh))
    for j in range(gh):
        for i in range(gw):
            x0, x1 = int(i * W / gw) + trim, int((i + 1) * W / gw) - trim
            y0, y1 = int(j * H / gh) + trim, int((j + 1) * H / gh) - trim
            cell = [px[x, y] for x in range(x0, max(x1, x0 + 1)) for y in range(y0, max(y1, y0 + 1))]
            out.putpixel((i, j), tuple(sorted(c[k] for c in cell)[len(cell) // 2] for k in range(3)))
    return out


def _cut_background(im, dark=26):
    """바깥 테두리에서부터 이어진 거의-검정 칸만 투명으로 (BFS). 인물 안쪽의 검정(눈·신발)은 그대로."""
    w, h = im.size
    rgb = im.load()
    out = im.convert("RGBA")
    px = out.load()
    seen = set()
    q = [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)]
    while q:
        x, y = q.pop()
        if not (0 <= x < w and 0 <= y < h) or (x, y) in seen or max(rgb[x, y]) > dark:
            continue
        seen.add((x, y))
        px[x, y] = (0, 0, 0, 0)
        q += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return out


def _mode_down(im, nh):
    """다수결 축소: 새 칸이 덮는 원본 칸들 중 가장 많은 색 (번짐 없이 원래 색만 씀)."""
    from collections import Counter
    w, h = im.size
    nw = round(w * nh / h)
    px = im.load()
    out = img(nw, nh)
    for j in range(nh):
        for i in range(nw):
            x0, x1 = int(i * w / nw), max(int(i * w / nw) + 1, int((i + 1) * w / nw))
            y0, y1 = int(j * h / nh), max(int(j * h / nh) + 1, int((j + 1) * h / nh))
            cells = [px[x, y] for x in range(x0, x1) for y in range(y0, y1)]
            solid = [c for c in cells if c[3] > 0]
            if len(solid) * 2 >= len(cells):
                out.putpixel((i, j), Counter(solid).most_common(1)[0][0])
    return out


def make_girl():
    """여자친구 4프레임 (0·1 정면 숨쉬기, 2·3 오른쪽으로 걷기 — 왼쪽은 게임에서 뒤집음)."""
    src = Image.open(os.path.join(ROOT, "assets", "girl_sheet.png")).convert("RGB")
    sheet = _cut_background(_median_grid(src, *GIRL_GRID))
    alpha = sheet.getchannel("A")
    w, h = sheet.size
    used = [any(alpha.getpixel((x, y)) for y in range(h)) for x in range(w)]
    runs, start = [], None
    for x, u in enumerate(used + [False]):
        if u and start is None:
            start = x
        elif not u and start is not None:
            runs.append((start, x - 1))
            start = None
    top = min(y for y in range(h) if any(alpha.getpixel((x, y)) for x in range(w)))
    bottom = max(y for y in range(h) if any(alpha.getpixel((x, y)) for x in range(w)))
    frames = img(64, 32)
    for k, (a, b) in enumerate(runs[:4]):
        fig = _mode_down(sheet.crop((a, top, b + 1, bottom + 1)), GIRL_HEIGHT)
        frames.alpha_composite(fig, (16 * k + (16 - fig.width) // 2, 32 - fig.height))   # 발은 칸 맨 아래 (흑곰과 같게)
    return frames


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
# 3. 택시기사 보스 — 팀이 그린 assets/taxi.png(128×64, 앞이 왼쪽)를 바탕으로
#    바퀴 도는 4프레임과, 운전석 창문이 내려가며 기사 얼굴이 보이는 6프레임을 만든다
# ═════════════════════════════════════════════════════════════
TAXI_WHEELS = ((42, 44), (84, 44))          # 바퀴 축 (원본 좌표)
TAXI_WINDOW = (44, 12, 24, 14)              # 운전석 창문 잘라낼 칸 (x, y, w, h)
GLASS = {(229, 229, 229), (233, 233, 233), (224, 224, 224), (215, 215, 215)}


# 팀이 Aseprite로 그린 주행 4프레임(assets/taxi_drive.png)에서 차체가 움직인 양 (원본 px, 앞=왼쪽 기준)
TAXI_BODY_OFFSETS = ((0, 0), (-2, -1), (-4, 0), (-3, -1))


def make_taxi():
    """팀이 그린 주행 4프레임(차체 들썩임·배기가스)에 바퀴살 점만 더해 바퀴가 굴러가 보이게."""
    drive = Image.open(os.path.join(ROOT, "assets", "taxi_drive.png")).convert("RGBA")
    sheet = img(128 * 4, 64)
    spokes = ((-2, 0), (0, -2), (2, 0), (0, 2))
    for f in range(4):
        im = drive.crop((f * 128, 0, f * 128 + 128, 64))
        ox, _ = TAXI_BODY_OFFSETS[f]                 # 바퀴는 차체와 같이 앞뒤로 움직이고 위아래는 그대로
        for cx, cy in TAXI_WHEELS:                 # 바퀴살 점이 돌아감
            dx, dy = spokes[f]
            put(im, cx + ox + dx, cy + dy, (120, 120, 130))
            put(im, cx + ox + 1 + dx, cy + dy, (120, 120, 130))
        sheet.alpha_composite(im, (f * 128, 0))
    return sheet


def _driver(im, mouth_open):
    """창문 안 택시기사: 왼쪽(앞)을 보는 옆얼굴, 납작 모자, 콧수염, 창밖으로 내민 팔."""
    cap, cap_hi, skin, skin_lo, hair, stache = (44, 52, 92), (70, 82, 130), (236, 188, 148), (200, 150, 112), \
        (40, 30, 26), (70, 44, 30)
    rect(im, 50, 14, 9, 3, cap)
    rect(im, 50, 14, 9, 1, cap_hi)
    rect(im, 47, 16, 4, 1, cap)                    # 모자 챙 (앞쪽)
    rect(im, 50, 17, 8, 6, skin)
    rect(im, 57, 17, 2, 5, hair)                   # 뒷머리
    rect(im, 56, 18, 1, 2, skin_lo)                # 귀
    put(im, 51, 18, (20, 20, 26))                  # 눈
    put(im, 49, 19, skin)                          # 코
    put(im, 49, 20, skin_lo)
    rect(im, 50, 21, 4, 1, stache)                 # 콧수염
    if mouth_open:
        rect(im, 50, 22, 3, 1, (150, 40, 50))      # 말하는 입
    rect(im, 46, 23, 8, 2, (240, 240, 244))        # 창틀에 걸친 흰 소매 팔
    rect(im, 45, 23, 2, 2, skin)


def make_taxi_window():
    """창문 6프레임: 0 닫힘 → 4 다 열림(유리가 아래로 내려감), 5 = 다 열림 + 입 벌림."""
    base = Image.open(os.path.join(ROOT, "assets", "taxi.png")).convert("RGBA")
    wx, wy, ww, wh = TAXI_WINDOW
    out = img(ww * 6, wh)
    for f in range(6):
        im = base.copy()
        px = im.load()
        level = min(f, 4) / 4                      # 0~1 열린 정도
        glass_top = 14 + int(round(11 * level))    # 이 줄 위로는 유리가 내려가 비어 있음
        inside = {(x, y) for y in range(13, 25) for x in range(wx, 65) if px[x, y][:3] in GLASS}
        if level > 0:
            for x, y in inside:
                if y < glass_top:
                    px[x, y] = (34, 32, 42, 255)   # 차 안 (어두움)
            layer = img(128, 64)
            _driver(layer, f == 5)
            lp = layer.load()
            for x, y in inside:
                if y < glass_top and lp[x, y][3]:
                    px[x, y] = lp[x, y]
            if level >= 1:                          # 다 열리면 팔이 창틀 밖으로
                for x in range(44, 47):
                    for y in (23, 24):
                        if lp[x, y][3]:
                            px[x, y] = lp[x, y]
            for x in range(wx, 65):                 # 내려간 유리 윗선 (반짝)
                if (x, glass_top) in inside:
                    px[x, glass_top] = (250, 250, 255, 255)
        out.alpha_composite(im.crop((wx, wy, wx + ww, wy + wh)), (f * ww, 0))
    return out


def make_fire():
    """불 타이어 불길 3프레임: 팀이 Aseprite로 그린 assets/source/fire.aseprite (128×128 ×3, 확 → 일렁 → 사그라듦).
    세 프레임을 합친 테두리로 똑같이 잘라 가로로 붙인다 (프레임끼리 바닥 위치가 안 어긋나게)."""
    import aseprite_export as A
    doc = A.read(os.path.join(ROOT, "assets", "source", "fire.aseprite"))
    frames = [A.flatten(doc, i) for i in range(len(doc["frames"]))]
    boxes = [f.getbbox() for f in frames]
    box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    w, h = box[2] - box[0], box[3] - box[1]
    out = img(w * len(frames), h)
    for i, f in enumerate(frames):
        out.alpha_composite(f.crop(box), (i * w, 0))
    return out


def make_death(name="player_death.png"):
    """쓰러지는 4프레임: 팀이 그린 assets/player_death.png·guard_death.png(16×33 ×4)를 16×32 칸 4개로 맞춤.
    그림 하나가 옆 칸으로 1px 삐져나온 경우(간수 무릎 그림의 발끝)가 있어서,
    빈 세로줄로 그림을 나눈 뒤 각자 자기 칸 안으로 넣는다 (그림 자체는 안 바꿈)."""
    src = Image.open(os.path.join(ROOT, "assets", name)).convert("RGBA").crop((0, 1, 64, 33))
    w, h = src.size
    alpha = src.getchannel("A")
    used = [any(alpha.getpixel((x, y)) for y in range(h)) for x in range(w)]
    runs, start = [], None
    for x, u in enumerate(used + [False]):
        if u and start is None:
            start = x
        elif not u and start is not None:
            runs.append((start, x - 1))
            start = None
    out = img(64, 32)
    for a, b in runs:
        k = min(3, int((a + b) / 2 // 16))                   # 그림 가운데가 있는 칸
        piece = src.crop((a, 0, b + 1, h))
        off = min(max(0, a - 16 * k), 16 - piece.width)      # 원래 자리 유지, 칸 밖이면 안으로
        out.alpha_composite(piece, (16 * k + off, 0))
    return out


if __name__ == "__main__":
    save(make_girl(), "girl.png")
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
    save(make_taxi(), "taxi_frames.png")
    save(make_taxi_window(), "taxi_window.png")
    save(make_death(), "player_death.png")
    save(make_death("guard_death.png"), "guard_death.png")
    save(make_fire(), "fire_frames.png")
    save(make_vent(), "vent.png")
    save(make_basket(), "basket.png")
    save(make_card(), "card.png")
    print("saved to", OUT, sorted(os.listdir(OUT)))
