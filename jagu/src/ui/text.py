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
