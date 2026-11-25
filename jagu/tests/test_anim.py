"""애니메이션 도우미(이징·캐시)와 모든 연출 효과가 오류 없이 돌아가는지."""
import pygame
import pytest

from src import anim
from src.camera import Camera
from src.entities import effects as E


@pytest.mark.parametrize("fn", [anim.ease_out_cubic, anim.ease_in_cubic, anim.ease_in_out_sine,
                                anim.ease_out_back, anim.ease_out_bounce])
def test_easing_starts_at_0_and_ends_at_1(fn):
    assert fn(0) == pytest.approx(0, abs=1e-9)
    assert fn(1) == pytest.approx(1, abs=1e-9)
    assert fn(-5) == fn(0) and fn(5) == fn(1)      # 범위 밖은 끝값으로


def test_pop_grows_then_settles():
    assert anim.pop(0) > 1.2
    assert anim.pop(10) == 1.0


def test_image_cache_reuses_result_and_never_mixes_images(assets):
    img = assets.key
    assert anim.scaled(img, 1.5) is anim.scaled(img, 1.5)
    other = pygame.Surface(img.get_size())
    assert anim.scaled(other, 1.5) is not anim.scaled(img, 1.5)
    assert anim.scaled(img, 1.0) is img


class _World:
    def __init__(self):
        self.effects = []

    def net_landed(self, tile, pos):
        self.landed = tile


def test_every_effect_updates_and_draws_until_it_ends(assets):
    surface = pygame.Surface((640, 360))
    cam = Camera(640, 360, 2000, 2000)
    target = type("T", (), {"pos": pygame.Vector2(300, 300)})()
    world = _World()
    effects = [
        E.NoiseRipple((300, 300), 4), E.FloatText((300, 300), "테스트"), E.Stars(target), E.Puff((300, 300)),
        E.NetThrow((300, 300), (6, 6)), E.ClawMarks((300, 300), (1, 0)), E.DarkPulse((300, 300), 3),
        E.Bubble(target, "말풍선"), E.Afterimage(assets.key, (300, 300)), E.Sparkle((300, 300)),
        E.FlyToHud(assets.key, (300, 300), (20, 20)), E.SpinFly(E.radio_image(), (300, 300), (360, 360)),
        E.DoorOpen(assets.door_locked, [(4, 4), (4, 5)]), E.Zap((300, 300)), E.TVOff((300, 300)),
        E.Ring((300, 300), 3), E.Confetti((300, 300)),
    ]
    for e in effects:
        for _ in range(200):
            e.update(1 / 30, world)
            e.draw(surface, cam)
            if not e.alive:
                break
        assert not e.alive, type(e).__name__
    assert world.landed == (6, 6)
