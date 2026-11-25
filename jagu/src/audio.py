"""효과음·배경음.  — 담당: 이예나

소리 장치가 없거나 파일이 빠져도 게임이 멈추지 않게 전부 try로 감쌌다.
"""
import pygame

from src.settings import SFX_DIR


class Audio:
    def __init__(self, sfx_volume=0.7, bgm_volume=0.5):
        self.ok = False
        self.sounds = {}
        self.current_music = None
        self.sfx_volume = sfx_volume
        self.bgm_volume = bgm_volume
        self.loops = {}  # 이름 → 반복 재생 중인 채널 (TV 치지직처럼 거리에 따라 크기가 바뀌는 소리)
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 1, 512)
            self.ok = True
        except pygame.error:
            return
        for path in SFX_DIR.glob("*.ogg"):
            if path.stem.startswith("bgm_"):
                continue
            try:
                self.sounds[path.stem] = pygame.mixer.Sound(str(path))
            except pygame.error:
                pass

    def play(self, name, volume=1.0):
        if not self.ok:
            return
        snd = self.sounds.get(name)
        if snd is None:
            return
        try:
            snd.set_volume(self.sfx_volume * volume)
            snd.play()
        except pygame.error:
            pass

    def loop(self, name, volume):
        """반복 소리를 volume(0~1) 크기로 유지. 0이면 멈춘다."""
        if not self.ok:
            return
        snd = self.sounds.get(name)
        if snd is None:
            return
        try:
            ch = self.loops.get(name)
            if volume <= 0.01:
                if ch is not None:
                    ch.stop()
                    self.loops.pop(name, None)
                return
            if ch is None or not ch.get_busy():
                ch = snd.play(loops=-1)
                if ch is None:
                    return
                self.loops[name] = ch
            ch.set_volume(self.sfx_volume * volume)
        except pygame.error:
            pass

    def stop_loops(self):
        for ch in list(self.loops.values()):
            try:
                ch.stop()
            except pygame.error:
                pass
        self.loops.clear()

    def music(self, name):
        """배경음 반복 재생. 같은 곡이면 그대로 둔다."""
        if not self.ok or name == self.current_music:
            return
        path = SFX_DIR / f"{name}.ogg"
        try:
            pygame.mixer.music.load(str(path))
            pygame.mixer.music.set_volume(self.bgm_volume)
            pygame.mixer.music.play(-1)
            self.current_music = name
        except pygame.error:
            self.current_music = None

    def stop_music(self):
        if self.ok:
            try:
                pygame.mixer.music.stop()
            except pygame.error:
                pass
        self.current_music = None

    def set_volumes(self, sfx, bgm):
        self.sfx_volume = sfx
        self.bgm_volume = bgm
        if self.ok:
            try:
                pygame.mixer.music.set_volume(bgm)
            except pygame.error:
                pass
