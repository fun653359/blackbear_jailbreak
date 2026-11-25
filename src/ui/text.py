"""도트 글꼴(갈무리, OFL) 글자 그리기.

갈무리는 정해진 픽셀 크기에서 가장 또렷하다.
그래서 원래 크기로 안티앨리어싱 없이 그린 뒤 정수 배율로 키운다.
같은 글자는 다시 그리지 않도록 캐시에 저장.
"""
import pygame

from src.settings import FONT_DIR

STYLES = {
    "s": ("Galmuri9.ttf", 10),
    "m": ("Galmuri11.ttf", 12),
    "b": ("Galmuri11-Bold.ttf", 12),
    "l": ("Galmuri14.ttf", 15),
}
_fonts = {}
_cache = {}
_CACHE_LIMIT = 600


def _font(style):
    if style not in _fonts:
        name, size = STYLES[style]
        try:
            _fonts[style] = pygame.font.Font(str(FONT_DIR / name), size)
        except (OSError, FileNotFoundError):
            _fonts[style] = pygame.font.Font(None, size + 4)  # 글꼴 파일이 없어도 꺼지지 않게
    return _fonts[style]


def render(text, style="m", color=(255, 255, 255), scale=2, outline=None, shadow=None):
    """글자 Surface를 돌려준다 (캐시됨)."""
    key = (text, style, color, scale, outline, shadow)
    surf = _cache.get(key)
    if surf is not None:
        return surf
    font = _font(style)
    base = font.render(text, False, color)
    pad = 1 if (outline or shadow) else 0
    w, h = base.get_width() + pad * 2, base.get_height() + pad * 2 + (1 if shadow else 0)
    native = pygame.Surface((max(1, w), max(1, h)), pygame.SRCALPHA)
    if shadow:
        sh = font.render(text, False, shadow)
        native.blit(sh, (pad, pad + 1))
        if outline is None:
            native.blit(sh, (pad + 1, pad + 1))
    if outline:
        ol = font.render(text, False, outline)
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                if ox or oy:
                    native.blit(ol, (pad + ox, pad + oy))
    native.blit(base, (pad, pad))
    surf = pygame.transform.scale(native, (native.get_width() * scale, native.get_height() * scale)) if scale != 1 else native
    if len(_cache) > _CACHE_LIMIT:
        _cache.clear()
    _cache[key] = surf
    return surf


_display_cache = {}


def render_display(text, top=(255, 236, 170), bottom=(232, 150, 52), scale=4, outline=(20, 12, 8), shadow=True):
    """제목용 두꺼운 글자: 획을 1px 굵게 + 위 밝음/아래 어두움 2톤 + 외곽선 + 아래 그림자.
    (얇은 도트 글꼴을 그냥 키우면 획이 가늘어 '싸 보이는' 문제를 막는다)"""
    key = (text, top, bottom, scale, outline, shadow)
    surf = _display_cache.get(key)
    if surf is not None:
        return surf
    font = _font("b")
    glyph = font.render(text, False, (255, 255, 255))
    gw, gh = glyph.get_width() + 1, glyph.get_height()
    thick = pygame.Surface((gw, gh), pygame.SRCALPHA)
    thick.blit(glyph, (0, 0))
    thick.blit(glyph, (1, 0))                       # 가로로 1px 굵게
    tone = pygame.Surface((gw, gh), pygame.SRCALPHA)
    split = int(gh * 0.55)
    tone.fill(top + (255,), (0, 0, gw, split))
    tone.fill(bottom + (255,), (0, split, gw, gh - split))
    tone.blit(thick, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    pad = 2
    native = pygame.Surface((gw + pad * 2, gh + pad * 2 + (1 if shadow else 0)), pygame.SRCALPHA)
    if outline:
        ol = thick.copy()
        ol.fill(outline + (255,), special_flags=pygame.BLEND_RGBA_MULT)
        if shadow:                                   # 아래로 한 칸 단단한 그림자
            for ox in (-1, 0, 1):
                native.blit(ol, (pad + ox, pad + 2))
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                if ox or oy:
                    native.blit(ol, (pad + ox, pad + oy))
    native.blit(tone, (pad, pad))
    surf = pygame.transform.scale(native, (native.get_width() * scale, native.get_height() * scale))
    if len(_display_cache) > 200:
        _display_cache.clear()
    _display_cache[key] = surf
    return surf


def draw(surface, text, pos, style="m", color=(255, 255, 255), scale=2, align="topleft",
         outline=None, shadow=None):
    """pos를 기준점(align)으로 글자를 그리고 Rect를 돌려준다."""
    surf = render(text, style, color, scale, outline, shadow)
    rect = surf.get_rect(**{align: pos})
    surface.blit(surf, rect)
    return rect


def size(text, style="m", scale=2):
    w, h = _font(style).size(text)
    return w * scale, h * scale


def wrap(text, style, scale, max_width):
    """max_width를 넘지 않게 단어 단위로 줄바꿈한 줄 목록."""
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            test = (cur + " " + word).strip()
            if size(test, style, scale)[0] <= max_width or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines
