"""장면(Scene) 기본 틀.

App은 장면을 스택으로 쌓는다.
- push: 위에 올림 (일시정지 메뉴처럼 아래 장면이 비쳐 보이는 overlay도 가능)
- pop : 맨 위 장면을 닫음
- replace: 맨 위 장면을 바꿈
"""


class Scene:
    overlay = False  # True면 아래 장면을 먼저 그린 다음 위에 그린다

    def __init__(self, app):
        self.app = app
        self.t = 0.0

    def enter(self):
        """스택 맨 위에 올라왔을 때 (처음 or 위 장면이 닫혔을 때)."""

    def exit(self):
        """스택에서 빠질 때 (반복 소리 끄기 등 정리)."""

    def handle_event(self, event):
        pass

    def update(self, dt):
        self.t += dt

    def draw(self, surface):
        pass
