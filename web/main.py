"""브라우저(pygbag)용 진입점. 데스크톱과 같은 App을 한 프레임씩 돌린다."""
import asyncio

from src.game import App
from src.settings import FPS


async def main():
    app = App()
    while app.running:
        dt = min(app.clock.tick(FPS) / 1000.0, 0.05)
        app.step(dt)
        await asyncio.sleep(0)  # 브라우저에 제어를 넘겨줘야 화면이 멈추지 않는다


asyncio.run(main())
