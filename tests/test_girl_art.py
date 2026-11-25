"""여자친구 그림 (assets/girl_sheet.png → assets/gen/girl.png) — 흑곰과 같은 16×32 칸·도트 크기인지."""
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))


def test_girl_frames_fit_the_bear_grid():
    import make_art
    sheet = make_art.make_girl()
    assert sheet.size == (64, 32)                                  # 16×32 칸 4개 (흑곰과 같은 칸)
    a = sheet.getchannel("A")
    for k in range(4):
        cell = a.crop((16 * k, 0, 16 * k + 16, 32))
        box = cell.getbbox()
        assert box is not None
        assert box[3] == 32                                        # 발이 칸 맨 아래 → 흑곰과 같은 땅에 선다
        assert 28 <= box[3] - box[1] <= 31                         # 키 약 30px (흑곰보다 살짝 작게)
        assert cell.getpixel((0, 0)) == 0                          # 바깥 검은 배경은 투명
    saved = Image.open(os.path.join(ROOT, "assets", "gen", "girl.png")).convert("RGBA")
    assert list(saved.getdata()) == list(sheet.getdata())          # 저장된 그림 = 지금 만드는 그림
