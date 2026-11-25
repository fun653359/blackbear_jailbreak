import pygame


class FingerCursor:
    def __init__(self):
        pygame.mouse.set_visible(False)
        size = 16
        self.hotspot = (size // 2, size // 2)
        self.image = pygame.Surface((size, size), pygame.SRCALPHA)
        center = (size // 2, size // 2)
        pygame.draw.circle(self.image, (18, 12, 10), center, 7)
        pygame.draw.circle(self.image, (240, 236, 228), center, 5)

    def draw(self, surface):
        if not pygame.mouse.get_focused():
            return
        mx, my = pygame.mouse.get_pos()
        surface.blit(self.image, (mx - self.hotspot[0], my - self.hotspot[1]))
