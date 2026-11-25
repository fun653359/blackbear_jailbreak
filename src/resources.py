"""그림 불러오기. 도트 그림은 모두 '정수 배율'로만 키운다 (픽셀 크기가 고르게)."""
import pygame

from src.settings import (
    ASSETS_DIR,
    GEN_DIR,
    PLAYER_COLS,
    PLAYER_FRAME_H,
    PLAYER_FRAME_W,
    PLAYER_ROWS,
    PLAYER_SCALE,
    PLAYER_SHEET,
    TAXI_DRAW_SCALE,
    TILE_BARS_FILE,
    TILE_FLOOR_FILE,
    TILE_SIZE,
    TILE_WALL_FILE,
    TORCH_DRAW_SIZE,
    TORCH_FILE,
)
from src.spritesheet import SpriteSheet

SKILL_ICON_ORDER = ["cat", "capture", "lights", "dash", "invis", "freeze", "confuse"]


class Assets:
    """게임 전체에서 쓰는 그림 묶음."""


def _load(path, alpha=False):
    image = pygame.image.load(str(path))
    return image.convert_alpha() if alpha else image.convert()


def _scale(image, k):
    return pygame.transform.scale(image, (image.get_width() * k, image.get_height() * k))


def _scale_tile(image):
    if image.get_width() == TILE_SIZE // 2 and image.get_height() == TILE_SIZE // 2:
        return pygame.transform.scale2x(image)
    return pygame.transform.scale(image, (TILE_SIZE, TILE_SIZE))


def _native_frames(sheet_surface, frame_w, frame_h, rows, cols, block):
    """8배로 그려진 시트를 원래 픽셀(1/block)로 줄인 프레임 [행][열]."""
    sheet = SpriteSheet(sheet_surface)
    raw = sheet.grid(frame_w, frame_h, rows, cols)
    return [[pygame.transform.scale(f, (frame_w // block, frame_h // block)) for f in row] for row in raw]


def _grid(surface, w, h, rows, cols, k):
    sheet = SpriteSheet(surface)
    return [[_scale(f, k) for f in row] for row in sheet.grid(w, h, rows, cols)]


def load_assets():
    a = Assets()
    floor = _scale_tile(_load(ASSETS_DIR / TILE_FLOOR_FILE))
    floor.fill((36, 30, 26), special_flags=pygame.BLEND_RGB_ADD)
    a.floor = floor
    wall = _scale_tile(_load(ASSETS_DIR / TILE_WALL_FILE))
    wall.fill((168, 158, 154), special_flags=pygame.BLEND_RGB_MULT)
    a.wall = wall
    a.bars = _scale_tile(_load(ASSETS_DIR / TILE_BARS_FILE, alpha=True))
    a.torch = pygame.transform.scale(_load(ASSETS_DIR / TORCH_FILE, alpha=True), (TORCH_DRAW_SIZE, TORCH_DRAW_SIZE))

    # 플레이어: 128×256 칸(원본 16×32의 8배) → 원래 크기로 줄였다가 ×3
    player_sheet = _load(ASSETS_DIR / PLAYER_SHEET, alpha=True)
    native = _native_frames(player_sheet, PLAYER_FRAME_W, PLAYER_FRAME_H, PLAYER_ROWS, PLAYER_COLS, 8)
    a.player_frames = [[_scale(f, PLAYER_SCALE) for f in row] for row in native]

    # 간수: 팀이 그린 assets/guard.png (플레이어와 같은 128×256 칸, 원본 16×32의 8배)
    guard_native = _native_frames(_load(ASSETS_DIR / "guard.png", alpha=True), PLAYER_FRAME_W, PLAYER_FRAME_H, 4, 4, 8)
    a.guard_frames = [[_scale(f, PLAYER_SCALE) for f in row] for row in guard_native]

    g = GEN_DIR
    a.girl_frames = _grid(_load(g / "girl.png", True), 16, 32, 1, 4, PLAYER_SCALE)[0]
    a.player_death = _grid(_load(g / "player_death.png", True), 16, 32, 1, 4, PLAYER_SCALE)[0]
    fire = _load(g / "fire_frames.png", True)                 # 팀 그림: 불 타이어 불길 3프레임
    fw = fire.get_width() // 3
    a.fire_frames = [pygame.transform.scale(fire.subsurface((i * fw, 0, fw, fire.get_height())),
                                            (54, round(54 * fire.get_height() / fw))) for i in range(3)]
    a.guard_death = _grid(_load(g / "guard_death.png", True), 16, 32, 1, 4, PLAYER_SCALE)[0]   # 팀 그림: 간수 쓰러짐
    a.key = _scale(_load(g / "key.png", True), 2)
    a.key_icon = _scale(_load(g / "key.png", True), 2)
    a.door_locked = _scale(_load(g / "door_locked.png", True), 2)
    a.door_open = _scale(_load(g / "door_open.png", True), 2)
    tv = _grid(_load(g / "tv.png", True), 32, 32, 2, 4, 2)
    a.tv_real, a.tv_fake = tv[0][:3], tv[1][:3]
    a.tv_off = [tv[0][3], tv[1][3]]
    a.exit = _grid(_load(g / "exit.png", True), 32, 32, 1, 2, 2)[0]
    a.spikes = _grid(_load(g / "spikes.png", True), 32, 32, 1, 2, 2)[0]
    a.banana = _scale(_load(g / "banana.png", True), 2)
    a.alarm_plate = _grid(_load(g / "alarm_plate.png", True), 32, 32, 1, 2, 2)[0]
    a.asphalt = _grid(_load(g / "asphalt.png"), 32, 32, 1, 2, 2)[0]
    a.barrier = _scale(_load(g / "barrier.png"), 2)
    a.parking_line = _scale(_load(g / "parking_line.png", True), 2)
    a.vent = _scale(_load(g / "vent.png", True), 2)
    a.basket = _scale(_load(g / "basket.png", True), 2)
    a.card = _scale(_load(g / "card.png", True), 2)
    a.card_big = _scale(_load(g / "card.png", True), 4)
    icons = SpriteSheet(_load(g / "skill_icons.png", True)).grid(16, 16, 1, len(SKILL_ICON_ORDER))[0]
    a.skill_icons = {name: _scale(icons[i], 3) for i, name in enumerate(SKILL_ICON_ORDER)}
    a.skill_icons_small = {name: _scale(icons[i], 2) for i, name in enumerate(SKILL_ICON_ORDER)}
    # 택시: 팀이 그린 그림(앞이 왼쪽) + 바퀴 4프레임 + 운전석 창문 6프레임 (tools/make_art.py)
    taxi = SpriteSheet(_load(g / "taxi_frames.png", True)).grid(128, 64, 1, 4)[0]
    a.taxi_left = [_scale(f, TAXI_DRAW_SCALE) for f in taxi]
    a.taxi_right = [pygame.transform.flip(f, True, False) for f in a.taxi_left]
    win = SpriteSheet(_load(g / "taxi_window.png", True)).grid(24, 14, 1, 6)[0]
    a.taxi_window_left = [_scale(f, TAXI_DRAW_SCALE) for f in win]
    a.taxi_window_right = [pygame.transform.flip(f, True, False) for f in a.taxi_window_left]
    return a
