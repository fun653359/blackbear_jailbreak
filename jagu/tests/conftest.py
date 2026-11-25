"""테스트 공통 준비: 화면·소리 없이(dummy) pygame을 띄우고 그림을 한 번만 읽는다."""
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402
import pytest  # noqa: E402


class SilentAudio:
    """소리 대신 무엇을 틀었는지만 기록."""

    def __init__(self):
        self.played = []

    def play(self, name, volume=1.0):
        self.played.append(name)

    def music(self, name):
        pass

    def loop(self, name, volume):
        if volume > 0.01:
            self.played.append(name)

    def stop_loops(self):
        pass

    def stop_music(self):
        pass

    def set_volumes(self, a, b):
        pass


@pytest.fixture(scope="session")
def assets():
    pygame.init()
    pygame.display.set_mode((1280, 720))
    from src.resources import load_assets
    return load_assets()


@pytest.fixture
def audio():
    return SilentAudio()
