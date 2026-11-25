import pygame


class SpriteSheet:
    def __init__(self, surface):
        self.image = surface

    def frame(self, x, y, width, height):
        rect = pygame.Rect(x, y, width, height)
        return self.image.subsurface(rect).copy()

    def grid(self, frame_w, frame_h, rows, cols):
        frames = []
        for row in range(rows):
            line = []
            for col in range(cols):
                line.append(
                    self.frame(col * frame_w, row * frame_h, frame_w, frame_h)
                )
            frames.append(line)
        return frames
